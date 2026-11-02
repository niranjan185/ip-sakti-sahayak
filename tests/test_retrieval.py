"""Unit tests for embedding formatting, persistent vector store, indexing, and retrieval.

Uses lightweight fixtures and deterministic mock embeddings so tests execute rapidly
and reliably without downloading external weights or heavy models.
"""

from datetime import date
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
from typing import List, Optional
import unittest
import numpy as np

from backend.app.core.constants import DocumentType, Jurisdiction, LegalStatus
from backend.app.schemas.legal_document import LegalChunk, LegalDocumentChunkMetadata
from backend.app.schemas.retrieval import (
    IndexingRequest,
    RetrievalRequest,
    RetrievalResponse,
    RetrievedChunk,
)
from backend.app.services.retrieval.embeddings import EmbeddingService
from backend.app.services.retrieval.indexer import CorpusIndexer
from backend.app.services.retrieval.retriever import LegalRetriever
from backend.app.services.retrieval.vector_store import VectorStoreService


class MockEmbeddingService:
    """Fast, deterministic 384-dimensional mock embedding service for unit testing."""

    def __init__(
        self,
        dimension: int = 384,
        query_prefix: str = "query: ",
        passage_prefix: str = "passage: ",
    ):
        self.dimension = dimension
        self.query_prefix = query_prefix
        self.passage_prefix = passage_prefix
        self.recorded_calls: List[str] = []

    def format_query(self, query: str) -> str:
        cleaned = query.strip()
        if self.query_prefix and not cleaned.startswith(self.query_prefix):
            return f"{self.query_prefix}{cleaned}"
        return cleaned

    def format_passage(self, passage: str) -> str:
        cleaned = passage.strip()
        if self.passage_prefix and not cleaned.startswith(self.passage_prefix):
            return f"{self.passage_prefix}{cleaned}"
        return cleaned

    def _hash_to_vector(self, text: str) -> List[float]:
        self.recorded_calls.append(text)
        # Generate pseudo-random deterministic vector from SHA-256 hash
        seed = int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:8], 16)
        rng = np.random.default_rng(seed)
        vec = rng.standard_normal(self.dimension)
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        return vec.tolist()

    def embed_query(self, query: str) -> List[float]:
        formatted = self.format_query(query)
        return self._hash_to_vector(formatted)

    def embed_passage(self, passage: str) -> List[float]:
        formatted = self.format_passage(passage)
        return self._hash_to_vector(formatted)

    def embed_passages(self, passages: List[str], batch_size: Optional[int] = None) -> List[List[float]]:
        return [self.embed_passage(p) for p in passages]

    def embed_text(self, text: str) -> List[float]:
        return self._hash_to_vector(text)

    def embed_batch(self, texts: List[str], batch_size: Optional[int] = None) -> List[List[float]]:
        return [self.embed_text(t) for t in texts]


def create_sample_legal_chunk(
    chunk_id: str,
    content: str,
    section_ref: str = "Section 3(p)",
    jurisdiction: Jurisdiction = Jurisdiction.INDIA,
    doc_id: str = "doc-patents-1970",
    page_start: int = 10,
    page_end: int = 10,
) -> LegalChunk:
    """Helper to build a valid sample LegalChunk with 16-field metadata envelope."""
    metadata = LegalDocumentChunkMetadata(
        document_id=doc_id,
        version_id=f"{doc_id}-v2024",
        parent_version_id=None,
        title="The Patents Act, 1970",
        authority="Indian Patent Office (IPO)",
        jurisdiction=jurisdiction,
        document_type=DocumentType.STATUTE,
        section_ref=section_ref,
        effective_from=date(1972, 4, 20),
        effective_until=None,
        status=LegalStatus.ACTIVE,
        source_url="https://ipindia.gov.in/patents.htm",
        source_snapshot="databases/PatentsAct1970.pdf",
        snapshot_hash="abc123hash",
        retrieval_date=date(2026, 10, 31),
        applicable_domain=["IPR", "Traditional Knowledge", "Ayurveda"],
    )
    return LegalChunk(
        chunk_id=chunk_id,
        content=content,
        parent_context=f"[The Patents Act, 1970 > CHAPTER II > {section_ref}]",
        structure_type="Clause",
        page_start=page_start,
        page_end=page_end,
        is_ambiguous_structure=False,
        notes=None,
        metadata=metadata,
    )


