"""Formulation normalization and botanical entity resolution for prior art.

Normalizes ingredient names, botanical binomials, plant parts, and formulation modalities,
integrating with BotanicalEntityGovernanceService to flag multi-species ambiguities.
"""

import re
from typing import Any, Dict, List, Optional, Set, Tuple
from pydantic import BaseModel, Field

from backend.app.schemas.classical_retrieval import AmbiguousBotanicalEntityInfo
from backend.app.schemas.prior_art import ProposedFormulationInput, ProposedIngredientInput
from backend.app.services.botanical.entity_governance import BotanicalEntityGovernanceService, normalize_text


class NormalizedIngredient(BaseModel):
    """Normalized internal representation of a proposed formulation ingredient."""

    raw_name: str
    canonical_sanskrit: Optional[str] = None
    accepted_binomial: Optional[str] = None
    botanical_entity_id: Optional[str] = None
    plant_part: Optional[str] = None
    quantity_or_proportion: Optional[str] = None
    ratio: Optional[float] = None
    is_ambiguous: bool = False
    ambiguity_info: Optional[AmbiguousBotanicalEntityInfo] = None
    is_unresolved: bool = False
    notes: Optional[str] = None


class NormalizedProposedFormulation(BaseModel):
    """Normalized formulation ready for compositional comparison and prior-art tier classification."""

    raw_name: Optional[str] = None
    canonical_name: Optional[str] = None
    modality: Optional[str] = None
    claimed_indication: Optional[str] = None
    research_context: Optional[str] = None
    ingredients: List[NormalizedIngredient] = Field(default_factory=list)
    confirmed_botanical_count: int = 0
    unresolved_count: int = 0
    ambiguous_count: int = 0
    ambiguity_warnings: List[AmbiguousBotanicalEntityInfo] = Field(default_factory=list)


