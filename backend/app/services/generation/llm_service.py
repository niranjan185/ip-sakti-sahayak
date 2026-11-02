"""Controlled LLM service interface for grounded answer generation.

Manages integration with cloud LLM providers (e.g. Gemini API) with safe configuration
handling. If no API key is configured, operates safely without crashing, allowing
deterministic grounded fallback while keeping citation verification, claim alignment,
and safe abstention active.
"""

import os
from typing import Optional
from backend.app.core.config import get_settings


class LLMService:
    """Manages LLM client configuration, prompt dispatch, and graceful fallback."""

    def __init__(
        self,
        provider: Optional[str] = None,
        model_name: Optional[str] = None,
        api_key: Optional[str] = None,
    ):
        settings = get_settings()
        self.provider = provider or settings.LLM_PROVIDER
        self.model_name = model_name or settings.LLM_MODEL_NAME
        self.api_key = api_key or settings.LLM_API_KEY or os.environ.get("GEMINI_API_KEY")
        self._client = None

    @property
    def is_configured(self) -> bool:
        """True if a valid, non-empty API key is present."""
        return bool(self.api_key and str(self.api_key).strip())

    def get_client(self):
        """Lazy loader for Google GenAI / Gemini client."""
        if not self.is_configured:
            return None
        if self._client is None:
            if self.provider == "gemini":
                try:
                    from google import genai
                    self._client = genai.Client(api_key=self.api_key)
                except ImportError:
                    # Fallback to google.generativeai if available
                    import google.generativeai as gai
                    gai.configure(api_key=self.api_key)
                    self._client = gai.GenerativeModel(self.model_name)
        return self._client

    def generate_text(self, prompt: str) -> Optional[str]:
        """Generate text using the configured provider, or return None if unconfigured."""
        if not self.is_configured:
            return None

        client = self.get_client()
        if client is None:
            return None

        try:
            # Handle google.genai Client
            if hasattr(client, "models") and hasattr(client.models, "generate_content"):
                response = client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                )
                return response.text
            # Handle google.generativeai GenerativeModel
            elif hasattr(client, "generate_content"):
                response = client.generate_content(prompt)
                return response.text
        except Exception as e:
            # Safe failure handling; do not raise unhandled crashes
            return None

        return None
