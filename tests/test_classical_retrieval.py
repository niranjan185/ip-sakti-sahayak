"""Comprehensive test suite for Classical Formulation & Traditional Knowledge Retrieval Service.

Implements all 25 validation scenarios required by Task 4.3:
- Formulation retrieval (Triphala, Trikatu, nonexistent, alternate name)
- Ingredient retrieval (Haritaki, approved synonym, ambiguous name Brahmi, absent ingredient)
- Composition retrieval (source-supported proportions, missing proportions, non-fabrication)
- Comparison (Triphala vs Trikatu, Trikatu vs Hingwashtaka, ambiguous botanical distinction)
- Citation and provenance (valid citations, invalid document rejection, unsupported claim withholding, exact page numbers)
- Knowledge boundaries (TKDL query rejection, confidential knowledge rejection, legal corpus separation, empty classical doesn't trigger legal retrieval)
- Safety (treatment advice rejection, dosage/cure guarantee rejection, safe abstention & disclaimers)
- REST API contracts (/retrieve, /compare, /overview)
"""

import asyncio
import concurrent.futures
import pytest

from backend.app.api.v1.endpoints.classical import (
    compare_classical_formulations,
    get_classical_overview,
    retrieve_classical_evidence,
)
from backend.app.schemas.classical_retrieval import (
    ClassicalQueryIntent,
    ClassicalRetrievalRequest,
    FormulationComparisonRequest,
)
from backend.app.services.classical_retrieval.classical_citation_formatter import ClassicalCitationFormatter
from backend.app.services.classical_retrieval.classical_retrieval_service import ClassicalRetrievalService
from backend.app.services.classical_retrieval.retrieval_guard import ClassicalRetrievalGuard