class FormulationNormalizer:
    """Normalizes candidate formulations and resolves botanical taxonomy entities."""

    MODALITY_PATTERNS = {
        "Churna": re.compile(r"\b(churna|curna|powder|churan)\b", re.IGNORECASE),
        "Ghrita": re.compile(r"\b(ghrita|ghritam|ghrita|ghee|clarified\s+butter)\b", re.IGNORECASE),
        "Taila": re.compile(r"\b(taila|tailam|oil)\b", re.IGNORECASE),
        "Asava": re.compile(r"\b(asava|asavam)\b", re.IGNORECASE),
        "Arishta": re.compile(r"\b(arishta|arishtam)\b", re.IGNORECASE),
        "Vati": re.compile(r"\b(vati|gutika|tablet|pill)\b", re.IGNORECASE),
        "Avaleha": re.compile(r"\b(avaleha|lehya|paste|jam)\b", re.IGNORECASE),
        "Kwatha": re.compile(r"\b(kwatha|kashaya|decoction)\b", re.IGNORECASE),
        "Extract": re.compile(r"\b(extract|standardized\s+extract|aqueous\s+extract)\b", re.IGNORECASE),
        "Capsule": re.compile(r"\b(capsule|softgel)\b", re.IGNORECASE),
    }

    def __init__(self, botanical_service: Optional[BotanicalEntityGovernanceService] = None):
        self.botanical_service = botanical_service or BotanicalEntityGovernanceService()

    def detect_modality(self, text: Optional[str]) -> Optional[str]:
        """Detect dosage form / modality from free text or formulation name."""
        if not text:
            return None
        for modality, pattern in self.MODALITY_PATTERNS.items():
            if pattern.search(text):
                return modality
        return None

    def normalize_ingredient(self, ing_input: ProposedIngredientInput) -> NormalizedIngredient:
        """Resolve an ingredient input against botanical governance and detect ambiguity."""
        raw_name = ing_input.name.strip()
        sanskrit_hint = ing_input.sanskrit_name.strip() if ing_input.sanskrit_name else None
        binomial_hint = ing_input.botanical_name.strip() if ing_input.botanical_name else None

        # Priority 1: Check botanical ambiguity via governance service
        ambiguity_res = None
        if binomial_hint:
            res = self.botanical_service.check_ambiguity(binomial_hint)
            if res.get("found"):
                ambiguity_res = res
            else:
                # User specified an exact scientific binomial that is not in the taxonomy.
                # Invariant: Do not treat different species as same ingredient merely because
                # they share a vernacular name or substring.
                return NormalizedIngredient(
                    raw_name=raw_name,
                    canonical_sanskrit=sanskrit_hint,
                    accepted_binomial=binomial_hint,
                    botanical_entity_id=None,
                    plant_part=ing_input.plant_part,
                    quantity_or_proportion=ing_input.quantity_or_proportion,
                    ratio=ing_input.ratio,
                    is_ambiguous=False,
                    ambiguity_info=None,
                    is_unresolved=True,
                    notes=ing_input.notes or f"Botanical binomial '{binomial_hint}' not indexed in registered classical taxonomy.",
                )

        if not ambiguity_res:
            for candidate_term in [sanskrit_hint, raw_name]:
                if candidate_term:
                    res = self.botanical_service.check_ambiguity(candidate_term)
                    if res.get("found"):
                        ambiguity_res = res
                        break

        if ambiguity_res and ambiguity_res.get("found"):
            canonical_sanskrit = ambiguity_res.get("sanskrit_name")
            accepted_binomial = ambiguity_res.get("accepted_botanical_binomial")
            entity_id = ambiguity_res.get("entity_id")
            is_ambiguous = ambiguity_res.get("is_ambiguous", False)

            amb_info = None
            if is_ambiguous:
                amb_info = AmbiguousBotanicalEntityInfo(
                    term=raw_name,
                    sanskrit_name=canonical_sanskrit or raw_name,
                    vernacular_name=ambiguity_res.get("vernacular_name", ""),
                    candidate_species=ambiguity_res.get("candidates", []),
                    clarification_prompt=ambiguity_res.get("clarification_prompt", ""),
                    message=ambiguity_res.get("message", ""),
                )

            return NormalizedIngredient(
                raw_name=raw_name,
                canonical_sanskrit=canonical_sanskrit,
                accepted_binomial=accepted_binomial,
                botanical_entity_id=entity_id,
                plant_part=ing_input.plant_part,
                quantity_or_proportion=ing_input.quantity_or_proportion,
                ratio=ing_input.ratio,
                is_ambiguous=is_ambiguous,
                ambiguity_info=amb_info,
                is_unresolved=False,
                notes=ing_input.notes,
            )

        # Priority 2: Term not found in registered PCIM&H / BSI taxonomy
        return NormalizedIngredient(
            raw_name=raw_name,
            canonical_sanskrit=sanskrit_hint,
            accepted_binomial=binomial_hint,
            botanical_entity_id=None,
            plant_part=ing_input.plant_part,
            quantity_or_proportion=ing_input.quantity_or_proportion,
            ratio=ing_input.ratio,
            is_ambiguous=False,
            ambiguity_info=None,
            is_unresolved=True,
            notes=ing_input.notes or "Ingredient not indexed in registered classical botanical taxonomy.",
        )

    def normalize_formulation(self, formulation_input: ProposedFormulationInput) -> NormalizedProposedFormulation:
        """Normalize the full proposed formulation payload."""
        # Detect modality
        modality = formulation_input.modality
        if not modality and formulation_input.formulation_name:
            modality = self.detect_modality(formulation_input.formulation_name)

        normalized_ingredients: List[NormalizedIngredient] = []
        ambiguity_warnings: List[AmbiguousBotanicalEntityInfo] = []
        seen_canonical_keys: Set[str] = set()

        confirmed_count = 0
        unresolved_count = 0
        ambiguous_count = 0

        for ing_input in formulation_input.ingredients:
            norm_ing = self.normalize_ingredient(ing_input)

            # Deduplication key
            dedup_key = (
                norm_ing.botanical_entity_id
                or (norm_ing.canonical_sanskrit and normalize_text(norm_ing.canonical_sanskrit))
                or (norm_ing.accepted_binomial and normalize_text(norm_ing.accepted_binomial))
                or normalize_text(norm_ing.raw_name)
            )

            # Keep duplicate tracking: if duplicate in input, we preserve distinct entries
            # or record them cleanly
            seen_canonical_keys.add(dedup_key)
            normalized_ingredients.append(norm_ing)

            if norm_ing.is_ambiguous:
                ambiguous_count += 1
                if norm_ing.ambiguity_info:
                    ambiguity_warnings.append(norm_ing.ambiguity_info)
            elif norm_ing.is_unresolved:
                unresolved_count += 1
            else:
                confirmed_count += 1

        return NormalizedProposedFormulation(
            raw_name=formulation_input.formulation_name,
            canonical_name=formulation_input.formulation_name,
            modality=modality,
            claimed_indication=formulation_input.claimed_indication,
            research_context=formulation_input.research_context,
            ingredients=normalized_ingredients,
            confirmed_botanical_count=confirmed_count,
            unresolved_count=unresolved_count,
            ambiguous_count=ambiguous_count,
            ambiguity_warnings=ambiguity_warnings,
        )
