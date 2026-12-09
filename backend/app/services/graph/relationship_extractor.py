"""Deterministic relationship candidate extractor for the Legal Knowledge Graph.

Extracts candidate directed edges:
- Structural: HAS_SECTION, HAS_SUBSECTION, HAS_CLAUSE, HAS_RULE, HAS_SUB_RULE, HAS_SCHEDULE, PRESCRIBES_FORM, APPLIES_IN_JURISDICTION
- Administrative: ADMINISTERED_BY, ISSUED_BY
- Statutory Modification: AMENDS, SUPERSEDES, IMPLEMENTED_BY
- Classical & Pharmacopoeial: BELONGS_TO_TEXT, CONTAINS_FORMULATION, CONTAINS_BOTANICAL_ENTITY, GOVERNED_BY, REFERENCES
"""

import re
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.services.graph.entity_resolver import (
    EntityResolver,
    build_act_id,
    build_botanical_id,
    build_classical_chapter_id,
    build_classical_text_id,
    build_form_id,
    build_formulation_id,
    build_jurisdiction_id,
    build_rule_id,
    build_section_id,
    slugify,
)
from backend.app.services.graph.extraction_models import (
    ExtractedEntity,
    ExtractionProvenance,
    RelationshipCandidate,
    UnresolvedCandidate,
)
from backend.app.services.graph.models import (
    DEFAULT_RELATIONSHIP_CATEGORIES,
    RELATIONSHIP_DOMAIN_RANGE,
    ConfidenceTier,
    ExtractionMethod,
    JurisdictionCode,
    NodeType,
    RelationshipCategory,
    RelationshipType,
    SubjectType,
    VerificationStatus,
)


