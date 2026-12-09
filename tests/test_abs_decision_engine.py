"""Comprehensive test suite for Task 4.2: Access & Benefit-Sharing (ABS) Decision Engine.

Validates:
- Applicant classification under Section 3(2) vs Section 7 of Biological Diversity Act, 2002 (as amended by Act 10 of 2023).
- Statutory control standard under Section 3(2)(c)(ii) referencing Section 2(27) of the Companies Act, 2013.
- Distinguishing foreign shareholding from statutory foreign control.
- Amended patent pathways under Section 6(1) (Form 7 approval for Section 3(2)), Section 6(1A) (Form 8 registration for Section 7),
  and Section 6(1B) (Form 9 commercialisation approval for Section 7).
- Concurrent statutory obligations (Form 8 + Form 9 + SBB Section 7).
- Statutory exemptions: Cultivated medicinal plants (Section 7(2) & Rule 19 Certificate of Origin Form 12),
  registered AYUSH practitioners (Section 7 proviso), Section 40 normally traded commodities (NTAC),
  and collaborative research (Section 5).
- Integration with BotanicalEntityGovernanceService for multi-species ambiguity (e.g. Brahmi).
- Strict non-calculation guard prohibiting arbitrary monetary benefit-sharing percentage generation.
- Grounded corpus citations and transparent disclosure of state-specific SBB evidentiary gaps.
- Parity and regression verification with CitationVerifier using canonical corpus document ID.
- FastAPI endpoint contracts for /api/v1/abs/assess and /api/v1/abs/overview.
"""

import pytest

from backend.app.api.v1.endpoints.abs import assess_abs_pathway, get_abs_pathways_overview
from backend.app.schemas.abs import (
    ABSActivityType,
    ABSAssessmentRequest,
    ABSAssessmentResponse,
    ABSDecisionState,
    ApplicantEntityType,
    ApplicantInfo,
    BiologicalResourceInfo,
    CitizenshipCategory,
    ResourceProvenance,
)
from backend.app.services.abs.decision_engine import ABSDecisionEngine, get_abs_decision_engine, CITATIONS
from backend.app.services.verification.citation import CitationVerifier
from backend.app.services.retrieval.vector_store import VectorStoreService


@pytest.fixture
def abs_engine():
    """Fixture providing initialized ABSDecisionEngine."""
    return get_abs_decision_engine()


# =========================================================================
# 1. Applicant Classification Tests (Section 3(2) vs Section 7)
# =========================================================================

def test_applicant_foreign_national_is_section_3_2(abs_engine):
    """Foreign citizen natural person falls strictly under Section 3(2)(a)."""
    applicant = ApplicantInfo(
        entity_type=ApplicantEntityType.INDIVIDUAL,
        citizenship=CitizenshipCategory.FOREIGN_NATIONAL,
    )
    result, clarifications = abs_engine.evaluate_applicant(applicant)
    assert result.is_section_3_2_entity is True
    assert "Section 3(2)(a)" in result.classification_reason
    assert "National Biodiversity Authority" in result.classification_reason
    assert len(clarifications) == 0


def test_applicant_nri_is_section_3_2(abs_engine):
    """Non-Resident Indian (NRI) falls strictly under Section 3(2)(b)."""
    applicant = ApplicantInfo(
        entity_type=ApplicantEntityType.INDIVIDUAL,
        citizenship=CitizenshipCategory.NON_RESIDENT_INDIAN_NRI,
    )
    result, clarifications = abs_engine.evaluate_applicant(applicant)
    assert result.is_section_3_2_entity is True
    assert "Section 3(2)(b)" in result.classification_reason
    assert "Income-tax Act, 1961" in result.classification_reason


def test_applicant_indian_resident_is_section_7(abs_engine):
    """Resident Indian citizen falls under Section 7 (SBB jurisdiction)."""
    applicant = ApplicantInfo(
        entity_type=ApplicantEntityType.INDIVIDUAL,
        citizenship=CitizenshipCategory.INDIAN_CITIZEN,
    )
    result, clarifications = abs_engine.evaluate_applicant(applicant)
    assert result.is_section_3_2_entity is False
    assert "Section 7" in result.classification_reason
    assert "State Biodiversity Board" in result.classification_reason


