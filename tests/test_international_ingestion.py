"""Automated tests for Task 3.1: International Legal Corpus Collection, Manifesting & Ingestion.

Validates:
- Manifest provenance, cryptographic hashes, and legal_context classification.
- Structural legal chunking hierarchy (Treaty -> Article -> Paragraph/Clause).
- Mandatory 16-field metadata envelope parity.
- Upstream access gap documentation without synthetic substitution.
- Persistent vector store indexing and strict jurisdictional boundary isolation.
"""

import hashlib
import json
import os
from pathlib import Path
import pytest

from backend.app.core.constants import DocumentType, Jurisdiction, LegalStatus
from backend.app.schemas.legal_document import LegalChunk
from backend.app.services.ingestion.chunker import StructuralLegalChunker
from backend.app.services.retrieval.embeddings import EmbeddingService
from backend.app.services.retrieval.vector_store import VectorStoreService

# Set offline mode for local test execution
os.environ["HF_HUB_OFFLINE"] = "1"


class TestCorpusManifestProvenance:
    """Verifies manifest schema parity, provenance, hashes, and legal_context tags."""

    @pytest.fixture(autouse=True)
    def setup_manifest(self):
        manifest_path = Path("data/corpus_manifest.json")
        assert manifest_path.exists(), "data/corpus_manifest.json must exist"
        with open(manifest_path, "r", encoding="utf-8") as f:
            self.manifest = json.load(f)
        self.docs_by_id = {d["document_id"]: d for d in self.manifest["documents"]}

    def test_manifest_scope_and_count(self):
        """Manifest must cover both INDIA and INTERNATIONAL jurisdictions."""
        assert self.manifest["jurisdiction_scope"] == "INDIA_AND_INTERNATIONAL"
        assert self.manifest["total_documents"] == len(self.manifest["documents"])
        assert self.manifest["total_documents"] >= 23

    def test_international_treaty_provenance_and_hashes(self):
        """All downloaded international treaties must have matching SHA-256 hashes."""
        treaties = [
            ("doc-trips-1994", "wto_trips_agreement_1994.pdf", "baa5beb7dda530e57dcf126779e4a0a53571460e19ed72a8aeb6e90500af5540"),
            ("doc-cbd-1992", "un_cbd_convention_1992.pdf", "9acd3886bfb0b3c3a4d75b254b53dd4ab084d7ad59915f09f03bbe92cdc75517"),
            ("doc-nagoya-protocol-2010", "un_cbd_nagoya_protocol_2010.pdf", "cdbd496bd361317d3b7237124177974bebac4cc800cf1974896bc19234cce856"),
            ("doc-wipo-gratk-2024", "wipo_gratk_treaty_2024.pdf", "1b898fd1a1655cd34a91060cbfa948d354eb99c0cee4a9ca83357b337c1e0f38"),
        ]

        raw_dir = Path("data/raw/international")
        for doc_id, fn, expected_hash in treaties:
            entry = self.docs_by_id.get(doc_id)
            assert entry is not None, f"Manifest missing {doc_id}"
            assert entry["original_filename"] == fn
            assert entry["jurisdiction"] == "INTERNATIONAL"
            assert entry["legal_context"] == "International treaty/instrument"
            assert entry["sha256"] == expected_hash

            # Verify actual file on disk
            disk_file = raw_dir / fn
            assert disk_file.exists(), f"Raw source PDF missing: {disk_file}"
            actual_hash = hashlib.sha256(disk_file.read_bytes()).hexdigest()
            assert actual_hash == expected_hash, f"Hash mismatch for {fn}"

    def test_distinct_legal_context_taxonomies(self):
        """Every document must have an accurate, un-conflated legal_context tag."""
        valid_contexts = {
            "International treaty/instrument",
            "Foreign regulatory guidance",
            "EU regional legislation",
            "Indian domestic law",
        }

        for doc in self.manifest["documents"]:
            ctx = doc.get("legal_context")
            assert ctx in valid_contexts, f"Invalid legal_context '{ctx}' in {doc['document_id']}"

            # Strict isolation checks
            if doc["jurisdiction"] == "INDIA":
                assert ctx == "Indian domestic law", f"Indian document tagged as {ctx}"
            elif doc["document_id"] == "doc-us-fda-botanical-2016":
                assert ctx == "Foreign regulatory guidance"
                assert doc["document_type"] == "Guideline"
            elif doc["document_id"] == "doc-eu-directive-2004-24-ec":
                assert ctx == "EU regional legislation"
                assert doc["document_type"] == "Regulation"
            elif doc["document_id"] in ["doc-trips-1994", "doc-cbd-1992", "doc-nagoya-protocol-2010", "doc-wipo-gratk-2024"]:
                assert ctx == "International treaty/instrument"
                assert doc["document_type"] == "Treaty"

    def test_corpus_gaps_documented_without_synthesis(self):
        """Corpus gaps for FDA and EU Directive must be recorded explicitly with notes."""
        fda_entry = self.docs_by_id.get("doc-us-fda-botanical-2016")
        assert fda_entry is not None
        assert fda_entry["extraction_status"] == "upstream_access_restricted_gap"
        assert fda_entry["sha256"] is None
        assert "Akamai" in fda_entry["notes_requiring_manual_verification"]

        eu_entry = self.docs_by_id.get("doc-eu-directive-2004-24-ec")
        assert eu_entry is not None
        assert eu_entry["extraction_status"] == "upstream_access_restricted_gap"
        assert eu_entry["sha256"] is None
        assert "WAF" in eu_entry["notes_requiring_manual_verification"]


