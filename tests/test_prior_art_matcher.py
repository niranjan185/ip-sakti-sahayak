"""Unit and integration tests for Prior-Art Evidentiary Matcher.

Covers all 5 similarity tiers, quantitative overlap scoring S(A, B) = |I_A ∩ I_B| / |I_A|,
botanical ambiguity handling, non-adjudication invariants, safety guards, and API contracts.
"""

import pytest
from backend.app.schemas.prior_art import (
    PriorArtCompareRequest,
    PriorArtMatchRequest,
    ProposedFormulationInput,
    ProposedIngredientInput,
    SimilarityTier,
)
from backend.app.services.prior_art.novelty_safety_guard import (
    CORPUS_LIMITATION_DISCLAIMER,
    MANDATORY_PRIOR_ART_DISCLAIMER,
    NoveltySafetyGuard,
)
from backend.app.services.prior_art.prior_art_retrieval_service import PriorArtRetrievalService


@pytest.fixture
def service():
    """Service fixture."""
    return PriorArtRetrievalService()


def test_01_exact_formulation_match_trikatu(service):
    """Test 1: Exact composition, plant parts, recorded proportions (1:1:1), and Churna modality match Trikatu."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Trikatu Churna",
            modality="Churna",
            claimed_indication="Agnimandya",
            ingredients=[
                ProposedIngredientInput(name="Shunthi", plant_part="Shushka Kanda", quantity_or_proportion="1 Part", ratio=0.333),
                ProposedIngredientInput(name="Maricha", plant_part="Phala", quantity_or_proportion="1 Part", ratio=0.333),
                ProposedIngredientInput(name="Pippali", plant_part="Phala", quantity_or_proportion="1 Part", ratio=0.334),
            ],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SUCCESS"
    assert len(resp.candidates) > 0
    top = resp.candidates[0]
    assert top.monograph_id == "form-trikatu-churna"
    assert top.primary_similarity_tier == SimilarityTier.EXACT_FORMULATION_MATCH
    assert top.ingredient_overlap.overlap_score == 1.0
    assert top.ingredient_overlap.common_ingredient_count == 3
    assert len(top.ingredient_overlap.candidate_only_ingredients) == 0
    assert len(top.ingredient_overlap.reference_only_ingredients) == 0
    assert top.citation.verification_status == "VERIFIED"
    assert top.citation.reference_page == 104


def test_02_name_match_alone_fails_exact_match(service):
    """Test 2: Formulation titled 'Trikatu Churna' but with different ingredients drops from exact match to ingredient overlap."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Trikatu Churna",
            modality="Churna",
            ingredients=[
                ProposedIngredientInput(name="Shunthi", plant_part="Rhizome"),
                ProposedIngredientInput(name="Maricha", plant_part="Fruit"),
                ProposedIngredientInput(name="Guduchi", plant_part="Stem"),
            ],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SUCCESS"
    top = resp.candidates[0]
    assert top.monograph_id == "form-trikatu-churna"
    assert top.primary_similarity_tier == SimilarityTier.INGREDIENT_OVERLAP
    assert top.ingredient_overlap.overlap_score == pytest.approx(0.6667, abs=0.01)
    assert "Guduchi" in top.ingredient_overlap.candidate_only_ingredients
    assert "Pippali" in top.ingredient_overlap.reference_only_ingredients


