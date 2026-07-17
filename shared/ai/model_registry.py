"""Task-group model registry for local AI provider routing."""

from __future__ import annotations

from dataclasses import dataclass


class ModelGateError(RuntimeError):
    """Base exception for model-gate failures."""


class ModelConfigurationError(ModelGateError):
    """Raised when model-gate configuration is missing or invalid."""


@dataclass(frozen=True)
class ModelConfig:
    """Immutable model configuration for one task group."""

    provider: str
    model_name: str
    api_key_env_var: str


STAGE1_FOLDER_ANALYSIS_GEMINI_MODEL = "gemini-3.5-flash"
STAGE1_ISSUER_DOCUMENT_TAXONOMY_GEMINI_MODEL = "gemini-3.5-flash"
ISSUER_LAYOUT_ANALYSIS_GEMINI_MODEL = "gemini-3.5-flash"

MODEL_REGISTRY: dict[str, ModelConfig] = {
    "stage1_folder_analysis": ModelConfig(
        provider="gemini",
        model_name=STAGE1_FOLDER_ANALYSIS_GEMINI_MODEL,
        api_key_env_var="GEMINI_STAGE1_FOLDER_ANALYSIS_API_KEY",
    ),
    "stage1_issuer_document_taxonomy": ModelConfig(
        provider="gemini",
        model_name=STAGE1_ISSUER_DOCUMENT_TAXONOMY_GEMINI_MODEL,
        api_key_env_var="GEMINI_ISSUER_TAXONOMY_API_KEY",
    ),
    "issuer_layout_analysis": ModelConfig(
        provider="gemini",
        model_name=ISSUER_LAYOUT_ANALYSIS_GEMINI_MODEL,
        api_key_env_var="GEMINI_ISSUER_LAYOUT_ANALYSIS_API_KEY",
    ),
}


def get_model_config(task_group: str) -> ModelConfig:
    """Return model configuration for a known task group."""
    try:
        return MODEL_REGISTRY[task_group]
    except KeyError as error:
        known_groups = ", ".join(sorted(MODEL_REGISTRY))
        raise ModelConfigurationError(
            f"Unknown AI task group: {task_group!r}. "
            f"Known task groups: {known_groups}"
        ) from error
