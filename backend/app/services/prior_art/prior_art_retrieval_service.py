"""Prior-Art Evidentiary Matcher & Novelty Research Service.

Central service implementing the 13-step prior-art retrieval and comparison pipeline:
1. Validate proposed formulation input.
2. Normalize ingredient names.
3. Resolve canonical botanical identities.
4. Detect ambiguous species.
5. Retrieve candidates from approved classical formulary collection.
6. Compare composition and formulation attributes.
7. Calculate directional ingredient overlap S(A, B).
8. Evaluate modality similarity.
9. Evaluate source-documented indication similarity.
10. Assign similarity tiers.
11. Validate supporting citations.
12. Apply claim alignment, safety guards, and safe abstention.
13. Generate structured evidentiary report.

Enforces ADR-011 and Phase 4 Task 4.4 constraints:
- Refuses to determine novelty, non-novelty, patentability, inventive step, or FTO.
- Zero ingestion or querying of TKDL or confidential tribal knowledge.
- Preserves collection partition isolation.
- Mandates non-adjudication disclaimers and explicit corpus scope disclosures.
"""

import logging
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.schemas.classical_formulary import ClassicalFormulationRecord
from backend.app.schemas.classical_retrieval import AmbiguousBotanicalEntityInfo
from backend.app.schemas.prior_art import (
    CandidatePriorArtRecord,
    PriorArtCompareRequest,
    PriorArtCompareResponse,
    PriorArtMatchRequest,
    PriorArtMatchResponse,
    PriorArtOverviewResponse,
    ProposedFormulationInput,
    SimilarityTier,
)
from backend.app.services.botanical.entity_governance import BotanicalEntityGovernanceService
from backend.app.services.formulary.indexer import ClassicalFormularyIndexer
from backend.app.services.formulary.staging import ClassicalFormularyStagingService
from backend.app.services.prior_art.formulation_normalizer import (
    FormulationNormalizer,
    NormalizedProposedFormulation,
)
from backend.app.services.prior_art.ingredient_overlap_scorer import IngredientOverlapScorer
from backend.app.services.prior_art.novelty_safety_guard import (
    CORPUS_LIMITATION_DISCLAIMER,
    MANDATORY_PRIOR_ART_DISCLAIMER,
    NoveltySafetyGuard,
)
from backend.app.services.prior_art.prior_art_evidence_formatter import PriorArtEvidenceFormatter
from backend.app.services.prior_art.similarity_tier_classifier import SimilarityTierClassifier

logger = logging.getLogger(__name__)


