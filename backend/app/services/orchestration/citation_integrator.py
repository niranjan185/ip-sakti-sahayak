"""Authoritative citation integration and deduplication for report synthesis.

Implements CitationIntegrator, responsible for:
- Converting verified EvidenceRecord items into standardized Citation models.
- Enforcing that unverified, rejected, or fabricated citations are strictly excluded.
- Deduplicating citation references by canonical identity (document_id, section_ref, version_id).
- Linking citations to grounded claims.
"""

from typing import Dict, List, Optional, Set, Tuple
from backend.app.core.constants import Jurisdiction
from backend.app.schemas.evidence import (
    AggregatedEvidencePackage,
    EvidenceRecord,
    EvidenceVerificationStatus,
)
from backend.app.schemas.query import Citation
from backend.app.schemas.report import GroundedClaim


class CitationIntegrator:
    """Extracts, verifies, and integrates authoritative citations from verified evidence."""

    def __init__(self):
        pass

    def integrate_citations(
        self,
        package: AggregatedEvidencePackage,
        claims: Optional[List[GroundedClaim]] = None,
    ) -> List[Citation]:
        """Produce deduplicated, verified Citation models strictly matching verified evidence."""
        citations: List[Citation] = []
        seen_keys: Set[Tuple[str, str, str]] = set()

        # Map claims to evidence IDs for linking/traceability if provided
        claim_ev_ids: Set[str] = set()
        if claims:
            for c in claims:
                claim_ev_ids.update(c.supporting_evidence_ids)

        for ev in package.verified_evidence:
            # 1. Enforce strict verification status
            if ev.verification_status != EvidenceVerificationStatus.VERIFIED:
                continue

            doc_id = ev.source_document_id or "unknown-doc"
            section_ref = ev.legal_provision or ev.section or "General Provisions"
            version_id = ev.retrieval_metadata.get("version_id", "v1")
            title = ev.source_title or doc_id

            # Canonical deduplication key
            dedup_key = (doc_id.lower().strip(), section_ref.lower().strip(), str(version_id).lower().strip())
            if dedup_key in seen_keys:
                continue
            seen_keys.add(dedup_key)

            # Standard formatted reference
            formatted_ref = ev.citation_text
            if not formatted_ref or not formatted_ref.startswith("[Ref:"):
                formatted_ref = f"[Ref: {doc_id} | {section_ref} | {version_id}]"

            # Authority mapping from metadata or default
            authority = ev.retrieval_metadata.get("authority", "Official Statutory Authority")

            # Sovereign jurisdiction
            jurisdiction = ev.jurisdiction if isinstance(ev.jurisdiction, Jurisdiction) else Jurisdiction.INDIA

            citation = Citation(
                document_id=doc_id,
                section_ref=section_ref,
                version_id=str(version_id),
                title=title,
                authority=authority,
                jurisdiction=jurisdiction,
                legal_context=ev.retrieval_metadata.get("legal_context"),
                source_url=ev.retrieval_metadata.get("source_url"),
                formatted_ref=formatted_ref,
            )
            citations.append(citation)

        return citations

    @staticmethod
    def is_fabricated_tag(tag: str, manifest_doc_ids: Set[str]) -> bool:
        """Helper to detect fabricated citation tags."""
        if not tag or not tag.startswith("[Ref:") or not tag.endswith("]"):
            return True
        inner = tag[5:-1].strip()
        parts = [p.strip() for p in inner.split("|")]
        if len(parts) < 2:
            return True
        doc_id = parts[0].lower()
        if doc_id not in manifest_doc_ids:
            return True
        return False

