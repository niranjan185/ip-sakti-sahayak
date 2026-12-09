# IP-SAKTI Sahayak: Phase 4 Architecture Proposal

**Document Version:** 1.0.0  
**Status:** Proposal for Review (Phase 4.0)  
**Date:** 2026-11-04  
**Scope:** Architectural Design for ABS, Traditional Knowledge, and Prior-Art Research Modules  

---

## 1. Architectural Challenge & Context

Phase 3 established a robust, tri-state jurisdictional retrieval and verification pipeline (`INDIA`, `INTERNATIONAL`, `COMPARATIVE`). Phase 4 introduces three heterogeneous problem domains:
1. **Procedural Administrative Law (ABS):** Deterministic compliance logic, statutory form mapping (NBA Forms I–IV), institutional jurisdiction (NBA vs. SBB), and exemption evaluation under the amended Biological Diversity Act.
2. **Classical Text & Formulary Retrieval (Traditional Knowledge):** Tabular formulation compositions, Sanskrit botanical synonyms, pharmacopoeial standards (API, AFI), and classical treatise verses (First Schedule texts).
3. **Multi-Factor Evidentiary Matching (Prior-Art Assistance):** Comparing a candidate formulation against public literature across five distinct similarity tiers (Exact Match, Ingredient Overlap, Similar Modality, Therapeutic Indication, Contextual Relevance) without conflating similarity with patent invalidity.

Treating these three problem domains as identical to standard dense statutory text retrieval risks severe degradation: formulation tables embed poorly into general dense passage spaces, statutory rules drown out specific classical recipes, and procedural form logic requires deterministic state evaluation rather than semantic nearest-neighbor search.

---

## 2. Evaluation of Architectural Alternatives

### Option A: Monolithic Shared RAG Pipeline with Keyword Routing
- **Design:** Ingest all classical texts, pharmacopoeial monographs, and NBA procedural forms into the existing single ChromaDB collection (`ayurveda_legal_corpus`, 5,946 chunks) alongside Acts and Rules. Rely on query framing categories and `AuthorityAwareReranker` soft boosts to separate them.
- **Pros:** Minimal architectural modification; reuses existing endpoints and vector store directly.
- **Cons:**
  - *Vector Space Dilution:* The dense embedding model (`multilingual-e5-small`) struggles to balance statutory clauses (e.g., Section 3(p)) against dense recipe tables (e.g., API monographs listing 20 botanical ingredients and milligram weights).
  - *Retrieval Collisions:* High risk that a formulation search retrieves a high-ranking Act section rather than the actual classical formulation monograph.
  - *Scalability:* Adding 10,000+ API/AFI formulation chunks directly into the statutory index will degrade search precision on core legal queries (risking regressions on BM-01 through BM-32).

### Option B: Disjoint Independent Retrieval Pipelines
- **Design:** Build three completely independent micro-services/pipelines with separate vector databases, independent APIs, and decoupled user interfaces: one for Statutory Law, one for NBA ABS, and one for Classical Formulation Prior Art.
- **Pros:** Absolute data isolation; specialized tuning for each domain.
- **Cons:**
  - *Inability to Answer Cross-Cutting Inquiries:* A realistic innovator query (e.g., "If I manufacture an AFI classical churnam with a foreign partner, do I need NBA Form I and does Section 3(p) bar patenting?") requires coordinated reasoning across statutory ABS, patent exclusions, and classical formulary status.
  - *Operational Complexity:* Triplication of embedding services, caching layers, server memory footprints, and maintenance overhead.

### Option C: Hybrid Partitioned Architecture (RECOMMENDED)
- **Design:** A unified architectural framework that preserves shared infrastructure (embeddings, server, API protocols) while employing **isolated partition namespaces** and **workstream-specialized retrieval strategies**:
  1. **Dual Corpus Partitions:**
     - `Partition 1: Statutory & Treaty Law` (`ayurveda_legal_corpus`, existing 5,946 chunks: Acts, Rules, Gazettes, Multilateral Treaties).
     - `Partition 2: Classical Formulary & Pharmacopoeia` (`ayurveda_classical_formulary_corpus`, dedicated namespace for API/AFI monographs and First Schedule recipes).
  2. **Multi-Stage Query Orchestrator:**
     - Directs procedural ABS inquiries through a deterministic **ABS Decision Engine** prior to statutory retrieval.
     - Directs botanical/formulation inquiries through a specialized **Formulation Entity & Synonym Normalizer** before searching the classical formulary partition.
     - Executes **Coordinated Cross-Partition Retrieval** for inquiries requiring both statutory guidance and classical prior-art evidence (mirroring the proven `COMPARATIVE` retrieval mechanism from Task 3.2).
  3. **Workstream-Specific Reranking Plugins:** Specialized scoring rules tailored to statutory hierarchy vs. pharmacopoeial authority.
  4. **Strict Two-Tier Verification & Non-Adjudication Guards:** Extended citation verification and safe abstention engines enforcing legal advice and patentability disclaimers.

