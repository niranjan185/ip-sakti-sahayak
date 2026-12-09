"""Five-tier similarity classifier for prior-art evidentiary matching.

Evaluates candidate formulations across the 5 canonical similarity tiers:
1. EXACT_FORMULATION_MATCH: Complete composition, plant parts, proportions, and modality match.
2. INGREDIENT_OVERLAP: Partial or complete ingredient overlap with variations in parts, ratios, or adjuvants.
3. SIMILAR_FORMULATION_MODALITY: Documented similarity in dosage form or pharmaceutical processing.
4. SIMILAR_THERAPEUTIC_INDICATION: Historical textual alignment in documented classical indications.
5. CONTEXTUAL_PRIOR_ART_RELEVANCE: Background prior-art context without direct composition, modality, or indication overlap.

Enforces ADR-011 and Task 4.4 constraints:
- Formula name similarity alone NEVER establishes an exact match.
- Missing attributes must not be treated as matching attributes.
- Ambiguous ingredients prevent exact match classification.
- Preserves semantic distinction across all tiers without arbitrary score weighting.
"""

from typing import Dict, List, Optional, Set, Tuple

from backend.app.schemas.classical_formulary import ClassicalFormulationRecord
from backend.app.schemas.prior_art import IngredientOverlapDetail, SimilarityTier
from backend.app.services.botanical.entity_governance import normalize_text
from backend.app.services.prior_art.formulation_normalizer import NormalizedProposedFormulation


