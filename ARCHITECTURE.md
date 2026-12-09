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

1. **User Query Intake & Jurisdiction Routing (`JurisdictionMode`):**
   - **Tri-State Jurisdictional Routing:** Supports explicit selection of `INDIA`, `INTERNATIONAL`, or `COMPARATIVE` (ADR-008).
   - **Strict Context Boundaries:** In `INDIA` mode, retrieval queries exclusively Indian domestic statutory enactments, gazettes, and rules. In `INTERNATIONAL` mode, retrieval queries exclusively multilateral treaties (TRIPS, CBD, Nagoya Protocol, WIPO GRATK) and supported foreign regulatory frameworks.
   - **Coordinated Dual-Retrieval for Comparative Analysis:** In `COMPARATIVE` mode, the system executes two independent retrieval legs (one for India, one for International), reranks them within their respective legal hierarchies, and prevents domestic provisions from displacing international instruments.
   - **Fail-Closed Boundary Guards:** Every candidate chunk passes through `LegalRetriever.enforce_boundary_guard` before and after reranking. Chunks with missing, invalid, or contrary jurisdiction tags are dropped immediately. Hard vector metadata filters prevent prompt-injection query overrides.
   - **Clarification / Safe Abstention Trigger:** When jurisdiction is omitted, the system immediately returns safe clarification requiring explicit selection rather than guessing or silently defaulting to comparative mode.
2. **Query Processing & Framing:** Cleans and normalizes query text; extracts key legal, statutory, and botanical entities (e.g., botanical source names, classical Samhita references, patent claim concepts) via `QueryFramer`.
3. **Document Retrieval:** Queries indexed knowledge base chunks strictly filtered by the resolved jurisdiction and applicable sub-domains.
4. **Authority-Aware Reranking:** Computes relevance scores and applies statutory hierarchy bonuses:
   - *Indian Law:* Acts (+0.02), subordinate rules, institutional provisions, and category-conditioned soft boosts (+0.05 to +0.08) for verified Ayurvedic product categories.
   - *International Law:* Binding multilateral treaties (+0.05) prioritized over diplomatic conference drafts (+0.02); article specificity matching (+0.08); strictly zero application of Indian formulation category boosts to international instruments.
5. **Context Construction & Comparative Partitioning:** Assembles retrieved chunks along with structured provenance metadata into a constrained system prompt. In `COMPARATIVE` mode, candidates are strictly partitioned into Indian Domestic vs. International Instrument sections.
6. **LLM Generation:** Produces an initial **Draft Answer** grounded in the constructed context.
7. **Two-Tier Verification (Claim-Evidence & Citation):**
   - *Claim Extraction & Claim-to-Evidence Alignment:* Extracts atomic factual/legal assertions from the draft answer and verifies that each claim is semantically entailed by the retrieved evidence.
   - *Citation Verification:* Validates that every cited statutory reference matches the exact metadata identifiers of the retrieved chunks, populating source jurisdiction and legal context.
8. **Evidence / Confidence Indicator & Safety Evaluation:** Evaluates multi-factor evidentiary support to assign an **evidence/confidence indicator** (`High`, `Medium`, `Low`, or trigger `Safe Abstention`). In comparative mode, gaps on either side are explicitly reported while calibrating the evidence indicator.
9. **Final Output Formatting:** Assembles the verified answer, formatted statutory citations, the evidence indicator, comparative breakdown metrics, and the mandatory non-legal-advice disclaimer.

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

## 4. Verification Architecture: Citation Verification vs. Claim Alignment vs. Legal Correctness

A central architectural invariant of **IP-SAKTI Sahayak** is the explicit tripartite separation of:
1. **Citation Verification (Provenance & Pinpoint Identity)**
2. **Claim-to-Evidence Alignment (Entailment & Boundary Safety)**
3. **Statutory Legal Correctness (Adjudication & Legal Counsel)**

> [!IMPORTANT]
> **Core Architectural Triad:**
> - **Citation Verification** answers: *"Did the generated text cite an authentic, retrieved source chunk with valid structural pinpoints and matching metadata?"*
> - **Claim-Evidence Alignment** answers: *"Is the asserted proposition semantically entailed by that retrieved text without logical, factual, or cross-jurisdictional contradiction?"*
> - **Legal Correctness** answers: *"Is this assertion enforceable and authoritative under governing statutory law in formal legal or patent proceedings?"*
> 
> Passing citation verification and claim alignment confirms evidentiary grounding and absence of hallucination. It does **NOT** guarantee substantive legal correctness or substitute for authorized legal practitioners. IP-SAKTI Sahayak is an informational research aid and explicitly disclaims providing legal advice or guaranteed legal correctness (ADR-009).

To enforce this, the post-generation verification sequence proceeds linearly:

$$\text{Draft Answer} \longrightarrow \text{Claim Extraction} \longrightarrow \text{Claim-to-Evidence Alignment} \longrightarrow \text{Citation Verification} \longrightarrow \text{Safety / Abstention} \longrightarrow \text{Final Answer}$$

### Verification Pipeline Components

1. **Claim Extraction:**
   Decomposes the draft answer into discrete, testable atomic factual and legal propositions via `ClaimAlignmentVerifier`.
2. **Multi-Jurisdiction Claim-to-Evidence Alignment:**
   Evaluates each extracted proposition against retrieved source chunks:
   - *Territoriality Guard:* Detects when domestic Indian statutory provisions (e.g., Section 3(p), Biological Diversity Act Section 6) are improperly generalized to govern foreign patent offices (USPTO, EPO) or international jurisdictions.
   - *Treaty Standard Guard:* Detects when multilateral treaties (TRIPS, CBD, Nagoya Protocol, WIPO) are asserted as directly granting national Indian patents or directly issuing domestic regulatory titles.
   - *Foreign Regulatory Confinement:* Detects when foreign or regional guidance (US FDA botanical guidance, EU Directive 2004/24/EC) is presented as mandatory domestic Indian law.
   - *Comparative Mode Partitioning:* In `COMPARATIVE` mode, domestic claims are evaluated strictly against Indian evidence, and international claims strictly against international evidence. Cross-regime evidence alone cannot support a claim in another legal regime. If one side lacks evidence, comparative assertions are flagged as partially supported and the gap is reported.
3. **Structural Pinpoint & Metadata Citation Verification:**
   Cross-references each cited reference (`[Ref: <document_id> | <section_ref> | <version_id> | <jurisdiction>]`) via `CitationVerifier`:
   - *Structural Pinpoint Validation:* Deconstructs references into structural kind (`article`, `section`, `rule`, `schedule`), primary number, and sub-pinpoint. Prevents naive substring collisions (e.g., `Article 2` matching `Article 27`, or `Section 3` matching `Section 33`). Verifies paragraph/clause pinpoints against chunk metadata or chunk text content.
   - *Document & Jurisdiction Parity:* Verifies document identity and catches explicit tag jurisdiction mismatches.
   - *Audit Trail:* Emits structured mismatches (`document_identity_mismatch`, `pinpoint_mismatch`, `jurisdiction_mismatch`, `malformed_metadata`).
4. **Safety & Abstention Gate:**
   If ungrounded claims, statutory contradictions, or invalid citations are detected, `SafeAbstentionService` safely halts substantive output and reports the exact evidentiary or jurisdictional failure reason.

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

Phase 4: ABS, Traditional Knowledge & Prior-Art Assistance (PROPOSED — See PHASE4_ARCHITECTURE_PROPOSAL.md)
   ├── National Biodiversity Authority (NBA) Statutory Form Matrix (Forms I–IV)
   ├── Section 3(p) Patentability Statutory Guidance & IPO Examination Guidelines
   ├── Classical Source Disclosures (API/AFI & First Schedule Treatises; Excluding Restricted TKDL Database)
   └── Multi-Tier Prior-Art Evidentiary Matcher & Botanical Synonym Normalizer

Phase 5: Legal Knowledge Graph
   └── Graph-augmented linking of Sections, Rules, Schedules, and Classical Books

Phase 6: Multi-Source Agentic Orchestration
   └── Controlled multi-step retrieval across disjoint registries

Phase 7: Multilingual & Bhashini Voice Interface
   └── Indic language translation and speech pipeline

