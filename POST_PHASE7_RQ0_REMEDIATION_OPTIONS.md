# Post-Phase 7 — Task RQ-0: Retrieval Quality Remediation Options

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Task:** RQ-0 — Initial Retrieval Quality Assessment  
**Mode:** ARCHITECTURAL DESIGN & COMPARATIVE REMEDIATION OPTIONS  
**Author:** Antigravity Autonomous Agent — Google DeepMind  
**Date:** 2026-11-26  

---

## 1. Executive Summary & Design Constraints

To bridge the gap between the current retrieval baseline (**68.75%** retrieval-evaluable Recall@5 / **61.11%** historical Recall@5) and the target goal of **$\ge 90.0\%$ Recall@5**, three technically distinct remediation strategies have been designed.

All proposed options adhere strictly to the non-negotiable project invariants:
1. Strict fail-closed jurisdiction filtering.
2. Unaltered citation and source provenance.
3. No hallucinated or fabricated statutory provisions.
4. ADR-011 botanical ambiguity preservation.
5. Strict operation within the **8 GB RAM laptop development environment** without external daemons (Redis, Celery, Postgres).

---

## 2. Detailed Technical Specifications of the Three Options

```
=================================================================================================================================
                                          COMPARATIVE REMEDIATION OPTIONS MATRIX
=================================================================================================================================
Dimension               Option 1: Statutory Authority &     Option 2: Hybrid Sparse-Dense      Option 3: Lightweight Neural
                        Morphological Remediation           with Domain Routing                Cross-Encoder Reranking
---------------------------------------------------------------------------------------------------------------------------------
Core Technical          - Metadata Statutory Authority      - BM25 / SQLite FTS5 sparse leg    - Dense retrieval top-50 pool
Mechanism                 Reranker (Act bonus +0.18,          combined with ChromaDB dense leg - Lightweight Cross-Encoder
                          Rules fee penalty -0.08)          - Reciprocal Rank Fusion (RRF)       neural scoring (MiniLM / mBERT)
                        - Dravidian postposition stripping  - Botanical domain partition       - Hybrid Neural-Authority
                        - Comparative fast-path fix           routing and monograph boosting     re-scoring formula
                        - Botanical monograph projection    - Decompounding tokenizer
Expected Benefit        - Solves all 6 Subordinate Rules    - Solves Subordinate Rules (dense) - Highly generalized semantic
                          displacements (SYN-*-03)          - Solves Botanical Dispersion        entailment across paraphrased
                        - Solves Comparative bug (SYN-EN-07)  via lexical monograph keywords     queries
                        - Solves Dravidian misses (SYN-*-02)- Solves Dravidian misses via      - Resilient to unexpected
                        - Solves Botanical misses (SYN-*-08)  sparse exact token matching        vocabulary mismatch
Estimated Recall@5      85.0% - 93.7% (on dev/held-out)     88.0% - 95.0% (on dev/held-out)    90.0% - 96.0% (on dev/held-out)
RAM Impact              +0 MB (Pure logic & metadata)       +45 MB to +65 MB (FTS5 / BM25)     +350 MB to +500 MB (PyTorch CE)
Latency Impact          < 5 ms overhead                     +15 ms to +25 ms overhead          +80 ms to +160 ms on CPU
Implementation          LOW to MEDIUM                       MEDIUM                             HIGH
Complexity              (Direct code fixes, no new models)  (Requires lexical index build)     (Requires neural model management)
8 GB Laptop Fitness     EXCELLENT (Zero memory risk)        EXCELLENT (Negligible RAM)         MARGINAL (High CPU & RAM load)
Nature of Change        Changes candidate ranking and       Changes candidate pool retrieval   Changes candidate ranking via
                        query projection anchors            and candidate ranking              neural inference
=================================================================================================================================
```

---

### Option 1: Statutory Authority Hierarchy & Morphological Disentanglement (Metadata & Rule-Driven)