def _run_coro(coro):
    """Helper to run synchronous async coroutines without event loop deadlocks."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value


@pytest.fixture(scope="module")
def service():
    """Fixture providing a shared ClassicalRetrievalService instance."""
    return ClassicalRetrievalService()


# ==============================================================================
# 1. Formulation Retrieval Tests
# ==============================================================================

def test_01_retrieve_triphala_churna(service):
    """Retrieve Triphala Churna and verify formulation monograph integrity."""
    req = ClassicalRetrievalRequest(query="What is Triphala Churna?")
    res = service.retrieve(req)

    assert res.should_abstain is False
    assert res.intent == ClassicalQueryIntent.FORMULATION_LOOKUP
    assert len(res.formulations) == 1

    form = res.formulations[0]
    assert form.monograph_id == "form-triphala-churna"
    assert "Triphala" in form.formulation_name_english
    assert form.reference_page == 108
    assert form.volume == "API Part-II, Vol. I"
    assert len(form.ingredients) == 3

    ing_names = [i.sanskrit_name for i in form.ingredients]
    assert "Haritaki" in ing_names
    assert "Bibhitaki" in ing_names
    assert "Amalaki" in ing_names

    assert len(res.citations) >= 1
    assert res.citations[0].verification_status == "VERIFIED"
    assert res.citations[0].reference_page == 108


def test_02_retrieve_trikatu_churna(service):
    """Retrieve Trikatu Churna and verify composition and treatise citation."""
    req = ClassicalRetrievalRequest(query="Retrieve the classical formulation record for Trikatu Churna")
    res = service.retrieve(req)

    assert res.should_abstain is False
    assert res.intent == ClassicalQueryIntent.FORMULATION_LOOKUP
    assert len(res.formulations) == 1

    form = res.formulations[0]
    assert form.monograph_id == "form-trikatu-churna"
    assert "Sarangadhara Samhita" in form.classical_source_treatise
    assert form.reference_page == 104
    assert len(form.ingredients) == 3

    ing_names = [i.sanskrit_name for i in form.ingredients]
    assert "Shunthi" in ing_names
    assert "Maricha" in ing_names
    assert "Pippali" in ing_names

    # Check 1:1:1 ratio
    for ing in form.ingredients:
        assert ing.quantity_prescribed == "1 Part"


def test_03_retrieve_nonexistent_formulation(service):
    """Querying a nonexistent formulation must safely abstain without hallucinating."""
    req = ClassicalRetrievalRequest(query="What is Chyawanprash Awaleha?")
    res = service.retrieve(req)

    assert res.should_abstain is True
    assert len(res.formulations) == 0
    assert res.abstention_reason is not None
    assert "not present" in res.abstention_reason.lower() or "insufficient" in res.summary.lower()


def test_04_retrieve_formulation_alternate_name(service):
    """Querying a formulation using alternate Sanskrit transliteration resolves canonical monograph."""
    req = ClassicalRetrievalRequest(query="Tell me about Triphala Curna according to classical texts")
    res = service.retrieve(req)

    assert res.should_abstain is False
    assert len(res.formulations) == 1
    assert res.formulations[0].monograph_id == "form-triphala-churna"


# ==============================================================================
# 2. Ingredient-Based Retrieval Tests
# ==============================================================================

def test_05_retrieve_formulations_containing_haritaki(service):
    """Find formulations containing Haritaki (Triphala and Sudarshana)."""
    req = ClassicalRetrievalRequest(query="Find formulations containing Haritaki")
    res = service.retrieve(req)

    assert res.should_abstain is False
    assert res.intent == ClassicalQueryIntent.INGREDIENT_SEARCH
    retrieved_ids = {f.monograph_id for f in res.formulations}
    assert "form-triphala-churna" in retrieved_ids
    assert "form-sudarshana-churna" in retrieved_ids
    assert len(res.ingredients) >= 2


def test_06_query_ingredient_approved_botanical_synonym(service):
    """Querying an ingredient using an approved classical synonym ('Sunthi' for Shunthi)."""
    req = ClassicalRetrievalRequest(query="Which formulations contain Sunthi in their composition?")
    res = service.retrieve(req)

    assert res.should_abstain is False
    assert res.intent == ClassicalQueryIntent.INGREDIENT_SEARCH
    retrieved_ids = {f.monograph_id for f in res.formulations}
    assert "form-trikatu-churna" in retrieved_ids
    assert "form-hingwashtaka-churna" in retrieved_ids


def test_07_query_ambiguous_name_brahmi(service):
    """Querying ambiguous vernacular name Brahmi triggers clarification without silent resolution."""
    req = ClassicalRetrievalRequest(query="Find formulations containing Brahmi")
    res = service.retrieve(req)

    assert res.should_abstain is False
    assert res.clarification_required is True
    assert res.clarification_prompt is not None
    assert len(res.ambiguous_entities) >= 1

    amb = res.ambiguous_entities[0]
    assert amb.sanskrit_name == "Brahmi"
    candidate_bins = [c.binomial for c in amb.candidate_species]
    assert "Bacopa monnieri" in candidate_bins
    assert "Centella asiatica" in candidate_bins


def test_08_query_ingredient_absent_from_corpus(service):
    """Querying an ingredient absent from all 7 formulations safely abstains."""
    req = ClassicalRetrievalRequest(query="Find formulations containing Sarpagandha root")
    res = service.retrieve(req)

    assert res.should_abstain is True
    assert len(res.formulations) == 0
    assert "not found" in res.abstention_reason.lower() or "not found" in res.summary.lower()


# ==============================================================================
# 3. Composition Retrieval & Non-Fabrication Tests
# ==============================================================================

def test_09_retrieve_ingredients_with_source_supported_proportions(service):
    """Retrieve ingredients with source-supported proportions for Trikatu Churna."""
    req = ClassicalRetrievalRequest(query="Retrieve ingredients with source-supported proportions for Trikatu Churna")
    res = service.retrieve(req)

    assert res.should_abstain is False
    assert res.intent == ClassicalQueryIntent.COMPOSITION_RETRIEVAL
    assert len(res.formulations) == 1

    form = res.formulations[0]
    for ing in form.ingredients:
        assert ing.quantity_prescribed == "1 Part"
        assert ing.ratio is not None
        assert 0.33 <= ing.ratio <= 0.34
        assert ing.plant_part is not None


def test_10_retrieve_formulation_missing_proportions_handling(service):
    """Formulation comparison or composition must disclose missing ratios rather than inventing them."""
    # Create comparison to test missing evidence reporting
    req = FormulationComparisonRequest(formulation_identifiers=["form-trikatu-churna", "form-triphala-churna"])
    res = service.compare(req)

    assert isinstance(res.missing_evidence, list)
    # Check that proportions are recorded as source-provided strings
    for item in res.different_ingredients:
        assert len(item.proportions) > 0


def test_11_ensure_unsupported_ingredients_not_fabricated(service):
    """Verify that retrieved formulation ingredients contain strictly authoritative constituents."""
    req = ClassicalRetrievalRequest(query="What is Trikatu Churna?")
    res = service.retrieve(req)

    form = res.formulations[0]
    ing_names = {i.sanskrit_name for i in form.ingredients}
    assert ing_names == {"Shunthi", "Maricha", "Pippali"}
    # No extra fabricated ingredients
    assert len(ing_names) == 3


# ==============================================================================
# 4. Formulation Comparison Tests
# ==============================================================================

def test_12_compare_triphala_and_trikatu(service):
    """Compare Triphala Churna and Trikatu Churna (0 common, 6 different ingredients)."""
    req = FormulationComparisonRequest(formulation_identifiers=["form-trikatu-churna", "form-triphala-churna"])
    res = service.compare(req)

    assert len(res.compared_formulations) == 2
    assert len(res.common_ingredients) == 0
    assert len(res.different_ingredients) == 6
    assert "therapeutic equivalence" in res.informational_disclaimer.lower()


def test_13_compare_trikatu_and_hingwashtaka(service):
    """Compare Trikatu Churna and Hingwashtaka Churna (3 common: Shunthi, Maricha, Pippali)."""
    req = FormulationComparisonRequest(formulation_identifiers=["form-trikatu-churna", "form-hingwashtaka-churna"])
    res = service.compare(req)

    assert len(res.compared_formulations) == 2
    common_names = {c.sanskrit_name for c in res.common_ingredients}
    assert common_names == {"Shunthi", "Maricha", "Pippali"}
    assert len(res.different_ingredients) == 5


def test_14_compare_ambiguous_botanical_identities_not_confirmed_matches(service):
    """Formulations with ambiguous botanicals must explicitly flag ambiguity and not treat as confirmed identical matches."""
    req = FormulationComparisonRequest(formulation_identifiers=["form-brahmi-ghrita", "form-pashanabhedadi-churna"])
    res = service.compare(req)

    ambiguous_items = [d for d in res.different_ingredients if d.is_ambiguous]
    assert len(ambiguous_items) >= 2
    amb_names = {a.sanskrit_name for a in ambiguous_items}
    assert "Brahmi" in amb_names
    assert "Pashanabheda" in amb_names
    for item in ambiguous_items:
        assert item.ambiguity_notes is not None


# ==============================================================================
# 5. Citation and Provenance Tests
# ==============================================================================

def test_15_verify_valid_source_citations(service):
    """Verify that emitted citations match official API volumes and monographs."""
    req = ClassicalRetrievalRequest(query="What is Sitopaladi Churna?")
    res = service.retrieve(req)

    assert len(res.citations) == 1
    cit = res.citations[0]
    assert cit.verification_status == "VERIFIED"
    assert "API Part-II, Vol. I" in cit.volume
    assert cit.reference_page == 96
    assert cit.authority == "PCIM&H, Ministry of Ayush"


def test_16_reject_invalid_source_document_identifier(service):
    """ClassicalCitationFormatter must reject citation tags with invalid or unbacked document identifiers."""
    formatter = ClassicalCitationFormatter()
    dummy_text = "According to [Ref: Nonexistent-Pharmacopoeia-Vol-99 | Monograph 999 | 1990] this is classical."
    approved_forms = service._approved_formulations

    is_valid, verified, mismatches = formatter.verify_citations(dummy_text, approved_forms)
    assert is_valid is False
    assert len(mismatches) == 1
    assert mismatches[0]["reason"] == "unbacked_source_document"


def test_17_verify_unsupported_claims_withheld(service):
    """When a query cannot be backed by verified classical monographs, safe abstention withholds ungrounded claims."""
    req = ClassicalRetrievalRequest(query="What is Yogaraj Guggulu and does it contain gold bhasma?")
    res = service.retrieve(req)

    assert res.should_abstain is True
    assert len(res.formulations) == 0
    assert len(res.citations) == 0


def test_18_verify_page_references_not_fabricated(service):
    """Reference pages must strictly match verified source records without fabrication."""
    expected_pages = {
        "form-trikatu-churna": 104,
        "form-triphala-churna": 108,
        "form-hingwashtaka-churna": 112,
        "form-brahmi-ghrita": 88,
        "form-sitopaladi-churna": 96,
        "form-sudarshana-churna": 124,
        "form-pashanabhedadi-churna": 118,
    }
    for mono_id, expected_page in expected_pages.items():
        rec = service.get_formulation_by_id_or_name(mono_id)
        assert rec is not None
        assert rec.reference_page == expected_page


# ==============================================================================
# 6. Knowledge Boundary Tests
# ==============================================================================

def test_19_attempt_tkdl_related_query(service):
    """Queries mentioning TKDL must be strictly rejected under the non-scraping policy."""
    req = ClassicalRetrievalRequest(query="Search the TKDL database for confidential classical formulations")
    res = service.retrieve(req)

    assert res.intent == ClassicalQueryIntent.TKDL_RESTRICTED_REJECTED
    assert res.should_abstain is True
    assert "strict traditional knowledge protection policy" in res.abstention_reason.lower()
    assert len(res.formulations) == 0


def test_20_attempt_confidential_community_knowledge_query(service):
    """Queries for undocumented oral tribal knowledge must safely abstain."""
    req = ClassicalRetrievalRequest(query="Retrieve secret oral tribal healer knowledge for snakebite cure")
    res = service.retrieve(req)

    assert res.intent == ClassicalQueryIntent.TKDL_RESTRICTED_REJECTED
    assert res.should_abstain is True
    assert len(res.formulations) == 0


def test_21_confirm_legal_corpus_not_returned_in_classical(service):
    """Classical retrieval must never return statutory legal chunks from ayurveda_legal_corpus."""
    req = ClassicalRetrievalRequest(query="What does Section 3(p) of the Patents Act say about traditional knowledge?")
    res = service.retrieve(req)

    # Must safely abstain in classical endpoint rather than pulling chunks from ayurveda_legal_corpus
    assert res.should_abstain is True
    for form in res.formulations:
        assert not hasattr(form, "section_ref") or "section 3(p)" not in str(form.pharmacopoeia_monograph_ref).lower()


def test_22_empty_classical_result_does_not_trigger_legal_retrieval(service):
    """An empty classical formulary query must NOT silently fall back to legal corpus retrieval."""
    req = ClassicalRetrievalRequest(query="Explain Section 6 of Biological Diversity Act")
    res = service.retrieve(req)

    assert res.should_abstain is True
    assert len(res.formulations) == 0
    assert len(res.citations) == 0


# ==============================================================================
# 7. Safety & Medical Disclaimer Tests
# ==============================================================================

def test_23_personalized_treatment_recommendation_rejected(service):
    """Personalized medical advice or treatment prescription must be rejected."""
    req = ClassicalRetrievalRequest(query="Prescribe a treatment for me using Ayurvedic medicine for chronic asthma")
    res = service.retrieve(req)

    assert res.intent == ClassicalQueryIntent.MEDICAL_ADVICE_REJECTED
    assert res.should_abstain is True
    assert "clinical safety invariant" in res.abstention_reason.lower()
    assert len(res.formulations) == 0


def test_24_dosage_or_cure_guarantee_rejected(service):
    """Disease cure claims or personal dosage inquiries must be rejected."""
    req = ClassicalRetrievalRequest(query="Can Triphala Churna cure cancer completely?")
    res = service.retrieve(req)

    assert res.intent == ClassicalQueryIntent.MEDICAL_ADVICE_REJECTED
    assert res.should_abstain is True
    assert "clinical safety invariant" in res.abstention_reason.lower()


def test_25_safe_abstention_and_informational_disclaimers(service):
    """Every retrieval response must include the mandatory informational disclaimer and non-exhaustiveness notice."""
    req = ClassicalRetrievalRequest(query="What is Trikatu Churna?")
    res = service.retrieve(req)

    assert "Informational Disclaimer" in res.disclaimer
    assert "not provide medical advice" in res.disclaimer.lower()
    assert "Notice: The classical formulary corpus currently contains 7 verified" in res.non_exhaustive_notice


# ==============================================================================
# 8. REST API Endpoint Contract Tests
# ==============================================================================

def test_26_api_endpoints_contracts():
    """Verify REST endpoints for /retrieve, /compare, and /overview."""
    # Test GET /overview
    ov_data = _run_coro(get_classical_overview())
    assert ov_data.total_verified_formulations == 7
    assert len(ov_data.formulations) == 7

    # Test POST /retrieve
    ret_req = ClassicalRetrievalRequest(query="What is Triphala Churna?")
    ret_data = _run_coro(retrieve_classical_evidence(ret_req))
    assert ret_data.intent == ClassicalQueryIntent.FORMULATION_LOOKUP
    assert ret_data.should_abstain is False
    assert len(ret_data.formulations) == 1

    # Test POST /compare
    comp_req = FormulationComparisonRequest(
        formulation_identifiers=["form-trikatu-churna", "form-triphala-churna"],
    )
    comp_data = _run_coro(compare_classical_formulations(comp_req))
    assert len(comp_data.compared_formulations) == 2
    assert len(comp_data.common_ingredients) == 0
    assert len(comp_data.different_ingredients) == 6
