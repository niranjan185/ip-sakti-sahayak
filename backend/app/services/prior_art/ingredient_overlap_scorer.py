"""Ingredient overlap scoring for prior-art evidentiary matching.

Implements the directional ingredient overlap formula:
    S(A, B) = |I_A ∩ I_B| / |I_A|
Where:
    I_A = distinct confirmed ingredients in the proposed formulation
    I_B = distinct confirmed ingredients in the reference classical formulation

Enforces ADR-011 and Task 4.4 constraints:
- Reports common, candidate-only, reference-only, and unresolved ingredients.
- Flags provisional overlap scores when ambiguous botanical taxa are present.
- Never silently converts ambiguous vernacular names into matching species.
"""

from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.schemas.classical_formulary import ClassicalFormulationRecord, FormulationIngredient
from backend.app.schemas.prior_art import IngredientMatchItem, IngredientOverlapDetail
from backend.app.services.botanical.entity_governance import normalize_text
from backend.app.services.prior_art.formulation_normalizer import NormalizedIngredient, NormalizedProposedFormulation


class IngredientOverlapScorer:
    """Calculates quantitative ingredient overlap and itemizes compositional differences."""

    @staticmethod
    def _normalize_key(text: Optional[str]) -> str:
        """Helper to normalize string key."""
        return normalize_text(text) if text else ""

    @classmethod
    def _is_plant_part_compatible(cls, cand_part: Optional[str], ref_part: Optional[str]) -> bool:
        """Check compatibility between candidate and reference plant parts."""
        if not cand_part or not ref_part:
            # If candidate does not specify part, do not flag as incompatible
            return True
        norm_cand = normalize_text(cand_part)
        norm_ref = normalize_text(ref_part)

        # Direct inclusion or equivalence
        if norm_cand in norm_ref or norm_ref in norm_cand:
            return True

        # Key anatomical terms
        parts_map = {
            "fruit": ["fruit", "phala", "pericarp", "twak", "berry"],
            "rhizome": ["rhizome", "kanda", "root", "mula", "dried rhizome"],
            "root": ["root", "mula", "kanda", "rhizome"],
            "bark": ["bark", "twak", "stem bark"],
            "leaf": ["leaf", "patra", "leaves", "whole plant", "panchanga"],
            "seed": ["seed", "bija", "kernel"],
        }
        for category, synonyms in parts_map.items():
            if any(s in norm_cand for s in synonyms) and any(s in norm_ref for s in synonyms):
                return True

        return False

    @classmethod
    def _is_proportion_compatible(cls, cand_prop: Optional[str], ref_prop: Optional[str], cand_ratio: Optional[float], ref_ratio: Optional[float]) -> bool:
        """Check proportion or ratio compatibility."""
        if cand_ratio is not None and ref_ratio is not None:
            # Allow 5% tolerance for floating point rounding in ratios
            return abs(cand_ratio - ref_ratio) <= 0.05

        if not cand_prop or not ref_prop:
            return True

        norm_cand = normalize_text(cand_prop)
        norm_ref = normalize_text(ref_prop)

        if norm_cand == norm_ref or norm_cand in norm_ref or norm_ref in norm_cand:
            return True

        return False

    def calculate_overlap(
        self,
        proposed: NormalizedProposedFormulation,
        reference: ClassicalFormulationRecord,
    ) -> IngredientOverlapDetail:
        """Compute directional ingredient overlap score and detailed itemization."""
        # Deduplicate candidate ingredients by canonical key
        distinct_candidates: Dict[str, NormalizedIngredient] = {}
        for ing in proposed.ingredients:
            key = (
                ing.botanical_entity_id
                or (ing.canonical_sanskrit and normalize_text(ing.canonical_sanskrit))
                or (ing.accepted_binomial and normalize_text(ing.accepted_binomial))
                or normalize_text(ing.raw_name)
            )
            if key not in distinct_candidates:
                distinct_candidates[key] = ing

        # Reference ingredients indexed by entity_id, sanskrit name, binomial
        ref_ingredients = reference.ingredients
        total_ref_count = len(ref_ingredients)

        common_items: List[IngredientMatchItem] = []
        matched_cand_keys: Set[str] = set()
        matched_ref_ids: Set[str] = set()
        ambiguous_ingredients_list: List[str] = []
        unresolved_ingredients_list: List[str] = []

        is_provisional = False
        provisional_reasons: List[str] = []

        # Iterate over distinct candidate ingredients
        for cand_key, cand_ing in distinct_candidates.items():
            if cand_ing.is_unresolved:
                unresolved_ingredients_list.append(cand_ing.raw_name)

            if cand_ing.is_ambiguous:
                ambiguous_ingredients_list.append(cand_ing.raw_name)
                is_provisional = True
                provisional_reasons.append(
                    f"Candidate ingredient '{cand_ing.raw_name}' has multi-species ambiguity in Ayurvedic taxonomy."
                )

            # Attempt match against reference ingredients
            matched_ref: Optional[FormulationIngredient] = None

            for ref_ing in ref_ingredients:
                if ref_ing.ingredient_id in matched_ref_ids:
                    continue

                # 1. Match by botanical entity ID if both present
                if (
                    cand_ing.botanical_entity_id
                    and ref_ing.botanical_entity_id
                    and cand_ing.botanical_entity_id.lower() == ref_ing.botanical_entity_id.lower()
                ):
                    matched_ref = ref_ing
                    break

                # 2. Match by accepted botanical binomial
                norm_cand_bin = self._normalize_key(cand_ing.accepted_binomial)
                norm_ref_bin = self._normalize_key(ref_ing.accepted_binomial)
                if norm_cand_bin and norm_ref_bin and (norm_cand_bin == norm_ref_bin or norm_cand_bin in norm_ref_bin):
                    matched_ref = ref_ing
                    break

                # 3. Match by Sanskrit name
                norm_cand_san = self._normalize_key(cand_ing.canonical_sanskrit or cand_ing.raw_name)
                norm_ref_san = self._normalize_key(ref_ing.sanskrit_name)
                if norm_cand_san and norm_ref_san and (norm_cand_san == norm_ref_san or norm_cand_san in norm_ref_san):
                    matched_ref = ref_ing
                    break

            if matched_ref:
                matched_cand_keys.add(cand_key)
                matched_ref_ids.add(matched_ref.ingredient_id)

                part_matched = self._is_plant_part_compatible(cand_ing.plant_part, matched_ref.plant_part)
                prop_matched = self._is_proportion_compatible(
                    cand_ing.quantity_or_proportion,
                    matched_ref.quantity_prescribed,
                    cand_ing.ratio,
                    matched_ref.ratio,
                )

                item = IngredientMatchItem(
                    candidate_ingredient_name=cand_ing.raw_name,
                    canonical_sanskrit=matched_ref.sanskrit_name,
                    accepted_binomial=matched_ref.accepted_binomial,
                    botanical_entity_id=matched_ref.botanical_entity_id,
                    candidate_plant_part=cand_ing.plant_part,
                    reference_plant_part=matched_ref.plant_part,
                    plant_part_matched=part_matched,
                    candidate_proportion=cand_ing.quantity_or_proportion,
                    reference_proportion=matched_ref.quantity_prescribed,
                    proportion_matched=prop_matched,
                    is_matched=True,
                    is_ambiguous=cand_ing.is_ambiguous,
                    ambiguity_notes=cand_ing.notes if cand_ing.is_ambiguous else None,
                )
                common_items.append(item)

        # Candidate-only ingredients
        candidate_only = [
            cand_ing.raw_name for k, cand_ing in distinct_candidates.items() if k not in matched_cand_keys
        ]

        # Reference-only ingredients
        reference_only = [
            ref_ing.sanskrit_name for ref_ing in ref_ingredients if ref_ing.ingredient_id not in matched_ref_ids
        ]

        # Calculate directional overlap score S(A, B) = |I_A ∩ I_B| / |I_A|
        total_cand_count = len(distinct_candidates)
        common_count = len(common_items)

        if total_cand_count > 0:
            overlap_score = round(common_count / total_cand_count, 4)
        else:
            overlap_score = 0.0

        # Calculate reverse overlap score = |I_A ∩ I_B| / |I_B|
        if total_ref_count > 0:
            reverse_overlap_score = round(common_count / total_ref_count, 4)
        else:
            reverse_overlap_score = 0.0

        provisional_reason_str = " | ".join(provisional_reasons) if provisional_reasons else None

        return IngredientOverlapDetail(
            overlap_score=overlap_score,
            reverse_overlap_score=reverse_overlap_score,
            total_candidate_ingredients=total_cand_count,
            total_reference_ingredients=total_ref_count,
            common_ingredient_count=common_count,
            common_ingredients=common_items,
            candidate_only_ingredients=candidate_only,
            reference_only_ingredients=reference_only,
            unresolved_ingredients=unresolved_ingredients_list,
            ambiguous_ingredients=ambiguous_ingredients_list,
            is_provisional=is_provisional,
            provisional_reason=provisional_reason_str,
        )

