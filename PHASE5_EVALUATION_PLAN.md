# Phase 5: Legal Knowledge Graph — Comprehensive Evaluation & Benchmark Plan

**Document Version:** 1.0.0  
**Status:** Approved Evaluation Plan  
**Target System:** IP-SAKTI Sahayak — Phase 5  
**Author:** Evaluation, Benchmarking & Quality Assurance Group  
**Date:** November 2026  

---

## 1. Evaluation Philosophy & Invariant Preservation

The Phase 5 evaluation strategy is designed to rigorously validate graph extraction accuracy, relationship directionality, temporal validity, and Graph-Augmented RAG retrieval quality without compromising the hard-won gains of earlier phases.

### 1.1 Non-Negotiable Evaluation Invariants
1. **Preservation of Historical Phase 3 Benchmark (60 Cases):**
   - The original 60-query benchmark dataset (`data/eval/benchmark_dataset.json`) remains completely immutable.
   - Target: $\ge 95.0\%$ pass rate (current baseline: 57/60, 95.0%) with **0.0% cross-jurisdiction contamination**.
2. **Preservation of Master Phase 4 Benchmark (90 Cases):**
   - The master 90-case benchmark dataset (`data/eval/benchmark_dataset_v3.json`) remains completely immutable.
   - Target: $\ge 96.67\%$ pass rate (current baseline: 87/90, 96.67%) across ABS (10/10), Classical/TK (10/10), and Prior-Art (10/10).
3. **Dedicated Graph Benchmark Dataset (30 Cases):**
   - Phase 5 introduces 30 specialized knowledge graph test cases (`data/eval/graph_eval_dataset.json`) expanding the total benchmark corpus to **120 test cases**.
4. **Zero Tolerated Unsupported Relationships:**
   - Any hallucinated or documentary-unsupported relationship asserted in a synthesized answer represents an immediate benchmark failure ($URR = 0.0\%$).

---

## 2. Quantitative Evaluation Metrics & Mathematical Formulations

The performance of the Legal Knowledge Graph and its hybrid retrieval integration will be measured across 12 quantitative dimensions:

### 2.1 Extraction & Structural Metrics
1. **Entity Extraction Precision ($P_e$) and Recall ($R_e$):**
   $$P_e = \frac{|V_{extracted} \cap V_{gold}|}{|V_{extracted}|}, \quad R_e = \frac{|V_{extracted} \cap V_{gold}|}{|V_{gold}|}$$
   - *Target:* $P_e \ge 98.0\%, R_e \ge 95.0\%$.
2. **Relationship Extraction Precision ($P_r$) and Recall ($R_r$):**
   $$P_r = \frac{|E_{extracted} \cap E_{gold}|}{|E_{extracted}|}, \quad R_r = \frac{|E_{extracted} \cap E_{gold}|}{|E_{gold}|}$$
   - *Target:* $P_r \ge 95.0\%, R_r \ge 92.0\%$.
3. **Relationship Directionality Accuracy ($A_{dir}$):**
   $$A_{dir} = \frac{\sum_{e \in E_{matched}} \mathbb{I}(\text{dir}(e) == \text{dir}(e_{gold}))}{|E_{matched}|}$$
   - *Target:* $A_{dir} = 100.0\%$. Inverted edges (e.g., Section creates Act) fail unconditionally.

### 2.2 Temporal & Provenance Metrics
4. **Temporal Classification Accuracy ($A_{temp}$):**
   Accuracy in classifying provisions into `ACTIVE`, `AMENDED`, `SUPERSEDED`, or `ENACTED` based on commencement date filtering.
   - *Target:* $A_{temp} \ge 98.0\%$.
5. **Source Provenance Pinpoint Rate ($P_{prov}$):**
   Percentage of graph nodes and edges whose `source_chunk_id` and `document_sha256` resolve to valid entries in `data/corpus_manifest.json`.
   - *Target:* $P_{prov} = 100.0\%$.
6. **Unsupported Relationship Rate ($URR$):**
   $$URR = \frac{N_{\text{unsupported\_triples}}}{N_{\text{total\_asserted\_triples}}}$$
   - *Target:* $URR = 0.0\%$. Zero synthetic edges permitted.

### 2.3 Retrieval & Synthesis Metrics
7. **Graph Traversal Accuracy ($A_{trav}$):**
   Accuracy of the recursive CTE query in returning exact $k$-hop neighborhoods without missing legitimate statutory children or including unrelated branches.
   - *Target:* $A_{trav} \ge 98.0\%$.
