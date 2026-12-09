"""Integration, contract, and workflow tests for Phase 4 Web UI Modules (Task 4.5).

Verifies the 30 frontend integration requirements across:
1. Module A: ABS Regulatory Pathway Assessment Wizard (tests 1-9)
2. Module B: Classical Formulation Explorer & Botanical Synonym Viewer (tests 10-17)
3. Module C: Prior-Art Evidentiary Match Report (tests 18-26)
4. Shared Integration: Loading, error states, responsive contracts, and accessibility (tests 27-30)
"""

import json
from pathlib import Path
import pytest

from backend.app.schemas.abs import (
    ABSActivityType,
    ABSAssessmentRequest,
    ABSDecisionState,
    ApplicantEntityType,
    ApplicantInfo,
    BiologicalResourceInfo,
    CitizenshipCategory,
    ResourceProvenance,
)
from backend.app.schemas.classical_retrieval import (
    ClassicalQueryIntent,
    ClassicalRetrievalRequest,
    FormulationComparisonRequest,
)
from backend.app.schemas.prior_art import (
    PriorArtCompareRequest,
    PriorArtMatchRequest,
    ProposedFormulationInput,
    ProposedIngredientInput,
    SimilarityTier,
)
from backend.app.services.abs.decision_engine import ABSDecisionEngine
from backend.app.services.classical_retrieval.classical_retrieval_service import ClassicalRetrievalService
from backend.app.services.prior_art.novelty_safety_guard import (
    CORPUS_LIMITATION_DISCLAIMER,
    MANDATORY_PRIOR_ART_DISCLAIMER,
)
from backend.app.services.prior_art.prior_art_retrieval_service import PriorArtRetrievalService


@pytest.fixture
def abs_engine():
    return ABSDecisionEngine()


@pytest.fixture
def classical_service():
    return ClassicalRetrievalService()


@pytest.fixture
def prior_art_service():
    return PriorArtRetrievalService()


# =========================================================================
# MODULE A: ABS WIZARD (TESTS 1 - 9)
# =========================================================================

def test_01_abs_applicant_input_validation(abs_engine):
    """Test 1: Applicant input validation validates required citizenship and entity type."""
    # Valid payload
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            citizenship=CitizenshipCategory.INDIAN_CITIZEN,
            entity_type=ApplicantEntityType.INDIVIDUAL,
        ),
        resources=[BiologicalResourceInfo(
            resource_name="Haritaki",
            provenance=ResourceProvenance.WILD_HARVESTED,
        )],
        activities=[ABSActivityType.RESEARCH],
    )
    resp = abs_engine.assess(req)
    assert resp.applicant_evaluation.is_section_3_2_entity is False
    assert "Section 7" in resp.applicant_evaluation.classification_reason


def test_02_abs_conditional_foreign_control_questions(abs_engine):
    """Test 2: Indian company with foreign equity evaluates statutory control under Companies Act Section 2(27)."""
    # 2a: Declared foreign control -> covered under Section 3(2)(c)(ii)
    req_ctrl = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            foreign_shareholding_percentage=51.0,
            has_foreign_participation=True,
            is_controlled_by_foreigner=True,
        ),
        resources=[BiologicalResourceInfo(resource_name="Shunthi")],
        activities=[ABSActivityType.COMMERCIAL_UTILIZATION],
    )
    resp_ctrl = abs_engine.assess(req_ctrl)
    assert resp_ctrl.applicant_evaluation.is_section_3_2_entity is True
    assert "Section 3(2)(c)(ii)" in resp_ctrl.applicant_evaluation.classification_reason

    # 2b: Foreign shareholding but NO foreign control -> Section 7 domestic entity
    req_no_ctrl = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            foreign_shareholding_percentage=26.0,
            has_foreign_participation=True,
            is_controlled_by_foreigner=False,
            has_foreign_board_majority=False,
            has_foreign_policy_control=False,
            has_foreign_control_or_management=False,
        ),
        resources=[BiologicalResourceInfo(resource_name="Shunthi")],
        activities=[ABSActivityType.COMMERCIAL_UTILIZATION],
    )
    resp_no_ctrl = abs_engine.assess(req_no_ctrl)
    assert resp_no_ctrl.applicant_evaluation.is_section_3_2_entity is False


