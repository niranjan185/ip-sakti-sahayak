"""Safe abstention and evidence indicator evaluation service.

Implements multi-factor safe abstention policies specified in ARCHITECTURE.md Section 5:
1. Unresolved or ambiguous jurisdiction.
2. Inadequate retrieval relevance or empty corpus match.
3. Out-of-corpus / out-of-domain inquiries.
4. Citation verification failures (unbacked statutory references).
5. Claim-evidence alignment failures (unsupported or contradicted assertions).
6. Inadequate source authority (e.g., relying solely on narrative press releases
   when formal statutory provisions are required).
"""

import re
from typing import List, Optional, Union
from backend.app.core.constants import DocumentType, EvidenceLevel, Jurisdiction, JurisdictionMode
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.schemas.verification import (
    AbstentionDecision,
    AlignmentStatus,
    AtomicClaim,
    CitationVerificationResult,
)
from backend.app.services.retrieval.query_framing import QueryCategory, QueryFraming


class SafeAbstentionService:
    """Evaluates multi-factor evidence adequacy and triggers safe abstention."""

    # Out-of-domain signals clearly outside Ayurvedic IPR, Traditional Knowledge, ABS, and Drug Regulation
    OUT_OF_DOMAIN_PATTERNS = [
        re.compile(
            r"\b(income\s+tax|gst\s+return|motor\s+vehicles?|traffic|challans?|helmets?|"
            r"homicide|murder|divorce|custody|real\s+estate|crypto|stock\s+market|"
            r"maritime|unclos|vessel\s+navigation|zoning|tenant\s+protection)\b",
            re.IGNORECASE,
        ),
    ]

    def evaluate_abstention(
        self,
        query: str,
        retrieved_chunks: List[RetrievedChunk],
        jurisdiction: Optional[Union[Jurisdiction, JurisdictionMode, str]],
        claims: Optional[List[AtomicClaim]] = None,
        citation_result: Optional[CitationVerificationResult] = None,
        framing: Optional[QueryFraming] = None,
    ) -> AbstentionDecision:
        """Evaluate whether the assistant must safely abstain from providing substantive guidance.

        Treats vector similarity as a retrieval signal rather than a sole confidence threshold.
        """
        clean_query = query.strip()

        # Trigger 1: Unresolved or ambiguous jurisdiction
        if jurisdiction is None:
            return AbstentionDecision(
                should_abstain=True,
                reason="Jurisdiction is ambiguous or unspecified. Please specify whether your inquiry concerns Indian domestic law, International frameworks, or Comparative analysis.",
                missing_evidence_type="Explicit Jurisdictional Context",
                evidence_indicator=EvidenceLevel.ABSTAIN,
            )

        jur_val = jurisdiction.value if hasattr(jurisdiction, "value") else str(jurisdiction)
        valid_modes = {m.value for m in JurisdictionMode}
        if jur_val not in valid_modes:
            return AbstentionDecision(
                should_abstain=True,
                reason=f"Jurisdiction '{jurisdiction}' is not supported. Supported options are INDIA, INTERNATIONAL, and COMPARATIVE.",
                missing_evidence_type="Supported Jurisdictional Context",
                evidence_indicator=EvidenceLevel.ABSTAIN,
            )

        # Trigger 2: Out of domain inquiry
        if any(p.search(clean_query) for p in self.OUT_OF_DOMAIN_PATTERNS):
            return AbstentionDecision(
                should_abstain=True,
                reason="Inquiry falls outside the curated domain of Ayurvedic IPR, traditional knowledge, access and benefit sharing (ABS), and drug/cosmetic regulation.",
                missing_evidence_type="In-Scope Domain Corpus",
                evidence_indicator=EvidenceLevel.ABSTAIN,
            )

        # Trigger 3: Empty retrieval
        if not retrieved_chunks:
            if jur_val == JurisdictionMode.COMPARATIVE.value:
                return AbstentionDecision(
                    should_abstain=True,
                    reason="No authoritative legal or regulatory sources in either Indian domestic law or international frameworks were found to address this comparative inquiry.",
                    missing_evidence_type="Comparative Statutory and Treaty Chunks",
                    evidence_indicator=EvidenceLevel.ABSTAIN,
                )
            elif jur_val == JurisdictionMode.INTERNATIONAL.value:
                return AbstentionDecision(
                    should_abstain=True,
                    reason="No authoritative international instruments or foreign regulatory sources in the curated corpus were found to address this inquiry.",
                    missing_evidence_type="International Legal Chunks",
                    evidence_indicator=EvidenceLevel.ABSTAIN,
                )
            else:
                return AbstentionDecision(
                    should_abstain=True,
                    reason="No authoritative legal or regulatory sources in the curated corpus were found to address this inquiry.",
                    missing_evidence_type="Statutory Legal Chunks",
                    evidence_indicator=EvidenceLevel.ABSTAIN,
                )

        top_score = max(c.score for c in retrieved_chunks)

        # Trigger 4: Unindexed regimes and missing evidence
        if re.search(r"\b(geographical\s+indications?|gi\s+act)\b", clean_query, re.IGNORECASE):
            return AbstentionDecision(
                should_abstain=True,
                reason="The curated corpus does not currently include the Geographical Indications of Goods Act or related regulatory instruments.",
                missing_evidence_type="Geographical Indications of Goods (Registration and Protection) Act, 1999",
                evidence_indicator=EvidenceLevel.ABSTAIN,
            )
        if re.search(r"\b(copyright\s+act)\b", clean_query, re.IGNORECASE):
            return AbstentionDecision(
                should_abstain=True,
                reason="The curated corpus does not currently include the Copyright Act.",
                missing_evidence_type="Copyright Act, 1957",
                evidence_indicator=EvidenceLevel.ABSTAIN,
            )
        if re.search(r"\b(plant\s+varieties?|ppvfr)\b", clean_query, re.IGNORECASE):
            return AbstentionDecision(
                should_abstain=True,
                reason="The curated corpus does not currently include the Protection of Plant Varieties and Farmers' Rights Act.",
                missing_evidence_type="Protection of Plant Varieties and Farmers' Rights Act, 2001",
                evidence_indicator=EvidenceLevel.ABSTAIN,
            )
        if re.search(r"\b(fda\s+botanical|us\s+fda\s+botanical|botanical\s+drug\s+development\s+guidance)\b", clean_query, re.IGNORECASE):
            return AbstentionDecision(
                should_abstain=True,
                reason="The curated corpus does not currently include the US FDA Botanical Drug Development Guidance (2016).",
                missing_evidence_type="US FDA Botanical Drug Development Guidance (2016)",
                evidence_indicator=EvidenceLevel.ABSTAIN,
            )
        if re.search(r"\b(directive\s+2004/24/ec|2004/24/ec|traditional\s+herbal\s+medicinal\s+products\s+directive)\b", clean_query, re.IGNORECASE):
            return AbstentionDecision(
                should_abstain=True,
                reason="The curated corpus does not currently include EU Directive 2004/24/EC on Traditional Herbal Medicinal Products.",
                missing_evidence_type="EU Directive 2004/24/EC",
                evidence_indicator=EvidenceLevel.ABSTAIN,
            )

        if top_score < 0.65:
            return AbstentionDecision(
                should_abstain=True,
                reason="The available corpus does not contain sufficiently relevant legal provisions to address this specific inquiry.",
                missing_evidence_type="Relevant Statutory Provisions",
                evidence_indicator=EvidenceLevel.ABSTAIN,
            )

        # Trigger 4b: Retrieved chunks lack lexical/topical grounding for query subject matter
        stop_words = {
            "what", "which", "where", "when", "who", "whom", "how", "why", "can",
            "the", "and", "for", "are", "under", "with", "from", "that", "this",
            "provision", "provisions", "requirement", "requirements", "regulation",
            "regulations", "rule", "rules", "act", "acts", "law", "legal", "india",
            "indian", "section", "clause", "sub", "order", "state", "such", "allow",
            "allows", "does", "have", "been"
        }
        query_words = [w for w in re.findall(r"\b[a-zA-Z]{3,}\b", clean_query.lower()) if w not in stop_words]
        if query_words:
            top_3_text = " ".join(f"{c.metadata.title} {c.metadata.section_ref} {c.content}".lower() for c in retrieved_chunks[:3])
            has_term_overlap = any(w in top_3_text for w in query_words)
            if not has_term_overlap:
                return AbstentionDecision(
                    should_abstain=True,
                    reason=f"The retrieved provisions do not contain sufficient topical evidence regarding '{clean_query}'. The curated corpus does not provide sufficient evidence to address this inquiry.",
                    missing_evidence_type="Topically Relevant Statutory Chunks",
                    evidence_indicator=EvidenceLevel.ABSTAIN,
                )

        # Trigger 5: Source authority inadequacy
        # If the inquiry requires formal statutory or regulatory guidance, but top retrieved chunks are exclusively secondary narrative press releases
        top_chunks = retrieved_chunks[:3]
        top_all_narrative = all(c.is_ambiguous_structure or "narrative" in c.structure_type.lower() for c in top_chunks)
        has_primary_legal = any(
            c.metadata.document_type in [DocumentType.STATUTE, DocumentType.RULE, DocumentType.REGULATION]
            and not c.is_ambiguous_structure
            and "narrative" not in c.structure_type.lower()
            for c in top_chunks
        )
        if top_all_narrative and not has_primary_legal and framing and framing.primary_category in [
            QueryCategory.ELIGIBILITY_PATENTABILITY,
            QueryCategory.AUTHORITY_INSTITUTION,
            QueryCategory.LABELLING_REGULATORY,
            QueryCategory.PROCEDURE_APPLICATION,
            QueryCategory.PROVISION_DEFINITION,
        ]:
            return AbstentionDecision(
                should_abstain=True,
                reason="Only secondary informational or narrative press releases were retrieved, whereas formal regulatory or statutory guidance requires gazetted primary legislation or rules.",
                missing_evidence_type="Gazetted Primary Regulation / Act",
                evidence_indicator=EvidenceLevel.ABSTAIN,
            )

        # Trigger 6: Contradicted substantive claims
        if claims:
            contradicted = [c for c in claims if c.alignment_status == AlignmentStatus.CONTRADICTED]
            if contradicted:
                reasons = "; ".join(c.missing_evidence for c in contradicted if c.missing_evidence)
                return AbstentionDecision(
                    should_abstain=True,
                    reason=f"The draft response generated claims that directly contradict statutory provisions: {reasons}",
                    missing_evidence_type="Accurate Entailed Claims",
                    evidence_indicator=EvidenceLevel.ABSTAIN,
                )

        # Trigger 7: Citation verification failure (unbacked or mismatched citations present)
        if citation_result and not citation_result.is_valid:
            if hasattr(citation_result, "mismatches") and citation_result.mismatches:
                details = "; ".join(f"{m.get('tag', '')}: {m.get('details', '')}" for m in citation_result.mismatches)
                reason_msg = f"Draft response emitted citations that failed verification: {details}"
            else:
                unbacked_str = ", ".join(citation_result.unbacked_citations)
                reason_msg = f"Draft response emitted citations that could not be verified against the retrieved context: {unbacked_str}"
            return AbstentionDecision(
                should_abstain=True,
                reason=reason_msg,
                missing_evidence_type="Verified Statutory and Treaty Citations",
                evidence_indicator=EvidenceLevel.ABSTAIN,
            )

        # Trigger 8: Substantive claim-evidence failure (majority of claims unsupported)
        if claims:
            unsupported = [c for c in claims if not c.is_supported]
            if len(unsupported) > (len(claims) / 2):
                return AbstentionDecision(
                    should_abstain=True,
                    reason="The majority of asserted claims lack direct textual support in the retrieved evidence.",
                    missing_evidence_type="Sufficient Evidence Chunks",
                    evidence_indicator=EvidenceLevel.ABSTAIN,
                )

        # Calculate calibrated evidence indicator when not abstaining
        has_primary_statute = any(c.metadata.document_type == DocumentType.STATUTE for c in retrieved_chunks)
        has_rules = any(c.metadata.document_type in [DocumentType.RULE, DocumentType.REGULATION] for c in retrieved_chunks)
        has_treaty = any(c.metadata.document_type == DocumentType.TREATY for c in retrieved_chunks)
        has_primary = has_primary_statute or has_treaty

        if jur_val == JurisdictionMode.COMPARATIVE.value:
            has_india = any(c.metadata.jurisdiction == Jurisdiction.INDIA for c in retrieved_chunks)
            has_intl = any(c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL for c in retrieved_chunks)
            if has_india and has_intl:
                if has_primary and top_score >= 0.85:
                    indicator = EvidenceLevel.HIGH
                else:
                    indicator = EvidenceLevel.MEDIUM
            else:
                # Partial comparative evidence (gap on one side)
                indicator = EvidenceLevel.MEDIUM if top_score >= 0.75 else EvidenceLevel.LOW
        else:
            if has_primary and top_score >= 0.85:
                indicator = EvidenceLevel.HIGH
            elif (has_primary or has_rules) and top_score >= 0.75:
                indicator = EvidenceLevel.MEDIUM
            else:
                indicator = EvidenceLevel.LOW

        return AbstentionDecision(
            should_abstain=False,
            reason=None,
            missing_evidence_type=None,
            evidence_indicator=indicator,
        )