def test_applicant_foreign_incorporated_entity_is_section_3_2(abs_engine):
    """Company incorporated outside India falls under Section 3(2)(c)(i)."""
    applicant = ApplicantInfo(
        entity_type=ApplicantEntityType.COMPANY,
        incorporation_country="United States",
    )
    result, clarifications = abs_engine.evaluate_applicant(applicant)
    assert result.is_section_3_2_entity is True
    assert "Section 3(2)(c)(i)" in result.classification_reason


def test_applicant_indian_company_foreign_shareholding_without_control_is_section_7(abs_engine):
    """Indian company with foreign shareholding (e.g. 26%) but verified NO foreign control falls under Section 7."""
    applicant = ApplicantInfo(
        entity_type=ApplicantEntityType.COMPANY,
        incorporation_country="India",
        foreign_shareholding_percentage=26.0,
        has_foreign_participation=True,
        is_controlled_by_foreigner=False,  # Verified NO foreign control under Companies Act 2(27)
        has_foreign_board_majority=False,
        has_foreign_policy_control=False,
        has_foreign_control_or_management=False,
    )
    result, clarifications = abs_engine.evaluate_applicant(applicant)
    assert result.is_section_3_2_entity is False
    assert "Section 7" in result.classification_reason
    assert "without statutory control" in result.classification_reason
    assert len(clarifications) == 0


def test_applicant_indian_company_foreign_shareholding_unverified_control_triggers_clarification(abs_engine):
    """Indian company with foreign shareholding where control is unverified triggers clarification."""
    applicant = ApplicantInfo(
        entity_type=ApplicantEntityType.COMPANY,
        incorporation_country="India",
        foreign_shareholding_percentage=26.0,
        has_foreign_participation=True,
        # is_controlled_by_foreigner left as None (unverified)
    )
    result, clarifications = abs_engine.evaluate_applicant(applicant)
    assert result.is_section_3_2_entity is None
    assert len(clarifications) > 0
    assert "controlled by a foreigner" in clarifications[0]
    assert "Section 2(27) of the Companies Act, 2013" in clarifications[0]


def test_applicant_indian_company_foreign_management_participation_unverified_control_triggers_clarification(abs_engine):
    """Indian company with foreign management participation but ambiguous statutory control triggers clarification."""
    applicant = ApplicantInfo(
        entity_type=ApplicantEntityType.COMPANY,
        incorporation_country="India",
        has_foreign_control_or_management=True,
        # is_controlled_by_foreigner is None
    )
    result, clarifications = abs_engine.evaluate_applicant(applicant)
    assert result.is_section_3_2_entity is None
    assert len(clarifications) > 0
    assert "foreign management participation" in clarifications[0]
    assert "clause (27) of section 2" in clarifications[0]


def test_applicant_indian_company_with_board_majority_control_is_section_3_2(abs_engine):
    """Indian company where foreign investors control appointment of majority directors falls under Section 3(2)(c)(ii)."""
    applicant = ApplicantInfo(
        entity_type=ApplicantEntityType.COMPANY,
        incorporation_country="India",
        foreign_shareholding_percentage=40.0,
        has_foreign_board_majority=True,  # Companies Act 2(27) control test
    )
    result, clarifications = abs_engine.evaluate_applicant(applicant)
    assert result.is_section_3_2_entity is True
    assert "Section 3(2)(c)(ii)" in result.classification_reason
    assert "majority of the board of directors" in result.classification_reason