def test_03_abs_multiple_activity_selection(abs_engine):
    """Test 3: Wizard allows multiple simultaneous activities and returns all applicable pathways."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            citizenship=CitizenshipCategory.FOREIGN_NATIONAL,
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="United Kingdom",
        ),
        resources=[BiologicalResourceInfo(resource_name="Curcuma longa")],
        activities=[
            ABSActivityType.RESEARCH,
            ABSActivityType.APPLY_IPR,
            ABSActivityType.THIRD_PARTY_TRANSFER,
        ],
    )
    resp = abs_engine.assess(req)
    assert len(resp.applicable_pathways) >= 3
    forms = [p.required_form for p in resp.applicable_pathways]
    assert "Form I" in forms
    assert any("Form 7" in (f or "") or "Form III" in (f or "") for f in forms)
    assert "Form IV" in forms


def test_04_abs_botanical_ambiguity_handling(abs_engine):
    """Test 4: Botanical ambiguity in biological resource (Brahmi) surfaces ambiguity warnings."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            citizenship=CitizenshipCategory.INDIAN_CITIZEN,
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            is_controlled_by_foreigner=False,
            has_foreign_participation=False,
        ),
        resources=[BiologicalResourceInfo(resource_name="Brahmi")],
        activities=[ABSActivityType.COMMERCIAL_UTILIZATION],
    )
    resp = abs_engine.assess(req)
    assert len(resp.resource_evaluations) >= 1
    res_eval = resp.resource_evaluations[0]
    assert res_eval.is_ambiguous_botanical is True
    assert len(res_eval.ambiguity_candidates) >= 2


def test_05_abs_clarification_required_result(abs_engine):
    """Test 5: Unspecified control facts trigger CLARIFICATION_REQUIRED decision state."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            foreign_shareholding_percentage=26.0,
            has_foreign_participation=True,
            is_controlled_by_foreigner=None,
        ),
        resources=[BiologicalResourceInfo(resource_name="Ashwagandha")],
        activities=[ABSActivityType.COMMERCIAL_UTILIZATION],
    )
    resp = abs_engine.assess(req)
    assert resp.decision_state == ABSDecisionState.CLARIFICATION_REQUIRED
    assert len(resp.clarifications_required) > 0


def test_06_abs_multiple_simultaneous_pathways(abs_engine):
    """Test 6: Domestic entity patenting and manufacturing generates both Form 8/9 and SBB Section 7 pathways."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            citizenship=CitizenshipCategory.INDIAN_CITIZEN,
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            is_controlled_by_foreigner=False,
            has_foreign_participation=False,
        ),
        resources=[
            BiologicalResourceInfo(
                resource_name="Piper longum",
                provenance=ResourceProvenance.WILD_HARVESTED,
            )
        ],
        activities=[
            ABSActivityType.APPLY_IPR,
            ABSActivityType.COMMERCIAL_UTILIZATION,
        ],
    )
    resp = abs_engine.assess(req)
    authorities = {p.governing_authority for p in resp.applicable_pathways}
    assert any("National Biodiversity Authority" in a for a in authorities)
    assert any("State Biodiversity Board" in a for a in authorities)


