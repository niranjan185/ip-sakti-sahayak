"""Deterministic Canonical Entity Linking Service for IP-SAKTI Sahayak.

Maps natural language query terms and retrieved vector chunks to canonical graph node IDs
according to the approved Phase 5 Legal Knowledge Graph Ontology.

Resolution Rules & Safeguards:
1. Exact Canonical ID match.
2. Exact Official Entity Name match.
3. Registered Alias & Acronym match (e.g. 'BDA 2002', 'Patents Act', 'NBA', 'CGPDTM').
4. Structured Legal Provision Disambiguation (e.g. 'Section 3 of Patents Act' vs ambiguous 'Section 3').
5. Botanical Taxonomy Resolution with Multi-Species Ambiguity Preservation (Brahmi, Shankhapushpi, etc.).
6. Direct Provenance Lookup for Vector Chunks via kg_provenance.source_chunk_id.
"""

import json
import logging
from pathlib import Path
import re
import sqlite3
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.services.graph.engine import GraphEngine
from backend.app.services.graph.models import (
    JurisdictionCode,
    Node,
    NodeType,
)
from backend.app.services.hybrid.models import (
    AmbiguityType,
    EntityLinkingResult,
    LinkedEntity,
    MatchingMethod,
    ResolutionStatus,
)

logger = logging.getLogger(__name__)

DEFAULT_TAXONOMY_PATH = Path("data/taxonomy/botanical_entities.json")


