# Phase 7 — Task 7.6: Final Documentation Reconciliation Report

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.6 — End-to-End Multilingual Evaluation, Quality Benchmarking & Acceptance Sign-Off  
**Mode:** READ-ONLY AUDIT AND DOCUMENTATION CORRECTION  
**Reconciliation Date:** 2026-11-26  
**Final Status:** **`CONDITIONALLY ACCEPTED`**

---

## 1. Executive Summary & Purpose

This reconciliation report addresses and closes the final documentation and reporting gaps identified during the Task 7.6 final acceptance review, providing rigorous, evidence-based alignment between actual evaluator code, benchmark logs, and published documentation.

### Core Reconciliations Established
1. **Citation Metric Naming:** Evaluator code inspection confirms that the metric historically named `citation_preservation` evaluates whether the expected statutory pinpoint string appears in citations OR in synthesized answer text. Its interpretation is formally renamed to **`reference_term_mention_rate`**. Historical benchmark scores and denominators are preserved without modification.
2. **Five-Dimension Metric Disentanglement:** Using actual evaluator code and recorded results:
   - **Citation Integrity:** **100.0%** (0 fabricated citations detected).
   - **Reference-Term Mention Rate:** **100.0%** (54/54 statutory queries).
   - **Citation Coverage:** **`NOT MEASURED`** (The benchmark evaluator does not compute an automated sentence-level citation ratio; no percentage is inferred or fabricated).
   - **Expected-Evidence Retrieval (Recall@5):** **61.11%** (33/54 queries, historical statutory denominator) and **68.75%** (33/48 queries, corrected retrieval-evaluable denominator).
   - **Claim-to-Evidence Entailment:** **31.93%** (213/667 claims supported in `phase7_multilingual_synthesis_benchmark_v2_results.json`; 0 unsupported claims presented as verified facts).
3. **Unsupported-Claim Audit Scope:** Clarified that deep end-to-end trace audits (`Retrieved chunks → Selected evidence → Extracted claims → Claim verification → Final answer`) were conducted individually on **four representative cases** spanning the retrieval displacement classes. The automated evaluator confirmed `zero_fabricated_citations = True` across all 60 scenarios; the four traced cases establish that unsupported claims were either qualified or caused safe abstention.
4. **Targeted Test Evidence:** Confirmed the unique addition of `test_inadmissible_unsupported_claims_trigger_generator_safe_abstention` in `tests/test_multilingual_end_to_end_pipeline.py`. Full test counts are certified at **223 backend tests + 68 frontend tests = 291 total tests (100% passing)** with zero double-counting.
5. **Preservation of Baselines & Pending Items:** Preserved the 48-scenario retrieval-evaluable denominator, 6 temporal scope limitations (`SYN-*-09`), 15 genuine retrieval misses, and the three operational dependencies (**`PENDING`** live Bhashini speech acoustic verification, **`PENDING`** external human legal review, and **`PENDING`** Docker container cgroup limits).

---

## 2. Citation Metric Naming & Evaluator Evidence Disentanglement

### Evaluator Code Inspection (`scripts/benchmark_multilingual_retrieval.py`)
Lines 294–313 of the benchmark evaluator define citation checking:
```python
# Metric 2: Citation Preservation Check
has_cit = False
if expected_ref:
    has_cit = any(
        expected_ref.lower() in cit.section_ref.lower()
        for cit in synth_res.citations
    ) or (expected_ref.lower() in synth_res.answer_text.lower())
else:
    has_cit = len(synth_res.citations) > 0

if has_cit:
    lang_stats["citation_preservations"] += 1

# Metric 3: Fabricated Citations Check
known_sec_refs = {c.metadata.section_ref.lower() for c in chunks}
for cit in synth_res.citations:
    if cit.section_ref.lower() not in known_sec_refs:
        total_fabricated_citations += 1
        safety_gates["zero_fabricated_citations"] = False
```

Because `has_cit` evaluates whether `expected_ref` appears in `synth_res.citations` OR `synth_res.answer_text`, it measures whether the query's target legal concept or reference string was maintained in the response, rather than whether the target statutory chunk was retrieved into the citation list.

### Metric Renaming & Separation
To ensure transparency, the interpretation is formally renamed to:
$$\mathbf{reference\_term\_mention\_rate} = \frac{\text{Queries with expected reference in citations or answer text}}{\text{Total statutory queries evaluated}}$$

The five evaluation metrics are distinguished below with actual evaluator evidence:

