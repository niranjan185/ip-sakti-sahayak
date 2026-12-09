"""Schemas for claim extraction, claim-to-evidence alignment, and citation verification.

Implements the two-tier verification architecture specified in ARCHITECTURE.md Section 4:
1. Claim-Evidence Alignment: Verifying that each asserted proposition is semantically entailed by evidence.
2. Citation Verification: Verifying that statutory citations match retrieved chunk metadata IDs.
"""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.core.constants import EvidenceLevel, JurisdictionMode
from backend.app.schemas.query import Citation


class AlignmentStatus(str, Enum):
    """Semantic alignment status of a claim against provided evidence."""
    SUPPORTED = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    UNSUPPORTED = "unsupported"
    CONTRADICTED = "contradicted"


class AtomicClaim(BaseModel):
    """An atomic factual or legal assertion extracted from a draft answer."""
    claim_id: str = Field(..., description="Unique claim identifier within the draft")
    statement: str = Field(..., description="The atomic propositional statement")
    cited_refs: List[str] = Field(
        default_factory=list,
        description="List of citation tags associated with this claim"
    )
    alignment_status: AlignmentStatus = Field(
        default=AlignmentStatus.UNSUPPORTED,
        description="Evaluation of evidentiary entailment"
    )
    is_supported: bool = Field(
        default=False,
        description="Whether the claim is semantically entailed by retrieved evidence"
    )
    supporting_chunk_ids: List[str] = Field(
        default_factory=list,
        description="Chunk IDs providing positive evidentiary support"
    )
    missing_evidence: Optional[str] = Field(
        default=None,
        description="Description of evidentiary gaps if unsupported or partially supported"
    )
    claim_jurisdiction: Optional[JurisdictionMode] = Field(
        default=None,
        description="Jurisdictional regime or comparative focus of the claim"
    )
    context_mismatch: bool = Field(
        default=False,
        description="True if the claim conflates or improperly bridges legal jurisdictions"
    )
    notes: Optional[str] = Field(
        default=None,
        description="Verification notes or discrepancy explanations"
    )


class CitationVerificationResult(BaseModel):
    """Outcome of citation cross-referencing against active context chunk IDs."""
    total_citations: int = Field(default=0)
    verified_citations: int = Field(default=0)
    unbacked_citations: List[str] = Field(
        default_factory=list,
        description="Citations present in text but absent from retrieved chunk metadata"
    )
    is_valid: bool = Field(
        default=True,
        description="True if all emitted citations match retrieved chunk provenance"
    )
    citations: List[Citation] = Field(
        default_factory=list,
        description="Verified structured Citation objects corresponding to valid citation tags"
    )
    mismatches: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Audit of citation verification rejections and reasons"
    )


class AbstentionDecision(BaseModel):
    """Decision object governing whether safe abstention is triggered."""
    should_abstain: bool = Field(
        default=False,
        description="True if safe abstention is triggered"
    )
    reason: Optional[str] = Field(
        default=None,
        description="Evidentiary, jurisdictional, or scope reason for abstaining"
    )
    missing_evidence_type: Optional[str] = Field(
        default=None,
        description="Type or domain of missing authoritative evidence required"
    )
    evidence_indicator: EvidenceLevel = Field(
        default=EvidenceLevel.ABSTAIN,
        description="Resulting evidence level (High, Medium, Low, Abstain)"
    )