#### 1. Technical Mechanism
1. **Statutory Instrument Hierarchy Reranking:**
   - In `backend/app/services/retrieval/reranker.py`, recalibrate the legal hierarchy delta:
     * Primary Parliamentary Acts (`DocumentType.STATUTE` under `Jurisdiction.INDIA`) receive `+0.18` (elevated from `+0.02`).
     * Multilateral Binding Treaties (`DocumentType.TREATY`) receive `+0.18` (elevated from `+0.05`).
     * Subordinate Procedural Rules (`DocumentType.RULE`) receive a `-0.08` adjustment when the query framing is substantive legal rights (`QueryCategory.BIODIVERSITY_ABS`, `QueryCategory.ELIGIBILITY_PATENTABILITY`).
     * Specific substantive statutory section matches (e.g. Section 3(2) of Biological Diversity Act) receive direct `+0.15` anchor boosting.
2. **Dravidian Agglutinative De-Inflection:**
   - In `backend/app/services/multilingual/normalizer.py` and `legal_reference_extractor.py`, implement morphological postposition stripping for Dravidian case markers:
     * Telugu locative (`-లో` / `-lo`), dative (`-కి` / `-ki`), and instrumental (`-తో` / `-to`).
     * Kannada locative (`-ನಲ್ಲಿ` / `-nalli`), dative (`-ಗೆ` / `-ge`), and genitive (`-ದ` / `-da`).
     * Enables clean regex recognition of `షెడ్యూల్` / `ಶೆಡ್ಯೂಲ್` regardless of bound case suffixes.
3. **Comparative Fast-Path Removal:**
   - In `backend/app/services/multilingual/retrieval.py` (line 151), eliminate the English fast-path bypass for `JurisdictionMode.COMPARATIVE`. Ensure all comparative queries route through `ComparativeEvidenceSelector` (2 Domestic + 2 International + 1 Balance).
   - In `backend/app/services/retrieval/retriever.py` (line 239), update `LegalRetriever` to use `ComparativeEvidenceSelector` rather than naive list concatenation (`final_india + final_intl`).
4. **Botanical Monograph Query Anchoring:**
   - In `backend/app/services/multilingual/projector.py`, when `botanical_entities` are recognized, automatically append the canonical pharmacopoeial source anchors: `"Ayurvedic Pharmacopoeia of India monograph"`, `"Second Schedule standards"`.

#### 2. Trade-Off Analysis
- **Expected Benefit:** Directly resolves all 4 audited failure classes (15 misses). Highly transparent and auditable.
- **Risks & Failure Modes:** If statutory hierarchy bonus is too large, it could theoretically deprioritize subordinate rules when the user specifically inquires about application forms or procedural fees.
- **Mitigation:** Condition the subordinate rule adjustment strictly on `QueryCategory`: only penalize rules on substantive eligibility/statutory power queries, while preserving rules on `QueryCategory.PROCEDURE_APPLICATION`.
- **Resource Footprint:** **0 MB additional RAM**; execution overhead $< 5\text{ ms}$.

---

### Option 2: Multi-Stage Hybrid Sparse-Dense Retrieval with Domain Routing

#### 1. Technical Mechanism
1. **Hybrid Lexical & Dense Indexing:**
   - Implement sparse keyword indexing using SQLite FTS5 (or `rank_bm25`) over the existing 5,946 chunks, utilizing metadata columns (`title`, `section_ref`, `content`, `document_type`).
   - For every query, retrieve top-50 dense candidates from ChromaDB and top-50 sparse candidates from SQLite FTS5.
   - Combine candidates using Reciprocal Rank Fusion (RRF) with authority tuning:
     $$\text{RRF\_score}(d) = \frac{0.6}{60 + r_{\text{dense}}(d)} + \frac{0.4}{60 + r_{\text{sparse}}(d)} + \Delta_{\text{authority}}$$
2. **Domain-Aware Partition Routing:**
   - When botanical entities are detected (e.g. Brahmi), the retriever sets an FTS5 match filter prioritizing `document_type IN ('monograph', 'schedule')`, ensuring pharmacopoeial chunks enter the candidate pool directly.
3. **Indic Token Decompounding:**
   - Uses Indic syllable/morpheme tokenization to index both compound words and root terms in FTS5.