Phase 8: Deployment, Hardening & Empirical Benchmark Evaluation
```

---

## 8. Multi-Jurisdiction Web UI Architecture (Phase 3)

The web user interface is implemented as a responsive single-page application (React + Vite) designed for transparent, citation-grounded legal research across Indian domestic law, international multilateral treaties, and comparative cross-jurisdictional inquiries:

1. **Explicit Tri-State Jurisdiction Switcher (`JurisdictionSelector.jsx`):**
   - Implements accessible segmented radio controls (`INDIA`, `INTERNATIONAL`, `COMPARATIVE`) with keyboard navigation and active state indicators.
   - The selected legal context is explicit and never silently overridden or altered based on query keywords.
   - Provides descriptive territorial boundary banners informing users of the exact scope of retrieval.

2. **Per-Message Historical Provenance:**
   - User and assistant messages in the chat stream retain the jurisdiction context under which they were queried.
   - Switching jurisdiction modes updates future inquiries without retroactively relabeling or misrepresenting historical responses.

3. **Context-Conditioned Inquiries & Dynamic Placeholders:**
   - Example prompt chips dynamically adapt to the active jurisdiction:
     - `INDIA`: Section 3(p) TK bar, NBA Section 6 approvals, First Schedule classical texts, Rule 158B licensing.
     - `INTERNATIONAL`: TRIPS Article 27 patentable subject matter, CBD Article 15 PIC, Nagoya Protocol ABS, WIPO GRATK Treaty mandatory disclosure.
     - `COMPARATIVE`: Cross-cutting analyses comparing domestic statutory provisions against international frameworks.
   - Preserves seamless interoperability with the Phase 2 Formulation Classifier (`ClassificationWizard.jsx`).

4. **Partitioned Comparative Guidance View (`MessageItem.jsx`):**
   - For `COMPARATIVE` inquiries, the UI cleanly parses and presents guidance in three distinct cards:
     - *Indian Domestic Statutory Position* (green/emerald accent)
     - *International Legal Frameworks & Treaties* (blue/navy accent)
     - *Comparative Observations & Jurisdictional Boundaries* (purple/violet accent)
   - Discloses chunk retrieval metrics and surfaces prominent amber callouts whenever an evidentiary gap is detected on either side.

5. **Multi-Jurisdiction Citation & Provenance Cards (`CitationCard.jsx`):**
   - Displays canonical document IDs, section/article pinpoints, and issuing authorities.
   - Color-codes origin jurisdiction badges (`INDIA` vs `INTERNATIONAL`) and displays legal context descriptors.
   - Links to verified canonical external sources (`rel="noopener noreferrer"`) or explicitly identifies local corpus verification when external links are unmapped.

---

## 9. Evaluation & Multi-Jurisdictional Benchmarking Engine (Phase 3)

The evaluation architecture (`backend/app/services/evaluation/evaluator.py`) provides an automated, reproducible benchmarking harness spanning 60 curated legal queries across `INDIA`, `INTERNATIONAL`, and `COMPARATIVE` modes:

1. **Multi-Jurisdictional Ground Truth Dataset (`data/eval/benchmark_dataset.json`):**
   - 32 India MVP queries (`BM-01` to `BM-32` preserved from Phase 1 baseline).
   - 16 International queries (`BM-INT-01` to `BM-INT-16`) covering WTO TRIPS, UN CBD, Nagoya Protocol, WIPO GRATK Treaty, cataloged regulatory gaps, and safe abstention.
   - 12 Comparative queries (`BM-COMP-01` to `BM-COMP-12`) requiring independent statutory and treaty grounding.

2. **Retrieval & Ranking Evaluation Metrics:**
   - **Recall@1, Recall@5, Recall@10:** Measures the proportion of queries where at least one expected legal authority is retrieved within the top $k$ candidates.
   - **Mean Reciprocal Rank (MRR):** Calculates the average reciprocal rank of the first relevant legal authority:
     $$\text{MRR} = \frac{1}{|Q|} \sum_{i=1}^{|Q|} \frac{1}{\text{rank}_i}$$

3. **Comparative Partition & Dual-Coverage Evaluation:**
   - For `COMPARATIVE` queries, the evaluator decouples verification:
     - `expected_india_section_ref` is verified strictly against Indian retrieved evidence.
     - `expected_intl_section_ref` is verified strictly against international retrieved evidence.
   - Reports independent domestic recall, international recall, and `dual_partition_coverage` rate.

4. **Automated Cross-Jurisdiction Contamination Auditing:**
   - Traverses all retrieved chunks and emitted citations for each query to detect jurisdiction leaks:
     - In `INDIA` mode, flags any chunk or citation tagged `jurisdiction != "INDIA"`.
     - In `INTERNATIONAL` mode, flags any chunk or citation tagged `jurisdiction != "INTERNATIONAL"`.
     - In `COMPARATIVE` mode, verifies that domestic citations trace exclusively to Indian chunks and international citations trace exclusively to international chunks.
   - Computes empirical `contamination_rate` and records affected query IDs.

5. **Citation Provenance & Safe Abstention Fidelity:**
   - **Citation Provenance:** Confirms that 100% of generated citations resolve to verified corpus documents with accurate pinpoint references. Distinguishes citation identity validation from legal advice or statutory compliance.
   - **Safe Abstention Fidelity:** Computes True Positive Abstention Rate (correctly withholding guidance on out-of-domain queries or unindexed regulatory regimes) and False Abstention Rate (improperly abstaining on grounded questions).

---

## 10. Classical Formulation & Traditional Knowledge Architecture (Phase 4)

In accordance with ADR-011 and Task 4.3, the system implements a controlled, partitioned classical formulation retrieval pipeline:

```
                            Client Request
                                  │
                                  ▼
                    ┌───────────────────────────┐
                    │  ClassicalRetrievalGuard  │
                    └─────────────┬─────────────┘
                                  │
         ┌────────────────────────┼────────────────────────┐
         ▼                        ▼                        ▼
  [TKDL Boundary]        [Clinical Safety]       [Statutory Legal Boundary]
  - Absolute exclusion   - No treatment advice   - Isolated to classical
  - Non-disclosure       - No cure/dosage claims - No legal chunks in API
         │                        │                        │
         └────────────────────────┼────────────────────────┘
                                  │ (Passed)
                                  ▼
                    ┌───────────────────────────┐
                    │ ClassicalQueryClassifier  │
                    └─────────────┬─────────────┘
                                  │
                 ┌────────────────┴────────────────┐
                 ▼                                 ▼
      [Entity & Alias Match]              [Canonical Intent]
      - 7 Approved Formulations           - FORMULATION_LOOKUP
      - Candidate Name Extraction         - INGREDIENT_SEARCH
                                          - COMPOSITION_RETRIEVAL
                                          - CLASSICAL_SOURCE_LOOKUP
                                          - FORMULATION_COMPARISON
                                  │
                                  ▼
                    ┌───────────────────────────┐
                    │ BotanicalEntityGovernance │
                    └─────────────┬─────────────┘
                                  │
                 ┌────────────────┴────────────────┐
                 ▼                                 ▼
      [Unambiguous Taxon]               [Multi-Species Ambiguity]
      - Canonical Binomial Mapping      - Trigger Clarification (Brahmi, etc.)
                                  │
                                  ▼
         ┌─────────────────────────────────────────────────┐
         │ ayurveda_classical_formulary_corpus (ChromaDB)  │
         │ Staging Store (approved_formulations.json)      │
         └────────────────────────┬────────────────────────┘
                                  │
                 ┌────────────────┴────────────────┐
                 ▼                                 ▼
      [IngredientMatcher / Comparator]    [ClassicalCitationFormatter]
      - Common/different ingredients     - Drugs & Cosmetics First Schedule
      - Proportions & plant parts        - PCIM&H API Volume/Page provenance
                                  │
                                  ▼
                    ┌───────────────────────────┐
                    │ Grounded Evidence Output  │
                    │ + Informational Disclaimer│
                    │ + Non-Exhaustive Notice   │
                    └───────────────────────────┘