def test_applicant_indian_company_with_policy_control_is_section_3_2(abs_engine):
    """Indian company where foreign investors control policy decisions falls under Section 3(2)(c)(ii)."""
    applicant = ApplicantInfo(
        entity_type=ApplicantEntityType.COMPANY,
        incorporation_country="India",
        has_foreign_policy_control=True,  # Companies Act 2(27) control test
    )
    result, clarifications = abs_engine.evaluate_applicant(applicant)
    assert result.is_section_3_2_entity is True
    assert "Section 3(2)(c)(ii)" in result.classification_reason
    assert "management or policy decisions" in result.classification_reason


def test_applicant_indian_company_100_percent_domestic_is_section_7(abs_engine):
    """Indian company with 100% Indian capital and management falls under Section 7."""
    applicant = ApplicantInfo(
        entity_type=ApplicantEntityType.COMPANY,
        incorporation_country="India",
        has_foreign_participation=False,
        has_foreign_control_or_management=False,
        foreign_shareholding_percentage=0.0,
        is_controlled_by_foreigner=False,
    )
    result, clarifications = abs_engine.evaluate_applicant(applicant)
    assert result.is_section_3_2_entity is False
    assert "Section 7" in result.classification_reason
    assert "100% Indian share capital" in result.classification_reason


def test_applicant_missing_ownership_and_control_triggers_clarification(abs_engine):
    """Indian company with completely unspecified ownership and control triggers clarification."""
    applicant = ApplicantInfo(
        entity_type=ApplicantEntityType.COMPANY,
        incorporation_country="India",
    )
    result, clarifications = abs_engine.evaluate_applicant(applicant)
    assert result.is_section_3_2_entity is None
    assert len(clarifications) > 0
    assert "foreign ownership and management control" in clarifications[0]


# =========================================================================
# 2. Form I–IV and Section 7 Statutory Pathway Decision Tests
# =========================================================================

def test_form_i_for_section_3_2_biological_access(abs_engine):
    """Section 3(2) entity accessing Indian biological resources triggers NBA Form I."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.INDIVIDUAL,
            citizenship=CitizenshipCategory.FOREIGN_NATIONAL,
        ),
        resources=[BiologicalResourceInfo(
            resource_name="Haritaki",
            provenance=ResourceProvenance.WILD_HARVESTED,
        )],
        activities=[ABSActivityType.RESEARCH],
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.POTENTIAL_FORM_I
    assert len(res.applicable_pathways) == 1
    pw = res.applicable_pathways[0]
    assert pw.required_form == "Form I"
    assert "Section 3(1)" in " ".join(pw.statutory_provisions)
    assert "Section 19(1)" in " ".join(pw.statutory_provisions)
    assert any("Section 3" in c for c in pw.supporting_citations)


def test_form_ii_transfer_research_results(abs_engine):
    """Transfer of research results to foreign party triggers NBA Form II."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            has_foreign_participation=False,
            has_foreign_control_or_management=False,
            is_controlled_by_foreigner=False,
        ),
        resources=[BiologicalResourceInfo(resource_name="Shunthi")],
        activities=[ABSActivityType.TRANSFER_RESEARCH_RESULTS],
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.POTENTIAL_FORM_II
    pw = res.applicable_pathways[0]
    assert pw.required_form == "Form II"
    assert "Section 4" in " ".join(pw.statutory_provisions)


def test_patent_section_3_2_foreign_applicant_requires_form_7_approval(abs_engine):
    """Section 3(2) foreign applicant applying for a patent requires Form 7 (Form III) approval before grant."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.INDIVIDUAL,
            citizenship=CitizenshipCategory.FOREIGN_NATIONAL,
        ),
        resources=[BiologicalResourceInfo(resource_name="Amalaki")],
        activities=[ABSActivityType.APPLY_IPR],
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.POTENTIAL_FORM_III
    pw = res.applicable_pathways[0]
    assert pw.required_form == "Form 7"
    assert "Section 6(1)" in " ".join(pw.statutory_provisions)
    assert "Rule 16(1)" in " ".join(pw.rule_references)
    assert "BEFORE the grant" in pw.timing_requirement


def test_patent_section_7_domestic_applicant_requires_form_8_registration(abs_engine):
    """Section 7 domestic applicant applying for patent without commercialisation triggers Form 8 registration."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.INDIVIDUAL,
            citizenship=CitizenshipCategory.INDIAN_CITIZEN,
        ),
        resources=[BiologicalResourceInfo(resource_name="Ashwagandha")],
        activities=[ABSActivityType.APPLY_IPR],
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.POTENTIAL_SECTION_6_1A_REGISTRATION
    assert len(res.applicable_pathways) == 1
    pw = res.applicable_pathways[0]
    assert pw.required_form == "Form 8"
    assert "Section 6(1A)" in " ".join(pw.statutory_provisions)
    assert "Rule 16(2)" in " ".join(pw.rule_references)
    assert "REGISTRATION BEFORE GRANT" in pw.timing_requirement


