"""Ingredient matching and botanical entity linking across classical formulations.

Leverages BotanicalEntityGovernanceService for diacritic-insensitive normalization,
synonym mapping, and multi-species classical ambiguity detection.
"""

from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.schemas.classical_formulary import (
    BotanicalAmbiguityStatus,
    ClassicalFormulationRecord,
    FormulationIngredient,
)
from backend.app.schemas.classical_retrieval import AmbiguousBotanicalEntityInfo, IngredientEvidence
from backend.app.services.botanical.entity_governance import BotanicalEntityGovernanceService, normalize_text


class IngredientMatcher:
    """Matches ingredient queries to classical formulation records using botanical governance."""

    def __init__(self, botanical_service: Optional[BotanicalEntityGovernanceService] = None):
        self.botanical_service = botanical_service or BotanicalEntityGovernanceService()

    def resolve_term_governance(self, term: str) -> Dict[str, Any]:
        """Check ambiguity and resolve canonical identity for a term."""
        return self.botanical_service.check_ambiguity(term)

    def find_formulations_with_ingredient(
        self,
        formulations: List[ClassicalFormulationRecord],
        ingredient_term: str,
    ) -> Tuple[List[ClassicalFormulationRecord], List[IngredientEvidence], Optional[AmbiguousBotanicalEntityInfo]]:
        """Find all formulations containing a specified ingredient by Sanskrit name, synonym, or botanical binomial.

        If the term has multi-species ambiguity (e.g. 'Brahmi'), returns the ambiguity info.
        """
        ambiguity_info = None
        ambiguity_res = self.resolve_term_governance(ingredient_term)

        matched_formulations: List[ClassicalFormulationRecord] = []
        ingredient_evidences: List[IngredientEvidence] = []

        norm_query = normalize_text(ingredient_term)

        # Collect target identifiers and normalized names
        target_entity_id: Optional[str] = None
        target_sanskrit_names: Set[str] = {norm_query}
        target_binomials: Set[str] = set()

        if ambiguity_res.get("found"):
            target_entity_id = ambiguity_res.get("entity_id")
            sanskrit_name = ambiguity_res.get("sanskrit_name")
            if sanskrit_name:
                target_sanskrit_names.add(normalize_text(sanskrit_name))

            accepted_bin = ambiguity_res.get("accepted_botanical_binomial")
            if accepted_bin:
                target_binomials.add(normalize_text(accepted_bin))

            # If multi-species ambiguous, record ambiguity info and also add candidate binomials
            if ambiguity_res.get("is_ambiguous"):
                candidates = ambiguity_res.get("candidates", [])
                for cand in candidates:
                    target_binomials.add(normalize_text(cand.get("binomial", "")))

                ambiguity_info = AmbiguousBotanicalEntityInfo(
                    term=ingredient_term,
                    sanskrit_name=ambiguity_res.get("sanskrit_name", ingredient_term),
                    vernacular_name=ambiguity_res.get("vernacular_name", ""),
                    candidate_species=ambiguity_res.get("candidates", []),
                    clarification_prompt=ambiguity_res.get("clarification_prompt", ""),
                    message=ambiguity_res.get("message", ""),
                )

        # Iterate over approved formulation records
        for form in formulations:
            form_matched = False
            for ing in form.ingredients:
                is_match = False

                # 1. Match by botanical entity ID if both present
                if target_entity_id and ing.botanical_entity_id:
                    if ing.botanical_entity_id.lower() == target_entity_id.lower():
                        is_match = True

                # 2. Match by Sanskrit name or synonym
                norm_ing_sanskrit = normalize_text(ing.sanskrit_name)
                if not is_match and (norm_ing_sanskrit in target_sanskrit_names or any(t in norm_ing_sanskrit for t in target_sanskrit_names)):
                    is_match = True

                # 3. Match by accepted binomial
                if not is_match and ing.accepted_binomial:
                    norm_ing_bin = normalize_text(ing.accepted_binomial)
                    if norm_ing_bin in target_binomials or any(t in norm_ing_bin for t in target_binomials):
                        is_match = True

                if is_match:
                    form_matched = True
                    evidence = IngredientEvidence(
                        ingredient_id=ing.ingredient_id,
                        sanskrit_name=ing.sanskrit_name,
                        accepted_binomial=ing.accepted_binomial,
                        botanical_entity_id=ing.botanical_entity_id,
                        plant_part=ing.plant_part,
                        quantity_prescribed=ing.quantity_prescribed,
                        ratio=ing.ratio,
                        is_optional=ing.is_optional,
                        notes=ing.notes,
                        matched_formulation_id=form.monograph_id,
                        matched_formulation_name=form.formulation_name_english,
                    )
                    ingredient_evidences.append(evidence)

            if form_matched:
                matched_formulations.append(form)

        return matched_formulations, ingredient_evidences, ambiguity_info

    def find_formulations_with_multiple_ingredients(
        self,
        formulations: List[ClassicalFormulationRecord],
        ingredient_terms: List[str],
        require_all: bool = True,
    ) -> Tuple[List[ClassicalFormulationRecord], List[IngredientEvidence], List[AmbiguousBotanicalEntityInfo]]:
        """Search formulations matching multiple specified ingredients."""
        all_ambiguities: List[AmbiguousBotanicalEntityInfo] = []
        matching_formulations: List[ClassicalFormulationRecord] = []
        all_evidences: List[IngredientEvidence] = []

        if not ingredient_terms:
            # If no terms specified, return formulations that have multiple ingredients (> 1)
            multi_ing_forms = [f for f in formulations if len(f.ingredients) > 1]
            return multi_ing_forms, [], []

        term_matches: Dict[str, Set[str]] = {}
        for term in ingredient_terms:
            forms, evs, amb = self.find_formulations_with_ingredient(formulations, term)
            if amb:
                all_ambiguities.append(amb)
            term_matches[term] = {f.monograph_id for f in forms}
            all_evidences.extend(evs)

        if require_all:
            # Intersection of formulation IDs
            common_ids = set.intersection(*term_matches.values()) if term_matches else set()
            matching_formulations = [f for f in formulations if f.monograph_id in common_ids]
        else:
            # Union of formulation IDs
            any_ids = set.union(*term_matches.values()) if term_matches else set()
            matching_formulations = [f for f in formulations if f.monograph_id in any_ids]

        # Filter evidences to only those in matching formulations
        matching_ids = {f.monograph_id for f in matching_formulations}
        filtered_evidences = [ev for ev in all_evidences if ev.matched_formulation_id in matching_ids]

        return matching_formulations, filtered_evidences, all_ambiguities

