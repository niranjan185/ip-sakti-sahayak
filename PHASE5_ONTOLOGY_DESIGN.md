# Phase 5: Legal Knowledge Graph — Formal Ontology Specification

**Ontology Identifier:** `https://ipsakti.ayush.gov.in/ontology/legal-kg/v2`  
**Ontology Version:** `2.0.0` (Refined in Task 5.1.1)  
**Status:** Approved Specification  
**Domain:** Intellectual Property, Biodiversity Regulations, Classical Ayurveda & Traditional Knowledge  
**Author:** IP-SAKTI Sahayak Architecture Team  
**Date:** November 2026  

---

## 1. Ontology Overview & Semantic Foundations

The **IP-SAKTI Legal Knowledge Graph Ontology (v2.0.0)** establishes a formal, strongly-typed semantic model representing:
1. Primary legislative enactments (Acts, Sections, Subsections, Clauses).
2. Subordinate legislation (Rules, Sub-rules, Regulations, Schedules, Prescribed Forms).
3. Executive and administrative notifications (Gazette Notifications, Commencement Orders, Amendments).
4. Governing statutory authorities and enforcement bodies.
5. Authoritative classical Ayurvedic treatises recognized under the First Schedule of the Drugs and Cosmetics Act, 1940.
6. Classical formulation monographs and their documented botanical/mineral ingredient bills of materials.
7. Taxonomic botanical entities with accepted scientific binomials, classical Sanskrit designations, and multi-species ambiguity flags.
8. Sovereign legal jurisdictions and temporal validity states.

### Core Design Principles
- **Documentary Grounding:** Every entity and relationship must resolve directly to an authenticated source chunk in `ayurveda_legal_corpus` or `ayurveda_classical_formulary_corpus`.
- **Directional Strictness & Canonical Inverses:** All stored relationships are strictly directional. To prevent contradictory reciprocal edges, amendment relationships are stored canonically as `AMENDS` (`AmendingEntity -> AmendedEntity`); inverse traversals (`AMENDED_BY`) are resolved dynamically via query-layer translation.
- **Dedicated Temporal Attribute Storage:** Temporal boundaries and dates are stored exclusively as validated attributes in `kg_temporal_validity`. No artificial Date nodes or pseudo-relationships (`EFFECTIVE_FROM`) exist in the graph.
- **Categorical Integrity:** Relationships are partitioned into four semantic categories: *Statutory*, *Administrative*, *Documentary*, and *Contextual*.
- **No Hallucinated Associations:** A textual citation in a judgment or article that mentions an Act does not create a statutory `AMENDS` or `IMPLEMENTED_BY` relationship.

---

## 2. Canonical Node Definitions (17 Types)

Each node is uniquely addressed by an immutable `canonical_id`. The table below specifies the 17 node types, their canonical ID formatting rules, mandatory attributes, and source requirements:

### 2.1 Node Hierarchy & Specifications

```mermaid
classDiagram
    class LegalEntity {
        +string canonical_id
        +string node_type
        +string display_name
        +string jurisdiction
        +string source_doc_id
        +string source_chunk_id
    }
    class LEGAL_INSTRUMENT
    class ACT
    class SECTION
    class SUBSECTION
    class CLAUSE
    class RULE
    class SUB_RULE
    class SCHEDULE
    class NOTIFICATION
    class GOVERNING_BODY
    class FORM
    class CLASSICAL_TEXT
    class CLASSICAL_CHAPTER
    class CLASSICAL_VERSE_OR_REFERENCE
    class FORMULATION
    class BOTANICAL_ENTITY
    class JURISDICTION

    LegalEntity <|-- LEGAL_INSTRUMENT
    LEGAL_INSTRUMENT <|-- ACT
    LegalEntity <|-- SECTION
    LegalEntity <|-- SUBSECTION
    LegalEntity <|-- CLAUSE
    LegalEntity <|-- RULE
    LegalEntity <|-- SUB_RULE
    LegalEntity <|-- SCHEDULE
    LegalEntity <|-- NOTIFICATION
    LegalEntity <|-- GOVERNING_BODY
    LegalEntity <|-- FORM
    LegalEntity <|-- CLASSICAL_TEXT
    LegalEntity <|-- CLASSICAL_CHAPTER
    LegalEntity <|-- CLASSICAL_VERSE_OR_REFERENCE
    LegalEntity <|-- FORMULATION
    LegalEntity <|-- BOTANICAL_ENTITY
    LegalEntity <|-- JURISDICTION
```