class PriorArtRetrievalService:
    """Orchestrates evidentiary prior-art matching, overlap scoring, and tier classification."""

    def __init__(
        self,
        staging_service: Optional[ClassicalFormularyStagingService] = None,
        indexer: Optional[ClassicalFormularyIndexer] = None,
        botanical_service: Optional[BotanicalEntityGovernanceService] = None,
    ):
        self.staging_service = staging_service or ClassicalFormularyStagingService()
        self.indexer = indexer or ClassicalFormularyIndexer()
        self.botanical_service = botanical_service or BotanicalEntityGovernanceService()

        self.normalizer = FormulationNormalizer(self.botanical_service)
        self.overlap_scorer = IngredientOverlapScorer()
        self.tier_classifier = SimilarityTierClassifier()
        self.evidence_formatter = PriorArtEvidenceFormatter()
        self.safety_guard = NoveltySafetyGuard()

        # Cache approved monographs in memory
        self._approved_formulations: List[ClassicalFormulationRecord] = self.staging_service.list_approved_formulations()
        self._formulations_by_id: Dict[str, ClassicalFormulationRecord] = {
            f.monograph_id: f for f in self._approved_formulations
        }

    def _refresh_cache(self) -> None:
        """Refresh in-memory formulation cache."""
        self._approved_formulations = self.staging_service.list_approved_formulations()
        self._formulations_by_id = {f.monograph_id: f for f in self._approved_formulations}

    def match_prior_art(self, request: PriorArtMatchRequest) -> PriorArtMatchResponse:
        """Execute the full prior-art matching pipeline."""
        proposed_input = request.proposed_formulation

        # 1. Evaluate safety and non-adjudication guards across input text
        combined_text_fields = [
            proposed_input.formulation_name or "",
            proposed_input.modality or "",
            proposed_input.claimed_indication or "",
            proposed_input.research_context or "",
        ]
        for ing in proposed_input.ingredients:
            combined_text_fields.append(ing.name)
            if ing.sanskrit_name:
                combined_text_fields.append(ing.sanskrit_name)
            if ing.botanical_name:
                combined_text_fields.append(ing.botanical_name)
            if ing.notes:
                combined_text_fields.append(ing.notes)

        full_query_text = " ".join(combined_text_fields).strip()

        is_blocked, status_code, guard_reason = self.safety_guard.check_all_guards(full_query_text)
        if is_blocked:
            return PriorArtMatchResponse(
                query_status=status_code or "SAFE_ABSTENTION",
                explanation=guard_reason,
                candidates=[],
                total_candidates_found=0,
                botanical_ambiguity_warnings=[],
                statutory_context_summary=self.evidence_formatter.get_statutory_context(),
                evidentiary_limitations=self.evidence_formatter.get_evidentiary_limitations(),
                disclaimer=MANDATORY_PRIOR_ART_DISCLAIMER,
                corpus_limitation_notice=CORPUS_LIMITATION_DISCLAIMER,
            )

        # 2. Check for empty formulation input or insufficient composition data
        if not proposed_input.ingredients and not proposed_input.research_context:
            return PriorArtMatchResponse(
                query_status="INSUFFICIENT_EVIDENCE",
                explanation="No ingredient composition or research context supplied: a formulation title alone is insufficient to identify prior-art evidence.",
                candidates=[],
                total_candidates_found=0,
                botanical_ambiguity_warnings=[],
                statutory_context_summary=self.evidence_formatter.get_statutory_context(),
                evidentiary_limitations=self.evidence_formatter.get_evidentiary_limitations(),
                disclaimer=MANDATORY_PRIOR_ART_DISCLAIMER,
                corpus_limitation_notice=CORPUS_LIMITATION_DISCLAIMER,
            )

        # 3. Normalize proposed formulation & resolve botanical identities
        normalized = self.normalizer.normalize_formulation(proposed_input)

        # 4. Check available approved formulations
        if not self._approved_formulations:
            self._refresh_cache()

        if not self._approved_formulations:
            return PriorArtMatchResponse(
                query_status="INSUFFICIENT_EVIDENCE",
                explanation="Classical formulary corpus contains zero indexed formulation records.",
                candidates=[],
                total_candidates_found=0,
                botanical_ambiguity_warnings=normalized.ambiguity_warnings,
                statutory_context_summary=self.evidence_formatter.get_statutory_context(),
                evidentiary_limitations=self.evidence_formatter.get_evidentiary_limitations(),
                disclaimer=MANDATORY_PRIOR_ART_DISCLAIMER,
                corpus_limitation_notice=CORPUS_LIMITATION_DISCLAIMER,
            )

        # 5. Evaluate similarity against all approved classical monographs
        evaluated_candidates: List[CandidatePriorArtRecord] = []

        for ref_form in self._approved_formulations:
            # 5a. Calculate ingredient overlap
            overlap = self.overlap_scorer.calculate_overlap(normalized, ref_form)

            # 5b. Classify similarity tiers
            primary_tier, applicable_tiers, tier_explanations, mod_evidence, ind_evidence = (
                self.tier_classifier.classify_tiers(normalized, ref_form, overlap)
            )

            # Apply min_overlap_threshold filter if requested
            if request.min_overlap_threshold > 0.0 and overlap.overlap_score < request.min_overlap_threshold:
                continue

            # 5c. Format citation and statutory context
            citation = self.evidence_formatter.format_citation(ref_form)
            statutory_notes = self.evidence_formatter.get_statutory_context()

            candidate_record = CandidatePriorArtRecord(
                monograph_id=ref_form.monograph_id,
                formulation_name_sanskrit=ref_form.formulation_name_sanskrit,
                formulation_name_english=ref_form.formulation_name_english,
                dosage_form=ref_form.dosage_form,
                classical_source_treatise=ref_form.classical_source_treatise,
                pharmacopoeia_monograph_ref=ref_form.pharmacopoeia_monograph_ref,
                reference_page=ref_form.reference_page,
                volume=ref_form.volume,
                edition_year=ref_form.edition_year,
                primary_similarity_tier=primary_tier,
                applicable_tiers=applicable_tiers,
                tier_explanations=tier_explanations,
                ingredient_overlap=overlap,
                modality_match_evidence=mod_evidence,
                indication_match_evidence=ind_evidence,
                citation=citation,
                statutory_context=statutory_notes,
                relevance_rank=1,
            )
            evaluated_candidates.append(candidate_record)

        # 6. Rank candidates deterministically
        def tier_sort_key(record: CandidatePriorArtRecord) -> Tuple[int, float, int, float]:
            tier_weights = {
                SimilarityTier.EXACT_FORMULATION_MATCH: 1,
                SimilarityTier.INGREDIENT_OVERLAP: 2,
                SimilarityTier.SIMILAR_FORMULATION_MODALITY: 3,
                SimilarityTier.SIMILAR_THERAPEUTIC_INDICATION: 4,
                SimilarityTier.CONTEXTUAL_PRIOR_ART_RELEVANCE: 5,
            }
            tier_rank = tier_weights.get(record.primary_similarity_tier, 99)
            # Higher overlap score comes first
            overlap_score = -record.ingredient_overlap.overlap_score
            common_count = -record.ingredient_overlap.common_ingredient_count
            reverse_score = -record.ingredient_overlap.reverse_overlap_score
            return (tier_rank, overlap_score, common_count, reverse_score)

        evaluated_candidates.sort(key=tier_sort_key)

        # If all candidates have 0 overlap, 0 modality match, 0 indication match,
        # filter out completely irrelevant records unless research context was given
        meaningful_candidates = [
            c for c in evaluated_candidates
            if c.primary_similarity_tier != SimilarityTier.CONTEXTUAL_PRIOR_ART_RELEVANCE
        ]

        # If no meaningful match found, include top contextual candidates only if research context was given
        # and no min_overlap_threshold was enforced
        final_candidates: List[CandidatePriorArtRecord] = []
        if meaningful_candidates:
            final_candidates = meaningful_candidates[: request.max_candidates]
        elif proposed_input.research_context and request.min_overlap_threshold <= 0.0:
            final_candidates = evaluated_candidates[: min(2, request.max_candidates)]
        else:
            final_candidates = []

        # Assign deterministic 1-based ranks
        for idx, cand in enumerate(final_candidates, start=1):
            cand.relevance_rank = idx

        # Determine overall query status
        if not final_candidates and not meaningful_candidates:
            query_status = "INSUFFICIENT_EVIDENCE"
            explanation = (
                "No relevant classical prior-art records identified matching the proposed formulation's "
                "ingredients, modality, or therapeutic indication in the current PCIM&H index."
            )
        else:
            query_status = "SUCCESS"
            explanation = (
                f"Identified {len(final_candidates)} relevant classical formulation candidate(s) for documentary "
                f"prior-art research. Review itemized ingredient overlap ratios and pharmacopoeial pinpoints below."
            )

        return PriorArtMatchResponse(
            query_status=query_status,
            explanation=explanation,
            candidates=final_candidates,
            total_candidates_found=len(final_candidates),
            botanical_ambiguity_warnings=normalized.ambiguity_warnings,
            statutory_context_summary=self.evidence_formatter.get_statutory_context(),
            evidentiary_limitations=self.evidence_formatter.get_evidentiary_limitations(),
            disclaimer=MANDATORY_PRIOR_ART_DISCLAIMER,
            corpus_limitation_notice=CORPUS_LIMITATION_DISCLAIMER,
        )

    def compare_prior_art(self, request: PriorArtCompareRequest) -> PriorArtCompareResponse:
        """Compare a proposed formulation directly against specified classical monograph IDs."""
        proposed_input = request.proposed_formulation

        # 1. Guard check
        combined_text = " ".join(
            [proposed_input.formulation_name or "", proposed_input.modality or "", proposed_input.claimed_indication or ""]
            + [ing.name for ing in proposed_input.ingredients]
        )
        is_blocked, status_code, guard_reason = self.safety_guard.check_all_guards(combined_text)
        if is_blocked:
            return PriorArtCompareResponse(
                query_status=status_code or "SAFE_ABSTENTION",
                explanation=guard_reason,
                comparisons=[],
                botanical_ambiguity_warnings=[],
                evidentiary_limitations=self.evidence_formatter.get_evidentiary_limitations(),
                disclaimer=MANDATORY_PRIOR_ART_DISCLAIMER,
            )

        normalized = self.normalizer.normalize_formulation(proposed_input)
        comparisons: List[CandidatePriorArtRecord] = []

        for target_id in request.target_monograph_ids:
            ref_form = self._formulations_by_id.get(target_id.strip().lower())
            if not ref_form:
                continue

            overlap = self.overlap_scorer.calculate_overlap(normalized, ref_form)
            primary_tier, applicable_tiers, tier_explanations, mod_evidence, ind_evidence = (
                self.tier_classifier.classify_tiers(normalized, ref_form, overlap)
            )

            citation = self.evidence_formatter.format_citation(ref_form)
            record = CandidatePriorArtRecord(
                monograph_id=ref_form.monograph_id,
                formulation_name_sanskrit=ref_form.formulation_name_sanskrit,
                formulation_name_english=ref_form.formulation_name_english,
                dosage_form=ref_form.dosage_form,
                classical_source_treatise=ref_form.classical_source_treatise,
                pharmacopoeia_monograph_ref=ref_form.pharmacopoeia_monograph_ref,
                reference_page=ref_form.reference_page,
                volume=ref_form.volume,
                edition_year=ref_form.edition_year,
                primary_similarity_tier=primary_tier,
                applicable_tiers=applicable_tiers,
                tier_explanations=tier_explanations,
                ingredient_overlap=overlap,
                modality_match_evidence=mod_evidence,
                indication_match_evidence=ind_evidence,
                citation=citation,
                statutory_context=self.evidence_formatter.get_statutory_context(),
                relevance_rank=len(comparisons) + 1,
            )
            comparisons.append(record)

        if not comparisons:
            return PriorArtCompareResponse(
                query_status="INSUFFICIENT_EVIDENCE",
                explanation=f"None of the target monograph IDs ({', '.join(request.target_monograph_ids)}) were found in the index.",
                comparisons=[],
                botanical_ambiguity_warnings=normalized.ambiguity_warnings,
                evidentiary_limitations=self.evidence_formatter.get_evidentiary_limitations(),
                disclaimer=MANDATORY_PRIOR_ART_DISCLAIMER,
            )

        return PriorArtCompareResponse(
            query_status="SUCCESS",
            explanation=f"Successfully compared candidate formulation against {len(comparisons)} classical monograph(s).",
            comparisons=comparisons,
            botanical_ambiguity_warnings=normalized.ambiguity_warnings,
            evidentiary_limitations=self.evidence_formatter.get_evidentiary_limitations(),
            disclaimer=MANDATORY_PRIOR_ART_DISCLAIMER,
        )

    def get_overview(self) -> PriorArtOverviewResponse:
        """Return high-level metadata regarding prior-art matching capabilities and constraints."""
        tier_defs = {
            SimilarityTier.EXACT_FORMULATION_MATCH.value: (
                "Complete compositional identity across all confirmed ingredients, plant parts, recorded proportions, "
                "and formulation modality matching an approved classical monograph. Name match alone is insufficient."
            ),
            SimilarityTier.INGREDIENT_OVERLAP.value: (
                "Shares one or more confirmed ingredients with a documented classical monograph. Evaluated via directional "
                "ingredient overlap score S(A, B) = |I_A ∩ I_B| / |I_A|."
            ),
            SimilarityTier.SIMILAR_FORMULATION_MODALITY.value: (
                "Dosage form or pharmaceutical preparation type (e.g. Churna, Ghrita, Taila, Asava, Arishta) aligns with "
                "the documented classical formulation."
            ),
            SimilarityTier.SIMILAR_THERAPEUTIC_INDICATION.value: (
                "Documented classical therapeutic indications (Roga Rogadhikara) in the monograph align with claimed traditional "
                "indications. Reflects historical textual claims only, not contemporary clinical efficacy."
            ),
            SimilarityTier.CONTEXTUAL_PRIOR_ART_RELEVANCE.value: (
                "Background documentary reference from PCIM&H pharmacopoeias without direct composition, modality, or indication overlap."
            ),
        }

        statutory_context_dict = {title: desc for title, desc in PriorArtEvidenceFormatter.STATUTORY_PROVISIONS}

        return PriorArtOverviewResponse(
            service_name="IP-SAKTI Sahayak Prior-Art Evidentiary Matcher",
            description=(
                "Deterministic, citation-grounded research assistant for comparing candidate Ayurvedic formulations "
                "against public classical pharmacopoeial monographs. Assesses prior art across 5 distinct similarity tiers "
                "without issuing legal novelty, patentability, or freedom-to-operate opinions."
            ),
            authority_hierarchy=[
                "Primary Pharmacopoeial Authority: Pharmacopoeia Commission for Indian Medicine & Homoeopathy (PCIM&H), Ministry of Ayush",
                "Classical Literature Authority: First Schedule of the Drugs & Cosmetics Act, 1940 (54 authoritative treatises)",
                "Botanical Taxonomy Authority: Botanical Survey of India (BSI) / Plants of the World Online (POWO)",
                "Statutory Patent Guidelines: Indian Patent Office (IPO) Guidelines on Traditional Knowledge (2012)",
            ],
            verified_formulation_count=len(self._approved_formulations),
            supported_comparison_attributes=[
                "Active botanical and mineral ingredients",
                "Botanical binomial nomenclature and synonyms",
                "Multi-species classical ambiguity detection",
                "Plant parts used (Phala, Kanda, Twak, Patra, etc.)",
                "Quantitative proportions and ratios (e.g., 1:1:1)",
                "Dosage forms and modalities (Churna, Ghrita, Taila, etc.)",
                "Documented traditional therapeutic indications",
            ],
            similarity_tier_definitions=tier_defs,
            corpus_limitations=self.evidence_formatter.get_evidentiary_limitations(),
            statutory_patent_context=statutory_context_dict,
            disclaimer=MANDATORY_PRIOR_ART_DISCLAIMER,
        )
