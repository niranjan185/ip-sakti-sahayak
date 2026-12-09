"""Deterministic structural parser for legal documents and statutory chunks.

Transforms structural chunk metadata and text into canonical graph entities:
- ACT and LEGAL_INSTRUMENT
- SECTION, SUBSECTION, and CLAUSE
- RULE and SUB_RULE
- SCHEDULE
- FORM
- GOVERNING_BODY
- JURISDICTION
"""

import re
from typing import Any, Dict, List, Optional, Tuple

from backend.app.services.graph.entity_resolver import (
    EntityResolver,
    build_act_id,
    build_clause_id,
    build_form_id,
    build_governing_body_id,
    build_instrument_id,
    build_jurisdiction_id,
    build_rule_id,
    build_schedule_id,
    build_section_id,
    build_subrule_id,
    build_subsection_id,
    normalize_provision_number,
    slugify,
)
from backend.app.services.graph.extraction_models import (
    ExtractedEntity,
    ExtractionProvenance,
    TemporalCandidate,
)
from backend.app.services.graph.models import (
    ConfidenceTier,
    ExtractionMethod,
    JurisdictionCode,
    NodeType,
    SubjectType,
    TemporalEvaluationResult,
    VerificationStatus,
)


class DocumentSpecification:
    """Pre-compiled statutory specification and metadata envelope for a corpus document."""

    def __init__(
        self,
        document_id: str,
        canonical_id: str,
        node_type: NodeType,
        canonical_name: str,
        display_name: str,
        short_title: str,
        jurisdiction: JurisdictionCode,
        authority: str,
        sha256: str,
        enactment_date: Optional[str] = None,
        commencement_date: Optional[str] = None,
        publication_date: Optional[str] = None,
        temporal_status: TemporalEvaluationResult = TemporalEvaluationResult.ACTIVE,
        act_id: Optional[str] = None,
        section_prefix: Optional[str] = None,
        rule_prefix: Optional[str] = None,
        governing_body_id: Optional[str] = None,
    ) -> None:
        self.document_id = document_id
        self.canonical_id = canonical_id
        self.node_type = node_type
        self.canonical_name = canonical_name
        self.display_name = display_name
        self.short_title = short_title
        self.jurisdiction = jurisdiction
        self.authority = authority
        self.sha256 = sha256.lower().strip()
        self.enactment_date = enactment_date
        self.commencement_date = commencement_date
        self.publication_date = publication_date
        self.temporal_status = temporal_status
        self.act_id = act_id or canonical_id
        self.section_prefix = section_prefix or self.act_id
        self.rule_prefix = rule_prefix or canonical_id
        self.governing_body_id = governing_body_id