#### Node Type 1: `LEGAL_INSTRUMENT`
- **Definition:** The top-level root container for any sovereign statutory act, international convention, or multilateral treaty.
- **Canonical ID Pattern:** `inst:{doc_id_slug}` (e.g., `inst:the_biological_diversity_act_with_amendment_2023`).
- **Mandatory Attributes:** `canonical_id`, `display_title`, `short_title`, `official_number`, `year`, `jurisdiction`, `authority`, `status`, `effective_from`, `source_doc_id`.
- **Optional Attributes:** `effective_until`, `amendment_history`, `preamble_text`.
- **Evidence Requirement:** Corpus document manifest entry with verifiable SHA-256 hash.

#### Node Type 2: `ACT`
- **Definition:** Primary legislative statute enacted by a sovereign parliament or legislative assembly.
- **Canonical ID Pattern:** `act:{jurisdiction}-{shortname}-{year}` (e.g., `act:in-patents-1970`, `act:in-bda-2002`).
- **Mandatory Attributes:** `canonical_id`, `act_number`, `year_of_enactment`, `enactment_date`, `jurisdiction`, `governing_ministry`.
- **Optional Attributes:** `commencement_date`, `territorial_extent`.
- **Evidence Requirement:** Official Gazette publication of the primary Act.

#### Node Type 3: `SECTION`
- **Definition:** A primary substantive, operative, or administrative numbered provision within an Act.
- **Canonical ID Pattern:** `sec:{act_id}-s{number}` (e.g., `sec:in-bda-2002-s3`, `sec:in-patents-1970-s3p`).
- **Mandatory Attributes:** `canonical_id`, `act_id`, `section_number`, `section_title`, `chapter_context`, `temporal_status`, `source_chunk_id`.
- **Optional Attributes:** `effective_from`, `effective_until`, `marginal_note`.
- **Evidence Requirement:** Structural chunk of type `Section` from official statutory corpus.

#### Node Type 4: `SUBSECTION`
- **Definition:** A subordinate numbered subdivision within a Section (e.g., Section 3(2)).
- **Canonical ID Pattern:** `subsec:{act_id}-s{number}({sub})` (e.g., `subsec:in-bda-2002-s3(2)`).
- **Mandatory Attributes:** `canonical_id`, `parent_section_id`, `subsection_number`, `temporal_status`, `source_chunk_id`.
- **Evidence Requirement:** Structural chunk text exhibiting distinct subsection demarcation.

#### Node Type 5: `CLAUSE`
- **Definition:** An alphanumeric clause, sub-clause, item, or proviso nested within a Section or Subsection (e.g., Section 3(2)(c)(ii)).
- **Canonical ID Pattern:** `clause:{act_id}-s{number}-{sub}-{clause}` (e.g., `clause:in-bda-2002-s3-2-c-ii`).
- **Mandatory Attributes:** `canonical_id`, `parent_id`, `clause_identifier`, `content_text`, `source_chunk_id`.
- **Evidence Requirement:** Structural chunk or clause-level text segmentation.

#### Node Type 6: `RULE`
- **Definition:** Subordinate legislation enacted by executive authority under statutory delegation (e.g., Patent Rules, 2003; Biological Diversity Rules, 2004).
- **Canonical ID Pattern:** `rule:{instrument_id}-r{number}` (e.g., `rule:in-bdr-2004-r14`, `rule:in-patrules-2003-r13`).
- **Mandatory Attributes:** `canonical_id`, `parent_instrument_id`, `rule_number`, `rule_title`, `temporal_status`, `source_chunk_id`.
- **Optional Attributes:** `enabling_section_ref`, `effective_from`, `effective_until`.
- **Evidence Requirement:** Subordinate legislation chunk in official corpus.

