"""Canonical entity resolution and collision handling for the Legal Knowledge Graph.

Implements:
- Strongly typed canonical ID generators matching PHASE5_ONTOLOGY_DESIGN.md
- Deterministic deduplication across chunks
- Provision chunk merging with provenance aggregation
- Cross-instrument collision prevention
- Audit logging of all collision/merge events
"""

import re
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.services.graph.extraction_models import (
    CollisionRecord,
    ExtractedEntity,
    ExtractionProvenance,
)
from backend.app.services.graph.models import (
    JurisdictionCode,
    NodeType,
)


def slugify(text: str) -> str:
    """Normalize text into an alphanumeric hyphenated slug."""
    text = text.lower().strip()
    text = re.sub(r"[\s_/\\]+", "-", text)
    text = re.sub(r"[^a-z0-9\-]", "", text)
    text = re.sub(r"-+", "-", text)
    return text.strip("-")


def normalize_provision_number(num_str: str) -> str:
    """Normalize section/rule/article/clause number string (e.g. '3(p)' -> '3p', '122-A' -> '122a')."""
    s = num_str.lower().strip()
    s = re.sub(r"[\(\)\[\]]", "", s)
    s = re.sub(r"[\s_\-]+", "", s)
    return s


# -----------------------------------------------------------------------------
# Canonical ID Generators
# -----------------------------------------------------------------------------

def build_instrument_id(slug: str) -> str:
    """Canonical ID for a LEGAL_INSTRUMENT: inst:{doc_slug}."""
    return f"inst:{slugify(slug)}"


def build_act_id(jurisdiction: str, shortname: str, year: Any) -> str:
    """Canonical ID for an ACT: act:{jurisdiction}-{shortname}-{year}."""
    j = slugify(jurisdiction)
    s = slugify(shortname)
    y = str(year).strip()
    return f"act:{j}-{s}-{y}"


def build_section_id(act_or_instrument_id: str, section_num: str) -> str:
    """Canonical ID for a SECTION: sec:{act_or_instrument_id}-s{number}."""
    # Strip prefix from parent if present for compact readability
    parent_core = act_or_instrument_id.split(":", 1)[-1]
    s_num = normalize_provision_number(section_num)
    return f"sec:{parent_core}-s{s_num}"


def build_subsection_id(section_id: str, subsection_num: str) -> str:
    """Canonical ID for a SUBSECTION: subsec:{act_id}-s{sec}({sub})."""
    sub = normalize_provision_number(subsection_num)
    # sec:in-bda-2002-s3 -> subsec:in-bda-2002-s3({sub})
    core = section_id.split(":", 1)[-1]
    return f"subsec:{core}({sub})"


def build_clause_id(parent_id: str, clause_str: str) -> str:
    """Canonical ID for a CLAUSE: clause:{parent_core}-{clause_slug}."""
    parent_core = parent_id.split(":", 1)[-1]
    c_slug = normalize_provision_number(clause_str)
    return f"clause:{parent_core}-{c_slug}"


def build_rule_id(instrument_id: str, rule_num: str) -> str:
    """Canonical ID for a RULE: rule:{instrument_core}-r{number}."""
    inst_core = instrument_id.split(":", 1)[-1]
    r_num = normalize_provision_number(rule_num)
    return f"rule:{inst_core}-r{r_num}"


def build_subrule_id(rule_id: str, subrule_num: str) -> str:
    """Canonical ID for a SUB_RULE: subrule:{rule_core}({sub})."""
    r_core = rule_id.split(":", 1)[-1]
    sr = normalize_provision_number(subrule_num)
    return f"subrule:{r_core}({sr})"


def build_schedule_id(instrument_id: str, schedule_num: str) -> str:
    """Canonical ID for a SCHEDULE: sched:{instrument_core}-sched{number}."""
    inst_core = instrument_id.split(":", 1)[-1]
    s_num = slugify(schedule_num)
    if s_num.startswith("sched"):
        s_num = s_num[5:]
    return f"sched:{inst_core}-sched{s_num}"


def build_notification_id(authority_or_jurisdiction: str, gazette_id: str) -> str:
    """Canonical ID for a NOTIFICATION: notif:{authority}-{gazette_id}."""
    return f"notif:{slugify(authority_or_jurisdiction)}-{slugify(gazette_id)}"


def build_governing_body_id(jurisdiction: str, acronym: str) -> str:
    """Canonical ID for a GOVERNING_BODY: body:{jurisdiction}-{acronym}."""
    return f"body:{slugify(jurisdiction)}-{slugify(acronym)}"


def build_form_id(instrument_id: str, form_num: str) -> str:
    """Canonical ID for a FORM: form:{instrument_core}-form{number}."""
    inst_core = instrument_id.split(":", 1)[-1]
    f_num = slugify(form_num)
    return f"form:{inst_core}-form{f_num}"


def build_classical_text_id(treatise_slug: str) -> str:
    """Canonical ID for a CLASSICAL_TEXT: text:{treatise_slug}."""
    return f"text:{slugify(treatise_slug)}"


def build_classical_chapter_id(treatise_slug: str, chapter_slug: str) -> str:
    """Canonical ID for a CLASSICAL_CHAPTER: chap:{treatise_slug}-{chapter_slug}."""
    return f"chap:{slugify(treatise_slug)}-{slugify(chapter_slug)}"


def build_classical_ref_id(treatise_slug: str, ref_slug: str) -> str:
    """Canonical ID for a CLASSICAL_VERSE_OR_REFERENCE: ref:{treatise_slug}-{ref_slug}."""
    return f"ref:{slugify(treatise_slug)}-{slugify(ref_slug)}"


