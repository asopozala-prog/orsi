"""Public local AI model-gate interface."""

from shared.ai.model_gate import (
    ModelConfigurationError,
    ModelGateError,
    ModelProviderError,
    generate_text,
)

__all__ = [
    "ModelConfigurationError",
    "ModelGateError",
    "ModelProviderError",
    "generate_text",
]