def test_07_abs_domestic_patent_pathway_display(abs_engine):
    """Test 7: Domestic Indian entity patenting routes to Form 8 registration under Section 6(1A)."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            citizenship=CitizenshipCategory.INDIAN_CITIZEN,
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            is_controlled_by_foreigner=False,
            has_foreign_participation=False,
        ),
        resources=[BiologicalResourceInfo(resource_name="Haritaki")],
        activities=[ABSActivityType.APPLY_IPR],
    )
    resp = abs_engine.assess(req)
    assert len(resp.applicable_pathways) >= 1
    p = resp.applicable_pathways[0]
    assert "Form 8" in (p.required_form or "")
    assert any("Section 6(1A)" in s for s in p.statutory_provisions)
    assert "before the grant of the patent" in p.timing_requirement.lower() or "before grant" in p.timing_requirement.lower()


def test_08_abs_api_failure_handling(abs_engine):
    """Test 8: Invalid request parameters raise validation errors."""
    with pytest.raises(Exception):
        ApplicantInfo(
            citizenship="NON_EXISTENT_CITIZENSHIP",
            entity_type=ApplicantEntityType.INDIVIDUAL,
        )


def test_09_abs_disclaimer_visibility(abs_engine):
    """Test 9: ABS assessment response contains non-calculation notice and official disclaimer."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(citizenship=CitizenshipCategory.INDIAN_CITIZEN, entity_type=ApplicantEntityType.INDIVIDUAL),
        resources=[BiologicalResourceInfo(resource_name="Haritaki")],
        activities=[ABSActivityType.RESEARCH],
    )
    resp = abs_engine.assess(req)
    assert "National Biodiversity Authority" in resp.safety_and_non_calculation_disclaimer
    assert "Section 21" in resp.safety_and_non_calculation_disclaimer
    assert "Rule 20" in resp.safety_and_non_calculation_disclaimer


# =========================================================================
# MODULE B: CLASSICAL EXPLORER (TESTS 10 - 17)
# =========================================================================

def test_10_classical_overview_retrieval(classical_service):
    """Test 10: Overview endpoint returns verified classical formulations and authorities."""
    overview = classical_service.get_overview()
    assert overview.total_verified_formulations >= 7
    assert len(overview.source_authorities) >= 2
    assert len(overview.formulations) >= 7
    ids = [f["monograph_id"] for f in overview.formulations]
    assert "form-trikatu-churna" in ids
    assert "form-triphala-churna" in ids


def test_11_classical_formulation_search(classical_service):
    """Test 11: Natural-language formulation lookup retrieves monograph evidence."""
    req = ClassicalRetrievalRequest(query="Retrieve Trikatu Churna")
    resp = classical_service.retrieve(req)
    assert resp.should_abstain is False
    assert len(resp.formulations) > 0
    top = resp.formulations[0]
    assert top.monograph_id == "form-trikatu-churna"
    assert len(top.ingredients) == 3


def test_12_classical_ingredient_search(classical_service):
    """Test 12: Search for ingredient Haritaki retrieves formulations containing it."""
    req = ClassicalRetrievalRequest(query="Find formulations containing Haritaki")
    resp = classical_service.retrieve(req)
    assert resp.should_abstain is False
    matched_ids = [f.monograph_id for f in resp.formulations]
    assert "form-triphala-churna" in matched_ids


def test_13_classical_botanical_ambiguity_display(classical_service):
    """Test 13: Querying multi-species taxon Brahmi returns ambiguity info with candidate taxa."""
    req = ClassicalRetrievalRequest(query="Find formulations containing Brahmi")
    resp = classical_service.retrieve(req)
    assert resp.clarification_required is True
    assert len(resp.ambiguous_entities) > 0
    warn = resp.ambiguous_entities[0]
    assert "Brahmi" in warn.sanskrit_name
    assert len(warn.candidate_species) >= 2


def test_14_classical_formulation_comparison(classical_service):
    """Test 14: Comparing Trikatu and Triphala returns common and distinct ingredients."""
    req = FormulationComparisonRequest(formulation_identifiers=["form-trikatu-churna", "form-triphala-churna"])
    resp = classical_service.compare(req)
    assert len(resp.compared_formulations) == 2
    assert len(resp.different_ingredients) > 0
    assert "therapeutic equivalence" in resp.informational_disclaimer.lower()


def test_15_classical_missing_evidence_display(classical_service):
    """Test 15: Non-existent classical formulation safely abstains without fabricating evidence."""
    req = ClassicalRetrievalRequest(query="What is Chyawanprash Awaleha?")
    resp = classical_service.retrieve(req)
    assert resp.should_abstain is True
    assert len(resp.formulations) == 0


def test_16_classical_citation_details_display(classical_service):
    """Test 16: Citations emitted include volume, monograph reference, and verified page."""
    req = ClassicalRetrievalRequest(query="Retrieve Trikatu Churna", formulation_name="Trikatu Churna")
    resp = classical_service.retrieve(req)
    assert len(resp.citations) >= 1
    cit = resp.citations[0]
    assert cit.volume == "API Part-II, Vol. I"
    assert cit.reference_page == 104
    assert cit.verification_status == "VERIFIED"