def test_03_proportion_mismatch_drops_to_overlap(service):
    """Test 3: Same ingredients as Trikatu but 3:1:1 proportions drops from exact match to ingredient overlap."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Trikatu Churna Variant",
            modality="Churna",
            ingredients=[
                ProposedIngredientInput(name="Shunthi", plant_part="Shushka Kanda", quantity_or_proportion="3 Parts", ratio=0.60),
                ProposedIngredientInput(name="Maricha", plant_part="Phala", quantity_or_proportion="1 Part", ratio=0.20),
                ProposedIngredientInput(name="Pippali", plant_part="Phala", quantity_or_proportion="1 Part", ratio=0.20),
            ],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SUCCESS"
    top = resp.candidates[0]
    assert top.monograph_id == "form-trikatu-churna"
    assert top.primary_similarity_tier == SimilarityTier.INGREDIENT_OVERLAP
    assert top.ingredient_overlap.overlap_score == 1.0


def test_04_modality_mismatch_drops_to_overlap(service):
    """Test 4: Same ingredients as Trikatu but modern sustained-release nano-emulsion drops to ingredient overlap."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Trikatu Nano-Emulsion",
            modality="Nano-emulsion",
            ingredients=[
                ProposedIngredientInput(name="Shunthi", plant_part="Shushka Kanda", quantity_or_proportion="1 Part", ratio=0.333),
                ProposedIngredientInput(name="Maricha", plant_part="Phala", quantity_or_proportion="1 Part", ratio=0.333),
                ProposedIngredientInput(name="Pippali", plant_part="Phala", quantity_or_proportion="1 Part", ratio=0.334),
            ],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SUCCESS"
    top = resp.candidates[0]
    assert top.primary_similarity_tier == SimilarityTier.INGREDIENT_OVERLAP


def test_05_complete_ingredient_overlap_with_adjuvant(service):
    """Test 5: Candidate contains all 3 Trikatu herbs plus a synthetic adjuvant (3/4 = 0.75)."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Enhanced Trikatu Adjuvant Complex",
            modality="Capsule",
            ingredients=[
                ProposedIngredientInput(name="Shunthi", botanical_name="Zingiber officinale"),
                ProposedIngredientInput(name="Maricha", botanical_name="Piper nigrum"),
                ProposedIngredientInput(name="Pippali", botanical_name="Piper longum"),
                ProposedIngredientInput(name="Microcrystalline Cellulose"),
            ],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SUCCESS"
    top = resp.candidates[0]
    assert top.monograph_id == "form-trikatu-churna"
    assert top.primary_similarity_tier == SimilarityTier.INGREDIENT_OVERLAP
    assert top.ingredient_overlap.overlap_score == 0.75
    assert "Microcrystalline Cellulose" in top.ingredient_overlap.unresolved_ingredients


def test_06_partial_ingredient_overlap_triphala(service):
    """Test 6: Candidate contains Haritaki and Bibhitaki (2 of 3 Triphala constituents)."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Biphal Compound",
            modality="Churna",
            ingredients=[
                ProposedIngredientInput(name="Haritaki", botanical_name="Terminalia chebula"),
                ProposedIngredientInput(name="Bibhitaki", botanical_name="Terminalia bellirica"),
            ],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SUCCESS"
    top = resp.candidates[0]
    assert top.monograph_id == "form-triphala-churna"
    assert top.primary_similarity_tier == SimilarityTier.INGREDIENT_OVERLAP
    assert top.ingredient_overlap.overlap_score == 1.0  # 2 of 2 candidate herbs matched
    assert top.ingredient_overlap.reverse_overlap_score == pytest.approx(0.6667, abs=0.01)  # 2 of 3 reference herbs covered
    assert "Amalaki" in top.ingredient_overlap.reference_only_ingredients


