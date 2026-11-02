"""Schemas for user query intake, retrieval contexts, and structured responses."""

from typing import List, Optional
from pydantic import BaseModel, Field

from backend.app.core.constants import EvidenceLevel, Jurisdiction, LEGAL_DISCLAIMER
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata


class QueryRequest(BaseModel):
    """Incoming user query payload."""
    query: str = Field(
        ...,
        min_length=3,
        description="The user's legal, IPR, traditional knowledge, or regulatory question"
    )
    jurisdiction: Optional[Jurisdiction] = Field(
        default=None,
        description="Explicit jurisdiction boundary ('INDIA' or 'INTERNATIONAL'). If omitted, inferred or prompted."
    )
    product_category: Optional[str] = Field(
        default=None,
        description="Optional formulation category context provided by the user"
    )


class Citation(BaseModel):
    """A verified statutory or regulatory source reference."""
    document_id: str = Field(..., description="Canonical document identifier")
    section_ref: str = Field(..., description="Specific structural section, rule, or article reference")
    version_id: str = Field(..., description="Document amendment/version identifier")
    title: str = Field(..., description="Official document title")
    authority: str = Field(..., description="Issuing statutory authority")
    source_url: Optional[str] = Field(default=None, description="Canonical source URL; null if unverified")
    formatted_ref: str = Field(
        ...,
        description="Standardized citation string: [Ref: <document_id> | <section_ref> | <version_id>]"
    )


class QueryResponse(BaseModel):
    """Structured response for substantive guidance or safe abstention."""
    query: str = Field(..., description="The original query")
    jurisdiction: Jurisdiction = Field(..., description="Active jurisdiction boundary")
    answer: str = Field(..., description="Source-grounded guidance or abstention statement")
    citations: List[Citation] = Field(
        default_factory=list,
        description="Traceable citations strictly matching retrieved context chunks"
    )
    evidence_indicator: EvidenceLevel = Field(
        ...,
        description="Qualitative evidence indicator (High, Medium, Low, Abstain)"
    )
    is_abstention: bool = Field(
        default=False,
        description="True if the system abstained due to insufficient evidence or domain boundaries"
    )
    applied_category: Optional[str] = Field(
        default=None,
        description="Preliminary product category applied for soft retrieval conditioning, if valid and supplied"
    )
    disclaimer: str = Field(
        default=LEGAL_DISCLAIMER,
        description="Mandatory statutory disclaimer"
    )