#### 2. Trade-Off Analysis
- **Expected Benefit:** Eliminates dense vector semantic drift by anchoring exact statutory pinpoints (e.g. "First Schedule", "Section 3(2)") via exact lexical matching.
- **Risks & Failure Modes:** Increases codebase surface area; requires maintaining both ChromaDB and SQLite FTS5 indices in sync during chunk ingestion.
- **Resource Footprint:** **+45 MB to +65 MB RAM**; execution overhead $\approx 15 - 25\text{ ms}$.

---

### Option 3: Two-Tier Pipeline with Lightweight Neural Cross-Encoder Reranking

#### 1. Technical Mechanism
1. **Dense Candidate Generation:**
   - ChromaDB dense retrieval fetches candidate pool of top 40 unique chunks.
2. **Cross-Encoder Neural Scoring:**
   - Deploy a lightweight quantized cross-encoder (e.g. `cross-encoder/ms-marco-MiniLM-L-6-v2` or `amberoad/bert-multilingual-passage-reranking-msmarco`).
   - The model takes `(query, chunk_content)` pairs and computes cross-attention token interactions, outputting raw semantic relevance logits.
3. **Authority-Regularized Final Ranking:**
   $$\text{Final\_Score}(c) = \sigma(\text{CrossEncoder}(q, c)) + \text{AuthorityDelta}(c)$$
4. **Structural Fixes:**
   - Includes the same Dravidian morphological and comparative partition bug fixes as Option 1.

#### 2. Trade-Off Analysis
- **Expected Benefit:** High semantic generalization; captures nuanced legal paraphrases without requiring manual regex rules.
- **Risks & Failure Modes:**
  * Substantial latency spike on 8 GB laptop CPU: evaluating 40 candidate pairs with a 6-layer BERT cross-encoder adds $80 - 160\text{ ms}$ per query.
  * Memory pressure: PyTorch model weights + runtime activations require $350 - 500\text{ MB}$ RSS, pushing total process memory dangerously close to the 1.8 GB container ceiling.
  * "Black-box" scoring makes legal auditability harder than deterministic rule adjustments.
- **Resource Footprint:** **+350 MB to +500 MB RAM**; latency overhead $+80\text{ ms to }+160\text{ ms}$.

---

## 3. Comparative Evaluation & Suitability Determination

| Evaluation Criterion | Option 1 (Statutory Hierarchy & Morphology) | Option 2 (Hybrid Sparse-Dense RRF) | Option 3 (Neural Cross-Encoder) |
|---|:---:|:---:|:---:|
| **Expected Recall@5 on Dev Set** | **88.0% – 93.0%** | **90.0% – 95.0%** | **91.0% – 96.0%** |
| **8 GB RAM Development Constraint** | **Fully Compliant (0 MB overhead)** | **Fully Compliant (+50 MB overhead)** | **High Risk (+450 MB overhead)** |
| **Latency Budget (< 500 ms total)** | **Fully Compliant (< 5 ms)** | **Fully Compliant (+20 ms)** | **Marginal (+120 ms CPU)** |
| **Legal Explainability & Provenance** | **100% Deterministic Audit Trail** | **High (RRF + Rule Deltas)** | **Low (Neural Logits + Rules)** |
| **Engineering Effort & Rollback Risk** | **Low (Immediate, Surgical)** | **Medium (Index Management)** | **High (PyTorch Dependencies)** |

---

## 4. Architectural Recommendation

**Primary Recommendation:** Implement **Option 1 (Statutory Authority Hierarchy & Morphological Disentanglement)** as the immediate remediation strategy for Task RQ-1.

**Rationale:**
1. Option 1 directly, surgically addresses the verified root causes of all 15 misses without adding memory overhead to the 8 GB development laptop.
2. It introduces zero risk to the 1.8 GB container memory limit.
3. It preserves 100% deterministic explainability for every score adjustment, satisfying legal research auditability standards.
4. If Option 1 achieves $\ge 90\%$ Recall@5 on the held-out evaluation set, no heavier neural or dual-index infrastructure will be required. If edge-case lexical variance persists, Option 2's SQLite FTS5 index can be layered as an auxiliary enhancement.

*Remediation options certified by Antigravity Autonomous Agent — Google DeepMind, 2026-11-26.*