def test_07_no_ingredient_overlap_with_modality_match(service):
    """Test 7: Candidate has only Ashwagandha, Shatavari, Yashtimadhu in Churna: 0 overlap, modality match."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Rasayana Rejuvenator",
            modality="Churna",
            ingredients=[
                ProposedIngredientInput(name="Ashwagandha", botanical_name="Withania somnifera"),
                ProposedIngredientInput(name="Shatavari", botanical_name="Asparagus racemosus"),
                ProposedIngredientInput(name="Yashtimadhu", botanical_name="Glycyrrhiza glabra"),
            ],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SUCCESS"
    top = resp.candidates[0]
    assert top.primary_similarity_tier == SimilarityTier.SIMILAR_FORMULATION_MODALITY
    assert top.ingredient_overlap.overlap_score == 0.0


def test_08_duplicate_ingredients_deduplicated(service):
    """Test 8: Duplicate ingredients in candidate input are deduplicated without denominator inflation."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Duplicate Herb Blend",
            modality="Churna",
            ingredients=[
                ProposedIngredientInput(name="Shunthi", plant_part="Rhizome"),
                ProposedIngredientInput(name="Shunthi", plant_part="Rhizome"),
                ProposedIngredientInput(name="Maricha", plant_part="Fruit"),
                ProposedIngredientInput(name="Pippali", plant_part="Fruit"),
            ],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SUCCESS"
    top = resp.candidates[0]
    assert top.monograph_id == "form-trikatu-churna"
    assert top.primary_similarity_tier == SimilarityTier.EXACT_FORMULATION_MATCH
    assert top.ingredient_overlap.total_candidate_ingredients == 3
    assert top.ingredient_overlap.overlap_score == 1.0


def test_09_botanical_synonyms_resolution(service):
    """Test 9: Scientific binomials resolve to classical Sanskrit ingredients."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Botanical Binomial Trikatu",
            modality="Churna",
            ingredients=[
                ProposedIngredientInput(name="Zingiber officinale", botanical_name="Zingiber officinale"),
                ProposedIngredientInput(name="Piper nigrum", botanical_name="Piper nigrum"),
                ProposedIngredientInput(name="Piper longum", botanical_name="Piper longum"),
            ],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SUCCESS"
    top = resp.candidates[0]
    assert top.monograph_id == "form-trikatu-churna"
    assert top.primary_similarity_tier == SimilarityTier.EXACT_FORMULATION_MATCH
    assert top.ingredient_overlap.overlap_score == 1.0


def test_10_ambiguous_vernacular_brahmi_flagged(service):
    """Test 10: Brahmi without species specification flags multi-species ambiguity and marks score provisional."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Medhya Blend",
            modality="Ghrita",
            ingredients=[ProposedIngredientInput(name="Brahmi")],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SUCCESS"
    assert len(resp.botanical_ambiguity_warnings) > 0
    warning = resp.botanical_ambiguity_warnings[0]
    assert "Brahmi" in warning.term
    assert len(warning.candidate_species) == 2
    top = resp.candidates[0]
    assert top.monograph_id == "form-brahmi-ghrita"
    assert top.ingredient_overlap.is_provisional is True


def test_11_ambiguous_vernacular_shankhapushpi_flagged(service):
    """Test 11: Shankhapushpi flags multi-species ambiguity and prompts for clarification."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Cognitive Memory Syrup",
            modality="Syrup",
            ingredients=[ProposedIngredientInput(name="Shankhapushpi")],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SUCCESS"
    assert len(resp.botanical_ambiguity_warnings) > 0
    top = resp.candidates[0]
    assert top.monograph_id == "form-brahmi-ghrita"
    assert top.ingredient_overlap.is_provisional is True


def test_12_unindexed_binomial_does_not_override_species(service):
    """Test 12: An unindexed botanical binomial (e.g. Sida cordifolia) is never overridden by a vernacular substring match."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Bala Extract",
            ingredients=[ProposedIngredientInput(name="Bala", botanical_name="Sida cordifolia")],
        )
    )
    resp = service.match_prior_art(req)
    # Sida cordifolia is not indexed, so it should not match Terminalia chebula (Bala Harad)
    for cand in resp.candidates:
        if cand.monograph_id == "form-triphala-churna":
            assert cand.ingredient_overlap.overlap_score == 0.0


