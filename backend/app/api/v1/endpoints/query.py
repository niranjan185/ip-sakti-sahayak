"""API endpoint for end-to-end controlled, inspectable legal RAG queries."""

from fastapi import APIRouter, HTTPException, status

from backend.app.core.constants import Jurisdiction
from backend.app.schemas.query import QueryRequest, QueryResponse
from backend.app.schemas.retrieval import RetrievalRequest
from backend.app.services.generation.generator import GroundedAnswerGenerator
from backend.app.services.retrieval.query_framing import QueryFramer
from backend.app.services.retrieval.retriever import LegalRetriever

router = APIRouter(tags=["Query & Guidance"])

_query_framer = None
_retriever = None
_generator = None


def get_query_framer() -> QueryFramer:
    global _query_framer
    if _query_framer is None:
        _query_framer = QueryFramer()
    return _query_framer


def get_retriever() -> LegalRetriever:
    global _retriever
    if _retriever is None:
        _retriever = LegalRetriever(query_framer=get_query_framer())
    return _retriever


def get_generator() -> GroundedAnswerGenerator:
    global _generator
    if _generator is None:
        _generator = GroundedAnswerGenerator()
    return _generator


@router.post(
    "/query",
    response_model=QueryResponse,
    summary="Controlled Legal Guidance Query",
    description=(
        "Executes the full controlled RAG pipeline: Query Framing -> Document Retrieval -> "
        "Authority-Aware Reranking -> Answer Generation -> Claim Extraction -> "
        "Claim-Evidence Alignment -> Citation Verification -> Safe Abstention Gate -> "
        "Final Grounded Answer with Disclaimers."
    ),
)
async def query_guidance(request: QueryRequest) -> QueryResponse:
    """Execute end-to-end grounded query synthesis and post-generation verification."""
    try:
        framer = get_query_framer()
        retriever = get_retriever()
        generator = get_generator()

        # Step 1: Query Framing
        framing = framer.frame_query(request.query)

        # Step 2: Retrieve & Authority Rerank
        retrieval_req = RetrievalRequest(
            query=request.query,
            jurisdiction=request.jurisdiction or Jurisdiction.INDIA,
            top_k=5,
            product_category=request.product_category,
        )
        retrieval_resp = retriever.retrieve(retrieval_req, apply_reranking=True)

        # Step 3: Generate, Verify Claims & Citations, and Check Abstention
        return generator.generate(
            query=request.query,
            jurisdiction=request.jurisdiction,
            evidence_chunks=retrieval_resp.chunks,
            framing=framing,
            product_category=request.product_category,
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Query guidance processing failed: {str(e)}",
        )
