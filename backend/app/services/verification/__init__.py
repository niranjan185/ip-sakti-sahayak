"""Verification module: citation checking, claim alignment, and safe abstention."""

from backend.app.services.verification.citation import CitationVerifier
from backend.app.services.verification.claim_alignment import ClaimAlignmentVerifier
from backend.app.services.verification.abstention import SafeAbstentionService

__all__ = [
    "CitationVerifier",
    "ClaimAlignmentVerifier",
    "SafeAbstentionService",
]
