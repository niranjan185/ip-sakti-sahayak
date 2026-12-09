"""Dedicated ChromaDB indexer for the classical formulary corpus.

Adheres strictly to ADR-011 Option C (Hybrid Partitioned Architecture):
- Maintains a dedicated, partitioned ChromaDB collection: 'ayurveda_classical_formulary_corpus'.
- Leaves 'ayurveda_legal_corpus' (5,946 chunks) strictly untouched.
- Embeds verified classical formulation monographs with complete ingredient composition,
  botanical binomials, ratios, First Schedule citations, and therapeutic indications.
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
import chromadb
from chromadb.config import Settings as ChromaSettings

from backend.app.core.config import get_settings
from backend.app.schemas.classical_formulary import ClassicalFormulationRecord
from backend.app.services.retrieval.embeddings import EmbeddingService

logger = logging.getLogger(__name__)


class ClassicalFormularyIndexer:
    """Manages vector indexing and retrieval for the classical formulary corpus partition."""

    def __init__(
        self,
        persist_directory: Optional[str] = None,
        collection_name: Optional[str] = None,
        embedding_service: Optional[EmbeddingService] = None,
    ):
        settings = get_settings()
        self.persist_directory = Path(persist_directory or settings.CHROMA_PERSIST_DIRECTORY)
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name or settings.CHROMA_FORMULARY_COLLECTION_NAME
        self.embedding_service = embedding_service or EmbeddingService()
        self._client: Optional[chromadb.ClientAPI] = None

    @property
    def client(self) -> chromadb.ClientAPI:
        """Lazy loader for persistent ChromaDB client."""
        if self._client is None:
            self._client = chromadb.PersistentClient(
                path=str(self.persist_directory),
                settings=ChromaSettings(anonymized_telemetry=False),
            )
        return self._client

    def get_or_create_collection(self) -> chromadb.Collection:
        """Get or create the classical formulary collection configured with cosine distance."""
        return self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={
                "description": "Authoritative Ayurvedic Classical Formulary & Botanical Corpus (Phase 4)",
                "hnsw:space": "cosine",
            },
        )

    def count(self) -> int:
        """Return the total number of chunks currently stored in the classical formulary collection."""
        try:
            collection = self.get_or_create_collection()
            return collection.count()
        except Exception:
            return 0

    def reset_collection(self) -> None:
        """Delete and recreate the formulary collection for fresh indexing."""
        try:
            self.client.delete_collection(name=self.collection_name)
        except Exception:
            pass
        self.get_or_create_collection()

    @staticmethod
    def formulation_to_passage(record: ClassicalFormulationRecord) -> str:
        """Format a classical formulation record into an information-dense passage for embedding."""
        ingredient_lines = []
        for i, ing in enumerate(record.ingredients, start=1):
            binomial_str = f" ({ing.accepted_binomial})" if ing.accepted_binomial else ""
            part_str = f", Part: {ing.plant_part}" if ing.plant_part else ""
            qty_str = f", Proportion: {ing.quantity_prescribed}" if ing.quantity_prescribed else ""
            ratio_str = f" [Ratio: {ing.ratio}]" if ing.ratio is not None else ""
            ingredient_lines.append(f"{i}. {ing.sanskrit_name}{binomial_str}{part_str}{qty_str}{ratio_str}")

        ingredients_text = "; ".join(ingredient_lines)
        indications_text = ", ".join(record.therapeutic_indications) if record.therapeutic_indications else "General therapeutic balancing"

        passage = (
            f"Classical Formulation Monograph: {record.formulation_name_english} ({record.formulation_name_sanskrit}).\n"
            f"Dosage Form: {record.dosage_form}.\n"
            f"Classical Treatise: {record.classical_source_treatise}.\n"
            f"Pharmacopoeial Reference: {record.pharmacopoeia_monograph_ref} (Vol: {record.volume}, Page {record.reference_page}, Edition {record.edition_year}).\n"
            f"Ingredients ({len(record.ingredients)} items): {ingredients_text}.\n"
            f"Method of Preparation: {record.preparation_method}\n"
            f"Therapeutic Indications (Roga Rogadhikara): {indications_text}.\n"
            f"Quality Status: {record.quality_review_status.value}."
        )
        return passage

    @staticmethod
    def formulation_to_metadata(record: ClassicalFormulationRecord) -> Dict[str, Any]:
        """Convert formulation record into flat scalar metadata for ChromaDB indexing."""
        ing_sanskrit = [ing.sanskrit_name for ing in record.ingredients]
        ing_binomials = [ing.accepted_binomial for ing in record.ingredients if ing.accepted_binomial]
        bot_ids = [ing.botanical_entity_id for ing in record.ingredients if ing.botanical_entity_id]

        return {
            "monograph_id": str(record.monograph_id),
            "formulation_name_sanskrit": str(record.formulation_name_sanskrit),
            "formulation_name_english": str(record.formulation_name_english),
            "dosage_form": str(record.dosage_form),
            "classical_source_treatise": str(record.classical_source_treatise),
            "pharmacopoeia_monograph_ref": str(record.pharmacopoeia_monograph_ref),
            "ingredient_count": int(len(record.ingredients)),
            "ingredient_sanskrit_names": ", ".join(ing_sanskrit),
            "botanical_binomials": ", ".join(ing_binomials),
            "botanical_entity_ids": ", ".join(bot_ids),
            "therapeutic_indications": ", ".join(record.therapeutic_indications),
            "reference_page": int(record.reference_page),
            "volume": str(record.volume),
            "edition_year": int(record.edition_year),
            "quality_review_status": str(record.quality_review_status.value if hasattr(record.quality_review_status, "value") else record.quality_review_status),
            "corpus_partition": "ayurveda_classical_formulary_corpus",
        }

    def index_formulations(self, formulations: List[ClassicalFormulationRecord]) -> int:
        """Index a batch of approved classical formulation records into ChromaDB."""
        if not formulations:
            return 0

        collection = self.get_or_create_collection()
        ids = []
        passages = []
        metadatas = []

        for rec in formulations:
            passage = self.formulation_to_passage(rec)
            metadata = self.formulation_to_metadata(rec)

            ids.append(f"{rec.monograph_id}-passage")
            passages.append(passage)
            metadatas.append(metadata)

        # Generate dense embeddings
        embeddings = self.embedding_service.embed_passages(passages)
        if hasattr(embeddings, "tolist"):
            embeddings_list = embeddings.tolist()
        elif isinstance(embeddings, list) and len(embeddings) > 0 and hasattr(embeddings[0], "tolist"):
            embeddings_list = [emb.tolist() for emb in embeddings]
        else:
            embeddings_list = embeddings

        # Upsert into ChromaDB
        collection.upsert(
            ids=ids,
            documents=passages,
            metadatas=metadatas,
            embeddings=embeddings_list,
        )

        logger.info("Indexed %d classical formulation passages into %s", len(ids), self.collection_name)
        return len(ids)

    def search_formulations(
        self,
        query: str,
        top_k: int = 5,
        where: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieve most relevant classical formulations matching a query."""
        collection = self.get_or_create_collection()
        query_embedding = self.embedding_service.embed_query(query)
        if hasattr(query_embedding, "tolist"):
            query_embedding = query_embedding.tolist()

        kwargs: Dict[str, Any] = {
            "query_embeddings": [query_embedding],
            "n_results": top_k,
            "include": ["documents", "metadatas", "distances"],
        }
        if where:
            kwargs["where"] = where

        results = collection.query(**kwargs)
        retrieved = []

        if results and results.get("ids") and results["ids"][0]:
            count = len(results["ids"][0])
            for i in range(count):
                dist = results["distances"][0][i] if results.get("distances") else 0.0
                sim = 1.0 - dist
                retrieved.append({
                    "id": results["ids"][0][i],
                    "document": results["documents"][0][i] if results.get("documents") else "",
                    "metadata": results["metadatas"][0][i] if results.get("metadatas") else {},
                    "similarity_score": sim,
                })

        return retrieved

