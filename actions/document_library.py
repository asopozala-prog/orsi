# Load and query the central German document-type knowledge library.

"""Validated access to Orsi Brain's German document-type library."""

from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any


DEFAULT_LIBRARY_RELATIVE_PATH = (
    Path("knowledge")
    / "document_library"
    / "german_document_library_complete.json"
)


class DocumentLibraryError(RuntimeError):
    """Raised when the central document library is missing or malformed."""


def normalize_document_name(value: str) -> str:
    """Normalize a document name for deterministic lookup."""
    return " ".join(value.casefold().strip().split())


class DocumentLibrary:
    """Read-only cached access to German document-type knowledge."""

    def __init__(
        self,
        orsi_brain_path: Path,
        *,
        library_path: Path | None = None,
    ) -> None:
        self.orsi_brain_path = orsi_brain_path.expanduser().resolve()
        self.library_path = (
            library_path.expanduser().resolve()
            if library_path is not None
            else self.orsi_brain_path / DEFAULT_LIBRARY_RELATIVE_PATH
        )

        self._raw_library: dict[str, Any] | None = None
        self._profiles_by_name: dict[str, dict[str, Any]] | None = None

    def _load(self) -> None:
        """Load and index the library only once."""
        if self._raw_library is not None:
            return

        if not self.orsi_brain_path.exists():
            raise FileNotFoundError(
                f"Orsi Brain does not exist: {self.orsi_brain_path}"
            )

        if not self.orsi_brain_path.is_dir():
            raise NotADirectoryError(
                f"Orsi Brain path is not a folder: {self.orsi_brain_path}"
            )

        try:
            raw_value = json.loads(
                self.library_path.read_text(encoding="utf-8")
            )
        except FileNotFoundError as error:
            raise DocumentLibraryError(
                f"Document library does not exist: {self.library_path}"
            ) from error
        except json.JSONDecodeError as error:
            raise DocumentLibraryError(
                f"Document library is not valid JSON: {self.library_path}"
            ) from error

        if not isinstance(raw_value, dict):
            raise DocumentLibraryError(
                "Document library must contain a JSON object."
            )

        documents_by_domain = raw_value.get("documents")

        if not isinstance(documents_by_domain, dict):
            raise DocumentLibraryError(
                "Document library must contain a documents object."
            )

        profiles_by_name: dict[str, dict[str, Any]] = {}

        for domain_name, domain_entry in documents_by_domain.items():
            if not isinstance(domain_name, str):
                raise DocumentLibraryError(
                    "Every document-library domain name must be a string."
                )

            if not isinstance(domain_entry, dict):
                raise DocumentLibraryError(
                    f"Domain entry must be an object: {domain_name}"
                )

            profiles = domain_entry.get("documents")

            if not isinstance(profiles, list):
                raise DocumentLibraryError(
                    f"Domain documents must be a list: {domain_name}"
                )

            for profile in profiles:
                self._index_profile(
                    profile=profile,
                    domain_name=domain_name,
                    profiles_by_name=profiles_by_name,
                )

        self._raw_library = raw_value
        self._profiles_by_name = profiles_by_name

    def _index_profile(
        self,
        *,
        profile: Any,
        domain_name: str,
        profiles_by_name: dict[str, dict[str, Any]],
    ) -> None:
        """Validate and index one document profile and its aliases."""
        if not isinstance(profile, dict):
            raise DocumentLibraryError(
                f"Document profile must be an object: {domain_name}"
            )

        canonical_name = profile.get("canonical_name")

        if not isinstance(canonical_name, str) or not canonical_name.strip():
            raise DocumentLibraryError(
                f"Document profile lacks canonical_name: {domain_name}"
            )

        aliases = profile.get("alternative_names", [])

        if not isinstance(aliases, list) or not all(
            isinstance(alias, str) for alias in aliases
        ):
            raise DocumentLibraryError(
                f"alternative_names must be a string list: {canonical_name}"
            )

        indexed_profile = dict(profile)
        indexed_profile["_library_domain"] = domain_name

        lookup_names = [canonical_name, *aliases]

        for lookup_name in lookup_names:
            normalized_name = normalize_document_name(lookup_name)

            if not normalized_name:
                continue

            existing = profiles_by_name.get(normalized_name)

            if (
                existing is not None
                and existing.get("canonical_name") != canonical_name
            ):
                raise DocumentLibraryError(
                    "Duplicate document name or alias: "
                    f"{lookup_name}"
                )

            profiles_by_name[normalized_name] = indexed_profile

    @property
    def metadata(self) -> dict[str, Any]:
        """Return a copy of library metadata."""
        self._load()
        assert self._raw_library is not None

        metadata = self._raw_library.get("metadata", {})

        if not isinstance(metadata, dict):
            raise DocumentLibraryError(
                "Document library metadata must be an object."
            )

        return dict(metadata)

    def get_document_type(
        self,
        document_name: str,
    ) -> dict[str, Any] | None:
        """Return one profile by canonical name or alias."""
        self._load()
        assert self._profiles_by_name is not None

        profile = self._profiles_by_name.get(
            normalize_document_name(document_name)
        )

        return dict(profile) if profile is not None else None

    def get_profile_aliases(
        self,
        document_name: str,
    ) -> list[str]:
        """Return canonical and alternative names for one document profile."""
        profile = self.require_document_type(document_name)
        aliases = [str(profile["canonical_name"])]
        alternative_names = profile.get("alternative_names", [])

        if isinstance(alternative_names, list):
            aliases.extend(
                alias
                for alias in alternative_names
                if isinstance(alias, str) and alias.strip()
            )

        return sorted(
            set(aliases),
            key=normalize_document_name,
        )

    def require_document_type(
        self,
        document_name: str,
    ) -> dict[str, Any]:
        """Return one profile or raise a safe lookup error."""
        profile = self.get_document_type(document_name)

        if profile is None:
            raise DocumentLibraryError(
                f"Unknown German document type: {document_name}"
            )

        return profile

    def list_document_types(self) -> list[str]:
        """Return unique canonical document names alphabetically."""
        self._load()
        assert self._profiles_by_name is not None

        names = {
            str(profile["canonical_name"])
            for profile in self._profiles_by_name.values()
        }

        return sorted(
            names,
            key=normalize_document_name,
        )

    def get_date_fields(
        self,
        document_name: str,
    ) -> list[dict[str, Any]]:
        """Return documented date roles for one document type."""
        profile = self.require_document_type(document_name)
        date_fields = profile.get("date_fields", [])

        if not isinstance(date_fields, list):
            raise DocumentLibraryError(
                f"date_fields must be a list: {document_name}"
            )

        return [
            dict(item)
            for item in date_fields
            if isinstance(item, dict)
        ]

    def list_date_field_names(
        self,
        document_name: str,
    ) -> list[str]:
        """Return documented date-field roles or names for one document type."""
        names: list[str] = []

        for field in self.get_date_fields(document_name):
            for key in ("field_role", "role", "field_name", "name"):
                value = field.get(key)
                if isinstance(value, str) and value.strip():
                    names.append(value.strip())
                    break

        return sorted(
            set(names),
            key=normalize_document_name,
        )

    def get_identifiers(
        self,
        document_name: str,
    ) -> list[dict[str, Any]]:
        """Return identifier definitions for one document type."""
        profile = self.require_document_type(document_name)
        identifiers = profile.get("identifiers", [])

        if not isinstance(identifiers, list):
            raise DocumentLibraryError(
                f"identifiers must be a list: {document_name}"
            )

        return [
            dict(item)
            for item in identifiers
            if isinstance(item, dict)
        ]

    def validate_identifier_value(
        self,
        document_name: str,
        *,
        field_role: str,
        value: str,
    ) -> bool | None:
        """Validate an identifier against a documented regex when available."""
        identifiers = self.get_identifiers(document_name)

        for identifier in identifiers:
            roles = [
                identifier.get("field_role"),
                identifier.get("role"),
                identifier.get("field_name"),
                identifier.get("name"),
            ]
            if field_role not in [
                role
                for role in roles
                if isinstance(role, str)
            ]:
                continue

            pattern = identifier.get("regex") or identifier.get("value_regex")
            if not isinstance(pattern, str) or not pattern.strip():
                return None

            return re.fullmatch(pattern, value) is not None

        return None

    def get_common_keywords(
        self,
        document_name: str,
    ) -> list[str]:
        """Return recognition keywords for one document type."""
        profile = self.require_document_type(document_name)
        keywords = profile.get("common_keywords", [])

        if not isinstance(keywords, list) or not all(
            isinstance(keyword, str) for keyword in keywords
        ):
            raise DocumentLibraryError(
                f"common_keywords must be a string list: {document_name}"
            )

        return list(keywords)

    def get_multi_document_likelihood(
        self,
        document_name: str,
    ) -> bool | None:
        """Return documented multi-document likelihood when available."""
        profile = self.require_document_type(document_name)
        value = profile.get("multi_document_pdf")

        if value is None:
            return None

        if not isinstance(value, bool):
            raise DocumentLibraryError(
                f"multi_document_pdf must be boolean: {document_name}"
            )

        return value
