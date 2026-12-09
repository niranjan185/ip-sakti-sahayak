"""IP-SAKTI Sahayak Legal Knowledge Graph Package.

Provides persistent, ACID-compliant graph storage and query capabilities
grounded in primary legal documents, subordinate rules, and classical pharmacopoeial literature.
"""

from backend.app.services.graph.engine import GraphEngine
from backend.app.services.graph.exceptions import (
    CycleDetectedError,
    DuplicateEdgeError,
    DuplicateNodeError,
    EdgeNotFoundError,
    GraphError,
    InvalidAttributesError,
    InvalidDateError,
    InvalidDateRangeError,
    InvalidNodeTypeError,
    InvalidRelationshipCategoryError,
    InvalidRelationshipDirectionError,
    InvalidRelationshipTypeError,
    NodeNotFoundError,
    ProvenanceError,
    SelfLoopError,
    TransactionError,
    UnverifiedRelationshipMissingProvenanceError,
)
from backend.app.services.graph.models import (
    ConfidenceTier,
    Edge,
    EdgeCreate,
    EdgeUpdate,
    ExtractionMethod,
    JurisdictionCode,
    NeighborResult,
    Node,
    NodeCreate,
    NodeType,
    NodeUpdate,
    PathStep,
    Provenance,
    ProvenanceCreate,
    RelationshipCategory,
    RelationshipType,
    SubjectType,
    TemporalEvaluationOutcome,
    TemporalEvaluationResult,
    TemporalStatus,
    TemporalValidity,
    TemporalValidityCreate,
    TraversalDirection,
    TraversalResult,
    VerificationStatus,
)
from backend.app.services.graph.extraction_models import (
    CollisionRecord,
    ExtractedEntity,
    ExtractionProvenance,
    ExtractionSummary,
    RelationshipCandidate,
    TemporalCandidate,
    UnresolvedCandidate,
)
from backend.app.services.graph.entity_resolver import EntityResolver
from backend.app.services.graph.structural_parser import StructuralParser
from backend.app.services.graph.relationship_extractor import RelationshipExtractor
from backend.app.services.graph.extractor import GraphExtractor
from backend.app.services.graph.governance import (
    GovernanceDecision,
    GovernanceManifest,
    GraphGovernanceService,
)
from backend.app.services.graph.populator import (
    GraphPopulator,
    PopulationReport,
)
from backend.app.services.graph.traversal import (
    GraphTraversalService,
    ProvenancePath,
    ProvenanceStep,
    ScenarioDemonstrationResult,
)

__all__ = [
    "GraphEngine",
    # Models
    "Node",
    "NodeCreate",
    "NodeUpdate",
    "Edge",
    "EdgeCreate",
    "EdgeUpdate",
    "Provenance",
    "ProvenanceCreate",
    "TemporalValidity",
    "TemporalValidityCreate",
    "NeighborResult",
    "PathStep",
    "TraversalResult",
    # Enums
    "NodeType",
    "RelationshipType",
    "RelationshipCategory",
    "VerificationStatus",
    "TemporalStatus",
    "ConfidenceTier",
    "SubjectType",
    "ExtractionMethod",
    "JurisdictionCode",
    "TraversalDirection",
    # Exceptions
    "GraphError",
    "NodeNotFoundError",
    "DuplicateNodeError",
    "InvalidNodeTypeError",
    "EdgeNotFoundError",
    "DuplicateEdgeError",
    "InvalidRelationshipTypeError",
    "InvalidRelationshipCategoryError",
    "InvalidRelationshipDirectionError",
    "SelfLoopError",
    "CycleDetectedError",
    "InvalidDateError",
    "InvalidDateRangeError",
    "InvalidAttributesError",
    "ProvenanceError",
    "UnverifiedRelationshipMissingProvenanceError",
    "TransactionError",
    # Task 5.2 Extraction Pipeline
    "GraphExtractor",
    "EntityResolver",
    "StructuralParser",
    "RelationshipExtractor",
    "ExtractedEntity",
    "RelationshipCandidate",
    "TemporalCandidate",
    "CollisionRecord",
    "UnresolvedCandidate",
    "ExtractionSummary",
    "ExtractionProvenance",
    # Task 5.3 Governance, Population & Traversal Layer
    "GraphGovernanceService",
    "GovernanceDecision",
    "GovernanceManifest",
    "GraphPopulator",
    "PopulationReport",
    "GraphTraversalService",
    "ProvenanceStep",
    "ProvenancePath",
    "ScenarioDemonstrationResult",
]

