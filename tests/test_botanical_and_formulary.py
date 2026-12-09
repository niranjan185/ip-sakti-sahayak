"""Comprehensive test suite for Task 4.1: Source Verification, Pharmacopoeia Ingestion & Botanical Entity Governance.

Validates:
- Manifest pharmacopoeial notification entries and SHA-256 checksums.
- Canonical botanical entity governance and Sanskrit/vernacular/binomial normalization.
- Multi-species ambiguity handling (Brahmi, Shankhapushpi, Daruharidra, Pashanabheda).
- Unambiguous classical taxa verification (Haritaki, Amalaki, Shunthi, Pippali).
- 5-stage quality review gates and quarantine isolation.
- Strict non-negotiable TKDL & confidential repository exclusion.
- ChromaDB partition isolation: legal corpus manifest parity vs classical formulary corpus (7 records).
- Semantic retrieval over classical formulary monographs.
"""

import json
from pathlib import Path
import pytest

from backend.app.core.config import get_settings
from backend.app.schemas.classical_formulary import (
    BotanicalAmbiguityStatus,
    ClassicalFormulationRecord,
    FormulationIngredient,
    StagingLifecycleStatus,
    VerificationStatus,
)
from backend.app.services.botanical.entity_governance import BotanicalEntityGovernanceService
from backend.app.services.formulary.indexer import ClassicalFormularyIndexer
from backend.app.services.formulary.staging import ClassicalFormularyStagingService
from backend.app.services.retrieval.vector_store import VectorStoreService


@pytest.fixture
def botanical_service():
    """Fixture providing initialized BotanicalEntityGovernanceService."""
    return BotanicalEntityGovernanceService()


@pytest.fixture
def staging_service(botanical_service, tmp_path):
    """Fixture providing ClassicalFormularyStagingService in a temporary directory."""
    return ClassicalFormularyStagingService(
        storage_dir=str(tmp_path / "classical_formulary"),
        botanical_service=botanical_service,
    )


# =========================================================================
# 1. Manifest & Source Verification Tests
# =========================================================================