#### Node Type 7: `SUB_RULE`
- **Definition:** A numbered subordinate subdivision within a Rule (e.g., Rule 14(1)).
- **Canonical ID Pattern:** `subrule:{instrument_id}-r{number}({sub})` (e.g., `subrule:in-bdr-2004-r14(1)`).
- **Mandatory Attributes:** `canonical_id`, `parent_rule_id`, `sub_rule_number`, `source_chunk_id`.
- **Evidence Requirement:** Structural chunk text exhibiting sub-rule subdivision.

#### Node Type 8: `SCHEDULE`
- **Definition:** An annexure, table, or list attached to an Act or Rule providing prescribed lists, fees, forms, or recognized literature (e.g., First Schedule to Drugs & Cosmetics Act, 1940).
- **Canonical ID Pattern:** `sched:{instrument_id}-sched{number}` (e.g., `sched:in-dca-1940-sched1`).
- **Mandatory Attributes:** `canonical_id`, `parent_instrument_id`, `schedule_number`, `schedule_title`, `source_chunk_id`.
- **Evidence Requirement:** Structural chunk of type `Schedule`.

#### Node Type 9: `NOTIFICATION`
- **Definition:** An executive statutory order or notification published in the Official Gazette exercising delegated powers (e.g., commencement orders, S.O. notifications, amendments).
- **Canonical ID Pattern:** `notif:{authority}-{gazette_id}` (e.g., `notif:moefcc-so-2023-10-commence`).
- **Mandatory Attributes:** `canonical_id`, `gazette_number`, `issuing_authority`, `publication_date`, `effective_date`, `subject`, `source_doc_id`.
- **Evidence Requirement:** Official Gazette notification record in corpus.

#### Node Type 10: `GOVERNING_BODY`
- **Definition:** A statutory authority, statutory committee, board, controller, or regulatory agency established or empowered by law.
- **Canonical ID Pattern:** `body:{jurisdiction}-{acronym}` (e.g., `body:in-nba`, `body:in-sbb`, `body:in-cgpdtm`, `body:in-ayush`).
- **Mandatory Attributes:** `canonical_id`, `official_name`, `jurisdiction`, `statutory_basis_act_id`, `statutory_powers`.
- **Evidence Requirement:** Establishing section within an authoritative Act.

#### Node Type 11: `FORM`
- **Definition:** A standardized statutory application form or intimation template prescribed by Rules or Regulations (e.g., NBA Form I, Form 8, Patent Form 1).
- **Canonical ID Pattern:** `form:{instrument_id}-form{number}` (e.g., `form:in-bdr-2004-form1`, `form:in-bdr-2024-form8`).
- **Mandatory Attributes:** `canonical_id`, `prescribing_rule_id`, `form_number`, `purpose_description`, `statutory_fee_rule_ref`.
- **Evidence Requirement:** Rule schedule reproducing the prescribed statutory format.

#### Node Type 12: `CLASSICAL_TEXT`
- **Definition:** An authoritative classical Ayurvedic treatise recognized under the First Schedule of the Drugs and Cosmetics Act, 1940 (e.g., Charaka Samhita, Sushruta Samhita, Sharngadhara Samhita).
- **Canonical ID Pattern:** `text:{treatise_slug}` (e.g., `text:charaka-samhita`, `text:sharngadhara-samhita`).
- **Mandatory Attributes:** `canonical_id`, `sanskrit_name`, `transliterated_name`, `first_schedule_dca_entry_number`, `historical_period`.
- **Evidence Requirement:** Listing in the First Schedule to the Drugs and Cosmetics Act, 1940.