def test_patent_domestic_applicant_incomplete_classification_triggers_clarification(abs_engine):
    """Domestic patent applicant with incomplete classification halts with clarification."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            # Foreign ownership/control left unspecified
        ),
        resources=[BiologicalResourceInfo(resource_name="Amalaki")],
        activities=[ABSActivityType.APPLY_IPR],
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.CLARIFICATION_REQUIRED
    assert len(res.applicable_pathways) == 0
    assert any("foreign ownership and management control" in c for c in res.clarifications_required)


def test_patent_domestic_applicant_approaching_commercialisation(abs_engine):
    """Domestic applicant commercialising a patented product triggers Form 8, Form 9, and SBB Section 7."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            has_foreign_participation=False,
            has_foreign_control_or_management=False,
            is_controlled_by_foreigner=False,
        ),
        resources=[BiologicalResourceInfo(resource_name="Guduchi", provenance=ResourceProvenance.WILD_HARVESTED)],
        activities=[
            ABSActivityType.APPLY_IPR,
            ABSActivityType.COMMERCIAL_UTILIZATION,
        ],
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.MULTIPLE_PATHWAYS
    forms = {p.required_form for p in res.applicable_pathways}
    assert "Form 8" in forms
    assert "Form 9" in forms
    assert any("SBB" in p.governing_authority for p in res.applicable_pathways)


def test_patent_foreign_applicant_cultivated_resource_still_requires_form_7(abs_engine):
    """Foreign applicant using cultivated resource and applying for patent requires Form 7; cultivation does not exempt."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.INDIVIDUAL,
            citizenship=CitizenshipCategory.FOREIGN_NATIONAL,
        ),
        resources=[BiologicalResourceInfo(
            resource_name="Haritaki",
            provenance=ResourceProvenance.CULTIVATED,
            has_cultivation_certificate=True,
        )],
        activities=[ABSActivityType.APPLY_IPR],
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.POTENTIAL_FORM_III
    pw = res.applicable_pathways[0]
    assert pw.required_form == "Form 7"
    assert "Section 6(1)" in " ".join(pw.statutory_provisions)
    # Verify cultivation exemption is NOT applicable to patent under Section 6
    cult_ex = next(e for e in res.exemptions_evaluated if "Cultivated" in e.exemption_name)
    assert cult_ex.is_potentially_applicable is False


def test_form_iv_third_party_transfer(abs_engine):
    """Third party transfer of accessed resources triggers NBA Form IV."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            is_controlled_by_foreigner=True,
        ),
        resources=[BiologicalResourceInfo(resource_name="Ashwagandha")],
        activities=[ABSActivityType.THIRD_PARTY_TRANSFER],
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.POTENTIAL_FORM_IV
    pw = res.applicable_pathways[0]
    assert pw.required_form == "Form IV"
    assert "Section 20(2)" in " ".join(pw.statutory_provisions)