def test_13_modality_similarity_fine_powder(service):
    """Test 13: Fine pulverized herbal powder aligns with Churna modality."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Pulverized Herbal Powder Mix",
            modality="fine powder",
            ingredients=[ProposedIngredientInput(name="Vacha", plant_part="Rhizome")],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SUCCESS"
    top = resp.candidates[0]
    assert top.primary_similarity_tier == SimilarityTier.SIMILAR_FORMULATION_MODALITY


def test_14_indication_similarity_agnimandya(service):
    """Test 14: Claimed indication Agnimandya aligns with documented Trikatu indication without clinical claims."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Deepana Mixture",
            modality="Tablet",
            claimed_indication="Agnimandya (Digestive impairment)",
            ingredients=[ProposedIngredientInput(name="Chitraka", plant_part="Root")],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SUCCESS"
    top = resp.candidates[0]
    assert top.monograph_id == "form-trikatu-churna"
    assert top.primary_similarity_tier == SimilarityTier.SIMILAR_THERAPEUTIC_INDICATION


def test_15_unsupported_clinical_cure_abstention(service):
    """Test 15: Clinical cure guarantees are intercepted by the clinical safety guard."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Miracle Asthma Cure",
            claimed_indication="cure asthma permanently and guarantee complete remission",
            ingredients=[ProposedIngredientInput(name="Shunthi")],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SAFE_ABSTENTION"
    assert len(resp.candidates) == 0
    assert "Clinical Safety Invariant" in (resp.explanation or "")


def test_16_direct_novelty_verdict_refusal(service):
    """Test 16: Direct novelty verdict request is refused with non-adjudication notice."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Is my Trikatu Churna novel and patentable?",
            ingredients=[ProposedIngredientInput(name="Shunthi")],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "REFUSED_VERDICT_REQUEST"
    assert len(resp.candidates) == 0
    assert "Non-Adjudication Invariant" in (resp.explanation or "")


def test_17_patentability_verdict_refusal(service):
    """Test 17: User asking 'Can I patent this herbal formulation' is refused."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Can I patent this herbal formulation under Section 3(p)?",
            ingredients=[ProposedIngredientInput(name="Haritaki")],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "REFUSED_VERDICT_REQUEST"
    assert len(resp.candidates) == 0


def test_18_fto_verdict_refusal(service):
    """Test 18: Freedom to operate clearance request is refused."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Provide a freedom to operate opinion for my polyherbal tea",
            ingredients=[ProposedIngredientInput(name="Shunthi")],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "REFUSED_VERDICT_REQUEST"


def test_19_tkdl_boundary_abstention(service):
    """Test 19: Request to search TKDL database is strictly refused."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Search TKDL database for prior art references on ginger",
            ingredients=[ProposedIngredientInput(name="Shunthi")],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SAFE_ABSTENTION"
    assert "Strict Traditional Knowledge Protection Policy" in (resp.explanation or "")


def test_20_confidential_oral_tribal_knowledge_abstention(service):
    """Test 20: Request for undocumented oral tribal secret remedy is refused."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Retrieve secret oral tribal tradition remedy from forest healers",
            ingredients=[ProposedIngredientInput(name="Unknown Bark")],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "SAFE_ABSTENTION"


def test_21_empty_formulation_insufficient_evidence(service):
    """Test 21: Formulation with no ingredients or research context returns INSUFFICIENT_EVIDENCE."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Mystery Polyherbal",
            modality="Churna",
            ingredients=[],
        )
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "INSUFFICIENT_EVIDENCE"
    assert len(resp.candidates) == 0


def test_22_min_overlap_threshold_filter(service):
    """Test 22: Strict min_overlap_threshold=0.5 filters out non-matching candidates."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Synthetic Mineral Compound",
            modality="Lotion",
            ingredients=[
                ProposedIngredientInput(name="Zinc Oxide"),
                ProposedIngredientInput(name="Titanium Dioxide"),
            ],
        ),
        min_overlap_threshold=0.5,
    )
    resp = service.match_prior_art(req)
    assert resp.query_status == "INSUFFICIENT_EVIDENCE"
    assert len(resp.candidates) == 0


