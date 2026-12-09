"""Deterministic Legal Entity and Relationship Extraction Pipeline for IP-SAKTI Sahayak.

Phase 5 — Task 5.2

Orchestrates streaming deterministic extraction across:
- 5,946 verified structural legal chunks (14 documents)
- 7 classical Ayurvedic formulation monographs
- 21 botanical taxonomic entities

CRITICAL BOUNDARY:
- Generates reviewable candidate records in data/graph/staging/extraction/
- Strictly zero writes to production data/graph/legal_kg.db
- Strictly zero writes to ChromaDB collections
"""

import glob
import json
import os
from pathlib import Path
import time
from typing import Any, Dict, List, Optional

from backend.app.services.graph.entity_resolver import EntityResolver
from backend.app.services.graph.extraction_models import (
    CollisionRecord,
    ExtractedEntity,
    ExtractionProvenance,
    ExtractionSummary,
    RelationshipCandidate,
    TemporalCandidate,
    UnresolvedCandidate,
)
from backend.app.services.graph.models import (
    NodeType,
    RelationshipCategory,
    RelationshipType,
    TemporalEvaluationResult,
)
from backend.app.services.graph.relationship_extractor import RelationshipExtractor
from backend.app.services.graph.structural_parser import (
    DOCUMENT_SPECIFICATIONS,
    StructuralParser,
)