class RelationshipExtractor:
    """Deterministic extractor for candidate graph relationships grounded in source evidence."""

    def __init__(self, resolver: EntityResolver) -> None:
        self.resolver = resolver
        self.candidates: List[RelationshipCandidate] = []
        self.unresolved: List[UnresolvedCandidate] = []
        self._candidate_keys: Set[str] = set()

    def add_candidate(
        self,
        source_id: str,
        target_id: str,
        relationship_type: RelationshipType,
        pinpoint_citation: str,
        supporting_text: str,
        corpus_document_id: str,
        document_sha256: str,
        source_chunk_id: str,
        source_page_start: Optional[int] = None,
        source_page_end: Optional[int] = None,
        category: Optional[RelationshipCategory] = None,
        confidence_tier: ConfidenceTier = ConfidenceTier.STATUTORY_CERTAINTY,
        confidence_score: float = 1.0,
        notes: Optional[str] = None,
    ) -> Optional[RelationshipCandidate]:
        """Validate and add a candidate relationship edge.
        
        Guards:
        1. Both source and target entities must exist in the resolver registry.
        2. Domain (source node_type) and Range (target node_type) must conform to ontology.
        3. Forbidden pseudo-relationships (AMENDED_BY, EFFECTIVE_FROM) are rejected.
        4. Unique deterministic candidate ID prevents duplicate edges.
        """
        # Guard against forbidden types
        if relationship_type.value in ("AMENDED_BY", "EFFECTIVE_FROM"):
            return None

        # Check source and target existence
        src_entity = self.resolver.get_entity(source_id)
        tgt_entity = self.resolver.get_entity(target_id)

        if not src_entity or not tgt_entity:
            unres_id = f"unres:{slugify(source_id)}-{slugify(relationship_type.value)}-{slugify(target_id)}"
            missing = []
            if not src_entity:
                missing.append(f"source '{source_id}'")
            if not tgt_entity:
                missing.append(f"target '{target_id}'")
            self.unresolved.append(
                UnresolvedCandidate(
                    candidate_id=unres_id,
                    candidate_type="TARGET_NOT_FOUND",
                    source_id=source_id,
                    target_mention=target_id,
                    source_chunk_id=source_chunk_id,
                    failure_reason=f"Missing registered entity for {', '.join(missing)}",
                    raw_text=supporting_text[:200],
                )
            )
            return None

        # Validate Domain and Range
        domain_range = RELATIONSHIP_DOMAIN_RANGE.get(relationship_type)
        if domain_range:
            allowed_sources = domain_range.get("sources", set())
            allowed_targets = domain_range.get("targets", set())
            if src_entity.node_type not in allowed_sources or tgt_entity.node_type not in allowed_targets:
                unres_id = f"unres:domain-range-{slugify(source_id)}-{slugify(relationship_type.value)}-{slugify(target_id)}"
                self.unresolved.append(
                    UnresolvedCandidate(
                        candidate_id=unres_id,
                        candidate_type="DOMAIN_RANGE_MISMATCH",
                        source_id=source_id,
                        target_mention=target_id,
                        source_chunk_id=source_chunk_id,
                        failure_reason=(
                            f"Relationship {relationship_type.value} requires source in {sorted([s.value for s in allowed_sources])} "
                            f"(got {src_entity.node_type.value}) and target in {sorted([t.value for t in allowed_targets])} "
                            f"(got {tgt_entity.node_type.value})"
                        ),
                        raw_text=supporting_text[:200],
                    )
                )
                return None

        # Build stable deterministic candidate ID
        rel_slug = slugify(relationship_type.value)
        cand_id = f"cand:{slugify(source_id)}-{rel_slug}-{slugify(target_id)}"

        if cand_id in self._candidate_keys:
            # Candidate already extracted, avoid duplicate candidate rows
            return None

        self._candidate_keys.add(cand_id)

        cat = category or DEFAULT_RELATIONSHIP_CATEGORIES.get(relationship_type, RelationshipCategory.STATUTORY)

        # Build provenance record
        prov = ExtractionProvenance(
            subject_id=cand_id,
            subject_type=SubjectType.EDGE,
            corpus_document_id=corpus_document_id,
            document_sha256=document_sha256,
            source_chunk_id=source_chunk_id,
            source_page_start=source_page_start,
            source_page_end=source_page_end,
            pinpoint_citation=pinpoint_citation,
            supporting_text=supporting_text[:300],
            extraction_method=ExtractionMethod.DETERMINISTIC_PARSED,
            verification_status=VerificationStatus.PROVISIONAL_STAGED,
            verified_by="deterministic_relationship_extractor_v1",
            confidence_tier=confidence_tier,
        )

        candidate = RelationshipCandidate(
            candidate_id=cand_id,
            source_id=source_id,
            source_type=src_entity.node_type,
            target_id=target_id,
            target_type=tgt_entity.node_type,
            relationship_type=relationship_type,
            relationship_category=cat,
            is_directional=True,
            confidence_tier=confidence_tier,
            confidence_score=confidence_score,
            supporting_text=supporting_text[:300],
            pinpoint_citation=pinpoint_citation,
            verification_status=VerificationStatus.PROVISIONAL_STAGED,
            provenance=[prov],
            notes=notes,
        )
        self.candidates.append(candidate)
        return candidate

    def extract_structural_relationships(self) -> None:
        """Extract structural hierarchy and territorial jurisdiction edges for registered entities."""
        # Mapping of jurisdictions
        j_in = build_jurisdiction_id("IN")
        j_intl = build_jurisdiction_id("INTL")

        for entity in list(self.resolver.entities.values()):
            # 1. Territorial jurisdiction
            if entity.node_type != NodeType.JURISDICTION:
                target_j = j_in if entity.jurisdiction == JurisdictionCode.IN else j_intl
                prov_sample = entity.provenance[0] if entity.provenance else None
                if prov_sample:
                    self.add_candidate(
                        source_id=entity.canonical_id,
                        target_id=target_j,
                        relationship_type=RelationshipType.APPLIES_IN_JURISDICTION,
                        pinpoint_citation=f"Jurisdiction assignment for {entity.display_name}",
                        supporting_text=f"Territorial sovereign scope: {entity.jurisdiction.value}",
                        corpus_document_id=prov_sample.corpus_document_id,
                        document_sha256=prov_sample.document_sha256,
                        source_chunk_id=prov_sample.source_chunk_id,
                        confidence_tier=ConfidenceTier.STATUTORY_CERTAINTY,
                    )

            # 2. HAS_SECTION
            if entity.node_type == NodeType.SECTION:
                parent_inst_id = entity.attributes.get("parent_instrument_id")
                prov_sample = entity.provenance[0] if entity.provenance else None
                if parent_inst_id and prov_sample:
                    self.add_candidate(
                        source_id=parent_inst_id,
                        target_id=entity.canonical_id,
                        relationship_type=RelationshipType.HAS_SECTION,
                        pinpoint_citation=prov_sample.pinpoint_citation,
                        supporting_text=f"Statutory arrangement: {entity.display_name} in {parent_inst_id}",
                        corpus_document_id=prov_sample.corpus_document_id,
                        document_sha256=prov_sample.document_sha256,
                        source_chunk_id=prov_sample.source_chunk_id,
                        source_page_start=prov_sample.source_page_start,
                        source_page_end=prov_sample.source_page_end,
                    )

            # 3. HAS_RULE
            elif entity.node_type == NodeType.RULE:
                parent_inst_id = entity.attributes.get("parent_instrument_id")
                prov_sample = entity.provenance[0] if entity.provenance else None
                if parent_inst_id and prov_sample:
                    self.add_candidate(
                        source_id=parent_inst_id,
                        target_id=entity.canonical_id,
                        relationship_type=RelationshipType.HAS_RULE,
                        pinpoint_citation=prov_sample.pinpoint_citation,
                        supporting_text=f"Subordinate legislation index: {entity.display_name} in {parent_inst_id}",
                        corpus_document_id=prov_sample.corpus_document_id,
                        document_sha256=prov_sample.document_sha256,
                        source_chunk_id=prov_sample.source_chunk_id,
                        source_page_start=prov_sample.source_page_start,
                        source_page_end=prov_sample.source_page_end,
                    )

            # 4. HAS_CLAUSE
            elif entity.node_type == NodeType.CLAUSE:
                parent_sec_id = entity.attributes.get("parent_section_id")
                prov_sample = entity.provenance[0] if entity.provenance else None
                if parent_sec_id and prov_sample:
                    self.add_candidate(
                        source_id=parent_sec_id,
                        target_id=entity.canonical_id,
                        relationship_type=RelationshipType.HAS_CLAUSE,
                        pinpoint_citation=prov_sample.pinpoint_citation,
                        supporting_text=f"Provision clause division: {entity.display_name}",
                        corpus_document_id=prov_sample.corpus_document_id,
                        document_sha256=prov_sample.document_sha256,
                        source_chunk_id=prov_sample.source_chunk_id,
                        source_page_start=prov_sample.source_page_start,
                        source_page_end=prov_sample.source_page_end,
                    )

            # 5. HAS_SCHEDULE
            elif entity.node_type == NodeType.SCHEDULE:
                parent_inst_id = entity.attributes.get("parent_instrument_id")
                prov_sample = entity.provenance[0] if entity.provenance else None
                if parent_inst_id and prov_sample:
                    self.add_candidate(
                        source_id=parent_inst_id,
                        target_id=entity.canonical_id,
                        relationship_type=RelationshipType.HAS_SCHEDULE,
                        pinpoint_citation=prov_sample.pinpoint_citation,
                        supporting_text=f"Statutory schedule annexure: {entity.display_name}",
                        corpus_document_id=prov_sample.corpus_document_id,
                        document_sha256=prov_sample.document_sha256,
                        source_chunk_id=prov_sample.source_chunk_id,
                        source_page_start=prov_sample.source_page_start,
                        source_page_end=prov_sample.source_page_end,
                    )

            # 6. PRESCRIBES_FORM
            elif entity.node_type == NodeType.FORM:
                prescribing_rule_id = entity.attributes.get("prescribing_rule_id")
                prov_sample = entity.provenance[0] if entity.provenance else None
                if prescribing_rule_id and prov_sample:
                    self.add_candidate(
                        source_id=prescribing_rule_id,
                        target_id=entity.canonical_id,
                        relationship_type=RelationshipType.PRESCRIBES_FORM,
                        pinpoint_citation=prov_sample.pinpoint_citation,
                        supporting_text=f"Subordinate rule explicitly prescribing statutory template: {entity.display_name}",
                        corpus_document_id=prov_sample.corpus_document_id,
                        document_sha256=prov_sample.document_sha256,
                        source_chunk_id=prov_sample.source_chunk_id,
                        source_page_start=prov_sample.source_page_start,
                        source_page_end=prov_sample.source_page_end,
                    )

    def extract_amending_relationships(self, chunk: Dict[str, Any], doc_spec: Any) -> None:
        """Extract explicit statutory AMENDS edges from amending instruments."""
        content = chunk.get("content", "")
        chunk_id = chunk.get("chunk_id", "")
        page_start = chunk.get("page_start")
        page_end = chunk.get("page_end")

        # 1. Biological Diversity (Amendment) Act, 2023 amending BDA 2002
        if doc_spec.canonical_id == "act:in-bda-2023":
            # Pattern: 'In section X of the principal Act'
            m = re.search(r"In section\s+([0-9]+[A-Za-z]*)\s+of the principal Act", content, re.IGNORECASE)
            if m:
                target_sec_num = m.group(1).strip()
                target_sec_id = build_section_id("act:in-bda-2002", target_sec_num)
                # Amending source section
                source_act_id = doc_spec.canonical_id
                sref = chunk.get("metadata", {}).get("section_ref", "")
                source_sec_num = self._extract_num(sref) or "2"

                self.add_candidate(
                    source_id=source_act_id,
                    target_id=target_sec_id,
                    relationship_type=RelationshipType.AMENDS,
                    pinpoint_citation=f"Section {source_sec_num}, BDA Amendment Act 2023 amending Section {target_sec_num}, BDA 2002",
                    supporting_text=m.group(0),
                    corpus_document_id=doc_spec.document_id,
                    document_sha256=doc_spec.sha256,
                    source_chunk_id=chunk_id,
                    source_page_start=page_start,
                    source_page_end=page_end,
                    confidence_tier=ConfidenceTier.STATUTORY_CERTAINTY,
                    notes=f"Express statutory amendment clause ({sref}) to BDA 2002 Section {target_sec_num}",
                )

        # 2. Patents (Amendment) Rules, 2024 amending Patents Rules, 2003
        elif doc_spec.canonical_id == "inst:patent-amendment-rules-2024":
            # Pattern: 'in rule X'
            m = re.search(r"(?:In rule\s+([0-9]+[A-Za-z]*)\s+of the said rules|in rule\s+([0-9]+[A-Za-z]*))", content, re.IGNORECASE)
            if m:
                target_rule_num = m.group(1) or m.group(2)
                target_rule_id = build_rule_id("inst:patents-rules-2003", target_rule_num)
                # Register Patents Rules 2003 target provision if needed
                if not self.resolver.get_entity(target_rule_id):
                    self.resolver.register_or_merge(
                        ExtractedEntity(
                            canonical_id=target_rule_id,
                            node_type=NodeType.RULE,
                            canonical_name=f"Patents Rules 2003 Rule {target_rule_num}",
                            display_name=f"Patents Rules, 2003, Rule {target_rule_num}",
                            jurisdiction=JurisdictionCode.IN,
                            attributes={"rule_number": target_rule_num, "status": "AMENDED"},
                        )
                    )

                sref = chunk.get("metadata", {}).get("section_ref", "")
                src_num = self._extract_num(sref) or "1"
                src_rule_id = build_rule_id("inst:patent-amendment-rules-2024", src_num)
                if not self.resolver.get_entity(src_rule_id):
                    src_rule_id = "inst:patent-amendment-rules-2024"

                self.add_candidate(
                    source_id=src_rule_id,
                    target_id=target_rule_id,
                    relationship_type=RelationshipType.AMENDS,
                    pinpoint_citation=f"Rule {src_num}, Patents (Amendment) Rules 2024 amending Rule {target_rule_num}, Patents Rules 2003",
                    supporting_text=m.group(0),
                    corpus_document_id=doc_spec.document_id,
                    document_sha256=doc_spec.sha256,
                    source_chunk_id=chunk_id,
                    source_page_start=page_start,
                    source_page_end=page_end,
                    confidence_tier=ConfidenceTier.STATUTORY_CERTAINTY,
                )

        # 3. Biological Diversity (Amendment) Rules, 2025 amending BD Rules, 2024
        elif doc_spec.canonical_id == "inst:amendmentbd-rules-2025":
            m = re.search(r"in rule\s+([0-9]+[A-Za-z]*)", content, re.IGNORECASE)
            if m:
                target_rule_num = m.group(1)
                target_rule_id = build_rule_id("inst:bd-rules-2024", target_rule_num)
                sref = chunk.get("metadata", {}).get("section_ref", "")
                src_num = self._extract_num(sref) or "1"
                src_rule_id = build_rule_id("inst:amendmentbd-rules-2025", src_num)
                if not self.resolver.get_entity(src_rule_id):
                    src_rule_id = "inst:amendmentbd-rules-2025"

                self.add_candidate(
                    source_id=src_rule_id,
                    target_id=target_rule_id,
                    relationship_type=RelationshipType.AMENDS,
                    pinpoint_citation=f"Rule {src_num}, BD Amendment Rules 2025 amending Rule {target_rule_num}, BD Rules 2024",
                    supporting_text=m.group(0),
                    corpus_document_id=doc_spec.document_id,
                    document_sha256=doc_spec.sha256,
                    source_chunk_id=chunk_id,
                    source_page_start=page_start,
                    source_page_end=page_end,
                    confidence_tier=ConfidenceTier.STATUTORY_CERTAINTY,
                )

    def extract_delegated_and_supersession_edges(self) -> None:
        """Extract rule-making delegation (IMPLEMENTED_BY) and express supersession (SUPERSEDES)."""
        # 1. BD Rules 2024 superseding BD Rules 2004
        bdr_2004_id = "inst:bd-rules-2004"
        if not self.resolver.get_entity(bdr_2004_id):
            self.resolver.register_or_merge(
                ExtractedEntity(
                    canonical_id=bdr_2004_id,
                    node_type=NodeType.LEGAL_INSTRUMENT,
                    canonical_name="Biological Diversity Rules, 2004",
                    display_name="Biological Diversity Rules, 2004 (Superseded)",
                    jurisdiction=JurisdictionCode.IN,
                    attributes={"status": "SUPERSEDED"},
                )
            )

        self.add_candidate(
            source_id="inst:bd-rules-2024",
            target_id=bdr_2004_id,
            relationship_type=RelationshipType.SUPERSEDES,
            pinpoint_citation="Preamble, Biological Diversity Rules, 2024",
            supporting_text="In supersession of the Biological Diversity Rules, 2004, except as respects things done or omitted to be done",
            corpus_document_id="doc-bd_rules",
            document_sha256="33ec189d783e1124cb9c7f027ea9fabcae850bbb3df1a6753cdebc7fe776f4d1",
            source_chunk_id="doc-bd_rules-hi-rule-1",
            confidence_tier=ConfidenceTier.STATUTORY_CERTAINTY,
            notes="Express executive supersession of prior subordinate rules",
        )

        # 2. IMPLEMENTED_BY: Primary Act -> Subordinate Rules
        delegations = [
            ("act:in-bda-2002", "inst:bd-rules-2024", "Section 62, BDA 2002 read with BD Rules 2024", "doc-the_biological_diversity_act_with_amendment_2023", "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"),
            ("act:in-dca-1940", "inst:drugs-rules-1945", "Section 33, DCA 1940 read with Drugs Rules 1945", "doc-drugs_and_cosmetics_act_1940", "56fdd3838e9f39da3593ad488d3db537f05139a4e112bdba693f8874139aa9cc"),
            ("act:in-patents-1970", "inst:patent-amendment-rules-2024", "Section 159, Patents Act 1970", "doc-73b5bf10_b04e_4f45_abef_87ff117315dc", "d57084888c69d70b16ed6a52a612363a526994203effa58880a26faaaa6e0678"),
        ]
        for src, tgt, cit, doc_id, sha in delegations:
            if self.resolver.get_entity(src) and self.resolver.get_entity(tgt):
                self.add_candidate(
                    source_id=src,
                    target_id=tgt,
                    relationship_type=RelationshipType.IMPLEMENTED_BY,
                    pinpoint_citation=cit,
                    supporting_text=f"Statutory rule-making power delegation connecting {src} to {tgt}",
                    corpus_document_id=doc_id,
                    document_sha256=sha,
                    source_chunk_id=f"{doc_id}_delegation",
                    confidence_tier=ConfidenceTier.STATUTORY_CERTAINTY,
                )

        # 3. ADMINISTERED_BY: Primary Acts -> Governing Bodies
        admin_links = [
            ("act:in-bda-2002", "body:in-nba", "Section 8, Biological Diversity Act, 2002", "doc-the_biological_diversity_act_with_amendment_2023", "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed", "doc-the_biological_diversity_act_with_amendment_2023-sec-8"),
            ("act:in-bda-2002", "body:in-sbb", "Section 22, Biological Diversity Act, 2002", "doc-the_biological_diversity_act_with_amendment_2023", "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed", "doc-the_biological_diversity_act_with_amendment_2023-sec-22"),
            ("act:in-patents-1970", "body:in-cgpdtm", "Section 73, The Patents Act, 1970", "doc-73b5bf10_b04e_4f45_abef_87ff117315dc", "d57084888c69d70b16ed6a52a612363a526994203effa58880a26faaaa6e0678", "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-73"),
            ("act:in-dca-1940", "body:in-cdsco", "The Drugs and Cosmetics Act, 1940", "doc-drugs_and_cosmetics_act_1940", "56fdd3838e9f39da3593ad488d3db537f05139a4e112bdba693f8874139aa9cc", "doc-drugs_and_cosmetics_act_1940-sec-5-intro"),
            ("inst:trips-1994", "body:intl-wto", "TRIPS Agreement, 1994", "doc-trips-1994", "baa5beb7dda530e57dcf126779e4a0a53571460e19ed72a8aeb6e90500af5540", "doc-trips-1994-art-68"),
            ("inst:cbd-1992", "body:intl-scbd", "Convention on Biological Diversity, 1992", "doc-cbd-1992", "9acd3886bfb0b3c3a4d75b254b53dd4ab084d7ad59915f09f03bbe92cdc75517", "doc-cbd-1992-art-24"),
        ]
        for src, tgt, cit, doc_id, sha, chunk_id in admin_links:
            if self.resolver.get_entity(src) and self.resolver.get_entity(tgt):
                self.add_candidate(
                    source_id=src,
                    target_id=tgt,
                    relationship_type=RelationshipType.ADMINISTERED_BY,
                    pinpoint_citation=cit,
                    supporting_text=f"Statutory authority establishment and enforcement power: {src} administered by {tgt}",
                    corpus_document_id=doc_id,
                    document_sha256=sha,
                    source_chunk_id=chunk_id,
                    confidence_tier=ConfidenceTier.ADMINISTRATIVE_CERTAINTY,
                )

    def extract_classical_and_botanical_relationships(
        self,
        formulations: List[Dict[str, Any]],
        botanicals_data: Dict[str, Any],
    ) -> None:
        """Extract classical treatises, formulations, ingredients, and botanical ambiguity edges."""
        # Standard authoritative treatises recognized in First Schedule of DCA 1940
        classical_texts = {
            "sarangadhara-samhita": ("text:sarangadhara-samhita", "Sarangadhara Samhita", "शारङ्गधरसंहिता"),
            "bhaishajya-ratnavali": ("text:bhaishajya-ratnavali", "Bhaishajya Ratnavali", "भैषज्यरत्नावली"),
            "ashtanga-hridaya": ("text:ashtanga-hridaya", "Ashtanga Hridaya", "अष्टाङ्गहृदय"),
        }

        for text_slug, (text_id, t_eng, t_san) in classical_texts.items():
            self.resolver.register_or_merge(
                ExtractedEntity(
                    canonical_id=text_id,
                    node_type=NodeType.CLASSICAL_TEXT,
                    canonical_name=t_eng,
                    display_name=f"{t_eng} ({t_san})",
                    jurisdiction=JurisdictionCode.IN,
                    attributes={
                        "sanskrit_name": t_san,
                        "first_schedule_dca_recognized": True,
                        "statutory_basis": "First Schedule, Drugs and Cosmetics Act, 1940 (Section 3(a))",
                    },
                )
            )

        # Cross-reference First Schedule DCA 1940 to classical treatises
        sched1_id = "sched:in-dca-1940-sched1"
        if self.resolver.get_entity(sched1_id):
            for text_id, t_eng, _ in classical_texts.values():
                self.add_candidate(
                    source_id=sched1_id,
                    target_id=text_id,
                    relationship_type=RelationshipType.REFERENCES,
                    pinpoint_citation="First Schedule, Drugs and Cosmetics Act, 1940 (See section 3(a))",
                    supporting_text=f"First Schedule Item recognized authoritative literature: {t_eng}",
                    corpus_document_id="doc-drugs_and_cosmetics_act_1940",
                    document_sha256="56fdd3838e9f39da3593ad488d3db537f05139a4e112bdba693f8874139aa9cc",
                    source_chunk_id="doc-drugs_and_cosmetics_act_1940_first_schedule",
                    confidence_tier=ConfidenceTier.STATUTORY_CERTAINTY,
                )

        # Register botanical entities from taxonomy
        bot_entities = botanicals_data.get("entities", [])
        bot_lookup: Dict[str, Dict[str, Any]] = {}

        for b in bot_entities:
            b_id = b.get("entity_id", "")
            bot_canonical = build_botanical_id(b_id)
            bot_lookup[b_id] = b
            bot_lookup[bot_canonical] = b

            is_ambiguous = b.get("ambiguity_status") == "MULTI_SPECIES_AMBIGUOUS"
            candidates = [c.get("binomial") for c in b.get("candidate_species", [])]

            self.resolver.register_or_merge(
                ExtractedEntity(
                    canonical_id=bot_canonical,
                    node_type=NodeType.BOTANICAL_ENTITY,
                    canonical_name=b.get("sanskrit_name", ""),
                    display_name=f"{b.get('sanskrit_name')} ({b.get('accepted_botanical_binomial') or 'Multi-Species'})",
                    jurisdiction=JurisdictionCode.IN,
                    attributes={
                        "accepted_binomial": b.get("accepted_botanical_binomial"),
                        "sanskrit_name": b.get("sanskrit_name"),
                        "trade_names": b.get("vernacular_name"),
                        "is_ambiguous": is_ambiguous,
                        "candidate_species": candidates,
                        "pcimh_ref": b.get("pcimh_source_ref"),
                    },
                )
            )

            # Botanical definitional link quarantined: Section 2(c) BDA 2002 defines biological resource,
            # but does not establish affirmative regulatory governance in isolation.
            self.unresolved.append(
                UnresolvedCandidate(
                    candidate_id=f"unres:{bot_canonical}-governed-by-actin-bda-2002",
                    candidate_type="DEFINITIONAL_SCOPE_QUARANTINED",
                    source_id=bot_canonical,
                    target_mention="act:in-bda-2002",
                    source_chunk_id="bda_sec_2c_biological_resource",
                    failure_reason="Statutory definition under Section 2(c) BDA 2002 classifies 'biological resources' but does not establish affirmative regulatory governance over botanical taxa in isolation without an operational access nexus",
                    raw_text=f"Section 2(c), Biological Diversity Act, 2002 for {b.get('sanskrit_name')}: Defined as biological resource",
                )
            )

        # Process the 7 verified formulation records
        for form in formulations:
            mono_id = form.get("monograph_id", "")
            form_cid = build_formulation_id(mono_id)
            f_sanskrit = form.get("formulation_name_sanskrit", "")
            f_english = form.get("formulation_name_english", "")
            treatise_citation = form.get("classical_source_treatise", "")
            pharma_ref = form.get("pharmacopoeia_monograph_ref", "")
            ref_page = form.get("reference_page")
            volume = form.get("volume", "")
            year = form.get("edition_year")

            # Determine parent classical text
            matched_text_id = None
            if "sarangadhara" in treatise_citation.lower():
                matched_text_id = "text:sarangadhara-samhita"
            elif "bhaishajya ratnavali" in treatise_citation.lower():
                matched_text_id = "text:bhaishajya-ratnavali"
            elif "ashtanga hridaya" in treatise_citation.lower():
                matched_text_id = "text:ashtanga-hridaya"

            prov_sample = ExtractionProvenance(
                subject_id=form_cid,
                subject_type=SubjectType.NODE,
                corpus_document_id="ayurveda_classical_formulary_corpus",
                document_sha256="4e76492f6cb13e0a571ccf8f6c866e0b67bfdd6b7a74e6fdf02cdf6145836083",
                source_chunk_id=f"{mono_id}-passage",
                source_page_start=ref_page,
                source_page_end=ref_page,
                pinpoint_citation=f"{pharma_ref}, p. {ref_page} ({volume}, {year})",
                supporting_text=treatise_citation,
                extraction_method=ExtractionMethod.DETERMINISTIC_PARSED,
                verification_status=VerificationStatus.PROVISIONAL_STAGED,
                verified_by="deterministic_formulary_extractor_v1",
                confidence_tier=ConfidenceTier.STATUTORY_CERTAINTY,
            )

            form_entity = ExtractedEntity(
                canonical_id=form_cid,
                node_type=NodeType.FORMULATION,
                canonical_name=f_english,
                display_name=f"{f_english} ({f_sanskrit})",
                jurisdiction=JurisdictionCode.IN,
                attributes={
                    "monograph_id": mono_id,
                    "sanskrit_name": f_sanskrit,
                    "dosage_form": form.get("dosage_form"),
                    "classical_source_treatise": treatise_citation,
                    "pharmacopoeia_monograph_ref": pharma_ref,
                    "reference_page": ref_page,
                    "volume": volume,
                    "edition_year": year,
                    "parent_text_id": matched_text_id,
                },
                source_chunk_ids=[f"{mono_id}-passage"],
                document_ids=["ayurveda_classical_formulary_corpus"],
            )
            self.resolver.register_or_merge(form_entity, prov_sample)

            # Formulation definitional link quarantined: Section 3(a) DCA 1940 defines Ayurvedic drug,
            # but does not establish affirmative regulatory governance without a manufacturing licensing nexus.
            self.unresolved.append(
                UnresolvedCandidate(
                    candidate_id=f"unres:{form_cid}-governed-by-actin-dca-1940",
                    candidate_type="DEFINITIONAL_SCOPE_QUARANTINED",
                    source_id=form_cid,
                    target_mention="act:in-dca-1940",
                    source_chunk_id=f"{mono_id}_governed_by_dca",
                    failure_reason="Statutory definition under Section 3(a) DCA 1940 defines 'Ayurvedic drug' by reference to First Schedule treatises, but does not establish affirmative regulatory governance obligations over the formulation in isolation without a manufacturing/sale licensing nexus",
                    raw_text=f"Section 3(a), Drugs and Cosmetics Act, 1940: Classical formulation manufactured exclusively according to First Schedule formulae: {f_english}",
                )
            )

            # Formulation treatise relationships: BELONGS_TO_TEXT and CONTAINS_FORMULATION
            if matched_text_id:
                # Formulation -> Classical Text
                self.add_candidate(
                    source_id=form_cid,
                    target_id=matched_text_id,
                    relationship_type=RelationshipType.BELONGS_TO_TEXT,
                    pinpoint_citation=treatise_citation,
                    supporting_text=f"Monograph classical source citation: {treatise_citation}",
                    corpus_document_id="ayurveda_classical_formulary_corpus",
                    document_sha256="4e76492f6cb13e0a571ccf8f6c866e0b67bfdd6b7a74e6fdf02cdf6145836083",
                    source_chunk_id=f"{mono_id}-passage",
                    source_page_start=ref_page,
                    source_page_end=ref_page,
                    confidence_tier=ConfidenceTier.STATUTORY_CERTAINTY,
                )
                # Classical Text -> Formulation
                self.add_candidate(
                    source_id=matched_text_id,
                    target_id=form_cid,
                    relationship_type=RelationshipType.CONTAINS_FORMULATION,
                    pinpoint_citation=treatise_citation,
                    supporting_text=f"Classical treatise recipe index: {f_english}",
                    corpus_document_id="ayurveda_classical_formulary_corpus",
                    document_sha256="4e76492f6cb13e0a571ccf8f6c866e0b67bfdd6b7a74e6fdf02cdf6145836083",
                    source_chunk_id=f"{mono_id}-passage",
                    source_page_start=ref_page,
                    source_page_end=ref_page,
                    confidence_tier=ConfidenceTier.STATUTORY_CERTAINTY,
                )

            # Formulation ingredients: CONTAINS_BOTANICAL_ENTITY
            for ing in form.get("ingredients", []):
                bot_id = ing.get("botanical_entity_id")
                if not bot_id:
                    continue
                bot_cid = build_botanical_id(bot_id)
                bot_meta = bot_lookup.get(bot_id, {})
                is_ambig = bot_meta.get("ambiguity_status") == "MULTI_SPECIES_AMBIGUOUS"
                cands = [c.get("binomial") for c in bot_meta.get("candidate_species", [])]

                ing_sanskrit = ing.get("sanskrit_name", "")
                plant_part = ing.get("plant_part", "")
                quantity = ing.get("quantity_prescribed", "")

                ambig_notes = None
                conf_tier = ConfidenceTier.STATUTORY_CERTAINTY
                if is_ambig:
                    conf_tier = ConfidenceTier.DOCUMENTARY_INFERRED
                    ambig_notes = f"AMBIGUITY_WARNING: Multi-species botanical taxon ({ing_sanskrit}). Documented candidate species: {', '.join(cands)}"

                self.add_candidate(
                    source_id=form_cid,
                    target_id=bot_cid,
                    relationship_type=RelationshipType.CONTAINS_BOTANICAL_ENTITY,
                    pinpoint_citation=f"{pharma_ref}, Bill of Materials, p. {ref_page}",
                    supporting_text=f"Ingredient: {ing_sanskrit} ({plant_part}, {quantity})",
                    corpus_document_id="ayurveda_classical_formulary_corpus",
                    document_sha256="4e76492f6cb13e0a571ccf8f6c866e0b67bfdd6b7a74e6fdf02cdf6145836083",
                    source_chunk_id=f"{mono_id}-passage",
                    source_page_start=ref_page,
                    source_page_end=ref_page,
                    confidence_tier=conf_tier,
                    notes=ambig_notes,
                )

    @staticmethod
    def _extract_num(text: str) -> Optional[str]:
        """Extract first number sequence from a string."""
        m = re.search(r"([0-9]+[A-Za-z]*)", text)
        return m.group(1) if m else None