def test_sbb_section_7_indian_commercial_utilization(abs_engine):
    """Indian domestic company obtaining wild biological resource for commercial use triggers SBB Section 7."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            has_foreign_participation=False,
            has_foreign_control_or_management=False,
            is_controlled_by_foreigner=False,
        ),
        resources=[BiologicalResourceInfo(
            resource_name="Katuki",
            provenance=ResourceProvenance.WILD_HARVESTED,
            state_of_origin="Himachal Pradesh",
        )],
        activities=[ABSActivityType.COMMERCIAL_UTILIZATION],
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.POTENTIAL_SBB_SECTION_7
    pw = res.applicable_pathways[0]
    assert "Section 7" in " ".join(pw.statutory_provisions)
    assert pw.governing_authority == "State Biodiversity Board (SBB)"


# =========================================================================
# 3. Statutory Exemptions & Cultivation Verification Tests
# =========================================================================

def test_cultivated_resource_with_form_12_exemption(abs_engine):
    """Indian company using cultivated plant with Form 12 Certificate of Origin is exempt from Section 7."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            has_foreign_participation=False,
            has_foreign_control_or_management=False,
            is_controlled_by_foreigner=False,
        ),
        resources=[BiologicalResourceInfo(
            resource_name="Shunthi",
            provenance=ResourceProvenance.CULTIVATED,
            has_cultivation_certificate=True,  # Form 12 verified
        )],
        activities=[ABSActivityType.COMMERCIAL_UTILIZATION],
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.POTENTIAL_EXEMPTION
    assert len(res.applicable_pathways) == 0
    cult_ex = next(e for e in res.exemptions_evaluated if "Cultivated" in e.exemption_name)
    assert cult_ex.is_potentially_applicable is True
    assert cult_ex.missing_evidence is None


def test_cultivated_resource_without_certificate_triggers_clarification(abs_engine):
    """Cultivated plant without Form 12 Certificate of Origin triggers clarification under Rule 19."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            has_foreign_participation=False,
            has_foreign_control_or_management=False,
            is_controlled_by_foreigner=False,
        ),
        resources=[BiologicalResourceInfo(
            resource_name="Shunthi",
            provenance=ResourceProvenance.CULTIVATED,
            has_cultivation_certificate=False,  # No Form 12
        )],
        activities=[ABSActivityType.COMMERCIAL_UTILIZATION],
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.CLARIFICATION_REQUIRED
    assert any("Certificate of Origin (Form 12)" in c for c in res.clarifications_required)


def test_foreign_entity_cultivated_resource_still_requires_form_i(abs_engine):
    """Foreign entity accessing cultivated resources in India is NOT exempt from NBA Form I."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.INDIVIDUAL,
            citizenship=CitizenshipCategory.FOREIGN_NATIONAL,
        ),
        resources=[BiologicalResourceInfo(
            resource_name="Shunthi",
            provenance=ResourceProvenance.CULTIVATED,
            has_cultivation_certificate=True,
        )],
        activities=[ABSActivityType.COMMERCIAL_UTILIZATION],
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.POTENTIAL_FORM_I
    assert res.applicable_pathways[0].required_form == "Form I"


def test_registered_ayush_practitioner_exemption(abs_engine):
    """Indian registered AYUSH practitioner for local healthcare is exempt from Section 7."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.REGISTERED_AYUSH_PRACTITIONER,
            citizenship=CitizenshipCategory.INDIAN_CITIZEN,
            is_registered_ayush_practitioner=True,
        ),
        resources=[BiologicalResourceInfo(
            resource_name="Guduchi",
            provenance=ResourceProvenance.WILD_HARVESTED,
        )],
        activities=[ABSActivityType.LOCAL_AYUSH_DISPENSING],
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.POTENTIAL_EXEMPTION
    ayush_ex = next(e for e in res.exemptions_evaluated if "AYUSH" in e.exemption_name)
    assert ayush_ex.is_potentially_applicable is True


# =========================================================================
# 4. Botanical Ambiguity & Disambiguation Tests
# =========================================================================

def test_botanical_ambiguity_brahmi_triggers_clarification(abs_engine):
    """Unspecified Brahmi triggers clarification for Bacopa monnieri vs Centella asiatica."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            has_foreign_participation=False,
            has_foreign_control_or_management=False,
            is_controlled_by_foreigner=False,
        ),
        resources=[BiologicalResourceInfo(
            resource_name="Brahmi",
            provenance=ResourceProvenance.WILD_HARVESTED,
        )],
        activities=[ABSActivityType.COMMERCIAL_UTILIZATION],
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.CLARIFICATION_REQUIRED
    assert any("Bacopa monnieri or Centella asiatica" in c for c in res.clarifications_required)
    assert res.resource_evaluations[0].is_ambiguous_botanical is True