# Document Specifications for the 14 verified corpus documents
DOCUMENT_SPECIFICATIONS: Dict[str, DocumentSpecification] = {
    # 1. The Patents Act, 1970
    "doc-73b5bf10_b04e_4f45_abef_87ff117315dc": DocumentSpecification(
        document_id="doc-73b5bf10_b04e_4f45_abef_87ff117315dc",
        canonical_id="act:in-patents-1970",
        node_type=NodeType.ACT,
        canonical_name="The Patents Act, 1970",
        display_name="The Patents Act, 1970 (Act 39 of 1970)",
        short_title="Patents Act 1970",
        jurisdiction=JurisdictionCode.IN,
        authority="Legislative Department, Ministry of Law and Justice, Government of India",
        sha256="d57084888c69d70b16ed6a52a612363a526994203effa58880a26faaaa6e0678",
        enactment_date="1970-09-19",
        commencement_date="1972-04-20",
        temporal_status=TemporalEvaluationResult.ACTIVE,
        act_id="act:in-patents-1970",
        section_prefix="act:in-patents-1970",
        governing_body_id="body:in-cgpdtm",
    ),
    # 2. The Biological Diversity Act, 2002
    "doc-the_biological_diversity_act_with_amendment_2023": DocumentSpecification(
        document_id="doc-the_biological_diversity_act_with_amendment_2023",
        canonical_id="act:in-bda-2002",
        node_type=NodeType.ACT,
        canonical_name="The Biological Diversity Act, 2002",
        display_name="The Biological Diversity Act, 2002 (No. 18 of 2003)",
        short_title="BDA 2002",
        jurisdiction=JurisdictionCode.IN,
        authority="Ministry of Law and Justice / National Biodiversity Authority",
        sha256="59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed",
        enactment_date="2003-02-05",
        commencement_date="2004-10-01",
        temporal_status=TemporalEvaluationResult.ACTIVE,
        act_id="act:in-bda-2002",
        section_prefix="act:in-bda-2002",
        governing_body_id="body:in-nba",
    ),
    # 3. The Biological Diversity (Amendment) Act, 2023
    "doc-2023_10": DocumentSpecification(
        document_id="doc-2023_10",
        canonical_id="act:in-bda-2023",
        node_type=NodeType.ACT,
        canonical_name="The Biological Diversity (Amendment) Act, 2023",
        display_name="The Biological Diversity (Amendment) Act, 2023 (Act No. 10 of 2023)",
        short_title="BDA Amendment Act 2023",
        jurisdiction=JurisdictionCode.IN,
        authority="Ministry of Law and Justice (Legislative Department)",
        sha256="9582a31ee6cfd97d10d912f29f78bd2d36e2e89c7ab89d8237cedf9f030c9673",
        enactment_date="2023-08-03",
        commencement_date="2024-04-01",
        publication_date="2023-08-03",
        temporal_status=TemporalEvaluationResult.ACTIVE,
        act_id="act:in-bda-2023",
        section_prefix="act:in-bda-2023",
        governing_body_id="body:in-nba",
    ),
    # 4. The Drugs and Cosmetics Act, 1940
    "doc-drugs_and_cosmetics_act_1940": DocumentSpecification(
        document_id="doc-drugs_and_cosmetics_act_1940",
        canonical_id="act:in-dca-1940",
        node_type=NodeType.ACT,
        canonical_name="The Drugs and Cosmetics Act, 1940",
        display_name="The Drugs and Cosmetics Act, 1940 (Act 23 of 1940)",
        short_title="DCA 1940",
        jurisdiction=JurisdictionCode.IN,
        authority="Central Drugs Standard Control Organization (CDSCO) / Ministry of Health and Family Welfare",
        sha256="56fdd3838e9f39da3593ad488d3db537f05139a4e112bdba693f8874139aa9cc",
        enactment_date="1940-04-10",
        commencement_date="1947-04-01",
        temporal_status=TemporalEvaluationResult.ACTIVE,
        act_id="act:in-dca-1940",
        section_prefix="act:in-dca-1940",
        governing_body_id="body:in-cdsco",
    ),
    # 5. The Drugs Rules, 1945
    "doc-drugs_rules_1945_2024_09_09_2024": DocumentSpecification(
        document_id="doc-drugs_rules_1945_2024_09_09_2024",
        canonical_id="inst:drugs-rules-1945",
        node_type=NodeType.LEGAL_INSTRUMENT,
        canonical_name="The Drugs Rules, 1945",
        display_name="The Drugs Rules, 1945 (As amended up to 09.09.2024)",
        short_title="Drugs Rules 1945",
        jurisdiction=JurisdictionCode.IN,
        authority="Central Drugs Standard Control Organization (CDSCO)",
        sha256="fb5b7675a9a0e9cb539fa0131875922f1bdd290389a192aa1a67d0b9d871eeb7",
        publication_date="2024-09-09",
        temporal_status=TemporalEvaluationResult.ACTIVE,
        rule_prefix="inst:drugs-rules-1945",
        governing_body_id="body:in-cdsco",
    ),
    # 6. Biological Diversity Rules, 2024
    "doc-bd_rules": DocumentSpecification(
        document_id="doc-bd_rules",
        canonical_id="inst:bd-rules-2024",
        node_type=NodeType.LEGAL_INSTRUMENT,
        canonical_name="Biological Diversity Rules, 2024",
        display_name="Biological Diversity Rules, 2024",
        short_title="BD Rules 2024",
        jurisdiction=JurisdictionCode.IN,
        authority="Ministry of Environment, Forest and Climate Change / The Gazette of India Extraordinary",
        sha256="33ec189d783e1124cb9c7f027ea9fabcae850bbb3df1a6753cdebc7fe776f4d1",
        publication_date="2024-11-20",
        commencement_date="2024-11-20",
        temporal_status=TemporalEvaluationResult.ACTIVE,
        rule_prefix="inst:bd-rules-2024",
        governing_body_id="body:in-nba",
    ),
    # 7. Biological Diversity (Amendment) Rules, 2025
    "doc-amendmentbd_rules": DocumentSpecification(
        document_id="doc-amendmentbd_rules",
        canonical_id="inst:amendmentbd-rules-2025",
        node_type=NodeType.LEGAL_INSTRUMENT,
        canonical_name="Biological Diversity (Amendment) Rules, 2025",
        display_name="Biological Diversity (Amendment) Rules, 2025",
        short_title="BD Amendment Rules 2025",
        jurisdiction=JurisdictionCode.IN,
        authority="Ministry of Environment, Forest and Climate Change",
        sha256="a32a3bcac48955f0285e7a5c589880e6bfa00ac9f5d53c3d969616761d4dc63a",
        publication_date="2025-05-06",
        commencement_date="2025-11-01",
        temporal_status=TemporalEvaluationResult.ACTIVE,
        rule_prefix="inst:amendmentbd-rules-2025",
        governing_body_id="body:in-nba",
    ),
    # 8. Patents (Amendment) Rules, 2024
    "doc-1_83_1_patent_amendment_rule_2024_gazette_copy": DocumentSpecification(
        document_id="doc-1_83_1_patent_amendment_rule_2024_gazette_copy",
        canonical_id="inst:patent-amendment-rules-2024",
        node_type=NodeType.LEGAL_INSTRUMENT,
        canonical_name="Patents (Amendment) Rules, 2024",
        display_name="Patents (Amendment) Rules, 2024",
        short_title="Patent Amendment Rules 2024",
        jurisdiction=JurisdictionCode.IN,
        authority="Ministry of Commerce and Industry (DPIIT) / The Gazette of India Extraordinary",
        sha256="2c7c546b595ce1137f08cbd977f9e17ba1668cbf78e9c2fd124ef8961158abe2",
        publication_date="2024-03-15",
        commencement_date="2024-03-15",
        temporal_status=TemporalEvaluationResult.ACTIVE,
        rule_prefix="inst:patent-amendment-rules-2024",
        governing_body_id="body:in-cgpdtm",
    ),
    # 9. Patents (Second Amendment) Rules, 2024
    "doc-patent_second_amendment_rules_2024": DocumentSpecification(
        document_id="doc-patent_second_amendment_rules_2024",
        canonical_id="inst:patent-second-amendment-rules-2024",
        node_type=NodeType.LEGAL_INSTRUMENT,
        canonical_name="Patents (Second Amendment) Rules, 2024",
        display_name="Patents (Second Amendment) Rules, 2024",
        short_title="Patent 2nd Amendment Rules 2024",
        jurisdiction=JurisdictionCode.IN,
        authority="Ministry of Commerce and Industry (DPIIT)",
        sha256="51af3749e334fea6fc78d5504df26d5e0eff2086e8059543f55a5322a675a8a7",
        publication_date="2024-03-15",
        commencement_date="2024-03-15",
        temporal_status=TemporalEvaluationResult.ACTIVE,
        rule_prefix="inst:patent-second-amendment-rules-2024",
        governing_body_id="body:in-cgpdtm",
    ),
    # 10. Ayurvedic Aahar Products Advisory
    "doc-ayurvedic_aahar_products": DocumentSpecification(
        document_id="doc-ayurvedic_aahar_products",
        canonical_id="inst:ayurvedic-aahar-advisory-2022",
        node_type=NodeType.LEGAL_INSTRUMENT,
        canonical_name="Ayurvedic Aahar Products Advisory",
        display_name="Ayurvedic Aahar Products (PIB Delhi Press Release)",
        short_title="Ayurvedic Aahar Advisory",
        jurisdiction=JurisdictionCode.IN,
        authority="Press Information Bureau, Ministry of Ayush, Government of India",
        sha256="1709f43e8b47314fc9d90a0faeb54304ed901f566c2a2f651ba788b6edc776f8",
        publication_date="2022-07-29",
        commencement_date=None,
        temporal_status=TemporalEvaluationResult.UNKNOWN,
        governing_body_id="body:in-ayush",
    ),
    # 11. TRIPS Agreement, 1994
    "doc-trips-1994": DocumentSpecification(
        document_id="doc-trips-1994",
        canonical_id="inst:trips-1994",
        node_type=NodeType.LEGAL_INSTRUMENT,
        canonical_name="TRIPS Agreement, 1994",
        display_name="Agreement on Trade-Related Aspects of Intellectual Property Rights (TRIPS Agreement)",
        short_title="TRIPS Agreement",
        jurisdiction=JurisdictionCode.INTL,
        authority="World Trade Organization (WTO)",
        sha256="baa5beb7dda530e57dcf126779e4a0a53571460e19ed72a8aeb6e90500af5540",
        enactment_date="1994-04-15",
        commencement_date="1995-01-01",
        temporal_status=TemporalEvaluationResult.ACTIVE,
        section_prefix="inst:trips-1994",
        governing_body_id="body:intl-wto",
    ),
    # 12. Convention on Biological Diversity, 1992
    "doc-cbd-1992": DocumentSpecification(
        document_id="doc-cbd-1992",
        canonical_id="inst:cbd-1992",
        node_type=NodeType.LEGAL_INSTRUMENT,
        canonical_name="Convention on Biological Diversity, 1992",
        display_name="Convention on Biological Diversity (CBD)",
        short_title="CBD 1992",
        jurisdiction=JurisdictionCode.INTL,
        authority="United Nations Treaty Series / Secretariat of the Convention on Biological Diversity",
        sha256="9acd3886bfb0b3c3a4d75b254b53dd4ab084d7ad59915f09f03bbe92cdc75517",
        enactment_date="1992-06-05",
        commencement_date="1993-12-29",
        temporal_status=TemporalEvaluationResult.ACTIVE,
        section_prefix="inst:cbd-1992",
        governing_body_id="body:intl-scbd",
    ),
    # 13. Nagoya Protocol, 2010
    "doc-nagoya-protocol-2010": DocumentSpecification(
        document_id="doc-nagoya-protocol-2010",
        canonical_id="inst:nagoya-protocol-2010",
        node_type=NodeType.LEGAL_INSTRUMENT,
        canonical_name="Nagoya Protocol, 2010",
        display_name="Nagoya Protocol on Access to Genetic Resources and Benefit-Sharing",
        short_title="Nagoya Protocol",
        jurisdiction=JurisdictionCode.INTL,
        authority="Secretariat of the Convention on Biological Diversity",
        sha256="cdbd496bd361317d3b7237124177974bebac4cc800cf1974896bc19234cce856",
        enactment_date="2010-10-29",
        commencement_date="2014-10-12",
        temporal_status=TemporalEvaluationResult.ACTIVE,
        section_prefix="inst:nagoya-protocol-2010",
        governing_body_id="body:intl-scbd",
    ),
    # 14. WIPO GRATK Treaty, 2024
    "doc-wipo-gratk-2024": DocumentSpecification(
        document_id="doc-wipo-gratk-2024",
        canonical_id="inst:wipo-gratk-2024",
        node_type=NodeType.LEGAL_INSTRUMENT,
        canonical_name="WIPO GRATK Treaty, 2024",
        display_name="WIPO Treaty on Intellectual Property, Genetic Resources and Associated Traditional Knowledge",
        short_title="WIPO GRATK Treaty",
        jurisdiction=JurisdictionCode.INTL,
        authority="World Intellectual Property Organization (WIPO)",
        sha256="1b898fd1a1655cd34a91060cbfa948d354eb99c0cee4a9ca83357b337c1e0f38",
        enactment_date="2024-05-24",
        temporal_status=TemporalEvaluationResult.UNKNOWN,  # Pending ratification
        section_prefix="inst:wipo-gratk-2024",
        governing_body_id="body:intl-wipo",
    ),
}