def test_manifest_pharmacopoeial_updates():
    """Verify that all 4 pharmacopoeial amendment documents in manifest have verified metadata and SHA-256."""
    settings = get_settings()
    manifest_path = settings.BASE_DIR / "data" / "corpus_manifest.json"
    assert manifest_path.exists(), "Manifest file data/corpus_manifest.json must exist"

    with open(manifest_path, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    docs_by_id = {d["document_id"]: d for d in manifest["documents"]}

    expected_docs = [
        ("doc-01012024_afi_part_i_to_iii", "4e76492f6cb13e0a571ccf8f6c866e0b67bfdd6b7a74e6fdf02cdf6145836083", "2023-12-21"),
        ("doc-01012024_api_part_i_ii", "247b79ebc01b129d62312894c6b01c5015844bd0e79501e6c9b3a0f1ebc10ab3", "2023-12-21"),
        ("doc-apipart1", "2346f73b3d6a1adbfea945677680052a3bba950d900bf52551bfc9368fc0e904", "2025-07-16"),
        ("doc-apipart2", "69ec2943ad9b4b16569b61f5d9b6e4f940d7fca6974b7d59df67e30ba4a3ce0a", "2025-07-07"),
    ]

    for doc_id, expected_sha, expected_date in expected_docs:
        assert doc_id in docs_by_id, f"Document {doc_id} must be cataloged in manifest"
        entry = docs_by_id[doc_id]
        assert entry["canonical_title"] is not None, f"Canonical title must be verified for {doc_id}"
        assert "Amendment List" in entry["canonical_title"]
        assert entry["publication_or_amendment_date"] == expected_date
        assert entry["sha256_hash"] == expected_sha
        assert entry["extraction_status"] == "verified_gazette_notification"
        assert "Pharmacopoeia Commission" in entry["source_provenance"]


# =========================================================================
# 2. Botanical Entity Governance & Normalization Tests
# =========================================================================

def test_botanical_taxonomy_authority_and_count(botanical_service):
    """Verify PCIM&H and BSI authority hierarchy and minimum entity count."""
    assert "PCIM&H" in botanical_service.authority_hierarchy.get("pharmacopoeial_authority", "")
    assert "Botanical Survey of India" in botanical_service.authority_hierarchy.get("botanical_taxonomy_authority", "")

    all_entities = botanical_service.list_all_entities()
    assert len(all_entities) >= 20, "Must catalog at least 20 core classical botanical taxa"


def test_botanical_normalization_and_synonym_resolution(botanical_service):
    """Verify insensitive case, diacritic removal, and vernacular resolution."""
    # Classical Brahmi with unicode diacritics
    res_diacritic = botanical_service.resolve_term("Brāhmī")
    assert len(res_diacritic) >= 1
    assert res_diacritic[0].entity_id == "bot-brahmi"

    # Vernacular trade name "Harad" for Haritaki
    res_harad = botanical_service.resolve_term("Harad")
    assert len(res_harad) >= 1
    assert res_harad[0].entity_id == "bot-haritaki"

    # Vernacular "Sonth" for Shunthi
    res_sonth = botanical_service.resolve_term("Sonth")
    assert len(res_sonth) >= 1
    assert res_sonth[0].entity_id == "bot-shunthi"

    # Binomial "Terminalia chebula"
    res_bin = botanical_service.resolve_by_binomial("Terminalia chebula")
    assert len(res_bin) >= 1
    assert res_bin[0].entity_id == "bot-haritaki"


# =========================================================================
# 3. Multi-Species Ambiguity Disambiguation Tests
# =========================================================================

def test_brahmi_multi_species_ambiguity(botanical_service):
    """Verify that Brahmi requires explicit disambiguation between Bacopa monnieri and Centella asiatica."""
    check = botanical_service.check_ambiguity("Brahmi")
    assert check["is_ambiguous"] is True
    assert check["ambiguity_status"] == BotanicalAmbiguityStatus.MULTI_SPECIES_AMBIGUOUS.value
    assert check["clarification_required"] is True

    candidate_binomials = [c["binomial"] for c in check["candidates"]]
    assert "Bacopa monnieri" in candidate_binomials
    assert "Centella asiatica" in candidate_binomials
    assert "Does your formulation or query refer to" in check["clarification_prompt"]


def test_shankhapushpi_multi_species_ambiguity(botanical_service):
    """Verify that Shankhapushpi enumerates Convolvulus pluricaulis, Evolvulus alsinoides, and Clitoria ternatea."""
    check = botanical_service.check_ambiguity("Shankhapushpi")
    assert check["is_ambiguous"] is True
    assert check["clarification_required"] is True

    candidate_binomials = [c["binomial"] for c in check["candidates"]]
    assert "Convolvulus pluricaulis" in candidate_binomials
    assert "Evolvulus alsinoides" in candidate_binomials
    assert "Clitoria ternatea" in candidate_binomials


def test_daruharidra_and_pashanabheda_ambiguity(botanical_service):
    """Verify ambiguity detection for Daruharidra and Pashanabheda."""
    check_d = botanical_service.check_ambiguity("Daruharidra")
    assert check_d["is_ambiguous"] is True
    d_candidates = [c["binomial"] for c in check_d["candidates"]]
    assert "Berberis aristata" in d_candidates
    assert "Coscinium fenestratum" in d_candidates

    check_p = botanical_service.check_ambiguity("Pashanabheda")
    assert check_p["is_ambiguous"] is True
    p_candidates = [c["binomial"] for c in check_p["candidates"]]
    assert "Bergenia ciliata" in p_candidates
    assert "Aerva lanata" in p_candidates


def test_unambiguous_botanical_entities(botanical_service):
    """Verify that unambiguous taxa do not require clarification and provide single accepted binomial."""
    unambiguous_taxa = [
        ("Haritaki", "Terminalia chebula", "Combretaceae"),
        ("Bibhitaki", "Terminalia bellirica", "Combretaceae"),
        ("Amalaki", "Phyllanthus emblica", "Phyllanthaceae"),
        ("Shunthi", "Zingiber officinale", "Zingiberaceae"),
        ("Maricha", "Piper nigrum", "Piperaceae"),
        ("Pippali", "Piper longum", "Piperaceae"),
        ("Ashwagandha", "Withania somnifera", "Solanaceae"),
        ("Guduchi", "Tinospora cordifolia", "Menispermaceae"),
    ]

    for name, expected_binomial, expected_family in unambiguous_taxa:
        check = botanical_service.check_ambiguity(name)
        assert check["is_ambiguous"] is False, f"{name} should be unambiguous"
        assert check["clarification_required"] is False
        assert check["accepted_botanical_binomial"] == expected_binomial
        assert expected_family in check["botanical_family"]


# =========================================================================
# 4. Staging Lifecycle & Quality Review Gates Tests
# =========================================================================

def test_staging_approval_workflow(staging_service):
    """Verify that valid classical formulations pass all 5 gates and enter approved collection."""
    valid_record = {
        "monograph_id": "form-test-trikatu",
        "formulation_name_sanskrit": "त्रिकटु चूर्ण",
        "formulation_name_english": "Test Trikatu Churna",
        "dosage_form": "Churna",
        "classical_source_treatise": "Sarangadhara Samhita, Madhyamakhanda, Adhyaya 6; First Schedule DCA 1940",
        "pharmacopoeia_monograph_ref": "API Part-II, Vol. I, Monograph 12",
        "ingredients": [
            {
                "sanskrit_name": "Shunthi",
                "plant_part": "Rhizome",
                "quantity_prescribed": "1 Part",
            },
            {
                "sanskrit_name": "Maricha",
                "plant_part": "Fruit",
                "quantity_prescribed": "1 Part",
            },
            {
                "sanskrit_name": "Pippali",
                "plant_part": "Fruit",
                "quantity_prescribed": "1 Part",
            },
        ],
        "preparation_method": "Pulverize and sieve through mesh 85.",
        "therapeutic_indications": ["Agnimandya", "Kasa"],
        "reference_page": 104,
        "volume": "API Part-II, Vol. I",
        "edition_year": 2007,
    }

    result = staging_service.process_and_stage_record(
        valid_record,
        character_confidence=0.99,
        table_alignment_passed=True,
    )

    assert result["status"] == "APPROVED"
    assert result["audit"]["passed_quality_gates"] is True
    assert result["audit"]["quarantined"] is False

    # Check persistence
    approved = staging_service.get_approved_formulation("form-test-trikatu")
    assert approved is not None
    assert approved.formulation_name_english == "Test Trikatu Churna"
    assert len(approved.ingredients) == 3
    # Check that botanical service enriched Shunthi with bot-shunthi
    assert approved.ingredients[0].botanical_entity_id == "bot-shunthi"


def test_staging_low_confidence_quarantine(staging_service):
    """Verify that character confidence < 0.95 quarantines the record."""
    low_conf_record = {
        "monograph_id": "form-bad-ocr",
        "formulation_name_sanskrit": "अस्पष्ट चूर्ण",
        "formulation_name_english": "Blurry Churna",
        "dosage_form": "Churna",
        "classical_source_treatise": "Charaka Samhita",
        "pharmacopoeia_monograph_ref": "API Part-II",
        "ingredients": [
            {"sanskrit_name": "Haritaki", "plant_part": "Fruit", "quantity_prescribed": "1 Part"}
        ],
    }

    result = staging_service.process_and_stage_record(
        low_conf_record,
        character_confidence=0.82,  # Below 0.95 threshold
        table_alignment_passed=True,
    )

    assert result["status"] == "QUARANTINED"
    assert any("Character confidence" in r for r in result["reasons"])
    assert staging_service.get_approved_formulation("form-bad-ocr") is None
    quarantined = staging_service.list_quarantined_records()
    assert any(q["monograph_id"] == "form-bad-ocr" for q in quarantined)


def test_staging_misaligned_table_quarantine(staging_service):
    """Verify that table alignment failure quarantines the record."""
    bad_table_record = {
        "monograph_id": "form-bad-table",
        "formulation_name_sanskrit": "त्रिफला",
        "formulation_name_english": "Misaligned Triphala",
        "dosage_form": "Churna",
        "classical_source_treatise": "Sarangadhara Samhita",
        "pharmacopoeia_monograph_ref": "API Part-II",
        "ingredients": [
            {"sanskrit_name": "Haritaki", "plant_part": "Fruit", "quantity_prescribed": "1 Part"}
        ],
    }

    result = staging_service.process_and_stage_record(
        bad_table_record,
        character_confidence=0.98,
        table_alignment_passed=False,
    )

    assert result["status"] == "QUARANTINED"
    assert any("Tabular alignment check failed" in r for r in result["reasons"])


def test_staging_invalid_treatise_quarantine(staging_service):
    """Verify that an unrecognized treatise not in First Schedule is quarantined."""
    unrecognized_record = {
        "monograph_id": "form-fictional-treatise",
        "formulation_name_sanskrit": "अवैध चूर्ण",
        "formulation_name_english": "Fictional Churna",
        "dosage_form": "Churna",
        "classical_source_treatise": "Modern Unofficial Internet Herbal Manual 2024",
        "pharmacopoeia_monograph_ref": "None",
        "ingredients": [
            {"sanskrit_name": "Haritaki", "plant_part": "Fruit", "quantity_prescribed": "1 Part"}
        ],
    }

    result = staging_service.process_and_stage_record(
        unrecognized_record,
        character_confidence=1.0,
        table_alignment_passed=True,
    )

    assert result["status"] == "QUARANTINED"
    assert any("First Schedule" in r for r in result["reasons"])


# =========================================================================
# 5. Non-Negotiable TKDL & Proprietary Source Exclusion Tests
# =========================================================================

def test_strict_tkdl_exclusion_policy(staging_service):
    """Verify that any record containing TKDL or proprietary repository markers is rejected and quarantined."""
    tkdl_record = {
        "monograph_id": "form-tkdl-attempt",
        "formulation_name_sanskrit": "गुप्त चूर्ण",
        "formulation_name_english": "Proprietary Scraped Formulation",
        "dosage_form": "Churna",
        "classical_source_treatise": "Charaka Samhita",
        "pharmacopoeia_monograph_ref": "CSIR-TKDL Database internal accession TKDL-AY-1234",
        "ingredients": [
            {"sanskrit_name": "Haritaki", "plant_part": "Fruit", "quantity_prescribed": "1 Part"}
        ],
    }

    result = staging_service.process_and_stage_record(
        tkdl_record,
        character_confidence=1.0,
        table_alignment_passed=True,
    )

    assert result["status"] == "QUARANTINED"
    assert any("TKDL Non-Scraping Commitment" in r for r in result["reasons"])
    assert staging_service.get_approved_formulation("form-tkdl-attempt") is None


# =========================================================================
# 6. Collection Partition Invariant & Semantic Retrieval Tests
# =========================================================================

def test_collection_isolation_invariant():
    """Verify classical formulary collection remains isolated (7 records) and legal corpus matches source manifests."""
    from collections import Counter
    from backend.app.services.retrieval.indexer import CorpusIndexer

    legal_store = VectorStoreService()
    legal_col = legal_store.get_or_create_collection()
    legal_snap = legal_col.get(include=["metadatas"])
    legal_ids = legal_snap["ids"]
    legal_metas = legal_snap["metadatas"]

    formulary_indexer = ClassicalFormularyIndexer()
    formulary_col = formulary_indexer.get_or_create_collection()
    formulary_snap = formulary_col.get(include=[])
    formulary_ids = formulary_snap["ids"]

    # 1. Formulary partition isolated and holds exact 7 unique records
    assert len(formulary_ids) == len(set(formulary_ids)) == 7, (
        f"ayurveda_classical_formulary_corpus must contain exactly 7 unique formulations, got {len(formulary_ids)}"
    )
    assert set(formulary_ids).isdisjoint(set(legal_ids)), "Formulary IDs leaked into legal corpus!"

    # 2. Legal corpus retains source-specific baseline and RQ-1.4 records with exact manifest parity
    assert len(legal_ids) == len(set(legal_ids)) == legal_store.count()
    chunk_files = sorted(Path("data/processed/structural_chunks").glob("doc-*_chunks.json"))
    expected_ids = set()
    for cf in chunk_files:
        for item in json.loads(cf.read_text(encoding="utf-8")):
            expected_ids.add(item["chunk_id"])
    assert set(legal_ids) == expected_ids

    doc_counts = Counter(m.get("document_id") for m in legal_metas)
    assert doc_counts["doc-73b5bf10_b04e_4f45_abef_87ff117315dc"] == 420
    assert doc_counts["doc-drugs_and_cosmetics_act_1940"] == 277
    assert doc_counts["doc-drugs_rules_1945_2024_09_09_2024"] == 4347
    assert doc_counts["doc-the_biological_diversity_act_with_amendment_2023"] == 361
    assert doc_counts["doc-api-part1-vol2"] == 1
    assert doc_counts["doc-api-part1-vol4"] == 1

    # 3. Repeated legal/formulary inspection & idempotent indexing creates zero duplicates
    CorpusIndexer().index_corpus(file_patterns=["doc-api-monographs-botanical"])
    assert legal_store.count() == len(expected_ids)
    assert formulary_indexer.count() == 7


def test_formulary_indexer_semantic_retrieval():
    """Verify semantic retrieval on the dedicated classical formulary collection."""
    indexer = ClassicalFormularyIndexer()

    # Search for Triphala
    triphala_results = indexer.search_formulations("Triphala three myrobalans digestion", top_k=3)
    assert len(triphala_results) > 0
    top_match = triphala_results[0]
    assert top_match["metadata"]["formulation_name_english"] == "Triphala Churna"
    assert "Haritaki" in top_match["metadata"]["ingredient_sanskrit_names"]
    assert top_match["similarity_score"] > 0.70

    # Search for Trikatu
    trikatu_results = indexer.search_formulations("Trikatu Shunthi Maricha Pippali pungent digestive spices", top_k=3)
    assert len(trikatu_results) > 0
    assert trikatu_results[0]["metadata"]["formulation_name_english"] == "Trikatu Churna"

    # Search for Brahmi Ghrita
    brahmi_results = indexer.search_formulations("Brahmi cow ghee cognitive Medhya memory epilepsy", top_k=3)
    assert len(brahmi_results) > 0
    assert "Brahmi Ghrita" in [r["metadata"]["formulation_name_english"] for r in brahmi_results]