```

1. **Dedicated Vector & Metadata Partition (`ayurveda_classical_formulary_corpus`):**
   - Keeps statutory legal index `ayurveda_legal_corpus` locked at 5,946 chunks.
   - Indexes verified public classical Ayurvedic monographs with complete ingredient bills of materials, botanical binomials, ratios, First Schedule citations, and therapeutic indications.
2. **Canonical Botanical Entity Governance:**
   - Enforces ADR-011 Disambiguation Invariant: Never silently resolves multi-species classical plant names (*Brahmi*, *Shankhapushpi*, *Daruharidra*, *Vidanga*, *Pashanabheda*). Flags ambiguity, lists candidate species, and prompts for clarification.
3. **Formulation Comparator:**
   - Evaluates multi-formulation composition itemizing common ingredients, distinct ingredients, plant parts, and proportions without inferring clinical equivalence or therapeutic superiority.
4. **Safety & Knowledge Boundaries:**
   - Absolute TKDL exclusion: Rejects queries targeting confidential TKDL or uncodified community knowledge.
   - Clinical safety: Rejects personal treatment prescriptions, personalized dosages, and disease cure guarantees.
   - Non-exhaustiveness disclosure: Discloses that the corpus currently contains 7 verified reference formulations and is not exhaustive.

---

## 11. Prior-Art Evidentiary Matcher & Novelty Research Architecture (Phase 4 Task 4.4)

The Prior-Art Evidentiary Matcher assists researchers in evaluating candidate Ayurvedic formulations against verified classical records from `ayurveda_classical_formulary_corpus` without issuing legal novelty, patentability, or freedom-to-operate (FTO) opinions.

```
                             Proposed Formulation Input
                                         │
                                         ▼
                         ┌───────────────────────────────┐
                         │      NoveltySafetyGuard       │
                         └───────────────┬───────────────┘
                                         │
             ┌───────────────────────────┼───────────────────────────┐
             ▼                           ▼                           ▼
   [Verdict Interception]        [TKDL Exclusion]           [Clinical Safety]
   (Novelty/Patentability/FTO)  (Confidential TK Policy)   (Diagnosis/Cure Advice)
             │                           │                           │
             └───────────────────────────┼───────────────────────────┘
                                         │ (Passed Guards)
                                         ▼
                         ┌───────────────────────────────┐
                         │     FormulationNormalizer     │
                         └───────────────┬───────────────┘
                                         │
                     ┌───────────────────┴───────────────────┐
                     ▼                                       ▼
         [Botanical Governance]                    [Modality & Parts]
         - Canonical Sanskrit                      - Classical Dosage Forms
         - Accepted Scientific Binomial            - Plant Part Normalization
         - Multi-Species Ambiguity Flag
                                         │
                                         ▼
                         ┌───────────────────────────────┐
                         │   IngredientOverlapScorer     │
                         │  S(A, B) = |I_A ∩ I_B| / |I_A|│
                         └───────────────┬───────────────┘
                                         │
                     ┌───────────────────┼───────────────────┐
                     ▼                   ▼                   ▼
             [Common Herbs]      [Candidate-Only]    [Reference-Only]
             [Plant Part Match]  [Novel Adjuvants]   [Unresolved Taxa]
             [Proportion Match]
                                         │
                                         ▼
                         ┌───────────────────────────────┐
                         │   SimilarityTierClassifier    │
                         └───────────────┬───────────────┘
                                         │
     ┌───────────────┬───────────────────┼───────────────────┬───────────────┐
     ▼               ▼                   ▼                   ▼               ▼
  Tier 1          Tier 2              Tier 3              Tier 4          Tier 5
[EXACT MATCH]   [OVERLAP]          [MODALITY]          [INDICATION]    [CONTEXTUAL]
     │               │                   │                   │               │
     └───────────────┴───────────────────┼───────────────────┴───────────────┘
                                         │
                                         ▼
                         ┌───────────────────────────────┐
                         │   PriorArtEvidenceFormatter   │
                         └───────────────┬───────────────┘
                                         │
                     ┌───────────────────┴───────────────────┐
                     ▼                                       ▼
         [PCIM&H Monograph Citation]             [Statutory Patent Context]
         - API Part-II Monograph & Page          - Section 3(p) TK Exclusion
         - DCA 1940 First Schedule Treatise      - Section 3(e) Admixture Synergism
                                                 - Section 3(d) Enhanced Efficacy
                                         │
                                         ▼
                         ┌───────────────────────────────┐
                         │  Structured Evidentiary Report│
                         │  + Mandatory Legal Disclaimer │
                         │  + Corpus Scope Limitations   │
                         └───────────────────────────────┘
