# IP-SAKTI Sahayak: System Architecture

## 1. Architectural Overview & Philosophy

The architectural design of **IP-SAKTI Sahayak** prioritizes **verifiability, legal grounding, traceability, and safe abstention**. In legal, traditional knowledge, and regulatory domains—particularly where biological resources and medical formulations intersect—hallucinations present critical compliance risks.

The design philosophy follows a disciplined progression:
$$\text{Simple} \longrightarrow \text{Working} \longrightarrow \text{Tested} \longrightarrow \text{Documented} \longrightarrow \text{Improved}$$

Complex agentic loops, autonomous multi-turn reasoning chains, and dynamic tool-use patterns are deliberately deferred until the foundational Retrieval-Augmented Generation (RAG) pipeline achieves verifiable citation fidelity, semantic claim grounding, and reliable safe abstention.

---

## 2. Core MVP Retrieval-Augmented Generation (RAG) Pipeline

The Phase 1 MVP implements a **controlled, inspectable RAG pipeline**:

```mermaid
flowchart TD
    UQ[User Query] --> QP[Query Processing & Entity Framing]
    QP --> JD[Jurisdiction Determination<br/>User Selection / Inferred / Clarification Prompt]
    JD --> DR[Document Retrieval<br/>Filtered by Strict Jurisdiction Boundary]
    DR --> RC[Extracted Chunks & Structural Metadata]
    RC --> RR[Reranker / Authority & Relevance Filtering]
    RR --> CC[Context Construction<br/>Grounding Constraints & Source Attribution]
    CC --> LLM[LLM Generation]
    LLM --> DA[Draft Answer]
    DA --> CE[Claim Extraction & Claim-to-Evidence Alignment]
    CE --> CV[Citation Verification & Metadata Parity Check]
    CV --> ECI[Evidence / Confidence & Safety Evaluation]
    ECI --> FA[Final Answer with Grounded Citations & Disclaimer]
    ECI -. Insufficient Evidence / Ambiguity .-> SA[Safe Abstention / Clarification Prompt]
```

### Pipeline Stages

1. **User Query Intake & Jurisdiction Determination:**
   - **Explicit User-Selected Jurisdiction:** User explicitly selects either `INDIA` or `INTERNATIONAL`.
   - **Inferred Jurisdiction:** If unselected, the system infers jurisdiction only when query terminology is unambiguous (e.g., explicit reference to the Indian Patents Act, 1970 or the Nagoya Protocol).
   - **Clarification Trigger:** When the jurisdictional context is ambiguous or unspecified and cannot be inferred with certainty, the system halts retrieval and requests clarification rather than defaulting.
   - **Strict Context Boundary:** Retrieval contexts for Indian domestic law and International regimes are strictly partitioned to eliminate cross-jurisdictional conflation.
2. **Query Processing:** Cleans and normalizes query text; extracts key legal, statutory, and botanical entities (e.g., botanical source names, classical Samhita references, patent claim concepts).
3. **Document Retrieval:** Queries indexed knowledge base chunks strictly filtered by the resolved jurisdiction and applicable sub-domains.
4. **Relevant Chunks & Reranking:** Computes relevance scores; drops chunks falling below relevance thresholds; explicitly prioritizes primary authoritative texts (Acts, Gazettes, Rules) over secondary guidelines and commentaries.
5. **Context Construction:** Assembles retrieved chunks along with structured provenance metadata into a constrained system prompt enforcing strict non-fabrication.
6. **LLM Generation:** Produces an initial **Draft Answer** grounded in the constructed context.
7. **Two-Tier Verification (Claim-Evidence & Citation):**
   - *Claim Extraction & Claim-to-Evidence Alignment:* Extracts atomic factual/legal assertions from the draft answer and verifies that each claim is semantically entailed by the retrieved evidence.
   - *Citation Verification:* Validates that every cited statutory reference matches the exact metadata identifiers of the retrieved chunks.
8. **Evidence / Confidence Indicator & Safety Evaluation:** Evaluates multi-factor evidentiary support to assign an **evidence/confidence indicator** (`High`, `Medium`, `Low`, or trigger `Safe Abstention`).
9. **Final Output Formatting:** Assembles the verified answer, formatted statutory citations, the evidence indicator, and the mandatory non-legal-advice disclaimer.

---

## 3. Knowledge Corpus Management & Legal Document Versioning

The system's integrity relies entirely on the provenance, freshness, and temporal validity of the underlying corpus. Legal texts undergo frequent statutory amendments, state-level rule revisions, and gazetted notifications.

### Legal Document Versioning Architecture

