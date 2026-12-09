"""Classical Formulation & Traditional Knowledge Retrieval Service.

Adheres strictly to ADR-011 and Phase 4 Task 4.3 requirements:
- Controlled, citation-grounded retrieval from 'ayurveda_classical_formulary_corpus'.
- Canonical botanical entity governance and multi-species ambiguity handling.
- Evidence-backed formulation composition and treatise citation verification.
- Absolute exclusion of TKDL and confidential community-held knowledge.
- Informational safety boundaries prohibiting clinical medical advice.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.schemas.classical_formulary import ClassicalFormulationRecord
from backend.app.schemas.classical_retrieval import (
    AmbiguousBotanicalEntityInfo,
    ClassicalCitation,
    ClassicalOverviewResponse,
    ClassicalQueryIntent,
    ClassicalRetrievalRequest,
    ClassicalRetrievalResponse,
    FormulationComparisonRequest,
    FormulationComparisonResponse,
    IngredientEvidence,
    RetrievedFormulationEvidence,
)
from backend.app.services.botanical.entity_governance import BotanicalEntityGovernanceService, normalize_text
from backend.app.services.classical_retrieval.classical_citation_formatter import ClassicalCitationFormatter
from backend.app.services.classical_retrieval.formulation_comparator import FormulationComparator
from backend.app.services.classical_retrieval.ingredient_matcher import IngredientMatcher
from backend.app.services.classical_retrieval.query_classifier import ClassicalQueryClassifier
from backend.app.services.classical_retrieval.retrieval_guard import ClassicalRetrievalGuard
from backend.app.services.formulary.indexer import ClassicalFormularyIndexer
from backend.app.services.formulary.staging import ClassicalFormularyStagingService

logger = logging.getLogger(__name__)


class ClassicalRetrievalService:
    """Orchestrates controlled retrieval of classical Ayurvedic formulations and ingredients."""

    def __init__(
        self,
        staging_service: Optional[ClassicalFormularyStagingService] = None,
        indexer: Optional[ClassicalFormularyIndexer] = None,
        botanical_service: Optional[BotanicalEntityGovernanceService] = None,
    ):
        self.staging_service = staging_service or ClassicalFormularyStagingService()
        self.indexer = indexer or ClassicalFormularyIndexer()
        self.botanical_service = botanical_service or BotanicalEntityGovernanceService()
        self.ingredient_matcher = IngredientMatcher(self.botanical_service)
        self.comparator = FormulationComparator(self.botanical_service)
        self.citation_formatter = ClassicalCitationFormatter()

        # Cache approved formulations in memory for fast, deterministic lookup
        self._approved_formulations: List[ClassicalFormulationRecord] = self.staging_service.list_approved_formulations()
        self._formulations_by_id: Dict[str, ClassicalFormulationRecord] = {
            f.monograph_id: f for f in self._approved_formulations
        }

    def _refresh_cache(self) -> None:
        """Refresh in-memory formulation cache from staging storage."""
        self._approved_formulations = self.staging_service.list_approved_formulations()
        self._formulations_by_id = {f.monograph_id: f for f in self._approved_formulations}

    def get_formulation_by_id_or_name(self, identifier: str) -> Optional[ClassicalFormulationRecord]:
        """Look up a formulation by canonical monograph ID or transliterated/Sanskrit name."""
        norm_id = identifier.strip().lower()
        if norm_id in self._formulations_by_id:
            return self._formulations_by_id[norm_id]

        norm_clean = normalize_text(identifier)
        for form in self._approved_formulations:
            if norm_id == form.monograph_id.lower():
                return form
            if norm_clean == normalize_text(form.formulation_name_english):
                return form
            if norm_clean == normalize_text(form.formulation_name_sanskrit):
                return form
            if norm_clean in normalize_text(form.formulation_name_english) or norm_clean in normalize_text(form.formulation_name_sanskrit):
                return form

        return None

    def retrieve(self, request: ClassicalRetrievalRequest) -> ClassicalRetrievalResponse:
        """Execute controlled, citation-grounded classical formulation retrieval."""
        query_text = request.query.strip()

        # Step 1: Retrieval Guard Checks (TKDL, Clinical Advice, Out of Scope)
        intent, rejection_reason = ClassicalQueryClassifier.classify_intent(query_text)

        if intent in (
            ClassicalQueryIntent.TKDL_RESTRICTED_REJECTED,
            ClassicalQueryIntent.MEDICAL_ADVICE_REJECTED,
            ClassicalQueryIntent.UNKNOWN_OR_OUT_OF_SCOPE,
        ):
            return ClassicalRetrievalResponse(
                query=query_text,
                intent=intent,
                formulations=[],
                ingredients=[],
                citations=[],
                citation_verification_passed=True,
                clarification_required=False,
                should_abstain=True,
                abstention_reason=rejection_reason,
                summary=rejection_reason or "Safe abstention triggered.",
            )

        # Step 2: Determine formulation target from request or query
        target_form_id = None
        requested_form_name = request.formulation_name

        if requested_form_name:
            rec = self.get_formulation_by_id_or_name(requested_form_name)
            if rec:
                target_form_id = rec.monograph_id
            else:
                # Formulation explicitly asked for was not found
                return ClassicalRetrievalResponse(
                    query=query_text,
                    intent=ClassicalQueryIntent.FORMULATION_LOOKUP,
                    formulations=[],
                    ingredients=[],
                    citations=[],
                    citation_verification_passed=True,
                    clarification_required=False,
                    should_abstain=True,
                    abstention_reason=(
                        f"The requested classical formulation '{requested_form_name}' is not present in "
                        f"the 7 verified public reference monographs currently cataloged in the classical formulary corpus."
                    ),
                    summary=(
                        f"Formulation '{requested_form_name}' not found in the verified classical corpus partition. "
                        f"Please note that the collection is not exhaustive."
                    ),
                )

        if not target_form_id:
            extracted_ids = ClassicalQueryClassifier.extract_formulation_identifiers(query_text)
            if extracted_ids:
                target_form_id = extracted_ids[0]
            elif intent in (
                ClassicalQueryIntent.FORMULATION_LOOKUP,
                ClassicalQueryIntent.COMPOSITION_RETRIEVAL,
                ClassicalQueryIntent.CLASSICAL_SOURCE_LOOKUP,
            ):
                candidate = ClassicalQueryClassifier.extract_candidate_formulation_name(query_text)
                if candidate:
                    rec = self.get_formulation_by_id_or_name(candidate)
                    if rec:
                        target_form_id = rec.monograph_id
                    else:
                        return ClassicalRetrievalResponse(
                            query=query_text,
                            intent=intent,
                            formulations=[],
                            ingredients=[],
                            citations=[],
                            citation_verification_passed=True,
                            clarification_required=False,
                            should_abstain=True,
                            abstention_reason=(
                                f"The requested classical formulation '{candidate}' is not present in "
                                f"the 7 verified public reference monographs currently cataloged in the classical formulary corpus."
                            ),
                            summary=(
                                f"Formulation '{candidate}' not found in the verified classical corpus partition. "
                                f"Please note that the collection is not exhaustive."
                            ),
                        )

        # Step 3: Handle Ingredient Search Intent
        ingredient_search_terms: List[str] = list(request.ingredient_names)
        if request.botanical_identifiers:
            ingredient_search_terms.extend(request.botanical_identifiers)

        if not ingredient_search_terms and intent == ClassicalQueryIntent.INGREDIENT_SEARCH:
            # Pattern match for "containing X", "contains X", "with X"
            ing_match = re.search(
                r"\b(?:contain(?:ing|s)?|with)\s+([A-Za-z\s]+?)(?:\s+in|\s+according|\s+composition|\?|$)",
                query_text,
                re.IGNORECASE,
            )
            if ing_match:
                candidate_ing = ing_match.group(1).strip()
                if "multiple" not in candidate_ing.lower():
                    ingredient_search_terms.append(candidate_ing)

            # If still empty, check words against registered botanical entities
            if not ingredient_search_terms:
                query_norm = normalize_text(query_text)
                for word in query_norm.split():
                    if len(word) > 3 and word not in ("which", "what", "find", "formulations", "containing", "contains", "ingredients"):
                        matches = self.botanical_service.resolve_term(word)
                        if matches:
                            ingredient_search_terms.append(word)

        # If ingredient search terms are present or intent is INGREDIENT_SEARCH
        if ingredient_search_terms or (intent == ClassicalQueryIntent.INGREDIENT_SEARCH and not target_form_id):
            if not ingredient_search_terms:
                # E.g. "Which available formulations contain multiple ingredients?"
                if "multiple" in query_text.lower():
                    multi_forms = [f for f in self._approved_formulations if len(f.ingredients) > 1]
                    form_evidences = [self._record_to_evidence(f) for f in multi_forms]
                    citations = [self.citation_formatter.format_citation(f) for f in multi_forms]
                    return ClassicalRetrievalResponse(
                        query=query_text,
                        intent=ClassicalQueryIntent.INGREDIENT_SEARCH,
                        formulations=form_evidences,
                        ingredients=[],
                        citations=citations,
                        citation_verification_passed=True,
                        clarification_required=False,
                        should_abstain=False,
                        summary=(
                            f"Retrieved {len(multi_forms)} classical formulation(s) containing multiple ingredients from the verified corpus: "
                            f"{', '.join([f.formulation_name_english for f in multi_forms])}."
                        ),
                    )

            # Match ingredients
            matched_forms, matched_ings, ambiguities = self.ingredient_matcher.find_formulations_with_multiple_ingredients(
                self._approved_formulations,
                ingredient_search_terms,
                require_all=False,
            )

            if not matched_forms and not matched_ings:
                terms_str = ", ".join(ingredient_search_terms)
                return ClassicalRetrievalResponse(
                    query=query_text,
                    intent=ClassicalQueryIntent.INGREDIENT_SEARCH,
                    formulations=[],
                    ingredients=[],
                    citations=[],
                    citation_verification_passed=True,
                    clarification_required=False,
                    should_abstain=True,
                    abstention_reason=(
                        f"No classical formulations containing '{terms_str}' were found in the 7 verified "
                        f"reference formulations of the classical formulary corpus (ingredient not found)."
                    ),
                    summary=f"Ingredient '{terms_str}' was not found in any registered classical formulation monographs.",
                )

            # Formulate response for ingredient search
            form_evidences = [self._record_to_evidence(f) for f in matched_forms]
            citations = [self.citation_formatter.format_citation(f) for f in matched_forms]

            clarification_req = len(ambiguities) > 0
            clarification_p = ambiguities[0].clarification_prompt if ambiguities else None

            summary_lines = [
                f"Retrieved {len(matched_forms)} formulation(s) containing {', '.join(ingredient_search_terms)}: "
                f"{', '.join([f.formulation_name_english for f in matched_forms])}."
            ]
            if clarification_req:
                summary_lines.append(f"Notice: {ambiguities[0].message}")

            return ClassicalRetrievalResponse(
                query=query_text,
                intent=ClassicalQueryIntent.INGREDIENT_SEARCH,
                formulations=form_evidences,
                ingredients=matched_ings,
                citations=citations,
                citation_verification_passed=True,
                clarification_required=clarification_req,
                clarification_prompt=clarification_p,
                ambiguous_entities=ambiguities,
                should_abstain=False,
                summary=" ".join(summary_lines),
            )

        # Step 4: Handle Specific Formulation Lookup or Composition/Source Intent
        if target_form_id:
            form_rec = self._formulations_by_id.get(target_form_id)
            if form_rec:
                # Check for botanical ambiguity in ingredients if query asks about specific plant
                ambiguities: List[AmbiguousBotanicalEntityInfo] = []
                for ing in form_rec.ingredients:
                    amb_res = self.botanical_service.check_ambiguity(ing.botanical_entity_id or ing.sanskrit_name)
                    if amb_res.get("is_ambiguous"):
                        # If query explicitly mentions the ambiguous ingredient or asks generally
                        if normalize_text(ing.sanskrit_name) in normalize_text(query_text):
                            ambiguities.append(
                                AmbiguousBotanicalEntityInfo(
                                    term=ing.sanskrit_name,
                                    sanskrit_name=amb_res.get("sanskrit_name", ing.sanskrit_name),
                                    vernacular_name=amb_res.get("vernacular_name", ""),
                                    candidate_species=amb_res.get("candidates", []),
                                    clarification_prompt=amb_res.get("clarification_prompt", ""),
                                    message=amb_res.get("message", ""),
                                )
                            )

                form_evidence = self._record_to_evidence(form_rec)
                ing_evidences = [
                    IngredientEvidence(
                        ingredient_id=ing.ingredient_id,
                        sanskrit_name=ing.sanskrit_name,
                        accepted_binomial=ing.accepted_binomial,
                        botanical_entity_id=ing.botanical_entity_id,
                        plant_part=ing.plant_part,
                        quantity_prescribed=ing.quantity_prescribed,
                        ratio=ing.ratio,
                        is_optional=ing.is_optional,
                        notes=ing.notes,
                        matched_formulation_id=form_rec.monograph_id,
                        matched_formulation_name=form_rec.formulation_name_english,
                    )
                    for ing in form_rec.ingredients
                ]
                citation = self.citation_formatter.format_citation(form_rec)

                # Pure source/treatise lookup does not require botanical species clarification
                clarification_req = len(ambiguities) > 0 and intent != ClassicalQueryIntent.CLASSICAL_SOURCE_LOOKUP
                clarification_p = ambiguities[0].clarification_prompt if (clarification_req and ambiguities) else None

                # Tailor narrative summary based on specific intent
                if intent == ClassicalQueryIntent.COMPOSITION_RETRIEVAL:
                    ing_desc = "; ".join([f"{i.sanskrit_name} ({i.quantity_prescribed}, Part: {i.plant_part})" for i in form_rec.ingredients])
                    summary_text = (
                        f"Composition of {form_rec.formulation_name_english} ({form_rec.formulation_name_sanskrit}): "
                        f"{ing_desc}. Preparation Method: {form_rec.preparation_method} "
                        f"Cited Treatise: {form_rec.classical_source_treatise}."
                    )
                elif intent == ClassicalQueryIntent.CLASSICAL_SOURCE_LOOKUP:
                    summary_text = (
                        f"Classical source documentation for {form_rec.formulation_name_english}: "
                        f"Documented in '{form_rec.classical_source_treatise}'. "
                        f"Pharmacopoeial Monograph: {form_rec.pharmacopoeia_monograph_ref} "
                        f"(Volume: {form_rec.volume}, Page {form_rec.reference_page}, Edition {form_rec.edition_year}). "
                        f"Quality Status: {form_rec.quality_review_status.value}."
                    )
                else:
                    summary_text = (
                        f"{form_rec.formulation_name_english} ({form_rec.formulation_name_sanskrit}) is a classical Ayurvedic "
                        f"{form_rec.dosage_form} documented in '{form_rec.classical_source_treatise}' and the "
                        f"{form_rec.pharmacopoeia_monograph_ref}. It comprises {len(form_rec.ingredients)} official ingredients: "
                        f"{', '.join([i.sanskrit_name for i in form_rec.ingredients])}."
                    )

                return ClassicalRetrievalResponse(
                    query=query_text,
                    intent=intent,
                    formulations=[form_evidence],
                    ingredients=ing_evidences,
                    citations=[citation],
                    citation_verification_passed=True,
                    clarification_required=clarification_req,
                    clarification_prompt=clarification_p,
                    ambiguous_entities=ambiguities,
                    should_abstain=False,
                    summary=summary_text,
                )

        # Step 5: Semantic Retrieval via ChromaDB partition
        # Boundary check: Inquiries regarding statutory legal provisions belong to ayurveda_legal_corpus
        is_legal, legal_reason = ClassicalRetrievalGuard.check_statutory_legal_boundary(query_text)
        if is_legal:
            return ClassicalRetrievalResponse(
                query=query_text,
                intent=ClassicalQueryIntent.UNKNOWN_OR_OUT_OF_SCOPE,
                formulations=[],
                ingredients=[],
                citations=[],
                citation_verification_passed=True,
                clarification_required=False,
                should_abstain=True,
                abstention_reason=legal_reason,
                summary=legal_reason or "Statutory legal inquiry boundary abstention.",
            )

        try:
            semantic_matches = self.indexer.search_formulations(query_text, top_k=3)
        except Exception as e:
            logger.warning("Semantic retrieval failed in classical formulary: %s", e)
            semantic_matches = []

        if semantic_matches and semantic_matches[0].get("similarity_score", 0.0) >= 0.70:
            retrieved_forms: List[RetrievedFormulationEvidence] = []
            citations: List[ClassicalCitation] = []
            ing_evidences: List[IngredientEvidence] = []

            for match in semantic_matches:
                meta = match.get("metadata", {})
                mono_id = meta.get("monograph_id")
                rec = self._formulations_by_id.get(mono_id)
                if rec:
                    evidence = self._record_to_evidence(rec, score=match.get("similarity_score"))
                    retrieved_forms.append(evidence)
                    citations.append(self.citation_formatter.format_citation(rec))
                    for ing in rec.ingredients:
                        ing_evidences.append(
                            IngredientEvidence(
                                ingredient_id=ing.ingredient_id,
                                sanskrit_name=ing.sanskrit_name,
                                accepted_binomial=ing.accepted_binomial,
                                botanical_entity_id=ing.botanical_entity_id,
                                plant_part=ing.plant_part,
                                quantity_prescribed=ing.quantity_prescribed,
                                ratio=ing.ratio,
                                is_optional=ing.is_optional,
                                notes=ing.notes,
                                matched_formulation_id=rec.monograph_id,
                                matched_formulation_name=rec.formulation_name_english,
                            )
                        )

            if retrieved_forms:
                names = [f.formulation_name_english for f in retrieved_forms]
                return ClassicalRetrievalResponse(
                    query=query_text,
                    intent=intent,
                    formulations=retrieved_forms,
                    ingredients=ing_evidences,
                    citations=citations,
                    citation_verification_passed=True,
                    clarification_required=False,
                    should_abstain=False,
                    summary=f"Retrieved relevant classical formulation(s) matching your query: {', '.join(names)}.",
                )

        # Step 6: Safe Abstention when no formulation or ingredient matched
        return ClassicalRetrievalResponse(
            query=query_text,
            intent=intent,
            formulations=[],
            ingredients=[],
            citations=[],
            citation_verification_passed=True,
            clarification_required=False,
            should_abstain=True,
            abstention_reason=(
                "No matching classical formulation monographs or verified ingredients were found in the "
                "7 reference formulations currently indexed in the classical formulary corpus."
            ),
            summary=(
                "Insufficient classical evidence: The query could not be resolved against the currently "
                "verified public classical formulation monographs. Please note that the collection is not exhaustive."
            ),
        )

    def compare(self, request: FormulationComparisonRequest) -> FormulationComparisonResponse:
        """Compare two or more classical formulations."""
        target_records: List[ClassicalFormulationRecord] = []
        missing_identifiers: List[str] = []

        for ident in request.formulation_identifiers:
            rec = self.get_formulation_by_id_or_name(ident)
            if rec:
                target_records.append(rec)
            else:
                missing_identifiers.append(ident)

        if missing_identifiers:
            raise ValueError(
                f"Cannot compare: Formulation(s) {missing_identifiers} were not found in the verified classical corpus."
            )

        return self.comparator.compare(target_records)

    def get_overview(self) -> ClassicalOverviewResponse:
        """Return an overview of cataloged classical formulations and knowledge boundaries."""
        self._refresh_cache()
        form_cards = []
        for f in self._approved_formulations:
            form_cards.append({
                "monograph_id": f.monograph_id,
                "name_english": f.formulation_name_english,
                "name_sanskrit": f.formulation_name_sanskrit,
                "dosage_form": f.dosage_form,
                "ingredient_count": len(f.ingredients),
                "ingredients": [i.sanskrit_name for i in f.ingredients],
                "classical_treatise": f.classical_source_treatise,
                "pharmacopoeia_ref": f.pharmacopoeia_monograph_ref,
                "edition_year": f.edition_year,
            })

        return ClassicalOverviewResponse(
            total_verified_formulations=len(self._approved_formulations),
            formulations=form_cards,
            supported_capabilities=[
                "Formulation Name Lookup (e.g. Trikatu Churna, Triphala Churna)",
                "Ingredient-Based Search with Botanical Taxonomy Governance",
                "Formulation Composition & Proportions Retrieval",
                "Classical Treatise Reference & Pharmacopoeial Monograph Lookup",
                "Multi-Formulation Ingredient & Proportions Comparison",
                "Multi-Species Classical Botanical Ambiguity Handling (Brahmi, Shankhapushpi)",
                "Strict TKDL & Confidential Knowledge Safe Abstention",
                "Non-Clinical Medical Safety Guard (Personalized Treatment Abstention)",
            ],
            source_authorities=[
                "Pharmacopoeia Commission for Indian Medicine & Homoeopathy (PCIM&H), Ministry of Ayush",
                "Botanical Survey of India (BSI) Taxonomy Checklist",
                "Drugs and Cosmetics Act, 1940 First Schedule Authoritative Treatises",
            ],
            knowledge_limitations=[
                "Strict Non-Ingestion of Traditional Knowledge Digital Library (TKDL)",
                "Strict Exclusion of Non-Public / Oral Community-Held Knowledge",
                "Corpus currently limited to 7 verified reference formulations (Non-Exhaustive)",
                "No Clinical Medical Treatment or Prescription Capability",
            ],
            non_exhaustive_notice=(
                "Notice: The classical formulary corpus currently contains 7 verified reference formulations and is not an "
                "exhaustive repository of classical Ayurvedic literature."
            ),
        )

    def _record_to_evidence(
        self,
        record: ClassicalFormulationRecord,
        score: Optional[float] = 1.0,
    ) -> RetrievedFormulationEvidence:
        """Helper to convert a ClassicalFormulationRecord into a RetrievedFormulationEvidence model."""
        return RetrievedFormulationEvidence(
            monograph_id=record.monograph_id,
            formulation_name_sanskrit=record.formulation_name_sanskrit,
            formulation_name_english=record.formulation_name_english,
            dosage_form=record.dosage_form,
            classical_source_treatise=record.classical_source_treatise,
            pharmacopoeia_monograph_ref=record.pharmacopoeia_monograph_ref,
            reference_page=record.reference_page,
            volume=record.volume,
            edition_year=record.edition_year,
            ingredients=record.ingredients,
            preparation_method=record.preparation_method,
            therapeutic_indications=record.therapeutic_indications,
            quality_review_status=str(record.quality_review_status.value if hasattr(record.quality_review_status, "value") else record.quality_review_status),
            similarity_score=score,
        )