```
                              User Query Intake
                                      │
                                      ▼
                      Query Normalization & Entity Framer
                      (Detects Workstream & Intent)
                                      │
            ┌─────────────────────────┼─────────────────────────┐
            ▼                         ▼                         ▼
   Workstream A: ABS         Workstream B: TK        Workstream C: Prior Art
   Procedural Engine         Botanical Normalizer    Composition Matcher
  (Forms I-IV Decision)     (Sanskrit/Binomials)    (5 Similarity Tiers)
            │                         │                         │
            └─────────────────────────┼─────────────────────────┘
                                      │
                         Coordinated Retrieval Dispatch
                                      │
              ┌───────────────────────┴───────────────────────┐
              ▼                                               ▼
   Partition 1: Statutory Corpus               Partition 2: Classical Formulary
   (Acts, Rules, Treaties)                    (API, AFI, First Schedule Treatises)
              │                                               │
              └───────────────────────┬───────────────────────┘
                                      │
                        Authority-Aware Reranker
                 (Statutory Bonuses vs Formulary Specificity)
                                      │
                         Two-Tier Verification Gate
            ├── CitationVerifier (Statute & Classical Pinpoints)
            └── ClaimAlignmentVerifier (Territoriality & Non-Adjudication)
                                      │
                                      ▼
                          Grounded Answer Generator
                    (Partitioned Multi-Card Response +
                      Evidentiary Match Matrix + Disclaimers)
```

---

## 3. Workstream-Specific Architectural Modules

### 3.1 Workstream A: Access & Benefit-Sharing (ABS) Engine

```
                             ABS Query Intake
                                     │
                                     ▼
                      Applicant Classification Check
                 ┌───────────────────┴───────────────────┐
                 ▼                                       ▼
        Section 3(2) Entity                     Indian Domestic Entity
     (Foreign / Non-Resident /               (Indian Citizen / Domestic Entity
       Foreign Participation)                  Without Foreign Control)
                 │                                       │
                 ▼                                       ▼
          Activity Intent                         Activity Intent
     ┌───────────┼───────────┐                           │
     ▼           ▼           ▼                           ▼
  Access     Transfer    IPR Inside/             Commercial Utilization
  Research/  Research    Outside India           (Prior Intimation to SBB
  Commercial Results     (Section 6)              under Section 7)
 (Section 19) (Section 4)    │                           │
     │           │           ▼                           ▼
  Form I      Form II    Form III                   SBB Intimation
                             │
                      Exemption Check
                 (Section 40 NTAC / Cultivated Plants / Registered AYUSH)
```

- **Implementation Strategy:**
  - Implemented as a deterministic decision engine (`ABSDecisionEngine` in `backend/app/services/abs/`), operating on verifiable facts (entity type, activity, target biological resource).
  - Queries statutory provisions from `ayurveda_legal_corpus` to ground explanations in BDA Sections 3, 4, 6, 7, 19, 20, 21, and 40.
  - Safe abstention triggered automatically when applicant ownership or biological origin is unstated.

### 3.2 Workstream B: Traditional Knowledge & Botanical Entity Normalizer
- **Botanical Entity Normalizer (`BotanicalEntityService`):**
  - Maintains an inspectable, deterministic dictionary mapping Sanskrit classical names, vernacular trade names, and botanical binomials:
    $$\text{Classical Sanskrit Name} \longleftrightarrow \text{Botanical Binomial} \longleftrightarrow \text{Plant Part} \longleftrightarrow \text{Synonyms}$$
  - Examples:
    - *Haritaki* $\longleftrightarrow$ *Terminalia chebula* Retz. $\longleftrightarrow$ Fruit pericarp.
    - *Amalaki* $\longleftrightarrow$ *Phyllanthus emblica* L. (syn. *Emblica officinalis* Gaertn.) $\longleftrightarrow$ Fresh/dried fruit.
    - *Ashwagandha* $\longleftrightarrow$ *Withania somnifera* (L.) Dunal $\longleftrightarrow$ Root.
  - Multi-species ambiguity handling: When a classical term maps to multiple botanical species (e.g., *Brahmi*), the engine queries both *Bacopa monnieri* and *Centella asiatica* and presents the distinction to the user.