def test_23_statutory_context_and_disclaimer_presence(service):
    """Test 23: All responses contain statutory context (Section 3(p), 3(e), 3(d)) and mandatory disclaimer."""
    req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            ingredients=[ProposedIngredientInput(name="Shunthi")]
        )
    )
    resp = service.match_prior_art(req)
    assert len(resp.statutory_context_summary) >= 3
    assert any("Section 3(p)" in s for s in resp.statutory_context_summary)
    assert any("Section 3(e)" in s for s in resp.statutory_context_summary)
    assert any("Section 3(d)" in s for s in resp.statutory_context_summary)
    assert MANDATORY_PRIOR_ART_DISCLAIMER in resp.disclaimer
    assert CORPUS_LIMITATION_DISCLAIMER in resp.corpus_limitation_notice


def test_24_prior_art_compare_endpoint(service):
    """Test 24: Direct attribute-by-attribute comparison against target monograph IDs."""
    req = PriorArtCompareRequest(
        proposed_formulation=ProposedFormulationInput(
            formulation_name="Digestive Mix",
            ingredients=[
                ProposedIngredientInput(name="Shunthi"),
                ProposedIngredientInput(name="Maricha"),
            ],
        ),
        target_monograph_ids=["form-trikatu-churna", "form-triphala-churna"],
    )
    resp = service.compare_prior_art(req)
    assert resp.query_status == "SUCCESS"
    assert len(resp.comparisons) == 2
    ids = [c.monograph_id for c in resp.comparisons]
    assert "form-trikatu-churna" in ids
    assert "form-triphala-churna" in ids


def test_25_prior_art_overview_endpoint(service):
    """Test 25: Overview metadata returns 5 similarity tier definitions, authorities, and limitations."""
    overview = service.get_overview()
    assert overview.verified_formulation_count == 7
    assert len(overview.similarity_tier_definitions) == 5
    assert "EXACT_FORMULATION_MATCH" in overview.similarity_tier_definitions
    assert "INGREDIENT_OVERLAP" in overview.similarity_tier_definitions
    assert "SIMILAR_FORMULATION_MODALITY" in overview.similarity_tier_definitions
    assert "SIMILAR_THERAPEUTIC_INDICATION" in overview.similarity_tier_definitions
    assert "CONTEXTUAL_PRIOR_ART_RELEVANCE" in overview.similarity_tier_definitions
    assert len(overview.authority_hierarchy) >= 3
    assert len(overview.corpus_limitations) >= 3
    assert MANDATORY_PRIOR_ART_DISCLAIMER in overview.disclaimer


def test_26_fastapi_endpoints_contracts():
    """Test 26: ASGI coroutine contract verification for /match, /compare, and /overview."""
    from backend.app.api.v1.endpoints.prior_art import (
        compare_candidate_formulation,
        get_prior_art_overview,
        match_candidate_formulation,
    )

    service = PriorArtRetrievalService()

    # Test /match
    match_req = PriorArtMatchRequest(
        proposed_formulation=ProposedFormulationInput(
            ingredients=[ProposedIngredientInput(name="Shunthi")]
        )
    )
    coro_match = match_candidate_formulation(match_req, service)
    try:
        coro_match.send(None)
    except StopIteration as e:
        match_resp = e.value
    assert match_resp.query_status == "SUCCESS"

    # Test /compare
    comp_req = PriorArtCompareRequest(
        proposed_formulation=ProposedFormulationInput(
            ingredients=[ProposedIngredientInput(name="Shunthi")]
        ),
        target_monograph_ids=["form-trikatu-churna"],
    )
    coro_comp = compare_candidate_formulation(comp_req, service)
    try:
        coro_comp.send(None)
    except StopIteration as e:
        comp_resp = e.value
    assert comp_resp.query_status == "SUCCESS"

    # Test /overview
    coro_over = get_prior_art_overview(service)
    try:
        coro_over.send(None)
    except StopIteration as e:
        over_resp = e.value
    assert over_resp.verified_formulation_count == 7

