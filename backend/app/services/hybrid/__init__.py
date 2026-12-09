"""Hybrid Graph-RAG Retrieval and Entity Linking Package for IP-SAKTI Sahayak.

Integrates dense vector retrieval (ChromaDB) with structured legal relationships (SQLite Property Knowledge Graph)
while preserving exact provenance, temporal validity tri-state evaluation, and jurisdictional firewalls.
"""

from backend.app.services.hybrid.entity_linker import EntityLinker
from backend.app.services.hybrid.exceptions import (
    AmbiguousEntityError,
    EntityLinkingError,
    GraphRetrievalError,
    GraphUnavailableError,
    HybridRetrievalError,
    JurisdictionViolationError,
    MissingProvenanceError,
    TraversalDepthExceededError,
)
from backend.app.services.hybrid.graph_retriever import GraphRetriever
from backend.app.services.hybrid.hybrid_retriever import HybridRetriever
from backend.app.services.hybrid.models import (
    AmbiguityType,
    AnalyzedQuery,
    EntityLinkingResult,
    GraphRetrievedRelationship,
    HybridCandidate,
    HybridRetrievalRequest,
    HybridRetrievalResponse,
    LinkedEntity,
    MatchingMethod,
    QueryIntent,
    ResolutionStatus,
    RetrievalOrigin,
)
from backend.app.services.hybrid.query_analyzer import QueryAnalyzer
from backend.app.services.hybrid.ranking import HybridRanker
from backend.app.services.hybrid.shadow_service import (
    HybridShadowService,
    ShadowRetrievalDiagnostics,
    get_hybrid_shadow_service,
)
from backend.app.services.hybrid.production_integration import (
    CanaryRouter,
    CanaryRoutingDecision,
    ProductionHybridDiagnostics,
    ProductionIntegrationService,
    get_hybrid_production_service,
)

__all__ = [
    # Core Services
    "HybridRetriever",
    "EntityLinker",
    "QueryAnalyzer",
    "GraphRetriever",
    "HybridRanker",
    "HybridShadowService",
    "get_hybrid_shadow_service",
    "ProductionIntegrationService",
    "CanaryRouter",
    "get_hybrid_production_service",
    # Models & Enums
    "HybridCandidate",
    "HybridRetrievalRequest",
    "HybridRetrievalResponse",
    "ShadowRetrievalDiagnostics",
    "CanaryRoutingDecision",
    "ProductionHybridDiagnostics",
    "LinkedEntity",
    "EntityLinkingResult",
    "AnalyzedQuery",
    "GraphRetrievedRelationship",
    "ResolutionStatus",
    "MatchingMethod",
    "AmbiguityType",
    "QueryIntent",
    "RetrievalOrigin",
    # Exceptions
    "HybridRetrievalError",
    "EntityLinkingError",
    "AmbiguousEntityError",
    "GraphRetrievalError",
    "TraversalDepthExceededError",
    "JurisdictionViolationError",
    "MissingProvenanceError",
    "GraphUnavailableError",
]