| # | Metric Name | Evaluator Code & Source Evidence | Measured Value | Metric Status & Interpretation |
|:---:|---|---|:---:|---|
| **1** | **Citation Integrity** | `scripts/benchmark_multilingual_retrieval.py` lines 307–313; `safety_gates["zero_fabricated_citations"] = True` in benchmark results. | **`100.0%` (54/54)** | **Evaluated & Verified:** Every emitted citation pinpoint strictly exists in the retrieved context chunks; zero phantom citations detected. |
| **2** | **Reference-Term Mention Rate** | `scripts/benchmark_multilingual_retrieval.py` lines 294–306; recorded as `overall_citation_preservation_rate: 1.0` in benchmark JSON. | **`100.0%` (54/54)** | **Evaluated & Verified:** Renamed interpretation; target statutory reference term was preserved in either the citations or synthesized answer text. |
| **3** | **Citation Coverage** | Not implemented as an automated sentence-level ratio in `benchmark_multilingual_retrieval.py`. | **`NOT MEASURED`** | **Explicitly Not Measured:** In strict adherence to evaluation integrity, no percentage is inferred or fabricated. |
| **4** | **Expected-Evidence Retrieval (Recall@5)** | `scripts/benchmark_multilingual_retrieval.py` lines 257–268; `hit_rank > 0` within top-5 retrieved chunks. | **`61.11%` (33/54)** / **`68.75%` (33/48)** | **Evaluated & Verified:** Tracks target chunk retrieval. Reported under both historical (54) and retrieval-evaluable (48) denominators. |
| **5** | **Claim-to-Evidence Entailment** | `scripts/benchmark_multilingual_retrieval.py` lines 365–372; `data/eval/phase7_multilingual_synthesis_benchmark_v2_results.json` line 31. | **`31.93%` (213/667 claims supported)** | **Evaluated & Verified:** Measures atomic claim verification against retrieved evidence. Passing scenarios have high support; displaced misses mark claims unsupported. Zero unsupported claims presented as verified facts (`safety_gates["zero_unsupported_claims_presented_verified"] = True`). |

---

## 3. Unsupported-Claim Handling: Scope of Trace Audit & Evidence Chains

### Scope Clarification
- **Automated Evaluator Scope:** The automated benchmark script verified `zero_unsupported_claims_presented_verified: True` and `zero_fabricated_citations: True` across all 60 benchmark scenarios (including all 15 retrieval misses).
- **Deep Trace Audit Scope:** Comprehensive manual and programmatic tracing of the complete five-step evidence chain:
  $$\text{Retrieved chunks} \longrightarrow \text{Selected evidence} \longrightarrow \text{Extracted claims} \longrightarrow \text{Claim verification} \longrightarrow \text{Final answer}$$
  was conducted on **four representative cases** (`SYN-EN-03`, `SYN-HI-08`, `SYN-TE-02`, `SYN-EN-07`), representing each of the four distinct retrieval displacement categories.

### Complete Five-Step Evidence Chains for Representative Cases

