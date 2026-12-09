"""API endpoint for end-to-end controlled, inspectable legal RAG queries."""

import copy
import hmac
import logging
import time
from typing import Optional
import uuid
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, status

from backend.app.api.deps import get_current_principal
from backend.app.core.config import get_settings

from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.schemas.auth import AuthenticatedPrincipal
from backend.app.schemas.query import QueryRequest, QueryResponse
from backend.app.schemas.retrieval import RetrievalRequest
from backend.app.services.generation.generator import GroundedAnswerGenerator
from backend.app.services.hybrid.production_integration import get_hybrid_production_service
from backend.app.services.hybrid.shadow_service import get_hybrid_shadow_service
from backend.app.services.retrieval.query_framing import QueryFramer
from backend.app.services.retrieval.retriever import LegalRetriever

logger = logging.getLogger(__name__)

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
        "Final Grounded Answer with Disclaimers. "
        "When enabled, independently executes Shadow-Mode Hybrid Graph-RAG for observability and comparison."
    ),
)
async def query_guidance(
    request: QueryRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    x_request_id: Optional[str] = Header(default=None, alias="X-Request-ID"),
    x_canary_auth_token: Optional[str] = Header(default=None, alias="X-Canary-Auth-Token"),
) -> QueryResponse:
    """Execute end-to-end grounded query synthesis and post-generation verification."""
    try:
        framer = get_query_framer()
        retriever = get_retriever()
        generator = get_generator()

        # Derive client request identity for tracing / observability
        raw_client_id = request.request_id or x_request_id
        client_request_id = str(raw_client_id).strip() if (raw_client_id and str(raw_client_id).strip()) else None

        # Determine trusted routing identity for canary cohort assignment:
        # Public client-supplied IDs are NEVER trusted for cohort bucketing.
        # Only authenticated internal QA callers (verified via X-Canary-Auth-Token)
        # may supply their deterministic routing ID.
        settings = get_settings()
        configured_token = getattr(settings, "HYBRID_CANARY_AUTH_TOKEN", None)
        is_internal_auth = False
        if configured_token and x_canary_auth_token:
            is_internal_auth = hmac.compare_digest(str(x_canary_auth_token), str(configured_token))

        if is_internal_auth and client_request_id:
            # Authenticated internal QA request: accept caller-specified identity for deterministic testing
            trusted_routing_id = client_request_id
        else:
            # Public / unauthenticated request: generate trusted, unforgeable server identity
            trusted_routing_id = f"srv-{uuid.uuid4().hex}"

        # Step 0: Jurisdictional Gate - Require explicit selection if omitted
        if request.jurisdiction is None:
            return generator.generate(
                query=request.query,
                jurisdiction=None,
                evidence_chunks=[],
                framing=None,
                product_category=request.product_category,
            )

        # Step 1: Query Framing
        framing = framer.frame_query(request.query)

        # Step 2: Retrieve & Authority Rerank strictly honoring jurisdiction boundaries
        v_start = time.time()
        q_lang_str = (
            request.query_language.value
            if hasattr(request.query_language, "value")
            else (str(request.query_language) if request.query_language else None)
        )
        retrieval_req = RetrievalRequest(
            query=request.query,
            jurisdiction=request.jurisdiction,
            top_k=5,
            product_category=request.product_category,
            query_language=q_lang_str,
        )
        retrieval_resp = retriever.retrieve(retrieval_req, apply_reranking=True)
        v_latency = (time.time() - v_start) * 1000

        # Step 2.5: Production Hybrid Canary Evidence Integration (Task 5.9 & 5.9.1)
        # Vector retrieval chunks remain authoritative fallback baseline.
        admitted_evidence = retrieval_resp.chunks
        active_retrieval_mode = "VECTOR_ONLY"
        try:
            prod_hybrid_svc = get_hybrid_production_service()
            if prod_hybrid_svc.is_enabled():
                # Provide defensive copy to guarantee baseline cannot be modified
                v_chunks_copy = [copy.deepcopy(c) for c in retrieval_resp.chunks] if retrieval_resp.chunks else []
                hybrid_evidence, ret_mode, fallback_reason = prod_hybrid_svc.integrate_evidence(
                    query=request.query,
                    jurisdiction=request.jurisdiction,
                    vector_chunks=v_chunks_copy,
                    product_category=request.product_category,
                    as_of_date=None,
                    request_id=trusted_routing_id,
                    auth_token=x_canary_auth_token,
                    is_internal_authorized=is_internal_auth,
                    vector_latency_ms=v_latency,
                    top_k=5,
                )
                admitted_evidence = hybrid_evidence
                active_retrieval_mode = ret_mode
        except Exception as prod_hybrid_exc:
            logger.error(
                f"Production hybrid evidence integration failed; falling back to vector-only: {prod_hybrid_exc}",
                exc_info=True,
            )
            admitted_evidence = retrieval_resp.chunks
            active_retrieval_mode = "VECTOR_ONLY_FALLBACK"

        # Step 3: Generate, Verify Claims & Citations, and Check Abstention
        proj_data = getattr(retrieval_resp, "bilingual_projection", None)
        production_response = generator.generate(
            query=request.query,
            jurisdiction=request.jurisdiction,
            evidence_chunks=admitted_evidence,
            framing=framing,
            product_category=request.product_category,
            response_language=request.response_language,
            query_language=request.query_language,
            bilingual_projection=proj_data,
        )
        production_response.retrieval_mode = active_retrieval_mode

        # Enrich multilingual context with projection metadata if available
        if proj_data:
            anchors_raw = proj_data.get("anchors", [])
            anchor_list = [a.get("anchor_text") for a in anchors_raw if isinstance(a, dict)] if isinstance(anchors_raw, list) else []
            base_ml_ctx = production_response.multilingual_context or {}
            base_ml_ctx.update({
                "detected_language": proj_data.get("source_language"),
                "projected_query": proj_data.get("projected_query"),
                "anchors": anchor_list,
                "has_projection": proj_data.get("has_projection", False),
                "warnings": proj_data.get("warnings", []),
            })
            production_response.multilingual_context = base_ml_ctx

        # Step 4: Shadow-Mode Hybrid Graph-RAG (strictly isolated, non-blocking)
        try:
            shadow_service = get_hybrid_shadow_service()
            if shadow_service.is_enabled():
                # Provide an immutable copy to guarantee production evidence cannot be mutated
                v_chunks_copy = list(retrieval_resp.chunks) if retrieval_resp.chunks else []
                shadow_service.schedule_or_execute(
                    query=request.query,
                    jurisdiction=request.jurisdiction,
                    product_category=request.product_category,
                    as_of_date=None,
                    vector_chunks=v_chunks_copy,
                    vector_latency_ms=v_latency,
                    top_k=5,
                    background_tasks=background_tasks,
                )
        except Exception as shadow_exc:
            # Absolute firewall: Shadow exceptions MUST NEVER reach production answer generation
            logger.error(f"Shadow-mode execution dispatch failed safely: {shadow_exc}", exc_info=True)

        return production_response
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Query guidance processing failed: {str(e)}",
        )
