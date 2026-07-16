"""Merge validated issuer-layout candidates into permanent layout knowledge."""

from __future__ import annotations

from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path
from tempfile import NamedTemporaryFile
import unicodedata
from typing import Any

from actions.load_managed_folder_context import load_managed_folder_context


LAYOUT_SCHEMA_VERSION = "1.1"
REQUIRED_LAYOUT_KEYS = {
    "layout_id",
    "issuer",
    "language",
    "review_status",
    "issuer_anchors",
    "page_role_rules",
    "document_type_signatures",
    "field_extraction_rules",
    "document_number_policy",
    "relevant_time_rule",
    "specimens",
    "layout_variations",
}
EXECUTABLE_SEMANTIC_KEYS = [
    "issuer",
    "language",
    "issuer_anchors",
    "page_role_rules",
    "document_type_signatures",
    "field_extraction_rules",
    "document_number_policy",
    "relevant_time_rule",
    "layout_variations",
]
REVIEW_STATUSES = {"candidate", "reviewed"}
KNOWLEDGE_STATUSES = {
    "candidate",
    "runtime_verified",
    "stable",
    "deprecated",
}
DOCUMENT_NUMBER_POLICY_STATUSES = {"extract", "not_present"}


class IssuerLayoutMergeError(RuntimeError):
    """Raised when candidate layout knowledge cannot be merged safely."""


def utc_now_iso() -> str:
    """Return a UTC ISO-8601 timestamp."""
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def read_json_object(path: Path) -> dict[str, Any]:
    """Read one UTF-8 JSON object."""
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise IssuerLayoutMergeError(
            f"JSON file does not exist: {path}"
        ) from error
    except json.JSONDecodeError as error:
        raise IssuerLayoutMergeError(
            f"JSON file is not valid: {path}"
        ) from error

    if not isinstance(value, dict):
        raise IssuerLayoutMergeError(f"JSON file must contain an object: {path}")

    return value


def normalize_issuer_identity(issuer: str) -> str:
    """Return a conservative exact-match issuer identity key."""
    normalized = unicodedata.normalize("NFKC", issuer).casefold()
    characters = [
        character if character.isalnum() else " "
        for character in normalized
    ]
    return " ".join("".join(characters).split())


def issuer_slug(issuer: str) -> str:
    """Return a deterministic permanent-layout issuer slug."""
    normalized = unicodedata.normalize("NFKD", issuer)
    asciiish = "".join(
        character
        for character in normalized
        if not unicodedata.combining(character)
    )
    uppercase = asciiish.upper()
    parts: list[str] = []
    previous_dash = False

    for character in uppercase:
        if character.isalnum():
            parts.append(character)
            previous_dash = False
        elif not previous_dash:
            parts.append("-")
            previous_dash = True

    slug = "".join(parts).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    slug = slug[:64].strip("-")

    if not slug:
        raise IssuerLayoutMergeError("Issuer slug is empty.")

    return slug


def stable_semantic_payload(layout: dict[str, Any]) -> dict[str, Any]:
    """Return only stable executable layout content for comparison."""
    return {
        key: layout.get(key)
        for key in EXECUTABLE_SEMANTIC_KEYS
    }