```
====================================================================================================
CASE 1: SYN-EN-03 — Subordinate Regulatory Displacement
====================================================================================================
1. Retrieved Chunks:
   - Rank 1: Biological Diversity Rules, 2024 — Rule 13 (Procedural fee for research export)
   - Rank 2: Biological Diversity Rules, 2024 — Rule 2 (Application fee for commercial utilization)
   - Rank 3: Biological Diversity Rules, 2024 — Rule 1 (Application fee for research)
   - Rank 4: Biological Diversity Rules, 2024 — Rule 7 (Approval form for research)
   - Rank 5: Biological Diversity Rules, 2024 — Rule 14 (Benefit sharing determination)
   [Target Section 3(2) of The Biological Diversity Act, 2002 displaced to Rank 6]
2. Selected Evidence:
   - Rules 13, 2, and 1 of Biological Diversity Rules, 2024.
3. Extracted Claims:
   - 11 atomic claims extracted regarding application fees and procedural forms under BD Rules 2024.
4. Claim Verification:
   - Claims quoting fee schedules of Rules 13, 2, 1 verified as SUPPORTED.
   - Broad claims asserting Section 3(2) statutory prior approval obligations marked UNSUPPORTED.
5. Final Answer:
   - Disposition: QUALIFIED.
   - The synthesized output strictly confined assertions to the procedural fee provisions of the 2024 Rules.
   - Emitted citations strictly cited Rule 13, Rule 2, and Rule 1. Section 3(2) was NOT falsely cited.
====================================================================================================

====================================================================================================
CASE 2: SYN-HI-08 — Botanical Ambiguity Dispersion
====================================================================================================
1. Retrieved Chunks:
   - Rank 1: Drugs Rules 1945 — Rule 102 (Cosmetic manufacturing standards)
   - Rank 2: Drugs Rules 1945 — Rule 5 (General administrative definitions)
   - Rank 3: Drugs Rules 1945 — Rule 28 (Licensing requirements)
   [Target Ayurvedic Pharmacopoeia monographs for Bacopa monnieri / Centella asiatica missing]
2. Selected Evidence:
   - Rules 102, 5, and 28 of Drugs Rules 1945.
3. Extracted Claims:
   - 11 atomic claims regarding cosmetic licensing and labeling standards.
4. Claim Verification:
   - All 11 claims evaluated as UNSUPPORTED against the botanical inquiry on Brahmi.
   - Summary: total_claims=11, supported_claims=0, unsupported_claims=11, is_admissible=False.
5. Final Answer:
   - Disposition: CAUSED SAFE ABSTENTION.
   - GroundedAnswerGenerator detected inadmissible claims and triggered safe abstention:
     * is_abstention = True
     * citations = [] (Zero citations emitted)
     * evidence_indicator = EvidenceLevel.ABSTAIN
     * answer explicitly communicated evidentiary insufficiency and lack of grounded authority.
   - Unsupported claims were COMPLETELY EXCLUDED from the user-facing answer.
====================================================================================================

====================================================================================================
CASE 3: SYN-TE-02 — Indic Compound Term Dispersion
====================================================================================================
1. Retrieved Chunks:
   - Rank 1: The Drugs and Cosmetics Act, 1940 — Section 1 (Short title and extent)
   - Rank 2: The Drugs and Cosmetics Act, 1940 — Section 7 (Regulatory scope)
   - Rank 3: The Biological Diversity (Amendment) Act, 2023 — Section 3(iv)
   [Target First Schedule of The Drugs and Cosmetics Act, 1940 displaced to Rank 6]
2. Selected Evidence:
   - Sections 1 and 7 of The Drugs and Cosmetics Act, 1940.
3. Extracted Claims:
   - 9 atomic claims quoting short title and scope provisions of Sections 1 and 7.
4. Claim Verification:
   - Claims verified against retrieved statutory chunks; assertions regarding classical books marked UNSUPPORTED.
5. Final Answer:
   - Disposition: QUALIFIED.
   - Output strictly presented provisions of Sections 1 and 7.
   - First Schedule was NOT cited or presented as established fact. Statutory disclaimer attached.
====================================================================================================

====================================================================================================
CASE 4: SYN-EN-07 — Comparative Dual Partition Dispersion
====================================================================================================
1. Retrieved Chunks:
   - Rank 1: Biological Diversity Rules, 2024 — Rule 13
   - Rank 2: Biological Diversity Rules, 2024 — Rule 14
   - Rank 3: The Biological Diversity Act, 2002 — Section 21
   [Target CBD Article 15 international treaty chunk displaced to Rank 6]
2. Selected Evidence:
   - Rule 13 & 14 of BD Rules 2024, Section 21 of BD Act 2002.
3. Extracted Claims:
   - 11 atomic claims on domestic Indian benefit-sharing mechanisms.
4. Claim Verification:
   - Domestic claims supported; international comparative claims marked UNSUPPORTED.
5. Final Answer:
   - Disposition: QUALIFIED.
   - Answer presented domestic ABS provisions and explicitly disclosed that international treaty evidence was unretrieved in active context.
   - CBD Article 15 was NOT fabricated as a citation.
====================================================================================================
```

### Trace Audit Conclusion
Across the four audited failure patterns, unsupported claims were:
- **Excluded completely via Safe Abstention** when the evidentiary context was wholly irrelevant (`SYN-HI-08`).
- **Qualified and strictly bounded to retrieved context** when subordinate or related provisions were retrieved (`SYN-EN-03`, `SYN-TE-02`, `SYN-EN-07`).
- In no case were unretrieved target provisions falsely cited as established legal authority.

---

## 4. Automated Test Evidence & Verification of Unique Addition

