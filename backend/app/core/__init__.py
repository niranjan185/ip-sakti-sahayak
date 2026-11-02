"""Core module containing configuration, constants, and logging setup."""

from backend.app.core.config import Settings, get_settings
from backend.app.core.constants import (
    DocumentType,
    EvidenceLevel,
    Jurisdiction,
    LEGAL_DISCLAIMER,
    LegalStatus,
)

__all__ = [
    "Settings",
    "get_settings",
    "Jurisdiction",
    "DocumentType",
    "LegalStatus",
    "EvidenceLevel",
    "LEGAL_DISCLAIMER",
]
