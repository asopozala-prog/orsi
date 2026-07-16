"""Executable pipeline orchestrators for composing Orsi actions."""

__all__ = [
    "run_approved_issuer_specimens_to_layout_knowledge",
    "run_folder_knowledge_to_issuer_specimen_candidates",
    "run_folder_to_initial_inventory",
    "run_folder_to_inspection_preview",
    "run_folder_to_managed_folder_registration",
    "run_folder_registration_request_to_managed_folder",
    "run_final_inventory_to_document_renames",
    "run_issuer_layout_candidates_to_layout_knowledge",
    "run_layout_knowledge_to_document_boundaries",
    "run_managed_folder_to_final_inventory",
    "run_page_evidence_to_folder_knowledge",
    "run_pdf_folder_to_page_evidence",
]


def __getattr__(name: str):
    """Lazily expose public runner functions without importing CLIs."""
    if name == "run_approved_issuer_specimens_to_layout_knowledge":
        from pipelines.approved_issuer_specimens_to_layout_knowledge import (
            run_approved_issuer_specimens_to_layout_knowledge,
        )

        return run_approved_issuer_specimens_to_layout_knowledge

    if name == "run_folder_knowledge_to_issuer_specimen_candidates":
        from pipelines.folder_knowledge_to_issuer_specimen_candidates import (
            run_folder_knowledge_to_issuer_specimen_candidates,
        )

        return run_folder_knowledge_to_issuer_specimen_candidates

    if name == "run_folder_to_initial_inventory":
        from pipelines.folder_to_initial_inventory import (
            run_folder_to_initial_inventory,
        )

        return run_folder_to_initial_inventory

    if name == "run_folder_to_inspection_preview":
        from pipelines.folder_to_inspection_preview import (
            run_folder_to_inspection_preview,
        )

        return run_folder_to_inspection_preview

    if name == "run_folder_to_managed_folder_registration":
        from pipelines.folder_to_managed_folder_registration import (
            run_folder_to_managed_folder_registration,
        )

        return run_folder_to_managed_folder_registration

    if name == "run_folder_registration_request_to_managed_folder":
        from pipelines.folder_registration_request_to_managed_folder import (
            run_folder_registration_request_to_managed_folder,
        )

        return run_folder_registration_request_to_managed_folder

    if name == "run_final_inventory_to_document_renames":
        from pipelines.final_inventory_to_document_renames import (
            run_final_inventory_to_document_renames,
        )

        return run_final_inventory_to_document_renames

    if name == "run_issuer_layout_candidates_to_layout_knowledge":
        from pipelines.issuer_layout_candidates_to_layout_knowledge import (
            run_issuer_layout_candidates_to_layout_knowledge,
        )

        return run_issuer_layout_candidates_to_layout_knowledge

    if name == "run_layout_knowledge_to_document_boundaries":
        from pipelines.layout_knowledge_to_document_boundaries import (
            run_layout_knowledge_to_document_boundaries,
        )

        return run_layout_knowledge_to_document_boundaries

    if name == "run_managed_folder_to_final_inventory":
        from pipelines.managed_folder_to_final_inventory import (
            run_managed_folder_to_final_inventory,
        )

        return run_managed_folder_to_final_inventory

    if name == "run_page_evidence_to_folder_knowledge":
        from pipelines.page_evidence_to_folder_knowledge import (
            run_page_evidence_to_folder_knowledge,
        )

        return run_page_evidence_to_folder_knowledge

    if name == "run_pdf_folder_to_page_evidence":
        from pipelines.pdf_folder_to_page_evidence import (
            run_pdf_folder_to_page_evidence,
        )

        return run_pdf_folder_to_page_evidence

    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
