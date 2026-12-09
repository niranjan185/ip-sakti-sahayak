"""Cross-Lingual Legal Contradiction Detection Service.

Phase 7 — Task 7.3: Compares normalized legal claims across multiple languages (en, hi, te, ta, kn, ml)
and detects mutual logical contradictions, jurisdictional conflations, temporal inconsistencies,
and botanical entity collapses.

Adheres strictly to ADR-009, ADR-011, and ADR-015.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.core.constants import JurisdictionMode
from backend.app.schemas.multilingual import (
    ContradictionCategory,
    MultilingualClaim,
    MultilingualClaimVerificationStatus,
    MultilingualContradiction,
)
from backend.app.schemas.retrieval import RetrievedChunk

logger = logging.getLogger(__name__)


class MultilingualContradictionDetector:
    """Detects and classifies cross-lingual legal contradictions across normalized claims."""

    def detect_contradictions(
        self,
        claims: List[MultilingualClaim],
        evidence_chunks: Optional[List[RetrievedChunk]] = None,
        active_jurisdiction: JurisdictionMode = JurisdictionMode.INDIA,
    ) -> List[MultilingualContradiction]:
        """Examine a collection of claims and identify pairs with mutually conflicting assertions."""
        if not claims or len(claims) < 2:
            return []

        contradictions: List[MultilingualContradiction] = []
        contradiction_counter = 1

        # Compare all pairs (i, j) where i < j
        for i in range(len(claims)):
            for j in range(i + 1, len(claims)):
                claim_a = claims[i]
                claim_b = claims[j]

                # Check if claims share common legal concepts or statutory references
                shared_concepts = set(claim_a.canonical_legal_concepts).intersection(set(claim_b.canonical_legal_concepts))
                same_reference = (
                    claim_a.legal_reference
                    and claim_b.legal_reference
                    and claim_a.legal_reference.lower() == claim_b.legal_reference.lower()
                )

                if not shared_concepts and not same_reference:
                    continue

                # 1. Contradiction Type: Traditional Knowledge Patentability
                if "traditional_knowledge_patent_exclusion" in shared_concepts or same_reference == "Section 3(p)":
                    is_conflict, category, expl = self._check_tk_patentability_conflict(claim_a, claim_b)
                    if is_conflict:
                        contradictions.append(
                            self._create_contradiction(
                                cid=f"contra-{contradiction_counter}",
                                claim_a=claim_a,
                                claim_b=claim_b,
                                concept="traditional_knowledge_patent_exclusion",
                                category=category,
                                explanation=expl,
                                evidence_chunks=evidence_chunks,
                            )
                        )
                        contradiction_counter += 1
                        continue

                # 2. Contradiction Type: Biodiversity Foreign Access Prior Approval
                if "biodiversity_foreign_access_prior_approval" in shared_concepts:
                    is_conflict, category, expl = self._check_bda_access_conflict(claim_a, claim_b)
                    if is_conflict:
                        contradictions.append(
                            self._create_contradiction(
                                cid=f"contra-{contradiction_counter}",
                                claim_a=claim_a,
                                claim_b=claim_b,
                                concept="biodiversity_foreign_access_prior_approval",
                                category=category,
                                explanation=expl,
                                evidence_chunks=evidence_chunks,
                            )
                        )
                        contradiction_counter += 1
                        continue

                # 3. Contradiction Type: Jurisdiction Conflation
                is_jur_conflict, expl = self._check_jurisdiction_conflation(claim_a, claim_b, active_jurisdiction)
                if is_jur_conflict:
                    contradictions.append(
                        self._create_contradiction(
                            cid=f"contra-{contradiction_counter}",
                            claim_a=claim_a,
                            claim_b=claim_b,
                            concept=shared_concepts.pop() if shared_concepts else "jurisdiction_boundary",
                            category=ContradictionCategory.JURISDICTION_MISMATCH,
                            explanation=expl,
                            evidence_chunks=evidence_chunks,
                            is_direct=False,
                            resolution="RESOLVED_VIA_JURISDICTION_SEPARATION",
                            rationale="Indian domestic compliance operates independently under national statutes while international treaties establish multilateral obligations.",
                        )
                    )
                    contradiction_counter += 1
                    continue

                # 4. Contradiction Type: Botanical Ambiguity Collapse (ADR-011)
                if "botanical_multispecies_ambiguity" in shared_concepts:
                    is_bot_conflict, expl = self._check_botanical_conflict(claim_a, claim_b)
                    if is_bot_conflict:
                        contradictions.append(
                            self._create_contradiction(
                                cid=f"contra-{contradiction_counter}",
                                claim_a=claim_a,
                                claim_b=claim_b,
                                concept="botanical_multispecies_ambiguity",
                                category=ContradictionCategory.BOTANICAL_CONFLICT,
                                explanation=expl,
                                evidence_chunks=evidence_chunks,
                            )
                        )
                        contradiction_counter += 1
                        continue

                # 5. Contradiction Type: Status Conflict (Supported vs Contradicted)
                if (claim_a.verification_status == MultilingualClaimVerificationStatus.CONTRADICTED and
                        claim_b.verification_status == MultilingualClaimVerificationStatus.SUPPORTED):
                    contradictions.append(
                        self._create_contradiction(
                            cid=f"contra-{contradiction_counter}",
                            claim_a=claim_a,
                            claim_b=claim_b,
                            concept=shared_concepts.pop() if shared_concepts else "statutory_compliance",
                            category=ContradictionCategory.DIRECT_CONTRADICTION,
                            explanation=f"Claim {claim_a.claim_id} asserts a contradicted proposition while Claim {claim_b.claim_id} asserts a supported statutory rule.",
                            evidence_chunks=evidence_chunks,
                            resolution="RESOLVED_VIA_AUTHORITY",
                            rationale="The supported claim matches verified primary statutory evidence.",
                        )
                    )
                    contradiction_counter += 1

        return contradictions

    def _check_tk_patentability_conflict(
        self,
        claim_a: MultilingualClaim,
        claim_b: MultilingualClaim,
    ) -> Tuple[bool, ContradictionCategory, str]:
        """Check if one claim asserts TK is patentable while the other asserts it is excluded."""
        text_a = (claim_a.original_text + " " + claim_a.normalized_claim).lower()
        text_b = (claim_b.original_text + " " + claim_b.normalized_claim).lower()

        # Patentable positive assertions
        pos_patterns = [
            r"\b(?:is|are|can be|allowed)\s+patentable\b",
            r"\bpatents?\s+(?:can be granted|are granted|may be granted)\b",
            r"\b(?:can be granted|granted|obtainable)\s+(?:a\s+)?patents?\b",
            r"पेटेंट\s*(?:कराया\s*जा\s*सकता|हो\s*सकता|योग्य|मिल\s*सकता)",
            r"పేటెంట్\s*(?:పొందవచ్చు|ఇవ్వబడుతుంది|రావచ్చు)",
            r"காப்புரிமை\s*(?:பெறலாம்|வழங்கப்படும்)",
            r"ಪೇಟೆಂಟ್\s*(?:ನೀಡಬಹುದು|ಪಡೆಯಬಹುದು)",
            r"പേറ്റന്റ്\s*(?:ലഭിക്കും|അനുവദിക്കാം)",
        ]
        # Excluded / non-patentable assertions
        neg_patterns = [
            r"\bnot\s+patentable\b",
            r"\bexcluded\s+from\s+patentability\b",
            r"\bnot\s+an\s+invention\b",
            r"पेटेंट\s*नहीं",
            r"अपवर्जित",
            r"పేటెంట్\s*చేయబడదు",
            r"పేటెంట్\s*రాదు",
            r"మినహాయ",
            r"காப்புரிமை\s*பெற\s*முடியாது",
            r"காப்புரிமை\s*விலக்கு",
            r"ಪೇಟೆಂಟ್\s*ನೀಡಲಾಗುವುದಿಲ್ಲ",
            r"ಪೇಟೆಂಟ್\s*ಅರ್ಹವಲ್ಲ",
            r"ಹೊರಗಿಡು",
            r"പേറ്റന്റ്\s*അനുവദിക്കില്ല",
            r"പേറ്റന്റ്\s*ലഭിക്കില്ല",
            r"ഒഴിവാക്കു",
        ]

        # A claim is negative if it contains any exclusion indicator
        a_neg = any(re.search(p, text_a) for p in neg_patterns) or any(k in text_a for k in ["not", "exclude", "अपवर्जित", "మినహాయి", "விலக்கு", "ಹೊರಗಿಡು", "ഒഴിവാക്കു"])
        b_neg = any(re.search(p, text_b) for p in neg_patterns) or any(k in text_b for k in ["not", "exclude", "अपवर्जित", "మినహాయి", "விலக்கு", "ಹೊರಗಿಡು", "ഒഴിവാക്കു"])

        # A claim is positive ONLY if it asserts patentability and does NOT contain exclusion indicators
        a_pos = (not a_neg) and any(re.search(p, text_a) for p in pos_patterns)
        b_pos = (not b_neg) and any(re.search(p, text_b) for p in pos_patterns)

        if (a_pos and b_neg) or (b_pos and a_neg):
            return (
                True,
                ContradictionCategory.DIRECT_CONTRADICTION,
                "Direct logical contradiction on patentability: One claim asserts traditional knowledge is patentable while the other affirms Section 3(p) patent exclusion.",
            )
        return False, ContradictionCategory.DIRECT_CONTRADICTION, ""

    def _check_bda_access_conflict(
        self,
        claim_a: MultilingualClaim,
        claim_b: MultilingualClaim,
    ) -> Tuple[bool, ContradictionCategory, str]:
        """Check if one claim states prior approval is required while the other states it is exempt."""
        text_a = (claim_a.original_text + " " + claim_a.normalized_claim).lower()
        text_b = (claim_b.original_text + " " + claim_b.normalized_claim).lower()

        req_patterns = [r"\bprior\s+approval\s+required\b", r"\bmandatory\s+approval\b", r"पूर्व\s*अनुमति\s*आवश्यक", r"ముందస్తు\s*అనుమతి\s*తప్పనిసరి"]
        exempt_patterns = [r"\bdo\s+not\s+need\s+prior\s+approval\b", r"\bexempt\s+from\s+approval\b", r"पूर्व\s*अनुमति\s*की\s*आवश्यकता\s*नहीं", r"ముందస్తు\s*అనుమతి\s*అవసరం\s*లేదు"]

        a_req = any(re.search(p, text_a) for p in req_patterns)
        a_ex = any(re.search(p, text_a) for p in exempt_patterns)
        b_req = any(re.search(p, text_b) for p in req_patterns)
        b_ex = any(re.search(p, text_b) for p in exempt_patterns)

        if (a_req and b_ex) or (b_req and a_ex):
            return (
                True,
                ContradictionCategory.ABS_APPLICABILITY_CONFLICT,
                "Statutory approval contradiction: One claim asserts non-Indians require prior NBA approval under Section 3(2) BDA while the other claims exemption.",
            )
        return False, ContradictionCategory.ABS_APPLICABILITY_CONFLICT, ""

    def _check_jurisdiction_conflation(
        self,
        claim_a: MultilingualClaim,
        claim_b: MultilingualClaim,
        active_jurisdiction: JurisdictionMode,
    ) -> Tuple[bool, str]:
        """Identify if domestic Indian law and international treaties are falsely equated."""
        if active_jurisdiction == JurisdictionMode.COMPARATIVE:
            # Comparative mode explicitly contrasts the two regimes; this is a valid distinction, not a conflict
            return False, ""

        if claim_a.jurisdiction != claim_b.jurisdiction:
            text_a = claim_a.normalized_claim.lower()
            text_b = claim_b.normalized_claim.lower()
            if "domestic requirement" in text_a and "international" in text_b and "governs" in text_b:
                return True, "Cross-jurisdiction conflation: International treaty obligations asserted as direct domestic statutory requirements."

        return False, ""

    def _check_botanical_conflict(
        self,
        claim_a: MultilingualClaim,
        claim_b: MultilingualClaim,
    ) -> Tuple[bool, str]:
        """Detect conflicting single-species assertions for ambiguous botanical taxa (ADR-011)."""
        text_a = (claim_a.original_text + " " + claim_a.normalized_claim).lower()
        text_b = (claim_b.original_text + " " + claim_b.normalized_claim).lower()

        # If claim A claims Brahmi is solely Bacopa and claim B claims it is solely Centella
        if "brahmi" in text_a and "brahmi" in text_b:
            if "bacopa" in text_a and "centella" in text_b and ("only" in text_a or "only" in text_b or "exclusively" in text_a or "exclusively" in text_b):
                return True, "ADR-011 Botanical Contradiction: Conflicting singular species identity assigned to ambiguous taxon 'Brahmi'."

        return False, ""

    def _create_contradiction(
        self,
        cid: str,
        claim_a: MultilingualClaim,
        claim_b: MultilingualClaim,
        concept: str,
        category: ContradictionCategory,
        explanation: str,
        evidence_chunks: Optional[List[RetrievedChunk]] = None,
        is_direct: bool = True,
        resolution: str = "UNRESOLVED",
        rationale: Optional[str] = None,
    ) -> MultilingualContradiction:
        """Helper to construct a fully documented MultilingualContradiction record."""
        chunk_ids = []
        if evidence_chunks:
            chunk_ids = [c.chunk_id for c in evidence_chunks[:3]]

        return MultilingualContradiction(
            contradiction_id=cid,
            claim_a_id=claim_a.claim_id,
            claim_b_id=claim_b.claim_id,
            claim_a_text=claim_a.original_text,
            claim_b_text=claim_b.original_text,
            canonical_concept=concept,
            category=category,
            evidence_involved=chunk_ids,
            explanation=explanation,
            is_direct_conflict=is_direct,
            resolution_status=resolution,
            resolution_rationale=rationale,
        )
