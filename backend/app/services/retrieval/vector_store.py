"""ChromaDB vector store service interface.

Manages persistent vector index storage, collection creation, metadata serialization,
and filtered semantic retrieval. Strictly enforces jurisdictional boundaries as specified
in ADR-002 and ARCHITECTURE.md Section 2.
"""

from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional
import chromadb
from chromadb.config import Settings as ChromaSettings

from backend.app.core.config import get_settings
from backend.app.core.constants import DocumentType, Jurisdiction, LegalStatus
from backend.app.schemas.legal_document import LegalChunk, LegalDocumentChunkMetadata
from backend.app.schemas.retrieval import RetrievedChunk

_SHARED_CHROMA_CLIENTS: Dict[str, chromadb.ClientAPI] = {}


class VectorStoreService:
    """Manages persistent ChromaDB vector storage and query retrieval."""

    def __init__(
        self,
        persist_directory: Optional[str] = None,
        collection_name: Optional[str] = None,
    ):
        settings = get_settings()
        self.persist_directory = Path(persist_directory or settings.CHROMA_PERSIST_DIRECTORY)
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name or settings.CHROMA_COLLECTION_NAME
        self._client: Optional[chromadb.ClientAPI] = None

    @property
    def client(self) -> chromadb.ClientAPI:
        """Lazy loader for persistent ChromaDB client with process-level singleton caching."""
        if self._client is None:
            path_key = str(self.persist_directory.resolve())
            if path_key not in _SHARED_CHROMA_CLIENTS:
                _SHARED_CHROMA_CLIENTS[path_key] = chromadb.PersistentClient(
                    path=path_key,
                    settings=ChromaSettings(anonymized_telemetry=False),
                )
            self._client = _SHARED_CHROMA_CLIENTS[path_key]
        return self._client

    def get_or_create_collection(self) -> chromadb.Collection:
        """Get or create the target collection configured with cosine distance."""
        return self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={
                "description": "Authoritative Ayurvedic IPR & Regulatory Knowledge Corpus",
                "hnsw:space": "cosine",
            },
        )

    def count(self) -> int:
        """Return the total number of chunks currently stored in the collection."""
        try:
            collection = self.get_or_create_collection()
            return collection.count()
        except Exception:
            return 0

    def reset_collection(self) -> None:
        """Delete and recreate the collection for fresh indexing."""
        try:
            self.client.delete_collection(name=self.collection_name)
        except Exception:
            pass
        self.get_or_create_collection()

    @staticmethod
    def chunk_to_chroma_metadata(chunk: LegalChunk) -> Dict[str, Any]:
        """Flatten LegalChunk and LegalDocumentChunkMetadata into Chroma scalar metadata."""
        meta = chunk.metadata
        return {
            "chunk_id": str(chunk.chunk_id),
            "document_id": str(meta.document_id),
            "version_id": str(meta.version_id),
            "parent_version_id": str(meta.parent_version_id or ""),
            "title": str(meta.title),
            "authority": str(meta.authority),
            "jurisdiction": str(meta.jurisdiction.value if hasattr(meta.jurisdiction, "value") else meta.jurisdiction),
            "document_type": str(meta.document_type.value if hasattr(meta.document_type, "value") else meta.document_type),
            "section_ref": str(meta.section_ref),
            "effective_from": meta.effective_from.isoformat() if meta.effective_from else "",
            "effective_until": meta.effective_until.isoformat() if meta.effective_until else "",
            "status": str(meta.status.value if hasattr(meta.status, "value") else meta.status),
            "source_url": str(meta.source_url or ""),
            "source_snapshot": str(meta.source_snapshot or ""),
            "snapshot_hash": str(meta.snapshot_hash or ""),
            "retrieval_date": meta.retrieval_date.isoformat() if hasattr(meta.retrieval_date, "isoformat") else str(meta.retrieval_date),
            "applicable_domain": ", ".join(meta.applicable_domain) if meta.applicable_domain else "",
            "parent_context": str(chunk.parent_context),
            "structure_type": str(chunk.structure_type),
            "page_start": int(chunk.page_start),
            "page_end": int(chunk.page_end),
            "is_ambiguous_structure": bool(chunk.is_ambiguous_structure),
            "notes": str(chunk.notes or ""),
        }

    @staticmethod
    def chroma_result_to_retrieved_chunk(
        chunk_id: str,
        document_text: str,
        metadata: Dict[str, Any],
        distance: float,
    ) -> RetrievedChunk:
        """Reconstruct a typed RetrievedChunk from ChromaDB query output."""
        # Parse dates
        eff_from = None
        eff_from_str = metadata.get("effective_from")
        if eff_from_str:
            try:
                eff_from = date.fromisoformat(eff_from_str)
            except (ValueError, TypeError):
                eff_from = None

        eff_until = None
        eff_until_str = metadata.get("effective_until")
        if eff_until_str:
            try:
                eff_until = date.fromisoformat(eff_until_str)
            except (ValueError, TypeError):
                eff_until = None

        ret_date = date.today()
        ret_date_str = metadata.get("retrieval_date")
        if ret_date_str:
            try:
                ret_date = date.fromisoformat(ret_date_str)
            except (ValueError, TypeError):
                ret_date = date.today()

        # Parse enums (fail-closed for corrupt or missing jurisdiction metadata)
        jurisdiction_raw = metadata.get("jurisdiction")
        jurisdiction = None
        if jurisdiction_raw:
            try:
                jurisdiction = Jurisdiction(jurisdiction_raw)
            except ValueError:
                jurisdiction = None

        doc_type_val = metadata.get("document_type", "Statute")
        try:
            doc_type = DocumentType(doc_type_val)
        except ValueError:
            doc_type = DocumentType.STATUTE

        status_val = metadata.get("status", "Active")
        try:
            status = LegalStatus(status_val)
        except ValueError:
            status = LegalStatus.ACTIVE

        # Parse domain list
        domain_raw = metadata.get("applicable_domain", "")
        applicable_domain = [d.strip() for d in domain_raw.split(",") if d.strip()] if domain_raw else []

        envelope = LegalDocumentChunkMetadata(
            document_id=metadata.get("document_id", ""),
            version_id=metadata.get("version_id", ""),
            parent_version_id=metadata.get("parent_version_id") or None,
            title=metadata.get("title", ""),
            authority=metadata.get("authority", ""),
            jurisdiction=jurisdiction,
            document_type=doc_type,
            section_ref=metadata.get("section_ref", ""),
            effective_from=eff_from,
            effective_until=eff_until,
            status=status,
            source_url=metadata.get("source_url") or None,
            source_snapshot=metadata.get("source_snapshot") or None,
            snapshot_hash=metadata.get("snapshot_hash") or None,
            retrieval_date=ret_date,
            applicable_domain=applicable_domain,
        )

        # In cosine distance space, similarity = 1 - distance
        score = round(max(0.0, min(1.0, 1.0 - distance)), 4)

        return RetrievedChunk(
            chunk_id=chunk_id,
            content=document_text,
            parent_context=metadata.get("parent_context", ""),
            structure_type=metadata.get("structure_type", "Section"),
            page_start=int(metadata.get("page_start", 1)),
            page_end=int(metadata.get("page_end", 1)),
            is_ambiguous_structure=bool(metadata.get("is_ambiguous_structure", False)),
            score=score,
            distance=round(distance, 4),
            metadata=envelope,
        )

    def upsert_chunks(
        self,
        chunks: List[LegalChunk],
        embeddings: List[List[float]],
    ) -> int:
        """Upsert structural chunks and their embeddings into ChromaDB.

        Uses deterministic chunk IDs so re-indexing is idempotent and never creates duplicates.
        """
        if not chunks:
            return 0
        if len(chunks) != len(embeddings):
            raise ValueError(f"Chunk count ({len(chunks)}) and embedding count ({len(embeddings)}) must match.")

        collection = self.get_or_create_collection()
        ids = [c.chunk_id for c in chunks]
        documents = [c.content for c in chunks]
        metadatas = [self.chunk_to_chroma_metadata(c) for c in chunks]

        collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )
        return len(chunks)

    def query(
        self,
        query_embedding: List[float],
        jurisdiction: Optional[Jurisdiction] = None,
        n_results: int = 5,
        additional_filters: Optional[Dict[str, Any]] = None,
    ) -> List[RetrievedChunk]:
        """Perform semantic search strictly constrained by jurisdiction boundary."""
        collection = self.get_or_create_collection()

        filter_conditions: List[Dict[str, Any]] = []
        if jurisdiction is not None:
            jur_val = jurisdiction.value if hasattr(jurisdiction, "value") else str(jurisdiction)
            filter_conditions.append({"jurisdiction": jur_val})

        if additional_filters:
            for k, v in additional_filters.items():
                if v is not None:
                    filter_conditions.append({k: v})

        where_filter: Optional[Dict[str, Any]] = None
        if len(filter_conditions) == 1:
            where_filter = filter_conditions[0]
        elif len(filter_conditions) > 1:
            where_filter = {"$and": filter_conditions}

        # If collection is empty, return empty list
        if collection.count() == 0:
            return []

        # Chroma query requires list of embeddings
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=min(n_results, collection.count()),
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        retrieved: List[RetrievedChunk] = []
        ids_list = results.get("ids", [[]])[0]
        docs_list = results.get("documents", [[]])[0]
        metas_list = results.get("metadatas", [[]])[0]
        dists_list = results.get("distances", [[]])[0]

        for cid, doc, meta, dist in zip(ids_list, docs_list, metas_list, dists_list):
            retrieved.append(
                self.chroma_result_to_retrieved_chunk(
                    chunk_id=cid,
                    document_text=doc,
                    metadata=meta,
                    distance=dist,
                )
            )

        # Sort descending by score
        retrieved.sort(key=lambda r: r.score, reverse=True)
        return retrieved