class TestInternationalStructuralChunking:
    """Verifies structural chunk generation, article hierarchy, and metadata envelopes."""

    @pytest.fixture(autouse=True)
    def setup_chunks(self):
        chunks_dir = Path("data/processed/structural_chunks")
        assert chunks_dir.exists()

        def load_chunks(doc_id):
            fpath = chunks_dir / f"{doc_id}_chunks.json"
            assert fpath.exists(), f"Chunks file missing: {fpath}"
            with open(fpath, "r", encoding="utf-8") as f:
                raw = json.load(f)
            return [LegalChunk.model_validate(c) for c in raw]

        self.trips_chunks = load_chunks("doc-trips-1994")
        self.cbd_chunks = load_chunks("doc-cbd-1992")
        self.nagoya_chunks = load_chunks("doc-nagoya-protocol-2010")
        self.wipo_chunks = load_chunks("doc-wipo-gratk-2024")

    def test_all_chunks_have_international_jurisdiction_and_metadata(self):
        """Every international chunk must have full 16-field envelope with jurisdiction=INTERNATIONAL."""
        for chunks in [self.trips_chunks, self.cbd_chunks, self.nagoya_chunks, self.wipo_chunks]:
            for c in chunks:
                assert c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL
                assert c.metadata.document_type == DocumentType.TREATY
                assert c.metadata.status == LegalStatus.ACTIVE
                assert c.metadata.source_url is not None
                assert c.metadata.snapshot_hash is not None
                assert c.metadata.retrieval_date is not None
                assert len(c.metadata.applicable_domain) > 0
                assert c.content and len(c.content.strip()) > 20

    def test_trips_key_article_provisions(self):
        """TRIPS must contain Articles 7, 8, 27 (with paragraphs 1, 2, 3), 28, 29, 30."""
        refs = {c.metadata.section_ref for c in self.trips_chunks}
        required_targets = [
            "Article 7",
            "Article 8",
            "Article 27",
            "Article 27(1)",
            "Article 27(2)",
            "Article 27(3)",
            "Article 28",
            "Article 29",
            "Article 30",
        ]
        for t in required_targets:
            assert t in refs, f"Missing required TRIPS provision: {t}"

        # Check content of Article 27
        art27_chunk = next(c for c in self.trips_chunks if c.metadata.section_ref == "Article 27")
        assert "Patentable Subject Matter" in art27_chunk.content or "patent" in art27_chunk.content.lower()

    def test_cbd_key_article_provisions(self):
        """CBD must contain Articles 1, 8 (with pinpoint 8(j) traditional knowledge), and 15."""
        refs = {c.metadata.section_ref for c in self.cbd_chunks}
        required_targets = ["Article 1", "Article 8", "Article 8(j)", "Article 15"]
        for t in required_targets:
            assert t in refs, f"Missing required CBD provision: {t}"

        # Verify Article 8(j) content focuses on indigenous knowledge and benefit sharing
        art8j_chunk = next(c for c in self.cbd_chunks if c.metadata.section_ref == "Article 8(j)")
        content_lower = art8j_chunk.content.lower()
        assert "indigenous and local communities" in content_lower
        assert "traditional lifestyles" in content_lower or "traditional" in content_lower
        assert "equitable sharing" in content_lower

    def test_nagoya_key_article_provisions(self):
        """Nagoya Protocol must contain Articles 5, 6, 7, 15, and 16."""
        refs = {c.metadata.section_ref for c in self.nagoya_chunks}
        required_targets = ["Article 5", "Article 6", "Article 7", "Article 15", "Article 16"]
        for t in required_targets:
            assert t in refs, f"Missing required Nagoya provision: {t}"

        # Verify Article 5 addresses benefit-sharing
        art5_chunk = next(c for c in self.nagoya_chunks if c.metadata.section_ref == "Article 5")
        assert "benefit-sharing" in art5_chunk.content.lower() or "benefits" in art5_chunk.content.lower()

    def test_wipo_gratk_key_article_provisions(self):
        """WIPO GRATK Treaty must contain Articles 1, 2, 3 (with 3.1, 3.2), 4, 5, 6."""
        refs = {c.metadata.section_ref for c in self.wipo_chunks}
        required_targets = [
            "Article 1",
            "Article 2",
            "Article 3",
            "Article 3.1",
            "Article 3.2",
            "Article 4",
            "Article 5",
            "Article 6",
        ]
        for t in required_targets:
            assert t in refs, f"Missing required WIPO GRATK provision: {t}"

        # Verify Article 3 disclosure requirement
        art3_chunk = next(c for c in self.wipo_chunks if c.metadata.section_ref == "Article 3")
        assert "disclosure requirement" in art3_chunk.content.lower() or "genetic resources" in art3_chunk.content.lower()

    def test_chunk_ids_are_globally_unique(self):
        """All international chunk IDs must be strictly unique."""
        all_ids = []
        for chunks in [self.trips_chunks, self.cbd_chunks, self.nagoya_chunks, self.wipo_chunks]:
            all_ids.extend([c.chunk_id for c in chunks])
        assert len(all_ids) == len(set(all_ids)), "Duplicate chunk IDs detected!"