To support historical analysis and ensure current applicability, the corpus architecture models both current and superseded legal instruments:

- **`document_id`:** Canonical identifier representing the underlying legal instrument across all amendments (e.g., `"act-patents-1970"`).
- **`version_id`:** Unique identifier for a specific temporal enactment or amendment state (e.g., `"patents-act-1970-amendment-2024"`).
- **`parent_version_id`:** Pointer to the preceding version, establishing an unbroken statutory amendment lineage.
- **`effective_from` & `effective_until`:** Explicit temporal boundaries defining when a version had legal force. Current laws have an open-ended `effective_until: null`.
- **`status`:** Explicit validity state (`Active`, `Amended`, `Superseded`, `Repealed`, `Pending`).
- **`source_snapshot` & `snapshot_hash`:** Cryptographic provenance verifying the raw ingested government publication.

### Metadata Schema Specification

Each structural legal chunk retains the following structured metadata:

| Field | Type | Description | Example |
| :--- | :--- | :--- | :--- |
| `document_id` | String | Canonical document identifier | `"act-patents-1970"` |
| `version_id` | String | Specific amendment state identifier | `"patents-act-1970-v2024"` |
| `parent_version_id`| String (Nullable)| Immediate ancestor version identifier | `"patents-act-1970-v2016"` |
| `title` | String | Official title of document | `"The Patents Act, 1970"` |
| `authority` | String | Issuing statutory authority | `"Ministry of Commerce and Industry / IPO"` |
| `jurisdiction` | Enum | Geographic/regulatory jurisdiction | `"INDIA"` or `"INTERNATIONAL"` |
| `document_type` | Enum | Statutory classification | `Statute`, `Rule`, `Regulation`, `Notification`, `Guideline`, `Treaty` |
| `section_ref` | String | Specific structural reference | `"Section 3(p)"`, `"Rule 12B"`, `"Article 15"` |
| `effective_from` | ISO Date | Date coming into statutory force | `"1972-04-20"` (or amendment date) |
| `effective_until` | ISO Date (Nullable)| Date superseded/repealed (`null` if active)| `null` |
| `status` | Enum | Enactment / validity state | `Active`, `Amended`, `Superseded`, `Repealed`, `Pending` |
| `source_url` | String (URI) | Canonical government / official registry URL | `"https://ipindia.gov.in/..."` |
| `source_snapshot` | String | File pointer to raw archived source text | `"snapshots/in/patents_act_1970_v2024.pdf"` |
| `snapshot_hash` | String | Cryptographic SHA-256 hash of raw snapshot | `"e3b0c44298fc1c149afbf4c8996fb924..."` |
| `retrieval_date` | ISO Date | Ingestion / snapshot timestamp | `"2026-10-02"` |
| `applicable_domain`| Array[Enum] | Sub-domains covered | `["IPR", "Traditional Knowledge", "Patents"]` |

### Structural Legal Chunking Invariants

- **Hierarchical Structural Splitting:** Legal texts must be segmented strictly along legal boundaries (Part $\rightarrow$ Chapter $\rightarrow$ Section $\rightarrow$ Sub-section $\rightarrow$ Proviso/Explanation). Fixed-token window chunking is strictly prohibited for statutory texts.
- **Context Injection:** Sub-clauses, exceptions, and provisos inherit their parent Section, Act title, and effective dates in their metadata envelope to prevent isolated misinterpretations.

---

## 4. Verification Architecture: Claim Alignment vs. Citation Verification

A central architectural requirement of **IP-SAKTI Sahayak** is the explicit separation of **Citation Verification** from **Claim-Evidence Verification**.

> [!IMPORTANT]
> **Core Architectural Principle:**
> A citation can be completely genuine (pointing to a real Act and Section) while the accompanying generated claim is unsupported, legally overbroad, or incorrectly interpreted.
>
> *Example:* An LLM may accurately cite *"The Patents Act, 1970, Section 3(p)"* but assert that *"Ayurvedic classical formulations can be patented if packaged in modern capsule form."* Here, the citation exists, but the substantive claim directly contradicts the statutory evidence.

To resolve this, the architecture specifies an explicit post-generation verification sequence:

$$\text{Draft Answer} \longrightarrow \text{Claim Extraction} \longrightarrow \text{Claim-to-Evidence Alignment} \longrightarrow \text{Citation Verification} \longrightarrow \text{Safety / Abstention} \longrightarrow \text{Final Answer}$$

### Verification Pipeline Components

1. **Claim Extraction:**
   Decomposes the LLM's draft answer into discrete, testable atomic factual and legal propositions.