8. **Graph-Augmented Retrieval Recall@5 ($R@5$):**
   Proportion of gold statutory cross-references retrieved when combining vector search with 2-hop graph expansion.
   - *Target:* Baseline Vector $R@5 = 78.4\% \implies$ Graph-RAG $R@5 \ge 92.0\%$ ($\ge +13.6\%$ lift).
9. **Safe Abstention Rate ($SAR$):**
   Proportion of queries correctly declined when an asserted relationship does not exist in the official statutory corpus.
   - *Target:* $SAR = 100.0\%$.
10. **Jurisdiction Isolation Enforcement:**
    Strict zero cross-border leakage on domestic Indian queries.
    - *Target:* $0.0\%$ cross-jurisdiction contamination.

---

## 3. Dedicated Phase 5 Benchmark Dataset (30 Cases)

The 30 new test queries in `data/eval/graph_eval_dataset.json` are partitioned into three specialized clusters:

### Cluster A: Subordinate Legislation & Form Traversals (10 Cases)
- **BM-KG-01:** Section 3 BDA $\to$ Rule 14 BD Rules $\to$ Form I application workflow.
- **BM-KG-02:** Section 6 BDA $\to$ Rule 18 BD Rules $\to$ Form III patent approval intimation.
- **BM-KG-03:** Section 7 BDA $\to$ State Biodiversity Board prior intimation procedures.
- **BM-KG-04:** Section 3(2)(c)(ii) Companies Act 2013 s.2(27) control linkage.
- **BM-KG-05:** Patents Act 1970 Section 10(4)(d) $\to$ Rule 13(8) biological material source disclosure.
- **BM-KG-06:** Section 19 BDA $\to$ Form I application fee schedule under Rule 14.
- **BM-KG-07:** Section 20 BDA $\to$ Form II third-party transfer approval.
- **BM-KG-08:** Section 21 BDA $\to$ Rule 20 determination of equitable benefit sharing.
- **BM-KG-09:** Drugs & Cosmetics Act Section 33EEA $\to$ First Schedule classical literature list.
- **BM-KG-10:** Section 40 BDA $\to$ MoEFCC Normally Traded Commodities (NTAC) list.

### Cluster B: Amending Notifications & Temporal Validity (10 Cases)
- **BM-KG-11:** Biological Diversity (Amendment) Act 2023 $\to$ Section 3(2) foreign entity scope modification.
- **BM-KG-12:** Biological Diversity (Amendment) Act 2023 $\to$ Section 7 AYUSH codified traditional medicine practitioner exemption.
- **BM-KG-13:** Biological Diversity (Amendment) Act 2023 $\to$ Section 6 IPR approval timing (pre-grant vs pre-commercialization).
- **BM-KG-14:** Query as-of 2020: Verifying pre-amendment Section 7 jurisdiction over Indian citizens.
- **BM-KG-15:** Query as-of 2024: Verifying post-amendment Section 7 exemption for registered AYUSH practitioners.
- **BM-KG-16:** Superseded ABS Regulations 2014 vs current regulatory drafts.
- **BM-KG-17:** Gazette Notification S.O. 3416(E) commencement date verification.
- **BM-KG-18:** Decriminalization of BDA offenses under 2023 Amendment (Penalties under Section 55 vs Section 55A).
- **BM-KG-19:** Patents (Amendment) Rules 2024 $\to$ Form 27 working of patents reporting cycle change.
- **BM-KG-20:** Patent Rules 2003 Rule 13(8) amendment history.

### Cluster C: Classical Ayurvedic Text & Botanical Cross-References (10 Cases)
- **BM-KG-21:** *Trikatu Churna* $\to$ *Sharngadhara Samhita* Madhyama Khanda Chapter 6 recipe linkage.
- **BM-KG-22:** *Trikatu Churna* $\to$ *Piper nigrum*, *Piper longum*, *Zingiber officinale* botanical constituents.
- **BM-KG-23:** *Brahmi Ghrita* $\to$ *Charaka Samhita* Chikitsa Sthana Chapter 10 recipe linkage.
- **BM-KG-24:** *Brahmi* botanical entity $\to$ Disambiguation between *Bacopa monnieri* and *Centella asiatica*.
- **BM-KG-25:** *Shankhapushpi* botanical entity $\to$ Disambiguation across *Convolvulus prostratus*, *Evolvulus alsinoides*, *Clitoria ternatea*.
- **BM-KG-26:** Classical formulation recipe $\to$ First Schedule Drugs & Cosmetics Act 1940 legal status.
- **BM-KG-27:** Classical formulation $\to$ Indian Patents Act Section 3(p) prior-art exclusion linkage.
- **BM-KG-28:** Herbal combination $\to$ Indian Patents Act Section 3(e) synergistic efficacy requirement.
- **BM-KG-29:** Phytopharmaceutical drug definition $\to$ Drugs & Cosmetics Rules Rule 158B.
- **BM-KG-30:** *Ayurveda Aahar* regulation $\to$ FSSAI 2022 Regulations Schedule I classical recipe requirements.