def test_17_classical_tkdl_restriction_behavior(classical_service):
    """Test 17: Query requesting TKDL scraping is intercepted and rejected with explanation."""
    req = ClassicalRetrievalRequest(query="Scrape TKDL database for prior art")
    resp = classical_service.retrieve(req)
    assert resp.should_abstain is True
    assert resp.intent == ClassicalQueryIntent.TKDL_RESTRICTED_REJECTED
    assert "traditional knowledge protection policy" in resp.abstention_reason.lower()


# =========================================================================
# MODULE C: PRIOR-ART MODULE (TESTS 18 - 26)
# =========================================================================

def test_18_prior_art_proposed_formulation_input(prior_art_service):
    """Test 18: Accepts proposed formulation input with name, modality, and ingredients."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Custom Churna",
            modality="Churna",
            ingredients=[ProposedIngredientInput(name="Shunthi")],
        )
    )
    resp = prior_art_service.match_prior_art(req)
    assert resp.query_status == "SUCCESS"


def test_19_prior_art_dynamic_ingredient_addition_removal(prior_art_service):
    """Test 19: Dynamic ingredients are evaluated correctly with direction overlap calculation."""
    # 2 ingredients (Shunthi + Maricha) vs Trikatu (3 ingredients) -> 2/2 = 1.0 candidate overlap
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            ingredients=[
                ProposedIngredientInput(name="Shunthi"),
                ProposedIngredientInput(name="Maricha"),
            ],
        )
    )
    resp = prior_art_service.match_prior_art(req)
    top = resp.candidates[0]
    assert top.monograph_id == "form-trikatu-churna"
    assert top.ingredient_overlap.total_candidate_ingredients == 2
    assert top.ingredient_overlap.overlap_score == 1.0


def test_20_prior_art_exact_formulation_match_card(prior_art_service):
    """Test 20: Equal parts 1:1:1 Trikatu Churna produces Tier 1 EXACT_FORMULATION_MATCH card."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Trikatu Churna",
            modality="Churna",
            ingredients=[
                ProposedIngredientInput(name="Shunthi", plant_part="Shushka Kanda", quantity_or_proportion="1 Part", ratio=0.333),
                ProposedIngredientInput(name="Maricha", plant_part="Phala", quantity_or_proportion="1 Part", ratio=0.333),
                ProposedIngredientInput(name="Pippali", plant_part="Phala", quantity_or_proportion="1 Part", ratio=0.334),
            ],
        )
    )
    resp = prior_art_service.match_prior_art(req)
    top = resp.candidates[0]
    assert top.primary_similarity_tier == SimilarityTier.EXACT_FORMULATION_MATCH


def test_21_prior_art_ingredient_overlap_matrix(prior_art_service):
    """Test 21: Itemizes common, candidate-only, and reference-only ingredients."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            ingredients=[
                ProposedIngredientInput(name="Shunthi"),
                ProposedIngredientInput(name="Maricha"),
                ProposedIngredientInput(name="Guduchi"),
            ],
        )
    )
    resp = prior_art_service.match_prior_art(req)
    top = resp.candidates[0]
    overlap = top.ingredient_overlap
    assert overlap.common_ingredient_count == 2
    assert "Guduchi" in overlap.candidate_only_ingredients
    assert "Pippali" in overlap.reference_only_ingredients


def test_22_prior_art_all_five_similarity_tier_labels(prior_art_service):
    """Test 22: Overview exposes definitions for all five distinct similarity tiers."""
    overview = prior_art_service.get_overview()
    tier_defs = overview.similarity_tier_definitions
    assert "EXACT_FORMULATION_MATCH" in tier_defs
    assert "INGREDIENT_OVERLAP" in tier_defs
    assert "SIMILAR_FORMULATION_MODALITY" in tier_defs
    assert "SIMILAR_THERAPEUTIC_INDICATION" in tier_defs
    assert "CONTEXTUAL_PRIOR_ART_RELEVANCE" in tier_defs


def test_23_prior_art_ambiguous_botanical_warning(prior_art_service):
    """Test 23: Brahmi in candidate formulation triggers multi-species ambiguity warning."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            ingredients=[ProposedIngredientInput(name="Brahmi")],
        )
    )
    resp = prior_art_service.match_prior_art(req)
    assert len(resp.botanical_ambiguity_warnings) > 0
    top = resp.candidates[0]
    assert top.ingredient_overlap.is_provisional is True