def test_botanical_ambiguity_resolved_when_binomial_specified(abs_engine):
    """Specifying botanical binomial resolves ambiguity and allows assessment to proceed."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            has_foreign_participation=False,
            has_foreign_control_or_management=False,
            is_controlled_by_foreigner=False,
        ),
        resources=[BiologicalResourceInfo(
            resource_name="Brahmi",
            specified_binomial="Bacopa monnieri",
            provenance=ResourceProvenance.WILD_HARVESTED,
        )],
        activities=[ABSActivityType.COMMERCIAL_UTILIZATION],
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.POTENTIAL_SBB_SECTION_7
    assert res.resource_evaluations[0].is_ambiguous_botanical is False
    assert res.resource_evaluations[0].accepted_binomial == "Bacopa monnieri"


# =========================================================================
# 5. Non-Calculation Guard & Evidentiary Gap Tests
# =========================================================================

def test_non_calculation_guard_rejects_monetary_query(abs_engine):
    """Inquiry requesting specific monetary royalty percentage triggers explicit abstention."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.INDIVIDUAL,
            citizenship=CitizenshipCategory.FOREIGN_NATIONAL,
        ),
        resources=[BiologicalResourceInfo(resource_name="Neem")],
        activities=[ABSActivityType.COMMERCIAL_UTILIZATION],
        benefit_sharing_monetary_query="What percentage royalty or amount will I have to pay the NBA?",
    )
    res = abs_engine.assess(req)
    assert res.decision_state == ABSDecisionState.CLARIFICATION_REQUIRED
    assert any("MONETARY INQUIRY DETECTED" in c for c in res.clarifications_required)
    assert "Section 21 and Rule 20" in " ".join(res.clarifications_required)
    assert "Mutually Agreed Terms (MAT)" in " ".join(res.clarifications_required)
    assert "NON-CALCULATION & NON-ADJUDICATION NOTICE" in res.safety_and_non_calculation_disclaimer


def test_evidentiary_gaps_disclose_unindexed_state_sbb_rules(abs_engine):
    """Evaluations involving SBB Section 7 transparently disclose unindexed State SBB rules gap."""
    req = ABSAssessmentRequest(
        applicant=ApplicantInfo(
            entity_type=ApplicantEntityType.COMPANY,
            incorporation_country="India",
            has_foreign_participation=False,
            has_foreign_control_or_management=False,
            is_controlled_by_foreigner=False,
        ),
        resources=[BiologicalResourceInfo(
            resource_name="Haritaki",
            provenance=ResourceProvenance.WILD_HARVESTED,
        )],
        activities=[ABSActivityType.COMMERCIAL_UTILIZATION],
    )
    res = abs_engine.assess(req)
    assert len(res.evidentiary_gaps) > 0
    assert any("State-specific SBB procedural regulations" in gap for gap in res.evidentiary_gaps)


# =========================================================================
# 6. Canonical Citation Document ID & Provenance Verification Tests
# =========================================================================