### 3.3 Workstream C: Prior-Art Evidentiary Matcher
- **Multi-Tier Match Classifier (`PriorArtMatcher`):**
  - Evaluates candidate formulations across five inspectable similarity tiers:
    1. `EXACT_FORMULATION_MATCH`: Identical ingredient composition and classical formulation name documented in API Part II / AFI.
    2. `INGREDIENT_OVERLAP`: Formulation shares $N \ge 1$ botanical/mineral active ingredients with documented classical formulations; computes overlap coefficient:
       $$\text{Overlap Ratio} = \frac{|C_{\text{candidate}} \cap C_{\text{classical}}|}{|C_{\text{candidate}}|}$$
    3. `SIMILAR_FORMULATION_MODALITY`: Classical herbal active components delivered in modern pharmaceutical dosage forms (liposomes, nanoparticles, sustained-release).
    4. `SIMILAR_THERAPEUTIC_INDICATION`: Distinct herbal components documented for the same traditional therapeutic disease category (*Kasa*, *Prameha*, *Jwara*).
    5. `CONTEXTUAL_PRIOR_ART_RELEVANCE`: Scientific or statutory literature discussing the known properties of the ingredients under Section 3(p) or Section 3(e).

---

## 4. Metadata Schema Extensions for Phase 4

To support pharmacopoeial and procedural records without breaking existing legal chunk schemas, the 16-field metadata envelope (`LegalDocumentChunkMetadata`) will be extended additively:

```python
class Phase4ExtendedMetadata(LegalDocumentChunkMetadata):
    """Additive metadata fields for pharmacopoeial and classical texts."""
    # Classical & Pharmacopoeial Monograph Fields
    monograph_id: Optional[str] = None          # e.g., "API-II-VOL-I-TRIKATU"
    classical_text_source: Optional[str] = None # e.g., "Charaka Samhita, Chikitsa Sthana"
    botanical_species: List[str] = []           # e.g., ["Piper nigrum", "Zingiber officinale"]
    sanskrit_names: List[str] = []              # e.g., ["Maricha", "Shunti", "Pippali"]
    plant_parts_used: List[str] = []            # e.g., ["Fruit", "Rhizome"]
    therapeutic_indications: List[str] = []     # e.g., ["Agnimandya", "Shwasa", "Kasa"]
    
    # ABS Procedural Fields
    form_id: Optional[str] = None               # e.g., "NBA_FORM_I", "NBA_FORM_III"
    statutory_rule: Optional[str] = None        # e.g., "Rule 14(1)", "Rule 18(1)"
    responsible_authority: Optional[str] = None # e.g., "National Biodiversity Authority"
```

---

## 5. Reranker & Verification Extensions

### 5.1 Authority Reranking in Phase 4
The `AuthorityAwareReranker` will incorporate workstream-specific rules:
- **Statutory Law Inquiries:** Primary Acts (+0.02), Rules (+0.01), Gazetted Notifications (+0.01).
- **ABS Inquiries:** Section 6 / Section 19 specific provisions (+0.08), relevant Rules (+0.05), institutional definitions.
- **Traditional Knowledge & Prior Art Inquiries:**
  - Official Pharmacopoeial Standard (API Part II / AFI) monographs receive priority (+0.08) for formulation verification.
  - First Schedule Classical Treatises (*Charaka*, *Sushruta*) receive +0.05.
  - General narrative guidelines receive lower priority.

### 5.2 Verification Pipeline Extensions
- **CitationVerifier:** Validates classical text pinpoints (e.g., `[Ref: API-Part-II-Vol-I | Monograph 14 | PCIMH]` or `[Ref: doc-the_biological_diversity_act_with-amendment-2023 | Section 6(1) | version_id | INDIA]`).
- **ClaimAlignmentVerifier:**
  - *Territoriality & Non-Extraterritoriality Guard:* Prevents BDA approvals from being claimed as valid foreign patent grants.
  - *Non-Adjudication Guard:* Flags any generated assertion claiming that a formulation is "definitely patentable" or "not novel" as a contradiction, enforcing safe qualified phrasing.
  - *Non-Calculation Guard:* Rejects any response asserting a specific calculated ABS rupee royalty amount without official NBA confirmation.

---

## 6. Architecture Comparison Summary & Recommendation

| Dimension | Option A: Monolithic Shared RAG | Option B: Disjoint Independent Pipelines | Option C: Hybrid Partitioned Architecture (Recommended) |
| :--- | :--- | :--- | :--- |
| **Separation of Concerns** | Low (Statutes mixed with recipes) | High (Total physical isolation) | **High (Isolated collections, coordinated routing)** |
| **Cross-Cutting Inquiries** | Supported but prone to noise | Unsupported (Siloed systems) | **Fully Supported via Dual-Retrieval Orchestrator** |
| **Embedding Precision** | Degraded by heterogeneous text | High within silos | **High (Domain-tailored candidate retrieval)** |
| **Invariance on MVP Baseline**| High risk of regressions | Zero risk | **Zero risk (Statutory partition left untouched)** |
| **Maintenance Overhead** | Low initial / High debugging | High (3x infrastructure) | **Moderate (Single service, partitioned data)** |

**Recommendation:** Proceed with **Option C (Hybrid Partitioned Architecture)** as the architectural foundation for Phase 4.

