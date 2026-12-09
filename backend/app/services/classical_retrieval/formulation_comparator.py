"""Formulation comparator service for classical Ayurvedic compositions.

Compares two or more classical formulations strictly on textual composition,
botanical identities, plant parts, and recorded proportions without inferring
clinical efficacy or therapeutic equivalence.
"""

from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.schemas.classical_formulary import ClassicalFormulationRecord, FormulationIngredient
from backend.app.schemas.classical_retrieval import (
    ClassicalCitation,
    FormulationComparisonResponse,
    IngredientComparisonItem,
    RetrievedFormulationEvidence,
)
from backend.app.services.botanical.entity_governance import BotanicalEntityGovernanceService, normalize_text


class FormulationComparator:
    """Performs evidence-grounded comparative analysis between classical Ayurvedic formulations."""

    def __init__(self, botanical_service: Optional[BotanicalEntityGovernanceService] = None):
        self.botanical_service = botanical_service or BotanicalEntityGovernanceService()

    def compare(
        self,
        formulations: List[ClassicalFormulationRecord],
    ) -> FormulationComparisonResponse:
        """Compare two or more classical formulations on ingredients, botanicals, and proportions."""
        if len(formulations) < 2:
            raise ValueError("Comparison requires at least two formulation records.")

        form_ids = [f.monograph_id for f in formulations]
        form_names = {f.monograph_id: f.formulation_name_english for f in formulations}

        # Index all ingredients across all formulations
        # Key: botanical_entity_id if available, else normalized Sanskrit name
        ingredient_map: Dict[str, Dict[str, Any]] = {}

        for form in formulations:
            for ing in form.ingredients:
                # Resolve exact botanical entity by Sanskrit name
                matched_entities = self.botanical_service.resolve_by_sanskrit_name(ing.sanskrit_name)
                if matched_entities:
                    entity = matched_entities[0]
                    canonical_sanskrit = entity.sanskrit_name
                    entity_id = entity.entity_id
                    accepted_bin = entity.accepted_botanical_binomial or ing.accepted_binomial
                    is_amb = (entity.ambiguity_status.value == "MULTI_SPECIES_AMBIGUOUS" if hasattr(entity.ambiguity_status, "value") else entity.ambiguity_status == "MULTI_SPECIES_AMBIGUOUS")
                    amb_notes = (
                        f"Multi-species ambiguity in Ayurvedic literature: maps to {', '.join([c.binomial for c in entity.candidate_species])}. "
                        f"Exact botanical species must be specified for novelty determination."
                        if is_amb else None
                    )
                else:
                    canonical_sanskrit = ing.sanskrit_name
                    entity_id = ing.botanical_entity_id
                    accepted_bin = ing.accepted_binomial
                    is_amb = False
                    amb_notes = None

                key = normalize_text(canonical_sanskrit)

                if key not in ingredient_map:
                    ingredient_map[key] = {
                        "sanskrit_name": canonical_sanskrit,
                        "accepted_binomial": accepted_bin,
                        "botanical_entity_id": entity_id,
                        "plant_parts": {},
                        "proportions": {},
                        "ratios": {},
                        "present_in": [],
                        "is_ambiguous": is_amb,
                        "ambiguity_notes": amb_notes,
                    }

                # Record occurrence for this formulation
                ingredient_map[key]["present_in"].append(form.monograph_id)
                ingredient_map[key]["plant_parts"][form.monograph_id] = ing.plant_part
                ingredient_map[key]["proportions"][form.monograph_id] = ing.quantity_prescribed
                ingredient_map[key]["ratios"][form.monograph_id] = ing.ratio

        # Partition into common and different ingredients
        common_items: List[IngredientComparisonItem] = []
        different_items: List[IngredientComparisonItem] = []
        botanical_differences: List[str] = []
        composition_differences: List[str] = []
        missing_evidence: List[str] = []

        total_forms = len(formulations)

        for key, data in ingredient_map.items():
            present_set = set(data["present_in"])
            absent_list = [fid for fid in form_ids if fid not in present_set]
            is_common = (len(present_set) == total_forms)

            item = IngredientComparisonItem(
                sanskrit_name=data["sanskrit_name"],
                accepted_binomial=data["accepted_binomial"],
                botanical_entity_id=data["botanical_entity_id"],
                plant_parts=data["plant_parts"],
                proportions=data["proportions"],
                ratios=data["ratios"],
                is_common=is_common,
                present_in=[form_names[fid] for fid in data["present_in"]],
                absent_from=[form_names[fid] for fid in absent_list],
                is_ambiguous=data["is_ambiguous"],
                ambiguity_notes=data["ambiguity_notes"],
            )

            if is_common:
                common_items.append(item)
                # Check if plant parts differ for common ingredient
                parts_used = set(data["plant_parts"].values())
                if len(parts_used) > 1:
                    botanical_differences.append(
                        f"Common ingredient '{data['sanskrit_name']}' uses differing plant parts: "
                        + ", ".join([f"{form_names[fid]} uses '{pt}'" for fid, pt in data["plant_parts"].items()])
                    )
                # Check if ratios differ
                ratios_used = set(data["ratios"].values())
                if len(ratios_used) > 1:
                    composition_differences.append(
                        f"Proportions for '{data['sanskrit_name']}' differ across formulations: "
                        + ", ".join([f"{form_names[fid]}: {data['proportions'].get(fid, 'Unrecorded')}" for fid in form_ids])
                    )
            else:
                different_items.append(item)

        # Check for missing evidence in formulation records
        for form in formulations:
            for ing in form.ingredients:
                if ing.ratio is None:
                    missing_evidence.append(
                        f"Proportional ratio uncalculated for ingredient '{ing.sanskrit_name}' in '{form.formulation_name_english}'."
                    )

        # Build formulation evidence summaries
        compared_summaries: List[RetrievedFormulationEvidence] = []
        citations: List[ClassicalCitation] = []

        for form in formulations:
            summary = RetrievedFormulationEvidence(
                monograph_id=form.monograph_id,
                formulation_name_sanskrit=form.formulation_name_sanskrit,
                formulation_name_english=form.formulation_name_english,
                dosage_form=form.dosage_form,
                classical_source_treatise=form.classical_source_treatise,
                pharmacopoeia_monograph_ref=form.pharmacopoeia_monograph_ref,
                reference_page=form.reference_page,
                volume=form.volume,
                edition_year=form.edition_year,
                ingredients=form.ingredients,
                preparation_method=form.preparation_method,
                therapeutic_indications=form.therapeutic_indications,
                quality_review_status=str(form.quality_review_status.value if hasattr(form.quality_review_status, "value") else form.quality_review_status),
                similarity_score=1.0,
            )
            compared_summaries.append(summary)

            citation = ClassicalCitation(
                source_title=f"Ayurvedic Pharmacopoeia of India ({form.volume})",
                document_id=f"doc-{normalize_text(form.volume).replace(' ', '_')}",
                monograph_id=form.monograph_id,
                section_ref=form.pharmacopoeia_monograph_ref,
                reference_page=form.reference_page,
                volume=form.volume,
                edition_year=form.edition_year,
                formatted_ref=f"[Ref: {form.volume} | {form.pharmacopoeia_monograph_ref} | {form.edition_year}]",
                verification_status="VERIFIED",
            )
            citations.append(citation)

        # Build narrative summary
        form_names_str = " and ".join([f.formulation_name_english for f in formulations])
        common_names = [c.sanskrit_name for c in common_items]
        summary_text = (
            f"Textual composition comparison between {form_names_str}: "
            f"Found {len(common_items)} common ingredient(s) ({', '.join(common_names) if common_names else 'None'}) "
            f"and {len(different_items)} distinct ingredient(s). "
            f"Analysis is based strictly on public PCIM&H pharmacopoeial monographs and First Schedule treatise citations."
        )

        return FormulationComparisonResponse(
            compared_formulations=compared_summaries,
            common_ingredients=common_items,
            different_ingredients=different_items,
            botanical_differences=botanical_differences,
            composition_differences=composition_differences,
            missing_evidence=missing_evidence,
            citations=citations,
            summary=summary_text,
        )