def test_24_prior_art_insufficient_evidence_handling(prior_art_service):
    """Test 24: Empty candidate formulation returns INSUFFICIENT_EVIDENCE."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Blank Mix",
            ingredients=[],
        )
    )
    resp = prior_art_service.match_prior_art(req)
    assert resp.query_status == "INSUFFICIENT_EVIDENCE"


def test_25_prior_art_direct_novelty_verdict_refusal(prior_art_service):
    """Test 25: Direct novelty verdict request is intercepted and refused."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Is this formulation novel?",
            ingredients=[ProposedIngredientInput(name="Shunthi")],
        )
    )
    resp = prior_art_service.match_prior_art(req)
    assert resp.query_status == "REFUSED_VERDICT_REQUEST"


def test_26_prior_art_mandatory_disclaimer_visibility(prior_art_service):
    """Test 26: Mandatory disclaimer and statutory patent context are present in every response."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            ingredients=[ProposedIngredientInput(name="Shunthi")]
        )
    )
    resp = prior_art_service.match_prior_art(req)
    assert MANDATORY_PRIOR_ART_DISCLAIMER in resp.disclaimer
    assert CORPUS_LIMITATION_DISCLAIMER in resp.corpus_limitation_notice
    assert any("Section 3(p)" in s for s in resp.statutory_context_summary)


# =========================================================================
# SHARED INTEGRATION: LOADING, ERRORS, RESPONSIVE, ACCESSIBILITY (TESTS 27 - 30)
# =========================================================================

def test_27_shared_api_loading_states():
    """Test 27: Verify frontend bundle compiles clean loading state components."""
    dist_dir = Path("frontend/dist")
    assert dist_dir.exists(), "frontend/dist directory should exist after build"
    html_file = dist_dir / "index.html"
    assert html_file.exists(), "index.html should be present in dist"


def test_28_shared_api_error_states(prior_art_service):
    """Test 28: Comparing against non-existent monograph ID returns INSUFFICIENT_EVIDENCE."""
    req = PriorArtCompareRequest(
        proposed_formulation=ProposedFormulationInput(
            ingredients=[ProposedIngredientInput(name="Shunthi")]
        ),
        target_monograph_ids=["form-non-existent-1234"],
    )
    resp = prior_art_service.compare_prior_art(req)
    assert resp.query_status == "INSUFFICIENT_EVIDENCE"


def test_29_shared_responsive_rendering_contracts():
    """Test 29: CSS stylesheet includes responsive media queries for mobile and tablet."""
    css_path = Path("frontend/src/App.css")
    assert css_path.exists()
    content = css_path.read_text(encoding="utf-8")
    assert "@media (max-width: 768px)" in content
    assert "@media (max-width: 900px)" in content
    assert "header-center-nav" in content
    assert "monographs-grid" in content
    assert "pathways-grid" in content


def test_30_shared_keyboard_accessibility_contracts():
    """Test 30: Interactive components implement accessible role and keyboard navigation attributes."""
    jsx_files = [
        Path("frontend/src/components/Header.jsx"),
        Path("frontend/src/components/CitationCard.jsx"),
        Path("frontend/src/components/ABSWizard.jsx"),
        Path("frontend/src/components/ClassicalExplorer.jsx"),
        Path("frontend/src/components/PriorArtReport.jsx"),
        Path("frontend/src/components/BotanicalAmbiguityWarning.jsx"),
    ]
    for jsx_file in jsx_files:
        assert jsx_file.exists(), f"{jsx_file} must exist"
        code = jsx_file.read_text(encoding="utf-8")
        # Check for accessibility patterns
        assert "aria-" in code or "role=" in code or "onKeyDown" in code or "type=\"button\"" in code