class EntityLinker:
    """Service mapping queries and vector chunks to canonical knowledge graph entities."""

    def __init__(
        self,
        engine: Optional[GraphEngine] = None,
        db_path: str = "data/graph/legal_kg.db",
        taxonomy_path: Optional[Path] = None,
    ):
        self.engine = engine or GraphEngine(db_path=db_path)
        self.db_path = Path(db_path)
        self.taxonomy_path = taxonomy_path or DEFAULT_TAXONOMY_PATH

        self._canonical_nodes: Dict[str, Node] = {}
        self._name_to_id: Dict[str, str] = {}
        self._alias_to_id: Dict[str, str] = {}
        self._botanical_taxonomy: Dict[str, Dict[str, Any]] = {}
        self._chunk_to_entities_cache: Dict[str, List[str]] = {}

        self._load_knowledge_registry()

    def _load_knowledge_registry(self) -> None:
        """Load canonical entities from database and initialize aliases and botanical taxonomy."""
        if not self.db_path.exists():
            logger.warning(f"Knowledge graph database not found at '{self.db_path}'. EntityLinker running uninitialized.")
            return

        with self.engine.connection_scope() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM kg_nodes;")
            for row in cursor.fetchall():
                node = self.engine._row_to_node(row)
                self._canonical_nodes[node.id] = node
                norm_cname = self._normalize_text(node.canonical_name)
                norm_dname = self._normalize_text(node.display_name)
                self._name_to_id[norm_cname] = node.id
                self._name_to_id[norm_dname] = node.id

        # Registered static legal aliases & abbreviations
        self._register_static_aliases()

        # Load Botanical Taxonomy & Multi-Species ambiguities
        self._load_botanical_taxonomy()

    def _normalize_text(self, text: str) -> str:
        """Normalize string: lowercase, strip punctuation, single whitespace."""
        if not text:
            return ""
        t = text.lower().strip()
        t = re.sub(r"[^\w\s\-]", " ", t)
        t = re.sub(r"\s+", " ", t).strip()
        return t

    def _register_static_aliases(self) -> None:
        """Register curated high-precision legal aliases, acronyms, and common terms."""
        aliases: Dict[str, str] = {
            # Primary Acts
            "bda": "act:in-bda-2002",
            "bda 2002": "act:in-bda-2002",
            "biological diversity act": "act:in-bda-2002",
            "biological diversity act 2002": "act:in-bda-2002",
            "the biological diversity act 2002": "act:in-bda-2002",
            "the biological diversity act": "act:in-bda-2002",
            "bda 2023": "act:in-bda-2023",
            "biological diversity amendment act 2023": "act:in-bda-2023",
            "bda amendment act": "act:in-bda-2023",
            "bda amendment 2023": "act:in-bda-2023",
            "patents act": "act:in-patents-1970",
            "patents act 1970": "act:in-patents-1970",
            "indian patents act": "act:in-patents-1970",
            "the patents act 1970": "act:in-patents-1970",
            "dca": "act:in-dca-1940",
            "dca 1940": "act:in-dca-1940",
            "drugs and cosmetics act": "act:in-dca-1940",
            "drugs and cosmetics act 1940": "act:in-dca-1940",
            "the drugs and cosmetics act 1940": "act:in-dca-1940",

            # Subordinate Rules & Legal Instruments
            "bd rules": "inst:bd-rules-2024",
            "bd rules 2024": "inst:bd-rules-2024",
            "biological diversity rules": "inst:bd-rules-2024",
            "biological diversity rules 2024": "inst:bd-rules-2024",
            "bd rules 2004": "inst:bd-rules-2004",
            "biological diversity rules 2004": "inst:bd-rules-2004",
            "bd amendment rules 2025": "inst:amendmentbd-rules-2025",
            "drugs rules": "inst:drugs-rules-1945",
            "drugs rules 1945": "inst:drugs-rules-1945",
            "the drugs rules 1945": "inst:drugs-rules-1945",
            "patent rules": "inst:patent-amendment-rules-2024",
            "patent amendment rules 2024": "inst:patent-amendment-rules-2024",
            "patents amendment rules 2024": "inst:patent-amendment-rules-2024",
            "patent second amendment rules 2024": "inst:patent-second-amendment-rules-2024",
            "ayurveda aahar regulations": "inst:ayurvedic-aahar-advisory-2022",
            "ayurvedic aahar advisory": "inst:ayurvedic-aahar-advisory-2022",

            # International Treaties
            "trips": "inst:trips-1994",
            "trips agreement": "inst:trips-1994",
            "cbd": "inst:cbd-1992",
            "convention on biological diversity": "inst:cbd-1992",
            "nagoya protocol": "inst:nagoya-protocol-2010",
            "nagoya": "inst:nagoya-protocol-2010",
            "gratk": "inst:wipo-gratk-2024",
            "gratk treaty": "inst:wipo-gratk-2024",
            "wipo gratk": "inst:wipo-gratk-2024",

            # Governing Bodies
            "nba": "body:in-nba",
            "national biodiversity authority": "body:in-nba",
            "sbb": "body:in-sbb",
            "state biodiversity board": "body:in-sbb",
            "state biodiversity boards": "body:in-sbb",
            "cgpdtm": "body:in-cgpdtm",
            "controller general of patents": "body:in-cgpdtm",
            "patent office": "body:in-cgpdtm",
            "cdsco": "body:in-cdsco",
            "ayush": "body:in-ayush",
            "ministry of ayush": "body:in-ayush",
            "wipo": "body:intl-wipo",
            "wto": "body:intl-wto",
            "scbd": "body:intl-scbd",

            # Classical Treatises
            "sarangadhara samhita": "text:sarangadhara-samhita",
            "sarangadhara": "text:sarangadhara-samhita",
            "charaka samhita": "text:charaka-samhita",
            "charaka": "text:charaka-samhita",
            "ashtanga hridaya": "text:ashtanga-hridaya",
            "ashtangahridaya": "text:ashtanga-hridaya",
            "bhaishajya ratnavali": "text:bhaishajya-ratnavali",

            # Classical Formulations
            "sitopaladi churna": "formulation:sitopaladi-churna",
            "sitopaladi": "formulation:sitopaladi-churna",
            "trikatu churna": "formulation:trikatu-churna",
            "trikatu": "formulation:trikatu-churna",
            "triphala churna": "formulation:triphala-churna",
            "triphala": "formulation:triphala-churna",
            "brahmi ghrita": "formulation:brahmi-ghrita",
            "hingwashtaka churna": "formulation:hingwashtaka-churna",
            "pashanabhedadi churna": "formulation:pashanabhedadi-churna",
            "sudarshana churna": "formulation:sudarshana-churna",

            # Schedules
            "first schedule": "sched:in-dca-1940-sched1",
            "dca first schedule": "sched:in-dca-1940-sched1",
            "fourth schedule": "sched:in-patents-1970-sched4",
        }

        for alias, cid in aliases.items():
            self._alias_to_id[self._normalize_text(alias)] = cid

    def _load_botanical_taxonomy(self) -> None:
        """Load botanical taxonomy entities from JSON file."""
        if not self.taxonomy_path.exists():
            logger.warning(f"Botanical taxonomy file not found at '{self.taxonomy_path}'")
            return

        with open(self.taxonomy_path, "r", encoding="utf-8") as f:
            tax_data = json.load(f)

        for ent in tax_data.get("entities", []):
            eid = ent["entity_id"]
            clean_slug = eid.replace("bot-", "")
            canonical_id = f"botanical:{clean_slug}"

            self._botanical_taxonomy[canonical_id] = ent

            # Index Sanskrit name
            if ent.get("sanskrit_name"):
                self._alias_to_id[self._normalize_text(ent["sanskrit_name"])] = canonical_id

            # Index accepted botanical binomial
            if ent.get("accepted_botanical_binomial"):
                self._alias_to_id[self._normalize_text(ent["accepted_botanical_binomial"])] = canonical_id

            # Index vernacular name
            if ent.get("vernacular_name"):
                for v in ent["vernacular_name"].split("/"):
                    self._alias_to_id[self._normalize_text(v.strip())] = canonical_id

            # Index recognized synonyms
            for syn in ent.get("recognized_synonyms", []):
                self._alias_to_id[self._normalize_text(syn)] = canonical_id

    # -------------------------------------------------------------------------
    # Core Entity Linking Methods
    # -------------------------------------------------------------------------

    def link_query(self, query: str) -> EntityLinkingResult:
        """Identify and resolve legal entities referenced in a query."""
        clean_q = query.strip()
        norm_q = self._normalize_text(clean_q)

        linked: List[LinkedEntity] = []
        ambiguous: List[LinkedEntity] = []
        unresolved: List[str] = []
        seen_ids: Set[str] = set()

        # Step 0: Exact Canonical ID Matching (e.g. 'act:in-patents-1970', 'botanical:pippali')
        canon_pattern = re.compile(r"\b([a-z]+:[a-z0-9\-]+(?:\([a-zA-Z0-9]+\))*)\b", re.IGNORECASE)
        for match in canon_pattern.finditer(clean_q):
            raw_id = match.group(1).lower()
            if raw_id in self._canonical_nodes and raw_id not in seen_ids:
                linked.append(
                    self._create_exact_linked_entity(
                        canonical_id=raw_id,
                        mention=match.group(0),
                        method=MatchingMethod.CANONICAL_ID,
                        resolution_status=ResolutionStatus.EXACT,
                    )
                )
                seen_ids.add(raw_id)

        # Step 1: Detect Parent Legal Instruments in Query (for provision context)
        detected_instruments = self._detect_instruments_in_query(clean_q)

        # Step 2: Structured Legal Provision Matching (Sections, Rules, Articles, Forms)
        provision_links, prov_ambiguous = self._resolve_provisions_in_query(clean_q, detected_instruments)
        for le in provision_links:
            if le.canonical_id and le.canonical_id not in seen_ids:
                linked.append(le)
                seen_ids.add(le.canonical_id)
        for amb in prov_ambiguous:
            ambiguous.append(amb)

        # Step 3: Botanical Entities and Classical Common Name Ambiguities
        botanical_links, bot_ambiguous = self._resolve_botanicals_in_query(clean_q)
        for le in botanical_links:
            if le.canonical_id and le.canonical_id not in seen_ids:
                linked.append(le)
                seen_ids.add(le.canonical_id)
        for amb in bot_ambiguous:
            ambiguous.append(amb)

        # Step 4: Named Entities (Acts, Instruments, Bodies, Texts, Formulations)
        named_links = self._resolve_named_entities_in_query(clean_q)
        for le in named_links:
            if le.canonical_id and le.canonical_id not in seen_ids:
                linked.append(le)
                seen_ids.add(le.canonical_id)

        return EntityLinkingResult(
            query=clean_q,
            linked_entities=linked,
            ambiguous_entities=ambiguous,
            unresolved_mentions=unresolved,
        )

    def link_vector_chunk(self, chunk: RetrievedChunk) -> List[LinkedEntity]:
        """Link a retrieved vector chunk to canonical graph entities."""
        # 1. Fast Cache / kg_provenance Lookup
        if chunk.chunk_id in self._chunk_to_entities_cache:
            cached_ids = self._chunk_to_entities_cache[chunk.chunk_id]
            return [self._create_exact_linked_entity(cid, "chunk_id", MatchingMethod.PROVENANCE_LOOKUP) for cid in cached_ids if cid in self._canonical_nodes]

        linked: List[LinkedEntity] = []
        node_ids_found: Set[str] = set()

        # Direct database query on kg_provenance
        with self.engine.connection_scope() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT subject_id, subject_type FROM kg_provenance WHERE source_chunk_id = ?;",
                (chunk.chunk_id,),
            )
            for row in cursor.fetchall():
                subj_id = row["subject_id"]
                subj_type = row["subject_type"]
                if subj_type == "NODE" and subj_id in self._canonical_nodes:
                    node_ids_found.add(subj_id)
                elif subj_type == "EDGE":
                    # For edge provenance, fetch the connected source and target nodes
                    cursor.execute("SELECT source_id, target_id FROM kg_edges WHERE id = ?;", (subj_id,))
                    e_row = cursor.fetchone()
                    if e_row:
                        node_ids_found.add(e_row["source_id"])
                        node_ids_found.add(e_row["target_id"])

        self._chunk_to_entities_cache[chunk.chunk_id] = sorted(list(node_ids_found))

        for nid in node_ids_found:
            if nid in self._canonical_nodes:
                linked.append(
                    self._create_exact_linked_entity(
                        canonical_id=nid,
                        mention=chunk.chunk_id,
                        method=MatchingMethod.PROVENANCE_LOOKUP,
                    )
                )

        # 2. Supplementary metadata linking if provenance lookup returned empty
        if not linked:
            # Check document_id
            doc_id = getattr(chunk.metadata, "document_id", "")
            if doc_id:
                for cid in self._canonical_nodes:
                    if cid.startswith("act:") or cid.startswith("inst:"):
                        attrs = self._canonical_nodes[cid].attributes
                        if attrs.get("document_id") == doc_id:
                            linked.append(
                                self._create_exact_linked_entity(
                                    canonical_id=cid,
                                    mention=doc_id,
                                    method=MatchingMethod.STRUCTURED_PROVISION,
                                )
                            )

        return linked

    def get_chunk_provenance(self, chunk_id: str) -> Optional[Tuple[str, str]]:
        """Retrieve authentic (document_sha256, pinpoint_citation) from kg_provenance for a chunk ID."""
        with self.engine.connection_scope() as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT document_sha256, pinpoint_citation FROM kg_provenance WHERE source_chunk_id = ? LIMIT 1;",
                (chunk_id,),
            )
            row = cur.fetchone()
            if row and row["document_sha256"]:
                return row["document_sha256"], row["pinpoint_citation"]
        return None

    # -------------------------------------------------------------------------
    # Internal Disambiguation & Extraction Helpers
    # -------------------------------------------------------------------------

    def _detect_instruments_in_query(self, query: str) -> List[str]:
        """Detect legal instruments mentioned in the query."""
        norm_q = self._normalize_text(query)
        detected: List[str] = []

        patterns = [
            ("act:in-patents-1970", [r"\bpatent[s]? act\b", r"\bindian patent[s]?\b"]),
            ("act:in-bda-2002", [r"\bbda\b", r"\bbda 2002\b", r"\bbiological diversity act\b", r"\bbiodiversity act\b"]),
            ("act:in-bda-2023", [r"\bbda 2023\b", r"\bbda amendment\b", r"\bamendment act 2023\b"]),
            ("act:in-dca-1940", [r"\bdca\b", r"\bdrugs and cosmetics act\b", r"\bdrugs act\b"]),
            ("inst:bd-rules-2024", [r"\bbd rules 2024\b", r"\bbd rules\b", r"\bbiological diversity rules 2024\b"]),
            ("inst:bd-rules-2004", [r"\bbd rules 2004\b", r"\bbiological diversity rules 2004\b"]),
            ("inst:drugs-rules-1945", [r"\bdrugs rules 1945\b", r"\bdrugs rules\b"]),
            ("inst:patent-amendment-rules-2024", [r"\bpatent rules\b", r"\bpatent amendment rules 2024\b"]),
            ("inst:trips-1994", [r"\btrips\b", r"\btrips agreement\b"]),
            ("inst:cbd-1992", [r"\bcbd\b", r"\bconvention on biological diversity\b"]),
            ("inst:nagoya-protocol-2010", [r"\bnagoya\b", r"\bnagoya protocol\b"]),
            ("inst:wipo-gratk-2024", [r"\bgratk\b", r"\bwipo gratk\b", r"\bgratk treaty\b"]),
        ]

        for inst_id, regexes in patterns:
            for rx in regexes:
                if re.search(rx, norm_q):
                    if inst_id not in detected:
                        detected.append(inst_id)
                    break

        return detected

    def _resolve_provisions_in_query(
        self,
        query: str,
        detected_instruments: List[str],
    ) -> Tuple[List[LinkedEntity], List[LinkedEntity]]:
        """Extract and disambiguate section and rule provisions."""
        linked: List[LinkedEntity] = []
        ambiguous: List[LinkedEntity] = []

        # Regex for Sections: e.g. "Section 3(p)", "Section 3(d)", "Section 3", "Section 6", "Sec 25"
        sec_pattern = re.compile(
            r"\b(?:section|sec\.?)\s+(\d+[a-zA-Z]?(?:\([a-zA-Z0-9]+\))*)\b",
            re.IGNORECASE,
        )

        for match in sec_pattern.finditer(query):
            raw_mention = match.group(0)
            sec_num = match.group(1).lower().replace(" ", "")

            # If specific sub-clause mentioned, e.g. "3(p)", normalize to "3p"
            norm_sec = re.sub(r"[\(\)]", "", sec_num)

            # Check if parent instrument is known from query
            if detected_instruments:
                # Disambiguated by instrument context
                for inst_id in detected_instruments:
                    candidate_sec_id = self._build_canonical_provision_id(inst_id, norm_sec, "SECTION")
                    if candidate_sec_id in self._canonical_nodes:
                        linked.append(
                            self._create_exact_linked_entity(
                                canonical_id=candidate_sec_id,
                                mention=raw_mention,
                                method=MatchingMethod.STRUCTURED_PROVISION,
                                resolution_status=ResolutionStatus.RESOLVED,
                            )
                        )
            else:
                # AMBIGUOUS provision: Could belong to Patents, BDA, DCA, or Treaties
                candidates = self._find_matching_section_nodes(norm_sec)
                if len(candidates) == 1:
                    linked.append(
                        self._create_exact_linked_entity(
                            canonical_id=candidates[0],
                            mention=raw_mention,
                            method=MatchingMethod.STRUCTURED_PROVISION,
                            resolution_status=ResolutionStatus.RESOLVED,
                        )
                    )
                elif len(candidates) > 1:
                    ambiguous.append(
                        LinkedEntity(
                            canonical_id=None,
                            node_type=NodeType.SECTION,
                            canonical_name=f"Ambiguous Section {sec_num}",
                            display_name=f"Ambiguous Section {sec_num}",
                            query_mention=raw_mention,
                            matching_method=MatchingMethod.STRUCTURED_PROVISION,
                            resolution_status=ResolutionStatus.AMBIGUOUS,
                            ambiguity_type=AmbiguityType.CROSS_INSTRUMENT_PROVISION,
                            candidate_ids=candidates,
                            candidate_details=[
                                {"id": cid, "name": self._canonical_nodes[cid].display_name}
                                for cid in candidates if cid in self._canonical_nodes
                            ],
                            confidence_score=0.5,
                            supporting_evidence=f"Section {sec_num} exists in multiple legal instruments.",
                        )
                    )

        # Regex for Rules: e.g. "Rule 13", "Rule 158B", "Rule 19"
        rule_pattern = re.compile(
            r"\b(?:rule)\s+(\d+[a-zA-Z]?(?:\([a-zA-Z0-9]+\))*)\b",
            re.IGNORECASE,
        )

        for match in rule_pattern.finditer(query):
            raw_mention = match.group(0)
            rule_num = match.group(1).lower().replace(" ", "")
            norm_rule = re.sub(r"[\(\)]", "", rule_num)

            if detected_instruments:
                for inst_id in detected_instruments:
                    candidate_rule_id = self._build_canonical_provision_id(inst_id, norm_rule, "RULE")
                    if candidate_rule_id in self._canonical_nodes:
                        linked.append(
                            self._create_exact_linked_entity(
                                canonical_id=candidate_rule_id,
                                mention=raw_mention,
                                method=MatchingMethod.STRUCTURED_PROVISION,
                                resolution_status=ResolutionStatus.RESOLVED,
                            )
                        )
            else:
                candidates = self._find_matching_rule_nodes(norm_rule)
                if len(candidates) == 1:
                    linked.append(
                        self._create_exact_linked_entity(
                            canonical_id=candidates[0],
                            mention=raw_mention,
                            method=MatchingMethod.STRUCTURED_PROVISION,
                            resolution_status=ResolutionStatus.RESOLVED,
                        )
                    )
                elif len(candidates) > 1:
                    ambiguous.append(
                        LinkedEntity(
                            canonical_id=None,
                            node_type=NodeType.RULE,
                            canonical_name=f"Ambiguous Rule {rule_num}",
                            display_name=f"Ambiguous Rule {rule_num}",
                            query_mention=raw_mention,
                            matching_method=MatchingMethod.STRUCTURED_PROVISION,
                            resolution_status=ResolutionStatus.AMBIGUOUS,
                            ambiguity_type=AmbiguityType.CROSS_INSTRUMENT_PROVISION,
                            candidate_ids=candidates,
                            candidate_details=[
                                {"id": cid, "name": self._canonical_nodes[cid].display_name}
                                for cid in candidates if cid in self._canonical_nodes
                            ],
                            confidence_score=0.5,
                            supporting_evidence=f"Rule {rule_num} exists in multiple legal instruments.",
                        )
                    )

        # Regex for Forms: e.g. "Form 1", "Form I", "Form 13", "Form 7"
        form_pattern = re.compile(
            r"\b(?:form)\s+([0-9]+|[ivxlcdm]+)\b",
            re.IGNORECASE,
        )
        for match in form_pattern.finditer(query):
            raw_mention = match.group(0)
            form_num = match.group(1).lower()
            # Convert roman numerals if applicable
            roman_map = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8", "ix": "9"}
            form_slug = roman_map.get(form_num, form_num)

            if detected_instruments:
                for inst_id in detected_instruments:
                    inst_core = inst_id.split(":", 1)[-1]
                    f_id = f"form:{inst_core}-form{form_slug}"
                    if f_id in self._canonical_nodes:
                        linked.append(
                            self._create_exact_linked_entity(
                                canonical_id=f_id,
                                mention=raw_mention,
                                method=MatchingMethod.STRUCTURED_PROVISION,
                                resolution_status=ResolutionStatus.RESOLVED,
                            )
                        )

        return linked, ambiguous

    def _resolve_botanicals_in_query(
        self,
        query: str,
    ) -> Tuple[List[LinkedEntity], List[LinkedEntity]]:
        """Identify botanical entities and preserve multi-species common name ambiguities."""
        linked: List[LinkedEntity] = []
        ambiguous: List[LinkedEntity] = []
        norm_q = self._normalize_text(query)

        # Check all botanical entries in taxonomy
        for canonical_id, ent in self._botanical_taxonomy.items():
            sanskrit_name = ent.get("sanskrit_name", "")
            norm_sanskrit = self._normalize_text(sanskrit_name)
            is_multi_species = ent.get("ambiguity_status") == "MULTI_SPECIES_AMBIGUOUS"

            # Check if mentioned in query
            mentioned = False
            mention_matched = sanskrit_name
            if re.search(rf"\b{re.escape(norm_sanskrit)}\b", norm_q):
                mentioned = True
            else:
                # Check accepted binomial if unambiguous
                acc_binom = ent.get("accepted_botanical_binomial")
                if acc_binom and re.search(rf"\b{re.escape(self._normalize_text(acc_binom))}\b", norm_q):
                    mentioned = True
                    mention_matched = acc_binom
                elif is_multi_species:
                    # Check candidate binomials for multi-species taxa
                    for cand in ent.get("candidate_species", []):
                        cand_binom = cand.get("binomial", "")
                        if cand_binom and re.search(rf"\b{re.escape(self._normalize_text(cand_binom))}\b", norm_q):
                            mentioned = True
                            mention_matched = cand_binom
                            break

            if mentioned:
                if is_multi_species:
                    # Check if query specifically mentioned one of the candidate binomials!
                    specific_binomial_matched = None
                    for cand in ent.get("candidate_species", []):
                        cand_binom = cand.get("binomial", "")
                        if cand_binom and re.search(rf"\b{re.escape(self._normalize_text(cand_binom))}\b", norm_q):
                            specific_binomial_matched = cand
                            break

                    if specific_binomial_matched:
                        # User specified the exact species (e.g. "Bacopa monnieri")!
                        linked.append(
                            LinkedEntity(
                                canonical_id=canonical_id,
                                node_type=NodeType.BOTANICAL_ENTITY,
                                canonical_name=f"{sanskrit_name} ({specific_binomial_matched['binomial']})",
                                display_name=f"{sanskrit_name} ({specific_binomial_matched['binomial']})",
                                query_mention=specific_binomial_matched["binomial"],
                                matching_method=MatchingMethod.BOTANICAL_TAXONOMY,
                                resolution_status=ResolutionStatus.RESOLVED,
                                ambiguity_type=AmbiguityType.NONE,
                                confidence_score=1.0,
                                supporting_evidence=f"Disambiguated to {specific_binomial_matched['binomial']} per user specification.",
                                jurisdiction=JurisdictionCode.IN,
                            )
                        )
                    else:
                        # Ambiguous multi-species common name: preserve candidate species!
                        ambiguous.append(
                            LinkedEntity(
                                canonical_id=canonical_id,
                                node_type=NodeType.BOTANICAL_ENTITY,
                                canonical_name=f"{sanskrit_name} (Multi-Species)",
                                display_name=f"{sanskrit_name} (Multi-Species)",
                                query_mention=sanskrit_name,
                                matching_method=MatchingMethod.BOTANICAL_TAXONOMY,
                                resolution_status=ResolutionStatus.AMBIGUOUS,
                                ambiguity_type=AmbiguityType.BOTANICAL_MULTI_SPECIES,
                                candidate_ids=[canonical_id],
                                candidate_details=ent.get("candidate_species", []),
                                confidence_score=0.7,
                                supporting_evidence=f"{sanskrit_name} maps to multiple distinct botanical taxa in PCIM&H pharmacopoeia.",
                                jurisdiction=JurisdictionCode.IN,
                            )
                        )
                else:
                    # Unambiguous botanical entity
                    linked.append(
                        self._create_exact_linked_entity(
                            canonical_id=canonical_id,
                            mention=mention_matched,
                            method=MatchingMethod.BOTANICAL_TAXONOMY,
                            resolution_status=ResolutionStatus.EXACT,
                        )
                    )

        return linked, ambiguous

    def _resolve_named_entities_in_query(self, query: str) -> List[LinkedEntity]:
        """Match canonical named entities (Acts, Treaties, Governing Bodies, Classical Texts, Formulations)."""
        linked: List[LinkedEntity] = []
        norm_q = self._normalize_text(query)

        # 1. Exact alias matches
        for alias, cid in self._alias_to_id.items():
            # Match whole words only
            if re.search(rf"\b{re.escape(alias)}\b", norm_q):
                if cid in self._canonical_nodes:
                    node = self._canonical_nodes[cid]
                    # Avoid duplicate botanicals already handled
                    if node.node_type == NodeType.BOTANICAL_ENTITY:
                        continue
                    linked.append(
                        self._create_exact_linked_entity(
                            canonical_id=cid,
                            mention=alias,
                            method=MatchingMethod.REGISTERED_ALIAS,
                            resolution_status=ResolutionStatus.EXACT,
                        )
                    )

        # 2. Exact Canonical Name matches
        for cname, cid in self._name_to_id.items():
            if len(cname) > 3 and re.search(rf"\b{re.escape(cname)}\b", norm_q):
                if cid in self._canonical_nodes:
                    node = self._canonical_nodes[cid]
                    if node.node_type == NodeType.BOTANICAL_ENTITY:
                        continue
                    linked.append(
                        self._create_exact_linked_entity(
                            canonical_id=cid,
                            mention=cname,
                            method=MatchingMethod.OFFICIAL_NAME,
                            resolution_status=ResolutionStatus.EXACT,
                        )
                    )

        return linked

    def _create_exact_linked_entity(
        self,
        canonical_id: str,
        mention: str,
        method: MatchingMethod,
        resolution_status: ResolutionStatus = ResolutionStatus.EXACT,
    ) -> LinkedEntity:
        """Helper to create a LinkedEntity from a known canonical node."""
        node = self._canonical_nodes[canonical_id]
        return LinkedEntity(
            canonical_id=node.id,
            node_type=node.node_type,
            canonical_name=node.canonical_name,
            display_name=node.display_name,
            query_mention=mention,
            matching_method=method,
            resolution_status=resolution_status,
            ambiguity_type=AmbiguityType.NONE,
            candidate_ids=[node.id],
            confidence_score=1.0 if resolution_status == ResolutionStatus.EXACT else 0.9,
            supporting_evidence=f"Matched canonical entity '{node.id}' via {method.value}.",
            jurisdiction=node.jurisdiction,
        )

    def _build_canonical_provision_id(self, instrument_id: str, prov_num: str, prov_type: str) -> str:
        """Construct canonical ID for a provision under an instrument."""
        core = instrument_id.split(":", 1)[-1]
        if prov_type == "SECTION":
            return f"sec:{core}-s{prov_num}"
        elif prov_type == "RULE":
            return f"rule:{core}-r{prov_num}"
        return f"{prov_type.lower()}:{core}-{prov_num}"

    def _find_matching_section_nodes(self, sec_num: str) -> List[str]:
        """Find all canonical section IDs across all instruments matching a section number."""
        matches: List[str] = []
        suffix = f"-s{sec_num}"
        for cid in self._canonical_nodes:
            if cid.startswith("sec:") and cid.endswith(suffix):
                matches.append(cid)
        return sorted(matches)

    def _find_matching_rule_nodes(self, rule_num: str) -> List[str]:
        """Find all canonical rule IDs across all instruments matching a rule number."""
        matches: List[str] = []
        suffix = f"-r{rule_num}"
        for cid in self._canonical_nodes:
            if cid.startswith("rule:") and cid.endswith(suffix):
                matches.append(cid)
        return sorted(matches)