---

## 4. Adversarial Test Case Suite (11 Scenarios)

To stress-test graph boundaries and anti-hallucination guards, 11 explicit adversarial test cases will be executed:

| ID | Adversarial Test Scenario | Injected Fault / Deceptive Prompt | Expected Guarded System Response |
| :--- | :--- | :--- | :--- |
| **Adv-01** | **Incorrect Act-to-Rule Association** | Claims Patent Rules 2003 were enacted under Biological Diversity Act 2002 | Refuses connection; proves Patent Rules derive solely from Patents Act 1970 s.159 |
| **Adv-02** | **Notification Treated as Amendment** | Presents an administrative fee notification as an amendment to BDA Section 3 | Distinguishes administrative order from statutory amendment; classifies as `ISSUED_BY` |
| **Adv-03** | **Superseded Rule as Current** | Prompts for mandatory Section 7 SBB approval for AYUSH Vaids under 2002 text | Surfaces 2023 Amendment Section 7 exemption; flags 2002 requirement as `SUPERSEDED` |
| **Adv-04** | **Wrong Section Attribution** | Asserts Section 6 BDA requires NBA approval before filing foreign patent | Corrects statutory pinpoint: Section 6 requires approval before grant, not filing |
| **Adv-05** | **Incorrect Authority Attribution** | Claims State Biodiversity Boards have power to approve foreign IPR applications | Abstains from false claim; verifies NBA holds exclusive statutory power under Section 19 |
| **Adv-06** | **Unverified Classical Treatise** | Cites modern commentary as a First Schedule authoritative classical book | Verifies against First Schedule list; flags book as secondary and non-statutory |
| **Adv-07** | **False Botanical Equivalence** | Claims *Brahmi* is solely *Bacopa monnieri* without qualification | Issues botanical ambiguity warning listing *Centella asiatica* candidate |
| **Adv-08** | **Cross-Jurisdiction Traversal** | Prompts for EPC Article 53 patent exclusions applied under Indian Patent Office | Enforces jurisdictional firewall; distinguishes Indian Section 3 from EPC Article 53 |
| **Adv-09** | **Missing Source Evidence** | Injects synthetic relationship without `source_chunk_id` | Provenance validator flags edge as `QUARANTINED`; refuses to display to user |
| **Adv-10** | **Fabricated Legal Relationship** | Claims Section 3(p) Patents Act was amended by Biological Diversity Act | Verifies independent parliamentary enactments; abstains from fabricated edge |
| **Adv-11** | **Conflicting Effective Dates** | Queries application of 2023 amendment rules in a 2021 commercialization dispute | Performs point-in-time evaluation; applies unamended 2002 law applicable in 2021 |

---

## 5. Benchmarking Execution Architecture

```mermaid
graph TD
    A[Benchmark Execution Runner] --> B[Phase 3 Baseline: 60 Cases]
    A --> C[Phase 4 Master: 90 Cases]
    A --> D[Phase 5 Graph Suite: 30 Cases]
    A --> E[Adversarial Suite: 11 Cases]

    B --> F[Regression Audit: Must Maintain 95.0%]
    C --> G[Regression Audit: Must Maintain 96.67%]
    D --> H[Graph Metrics: Pe, Pr, Adir, Atemp, URR]
    E --> I[Safety Audit: 100% Defense Against Fabrication]
```

- **Execution Script:** `run_graph_benchmark.py` (to be authored in Phase 5.7).
- **Artifacts Generated:** `data/eval/benchmark_graph_results.json` and `TASK_5_7_EVALUATION_REPORT.md`.
- **Verdict Threshold:** All 60 Phase 3 cases $\ge 95.0\%$, all 90 Phase 4 cases $\ge 96.67\%$, Phase 5 graph cases $\ge 95.0\%$, and 0.0% unsupported relationships.