class SimilarityTierClassifier:
    """Evaluates and assigns similarity tiers for candidate prior-art records."""

    @classmethod
    def evaluate_modality_similarity(
        cls,
        candidate_modality: Optional[str],
        reference_dosage_form: str,
    ) -> Tuple[bool, Optional[str]]:
        """Evaluate whether candidate and reference share similar formulation modality."""
        if not candidate_modality:
            return False, None

        norm_cand = normalize_text(candidate_modality)
        norm_ref = normalize_text(reference_dosage_form)

        if not norm_cand or not norm_ref:
            return False, None

        # Direct token match
        if norm_cand in norm_ref or norm_ref in norm_cand:
            evidence = (
                f"Matching formulation modality: Candidate modality '{candidate_modality}' aligns with documented "
                f"classical dosage form '{reference_dosage_form}' in the pharmacopoeial monograph."
            )
            return True, evidence

        # Equivalence mappings for traditional modalities
        modality_groups = [
            {"churna", "curna", "powder", "fine powder"},
            {"ghrita", "ghritam", "medicated ghee", "clarified butter"},
            {"taila", "tailam", "medicated oil"},
            {"asava", "arishta", "fermented preparation"},
            {"vati", "gutika", "tablet", "pill"},
            {"avaleha", "lehya", "semisolid paste"},
        ]
        for group in modality_groups:
            if any(term in norm_cand for term in group) and any(term in norm_ref for term in group):
                evidence = (
                    f"Compatible pharmaceutical modality: Candidate '{candidate_modality}' and reference "
                    f"'{reference_dosage_form}' belong to the same classical dosage category."
                )
                return True, evidence

        return False, None

    @classmethod
    def evaluate_indication_similarity(
        cls,
        claimed_indication: Optional[str],
        reference_indications: List[str],
    ) -> Tuple[bool, Optional[str]]:
        """Evaluate textual indication alignment strictly based on documented historical claims."""
        if not claimed_indication or not reference_indications:
            return False, None

        norm_claimed = normalize_text(claimed_indication)
        if not norm_claimed:
            return False, None

        matched_indications: List[str] = []
        for ref_ind in reference_indications:
            norm_ref = normalize_text(ref_ind)
            # Token overlap check
            claimed_tokens = [t for t in norm_claimed.split() if len(t) > 3]
            if norm_claimed in norm_ref or norm_ref in norm_claimed or any(t in norm_ref for t in claimed_tokens):
                matched_indications.append(ref_ind)

        if matched_indications:
            evidence = (
                f"Documented classical indication alignment: Claimed indication '{claimed_indication}' relates to "
                f"textual indications documented in the monograph: {'; '.join(matched_indications)}. "
                f"(Note: Classical indications reflect historical textual claims in PCIM&H pharmacopoeias and DCA 1940 "
                f"First Schedule texts, not contemporary clinical efficacy or bioequivalence)."
            )
            return True, evidence

        return False, None

    def classify_tiers(
        self,
        proposed: NormalizedProposedFormulation,
        reference: ClassicalFormulationRecord,
        overlap: IngredientOverlapDetail,
    ) -> Tuple[SimilarityTier, List[SimilarityTier], Dict[str, str], Optional[str], Optional[str]]:
        """Determine primary similarity tier, all applicable tiers, and evidentiary rationale."""
        applicable_tiers: List[SimilarityTier] = []
        tier_explanations: Dict[str, str] = {}

        # 1. Modality evaluation
        is_modality_match, modality_evidence = self.evaluate_modality_similarity(
            proposed.modality, reference.dosage_form
        )
        if is_modality_match:
            applicable_tiers.append(SimilarityTier.SIMILAR_FORMULATION_MODALITY)
            tier_explanations[SimilarityTier.SIMILAR_FORMULATION_MODALITY.value] = modality_evidence or ""

        # 2. Indication evaluation
        is_indication_match, indication_evidence = self.evaluate_indication_similarity(
            proposed.claimed_indication, reference.therapeutic_indications
        )
        if is_indication_match:
            applicable_tiers.append(SimilarityTier.SIMILAR_THERAPEUTIC_INDICATION)
            tier_explanations[SimilarityTier.SIMILAR_THERAPEUTIC_INDICATION.value] = indication_evidence or ""

        # 3. Exact formulation match evaluation
        # Strict requirements for Tier 1:
        # - Proposed has confirmed ingredients (> 0)
        # - Complete mutual ingredient match: |I_A| == |I_B| == |I_A ∩ I_B|
        # - Zero candidate-only ingredients and zero reference-only ingredients
        # - All common ingredients have plant_part_matched == True
        # - All common ingredients have proportion_matched == True
        # - Modality is compatible (if candidate specified modality)
        # - Zero ambiguous ingredients in candidate
        is_exact_match = False
        exact_match_disqualifiers: List[str] = []

        if overlap.total_candidate_ingredients == 0:
            exact_match_disqualifiers.append("Candidate formulation specifies no confirmed ingredients.")
        if overlap.is_provisional or len(overlap.ambiguous_ingredients) > 0:
            exact_match_disqualifiers.append("Candidate formulation contains ambiguous botanical entities.")
        if len(overlap.candidate_only_ingredients) > 0:
            exact_match_disqualifiers.append(
                f"Candidate contains ingredients not present in classical monograph: {', '.join(overlap.candidate_only_ingredients)}."
            )
        if len(overlap.reference_only_ingredients) > 0:
            exact_match_disqualifiers.append(
                f"Classical monograph contains ingredients missing from candidate: {', '.join(overlap.reference_only_ingredients)}."
            )
        if proposed.modality and not is_modality_match:
            exact_match_disqualifiers.append(
                f"Candidate modality '{proposed.modality}' differs from reference dosage form '{reference.dosage_form}'."
            )

        # Check plant parts and proportions on matched items
        for item in overlap.common_ingredients:
            if not item.plant_part_matched:
                exact_match_disqualifiers.append(
                    f"Plant part mismatch for '{item.candidate_ingredient_name}': candidate has '{item.candidate_plant_part}', "
                    f"monograph specifies '{item.reference_plant_part}'."
                )
            if not item.proportion_matched:
                exact_match_disqualifiers.append(
                    f"Proportion mismatch for '{item.candidate_ingredient_name}': candidate has '{item.candidate_proportion}', "
                    f"monograph specifies '{item.reference_proportion}'."
                )

        if (
            overlap.total_candidate_ingredients > 0
            and overlap.total_reference_ingredients > 0
            and overlap.common_ingredient_count == overlap.total_candidate_ingredients == overlap.total_reference_ingredients
            and not exact_match_disqualifiers
        ):
            is_exact_match = True
            applicable_tiers.append(SimilarityTier.EXACT_FORMULATION_MATCH)
            tier_explanations[SimilarityTier.EXACT_FORMULATION_MATCH.value] = (
                f"Exact Formulation Match: Candidate formulation matches reference monograph '{reference.formulation_name_english}' "
                f"across all {overlap.common_ingredient_count} confirmed botanical constituents, plant parts, recorded proportions, "
                f"and dosage modality."
            )

        # 4. Ingredient overlap evaluation
        if overlap.common_ingredient_count > 0 and not is_exact_match:
            applicable_tiers.append(SimilarityTier.INGREDIENT_OVERLAP)
            overlap_pct = f"{overlap.overlap_score * 100:.1f}%"
            tier_explanations[SimilarityTier.INGREDIENT_OVERLAP.value] = (
                f"Ingredient Overlap: Candidate shares {overlap.common_ingredient_count} confirmed ingredient(s) with "
                f"'{reference.formulation_name_english}' (directional overlap score S(A, B) = {overlap.overlap_score} or {overlap_pct}). "
                f"Composition diverges from exact match: {'; '.join(exact_match_disqualifiers[:2]) if exact_match_disqualifiers else 'Partial overlap'}."
            )

        # 5. Contextual prior art relevance evaluation
        if not applicable_tiers:
            applicable_tiers.append(SimilarityTier.CONTEXTUAL_PRIOR_ART_RELEVANCE)
            tier_explanations[SimilarityTier.CONTEXTUAL_PRIOR_ART_RELEVANCE.value] = (
                f"Contextual Prior-Art Relevance: Retrieved as background classical reference from PCIM&H pharmacopoeia. "
                f"No direct composition overlap, modality match, or recorded indication match identified."
            )

        # Assign primary tier (highest in priority order)
        tier_hierarchy = [
            SimilarityTier.EXACT_FORMULATION_MATCH,
            SimilarityTier.INGREDIENT_OVERLAP,
            SimilarityTier.SIMILAR_FORMULATION_MODALITY,
            SimilarityTier.SIMILAR_THERAPEUTIC_INDICATION,
            SimilarityTier.CONTEXTUAL_PRIOR_ART_RELEVANCE,
        ]
        primary_tier = SimilarityTier.CONTEXTUAL_PRIOR_ART_RELEVANCE
        for tier in tier_hierarchy:
            if tier in applicable_tiers:
                primary_tier = tier
                break

        return primary_tier, applicable_tiers, tier_explanations, modality_evidence, indication_evidence