def test_citation_verifier_with_abs_canonical_citation():
    """Verify that ABS canonical citation resolves with CitationVerifier against real corpus chunk."""
    import json
    with open("data/processed/structural_chunks/doc-the_biological_diversity_act_with-amendment-2023_chunks.json", "r", encoding="utf-8") as f:
        chunks = json.load(f)

    sec3_chunk = [c for c in chunks if c.get("metadata", {}).get("section_ref") == "Section 3"][0]
    vs = VectorStoreService()
    meta = dict(sec3_chunk["metadata"])
    meta["applicable_domain"] = ", ".join(meta["applicable_domain"])

    retrieved_chunk = vs.chroma_result_to_retrieved_chunk(
        chunk_id=sec3_chunk["chunk_id"],
        document_text=sec3_chunk["content"],
        metadata=meta,
        distance=0.1
    )

    tag = CITATIONS["bda_sec_3"]
    # Ensure tag uses the canonical underscore document ID
    assert "doc-the_biological_diversity_act_with_amendment_2023" in tag
    assert "doc-the_biological_diversity_act_with-amendment-2023" not in tag

    cv = CitationVerifier()
    res = cv.verify_citations(tag, [retrieved_chunk])
    assert res.total_citations == 1
    assert res.verified_citations == 1
    assert len(res.unbacked_citations) == 0
    assert len(res.mismatches) == 0


def test_citation_verifier_rejects_hyphenated_or_invalid_doc_id():
    """Verify that CitationVerifier strictly rejects invalid or hyphenated document IDs."""
    import json
    with open("data/processed/structural_chunks/doc-the_biological_diversity_act_with-amendment-2023_chunks.json", "r", encoding="utf-8") as f:
        chunks = json.load(f)

    sec3_chunk = [c for c in chunks if c.get("metadata", {}).get("section_ref") == "Section 3"][0]
    vs = VectorStoreService()
    meta = dict(sec3_chunk["metadata"])
    meta["applicable_domain"] = ", ".join(meta["applicable_domain"])

    retrieved_chunk = vs.chroma_result_to_retrieved_chunk(
        chunk_id=sec3_chunk["chunk_id"],
        document_text=sec3_chunk["content"],
        metadata=meta,
        distance=0.1
    )

    # Hyphenated (defective) tag
    bad_tag = "[Ref: doc-the_biological_diversity_act_with-amendment-2023 | Section 3 | v2023 | INDIA]"
    cv = CitationVerifier()
    res = cv.verify_citations(bad_tag, [retrieved_chunk])
    assert res.total_citations == 1
    assert res.verified_citations == 0
    assert len(res.unbacked_citations) == 1
    assert res.mismatches[0]["reason"] == "document_identity_mismatch"


# =========================================================================
# 7. FastAPI Endpoint Contract Tests
# =========================================================================

def _run_coro(coro):
    """Helper to run synchronous async coroutines without event loop deadlocks."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value


def test_api_abs_overview_endpoint():
    """GET /api/v1/abs/overview returns canonical overview of Forms I, II, 7, 8, 9, IV, and Section 7."""
    data = _run_coro(get_abs_pathways_overview())
    assert len(data) >= 7
    form_names = [item["form"] for item in data]
    assert any("Form I" in f for f in form_names)
    assert any("Form II" in f for f in form_names)
    assert any("Form 7" in f or "Form III" in f for f in form_names)
    assert any("Form 8" in f for f in form_names)
    assert any("Form 9" in f for f in form_names)
    assert any("Form IV" in f for f in form_names)
    assert any("Section 7" in f for f in form_names)


def test_api_abs_assess_endpoint():
    """POST /api/v1/abs/assess executes end-to-end assessment."""
    payload = {
        "applicant": {
            "entity_type": "INDIVIDUAL",
            "citizenship": "FOREIGN_NATIONAL",
        },
        "resources": [
            {
                "resource_name": "Haritaki",
                "provenance": "WILD_HARVESTED",
            }
        ],
        "activities": ["RESEARCH"],
    }
    req = ABSAssessmentRequest(**payload)
    data = _run_coro(assess_abs_pathway(req))
    assert data.decision_state == ABSDecisionState.POTENTIAL_FORM_I
    assert len(data.applicable_pathways) == 1
    assert data.applicable_pathways[0].required_form == "Form I"
    assert "National Biodiversity Authority" in data.applicable_pathways[0].governing_authority
    assert "NON-CALCULATION" in data.safety_and_non_calculation_disclaimer
