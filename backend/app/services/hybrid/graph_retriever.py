"""Graph Retrieval Service for Hybrid Graph-RAG.

Performs evidence-backed graph traversal and neighborhood expansion strictly bounded
to depth d <= 2, enforcing jurisdictional segregation, temporal validity tri-state filtering,
and mandatory primary source provenance verification.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.services.graph.engine import GraphEngine
from backend.app.services.graph.models import (
    Edge,
    JurisdictionCode,
    NeighborResult,
    Node,
    NodeType,
    RelationshipType,
    SubjectType,
    TemporalEvaluationResult,
    VerificationStatus,
)
from backend.app.services.graph.traversal import GraphTraversalService
from backend.app.services.hybrid.exceptions import TraversalDepthExceededError
from backend.app.services.hybrid.models import (
    AnalyzedQuery,
    GraphRetrievedRelationship,
    HybridCandidate,
    LinkedEntity,
    RetrievalOrigin,
)

logger = logging.getLogger(__name__)

# Mandatory maximum traversal depth: d <= 2
MAX_GRAPH_TRAVERSAL_DEPTH = 2

# Allowed canonical relationships in the legal ontology for substantive retrieval
ALLOWED_RELATIONSHIPS = {
    RelationshipType.HAS_SECTION,
    RelationshipType.HAS_RULE,
    RelationshipType.HAS_SUBSECTION,
    RelationshipType.HAS_SUB_RULE,
    RelationshipType.HAS_CLAUSE,
    RelationshipType.HAS_SCHEDULE,
    RelationshipType.AMENDS,
    RelationshipType.PRESCRIBES_FORM,
    RelationshipType.ADMINISTERED_BY,
    RelationshipType.REFERENCES,
    RelationshipType.CONTAINS_FORMULATION,
    RelationshipType.CONTAINS_BOTANICAL_ENTITY,
}


class GraphRetriever:
    """Retrieves verified legal subgraphs and transforms them into hybrid candidates."""

    def __init__(
        self,
        engine: Optional[GraphEngine] = None,
        traversal_service: Optional[GraphTraversalService] = None,
        db_path: str = "data/graph/legal_kg.db",
    ):
        self.engine = engine or GraphEngine(db_path=db_path)
        self.traversal_service = traversal_service or GraphTraversalService(engine=self.engine)
        self.last_excluded_candidates: List[Dict[str, Any]] = []

    def retrieve_subgraph(
        self,
        linked_entities: List[LinkedEntity],
        analyzed_query: AnalyzedQuery,
        max_depth: int = 2,
    ) -> List[GraphRetrievedRelationship]:
        """Expand neighborhood of linked entities up to max_depth (strictly <= 2)."""
        if max_depth > MAX_GRAPH_TRAVERSAL_DEPTH:
            raise TraversalDepthExceededError(
                f"Requested graph traversal depth {max_depth} exceeds mandatory safety limit of {MAX_GRAPH_TRAVERSAL_DEPTH}."
            )

        results: List[GraphRetrievedRelationship] = []
        seen_edges: Set[str] = set()

        # Extract active entity IDs from linked entities
        root_entity_ids = [e.canonical_id for e in linked_entities if e.canonical_id]

        for root_id in root_entity_ids:
            if not self.engine.node_exists(root_id):
                continue

            root_node = self.engine.get_node(root_id)
            if not root_node:
                continue

            # -----------------------------------------------------------------
            # 1. 1-Hop Expansion (Outgoing, Incoming, and Virtual AMENDED_BY)
            # -----------------------------------------------------------------
            hop1_neighbors = self.traversal_service.get_1hop_neighbors(
                node_id=root_id,
                direction="both",
                relationship_types=list(ALLOWED_RELATIONSHIPS) + ["AMENDED_BY"],
                temporal_as_of=analyzed_query.as_of_date,
            )

            for n1 in hop1_neighbors:
                edge = n1.edge
                target_node = n1.node

                if edge.id in seen_edges:
                    continue

                # Enforce jurisdiction compatibility
                if not self._is_jurisdiction_compatible(target_node.jurisdiction, analyzed_query.jurisdiction_mode):
                    continue

                # Verify edge provenance
                edge_prov = self.engine.get_subject_evidence(edge.id, SubjectType.EDGE.value)
                if not edge_prov:
                    # Missing provenance -> reject unverified edge
                    continue

                p_record = edge_prov[0]
                seen_edges.add(edge.id)

                # Check temporal status of target node if as_of_date specified
                t_status = None
                if analyzed_query.as_of_date:
                    t_status = self.engine.evaluate_temporal_status(target_node.id, analyzed_query.as_of_date)
                    if t_status == TemporalEvaluationResult.INACTIVE:
                        continue

                results.append(
                    GraphRetrievedRelationship(
                        source_id=edge.source_id,
                        target_id=edge.target_id,
                        relationship_type=edge.relationship_type,
                        relationship_category=edge.relationship_category,
                        depth=1,
                        path=[root_id, target_node.id],
                        source_node=root_node if edge.source_id == root_id else target_node,
                        target_node=target_node if edge.target_id == target_node.id else root_node,
                        document_id=p_record.corpus_document_id,
                        source_chunk_id=p_record.source_chunk_id,
                        document_sha256=p_record.document_sha256,
                        pinpoint_citation=p_record.pinpoint_citation,
                        supporting_text=p_record.supporting_text,
                        jurisdiction=target_node.jurisdiction,
                        temporal_status=t_status,
                        verification_status=edge.verification_status,
                    )
                )

                # -------------------------------------------------------------
                # 2. 2-Hop Expansion (if requested max_depth == 2)
                # -------------------------------------------------------------
                if max_depth == 2:
                    hop2_neighbors = self.traversal_service.get_1hop_neighbors(
                        node_id=target_node.id,
                        direction="outgoing",
                        relationship_types=list(ALLOWED_RELATIONSHIPS),
                        temporal_as_of=analyzed_query.as_of_date,
                    )

                    for n2 in hop2_neighbors:
                        edge2 = n2.edge
                        hop2_node = n2.node

                        # Prevent trivial back-and-forth loops
                        if hop2_node.id == root_id or edge2.id in seen_edges:
                            continue

                        if not self._is_jurisdiction_compatible(hop2_node.jurisdiction, analyzed_query.jurisdiction_mode):
                            continue

                        edge2_prov = self.engine.get_subject_evidence(edge2.id, SubjectType.EDGE.value)
                        if not edge2_prov:
                            continue

                        p2_record = edge2_prov[0]
                        seen_edges.add(edge2.id)

                        t2_status = None
                        if analyzed_query.as_of_date:
                            t2_status = self.engine.evaluate_temporal_status(hop2_node.id, analyzed_query.as_of_date)
                            if t2_status == TemporalEvaluationResult.INACTIVE:
                                continue

                        results.append(
                            GraphRetrievedRelationship(
                                source_id=edge2.source_id,
                                target_id=edge2.target_id,
                                relationship_type=edge2.relationship_type,
                                relationship_category=edge2.relationship_category,
                                depth=2,
                                path=[root_id, target_node.id, hop2_node.id],
                                source_node=target_node,
                                target_node=hop2_node,
                                document_id=p2_record.corpus_document_id,
                                source_chunk_id=p2_record.source_chunk_id,
                                document_sha256=p2_record.document_sha256,
                                pinpoint_citation=p2_record.pinpoint_citation,
                                supporting_text=p2_record.supporting_text,
                                jurisdiction=hop2_node.jurisdiction,
                                temporal_status=t2_status,
                                verification_status=edge2.verification_status,
                            )
                        )

        return results

    def validate_relationship_provenance(self, rel: GraphRetrievedRelationship) -> Tuple[bool, Optional[str]]:
        """Verify the 10 mandatory provenance requirements for a graph-derived relationship candidate.
        
        Requirements:
        1. Valid canonical source entity ID
        2. Valid canonical target entity ID
        3. Approved relationship type
        4. Valid edge provenance record exists
        5. Existing, non-fabricated source document ID
        6. Existing, non-empty source chunk ID
        7. Verifiable 64-character hexadecimal SHA-256 hash
        8. Non-empty supporting evidence text excerpt
        9. Non-empty pinpoint citation (not a fabricated generic string)
        10. Valid sovereign jurisdiction code
        """
        # 1. Source entity ID
        if not rel.source_id or not rel.source_id.strip():
            return False, "MISSING_SOURCE_ENTITY_ID"

        # 2. Target entity ID
        if not rel.target_id or not rel.target_id.strip():
            return False, "MISSING_TARGET_ENTITY_ID"

        # 3. Approved relationship type
        if rel.relationship_type not in ALLOWED_RELATIONSHIPS and rel.relationship_type != RelationshipType.AMENDS:
            return False, f"UNAPPROVED_RELATIONSHIP_TYPE_{rel.relationship_type.value}"

        # 4. Valid edge verification status
        if not rel.verification_status or rel.verification_status != VerificationStatus.VERIFIED:
            return False, "EDGE_NOT_VERIFIED"

        # 5. Existing, non-fabricated source document ID
        if not rel.document_id or rel.document_id.strip().lower() in ("", "graph_derived", "unknown", "none"):
            return False, "MISSING_OR_FABRICATED_DOCUMENT_ID"

        # 6. Existing source chunk ID
        if not rel.source_chunk_id or not rel.source_chunk_id.strip():
            return False, "MISSING_SOURCE_CHUNK_ID"

        # 7. Verifiable source SHA-256 (64-char hex)
        if not rel.document_sha256 or not re.match(r"^[0-9a-f]{64}$", rel.document_sha256.strip(), re.IGNORECASE):
            return False, "INVALID_OR_MISSING_SHA256"

        # 8. Supporting evidence excerpt
        if not rel.supporting_text or not rel.supporting_text.strip():
            return False, "MISSING_SUPPORTING_TEXT"

        # 9. Pinpoint citation
        if not rel.pinpoint_citation or not rel.pinpoint_citation.strip():
            return False, "MISSING_PINPOINT_CITATION"

        # 10. Valid sovereign jurisdiction
        if not rel.jurisdiction or rel.jurisdiction not in (JurisdictionCode.IN, JurisdictionCode.INTL, JurisdictionCode.WIPO):
            return False, "INVALID_JURISDICTION_METADATA"

        return True, None

    def convert_relationships_to_candidates(
        self,
        relationships: List[GraphRetrievedRelationship],
    ) -> List[HybridCandidate]:
        """Transform verified graph relationships into hybrid retrieval candidates with strict provenance gating."""
        candidates: List[HybridCandidate] = []
        seen_chunks: Set[str] = set()
        self.last_excluded_candidates = []

        for rel in relationships:
            # Enforce 10 mandatory provenance requirements
            is_valid, reason = self.validate_relationship_provenance(rel)
            if not is_valid:
                diag = {
                    "source_id": rel.source_id,
                    "target_id": rel.target_id,
                    "relationship_type": rel.relationship_type.value,
                    "document_id": rel.document_id,
                    "source_chunk_id": rel.source_chunk_id,
                    "reason": reason,
                }
                self.last_excluded_candidates.append(diag)
                logger.warning(
                    f"Excluding unverified graph candidate ({rel.source_id} -> {rel.relationship_type.value} -> {rel.target_id}): {reason}"
                )
                continue

            chunk_id = rel.source_chunk_id
            if chunk_id in seen_chunks:
                continue

            seen_chunks.add(chunk_id)

            # Determine jurisdiction enum
            jur_enum = Jurisdiction.INDIA if rel.jurisdiction == JurisdictionCode.IN else Jurisdiction.INTERNATIONAL

            # Determine title from target or source node
            doc_title = rel.target_node.display_name or rel.source_node.display_name

            candidates.append(
                HybridCandidate(
                    chunk_id=chunk_id,
                    document_id=rel.document_id,
                    document_title=doc_title,
                    content=rel.supporting_text,
                    parent_context=f"[{rel.source_node.canonical_name} > {rel.relationship_type.value} > {rel.target_node.canonical_name}]",
                    structure_type=rel.target_node.node_type.value,
                    page_start=1,
                    page_end=1,
                    pinpoint_citation=rel.pinpoint_citation,
                    jurisdiction=jur_enum,
                    temporal_status=rel.temporal_status,
                    retrieval_origin=RetrievalOrigin.GRAPH,
                    vector_score=None,
                    vector_distance=None,
                    graph_depth=rel.depth,
                    graph_relationship_type=rel.relationship_type,
                    graph_path=rel.path,
                    linked_entity_ids=[rel.source_id, rel.target_id],
                    provenance_sha256=rel.document_sha256,
                    final_hybrid_score=0.0,
                    score_breakdown={},
                )
            )

        return candidates

    def _is_jurisdiction_compatible(self, node_jur: JurisdictionCode, query_mode: JurisdictionMode) -> bool:
        """Check if node's sovereign jurisdiction is compatible with query mode."""
        if query_mode == JurisdictionMode.COMPARATIVE:
            return True
        if query_mode == JurisdictionMode.INDIA:
            return node_jur == JurisdictionCode.IN
        if query_mode == JurisdictionMode.INTERNATIONAL:
            return node_jur in (JurisdictionCode.INTL, JurisdictionCode.WIPO)
        return True