```

### 11.1 Five-Tier Prior-Art Similarity Classification
The engine distinguishes five independent tiers without arbitrary score weighting:
1. **Tier 1: `EXACT_FORMULATION_MATCH`**: Complete mutual composition identity ($|I_A| = |I_B| = |I_A \cap I_B|$), matching plant parts, equal proportions, matching dosage modality, and zero unresolved/ambiguous entities. Formulation name matching alone is strictly insufficient.
2. **Tier 2: `INGREDIENT_OVERLAP`**: Partial or complete ingredient overlap with variations in plant parts, ratios, excipients, or modern delivery formats. Evaluated via directional overlap $S(A, B) = \frac{|I_A \cap I_B|}{|I_A|}$.
3. **Tier 3: `SIMILAR_FORMULATION_MODALITY`**: Alignment in pharmaceutical preparation category (Churna, Ghrita, Taila, Asava, Arishta, Vati, Kwatha).
4. **Tier 4: `SIMILAR_THERAPEUTIC_INDICATION`**: Alignment in historical classical indications (*Roga Rogadhikara*) documented in pharmacopoeial texts without clinical efficacy claims.
5. **Tier 5: `CONTEXTUAL_PRIOR_ART_RELEVANCE`**: Background prior-art references from PCIM&H pharmacopoeias providing general research context.

### 11.2 Non-Adjudication Invariants
- Refuses to determine novelty, lack of novelty, patentability, inventive step, freedom to operate (FTO), or infringement.
- Mandatory legal disclaimer:
  > *"These results identify potentially relevant documentary evidence for research purposes only. They do not establish novelty, non-novelty, patentability, inventive step, freedom to operate, infringement, or legal rights. A qualified patent professional must conduct the appropriate legal assessment."*
- Full partition isolation: `ayurveda_legal_corpus` (5,946 chunks) remains completely locked and separated from `ayurveda_classical_formulary_corpus` (7 chunks).

---

## 12. Frontend Web UI Architecture (Phase 4 Integration)

The IP-SAKTI Sahayak web application is built on React 19 and Vite, operating strictly as a presentation and interaction layer over the FastAPI backend services.

```
                               ┌─────────────────────────────┐
                               │     Header / Navigation     │
                               │ [Chat|Classify|ABS|Class|PA]│
                               └──────────────┬──────────────┘
                                              │
                      ┌───────────────────────┼───────────────────────┐
                      ▼                       ▼                       ▼
            ┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
            │    ABSWizard     │    │ClassicalExplorer │    │  PriorArtReport  │
            │  (Module A)      │    │   (Module B)     │    │   (Module C)     │
            └─────────┬────────┘    └─────────┬────────┘    └─────────┬────────┘
                      │                       │                       │
                      └───────────────────────┼───────────────────────┘
                                              │
                      ┌───────────────────────┴───────────────────────┐
                      ▼                                               ▼
         ┌─────────────────────────┐                     ┌─────────────────────────┐
         │   Shared UI & Guards    │                     │     API Client Layer    │
         │ - BotanicalAmbiguity    │                     │   (frontend/src/api.js) │
         │ - AbstentionNotice      │                     │ - submitABSAssessment   │
         │ - LegalDisclaimer       │                     │ - retrieveClassical     │
         │ - Loading / Error State │                     │ - compareClassical      │
         │ - Enhanced CitationCard │                     │ - matchPriorArt         │
         └─────────────────────────┘                     └────────────┬────────────┘
                                                                      │ (HTTP / JSON)
                                                                      ▼
                                                         ┌─────────────────────────┐
                                                         │     FastAPI Backend     │
                                                         │ - /api/v1/abs/*         │
                                                         │ - /api/v1/classical/*   │
                                                         │ - /api/v1/prior-art/*   │
                                                         └─────────────────────────┘
```

### 12.1 Module A: ABS Regulatory Pathway Assessment Wizard
- **Component:** `frontend/src/components/ABSWizard.jsx`
- **Workflow:** 4-step progressive wizard:
  1. *Applicant Profile:* Entity legal personality and citizenship/residency.
  2. *Foreign Control Assessment:* Dynamically triggered when Indian-incorporated entities report foreign shareholding; assesses Companies Act, 2013 Section 2(27) statutory control criteria.
  3. *Biological Resource & Provenance:* Common/Sanskrit name, scientific binomial, harvest/cultivation provenance, Rule 19 Form 12 Certificate of Origin, and Section 40 NTAC commodity status.
  4. *Proposed Activities:* Multi-select activities (Research, Commercial Utilization, Bio-survey, Transfer of Results, IPR/Patent Application, Third-Party Transfer, Local AYUSH Dispensing).
- **Presentation:** Decision state badge, statutory pathway cards (NBA Forms I–IV, Form 8, Form 9, SBB Section 7), exemption assessments, botanical ambiguity warnings, and mandatory Section 21 / Rule 20 non-calculation notices.

### 12.2 Module B: Classical Formulation Explorer & Botanical Synonym Viewer
- **Component:** `frontend/src/components/ClassicalExplorer.jsx`
- **Tabs:**
  1. *Browse Monographs:* Monograph cards for verified classical formulations with an interactive modal displaying the complete ingredient bill-of-materials (BOM), accepted botanical binomials, plant parts, classical source treatises, and verified API Part-II page citations.
  2. *Search & Botanical Disambiguation:* Natural language and ingredient search with interactive multi-species botanical ambiguity banner (`BotanicalAmbiguityWarning.jsx`) for *Brahmi*, *Shankhapushpi*, etc.
  3. *Formulation Comparator:* Multi-formulation comparative analysis detailing shared constituents, distinct ingredients, compositional differences, missing evidence disclosures, and clinical non-equivalence disclaimers.

### 12.3 Module C: Prior-Art Evidentiary Match Report
- **Component:** `frontend/src/components/PriorArtReport.jsx`
- **Workflow:** Dynamic formulation builder with single-click presets (*Trikatu Churna*, *Triphala Churna*, *Brahmi Ghrita*, *Modified Trikatu*), dynamic ingredient additions/removals, and customizable overlap thresholds.
- **Evidentiary Results:**
  - 5 similarity tier badges (`EXACT_FORMULATION_MATCH`, `INGREDIENT_OVERLAP`, `SIMILAR_FORMULATION_MODALITY`, `SIMILAR_THERAPEUTIC_INDICATION`, `CONTEXTUAL_PRIOR_ART_RELEVANCE`).
  - Quantitative directional overlap metrics ($S(A, B) = \frac{|I_A \cap I_B|}{|I_A|}$) and reverse reference coverage.
  - Composition overlap matrix table itemizing common, candidate-only, reference-only, and unresolved ingredients.
  - Statutory patent context under the Indian Patents Act, 1970 (Sections 3(p), 3(e), 3(d)).
  - Non-adjudication disclaimer banner and safe abstention notice for refused patentability/novelty/FTO requests.

### 12.4 Shared UI Components & Invariants
- `BotanicalAmbiguityWarning.jsx`: Renders taxonomic ambiguity banner with candidate species and clarification prompts.
- `AbstentionNotice.jsx`: Renders boundary, safe abstention, verdict refusal, and insufficient evidence cards.
- `LegalDisclaimer.jsx`: Renders standardized statutory disclaimers with correct statutory attribution.
- `CitationCard.jsx`: Unified card rendering both statutory legal corpus citations and classical pharmacopoeial citations.
- `LoadingState.jsx` & `ApiErrorState.jsx`: Accessible loading indicators and failure cards with retry handling.

---

## 13. Phase 4 Evaluation & Benchmark Architecture (90 Cases v3.0.0)

The Phase 4 evaluation suite evaluates four distinct retrieval and decision engines under a unified multi-workstream framework (`data/eval/benchmark_dataset_v3.json`, Version 3.0.0):

```
                       Master Phase 4 Benchmark (90 Cases)
                                        │
           ┌────────────────────────────┼────────────────────────────┐
           ▼                            ▼                            ▼
   [Legal RAG Baselines]        [ABS Decision Engine]     [Classical & Prior-Art]
       (60 Cases)                    (10 Cases)                  (20 Cases)
   - India Mode (32)            - Section 3(2) vs 7       - Classical TK (10)
   - Intl Mode (16)             - Co. Act 2(27) Control   - Prior-Art Match (10)
   - Comparative Mode (12)      - Forms I-IV, 7, 8, 9     - 5 Similarity Tiers
   - Pass Rate: 95.0% (57/60)   - Section 21 Guard        - Overlap Ratio S(A, B)
   - Contamination: 0.0%        - Pass Rate: 100% (10/10) - Pass Rate: 100% (20/20)
```

### 13.1 Evaluation Invariants
1. **Preservation of Historical Baselines:** The 60 Phase 3 benchmark cases remain strictly immutable; the original runner (`run_benchmark.py`) and historical results (`benchmark_results.json`) are preserved without overwriting.
2. **Dedicated Evaluator Pipeline (`run_master_benchmark.py`):** Dispatches cases to their respective specialized evaluators (`BenchmarkEvaluator`, `ABSDecisionEngine`, `ClassicalRetrievalService`, `PriorArtRetrievalService`) and records results in `benchmark_v3_results.json`.
3. **Partition Verification Audit:** Vector store counts are audited prior to evaluation:
   - `ayurveda_legal_corpus`: Exactly 5,946 chunks (locked).
   - `ayurveda_classical_formulary_corpus`: Exactly 7 chunks (locked).
4. **Authentic Human Review Tracking:** External specialist reviews for Biodiversity/IP Law, Classical Ayurveda, and Patent Agent practice are formally tracked as `PENDING` in [`PHASE4_HUMAN_REVIEW_TEMPLATE.md`](file:///d:/projects/ip-sakti-sahayak/PHASE4_HUMAN_REVIEW_TEMPLATE.md), preventing fictitious approval claims.

---

## 14. Phase 5 Legal Knowledge Graph & Hybrid Graph-RAG Architecture

Phase 5 introduces a deterministic, citation-grounded **Legal Knowledge Graph (LKG)** that explicitly represents structural, statutory, administrative, and documentary relationships across intellectual property statutes, biodiversity regulations, classical Ayurvedic treatises, and botanical entities.

```
                                  Hybrid Graph-RAG Architecture
                                                │
                      ┌─────────────────────────┴─────────────────────────┐
                      ▼                                                   ▼
            [ChromaDB Vector Store]                             [SQLite Property Graph]
            - ayurveda_legal_corpus                             - data/graph/legal_kg.db (Schema v2)
              (5,946 chunks - locked)                           - 17 Node Types
            - ayurveda_classical_formulary_corpus               - 18 Stored Types (+1 Virtual Inverse)
              (7 chunks - locked)                               - Recursive CTEs (depth <= 2)
                      │                                                   │
                      │ (Dense Retrieval: Top-5)                          │ (Relational Expansion)
                      └─────────────────────────┬─────────────────────────┘
                                                │
                                                ▼
                                    [Entity Linking & Fusion]
                                    - Anchor ID resolution
                                    - Active Temporal Filtering
                                    - Edge Provenance Validation
                                                │
                                                ▼
                                    [Grounded Context Synthesis]
                                    - Text Chunks + Graph Triples
                                    - CitationVerifier Validation
                                    - ClaimAlignment Verification
                                    - Safe Abstention Guards
```

### 14.1 Embedded SQLite Property Graph Engine
- **Storage Technology:** SQLite 3.38+ with Write-Ahead Logging (WAL) and foreign-key integrity enforcement (`data/graph/legal_kg.db`).
- **RAM Footprint:** In-process C execution consuming $< 50$ MB RAM, operating safely within the 8 GB system memory ceiling.
- **Traversal Engine:** SQL-standard recursive Common Table Expressions (`WITH RECURSIVE`) delivering 2-hop neighborhood traversals in $< 5$ ms.
- **Relational Tables:**
  1. `kg_nodes`: Canonical entities (17 types), display names, jurisdictions, and JSON properties.
  2. `kg_edges`: Directional relationships (18 canonical stored types) partitioned into *Statutory*, *Administrative*, *Documentary*, and *Contextual*.
  3. `kg_temporal_validity`: Lifecycle state tracking (`ENACTED`, `COMMENCED`, `ACTIVE`, `AMENDED`, `SUPERSEDED`, `REPEALED`, `UNKNOWN`) supporting historical point-in-time and current-law queries across 9 statutory scenarios.
  4. `kg_provenance`: 16-field provenance tracking linking every node and edge to verifiable `source_chunk_id` and SHA-256 document hashes, with application-level polymorphic referential integrity and cascading deletions.

### 14.2 Ontology & Relationship Hierarchy
- **17 Canonical Node Types:** `LEGAL_INSTRUMENT`, `ACT`, `SECTION`, `SUBSECTION`, `CLAUSE`, `RULE`, `SUB_RULE`, `SCHEDULE`, `NOTIFICATION`, `GOVERNING_BODY`, `FORM`, `CLASSICAL_TEXT`, `CLASSICAL_CHAPTER`, `CLASSICAL_VERSE_OR_REFERENCE`, `FORMULATION`, `BOTANICAL_ENTITY`, `JURISDICTION`.
- **18 Canonical Stored Relationship Types:** `HAS_SECTION`, `HAS_SUBSECTION`, `HAS_CLAUSE`, `HAS_RULE`, `HAS_SUB_RULE`, `HAS_SCHEDULE`, `AMENDS`, `IMPLEMENTED_BY`, `ISSUED_BY`, `GOVERNED_BY`, `ADMINISTERED_BY`, `PRESCRIBES_FORM`, `REFERENCES`, `BELONGS_TO_TEXT`, `CONTAINS_FORMULATION`, `CONTAINS_BOTANICAL_ENTITY`, `APPLIES_IN_JURISDICTION`, `SUPERSEDES`.
- **Virtual Traversal Inverses:** `AMENDED_BY` is resolved dynamically at the query/traversal layer by scanning incoming `AMENDS` edges, preventing redundant reciprocal stored rows and contradictory states.
- **Dedicated Temporal Storage:** Pseudo-relationship `EFFECTIVE_FROM` is eliminated from the graph taxonomy; statutory dates and temporal boundaries reside exclusively in `kg_temporal_validity`.
- **Integrity Invariants:** Structural relationships form strictly acyclic directed trees (DAGs); cross-border connections are firewalled to `REFERENCES` or comparative mapping nodes; floating-point numeric scores are strictly prohibited from substituting for documentary evidence.

### 14.3 Hybrid Graph-RAG Retrieval Flow
1. **Query Ingestion:** User submits legal/Ayurvedic query; jurisdiction router classifies scope (`INDIA`, `INTERNATIONAL`, or `COMPARATIVE`).
2. **Dense Vector Retrieval:** ChromaDB retrieves top-$k$ ($k=5$) structural chunks from locked collections.
3. **Deterministic Entity Linking:** Identifies anchor canonical entity IDs from chunk metadata (`parent_context`, `source_doc_id`) and query entity mentions.
4. **Constrained Graph Expansion:** Recursive CTE traversal retrieves 2-hop neighborhoods, applying active temporal validity filters (`ACTIVE`, `AMENDED`) and jurisdictional firewall guards.
5. **Edge Provenance Validation:** Verifies that discovered edges possess audited `source_chunk_id` and hash credentials; discards unverified staging records.
6. **Context Fusion:** Fuses textual chunk excerpts with verified relational triples into the synthesis context.
7. **Synthesis & Citation Verification:** Synthesized answer with traceable citations passes through `CitationVerifier` and `ClaimAlignmentVerifier`.
8. **Safe Abstention:** If a query asserts or requests an unprovable legal relationship, `SafeAbstentionService` declines speculation and states knowledge boundary limitations.

### 14.5 Task 5.2 Deterministic Extraction Pipeline & Staging Baseline
- **Implementation Modules:**
  - `backend/app/services/graph/extractor.py`: Streaming two-pass orchestrator extracting canonical entities, relationship candidates, and temporal metadata across all 5,946 legal chunks, 7 classical formulation monographs, and 21 botanical taxa.
  - `backend/app/services/graph/structural_parser.py`: Statutory chunk parser binding verified `DocumentSpecification` instances with authenticated 64-char SHA-256 hashes, statutory authorities, jurisdictions, and temporal boundaries.
  - `backend/app/services/graph/entity_resolver.py`: Deterministic canonical ID generators, in-memory collision detector, multi-chunk provision deduplicator, and collision audit logger.
  - `backend/app/services/graph/relationship_extractor.py`: Evidentiary relationship candidate generator enforcing ontology domain/range firewalls, verbatim statutory amending evidence requirements, and botanical ambiguity flag propagation.
  - `backend/app/services/graph/extraction_models.py`: Strongly typed Pydantic models for `ExtractedEntity`, `RelationshipCandidate`, `TemporalCandidate`, `CollisionRecord`, `UnresolvedCandidate`, and `ExtractionSummary`.
- **Staging Extraction Baseline (`data/graph/staging/extraction/`):**
  - Total Extracted Canonical Entities: **2,575** (1,503 Rules, 444 Sections, 431 Clauses, 138 Forms, 21 Botanicals, 11 Instruments, 8 Bodies, 7 Formulations, 4 Acts, 3 Jurisdictions, 3 Classical Texts, 2 Schedules).
  - Total Staged Relationship Candidates: **5,127** (2,516 `APPLIES_IN_JURISDICTION`, 1,494 `HAS_RULE`, 444 `HAS_SECTION`, 431 `HAS_CLAUSE`, 138 `PRESCRIBES_FORM`, 28 `GOVERNED_BY`, 28 `AMENDS`, 25 `CONTAINS_BOTANICAL_ENTITY`, 7 `BELONGS_TO_TEXT`, 7 `CONTAINS_FORMULATION`, 6 `ADMINISTERED_BY`, 2 `HAS_SCHEDULE`, 1 `SUPERSEDES`).
  - Total Temporal Validity Candidates: **746** (723 `ACTIVE`, 23 `UNKNOWN`).
  - Total Provision Chunk Merges: **3,690** multi-chunk provision mergers recorded in `entity_collisions.json`.
  - Unresolved Candidates: **13** candidate references safely quarantined in `unresolved_candidates.jsonl`.
  - Provenance Completeness: 100% (zero missing hashes or chunk citations).
  - Extraction Throughput: 5,946 chunks processed in $0.809$ seconds ($> 7,300$ chunks/second).
- **Test Baseline:** 18 dedicated extraction tests in `tests/test_graph_extractor.py` passing in 2.24s; full repository suite expanded to 339 passing tests (0 failures in 103.23s); Phase 3 benchmark: 57/60 (95.0%); Phase 4 master benchmark: 87/90 (96.67%).
- **Critical Boundary:** `data/graph/legal_kg.db` strictly non-existent / unpopulated (`production_db_written = False`). ChromaDB partitions invariant (5,946 legal, 7 classical).

### 14.6 Task 5.3 Populated Production Knowledge Graph & Multi-Hop Traversal
- **Production Storage:** `data/graph/legal_kg.db` (SQLite Schema v2).
- **Populated Baseline:** 2,575 nodes, 5,102 edges, 11,308 provenance records, 458 temporal validity records. 41 quarantined candidates strictly excluded.
- **Traversal Service:** `GraphTraversalService` implementing bounded 1-hop and 2-hop neighborhood expansion, path discovery, virtual `AMENDED_BY` resolution, and temporal point-in-time filtering.

### 14.7 Task 5.4 Hybrid Graph-RAG Retrieval & Entity Linking Service
- **Service Modules (`backend/app/services/hybrid/`):**
  - `entity_linker.py`: Maps user queries and vector chunks to canonical graph node IDs with exact match, registered aliases, structured provision disambiguation, botanical multi-species ambiguity preservation, and $O(1)$ indexed lookup in `kg_provenance`.
  - `query_analyzer.py`: Identifies jurisdiction mode (`INDIA`, `INTERNATIONAL`, `COMPARATIVE`), 7 query intents, and explicit ISO/natural language as-of dates.
  - `graph_retriever.py`: Traverses substantive legal relationships with strict depth bounding ($d \le 2$), virtual `AMENDED_BY` resolution, and active temporal validity filtering.
  - `ranking.py`: Computes transparent multi-factor relevance scores ($w_v=0.40, w_e=0.25, w_g=0.15, w_p=0.10, w_t=0.10, \text{bonus}_{\text{BOTH}}=+0.05$) with full score breakdown explainability.
  - `hybrid_retriever.py`: Coordinates the end-to-end workflow with fail-closed firewalls and graceful fallback to vector-only retrieval on graph faults.

### 14.8 Task 5.4.1 Provenance Integrity & Hybrid Retrieval Evaluation Audit
- **Provenance Resolution:** Confirmed 100.0% provenance validity across all 5,102 production graph edges. Resolved vector metadata gaps via authentic `kg_provenance` lookup in `EntityLinker.get_chunk_provenance()`.
- **Strict Provenance Gating & Exclusion:** `GraphRetriever.validate_relationship_provenance()` enforces 10-point verification (document ID existence, source chunk ID, valid 64-char hex SHA-256, verified verification status, non-empty pinpoint citation, non-empty supporting text). Any relationship failing validation is strictly excluded and recorded in `HybridRetrievalResponse.excluded_graph_candidates`. Synthetic citation generation was eliminated.
- **Latency Benchmark Methodology:** Isolated CPU PyTorch/model load cold-start (~98.4 s) via an upfront warm-up query. Measured steady-state latencies across 3 repeated trials per query (reporting Mean, Median, P95, Min).
- **Tri-Mode Comparative Benchmarking:** Evaluated 20 queries (10 Baseline + 10 Expanded Audit) across Vector-only, Graph-only, and Hybrid modes:
  - Hybrid Recall@1: **85.0%** (vs 75.0% Vector-only, 50.0% Graph-only)
  - Hybrid Recall@5: **90.0%** (vs 85.0% Vector-only, 55.0% Graph-only)
  - Hybrid MRR: **0.8750** (vs 0.7750 Vector-only, 0.5000 Graph-only)
  - Graph-derived candidate provenance coverage: **100.0%** (86/86 valid)
  - Overall candidate provenance coverage: **100.0%** (95/95 valid)
  - Jurisdiction contamination: **0.0%**
  - Botanical ambiguity preservation: **100.0%**
  - Traversal depth strictly $d \le 2$; temporal `UNKNOWN` preserved.
- **Test Baseline:** 44 dedicated tests in `tests/test_hybrid_graph_rag.py` passed; 410 total tests across repository test suite passed (0 failures, 0 errors).
- **Historical Benchmarks:** Phase 3 benchmark passed 57/60 (95.0%); Phase 4 master benchmark passed 87/90 (96.67%). ChromaDB collections strictly invariant (5,946 legal, 7 classical).

### 14.9 Task 5.5 FastAPI Endpoints & Graph Traversal APIs
- **Service Modules & Schemas:**
  - `backend/app/schemas/graph_api.py`: Strictly read-only Pydantic models for health, entity lookup, resolution, relationships, bounded traversal ($d \le 2$), amendments, and temporal status.
  - `backend/app/api/v1/endpoints/graph.py`: Implements `/health`, `/entities/{entity_id}`, `/entities/resolve`, `/entities/{entity_id}/relationships`, `/traverse`, `/entities/{entity_id}/amendments`, and `/entities/{entity_id}/temporal-status`.
  - `backend/app/api/v1/endpoints/hybrid.py`: Implements `/retrieve` connecting `HybridRetriever`.
  - Dependency Injection: Reusable singletons (`get_graph_engine`, `get_traversal_service`, `get_entity_linker`, `get_hybrid_retriever`) with override support.
- **Security & Safety Firewalls:**
  - Strictly read-only: Zero mutating HTTP verbs (`PUT`, `DELETE`, `PATCH`).
  - Strict traversal depth bound: $d \le 2$ enforced at schema (`max_depth: ge=1, le=2`) and route logic (rejects depth > 2 with HTTP 422).
  - Provenance integrity: Only `VERIFIED` relationships returned to callers; unverified candidates strictly excluded.
  - Zero information leakage: File paths, credentials, and host secrets omitted from health checks and error details.
  - Temporal tri-state: `UNKNOWN` preserved without collapsing into `ACTIVE` or `INACTIVE`.
- **Test Baseline:** 24 dedicated tests in `tests/test_graph_api.py` passed in 56.5s; 167 Phase 5 tests passed; full repository suite expanded to 434 passing tests (0 failures, 0 errors). Historical benchmarks strictly preserved (Phase 3: 57/60, Phase 4: 87/90).

### 14.10 Task 5.6 React Web UI Graph Explorer & Interactive Visualizer Architecture

The Task 5.6 interface provides an interactive, accessible React web application for inspecting and querying the Legal Knowledge Graph and Hybrid Graph-RAG retrieval pipeline.

```
                                  KnowledgeGraphExplorer Container
                                                 │
      ┌──────────────────┬───────────────────────┼───────────────────────┬──────────────────┐
      ▼                  ▼                       ▼                       ▼                  ▼
[Entity Search]   [SVG Visualizer]     [Relationship Viewer]   [Amendment Viewer]  [Temporal Viewer]
 - Presets         - Radial Layout      - 1-Hop Filtered        - AMENDS vs         - Point-in-Time
 - Ambiguity Cards - Pan/Zoom/Drag      - Direction Pills         AMENDED_BY        - Tri-State
 - Preserved Lists - Depth Bounded (<=2)- Evidence Links        - Pub vs Commenced    Indicators
      │                  │                       │                       │                  │
      └──────────────────┴───────────────────────┼───────────────────────┴──────────────────┘
                                                 ▼
                                     [Entity Details Panel]
                                     - Canonical Metadata & Attributes Table
                                     - Temporal Lifecycle & Connected Relationships
                                     - Neighbor Navigation & Evidence Links
                                                 │
                                                 ▼
                                   [EvidenceModal (Global)]
                                   - Verbatim Supporting Text & Pinpoint
                                   - Document ID & 64-char SHA-256 Hash
```

#### 14.10.1 Zero-Dependency SVG Visualization Engine
- **Hardware & Library Feasibility:** Heavy graph visualization libraries (Cytoscape.js, Vis-network, React Flow) introduce significant bundle bloat, React 19 peer-dependency conflicts, and severe memory pressure on the target 8 GB RAM development ceiling.
- **Custom SVG Architecture:** Implemented `GraphVisualizer.jsx` using native SVG `<g>`, `<circle>`, `<line>`, `<text>`, and `<polygon>` elements with CSS hardware acceleration (`matrix()` transform).
- **Interactive Capabilities:** Localized radial layout with draggable node anchors, mouse drag pan, scroll wheel zoom (0.2x to 3.0x), fit-to-screen bounds calculation, category-coded color palettes, directional marker arrows, and traversal depth controls strictly clamped to $d \le 2$.
- **Performance:** 160 ms Vite production build (0 warnings/errors), 60 FPS rendering, $< 2$ MB DOM footprint.

#### 14.10.2 Core Explorer Modules & Functional Workflows
1. **KnowledgeGraphExplorer Container (`frontend/src/components/graph/KnowledgeGraphExplorer.jsx`):**
   - Live backend health indicator strip displaying database availability, schema version (2), total nodes (2,575), edges (5,102), and provenance records (11,308).
   - Unified sub-navigation tab switcher (`Visualizer`, `Entity Search`, `Relationships`, `Amendments`, `Temporal Status`, `Hybrid Retrieval`).
   - Synchronized entity selection state across all views.
2. **Entity Search & Resolution (`frontend/src/components/entities/EntitySearch.jsx`):**
   - Search by keyword, section title, act/rule, botanical name, or canonical ID.
   - Ambiguity Preservation: Renders prominent alert banners for multi-species botanicals (*Brahmi*, *Shankhapushpi*) and cross-instrument provisions without premature collapse.
3. **Entity Details Panel (`frontend/src/components/entities/EntityDetailsPanel.jsx`):**
   - Displays canonical ID, display name, node category, jurisdiction, structured JSON attributes table, and temporal lifecycle record.
   - Interactive connected relationships list enabling single-click navigation to neighbor entities.
4. **Relationship Explorer (`frontend/src/components/relationships/RelationshipExplorer.jsx`):**
   - Verified 1-hop relationship cards with directional flow indicators (`Source -> Predicate -> Target`).
   - Filters by predicate type and direction (`ALL`, `OUTGOING`, `INCOMING`).
   - Paginated display with documentary evidence inspect links.
5. **Amendment Explorer (`frontend/src/components/amendments/AmendmentExplorer.jsx`):**
   - Legislative history flow distinguishing canonical outgoing `AMENDS` from incoming virtual `AMENDED_BY`.
   - Distinguishes Gazette publication date from official statutory commencement date.
6. **Temporal Status Explorer (`frontend/src/components/temporal/TemporalStatusExplorer.jsx`):**
   - Point-in-time statutory evaluator with date picker and legislative milestone presets (BDA 2002 enactment, 2023 amendment commencement, etc.).
   - Explicit tri-state status badges: `ACTIVE` (green), `INACTIVE` (gray), and `UNKNOWN` (amber, prominently flagged as unverified evidence).
7. **Hybrid Retrieval Panel (`frontend/src/components/hybrid/HybridRetrievalPanel.jsx`):**
   - Query input with jurisdiction mode selection (`INDIA`, `INTERNATIONAL`, `COMPARATIVE`), as-of date evaluation, and top-k tuning.
   - Detailed intent analysis and query entity grounding display.
   - Granular retrieval origin badges (`VECTOR`, `GRAPH`, `BOTH`) and multi-factor score breakdown accordions ($w_v, w_e, w_g, w_p, w_t$).
   - Quarantined candidate diagnostics: Displays `excluded_graph_candidates` table explaining why unverified or defective graph edges were excluded from retrieval.
8. **Evidence & Citation Modal (`frontend/src/components/evidence/EvidenceModal.jsx`):**
   - Accessible modal displaying source document ID, chunk ID, pinpoint citation, verbatim supporting text excerpt, verification status, and verified 64-char SHA-256 hash.

#### 14.10.3 API Client Architecture (`frontend/src/services/`)
- `graphApi.js`: Read-only client communicating with `/api/v1/graph/` endpoints. Implements `AbortController` cancellation, request timeouts, and client-side parameter validation. Hard-clamps `max_depth = Math.min(Math.max(1, depth), 2)`.
- `hybridApi.js`: Read-only client communicating with `/api/v1/hybrid/retrieve`.
- `api.js`: Re-exports all graph and hybrid functions for backwards compatibility.

#### 14.10.4 Gating & Verification Baseline
- **Build & Quality:** Vite production build completed in 160 ms (44 modules, 0 errors). Linter (`oxlint`) passed with 0 errors.
- **Dedicated Contract Tests:** `tests/test_frontend_graph.py` contains 20 tests covering all 20 required specifications; 20/20 passed in 22.67s.
- **Phase 5 Full Test Suite:** 187/187 tests passed across all Phase 5 test modules.
- **Full Repository Test Suite:** 454/454 tests passed across 24 test modules (100% pass rate).
- **Historical Baselines Preserved:** Phase 3 benchmark at 95.0% (57/60); Phase 4 master benchmark at 96.67% (87/90).
- **Storage Invariance:** `data/graph/legal_kg.db` and ChromaDB collections (`ayurveda_legal_corpus`: 5,946 chunks, `ayurveda_classical_formulary_corpus`: 7 chunks) remain 100% locked and invariant.

---

### 14.11 Comprehensive 120-Case Benchmark Evaluation & Verification Architecture (Task 5.7)

Task 5.7 establishes the unified benchmark evaluation architecture that assesses the entire IP-SAKTI Sahayak platform across vector retrieval, knowledge graph traversal, ABS decision logic, traditional knowledge formulary matching, and hybrid retrieval fusion.

```
+---------------------------------------------------------------------------------------------------------+
|                                120-Case Master Benchmark Evaluation Architecture                        |
+---------------------------------------------------------------------------------------------------------+
|                                                                                                         |
|  [Preserved Historical Phase 4 Benchmark: 90 Cases]        [Deterministic Phase 5 Graph Cases: 30 Cases] |
|  +-------------------------------------------------+        +-----------------------------------------+ |
|  | - India Legal RAG (32 cases: BM-01 to BM-32)    |        | - Multi-Hop Traversal (8 cases: BM-G-01)| |
|  | - Intl Legal RAG (16 cases: BM-33 to BM-48)     |        | - Amendments & Temporal (6 cases: G-09) | |
|  | - Comparative Legal RAG (12 cases: COMP-01-12)  |        | - Jurisdiction Isolation (6 cases: G-15)| |
|  | - Workstream A: ABS Engine (10 cases: ABS-01-10)|        | - Ambiguity Preservation (5 cases: G-21)| |
|  | - Workstream B: Classical TK (10 cases: TK-01-10)|       | - Provenance & Safe Abstention (5: G-26)| |
|  | - Workstream C: Prior Art (10 cases: PA-01-10)  |        +-----------------------------------------+ |
|  +-------------------------------------------------+                                                     |
|                           |                                                              |              |
|                           v                                                              v              |
|  +---------------------------------------------------------------------------------------------------+  |
|  |                        run_phase5_benchmark.py (Master Benchmark Orchestrator)                   |  |
|  |  - Warm-up cycles to eliminate CPU cold-start latency overhead                                    |  |
|  |  - Tri-Mode Comparative Retrieval: Vector-Only vs Graph-Only vs Hybrid (Fused)                    |  |
|  |  - Latency profiling: Mean, Median, P95, Min distributions across steady-state queries            |  |
|  |  - Verification of 10-point documentary provenance & cryptographic SHA-256 integrity               |  |
|  |  - Sovereign jurisdiction firewall enforcement (0.0% cross-border contamination)                  |  |
|  |  - Temporal tri-state compliance (zero collapse of UNKNOWN into ACTIVE/INACTIVE)                  |  |
|  |  - Botanical multi-species ambiguity preservation (*Brahmi*, *Shankhapushpi*)                   |  |
|  |  - Safe abstention on out-of-domain / ungrounded queries (100% true positive accuracy)            |  |
|  +---------------------------------------------------------------------------------------------------+  |
|                                                     |                                                   |
|                                                     v                                                   |
|  +---------------------------------------------------------------------------------------------------+  |
|  |                                  Structured Evaluation Artifacts                                  |  |
|  |  - data/eval/phase5_benchmark_120.json: 120 frozen test cases with ground-truth citations         |  |
|  |  - data/eval/phase5_benchmark_120_results.json: Full per-case results, latencies, metrics         |  |
|  |  - PHASE5_TASK_5_7_REPORT.md: Comprehensive 20-section audit & sign-off report                    |  |
|  +---------------------------------------------------------------------------------------------------+  |
+---------------------------------------------------------------------------------------------------------+
```

#### 14.11.1 Benchmark Performance & Invariant Summary
1. **Pass Rate & Regression Baseline:**
   - Overall Benchmark: **97.50% (117/120 cases passed)** (target $\ge 95.0\%$).
   - Phase 3 Baseline (60 cases): **95.00% (57/60 passed)** — strictly preserved.
   - Phase 4 Baseline (90 cases): **96.67% (87/90 passed)** — strictly preserved.
   - Phase 5 Graph Cases (30 cases): **100.00% (30/30 passed)**.
   - Historical Baseline Failures: Exactly 3 historical edge cases (`BM-06`, `BM-15`, `BM-COMP-09`) preserved from Phase 3 and Phase 4; **zero new regressions**.
2. **Tri-Mode Comparative Retrieval Superiority:**
   - **Recall@1:** Vector 0.6000 vs Graph 0.2800 vs **Hybrid 0.6533 (+8.9% over Vector)**.
   - **Recall@5:** Vector 0.6267 vs Graph 0.2933 vs **Hybrid 0.6800 (+8.5% over Vector)**.
   - **MRR:** Vector 0.6133 vs Graph 0.2867 vs **Hybrid 0.6644 (+8.3% over Vector)**.
   - **Mean Latency:** Vector 509.15 ms vs Graph 294.43 ms vs Hybrid 536.26 ms (+27 ms on CPU).
3. **Safety & Governance Invariants:**
   - Provenance Coverage: **100.00% (126/126 valid candidates)** with 0 unverified graph candidates.
   - Jurisdiction Contamination: **0 (0.0%)** across India, International, and Comparative modes.
   - Temporal UNKNOWN Preservation: **100.0% compliance** with 0 premature collapse incidents.
   - Botanical Ambiguity Retention: **100.0% retention (5/5)** without single-species collapse.
   - Safe Abstention Accuracy: **100.0% true positive accuracy** on out-of-domain inquiries.
4. **Storage Invariance:**
   - SQLite Property Graph (`data/graph/legal_kg.db`): `kg_nodes`=2,575, `kg_edges`=5,102, `kg_provenance`=11,308, `kg_temporal_validity`=458 (100% INVARIANT).
   - ChromaDB: `ayurveda_legal_corpus`=5,946 chunks, `ayurveda_classical_formulary_corpus`=7 chunks (100% INVARIANT).
5. **Production Readiness:** Formally classified as **READY FOR CONTROLLED INTEGRATION (WITH DOCUMENTED LIMITATIONS)**.

### 14.12 Shadow-Mode Hybrid Graph-RAG Architecture & Safety Validation (Task 5.8)

Task 5.8 implements the shadow execution layer that permits parallel, non-blocking evaluation of Hybrid Graph-RAG retrieval against identical production user queries with **zero production answer mutation, zero citation contamination, and complete failure isolation**.

```
+---------------------------------------------------------------------------------------------------------+
|                                    Shadow-Mode Hybrid Execution Flow                                    |
|                                                                                                         |
|       [ User Request: POST /api/v1/query ]                                                              |
|                         │                                                                               |
|                         ▼                                                                               |
|       [ Stage 1: Query Framing & Jurisdiction Check ]                                                   |
|                         │                                                                               |
|                         ▼                                                                               |
|       [ Stage 2: Production Dense Vector Retrieval ] (ChromaDB ayurveda_legal_corpus)                 |
|                         │                                                                               |
|                         ▼                                                                               |
|       [ Stage 3: Grounded Answer Generation ] (CitationVerifier -> GroundedAnswerGenerator)            |
|                         │                                                                               |
|         ┌───────────────┴───────────────────────────────┐                                               |
|         ▼                                               ▼                                               |
|   [ Return QueryResponse to User ]          [ Stage 4: Non-Blocking Shadow Dispatch ]                   |
|   - FAST (< 250ms)                          - try/except firewall (zero error leakage)                  |
|   - 100% AUTHORITATIVE                      - BackgroundTasks / immediate async                         |
|   - GROUNDED IN VECTOR CHUNKS ONLY                      │                                               |
|                                                         ▼                                               |
|                                             [ Concurrency Throttler ]                                   |
|                                             - BoundedSemaphore(max_concurrency=2)                       |
|                                             - Drop excessive requests without blocking                  |
|                                                         │                                               |
|                                                         ▼                                               |
|                                             [ Circuit Breaker Guard ]                                   |
|                                             - Trips on 3 consecutive failures                           |
|                                             - 30-second cooldown timer                                  |
|                                             - Skips hybrid execution when OPEN                          |
|                                                         │                                               |
|                                                         ▼                                               |
|                                             [ Bounded ThreadPoolExecutor ]                              |
|                                             - future.result(timeout=3.0s)                               |
|                                             - Hard timeout abort on hanging graph queries               |
|                                                         │                                               |
|                                                         ▼                                               |
|                                             [ HybridRetriever.retrieve(...) ]                           |
|                                             - 100% Provenance verification                              |
|                                             - Quarantined candidates filtered out                       |
|                                                         │                                               |
|                                                         ▼                                               |
|                                             [ Diagnostics & Logging ]                                   |
|                                             - In-memory ring buffer (deque maxlen=100)                  |
|                                             - Structured log [SHADOW_HYBRID_RAG]                        |
|                                             - SHA-256 query fingerprinting (privacy-first)              |
|                                             - GET /api/v1/hybrid/shadow/diagnostics                     |
+---------------------------------------------------------------------------------------------------------+
```

### 14.13 Shadow Execution Lifecycle, Concurrency & Permit Management Architecture (Task 5.8.1)

Task 5.8.1 formalizes the runtime lifecycle dynamics, concurrency guarantees, timeout boundaries, permit balance, circuit breaker transitions, application shutdown semantics, and empirical overhead of the shadow execution layer.

```
+---------------------------------------------------------------------------------------------------------+
|                                    Shadow Execution Lifecycle (Task 5.8.1)                              |
+---------------------------------------------------------------------------------------------------------+
|                                                                                                         |
|  [FastAPI Request] ---> query_guidance() ---> [Production Answer Generated]                            |
|                                                       |                                                 |
|                                                       v (Step 4 Async Background Dispatch: 4.3 µs)     |
|                                         BackgroundTasks.add_task()                                      |
|                                                       |                                                 |
|                                                       v                                                 |
|                                      schedule_or_execute()                                              |
|                                                       |                                                 |
|                              +------------------------+-----------------------+                         |
|                              |                                                |                         |
|                              v (Enabled & Circuit CLOSED)                     v (Disabled / Circuit OPEN)|
|                sem = acquire(blocking=False)                       Return immediately (0 µs overhead)  |
|                              |                                                                          |
|             +----------------+---------------+                                                          |
|             | (Acquired)                     | (Full)                                                   |
|             v                                v                                                          |
|   _executor.submit()               CONCURRENCY_LIMIT_EXCEEDED                                           |
|             |                                                                                           |
|             v                                                                                           |
|   future.result(timeout=3.0s)                                                                           |
|             |                                                                                           |
|      +------+------+-----------------------+                                                            |
|      |             |                       |                                                            |
|      v (Success)   v (TimeoutError)        v (Worker Exception)                                         |
|   Record metrics   Permit ownership        Record error metric                                          |
|   Release permit   transferred to worker;  Release permit                                               |
|                    future.cancel() called                                                               |
|                    Worker releases permit                                                               |
|                    when physically ended                                                                |
+---------------------------------------------------------------------------------------------------------+
```

#### 14.13.1 Operational Lifecycle & Concurrency Invariants
1. **Running-Thread Timeout Semantics & Permit Ownership:**
   - In Python, `future.result(timeout=...)` raises `TimeoutError` on the calling thread, but the underlying worker thread inside `ThreadPoolExecutor` continues executing.
   - Permit ownership is transferred directly to the worker task closure. The worker's `finally:` block releases the permit when the thread physically terminates, guaranteeing that concurrent executing tasks never exceed `HYBRID_SHADOW_MAX_CONCURRENCY`.
2. **Cancellation of Queued Futures:**
   - On caller `TimeoutError`, `future.cancel()` is invoked. If the task is still queued in the executor, it is cancelled immediately, and the caller cleans up the permit without leaking.
3. **Defensive Instance Binding & Epoch Fencing:**
   - At acquisition, the active semaphore instance is captured: `sem = self._semaphore`. Release occurs strictly on the captured instance.
   - Task executions capture `current_epoch = self._epoch` (incremented on service resets). Task lifecycle counters (`_running_tasks`, `_completed_tasks`) are updated only if `self._epoch == current_epoch`, completely immunizing active lifecycles against stale orphan threads from earlier test runs.
4. **Tri-State Circuit Breaker State Machine:**
   - `CLOSED`: Normal execution. Failures increment `_consecutive_failures`. Upon reaching the failure threshold (default: 3), state transitions to `OPEN` for a cooldown period (default: 30.0s).
   - `OPEN`: All shadow tasks are rejected immediately (`CIRCUIT_OPEN`) without database access or thread pool dispatch.
   - `HALF_OPEN`: Entered automatically when the cooldown expires. Permits exactly **one trial probe** (`_half_open_probe_in_progress = True`). If the probe succeeds, the circuit resets to `CLOSED`; if the probe fails, it immediately re-trips to `OPEN`.
   - Controllable clock injection (`shadow_svc.set_clock(callable)`) allows deterministic temporal testing without wall-clock sleeps.
5. **Non-Blocking Application Shutdown:**
   - In `HybridShadowService.shutdown(wait=False, cancel_futures=True)`, pending queued tasks are cancelled immediately, new submissions are rejected with `SHUTDOWN` status, and the call returns promptly ($< 0.2$ ms) without blocking on long-running workers.
   - Integrated into FastAPI `@asynccontextmanager async def lifespan(app: FastAPI)` in `backend/app/main.py`.
6. **Empirical Overhead & Isolation Verification:**
   - Net production response latency delta: **+0.103 ms** (Mean) and **+0.190 ms** (P95).
   - Direct Step 4 dispatch overhead: **4.3 µs** (Mean).
   - Background shadow execution duration: **12.71 ms** (Mean).
   - Dedicated test suite: **46/46 passed (100%)** in `tests/test_hybrid_shadow_mode.py`.
   - Full Phase 5 test suite: **233/233 passed (100%)**.
   - Master 120-case benchmark: **117/120 passed (97.5%)** with 0 contamination events.

---

### 14.14 Production Canary Integration & Evidence Admission Architecture (Task 5.9)

Task 5.9 introduces controlled production participation of Hybrid Graph-RAG retrieval via `ProductionIntegrationService` and `CanaryRouter`. Unlike shadow execution (which executes purely as a background diagnostic observer), the canary path integrates admitted graph-derived evidence directly into production answer generation for an authorized pseudonymous traffic cohort while guaranteeing immediate fail-open vector fallback.

```
+---------------------------------------------------------------------------------------------------------+
|                                Production Canary & Evidence Admission Flow                             |
+---------------------------------------------------------------------------------------------------------+
|                                                                                                         |
|                                       User Query (X-Request-ID)                                         |
|                                                   │                                                     |
|                                                   ▼                                                     |
|                                     Step 1: Baseline Vector Search                                      |
|                                       (ChromaDB Dense Retrieval)                                        |
|                                                   │                                                     |
|                                                   ▼                                                     |
|                                     Step 2: Canary Routing Check                                        |
|                                                                                                         |
|                              +--------------------+-------------------+                                 |
|                              |                                        |                                 |
|                              v (Not In Canary Cohort)                 v (In Canary Cohort)              |
|                     Return Vector Evidence              Step 3: Bounded Concurrency Worker              |
|                     (retrieval_mode="VECTOR_ONLY")              (Semaphore=2, Timeout=3.0s)             |
|                                                                       │                                 |
|                                                                       ▼                                 |
|                                                         Step 4: 10-Point Admission Gate                 |
|                                                                                                         |
|                                                   +-------------------+-------------------+             |
|                                                   | (Pass Gate)                           | (Fail/Empty)|
|                                                   v                                       v             |
|                                      Admitted Evidence Chunks               Fail-Open Vector Fallback   |
|                                   (retrieval_mode="HYBRID_CANARY")       (mode="VECTOR_ONLY_FALLBACK")  |
|                                                   │                                       │             |
|                                                   +-------------------+-------------------+             |
|                                                                       │                                 |
|                                                                       ▼                                 |
|                                                       Step 5: Grounded Answer Generator                 |
|                                                                       │                                 |
|                                                                       ▼                                 |
|                                                       Step 6: Citation Verifier                         |
|                                                                       │                                 |
|                                                                       ▼                                 |
|                                                      User Response with Verified Citations              |
+---------------------------------------------------------------------------------------------------------+
```

#### 14.14.1 Key Architecture Invariants & Safety Guarantees
1. **Default-Disabled Configuration Model:**
   - Production hybrid participation is strictly opt-in via `HYBRID_PRODUCTION_ENABLED: bool = False`, `HYBRID_CANARY_ENABLED: bool = False`, and `HYBRID_CANARY_PERCENTAGE: int = 0`.
   - Master Kill Switch: Setting `HYBRID_PRODUCTION_ENABLED=False` overrides all canary percentages and routing heuristics, immediately falling back 100% of queries to vector retrieval without restarting the server.
2. **Deterministic Pseudonymous Cohort Selection (`CanaryRouter`):**
   - Hashing: `int(hashlib.sha256(request_id.encode('utf-8')).hexdigest()[:8], 16) % 100 < percentage`.
   - Missing or unlabelled `request_id` defaults safely to `VECTOR_ONLY`.
   - Authorized internal cohorts can be targeted via `HYBRID_CANARY_INTERNAL_PREFIXES` (e.g., `["internal-", "test-canary-"]`).
3. **10-Point Evidence Admission Gate:**
   - `admit_and_convert_candidates` filters all graph-retrieved candidate chunks through 10 criteria before conversion into `RetrievedChunk`:
     1. Document ID verified against `data/corpus_manifest.json`.
     2. Primary gazette SHA-256 hash match against manifest.
     3. Non-fabricated pinpoint citation check (`graph_derived` and `synthetic` strictly banned).
     4. Sovereign jurisdiction firewall (India vs. International strictly separated).
     5. Temporal status handling (exclude `INACTIVE` provisions; preserve `UNKNOWN`).
     6. Physical source chunk existence in vector store or processed corpus cache (`self.chunk_cache`).
     7. Content integrity & metadata normalization (preserving 16-field vector schema).
     8. Deduplication preserving original vector chunks on overlap.
     9. Preservation of ambiguous botanical identities (e.g. *Bacopa monnieri* / *Centella asiatica*).
     10. Structured diagnostic exclusion accounting per rejected candidate.
4. **Transparent Fail-Open Fallback & Circuit Breaker:**
   - Hybrid retrieval runs inside a bounded worker thread with timeout guard (`HYBRID_PRODUCTION_TIMEOUT_SECONDS = 3.0s`).
   - If retrieval times out, raises an exception, trips the tri-state circuit breaker, or yields zero admitted evidence, the service transparently returns the baseline vector chunks in $< 1.0$ ms with `retrieval_mode="VECTOR_ONLY_FALLBACK"`.
5. **Lifespan Integration & Graceful Shutdown:**
   - `ProductionIntegrationService.shutdown()` is registered in FastAPI `lifespan` in `backend/app/main.py`, cancelling pending futures and closing thread pools cleanly on process termination.