def stable_semantic_json(layout: dict[str, Any]) -> str:
    """Return deterministic JSON for semantic layout comparison."""
    return json.dumps(
        stable_semantic_payload(layout),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def layout_fingerprint(layout: dict[str, Any]) -> str:
    """Return a SHA-256 fingerprint for executable layout semantics."""
    return hashlib.sha256(
        stable_semantic_json(layout).encode("utf-8")
    ).hexdigest()


def require_string(value: Any, field_name: str) -> str:
    """Require one non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise IssuerLayoutMergeError(f"Required string missing: {field_name}")
    return value


def validate_candidate_layout(layout: Any) -> dict[str, Any]:
    """Validate one incoming candidate layout at bridge level."""
    if not isinstance(layout, dict):
        raise IssuerLayoutMergeError("issuer_layouts entries must be objects.")

    missing = REQUIRED_LAYOUT_KEYS - set(layout.keys())
    if missing:
        raise IssuerLayoutMergeError(
            f"Layout is missing required fields: {', '.join(sorted(missing))}"
        )

    require_string(layout.get("layout_id"), "layout_id")
    require_string(layout.get("issuer"), "issuer")
    require_string(layout.get("language"), "language")

    review_status = require_string(layout.get("review_status"), "review_status")
    if review_status not in REVIEW_STATUSES:
        raise IssuerLayoutMergeError("review_status must be candidate or reviewed.")

    for field_name in (
        "issuer_anchors",
        "document_type_signatures",
        "field_extraction_rules",
        "specimens",
        "layout_variations",
    ):
        if not isinstance(layout.get(field_name), list):
            raise IssuerLayoutMergeError(f"{field_name} must be a list.")

    for field_name in (
        "page_role_rules",
        "document_number_policy",
        "relevant_time_rule",
    ):
        if not isinstance(layout.get(field_name), dict):
            raise IssuerLayoutMergeError(f"{field_name} must be an object.")

    policy_status = layout["document_number_policy"].get("status")
    if policy_status not in DOCUMENT_NUMBER_POLICY_STATUSES:
        raise IssuerLayoutMergeError(
            "document_number_policy.status must be extract or not_present."
        )

    return layout


def validate_permanent_layout(
    layout: Any,
    *,
    allow_missing_fingerprint: bool,
) -> dict[str, Any]:
    """Validate one permanent layout and normalize lifecycle metadata."""
    validated = validate_candidate_layout(layout)
    assert isinstance(validated, dict)

    for field_name in (
        "layout_version",
        "source_layout_id",
        "source_candidate_path",
        "merged_at",
    ):
        if field_name == "layout_version":
            layout_version(validated)
        else:
            require_string(validated.get(field_name), field_name)

    knowledge_status = validated.get("knowledge_status", "candidate")
    if knowledge_status not in KNOWLEDGE_STATUSES:
        raise IssuerLayoutMergeError(
            "knowledge_status must be candidate, runtime_verified, stable, or deprecated."
        )
    validated["knowledge_status"] = knowledge_status

    expected_fingerprint = layout_fingerprint(validated)
    stored_fingerprint = validated.get("layout_fingerprint")
    if stored_fingerprint is None:
        if not allow_missing_fingerprint:
            raise IssuerLayoutMergeError("layout_fingerprint is required.")
        validated["layout_fingerprint"] = expected_fingerprint
    elif stored_fingerprint != expected_fingerprint:
        raise IssuerLayoutMergeError("Stored layout_fingerprint is invalid.")

    return validated


def validate_candidate(candidate: dict[str, Any]) -> list[dict[str, Any]]:
    """Return validated incoming candidate layouts."""
    if candidate.get("schema_version") != LAYOUT_SCHEMA_VERSION:
        raise IssuerLayoutMergeError('Candidate schema_version must be "1.1".')

    layouts = candidate.get("issuer_layouts")
    if not isinstance(layouts, list):
        raise IssuerLayoutMergeError("Candidate issuer_layouts must be a list.")

    return [
        validate_candidate_layout(layout)
        for layout in layouts
    ]


def empty_layout_knowledge(
    *,
    folder_code: str,
    folder_uuid: str,
    brain_uuid: str,
) -> dict[str, Any]:
    """Return a new permanent layout-knowledge object."""
    return {
        "schema_version": LAYOUT_SCHEMA_VERSION,
        "folder_code": folder_code,
        "folder_uuid": folder_uuid,
        "brain_uuid": brain_uuid,
        "updated_at": "",
        "issuer_layouts": [],
    }


def validate_existing_layout_knowledge(
    value: dict[str, Any],
    *,
    folder_code: str,
    folder_uuid: str,
    brain_uuid: str,
    allow_missing_fingerprint: bool = True,
) -> None:
    """Validate an existing permanent layout-knowledge file."""
    if value.get("schema_version") != LAYOUT_SCHEMA_VERSION:
        raise IssuerLayoutMergeError(
            'Existing layout_knowledge schema_version must be "1.1".'
        )

    for field_name, expected in (
        ("folder_code", folder_code),
        ("folder_uuid", folder_uuid),
        ("brain_uuid", brain_uuid),
    ):
        if value.get(field_name) != expected:
            raise IssuerLayoutMergeError(
                f"Existing layout_knowledge {field_name} does not match folder identity."
            )

    layouts = value.get("issuer_layouts")
    if not isinstance(layouts, list):
        raise IssuerLayoutMergeError(
            "Existing layout_knowledge issuer_layouts must be a list."
        )

    for layout in layouts:
        validate_permanent_layout(
            layout,
            allow_missing_fingerprint=allow_missing_fingerprint,
        )


def layout_version(layout: dict[str, Any]) -> int:
    """Return a positive integer layout version."""
    value = layout.get("layout_version")
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise IssuerLayoutMergeError("layout_version must be a positive integer.")
    return value


def validate_permanent_uniqueness(layouts: list[dict[str, Any]]) -> None:
    """Validate permanent IDs and issuer/version pairs are unique."""
    layout_ids: set[str] = set()
    issuer_versions: set[tuple[str, int]] = set()

    for layout in layouts:
        layout_id = require_string(layout.get("layout_id"), "layout_id")
        issuer_key = normalize_issuer_identity(
            require_string(layout.get("issuer"), "issuer")
        )
        version = layout_version(layout)

        if layout_id in layout_ids:
            raise IssuerLayoutMergeError(
                f"Duplicate permanent layout_id: {layout_id}"
            )
        layout_ids.add(layout_id)

        issuer_version = (issuer_key, version)
        if issuer_version in issuer_versions:
            raise IssuerLayoutMergeError(
                "Duplicate normalized issuer and layout_version."
            )
        issuer_versions.add(issuer_version)


def next_version_for_issuer(
    *,
    existing_layouts: list[dict[str, Any]],
    issuer_key: str,
) -> int:
    """Return the next permanent version number for one normalized issuer."""
    versions = [
        layout_version(layout)
        for layout in existing_layouts
        if normalize_issuer_identity(str(layout.get("issuer", ""))) == issuer_key
    ]
    return max(versions, default=0) + 1


def permanent_layout_id(
    *,
    folder_code: str,
    issuer: str,
    version: int,
) -> str:
    """Return a deterministic permanent layout ID."""
    return f"{folder_code}-{issuer_slug(issuer)}-V{version}"


def write_json_atomic(path: Path, value: dict[str, Any]) -> None:
    """Write JSON atomically in the target directory."""
    path.parent.mkdir(parents=True, exist_ok=True)

    with NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=path.parent,
        delete=False,
    ) as handle:
        temporary_path = Path(handle.name)
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")

    temporary_path.replace(path)


def merge_issuer_layout_candidates(
    target_folder: Path,
    candidate_path: Path,
    *,
    output_path: Path | None = None,
) -> dict[str, object]:
    """Merge schema 1.1 issuer-layout candidates into layout_knowledge.json."""
    context = load_managed_folder_context(target_folder)
    target = context["target_folder"]
    assert isinstance(target, Path)
    folder_code = str(context["folder_code"])
    folder_uuid = str(context["folder_uuid"])
    brain_uuid = str(context["brain_uuid"])
    orsi_folder = context["orsi_folder"]
    assert isinstance(orsi_folder, Path)

    candidate_path = candidate_path.expanduser().resolve()
    output_path = (
        output_path.expanduser().resolve()
        if output_path is not None
        else orsi_folder / "folder_knowledge" / "layout_knowledge.json"
    )

    incoming_layouts = validate_candidate(read_json_object(candidate_path))

    if output_path.exists():
        existing = read_json_object(output_path)
        validate_existing_layout_knowledge(
            existing,
            folder_code=folder_code,
            folder_uuid=folder_uuid,
            brain_uuid=brain_uuid,
            allow_missing_fingerprint=True,
        )
    else:
        existing = empty_layout_knowledge(
            folder_code=folder_code,
            folder_uuid=folder_uuid,
            brain_uuid=brain_uuid,
        )

    existing_layouts = [
        dict(layout)
        for layout in existing.get("issuer_layouts", [])
        if isinstance(layout, dict)
    ]
    validate_permanent_uniqueness(existing_layouts)

    merged_layouts = [dict(layout) for layout in existing_layouts]
    created_layout_count = 0
    new_version_count = 0
    unchanged_layout_count = 0
    metadata_updated_layout_count = 0
    merged_at = utc_now_iso()

    for incoming_layout in incoming_layouts:
        incoming = dict(incoming_layout)
        source_layout_id = str(incoming["layout_id"])
        issuer = str(incoming["issuer"])
        issuer_key = normalize_issuer_identity(issuer)
        if not issuer_key:
            raise IssuerLayoutMergeError("Normalized issuer identity is empty.")

        incoming_fingerprint = layout_fingerprint(incoming)
        matching_layouts = [
            layout
            for layout in merged_layouts
            if normalize_issuer_identity(str(layout.get("issuer", ""))) == issuer_key
        ]
        unchanged = next(
            (
                layout
                for layout in matching_layouts
                if layout.get("layout_fingerprint") == incoming_fingerprint
            ),
            None,
        )

        if unchanged is not None:
            if unchanged.get("review_status") == incoming.get("review_status"):
                unchanged_layout_count += 1
                continue

            unchanged["review_status"] = incoming["review_status"]
            unchanged["source_candidate_path"] = str(candidate_path)
            unchanged["merged_at"] = merged_at
            unchanged["layout_fingerprint"] = incoming_fingerprint
            metadata_updated_layout_count += 1
            continue

        version = next_version_for_issuer(
            existing_layouts=merged_layouts,
            issuer_key=issuer_key,
        )
        permanent_id = permanent_layout_id(
            folder_code=folder_code,
            issuer=issuer,
            version=version,
        )
        permanent_layout = dict(incoming)
        permanent_layout["layout_id"] = permanent_id
        permanent_layout["source_layout_id"] = source_layout_id
        permanent_layout["layout_version"] = version
        permanent_layout["source_candidate_path"] = str(candidate_path)
        permanent_layout["merged_at"] = merged_at
        permanent_layout["layout_fingerprint"] = incoming_fingerprint
        permanent_layout["knowledge_status"] = "candidate"

        merged_layouts.append(permanent_layout)
        if version == 1:
            created_layout_count += 1
        else:
            new_version_count += 1

    has_content_changes = created_layout_count > 0 or new_version_count > 0
    has_metadata_changes = metadata_updated_layout_count > 0
    updated_at = (
        merged_at
        if has_content_changes or has_metadata_changes or not output_path.exists()
        else str(existing.get("updated_at", ""))
    )

    result = {
        "schema_version": LAYOUT_SCHEMA_VERSION,
        "folder_code": folder_code,
        "folder_uuid": folder_uuid,
        "brain_uuid": brain_uuid,
        "updated_at": updated_at,
        "issuer_layouts": merged_layouts,
    }
    validate_existing_layout_knowledge(
        result,
        folder_code=folder_code,
        folder_uuid=folder_uuid,
        brain_uuid=brain_uuid,
        allow_missing_fingerprint=False,
    )
    validate_permanent_uniqueness(merged_layouts)

    output_changed = True
    if output_path.exists():
        current = json.dumps(
            read_json_object(output_path),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        candidate = json.dumps(
            result,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        output_changed = current != candidate

    if output_changed:
        write_json_atomic(output_path, result)

    return {
        "target_folder": str(target),
        "folder_code": folder_code,
        "candidate_path": str(candidate_path),
        "output_path": str(output_path),
        "incoming_layout_count": len(incoming_layouts),
        "created_layout_count": created_layout_count,
        "new_version_count": new_version_count,
        "unchanged_layout_count": unchanged_layout_count,
        "metadata_updated_layout_count": metadata_updated_layout_count,
        "total_layout_count": len(merged_layouts),
        "output_changed": output_changed,
    }