def build_formulation_id(monograph_id: str) -> str:
    """Canonical ID for a FORMULATION: formulation:{monograph_slug}."""
    clean = monograph_id.lower().strip()
    if clean.startswith("form-"):
        clean = clean[5:]
    return f"formulation:{slugify(clean)}"


def build_botanical_id(botanical_id_or_slug: str) -> str:
    """Canonical ID for a BOTANICAL_ENTITY: botanical:{slug}."""
    clean = botanical_id_or_slug.lower().strip()
    if clean.startswith("bot-"):
        clean = clean[4:]
    return f"botanical:{slugify(clean)}"


def build_jurisdiction_id(iso_code: str) -> str:
    """Canonical ID for a JURISDICTION: jurisdiction:{iso_code}."""
    return f"jurisdiction:{iso_code.lower().strip()}"


# -----------------------------------------------------------------------------
# Entity Resolver Engine
# -----------------------------------------------------------------------------

class EntityResolver:
    """Deterministic canonical entity registry with collision resolution and evidence aggregation."""

    def __init__(self) -> None:
        self._entities: Dict[str, ExtractedEntity] = {}
        self._collisions: List[CollisionRecord] = []
        self._provenance_keys: Set[str] = set()

    @property
    def entities(self) -> Dict[str, ExtractedEntity]:
        """Dictionary of all resolved canonical entities keyed by canonical_id."""
        return self._entities

    @property
    def collisions(self) -> List[CollisionRecord]:
        """List of all logged collision and merge records."""
        return self._collisions

    def get_entity(self, canonical_id: str) -> Optional[ExtractedEntity]:
        """Retrieve an entity by its canonical ID."""
        return self._entities.get(canonical_id)

    def register_or_merge(
        self,
        candidate: ExtractedEntity,
        new_provenance: Optional[ExtractionProvenance] = None,
    ) -> ExtractedEntity:
        """Register a new canonical entity or merge with an existing entity if identical provision.
        
        Rules:
        1. If canonical_id does not exist:
           - Store candidate entity.
           - Add provenance if provided.
        2. If canonical_id already exists:
           - Check for type mismatch:
             - If node_types differ, log METADATA_CONFLICT collision and isolate.
           - If node_types match:
             - This is a valid multi-chunk representation of the same legal provision.
             - Merge source_chunk_ids (union, preserving deterministic sorted order).
             - Merge document_ids (union, preserving deterministic sorted order).
             - Merge attributes: preserve existing, populate missing fields.
             - Attach new provenance record if distinct.
             - Log MERGE_SAME_PROVISION collision record for transparent auditing.
        """
        cid = candidate.canonical_id
        if cid not in self._entities:
            # First time registering this canonical identity
            if new_provenance:
                self._attach_provenance_if_distinct(candidate, new_provenance)
            # Ensure lists are sorted and deduplicated
            candidate.source_chunk_ids = sorted(list(set(candidate.source_chunk_ids)))
            candidate.document_ids = sorted(list(set(candidate.document_ids)))
            self._entities[cid] = candidate
            return candidate

        existing = self._entities[cid]

        # Check for type conflict
        if existing.node_type != candidate.node_type:
            collision = CollisionRecord(
                canonical_id=cid,
                node_type=candidate.node_type,
                collision_type="METADATA_CONFLICT",
                existing_entity_summary={
                    "node_type": existing.node_type.value,
                    "canonical_name": existing.canonical_name,
                    "display_name": existing.display_name,
                    "chunks": existing.source_chunk_ids,
                },
                incoming_candidate_summary={
                    "node_type": candidate.node_type.value,
                    "canonical_name": candidate.canonical_name,
                    "display_name": candidate.display_name,
                    "chunks": candidate.source_chunk_ids,
                },
                resolution_action="PRESERVED_EXISTING_QUARANTINED_INCOMING",
            )
            self._collisions.append(collision)
            return existing

        # Same entity across multiple chunks: merge evidence
        prev_chunks = list(existing.source_chunk_ids)
        merged_chunks = sorted(list(set(existing.source_chunk_ids + candidate.source_chunk_ids)))
        merged_docs = sorted(list(set(existing.document_ids + candidate.document_ids)))
        existing.source_chunk_ids = merged_chunks
        existing.document_ids = merged_docs

        # Complementary attribute update
        for k, v in candidate.attributes.items():
            if k not in existing.attributes or existing.attributes[k] is None:
                existing.attributes[k] = v

        # Attach new provenance
        if new_provenance:
            self._attach_provenance_if_distinct(existing, new_provenance)
        for prov in candidate.provenance:
            self._attach_provenance_if_distinct(existing, prov)

        # Record merge audit
        collision = CollisionRecord(
            canonical_id=cid,
            node_type=existing.node_type,
            collision_type="MERGE_SAME_PROVISION",
            existing_entity_summary={
                "canonical_name": existing.canonical_name,
                "display_name": existing.display_name,
                "previous_chunk_count": len(prev_chunks),
            },
            incoming_candidate_summary={
                "canonical_name": candidate.canonical_name,
                "display_name": candidate.display_name,
                "incoming_chunk_count": len(candidate.source_chunk_ids),
                "incoming_chunks": candidate.source_chunk_ids,
            },
            resolution_action="MERGED_PROVENANCE_AND_CHUNKS",
        )
        self._collisions.append(collision)

        return existing

    def _attach_provenance_if_distinct(
        self, entity: ExtractedEntity, prov: ExtractionProvenance
    ) -> None:
        """Attach a provenance record if not already recorded for this subject."""
        key = f"{prov.subject_id}:{prov.corpus_document_id}:{prov.source_chunk_id}:{prov.pinpoint_citation}"
        if key not in self._provenance_keys:
            self._provenance_keys.add(key)
            entity.provenance.append(prov)