class TestVectorStoreJurisdictionIsolation:
    """Verifies that vector store indexing preserved all India chunks and partitions queries."""

    @pytest.fixture(autouse=True)
    def setup_services(self):
        self.store = VectorStoreService()
        self.embedder = EmbeddingService()

    def test_vector_store_chunk_count_preservation(self):
        """Existing baseline India (5,736) and International (210) records are preserved alongside RQ-1.4/1.4.1 chunks."""
        from collections import Counter
        from backend.app.services.retrieval.indexer import CorpusIndexer

        col = self.store.get_or_create_collection()
        snapshot = col.get(include=["metadatas"])
        chroma_ids = snapshot["ids"]
        metas = snapshot["metadatas"]

        # 1. No duplicate records in collection
        assert len(chroma_ids) == len(set(chroma_ids)), "Duplicate chunk IDs detected in ChromaDB!"
        assert self.store.count() == len(chroma_ids)

        # 2. International partition preserved identically (210 treaty chunks across 4 instruments)
        jur_counts = Counter(m.get("jurisdiction") for m in metas)
        doc_counts = Counter(m.get("document_id") for m in metas)
        assert jur_counts["INTERNATIONAL"] == 210, (
            f"Expected 210 INTERNATIONAL chunks, found {jur_counts['INTERNATIONAL']}"
        )
        assert doc_counts["doc-trips-1994"] == 77
        assert doc_counts["doc-cbd-1992"] == 67
        assert doc_counts["doc-nagoya-protocol-2010"] == 41
        assert doc_counts["doc-wipo-gratk-2024"] == 25

        # 3. Verify 1:1 parity against structural chunk manifests (no unexpected insertions or deletions)
        chunk_files = sorted(Path("data/processed/structural_chunks").glob("doc-*_chunks.json"))
        expected_ids = set()
        expected_doc_counts = Counter()
        for cf in chunk_files:
            entries = json.loads(cf.read_text(encoding="utf-8"))
            for item in entries:
                cid = item["chunk_id"]
                if cid not in expected_ids:
                    expected_ids.add(cid)
                    expected_doc_counts[item["metadata"]["document_id"]] += 1

        chroma_id_set = set(chroma_ids)
        assert chroma_id_set == expected_ids, (
            f"Mismatch between ChromaDB and structural manifests: "
            f"extra={sorted(chroma_id_set - expected_ids)[:5]}, "
            f"missing={sorted(expected_ids - chroma_id_set)[:5]}"
        )
        assert doc_counts == expected_doc_counts
        assert jur_counts["INDIA"] >= 5736

        # 4. Exact three RQ-1.4/RQ-1.4.1 chunks exist once each
        rq14_ids = [
            "doc-drugs_rules_1945_2024_09_09_2024-rule-158-b",
            "doc-api-part1-vol2-monograph-brahmi",
            "doc-api-part1-vol4-monograph-mandukaparni",
        ]
        for cid in rq14_ids:
            assert chroma_ids.count(cid) == 1, f"Expected exactly 1 record for {cid}, found {chroma_ids.count(cid)}"

        # 5. Repeated ingestion of botanical monograph manifest is idempotent (zero duplicates)
        count_before = self.store.count()
        CorpusIndexer().index_corpus(file_patterns=["doc-api-monographs-botanical"])
        assert self.store.count() == count_before

    def test_international_query_returns_zero_india_chunks(self):
        """Querying with jurisdiction=INTERNATIONAL must strictly return only international chunks."""
        q_emb = self.embedder.embed_query("mandatory patent disclosure requirement for genetic resources and traditional knowledge")
        results = self.store.query(
            query_embedding=q_emb,
            jurisdiction=Jurisdiction.INTERNATIONAL,
            n_results=10,
        )

        assert len(results) > 0, "Expected international results"
        for r in results:
            assert r.metadata.jurisdiction == Jurisdiction.INTERNATIONAL, (
                f"Contamination! Indian chunk returned in international query: {r.chunk_id}"
            )
            assert r.metadata.document_type == DocumentType.TREATY

    def test_india_query_returns_zero_international_chunks(self):
        """Querying with jurisdiction=INDIA must strictly return only Indian chunks."""
        q_emb = self.embedder.embed_query("Section 3(p) patentability of traditional knowledge inventions")
        results = self.store.query(
            query_embedding=q_emb,
            jurisdiction=Jurisdiction.INDIA,
            n_results=10,
        )

        assert len(results) > 0, "Expected Indian results"
        for r in results:
            assert r.metadata.jurisdiction == Jurisdiction.INDIA, (
                f"Contamination! International chunk returned in Indian query: {r.chunk_id}"
            )