#### Node Type 13: `CLASSICAL_CHAPTER`
- **Definition:** A major section, book, or division (*Sthana* / *Khanda* / *Adhyaya*) of an authoritative classical treatise.
- **Canonical ID Pattern:** `chap:{treatise_slug}-{sthana}-{adhyaya}` (e.g., `chap:sharngadhara-samhita-madhyama-khanda-ch6`).
- **Mandatory Attributes:** `canonical_id`, `parent_text_id`, `sthana_name`, `adhyaya_number`, `chapter_title`.
- **Evidence Requirement:** Verified chapter demarcation in authenticated classical literature.

#### Node Type 14: `CLASSICAL_VERSE_OR_REFERENCE`
- **Definition:** A specific shloka, verse, or pinpoint reference detailing a formulation preparation, therapeutic indication, or botanical property.
- **Canonical ID Pattern:** `ref:{treatise_slug}-{sthana}-{adhyaya}-{verse_range}` (e.g., `ref:sharngadhara-samhita-mk-ch6-v12-14`).
- **Mandatory Attributes:** `canonical_id`, `parent_chapter_id`, `verse_numbers`, `devanagari_excerpt`, `pinpoint_citation`.
- **Evidence Requirement:** Classical treatise text or pharmacopoeial monograph citation.

#### Node Type 15: `FORMULATION`
- **Definition:** A standardized classical Ayurvedic formulation documented in official pharmacopoeial publications (e.g., Ayurvedic Formulary of India, Ayurvedic Pharmacopoeia of India).
- **Canonical ID Pattern:** `formulation:{monograph_id}` (e.g., `formulation:trikatu-churna`, `formulation:brahmi-ghrita`).
- **Mandatory Attributes:** `canonical_id`, `formulation_name_sanskrit`, `dosage_form`, `classical_source_treatise`, `pharmacopoeia_ref`, `page_number`, `source_chunk_id`.
- **Evidence Requirement:** Verified monograph in `ayurveda_classical_formulary_corpus`.

#### Node Type 16: `BOTANICAL_ENTITY`
- **Definition:** A medicinal plant taxon cataloged in the botanical entity governance registry with accepted scientific binomial and plant parts.
- **Canonical ID Pattern:** `botanical:{scientific_slug}` (e.g., `botanical:piper-nigrum`, `botanical:bacopa-monnieri`).
- **Mandatory Attributes:** `canonical_id`, `accepted_scientific_name`, `sanskrit_names`, `trade_names`, `plant_parts`, `is_ambiguous`, `candidate_species`.
- **Evidence Requirement:** Verified entry in `data/taxonomy/botanical_entities.json`.

#### Node Type 17: `JURISDICTION`
- **Definition:** Sovereign territorial legal authority governing statutory jurisdiction.
- **Canonical ID Pattern:** `jurisdiction:{iso_code}` (e.g., `jurisdiction:in`, `jurisdiction:intl`, `jurisdiction:wipo`).
- **Mandatory Attributes:** `canonical_id`, `territorial_name`, `iso_code`, `legal_system_category`.
- **Evidence Requirement:** Standard sovereign territorial ISO code.

---

## 3. Relationship Definitions (18 Canonical Stored Types + 1 Virtual Query Inverse)

Every stored relationship is strictly directional ($Source \xrightarrow{RELATIONSHIP} Target$) and governed by strict evidence criteria. Following Task 5.1.1 refinement:
1. **Canonical Amending Direction:** `AMENDS` ($AmendingEntity \xrightarrow{AMENDS} AmendedEntity$) is the single canonical stored relationship in `kg_edges`. Its reciprocal, `AMENDED_BY`, is resolved as a virtual query/traversal inverse mapping incoming `AMENDS` edges, preventing redundant reciprocal edges and contradictory state.
2. **Dedicated Temporal Attributes:** Pseudo-relationship `EFFECTIVE_FROM` is eliminated from the graph taxonomy. All statutory temporal boundaries (commencement, enactment, publication, substitution, repeal) are stored exclusively as validated attributes in `kg_temporal_validity`.

