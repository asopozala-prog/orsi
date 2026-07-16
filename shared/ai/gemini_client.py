"""Gemini provider adapter for plain text generation."""

from __future__ import annotations

from pathlib import Path
import time
from typing import Any

from shared.ai.model_registry import ModelGateError


PDF_MIME_TYPE = "application/pdf"
FILE_PROCESSING_POLL_SECONDS = 2.0
FILE_PROCESSING_TIMEOUT_SECONDS = 120.0


class ModelProviderError(ModelGateError):
    """Raised when an AI provider request fails."""


def classify_gemini_error(error: Exception) -> str:
    """Return a safe project-level message for a provider exception."""
    parts = [
        str(error),
        str(getattr(error, "code", "")),
        str(getattr(error, "status_code", "")),
        str(getattr(error, "status", "")),
        str(getattr(error, "message", "")),
    ]
    details = " ".join(parts).lower()

    if (
        "503" in details
        or "unavailable" in details
        or "high demand" in details
    ):
        return (
            "Gemini temporarily unavailable: model under high demand "
            "(HTTP 503)."
        )

    if (
        "429" in details
        or "quota" in details
        or "rate limit" in details
        or "rate-limit" in details
        or "ratelimit" in details
    ):
        return "Gemini rate limit or quota reached (HTTP 429)."

    return "Gemini text generation failed."


def file_state_name(file_object: Any) -> str:
    """Return a normalized provider file state name."""
    state = getattr(file_object, "state", None)

    if state is None:
        return ""

    return str(getattr(state, "value", state)).upper()


class GeminiClient:
    """Small adapter around the google-genai Gemini client."""

    def __init__(self, *, model_name: str, api_key: str) -> None:
        self.model_name = model_name

        try:
            from google import genai
        except Exception as error:
            raise ModelProviderError(
                "The google-genai package is required for Gemini requests."
            ) from error

        try:
            self._client: Any = genai.Client(api_key=api_key)
        except Exception as error:
            raise ModelProviderError(
                "Failed to create Gemini client."
            ) from error

    def generate_text(self, prompt: str) -> str:
        """Send a text prompt to Gemini and return response text."""
        try:
            response = self._client.models.generate_content(
                model=self.model_name,
                contents=prompt,
            )
        except Exception as error:
            raise ModelProviderError(
                classify_gemini_error(error)
            ) from error

        text = getattr(response, "text", None)

        if text is None:
            raise ModelProviderError(
                "Gemini response did not contain plain text."
            )

        return str(text)

    def wait_for_file_processing(self, uploaded_file: Any) -> Any:
        """Poll provider file state until it can be used or fails."""
        file_name = getattr(uploaded_file, "name", None)

        if not file_name:
            raise ModelProviderError(
                "Gemini PDF upload did not return a usable file handle."
            )

        deadline = time.monotonic() + FILE_PROCESSING_TIMEOUT_SECONDS
        current_file = uploaded_file

        while file_state_name(current_file) in {
            "PROCESSING",
            "STATE_UNSPECIFIED",
        }:
            if time.monotonic() >= deadline:
                raise ModelProviderError(
                    "Gemini PDF processing timed out."
                )

            time.sleep(FILE_PROCESSING_POLL_SECONDS)

            try:
                current_file = self._client.files.get(name=file_name)
            except Exception as error:
                raise ModelProviderError(
                    "Gemini PDF processing status check failed."
                ) from error

        if file_state_name(current_file) == "FAILED":
            raise ModelProviderError(
                "Gemini PDF processing failed."
            )

        return current_file

    def delete_uploaded_file(self, uploaded_file: Any) -> None:
        """Best-effort deletion of a temporary provider file."""
        file_name = getattr(uploaded_file, "name", None)

        if file_name:
            self._client.files.delete(name=file_name)

    def generate_document(
        self,
        *,
        prompt: str,
        file_path: Path,
    ) -> str:
        """Send a PDF and prompt to Gemini and return response text."""
        pdf_path = file_path.expanduser().resolve()

        if not pdf_path.exists():
            raise FileNotFoundError(
                f"PDF does not exist: {pdf_path}"
            )

        if pdf_path.suffix.lower() != ".pdf":
            raise ValueError(
                f"Not a PDF: {pdf_path}"
            )

        uploaded_file: Any | None = None

        try:
            uploaded_file = self._client.files.upload(
                file=pdf_path,
                config={
                    "mime_type": PDF_MIME_TYPE,
                    "display_name": pdf_path.name,
                },
            )
        except Exception as error:
            raise ModelProviderError(
                "Gemini PDF upload failed."
            ) from error

        try:
            processed_file = self.wait_for_file_processing(uploaded_file)

            try:
                response = self._client.models.generate_content(
                    model=self.model_name,
                    contents=[
                        processed_file,
                        prompt,
                    ],
                )
            except Exception as error:
                raise ModelProviderError(
                    classify_gemini_error(error)
                ) from error

            text = getattr(response, "text", None)

            if text is None:
                raise ModelProviderError(
                    "Gemini response did not contain plain text."
                )

            return str(text)

        finally:
            if uploaded_file is not None:
                try:
                    self.delete_uploaded_file(uploaded_file)
                except Exception:
                    pass