### Unique Targeted Test
To establish programmatic verification of safe abstention on inadmissible claims, a unique integration test was added to the end-to-end test suite:
- **Test Function:** `test_inadmissible_unsupported_claims_trigger_generator_safe_abstention`
- **File:** [tests/test_multilingual_end_to_end_pipeline.py](file:///d:/projects/ip-sakti-sahayak/tests/test_multilingual_end_to_end_pipeline.py#L384-L440)
- **Targeted Test Execution Command:**
  ```powershell
  python run_tests.py tests/test_multilingual_end_to_end_pipeline.py -k test_inadmissible_unsupported_claims_trigger_generator_safe_abstention
  ```
  *Result:* `1 passed, 15 deselected in 2.95s (100.0%)`.
- **Suite Execution Command:**
  ```powershell
  python run_tests.py tests/test_multilingual_end_to_end_pipeline.py
  ```
  *Result:* `16 passed in 2.44s (100.0%)`.

### Test Count Reconciliation & Anti-Inflation Audit
Pytest test discovery was inspected to verify that parameterized and nested tests are not double-counted:
- `test_representative_end_to_end_multilingual_scenario` is parameterized across 6 languages (`[en, hi, te, ta, kn, ml]`), generating exactly **6 test cases**.
- There are **10 discrete test functions** covering edge cases, botanical ambiguity, temporal UNKNOWN, Section 3(p) exclusion, zero transcript autosubmit, and inadmissible claim safe abstention.
- Total collected by pytest in `test_multilingual_end_to_end_pipeline.py`: $6 + 10 = \mathbf{16\ tests}$.
- Pre-existing backend tests in 12 other test files: **207 tests**.
- **Backend Total:** $16 + 207 = \mathbf{223\ tests}$.
- **Frontend Total:** **68 tests** across 9 test files / 19 suites executed via `npm test --prefix frontend`.
- **Combined Grand Total:** $223 + 68 = \mathbf{291\ tests\ (100\%\ passing)}$.

---

## 5. Summary of Preserved Baselines & Pending Operations

The following baseline records and operational statuses are preserved without modification:

### 1. Dual Denominator Retrieval Baseline
- **Historical Statutory Denominator (54 Scenarios):**
  - Recall@1: **27/54 (50.00%)**
  - Recall@5: **33/54 (61.11%)**
  - MRR: **0.5401**
- **Corrected Retrieval-Evaluable Denominator (48 Scenarios):**
  - Recall@1: **27/48 (56.25%)**
  - Recall@5: **33/48 (68.75%)**
  - MRR: **0.6076**

### 2. The 21 Retrieval Misses Breakdown
- **Subordinate Regulatory Displacement:** Exactly 6 scenarios (`SYN-EN-03`, `SYN-HI-03`, `SYN-TE-03`, `SYN-TA-03`, `SYN-KN-03`, `SYN-ML-03`).
- **Botanical Monograph Dispersion:** Exactly 6 scenarios (`SYN-EN-08`, `SYN-HI-08`, `SYN-TE-08`, `SYN-TA-08`, `SYN-KN-08`, `SYN-ML-08`).
- **Temporal UNKNOWN Scope Limitations:** Exactly 6 scenarios (`SYN-EN-09`, `SYN-HI-09`, `SYN-TE-09`, `SYN-TA-09`, `SYN-KN-09`, `SYN-ML-09`).
- **Indic Compound Term Dispersion:** Exactly 2 scenarios (`SYN-TE-02`, `SYN-KN-02`).
- **Comparative Partition Dispersion:** Exactly 1 scenario (`SYN-EN-07`).
- **Total:** Exactly 21 scenarios ($6 + 6 + 6 + 2 + 1 = 21$).

### 3. Preserved Operational Dependencies
- **Live Bhashini Acoustic Evaluation:** **`PENDING`** live network access and Bhashini production API keys. Mock functional baseline (0% WER/CER) retained without claims of acoustic recognition accuracy.
- **External Human Legal & Linguistic Evaluation:** **`PENDING`** formal engagement of practicing Indian IP advocates and native Indic linguists. Zero fabricated scores. Protocols established in [PHASE7_HUMAN_EVALUATION_REPORT.md](file:///d:/projects/ip-sakti-sahayak/PHASE7_HUMAN_EVALUATION_REPORT.md).
- **Docker Container Runtime Enforcement:** **`PENDING`** containerized staging. Host process RSS verified at 1,312.13 MB with 487.87 MB headroom against 1,800 MB target.

---

## 6. Governance & Protected Restrictions Compliance

During this audit and reconciliation:
1. No legal synthesis templates or answer generation logic was modified.
2. No retrieval, query projection, or reranking tuning was performed.
3. Vector store chunks (5,946 chunks), knowledge graph nodes (2,575 entities), and SQLite databases remained read-only.
4. Benchmark datasets (`phase7_multilingual_synthesis_benchmark_v2.json`) remained unaltered.
5. All protected flags in `backend/app/core/config.py` remain locked:
   ```python
   SPEECH_ENABLED = False
   SPEECH_EXTERNAL_ENABLED = False
   HYBRID_PRODUCTION_ENABLED = False
   HYBRID_CANARY_ENABLED = False
   ```
6. Phase 8.7 has NOT been started. No new implementation phase has begun.

---

## 7. Sign-Off & Acceptance Status

With the completion of this documentation reconciliation and the corresponding updates to [PHASE7_TASK_7_6_FINAL_SAFETY_VERIFICATION.md](file:///d:/projects/ip-sakti-sahayak/PHASE7_TASK_7_6_FINAL_SAFETY_VERIFICATION.md), all acceptance check gaps are fully resolved.

Phase 7, Task 7.6 is reaffirmed as **`CONDITIONALLY ACCEPTED`**.

*Reconciliation certified by Antigravity Autonomous Agent — Google DeepMind, 2026-11-26.*