| ID | Relationship Name | Source Node Type | Target Node Type | Direction | Category | Required Documentary Evidence | Query Inverse |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **R01** | `HAS_SECTION` | `ACT` | `SECTION` | Directed | Statutory | Primary Act structural chapter/section hierarchy | `SECTION_OF` |
| **R02** | `HAS_SUBSECTION` | `SECTION` | `SUBSECTION` | Directed | Statutory | Section text containing numbered subsections | `SUBSECTION_OF` |
| **R03** | `HAS_CLAUSE` | `SECTION` / `SUBSECTION` | `CLAUSE` | Directed | Statutory | Provision text containing demarcated clauses/items | `CLAUSE_OF` |
| **R04** | `HAS_RULE` | `LEGAL_INSTRUMENT` | `RULE` | Directed | Statutory | Subordinate legislation body indexing rules | `RULE_OF` |
| **R05** | `HAS_SUB_RULE` | `RULE` | `SUB_RULE` | Directed | Statutory | Rule text containing numbered sub-rules | `SUB_RULE_OF` |
| **R06** | `HAS_SCHEDULE` | `ACT` / `RULE` | `SCHEDULE` | Directed | Statutory | Enactment containing designated schedules | `SCHEDULE_OF` |
| **R07** | `AMENDS` | `NOTIFICATION` / `ACT` | `SECTION` / `ACT` / `RULE` | Directed | Statutory Mod. | Specific amending clause ("In section 3 of...") | `AMENDED_BY` (Virtual) |
| **R08** | `IMPLEMENTED_BY` | `ACT` | `RULE` | Directed | Delegated Leg. | Statutory rule-making power provision (e.g., s.62 BDA) | `IMPLEMENTS` |
| **R09** | `ISSUED_BY` | `NOTIFICATION` / `FORM` | `GOVERNING_BODY` | Directed | Administrative | Official gazette signature block / issuing Ministry | `ISSUED` |
| **R10** | `GOVERNED_BY` | `BOTANICAL_ENTITY` / `FORMULATION` | `ACT` / `RULE` | Directed | Regulatory Scope| Statutory definitions (e.g., "biological resource" s.2c) | `GOVERNS` |
| **R11** | `ADMINISTERED_BY` | `ACT` / `RULE` / `FORM` | `GOVERNING_BODY` | Directed | Administrative | Establishing provision granting enforcement authority | `ADMINISTERS` |
| **R12** | `PRESCRIBES_FORM` | `SECTION` / `RULE` | `FORM` | Directed | Procedural | Subordinate rule text explicitly mandating form submission | `PRESCRIBED_BY` |
| **R13** | `REFERENCES` | Any Node | Any Node | Directed | Documentary | Direct textual citation or cross-reference in chunk | `REFERENCED_BY`|
| **R14** | `BELONGS_TO_TEXT` | `CLASSICAL_CHAPTER` / `FORMULATION` | `CLASSICAL_TEXT` | Directed | Textual Context | Pharmacopoeial monograph source treatise attribution | `CONTAINS_PART`|
| **R15** | `CONTAINS_FORMULATION` | `CLASSICAL_TEXT` / `CLASSICAL_CHAPTER`| `FORMULATION` | Directed | Pharmacopoeial | Classical treatise recipe chapter indexing formulation | `FORMULATION_IN`|
| **R16** | `CONTAINS_BOTANICAL_ENTITY`| `FORMULATION` | `BOTANICAL_ENTITY` | Directed | Compositional | Monograph Bill-of-Materials (BOM) ingredient table | `INGREDIENT_IN` |
| **R17** | `APPLIES_IN_JURISDICTION` | Any Legal Node | `JURISDICTION` | Directed | Territorial | Territorial extent provision (e.g., Section 1(2)) | `HAS_JURISDICTION_ENTITY`|
| **R18** | `SUPERSEDES` | `RULE` / `NOTIFICATION` / `SECTION` | `RULE` / `NOTIFICATION` / `SECTION` | Directed | Legislative Override| Express repeal or substitution clause in subsequent act | `SUPERSEDED_BY`|

