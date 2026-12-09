"""Typed exceptions for speech processing subsystem."""

from typing import Optional


class SpeechError(Exception):
    """Base exception for all speech processing failures."""

    def __init__(self, message: str, status_code: int = 500, detail: Optional[str] = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.detail = detail or message


class AudioValidationError(SpeechError):
    """Raised when uploaded audio fails format, size, duration, or magic byte checks."""

    def __init__(self, message: str, detail: Optional[str] = None):
        super().__init__(message=message, status_code=400, detail=detail)


class UnsupportedLanguageError(SpeechError):
    """Raised when a requested language code is not supported by the active provider."""

    def __init__(self, language: str, operation: str = "speech processing"):
        super().__init__(
            message=f"Language '{language}' is not supported for {operation}.",
            status_code=422,
            detail=f"Language '{language}' is not supported for {operation}.",
        )
        self.language = language
        self.operation = operation


class ProviderUnavailableError(SpeechError):
    """Raised when the requested speech provider is not registered or unavailable."""

    def __init__(self, provider_id: str, detail: Optional[str] = None):
        msg = f"Speech provider '{provider_id}' is unavailable: {detail}" if detail else f"Speech provider '{provider_id}' is unavailable or not registered."
        super().__init__(
            message=msg,
            status_code=503,
            detail=detail or f"Speech provider '{provider_id}' is unavailable.",
        )
        self.provider_id = provider_id


class ProviderTimeoutError(SpeechError):
    """Raised when a speech provider fails to respond within the configured timeout."""

    def __init__(self, provider_id: str, timeout_seconds: float):
        super().__init__(
            message=f"Speech provider '{provider_id}' timed out after {timeout_seconds:.1f} seconds.",
            status_code=504,
            detail=f"Speech provider '{provider_id}' timed out after {timeout_seconds:.1f} seconds.",
        )
        self.provider_id = provider_id
        self.timeout_seconds = timeout_seconds


class ProviderInferenceError(SpeechError):
    """Raised when an external speech provider returns an inference or computational error."""

    def __init__(self, provider_id: str, detail: str):
        super().__init__(
            message=f"Inference error from provider '{provider_id}': {detail}",
            status_code=502,
            detail=detail,
        )
        self.provider_id = provider_id


class SpeechServiceDisabledError(SpeechError):
    """Raised when speech endpoints are invoked while SPEECH_ENABLED is False."""

    def __init__(self):
        super().__init__(
            message="Speech service is currently disabled by application configuration.",
            status_code=503,
            detail="Speech service is currently disabled. Enable SPEECH_ENABLED in configuration.",
        )