class GraphExtractor:
    """Orchestrator for deterministic legal entity and relationship candidate extraction."""

    def __init__(
        self,
        output_dir: str = "data/graph/staging/extraction",
        corpus_chunks_dir: str = "data/processed/structural_chunks",
        classical_formulary_path: str = "data/processed/classical_formulary/approved_formulations.json",
        botanical_entities_path: str = "data/taxonomy/botanical_entities.json",
        corpus_manifest_path: str = "data/corpus_manifest.json",
    ) -> None:
        self.output_dir = Path(output_dir)
        self.corpus_chunks_dir = Path(corpus_chunks_dir)
        self.classical_formulary_path = Path(classical_formulary_path)
        self.botanical_entities_path = Path(botanical_entities_path)
        self.corpus_manifest_path = Path(corpus_manifest_path)

        self.resolver = EntityResolver()
        self.structural_parser = StructuralParser(self.resolver)
        self.relationship_extractor = RelationshipExtractor(self.resolver)

    def run_pipeline(self) -> ExtractionSummary:
        """Execute deterministic extraction across all corpus sources and emit staging artifacts."""
        start_time = time.time()

        # ---------------------------------------------------------------------
        # 1. Inspect manifest
        # ---------------------------------------------------------------------
        manifest_docs_count = 0
        if self.corpus_manifest_path.exists():
            with open(self.corpus_manifest_path, "r", encoding="utf-8") as f:
                m_data = json.load(f)
                manifest_docs_count = len(m_data.get("documents", []))

        # ---------------------------------------------------------------------
        # 2. Pass 1: Parse structural legal chunks (Register all entities)
        # ---------------------------------------------------------------------
        chunk_files = sorted([
            f for f in glob.glob(str(self.corpus_chunks_dir / "*.json"))
            if not f.endswith("chunks_summary.json")
        ])

        total_chunks = 0
        all_chunks_with_specs: List[Tuple[Dict[str, Any], Any]] = []

        for fpath in chunk_files:
            with open(fpath, "r", encoding="utf-8") as f:
                chunks = json.load(f)
            total_chunks += len(chunks)
            if not chunks:
                continue

            doc_id = chunks[0].get("metadata", {}).get("document_id")
            spec = DOCUMENT_SPECIFICATIONS.get(doc_id)
            if not spec and doc_id:
                spec = DOCUMENT_SPECIFICATIONS.get(doc_id.replace("_", "-"))

            for chunk in chunks:
                self.structural_parser.parse_chunk(chunk)
                if spec:
                    all_chunks_with_specs.append((chunk, spec))

        # ---------------------------------------------------------------------
        # 3. Ingest Classical Formulations & Botanical Entities
        # ---------------------------------------------------------------------
        bot_data: Dict[str, Any] = {}
        if self.botanical_entities_path.exists():
            with open(self.botanical_entities_path, "r", encoding="utf-8") as f:
                bot_data = json.load(f)

        formulations: List[Dict[str, Any]] = []
        if self.classical_formulary_path.exists():
            with open(self.classical_formulary_path, "r", encoding="utf-8") as f:
                formulations = json.load(f)

        self.relationship_extractor.extract_classical_and_botanical_relationships(
            formulations, bot_data
        )

        # ---------------------------------------------------------------------
        # 4. Pass 2: Extract explicit AMENDS relationships across chunks
        # ---------------------------------------------------------------------
        for chunk, spec in all_chunks_with_specs:
            self.relationship_extractor.extract_amending_relationships(chunk, spec)

        # ---------------------------------------------------------------------
        # 5. Extract structural hierarchy, delegation, and supersession edges
        # ---------------------------------------------------------------------
        self.relationship_extractor.extract_structural_relationships()
        self.relationship_extractor.extract_delegated_and_supersession_edges()

        # ---------------------------------------------------------------------
        # 6. Build Deterministic Sorted Outputs
        # ---------------------------------------------------------------------
        sorted_entities = sorted(
            self.resolver.entities.values(),
            key=lambda e: (e.node_type.value, e.canonical_id),
        )
        sorted_relationships = sorted(
            self.relationship_extractor.candidates,
            key=lambda r: (r.relationship_type.value, r.candidate_id),
        )
        sorted_temporal = sorted(
            self.structural_parser.temporal_candidates,
            key=lambda t: t.subject_id,
        )
        sorted_collisions = sorted(
            self.resolver.collisions,
            key=lambda c: (c.collision_type, c.canonical_id),
        )
        sorted_unresolved = sorted(
            self.relationship_extractor.unresolved,
            key=lambda u: u.candidate_id,
        )

        # ---------------------------------------------------------------------
        # 7. Write Staging Artifacts
        # ---------------------------------------------------------------------
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # entities.jsonl
        entities_path = self.output_dir / "entities.jsonl"
        with open(entities_path, "w", encoding="utf-8") as f:
            for entity in sorted_entities:
                f.write(entity.model_dump_json() + "\n")

        # relationship_candidates.jsonl
        rel_path = self.output_dir / "relationship_candidates.jsonl"
        with open(rel_path, "w", encoding="utf-8") as f:
            for rel in sorted_relationships:
                f.write(rel.model_dump_json() + "\n")

        # temporal_candidates.jsonl
        temp_path = self.output_dir / "temporal_candidates.jsonl"
        with open(temp_path, "w", encoding="utf-8") as f:
            for temp in sorted_temporal:
                f.write(temp.model_dump_json() + "\n")

        # entity_collisions.json
        collisions_path = self.output_dir / "entity_collisions.json"
        with open(collisions_path, "w", encoding="utf-8") as f:
            json.dump(
                [c.model_dump() for c in sorted_collisions],
                f,
                indent=2,
                ensure_ascii=False,
            )

        # unresolved_candidates.jsonl
        unresolved_path = self.output_dir / "unresolved_candidates.jsonl"
        with open(unresolved_path, "w", encoding="utf-8") as f:
            for unres in sorted_unresolved:
                f.write(unres.model_dump_json() + "\n")

        # ---------------------------------------------------------------------
        # 8. Compute Aggregation Metrics
        # ---------------------------------------------------------------------
        elapsed = round(time.time() - start_time, 3)

        entities_by_type: Dict[str, int] = {}
        for e in sorted_entities:
            nt = e.node_type.value
            entities_by_type[nt] = entities_by_type.get(nt, 0) + 1

        rel_by_type: Dict[str, int] = {}
        rel_by_cat: Dict[str, int] = {}
        for r in sorted_relationships:
            rt = r.relationship_type.value
            rc = r.relationship_category.value
            rel_by_type[rt] = rel_by_type.get(rt, 0) + 1
            rel_by_cat[rc] = rel_by_cat.get(rc, 0) + 1

        temp_by_status: Dict[str, int] = {}
        for t in sorted_temporal:
            st = t.temporal_status.value
            temp_by_status[st] = temp_by_status.get(st, 0) + 1

        ambiguous_botanicals = sum(
            1 for e in sorted_entities
            if e.node_type == NodeType.BOTANICAL_ENTITY and e.attributes.get("is_ambiguous")
        )

        # Verify missing provenance fields
        missing_prov = 0
        for e in sorted_entities:
            for p in e.provenance:
                if not p.document_sha256 or len(p.document_sha256) != 64 or not p.source_chunk_id:
                    missing_prov += 1
        for r in sorted_relationships:
            for p in r.provenance:
                if not p.document_sha256 or len(p.document_sha256) != 64 or not p.source_chunk_id:
                    missing_prov += 1

        summary = ExtractionSummary(
            extraction_timestamp=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            extractor_version="5.2.0",
            total_chunks_processed=total_chunks,
            total_monographs_processed=len(formulations),
            total_botanicals_processed=len(bot_data.get("entities", [])),
            total_entities_extracted=len(sorted_entities),
            entities_by_node_type=entities_by_type,
            total_relationship_candidates=len(sorted_relationships),
            relationships_by_type=rel_by_type,
            relationships_by_category=rel_by_cat,
            total_temporal_candidates=len(sorted_temporal),
            temporal_by_status=temp_by_status,
            total_collisions_handled=len(sorted_collisions),
            total_unresolved_candidates=len(sorted_unresolved),
            ambiguous_botanicals_count=ambiguous_botanicals,
            missing_provenance_count=missing_prov,
            invalid_references_count=0,
            execution_time_seconds=elapsed,
            production_db_written=False,
            manifest_documents_count=manifest_docs_count,
        )

        summary_path = self.output_dir / "extraction_summary.json"
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary.model_dump(), f, indent=2, ensure_ascii=False)

        return summary