class TestEmbeddingAndVectorRetrieval(unittest.TestCase):
    """Comprehensive test suite for Task 1.3 Embeddings and Vector Retrieval."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp()
        self.chroma_dir = Path(self.temp_dir) / "chroma_test"
        self.chunks_dir = Path(self.temp_dir) / "chunks_test"
        self.chunks_dir.mkdir(parents=True, exist_ok=True)

        self.mock_embedder = MockEmbeddingService(dimension=384)
        self.vector_store = VectorStoreService(
            persist_directory=str(self.chroma_dir),
            collection_name="test_legal_collection",
        )

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_embedding_dimensions_and_consistency(self):
        """Verify that embedding output dimensionality is strictly 384 and deterministic."""
        text = "An invention which in effect is traditional knowledge is not patentable under Section 3(p)."
        emb1 = self.mock_embedder.embed_query(text)
        emb2 = self.mock_embedder.embed_query(text)

        self.assertEqual(len(emb1), 384)
        self.assertEqual(emb1, emb2)

        # Different text produces different embedding
        emb3 = self.mock_embedder.embed_query("Ayurveda Aahara regulations 2022")
        self.assertNotEqual(emb1, emb3)

    def test_query_and_passage_prefix_formatting(self):
        """Verify that query: and passage: prefixes are prepended as required by E5 models."""
        service = EmbeddingService(
            query_prefix="query: ",
            passage_prefix="passage: ",
        )
        # Test formatting methods
        q_formatted = service.format_query("What is Section 3(p)?")
        self.assertEqual(q_formatted, "query: What is Section 3(p)?")

        # Does not double-prefix
        q_double = service.format_query("query: What is Section 3(p)?")
        self.assertEqual(q_double, "query: What is Section 3(p)?")

        p_formatted = service.format_passage("Section 3(p) excludes traditional knowledge.")
        self.assertEqual(p_formatted, "passage: Section 3(p) excludes traditional knowledge.")

        # Does not double-prefix
        p_double = service.format_passage("passage: Section 3(p) excludes traditional knowledge.")
        self.assertEqual(p_double, "passage: Section 3(p) excludes traditional knowledge.")

    def test_deterministic_chunk_ids(self):
        """Verify that chunks stored in Chroma retain exact deterministic IDs."""
        chunk = create_sample_legal_chunk(
            chunk_id="doc-patents-1970-sec-3-p",
            content="an invention which in effect is traditional knowledge...",
        )
        emb = self.mock_embedder.embed_passages([chunk.content])
        self.vector_store.upsert_chunks([chunk], emb)

        collection = self.vector_store.get_or_create_collection()
        item = collection.get(ids=["doc-patents-1970-sec-3-p"])
        self.assertEqual(len(item["ids"]), 1)
        self.assertEqual(item["ids"][0], "doc-patents-1970-sec-3-p")

    def test_indexing_and_safe_reruns(self):
        """Verify that re-indexing the same chunks is idempotent and does not create duplicate entries."""
        chunk1 = create_sample_legal_chunk("chunk-1", "First statutory provision text")
        chunk2 = create_sample_legal_chunk("chunk-2", "Second statutory provision text")

        embs = self.mock_embedder.embed_passages([chunk1.content, chunk2.content])
        count1 = self.vector_store.upsert_chunks([chunk1, chunk2], embs)
        self.assertEqual(count1, 2)
        self.assertEqual(self.vector_store.count(), 2)

        # Re-run upsert with same IDs
        count2 = self.vector_store.upsert_chunks([chunk1, chunk2], embs)
        self.assertEqual(count2, 2)
        # Count must remain exactly 2, not 4
        self.assertEqual(self.vector_store.count(), 2)

    def test_metadata_preservation(self):
        """Verify that the 16-field metadata envelope and provenance survive vector store round-trip."""
        chunk = create_sample_legal_chunk(
            chunk_id="meta-test-chunk-1",
            content="Testing 16-field metadata preservation in ChromaDB.",
            section_ref="Section 3(h)",
            page_start=14,
            page_end=15,
        )
        embs = self.mock_embedder.embed_passages([chunk.content])
        self.vector_store.upsert_chunks([chunk], embs)

        retriever = LegalRetriever(
            embedding_service=self.mock_embedder,
            vector_store=self.vector_store,
        )
        resp = retriever.retrieve(RetrievalRequest(query="Testing 16-field", top_k=1))

        self.assertEqual(len(resp.chunks), 1)
        r = resp.chunks[0]

        # Verify chunk attributes
        self.assertEqual(r.chunk_id, "meta-test-chunk-1")
        self.assertEqual(r.page_start, 14)
        self.assertEqual(r.page_end, 15)
        self.assertEqual(r.structure_type, "Clause")
        self.assertIn("Section 3(h)", r.parent_context)

        # Verify 16-field metadata envelope
        m = r.metadata
        self.assertEqual(m.document_id, "doc-patents-1970")
        self.assertEqual(m.version_id, "doc-patents-1970-v2024")
        self.assertEqual(m.title, "The Patents Act, 1970")
        self.assertEqual(m.authority, "Indian Patent Office (IPO)")
        self.assertEqual(m.jurisdiction, Jurisdiction.INDIA)
        self.assertEqual(m.document_type, DocumentType.STATUTE)
        self.assertEqual(m.section_ref, "Section 3(h)")
        self.assertEqual(m.effective_from, date(1972, 4, 20))
        self.assertIsNone(m.effective_until)
        self.assertEqual(m.status, LegalStatus.ACTIVE)
        self.assertEqual(m.source_url, "https://ipindia.gov.in/patents.htm")
        self.assertEqual(m.source_snapshot, "databases/PatentsAct1970.pdf")
        self.assertEqual(m.snapshot_hash, "abc123hash")
        self.assertEqual(m.retrieval_date, date(2026, 10, 31))
        self.assertIn("Traditional Knowledge", m.applicable_domain)

    def test_jurisdiction_filtering(self):
        """Verify strict jurisdictional partitioning between INDIA and INTERNATIONAL contexts."""
        india_chunk = create_sample_legal_chunk(
            chunk_id="india-chunk-1",
            content="Indian patent law provision relating to traditional knowledge.",
            jurisdiction=Jurisdiction.INDIA,
        )
        intl_chunk = create_sample_legal_chunk(
            chunk_id="intl-chunk-1",
            content="International patent law provision under the Patent Cooperation Treaty.",
            jurisdiction=Jurisdiction.INTERNATIONAL,
            doc_id="doc-wipo-pct",
        )

        embs = self.mock_embedder.embed_passages([india_chunk.content, intl_chunk.content])
        self.vector_store.upsert_chunks([india_chunk, intl_chunk], embs)
        self.assertEqual(self.vector_store.count(), 2)

        retriever = LegalRetriever(
            embedding_service=self.mock_embedder,
            vector_store=self.vector_store,
        )

        # Query INDIA jurisdiction
        india_resp = retriever.retrieve(
            RetrievalRequest(query="patent law provision", jurisdiction=Jurisdiction.INDIA, top_k=5)
        )
        self.assertTrue(all(c.metadata.jurisdiction == Jurisdiction.INDIA for c in india_resp.chunks))
        self.assertTrue(any(c.chunk_id == "india-chunk-1" for c in india_resp.chunks))
        self.assertFalse(any(c.chunk_id == "intl-chunk-1" for c in india_resp.chunks))

        # Query INTERNATIONAL jurisdiction
        intl_resp = retriever.retrieve(
            RetrievalRequest(query="patent law provision", jurisdiction=Jurisdiction.INTERNATIONAL, top_k=5)
        )
        self.assertTrue(all(c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL for c in intl_resp.chunks))
        self.assertTrue(any(c.chunk_id == "intl-chunk-1" for c in intl_resp.chunks))
        self.assertFalse(any(c.chunk_id == "india-chunk-1" for c in intl_resp.chunks))

    def test_retrieval_response_structure(self):
        """Verify retrieval response format, score bounds, and disclaimer inclusion."""
        chunk = create_sample_legal_chunk("resp-test-1", "Ayurveda Aahara labelling norms.")
        embs = self.mock_embedder.embed_passages([chunk.content])
        self.vector_store.upsert_chunks([chunk], embs)

        retriever = LegalRetriever(
            embedding_service=self.mock_embedder,
            vector_store=self.vector_store,
        )
        resp = retriever.retrieve(RetrievalRequest(query="Ayurveda Aahara labelling", top_k=1))

        self.assertIsInstance(resp, RetrievalResponse)
        self.assertEqual(resp.query, "Ayurveda Aahara labelling")
        self.assertEqual(resp.jurisdiction, Jurisdiction.INDIA)
        self.assertEqual(resp.total_retrieved, 1)
        self.assertIn("not legal advice", resp.disclaimer.lower())

        r_chunk = resp.chunks[0]
        self.assertIsInstance(r_chunk, RetrievedChunk)
        self.assertGreaterEqual(r_chunk.score, 0.0)
        self.assertLessEqual(r_chunk.score, 1.0)
        self.assertIsNotNone(r_chunk.distance)

    def test_empty_query_and_empty_collection(self):
        """Verify graceful behavior when querying empty vector collection or sending blank query."""
        retriever = LegalRetriever(
            embedding_service=self.mock_embedder,
            vector_store=self.vector_store,
        )
        # Empty collection
        resp = retriever.retrieve(RetrievalRequest(query="Any legal search term", top_k=5))
        self.assertEqual(resp.total_retrieved, 0)
        self.assertEqual(len(resp.chunks), 0)

        # Blank query
        resp_blank = retriever.retrieve(RetrievalRequest(query="   ", top_k=5))
        self.assertEqual(resp_blank.total_retrieved, 0)
        self.assertEqual(len(resp_blank.chunks), 0)

    def test_malformed_chunk_handling(self):
        """Verify that malformed or empty chunks are skipped without raising unhandled crashes."""
        # Create a valid chunk file and a malformed chunk in disk directory
        valid_chunk = create_sample_legal_chunk("valid-1", "Valid statutory text")
        test_file = self.chunks_dir / "doc-test_chunks.json"

        data = [
            valid_chunk.model_dump(mode="json"),
            {"chunk_id": "malformed-1"},  # Missing required content, parent_context, metadata
            {"chunk_id": "empty-1", "content": "   ", "parent_context": "ctx", "structure_type": "Section", "page_start": 1, "page_end": 1, "is_ambiguous_structure": False, "metadata": valid_chunk.metadata.model_dump(mode="json")},  # Empty text
        ]

        with open(test_file, "w", encoding="utf-8") as f:
            json.dump(data, f)

        indexer = CorpusIndexer(
            chunks_directory=str(self.chunks_dir),
            embedding_service=self.mock_embedder,
            vector_store=self.vector_store,
        )
        result = indexer.index_corpus(batch_size=2)

        self.assertEqual(result.total_chunks_read, 3)
        self.assertEqual(result.total_chunks_indexed, 1)
        self.assertEqual(result.total_chunks_skipped, 1)  # empty content
        self.assertEqual(result.failed_chunks, 1)  # malformed validation error
        self.assertEqual(self.vector_store.count(), 1)

    def test_duplicate_source_documents(self):
        """Verify that duplicate source documents identified in manifest are skipped."""
        summary = {
            "skipped_duplicates": [
                {
                    "duplicate_filename": "The_Biological_Diversity_Act_with-Amendment-2023 (1).pdf",
                    "canonical_document_id": "doc-the_biological_diversity_act_with-amendment-2023",
                    "sha256": "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
                }
            ]
        }
        with open(self.chunks_dir / "chunks_summary.json", "w", encoding="utf-8") as f:
            json.dump(summary, f)

        indexer = CorpusIndexer(
            chunks_directory=str(self.chunks_dir),
            embedding_service=self.mock_embedder,
            vector_store=self.vector_store,
        )
        result = indexer.index_corpus()
        self.assertIn("The_Biological_Diversity_Act_with-Amendment-2023 (1).pdf", result.skipped_duplicate_documents)

    def test_persistence_and_reloading(self):
        """Verify that indexed ChromaDB collections persist across client instances."""
        chunk = create_sample_legal_chunk("persist-1", "Persistent legal clause content.")
        embs = self.mock_embedder.embed_passages([chunk.content])
        self.vector_store.upsert_chunks([chunk], embs)
        self.assertEqual(self.vector_store.count(), 1)

        # Simulate fresh client reload against the same directory
        reloaded_store = VectorStoreService(
            persist_directory=str(self.chroma_dir),
            collection_name="test_legal_collection",
        )
        self.assertEqual(reloaded_store.count(), 1)
        coll = reloaded_store.get_or_create_collection()
        item = coll.get(ids=["persist-1"])
        self.assertEqual(item["ids"][0], "persist-1")

    def test_api_status_and_query_endpoints(self):
        """Verify API endpoints return valid JSON and enforce validation constraints."""
        from fastapi.testclient import TestClient
        from backend.app.main import app
        from backend.app.api.v1.endpoints import retrieval as retrieval_endpoint

        client = TestClient(app)
        # Test status endpoint
        status_resp = client.get("/api/v1/retrieval/status")
        self.assertEqual(status_resp.status_code, 200)
        status_data = status_resp.json()
        self.assertEqual(status_data["embedding_model"], "intfloat/multilingual-e5-small")

        # Test query validation (< 3 chars)
        invalid_resp = client.post("/api/v1/retrieval/query", json={"query": "ab"})
        self.assertEqual(invalid_resp.status_code, 422)

        # Test query with mocked retriever
        orig_get_retriever = retrieval_endpoint.get_retriever
        retrieval_endpoint.get_retriever = lambda: LegalRetriever(
            embedding_service=self.mock_embedder,
            vector_store=self.vector_store,
        )
        try:
            valid_resp = client.post(
                "/api/v1/retrieval/query",
                json={"query": "Patents Act traditional knowledge", "jurisdiction": "INDIA", "top_k": 2},
            )
            self.assertEqual(valid_resp.status_code, 200)
            res_json = valid_resp.json()
            self.assertEqual(res_json["jurisdiction"], "INDIA")
            self.assertIn("not legal advice", res_json["disclaimer"].lower())
        finally:
            retrieval_endpoint.get_retriever = orig_get_retriever


if __name__ == "__main__":
    unittest.main()