class StructuralParser:
    """Parses structural legal chunks and classical records into canonical graph entities."""

    def __init__(self, resolver: EntityResolver) -> None:
        self.resolver = resolver
        self.temporal_candidates: List[TemporalCandidate] = []
        self._register_static_entities()

    def _register_static_entities(self) -> None:
        """Register fundamental jurisdictions, governing bodies, and document root entities."""
        # 1. Jurisdictions
        for j_code, title in [
            (JurisdictionCode.IN, "Republic of India"),
            (JurisdictionCode.INTL, "International Treaty Framework"),
            (JurisdictionCode.WIPO, "World Intellectual Property Organization Framework"),
        ]:
            jid = build_jurisdiction_id(j_code.value)
            self.resolver.register_or_merge(
                ExtractedEntity(
                    canonical_id=jid,
                    node_type=NodeType.JURISDICTION,
                    canonical_name=title,
                    display_name=title,
                    jurisdiction=j_code,
                    attributes={"iso_code": j_code.value, "legal_system": "Statutory/Multilateral"},
                )
            )

        # 2. Governing Bodies
        governing_bodies = [
            ("body:in-nba", "National Biodiversity Authority", JurisdictionCode.IN, "act:in-bda-2002"),
            ("body:in-sbb", "State Biodiversity Boards", JurisdictionCode.IN, "act:in-bda-2002"),
            ("body:in-cgpdtm", "Controller General of Patents, Designs and Trade Marks", JurisdictionCode.IN, "act:in-patents-1970"),
            ("body:in-cdsco", "Central Drugs Standard Control Organization", JurisdictionCode.IN, "act:in-dca-1940"),
            ("body:in-ayush", "Ministry of Ayush", JurisdictionCode.IN, "act:in-dca-1940"),
            ("body:intl-wto", "World Trade Organization", JurisdictionCode.INTL, "inst:trips-1994"),
            ("body:intl-scbd", "Secretariat of the Convention on Biological Diversity", JurisdictionCode.INTL, "inst:cbd-1992"),
            ("body:intl-wipo", "World Intellectual Property Organization", JurisdictionCode.INTL, "inst:wipo-gratk-2024"),
        ]
        for bid, bname, bjuris, bstat in governing_bodies:
            self.resolver.register_or_merge(
                ExtractedEntity(
                    canonical_id=bid,
                    node_type=NodeType.GOVERNING_BODY,
                    canonical_name=bname,
                    display_name=bname,
                    jurisdiction=bjuris,
                    attributes={"statutory_basis": bstat},
                )
            )

        # 3. Document Root Entities and Temporal Records
        for spec in DOCUMENT_SPECIFICATIONS.values():
            root_entity = ExtractedEntity(
                canonical_id=spec.canonical_id,
                node_type=spec.node_type,
                canonical_name=spec.canonical_name,
                display_name=spec.display_name,
                jurisdiction=spec.jurisdiction,
                attributes={
                    "document_id": spec.document_id,
                    "authority": spec.authority,
                    "sha256": spec.sha256,
                    "short_title": spec.short_title,
                },
                document_ids=[spec.document_id],
            )
            self.resolver.register_or_merge(root_entity)

            # Record temporal validity candidate for document root
            self.temporal_candidates.append(
                TemporalCandidate(
                    subject_id=spec.canonical_id,
                    subject_type=SubjectType.NODE,
                    enactment_date=spec.enactment_date,
                    publication_date=spec.publication_date,
                    commencement_date=spec.commencement_date,
                    effective_from=spec.commencement_date or spec.enactment_date or spec.publication_date,
                    temporal_status=spec.temporal_status,
                    status_rationale=f"Official enactment of {spec.display_name}",
                )
            )

    def parse_chunk(self, chunk: Dict[str, Any]) -> List[ExtractedEntity]:
        """Parse a single legal chunk dictionary and register extracted canonical entities."""
        meta = chunk.get("metadata", {})
        doc_id = meta.get("document_id")
        spec = DOCUMENT_SPECIFICATIONS.get(doc_id)
        if not spec:
            # Fallback for underscore/hyphen normalization
            norm_id = doc_id.replace("_", "-") if doc_id else ""
            spec = DOCUMENT_SPECIFICATIONS.get(norm_id)
            if not spec:
                return []

        chunk_id = chunk.get("chunk_id", "")
        content = chunk.get("content", "")
        structure_type = chunk.get("structure_type", "")
        section_ref = meta.get("section_ref", "")
        parent_context = chunk.get("parent_context", "")
        page_start = chunk.get("page_start")
        page_end = chunk.get("page_end")

        pinpoint_citation = f"{section_ref}, {spec.short_title}"
        supporting_excerpt = content.strip().replace("\n", " ")[:300]

        extracted: List[ExtractedEntity] = []

        # ---------------------------------------------------------------------
        # 1. Sections (Acts and Treaties)
        # ---------------------------------------------------------------------
        if structure_type in ("Section", "Article"):
            sec_num = self._extract_provision_number(section_ref, r"(?:Section|Article)\s+([0-9]+[A-Za-z]*)")
            if sec_num:
                sec_id = build_section_id(spec.section_prefix, sec_num)
                prov = ExtractionProvenance(
                    subject_id=sec_id,
                    subject_type=SubjectType.NODE,
                    corpus_document_id=spec.document_id,
                    document_sha256=spec.sha256,
                    source_chunk_id=chunk_id,
                    source_page_start=page_start,
                    source_page_end=page_end,
                    pinpoint_citation=pinpoint_citation,
                    supporting_text=supporting_excerpt,
                    extraction_method=ExtractionMethod.DETERMINISTIC_PARSED,
                    verification_status=VerificationStatus.PROVISIONAL_STAGED,
                    verified_by="deterministic_structural_parser_v1",
                    confidence_tier=ConfidenceTier.STATUTORY_CERTAINTY,
                )
                label = "Article" if structure_type == "Article" else "Section"
                entity = ExtractedEntity(
                    canonical_id=sec_id,
                    node_type=NodeType.SECTION,
                    canonical_name=f"{spec.short_title} {label} {sec_num}",
                    display_name=f"{spec.short_title}, {label} {sec_num}",
                    jurisdiction=spec.jurisdiction,
                    attributes={
                        "provision_number": sec_num,
                        "provision_label": label,
                        "parent_instrument_id": spec.canonical_id,
                        "parent_context": parent_context,
                    },
                    source_chunk_ids=[chunk_id],
                    document_ids=[spec.document_id],
                )
                registered = self.resolver.register_or_merge(entity, prov)
                extracted.append(registered)

                # Record temporal status candidate
                self.temporal_candidates.append(
                    TemporalCandidate(
                        subject_id=sec_id,
                        subject_type=SubjectType.NODE,
                        enactment_date=spec.enactment_date,
                        commencement_date=spec.commencement_date,
                        effective_from=spec.commencement_date or spec.enactment_date,
                        temporal_status=spec.temporal_status,
                        status_rationale=f"Inherited statutory lifecycle from {spec.display_name}",
                        source_chunk_id=chunk_id,
                    )
                )

        # ---------------------------------------------------------------------
        # 2. Rules
        # ---------------------------------------------------------------------
        elif structure_type == "Rule":
            rule_num = self._extract_provision_number(section_ref, r"Rule\s+([0-9]+[A-Za-z]*)")
            if rule_num:
                rule_id = build_rule_id(spec.rule_prefix, rule_num)
                prov = ExtractionProvenance(
                    subject_id=rule_id,
                    subject_type=SubjectType.NODE,
                    corpus_document_id=spec.document_id,
                    document_sha256=spec.sha256,
                    source_chunk_id=chunk_id,
                    source_page_start=page_start,
                    source_page_end=page_end,
                    pinpoint_citation=pinpoint_citation,
                    supporting_text=supporting_excerpt,
                    extraction_method=ExtractionMethod.DETERMINISTIC_PARSED,
                    verification_status=VerificationStatus.PROVISIONAL_STAGED,
                    verified_by="deterministic_structural_parser_v1",
                    confidence_tier=ConfidenceTier.STATUTORY_CERTAINTY,
                )
                entity = ExtractedEntity(
                    canonical_id=rule_id,
                    node_type=NodeType.RULE,
                    canonical_name=f"{spec.short_title} Rule {rule_num}",
                    display_name=f"{spec.short_title}, Rule {rule_num}",
                    jurisdiction=spec.jurisdiction,
                    attributes={
                        "rule_number": rule_num,
                        "parent_instrument_id": spec.canonical_id,
                        "parent_context": parent_context,
                    },
                    source_chunk_ids=[chunk_id],
                    document_ids=[spec.document_id],
                )
                registered = self.resolver.register_or_merge(entity, prov)
                extracted.append(registered)

                # Check for prescribed statutory Forms in rule content
                form_matches = re.findall(r"\bForm\s+([0-9IVXLCDM]+[A-Za-z\-]*)\b", content)
                for f_num in set(form_matches):
                    # Filter out non-form matches
                    if f_num.lower() in ("for", "of", "specified", "shall", "to"):
                        continue
                    fid = build_form_id(spec.canonical_id, f_num)
                    form_prov = ExtractionProvenance(
                        subject_id=fid,
                        subject_type=SubjectType.NODE,
                        corpus_document_id=spec.document_id,
                        document_sha256=spec.sha256,
                        source_chunk_id=chunk_id,
                        source_page_start=page_start,
                        source_page_end=page_end,
                        pinpoint_citation=f"Form {f_num}, prescribed under {pinpoint_citation}",
                        supporting_text=supporting_excerpt,
                        extraction_method=ExtractionMethod.DETERMINISTIC_PARSED,
                        verification_status=VerificationStatus.PROVISIONAL_STAGED,
                        verified_by="deterministic_structural_parser_v1",
                        confidence_tier=ConfidenceTier.STATUTORY_CERTAINTY,
                    )
                    form_entity = ExtractedEntity(
                        canonical_id=fid,
                        node_type=NodeType.FORM,
                        canonical_name=f"{spec.short_title} Form {f_num}",
                        display_name=f"Form {f_num} ({spec.short_title})",
                        jurisdiction=spec.jurisdiction,
                        attributes={
                            "form_number": f_num,
                            "prescribing_rule_id": rule_id,
                            "parent_instrument_id": spec.canonical_id,
                        },
                        source_chunk_ids=[chunk_id],
                        document_ids=[spec.document_id],
                    )
                    reg_form = self.resolver.register_or_merge(form_entity, form_prov)
                    extracted.append(reg_form)

        # ---------------------------------------------------------------------
        # 3. Clauses
        # ---------------------------------------------------------------------
        elif structure_type == "Clause":
            # Example section_ref: 'Section 3(i)', 'Section 10(a)', 'Section 3 > (i)'
            m = re.match(r"(?:Section|Rule)\s+([0-9]+[A-Za-z]*)\s*(?:\(([^)]+)\)|>\s*\(([^)]+)\)|([a-z]+))", section_ref, re.IGNORECASE)
            if m:
                parent_num = m.group(1)
                clause_label = m.group(2) or m.group(3) or m.group(4) or "clause"
                parent_sec_id = build_section_id(spec.section_prefix, parent_num)
                cid = build_clause_id(parent_sec_id, clause_label)

                prov = ExtractionProvenance(
                    subject_id=cid,
                    subject_type=SubjectType.NODE,
                    corpus_document_id=spec.document_id,
                    document_sha256=spec.sha256,
                    source_chunk_id=chunk_id,
                    source_page_start=page_start,
                    source_page_end=page_end,
                    pinpoint_citation=pinpoint_citation,
                    supporting_text=supporting_excerpt,
                    extraction_method=ExtractionMethod.DETERMINISTIC_PARSED,
                    verification_status=VerificationStatus.PROVISIONAL_STAGED,
                    verified_by="deterministic_structural_parser_v1",
                    confidence_tier=ConfidenceTier.STATUTORY_CERTAINTY,
                )
                entity = ExtractedEntity(
                    canonical_id=cid,
                    node_type=NodeType.CLAUSE,
                    canonical_name=f"{spec.short_title} Section {parent_num}({clause_label})",
                    display_name=f"{spec.short_title}, Section {parent_num}({clause_label})",
                    jurisdiction=spec.jurisdiction,
                    attributes={
                        "parent_section_id": parent_sec_id,
                        "clause_label": clause_label,
                        "parent_context": parent_context,
                    },
                    source_chunk_ids=[chunk_id],
                    document_ids=[spec.document_id],
                )
                registered = self.resolver.register_or_merge(entity, prov)
                extracted.append(registered)

        # ---------------------------------------------------------------------
        # 4. Schedules
        # ---------------------------------------------------------------------
        elif structure_type == "Schedule":
            sched_match = re.search(r"(?:FIRST|SECOND|THIRD|FOURTH|[0-9]+)\s+SCHEDULE", section_ref, re.IGNORECASE)
            sched_label = sched_match.group(0) if sched_match else "Schedule"
            sched_slug = "sched1" if "first" in sched_label.lower() else ("sched2" if "second" in sched_label.lower() else slugify(sched_label))
            sched_id = build_schedule_id(spec.canonical_id, sched_slug)

            prov = ExtractionProvenance(
                subject_id=sched_id,
                subject_type=SubjectType.NODE,
                corpus_document_id=spec.document_id,
                document_sha256=spec.sha256,
                source_chunk_id=chunk_id,
                source_page_start=page_start,
                source_page_end=page_end,
                pinpoint_citation=pinpoint_citation,
                supporting_text=supporting_excerpt,
                extraction_method=ExtractionMethod.DETERMINISTIC_PARSED,
                verification_status=VerificationStatus.PROVISIONAL_STAGED,
                verified_by="deterministic_structural_parser_v1",
                confidence_tier=ConfidenceTier.STATUTORY_CERTAINTY,
            )
            entity = ExtractedEntity(
                canonical_id=sched_id,
                node_type=NodeType.SCHEDULE,
                canonical_name=f"{spec.short_title} {sched_label.title()}",
                display_name=f"{sched_label.title()} ({spec.short_title})",
                jurisdiction=spec.jurisdiction,
                attributes={
                    "parent_instrument_id": spec.canonical_id,
                    "schedule_title": sched_label,
                    "parent_context": parent_context,
                },
                source_chunk_ids=[chunk_id],
                document_ids=[spec.document_id],
            )
            registered = self.resolver.register_or_merge(entity, prov)
            extracted.append(registered)

        return extracted

    @staticmethod
    def _extract_provision_number(section_ref: str, pattern: str) -> Optional[str]:
        """Extract alphanumeric provision number from section_ref."""
        m = re.search(pattern, section_ref, re.IGNORECASE)
        if m:
            raw = m.group(1).strip()
            # Clean trailing punctuation
            return re.sub(r"[^\w]", "", raw)
        return None