*Note: Virtual Query Inverses (such as `AMENDED_BY`) are resolved dynamically at the traversal query layer by scanning incoming edges, and are never stored as duplicate reciprocal rows in `kg_edges`.*

---

## 4. Edge Schema & Mandatory Properties

Every edge instance stored in the graph must conform to the following schema:

```json
{
  "edge_id": "edge:in-bda-2002-s3-implemented-by-bdr-2004-r14",
  "relationship_type": "IMPLEMENTED_BY",
  "source_id": "sec:in-bda-2002-s3",
  "target_id": "rule:in-bdr-2004-r14",
  "category": "STATUTORY",
  "is_directional": true,
  "provenance": {
    "corpus_document_id": "doc-biological_diversity_rules_2004",
    "source_chunk_id": "doc-bdr-2004_chunk_0018",
    "document_sha256": "4b6c3e...",
    "pinpoint_citation": "Rule 14(1), Biological Diversity Rules, 2004",
    "extraction_method": "DETERMINISTIC_PARSED",
    "verification_status": "VERIFIED",
    "audited_by": "statutory_parser_v1"
  },
  "temporal": {
    "effective_from": "2004-04-15",
    "effective_until": null,
    "status": "ACTIVE"
  },
  "confidence": {
    "tier": "STATUTORY_CERTAINTY",
    "score": 1.0,
    "notes": "Express delegation under Section 62 read with Section 3"
  }
}
```

---

## 5. Domain & Range Integrity Constraints

To prevent nonsensical or corrupted graph connections, the following logical invariants are enforced:

1. **Hierarchy Acyclicity:**
   - The structural relationships `HAS_SECTION`, `HAS_SUBSECTION`, `HAS_CLAUSE`, `HAS_RULE`, `HAS_SUB_RULE`, `BELONGS_TO_TEXT` must be **strictly acyclic directed trees** (DAGs). No section may contain its parent Act.
2. **Jurisdiction Boundary Firewall:**
   - An edge of type `HAS_SECTION`, `HAS_RULE`, `AMENDS`, `IMPLEMENTED_BY`, or `ADMINISTERED_BY` must have source and target nodes belonging to the **same sovereign jurisdiction**. A cross-border connection (e.g., between an Indian Act and an international treaty) can only be instantiated as `REFERENCES` (Documentary) or via a comparative mapping node.
3. **Evidence Requirement for Amendment:**
   - An `AMENDS` relationship is strictly invalid without a verifiable `source_chunk_id` containing statutory amending language ("shall be substituted", "shall be inserted", "shall be omitted").
4. **Botanical Ambiguity Flag Propagation:**
   - If a `BOTANICAL_ENTITY` has `is_ambiguous = true`, any `CONTAINS_BOTANICAL_ENTITY` edge connecting that entity to a `FORMULATION` must carry an `ambiguity_warning = true` flag with the candidate species IDs preserved.
5. **No Dangling Edges:**
   - Both `source_id` and `target_id` must resolve to existing records in the node registry. Edges with unresolved targets must be routed to the quarantine staging store.

---

## 6. Point-in-Time Temporal Tri-State Semantics (`evaluate_temporal_status`)

Following Task 5.1.2 audit, temporal validity is formalized into a strict **tri-state evaluation outcome**:
- `ACTIVE`: Affirmative evidence proves the provision was commenced, operative, and in force on the evaluation date.
- `INACTIVE`: Affirmative evidence proves the provision was NOT in force on the evaluation date (prior to known commencement, after repeal, after supersession, or after substitution).
- `UNKNOWN`: Evidentiary uncertainty, missing temporal record, uncommenced enactment without gazetted commencement notification, or conflicting boundary dates. Safe abstention applies; the system never asserts unproven non-existence.

### 6.1 Statutory Decision Matrix

