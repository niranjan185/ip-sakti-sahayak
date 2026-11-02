"""API endpoints for legal chunk retrieval, corpus indexing, and index status."""

from fastapi import APIRouter, HTTPException, Query, status

from backend.app.core.config import get_settings
from backend.app.core.constants import Jurisdiction
from backend.app.schemas.retrieval import (
    CollectionStatusResponse,
    IndexingRequest,
    IndexingResponse,
    RetrievalRequest,
    RetrievalResponse,
)
from backend.app.services.retrieval.embeddings import EmbeddingService
from backend.app.services.retrieval.indexer import CorpusIndexer
from backend.app.services.retrieval.retriever import LegalRetriever
from backend.app.services.retrieval.vector_store import VectorStoreService

router = APIRouter(prefix="/retrieval", tags=["Retrieval & Vector Store"])

# Shared singleton instances
_embedding_service = None
_vector_store = None
_retriever = None
_indexer = None


def get_embedding_service() -> EmbeddingService:
    global _embedding_service
    if _embedding_service is None:
        _embedding_service = EmbeddingService()
    return _embedding_service


def get_vector_store() -> VectorStoreService:
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStoreService()
    return _vector_store


def get_retriever() -> LegalRetriever:
    global _retriever
    if _retriever is None:
        _retriever = LegalRetriever(
            embedding_service=get_embedding_service(),
            vector_store=get_vector_store(),
        )
    return _retriever


def get_indexer() -> CorpusIndexer:
    global _indexer
    if _indexer is None:
        _indexer = CorpusIndexer(
            embedding_service=get_embedding_service(),
            vector_store=get_vector_store(),
        )
    return _indexer


@router.post(
    "/query",
    response_model=RetrievalResponse,
    summary="Semantic Legal Chunk Retrieval",
    description=(
        "Retrieves the top-k most relevant statutory or regulatory chunks strictly "
        "partitioned by the specified jurisdiction (e.g. INDIA). Preserves 16-field metadata "
        "envelope, parent hierarchical context, and page numbers without LLM generation."
    ),
)
async def query_retrieval(request: RetrievalRequest) -> RetrievalResponse:
    """Execute semantic search over indexed legal corpus."""
    try:
        retriever = get_retriever()
        return retriever.retrieve(request)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Retrieval query execution failed: {str(e)}",
        )


@router.post(
    "/index",
    response_model=IndexingResponse,
    summary="Index Structural Legal Chunks",
    description=(
        "Controlled administrative endpoint to trigger or update batch embedding and vector "
        "indexing of processed structural legal chunks into persistent ChromaDB storage."
    ),
)
async def run_indexing(request: IndexingRequest = IndexingRequest()) -> IndexingResponse:
    """Run batch embedding and vector indexing over the structural chunks corpus."""
    try:
        indexer = get_indexer()
        return indexer.index_corpus(
            batch_size=request.batch_size,
            force_reindex=request.force_reindex,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Corpus indexing failed: {str(e)}",
        )


@router.get(
    "/status",
    response_model=CollectionStatusResponse,
    summary="Vector Index Status",
    description="Returns current collection metadata, chunk count, and persistence path.",
)
async def get_index_status() -> CollectionStatusResponse:
    """Return operational status and chunk count of the persistent ChromaDB collection."""
    settings = get_settings()
    vector_store = get_vector_store()
    return CollectionStatusResponse(
        collection_name=vector_store.collection_name,
        total_chunks=vector_store.count(),
        persist_directory=str(vector_store.persist_directory),
        embedding_model=settings.EMBEDDING_MODEL_NAME,
    )
