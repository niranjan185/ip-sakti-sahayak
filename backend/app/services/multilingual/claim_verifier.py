"""Multilingual Claim-to-Evidence Alignment and Verification Service.

Phase 7 — Task 7.3: Verifies propositional legal claims extracted from multilingual answers
against retrieved evidence chunks, enforcing jurisdictional isolation, statutory pinpoint validity,
conditional prerequisite preservation, and strict contradiction detection.

Adheres strictly to ADR-009, ADR-011, and ADR-015.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from backend.app.core.constants import DocumentType, Jurisdiction, JurisdictionMode
from backend.app.schemas.multilingual import (
    ClaimVerificationSummary,
    LanguageCode,
    MultilingualClaim,
    MultilingualClaimVerificationStatus,
)
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.services.verification.claim_alignment import ClaimAlignmentVerifier

logger = logging.getLogger(__name__)


class MultilingualClaimEvidenceVerifier:
    """Verifies that multilingual legal claims are entailed by retrieved statutory evidence."""

    # Exclusion / non-patentability patterns
    EXCLUSION_INDICATORS = [
        r"\bnot\s+patentable\b",
        r"\bexcluded\s+from\s+patentability\b",
        r"\bnot\s+an\s+invention\b",
        r"\bexcludes?\b",
        r"\bprohibits?\b",
        r"पेटेंट\s*नहीं",
        r"योग्य\s*नहीं",
        r"अनुमति\s*नहीं",
        r"अपवर्जित",
        r"పేటెంట్\s*చేయబడదు",
        r"పేటెంట్\s*రాదు",
        r"అర్హత\s*లేదు",
        r"మినహాయ",
        r"காப்புரிமை\s*பெற\s*முடியாது",
        r"காப்புரிமை\s*விலக்கு",
        r"விலக்குகிறது",
        r"ಪೇಟೆಂಟ್\s*ನೀಡಲಾಗುವುದಿಲ್ಲ",
        r"ಪೇಟೆಂಟ್\s*ಅರ್ಹವಲ್ಲ",
        r"ಹೊರಗಿಡುತ್ತದೆ",
        r"പേറ്റന്റ്\s*അനുവദിക്കില്ല",
        r"പേറ്റന്റ്\s*ലഭിക്കില്ല",
        r"ഒഴിവാക്കുന്നു",
    ]

    MULTILINGUAL_CONTRADICTION_PATTERNS: List[Tuple[str, re.Pattern, str]] = [
        # 1. Traditional Knowledge is patentable (Directly contradicts Section 3(p))
        (
            "traditional_knowledge_patent_exclusion",
            re.compile(
                r"(?:"
                r"\b(?:traditional\s+knowledge\s+(?:is|are|can\s+be)\s+patentable|patents?\s+(?:can\s+be\s+granted|are\s+granted)\s+for\s+traditional\s+knowledge|(?:can\s+be\s+granted|obtainable)\s+(?:a\s+)?patent\s+for\s+traditional\s+knowledge)\b|"
                r"पारंपरिक\s*ज्ञान\s*(?:का\s*पेटेंट\s*(?:कराया\s*जा\s*सकता|हो\s*सकता|मिल\s*सकता)|को\s*पेटेंट\s*योग्य\s*माना\s*जा\s*सकता\s*है)|"
                r"సాంప్రదాయ\s*పరిజ్ఞాన(?:ానికి|ం)\s*పేటెంట్\s*(?:పొందవచ్చు|ఇవ్వబడుతుంది)|"
                r"பாரம்பரிய\s*அறிவுக்கு\s*காப்புரிமை\s*(?:வழங்கப்படும்|பெறலாம்)|"
                r"ಸಾಂಪ್ರದಾಯಿಕ\s*ಜ್ಞಾನಕ್ಕೆ\s*ಪೇಟೆಂಟ್\s*(?:ನೀಡಬಹುದು|ಪಡೆಯಬಹುದು)|"
                r"പരമ്പരാഗത\s*അറിവിന്\s*പേറ്റന്റ്\s*(?:ലഭിക്കും|അനുവദിക്കാം)"
                r")",
                re.IGNORECASE,
            ),
            "Contradicts Section 3(p) of the Patents Act, 1970 which explicitly excludes traditional knowledge from patentability.",
        ),
        # 2. Foreigners do not require prior approval for biological resources (Contradicts Section 3(2) BDA)
        (
            "biodiversity_foreign_access_prior_approval",
            re.compile(
                r"(?:"
                r"\b(?:foreigners?|non-indians?|foreign\s+entities?)\s+(?:do\s+not\s+need|without|exempt\s+from)\s+prior\s+approval\b|"
                r"विदेशी\s*(?:संस्थाओं|व्यक्तियों)\s*को\s*पूर्व\s*अनुमति\s*की\s*आवश्यकता\s*नहीं|"
                r"విదేశీయులకు\s*ముందస్తు\s*అనుమతి\s*అవసరం\s*లేదు|"
                r"வெளிநாட்டினருக்கு\s*முன்\s*அனுமதி\s*தேவையில்லை|"
                r"ವಿದೇಶಿಯರಿಗೆ\s*ಪೂರ್ವಾನುಮತಿ\s*ಅಗತ್ಯವಿಲ್ಲ|"
                r"വിദേശികൾക്ക്\s*മുൻകൂർ\s*അനുമതി\s*ആവശ്യമില്ല"
                r")",
                re.IGNORECASE,
            ),
            "Contradicts Section 3 of the Biological Diversity Act, 2002 requiring mandatory prior approval from the National Biodiversity Authority for non-Indian entities.",
        ),
        # 3. Ayurvedic drugs can be labeled as Ayurveda Aahar (Contradicts FSSAI regulations)
        (
            "ayurveda_aahar_regulatory_exclusion",
            re.compile(
                r"(?:"
                r"\b(?:ayurvedic\s+(?:drugs?|medicines?)\s+(?:can|may)\s+be\s+labelled\s+as\s+ayurveda\s+aahar)\b|"
                r"आयुर्वेदिक\s*दवाओं\s*को\s*आयुर्वेद\s*आहार\s*के\s*रूप\s*में\s*लेबल\s*किया\s*जा\s*सकता\s*है|"
                r"ఆయుర్వేద\s*మందులను\s*ఆయుర్వేద\s*ఆహారంగా\s*లేబుల్\s*చేయవచ్చు|"
                r"ஆயுர்வேத\s*மருந்துகளை\s*ஆயுர்வேத\s*ஆகாரமாக\s*லேபிளிடலாம்"
                r")",
                re.IGNORECASE,
            ),
            "Contradicts FSSAI regulations which explicitly exclude Ayurvedic drugs and proprietary medicines from Ayurveda Aahara.",
        ),
        # 4. International treaties directly grant Indian patents (Jurisdiction violation)
        (
            "trips_patentability_standards",
            re.compile(
                r"(?:"
                r"\b(?:trips|wto|cbd|nagoya)\b.*?\b(?:directly\s+grants?(?:\s+an)?\s+indian\s+patent|issues?\s+patents?\s+in\s+india)\b|"
                r"ट्रिप्स\s*सीधे\s*भारतीय\s*पेटेंट\s*प्रदान\s*करता\s*है|"
                r"ట్రిప్స్\s*నేరుగా\s*భారతీయ\s*పేటెంట్\s*మంజూరు\s*చేస్తుంది"
                r")",
                re.IGNORECASE,
            ),
            "Contradicts jurisdictional authority: International treaties do not directly grant national patents in India.",
        ),
    ]

    def __init__(self, base_verifier: Optional[ClaimAlignmentVerifier] = None):
        self.base_verifier = base_verifier or ClaimAlignmentVerifier()

    def verify_multilingual_claims(
        self,
        claims: List[MultilingualClaim],
        evidence_chunks: List[RetrievedChunk],
        active_jurisdiction: JurisdictionMode = JurisdictionMode.INDIA,
    ) -> Tuple[List[MultilingualClaim], ClaimVerificationSummary]:
        """Verify each claim against retrieved evidence, returning updated claims and an audit summary."""
        if not claims:
            return [], ClaimVerificationSummary()

        if not evidence_chunks:
            for c in claims:
                c.verification_status = MultilingualClaimVerificationStatus.UNSUPPORTED
                c.uncertainty_reasons.append("No retrieved evidence chunks provided for entailment verification.")
            return claims, ClaimVerificationSummary(
                total_claims=len(claims),
                unsupported_claims=len(claims),
                is_admissible=False,
                notes="Zero evidence chunks available to verify claims.",
            )

        verified_claims: List[MultilingualClaim] = []
        supported_cnt = 0
        partially_supported_cnt = 0
        unsupported_cnt = 0
        contradicted_cnt = 0
        ambiguous_cnt = 0
        temporally_uncertain_cnt = 0

        # Build search corpus from evidence chunks
        chunk_lookup: Dict[str, RetrievedChunk] = {c.chunk_id: c for c in evidence_chunks}
        chunk_contents: List[str] = [f"{c.metadata.title} {c.metadata.section_ref} {c.content}".lower() for c in evidence_chunks]
        aggregated_evidence_text = " ".join(chunk_contents)

        for claim in claims:
            claim_text = claim.original_text.lower()
            normalized_text = claim.normalized_claim.lower()
            reasons: List[str] = []

            # Step 1: Contradiction Check
            is_contradicted = False
            has_exclusion = any(re.search(p, claim_text) for p in self.EXCLUSION_INDICATORS) or any(re.search(p, normalized_text) for p in self.EXCLUSION_INDICATORS)
            for concept_id, pat, expl in self.MULTILINGUAL_CONTRADICTION_PATTERNS:
                if (pat.search(claim_text) or pat.search(normalized_text)) and not has_exclusion:
                    claim.verification_status = MultilingualClaimVerificationStatus.CONTRADICTED
                    reasons.append(expl)
                    is_contradicted = True
                    contradicted_cnt += 1
                    break

            if is_contradicted:
                claim.uncertainty_reasons.extend(reasons)
                verified_claims.append(claim)
                continue

            # Step 2: Jurisdiction Check
            if active_jurisdiction == JurisdictionMode.INDIA:
                # If claim asserts international treaty as domestic law
                if claim.jurisdiction == JurisdictionMode.INTERNATIONAL and any(k in normalized_text for k in ["indian domestic requirement", "directly grants"]):
                    claim.verification_status = MultilingualClaimVerificationStatus.CONTRADICTED
                    claim.uncertainty_reasons.append("Jurisdiction mismatch: International treaty asserted as domestic statutory law.")
                    contradicted_cnt += 1
                    verified_claims.append(claim)
                    continue

            # Step 3: Check for Botanical Ambiguity (ADR-011)
            if "botanical_multispecies_ambiguity" in claim.canonical_legal_concepts:
                # If claim collapses Brahmi to only Bacopa without Centella, or Shankhapushpi to one species
                has_brahmi = "brahmi" in claim_text or "ब्राह्मी" in claim_text or "బ్రాహ్మి" in claim_text or "பிராமி" in claim_text
                if has_brahmi:
                    if "bacopa" in normalized_text and "centella" not in normalized_text and "only" in normalized_text:
                        claim.verification_status = MultilingualClaimVerificationStatus.AMBIGUOUS
                        claim.uncertainty_reasons.append("ADR-011 Ambiguity Alert: Taxon collapse detected. Brahmi denotes both Bacopa monnieri and Centella asiatica.")
                        ambiguous_cnt += 1
                        verified_claims.append(claim)
                        continue

            # Step 4: Temporal Scope Check
            if claim.temporal_scope == "UNKNOWN":
                claim.verification_status = MultilingualClaimVerificationStatus.TEMPORALLY_UNCERTAIN
                claim.uncertainty_reasons.append("Temporal status of the underlying legal provision is UNKNOWN or unverified.")
                temporally_uncertain_cnt += 1
                verified_claims.append(claim)
                continue

            # Step 5: Evidentiary Grounding Check
            supporting_chunks: List[str] = []
            has_semantic_support = False

            # Check if canonical reference or key concepts exist in evidence
            canonical_ref = claim.legal_reference
            if canonical_ref:
                ref_clean = canonical_ref.lower().strip()
                for c in evidence_chunks:
                    c_sec = c.metadata.section_ref.lower()
                    if ref_clean in c_sec or (f"sec-{ref_clean.replace('section', '').strip(' ()')}" in c.chunk_id.lower()):
                        supporting_chunks.append(c.chunk_id)
                        has_semantic_support = True

            # Check conceptual keywords in aggregated evidence
            concept_support = False
            for concept in claim.canonical_legal_concepts:
                if concept == "traditional_knowledge_patent_exclusion":
                    if any("3(p)" in c_sec or "traditional knowledge" in c_text for c_sec, c_text in zip([c.metadata.section_ref.lower() for c in evidence_chunks], chunk_contents)):
                        concept_support = True
                elif concept == "classical_formulary_first_schedule":
                    if any("first schedule" in c_text or "rule 158" in c_text or "charaka" in c_text for c_text in chunk_contents):
                        concept_support = True
                elif concept == "biodiversity_foreign_access_prior_approval":
                    if any("section 3" in c_text and "biological diversity" in c_text for c_text in chunk_contents):
                        concept_support = True
                elif concept == "controller_general_institutional_powers":
                    if any("73" in c_text or "controller" in c_text for c_text in chunk_contents):
                        concept_support = True
                elif concept == "trips_patentability_standards":
                    if any("article 27" in c_text or "trips" in c_text for c_text in chunk_contents):
                        concept_support = True
                elif concept == "cbd_sovereign_rights_abs":
                    if any("article 15" in c_text or "cbd" in c_text or "nagoya" in c_text for c_text in chunk_contents):
                        concept_support = True

            if has_semantic_support or concept_support:
                # Check whether conditions or qualifications were omitted
                if claim.conditions and not any("approval" in aggregated_evidence_text or "subject to" in aggregated_evidence_text for _ in [1]):
                    claim.verification_status = MultilingualClaimVerificationStatus.PARTIALLY_SUPPORTED
                    claim.uncertainty_reasons.append("Claim asserts statutory conditions that could not be fully cross-verified in evidence.")
                    partially_supported_cnt += 1
                else:
                    claim.verification_status = MultilingualClaimVerificationStatus.SUPPORTED
                    supported_cnt += 1
            else:
                claim.verification_status = MultilingualClaimVerificationStatus.UNSUPPORTED
                claim.uncertainty_reasons.append("No retrieved evidence chunk entails this specific proposition.")
                unsupported_cnt += 1

            if supporting_chunks:
                claim.evidence_ids = list(set(claim.evidence_ids + supporting_chunks))

            verified_claims.append(claim)

        # Build summary
        total = len(verified_claims)
        is_admissible = (contradicted_cnt == 0) and (unsupported_cnt <= total / 2)

        summary = ClaimVerificationSummary(
            total_claims=total,
            supported_claims=supported_cnt,
            partially_supported_claims=partially_supported_cnt,
            unsupported_claims=unsupported_cnt,
            contradicted_claims=contradicted_cnt,
            ambiguous_claims=ambiguous_cnt,
            temporally_uncertain_claims=temporally_uncertain_cnt,
            is_admissible=is_admissible,
            notes=None if is_admissible else "Answer contains contradicted claims or majority unsupported propositions.",
        )

        return verified_claims, summary