| Statutory Lifecycle Scenario | Practical Legal Example | `evaluate_temporal_status()` Outcome | Compatibility Wrapper `is_active_as_of()` |
| :--- | :--- | :--- | :--- |
| **Commenced and in force** | BDA 2002 Section 3 evaluated on 2020-01-01 | `ACTIVE` | `True` |
| **Before known commencement** | BDA Amendment Act 2023 evaluated on 2020-01-01 | `INACTIVE` | `False` |
| **After known repeal** | DCA provision repealed in 2020 evaluated in 2024 | `INACTIVE` | `False` |
| **Before known repeal** | DCA provision repealed in 2020 evaluated in 2015 | `ACTIVE` | `True` |
| **Unknown commencement** | Enacted statute without gazetted commencement | `UNKNOWN` | `False` (Abstains) |
| **Conflicting evidence** | Boundary contradiction (`effective_until < effective_from`) | `UNKNOWN` | `False` (Abstains) |
| **Missing temporal record** | Node lacks record in `kg_temporal_validity` | `UNKNOWN` | `False` (Abstains) |
| **Superseded rule (predecessor)** | BDR 2004 Rule 14 evaluated after 2024 rules enacted | `INACTIVE` | `False` |
| **Superseded rule (successor)** | BDR 2024 Rule 14 evaluated after 2024 commencement | `ACTIVE` | `True` |
| **Parent Act with amended Section** | BDA 2002 parent Act evaluated in 2024 | `ACTIVE` | `True` |

> [!WARNING]
> **Prohibition Against Conflating UNKNOWN and INACTIVE in Legal Synthesis:**  
> The boolean wrapper `is_active_as_of()` is retained solely for legacy callers. Legal RAG synthesis, ABS assessments, and prior-art search must query `evaluate_temporal_status()` directly to avoid presenting evidentiary gaps as definitive legal invalidity.

---

## 7. Extraction Layer Mapping & Canonical Resolution (Task 5.2 Operational Baseline)

Following Task 5.2 implementation, the ontology extraction layer enforces:
1. **Deterministic Canonical Addressing:**
   - Primary Acts: `act:{jurisdiction}-{shortname}-{year}` (e.g., `act:in-patents-1970`, `act:in-bda-2002`)
   - Operative Sections: `sec:{parent_core}-s{number}` (e.g., `sec:in-patents-1970-s3`, `sec:in-bda-2002-s3`)
   - Subordinate Rules: `rule:{instrument_core}-r{number}` (e.g., `rule:bd-rules-2024-r14`, `rule:drugs-rules-1945-r153`)
   - Nested Clauses: `clause:{parent_core}-{clause_label}` (e.g., `clause:in-bda-2023-s3-i`)
   - Prescribed Forms: `form:{instrument_core}-form{number}` (e.g., `form:bd-rules-2024-form1`)
   - Statutory Authorities: `body:{jurisdiction}-{acronym}` (e.g., `body:in-nba`, `body:in-cgpdtm`)
   - Classical Formulations: `formulation:{slug}` (e.g., `formulation:brahmi-ghrita`)
   - Botanical Taxa: `botanical:{slug}` (e.g., `botanical:brahmi`)
2. **Multi-Chunk Provision Resolution:**
   - Multiple structural chunks describing the same statutory provision (e.g. multi-part rules or continuation paragraphs) resolve deterministically to a single canonical node in `kg_nodes` while aggregating all source chunk references and cryptographic page pinpoints.
3. **Botanical Ambiguity Flag Propagation:**
   - Multi-species classical taxa (*Brahmi*, *Shankhapushpi*, *Daruharidra*, *Vidanga*, *Pashanabheda*) are preserved with candidate species lists; ingredient edges carry explicit `AMBIGUITY_WARNING` notes and `DOCUMENTARY_INFERRED` confidence.
4. **Staging Boundary Isolation:**
   - All extracted entities and relationships are staged in `data/graph/staging/extraction/` as candidate records. Zero real records enter `legal_kg.db` prior to Task 5.3 approval.