2. **Claim-to-Evidence Alignment:**
   Evaluates each extracted proposition against the retrieved source chunks to verify semantic entailment, ensuring claims do not overstate, generalize, or invert the statutory text.
3. **Citation Verification:**
   Cross-references each cited statutory reference (`[Ref: <document_id> | <section_ref> | <version_id>]`) against the retrieved chunk metadata IDs. Unbacked citations are flagged.
4. **Safety & Abstention Gate:**
   If ungrounded claims or invalid citations are detected, the response is rejected or flagged for safe abstention.

*(Note: In Phase 1 MVP, verification will begin with inspectable rule-based context checks and citation matching, structured so that advanced claim extraction models can be incorporated without pipeline redesign.)*

---

## 5. Evidence / Confidence Indicator & Safe Abstention Logic

Rather than relying on uncalibrated numerical confidence scores, the architecture defines a qualitative **evidence/confidence indicator** (`High`, `Medium`, `Low`, or `Abstain`).

### Evidentiary Evaluation Factors

The eventual calibrated indicator will assess:
1. **Source Authority:** Primary statutory text (Act/Rule) vs. executive guideline vs. secondary informational material.
2. **Retrieval Relevance:** Semantic density and lexical alignment between query concepts and retrieved legal chunks.
3. **Claim Coverage:** Proportion of generated claims directly supported by retrieved evidence.
4. **Source Freshness & Status:** Confirmation that relied-upon provisions have `status: "Active"` and valid temporal ranges (`effective_from` $\le \text{current} <$ `effective_until`).
5. **Jurisdiction Match:** Absolute alignment between user jurisdictional context and source jurisdiction.
6. **Source Agreement:** Absence of internal contradictions or unsettled judicial divergence within retrieved materials.

*Empirical calibration and numerical thresholding are deferred until rigorous evaluation benchmarks are conducted.*

### Safe Abstention Triggers

The system automatically abstains from generating substantive guidance when:
- Retrieved evidence fails to cover core elements of the query.
- Jurisdiction is ambiguous and unresolved after query evaluation.
- Relevant legal sources represent actively contested, unresolved interpretations.
- The inquiry requires individualized legal representation, contract drafting, or active litigation strategy.

---

## 6. Conceptual Domain Separation: Section 3(p) vs. TKDL

The architecture explicitly establishes the distinct but complementary relationship between **Section 3(p)** and the **Traditional Knowledge Digital Library (TKDL)**:

- **Section 3(p) of the Patents Act, 1970:**
  A substantive **statutory patentability exclusion** under Indian patent law. It legally bars the grant of patents for inventions that are, in effect, traditional knowledge or an aggregation or duplication of known properties of traditionally known components.
- **Traditional Knowledge Digital Library (TKDL):**
  An authoritative **defensive documentation and prior-art repository**. It translates and codifies public-domain classical Ayurvedic (and other AYUSH) texts into searchable international patent classifications, allowing patent examiners to verify existing prior art.

### Relationship:
TKDL serves as the primary **evidentiary prior-art resource** used by patent examiners (in India and internationally) to establish anticipation and raise legal rejections under statutory provisions including **Section 3(p)**. They must not be conflated in retrieval tags or system guidance.

---

## 7. Evolution Roadmap (Phased Architecture)

```
Phase 1 (Current Target): Controlled, Inspectable Linear RAG Pipeline
   ├── India-Focused Curated Corpus with Versioning Metadata
   ├── Strict Vector & Structural Retrieval
   ├── Citation Verification & Preliminary Claim Alignment Architecture
   └── Multi-Factor Evidence / Confidence Indication & Safe Abstention

Phase 2: Product & Formulation Classifier
   ├── Classical vs Proprietary vs Phytopharmaceutical vs Ayurveda Aahar
   └── Dynamic Domain & Category Weighting

Phase 3: Dual-Jurisdiction Router
   ├── India vs International Context Partitioning
   └── Interactive Clarification for Ambiguous Jurisdictions

Phase 4: ABS & Traditional Knowledge Domain Modules
   ├── National Biodiversity Authority (NBA) Statutory Form Matrix (Forms I–IV)
   ├── Section 3(p) Patentability Statutory Guidance
   └── TKDL Prior-Art Guidance & Classical Source Disclosures

Phase 5: Legal Knowledge Graph
   └── Graph-augmented linking of Sections, Rules, Schedules, and Classical Books

Phase 6: Multi-Source Agentic Orchestration
   └── Controlled multi-step retrieval across disjoint registries

Phase 7: Multilingual & Bhashini Voice Interface
   └── Indic language translation and speech pipeline

Phase 8: Deployment, Hardening & Empirical Benchmark Evaluation
```
