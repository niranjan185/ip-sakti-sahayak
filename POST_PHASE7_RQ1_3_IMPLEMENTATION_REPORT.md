# Post-Phase 7 — Retrieval Quality Remediation
# Task RQ-1.3: Implementation Report
## English Comparative Fast-Path Elimination & Routing Remediation

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Task:** RQ-1.3 — English Comparative Fast-Path Elimination & Routing Remediation  
**Mode:** Controlled Implementation & Regression Verification  
**Date:** 2026-11-27  
**Status:** COMPLETE — Fully Implemented, Tested, Benchmarked, and Verified  

---

## 1. Executive Summary

Task RQ-1.3 eliminates the English comparative fast-path bypass identified in the RQ-0 audit and solves the final non-botanical retrieval miss in the Phase 7 Task 7.6 benchmark:
- **Scenario:** `SYN-EN-07`
- **Query:** *"How do international ABS obligations under Article 15 of the CBD compare with Indian domestic biodiversity requirements?"*
- **Jurisdiction:** `COMPARATIVE`
- **Expected Authority:** `Convention on Biological Diversity (CBD), 1992`, `Article 15` (`doc-cbd-1992-art-15`).
- **Baseline Result:** Rank 0 in Top 5 (Relegated to Rank 7 due to sequential concatenation of domestic chunks).
- **Remediated Result:** **Rank 3 / Rank 4 in Top 5** (100% Hit in Top 5; Nagoya Protocol Article 15 at Rank 3, CBD Article 15 at Rank 4).

Through targeted architectural remediation in `CrossLingualRetriever` and `ComparativeEvidenceSelector`, all comparative queries—regardless of whether they are formulated in English or an Indic language—now undergo coordinated dual-retrieval and balanced evidence selection. Simultaneously, the single-jurisdiction fast-path for pure English queries (`INDIA` or `INTERNATIONAL`) is strictly preserved to maintain sub-100ms latency.

---

## 2. Root Cause Analysis

### The English Bypass Defect
In [backend/app/services/multilingual/retrieval.py](file:///d:/projects/ip-sakti-sahayak/backend/app/services/multilingual/retrieval.py#L150-L155), pure English queries without cross-lingual projection were unconditionally short-circuited directly to `LegalRetriever.retrieve()`:
```python
# PREVIOUS DEFECTIVE CODE:
if projection.source_language == LanguageCode.ENGLISH and not projection.has_projection:
    base_resp = self.base_retriever.retrieve(request, apply_reranking=apply_reranking)
    base_resp.bilingual_projection = projection.model_dump()
    return base_resp, projection
```

### The Downstream Monopoly Defect
In [backend/app/services/retrieval/retriever.py](file:///d:/projects/ip-sakti-sahayak/backend/app/services/retrieval/retriever.py#L238-L249), `LegalRetriever.retrieve()` handled `JurisdictionMode.COMPARATIVE` by independently fetching `final_india` (5 chunks) and `final_intl` (5 chunks), but then joined them via simple concatenation:
```python
# PREVIOUS BASE RETRIEVER MERGE:
combined_chunks = final_india + final_intl
```
Because `combined_chunks[:5]` contained only `final_india`, domestic Indian chunks monopolized all 5 available top slots (`chunks[0]` through `chunks[4]`). The highest-ranking international chunks (including Nagoya Article 15 at 1.0000 and CBD Article 15 at 0.9918) were pushed into `chunks[5]` through `chunks[9]`. When the benchmark evaluator checked `chunks[:5]`, the international provision was recorded as a miss.

In contrast, Indic queries (`SYN-HI-07`, `SYN-TE-07`, `SYN-TA-07`, `SYN-KN-07`, `SYN-ML-07`) proceeded past line 155 to `ComparativeEvidenceSelector.select_comparative_evidence()`, which guaranteed a 2 domestic + 2 international + 1 next-best allocation, successfully ranking CBD Article 15 in the top 5.

---

## 3. Architectural Remediation Details

### A. Routing Remediation in `CrossLingualRetriever`
In [backend/app/services/multilingual/retrieval.py](file:///d:/projects/ip-sakti-sahayak/backend/app/services/multilingual/retrieval.py#L150-L177):
1. Jurisdiction mode normalization was moved **ahead** of the fast-path check.
2. The English fast-path condition was strictly scoped to **single-jurisdiction modes** (`active_mode != JurisdictionMode.COMPARATIVE`):
```python
# REMEDIATED IMPLEMENTATION:
# Normalize jurisdiction mode
raw_mode = (
    request.jurisdiction.value
    if hasattr(request.jurisdiction, "value")
    else str(request.jurisdiction)
)
valid_modes = {m.value for m in JurisdictionMode}
if raw_mode not in valid_modes:
    return (
        RetrievalResponse(
            query=clean_query,
            jurisdiction=JurisdictionMode.INDIA,
            total_retrieved=0,
            chunks=[],
            india_chunks=[],
            international_chunks=[],
            disclaimer=LEGAL_DISCLAIMER,
            bilingual_projection=projection.model_dump(),
        ),
        projection,
    )
active_mode = JurisdictionMode(raw_mode)

# For pure English queries without projection targeting a single jurisdiction
# (INDIA or INTERNATIONAL), fast-path via base retriever to preserve minimal latency (<100ms).
# Comparative queries MUST always proceed to coordinated dual-retrieval and
# balanced ComparativeEvidenceSelector regardless of query language.
if (
    projection.source_language == LanguageCode.ENGLISH
    and not projection.has_projection
    and active_mode != JurisdictionMode.COMPARATIVE
):
    base_resp = self.base_retriever.retrieve(request, apply_reranking=apply_reranking)
    base_resp.bilingual_projection = projection.model_dump()
    return base_resp, projection
```

### B. Relevance-Aware Selection & Evidentiary Gaps in `ComparativeEvidenceSelector`
In [backend/app/services/multilingual/comparative_selector.py](file:///d:/projects/ip-sakti-sahayak/backend/app/services/multilingual/comparative_selector.py#L48-L180):
1. Added `min_relevance_threshold: float = 0.0` parameter to `select_comparative_evidence`.
2. When `min_relevance_threshold > 0.0`, candidates scoring below the threshold are excluded from quota filling and recorded with `allocation_slot="EXCLUDED_BELOW_THRESHOLD"`.
3. If an entire partition lacks provisions meeting the threshold, `evidentiary_gap` is populated with an explicit, structured warning rather than silently filling slots with irrelevant provisions:
```python
if n_dom == 0 and n_intl == 0:
    if below_threshold_ids:
        evidentiary_gap = "Evidentiary Gap: Zero domestic and zero international provisions met the minimum relevance threshold."
    else:
        evidentiary_gap = "Zero domestic and zero international provisions retrieved."
elif n_dom == 0:
    if below_threshold_ids:
        evidentiary_gap = "Evidentiary Gap: No domestic statutory provisions met the minimum relevance threshold for comparative analysis."
    else:
        evidentiary_gap = "Evidentiary Gap: No domestic statutory provisions retrieved for comparative analysis."
elif n_intl == 0:
    if below_threshold_ids:
        evidentiary_gap = "Evidentiary Gap: No international treaty or instrument provisions met the minimum relevance threshold for comparative analysis."
    else:
        evidentiary_gap = "Evidentiary Gap: No international treaty or instrument provisions retrieved for comparative analysis."
```
4. Backward Compatibility: Default `min_relevance_threshold = 0.0` ensures that all existing unit tests and callers continue to operate without behavioral change.

### C. Balanced Evidence Invariants Preserved
When both jurisdictions contain viable evidence:
- Minimum 2 domestic chunks are guaranteed.
- Minimum 2 international chunks are guaranteed.
- 1 slot is allocated to the highest-scoring next-best chunk across both partitions.
- Remaining retrieved chunks follow after index 5, preserving total retrieved counts and partition lists (`india_chunks`, `international_chunks`).

---

## 4. Verification and Safety Gate Compliance

| Invariant / Safety Gate | Verification Method | Result |
| :--- | :--- | :---: |
| **Fail-Closed Jurisdiction Isolation** | Tested single-jurisdiction requests with foreign keywords | **PASS** — Zero cross-contamination |
| **English Comparative Routing** | Tested `SYN-EN-07` and comparative queries | **PASS** — Both domestic and international in Top 5 |
| **English Non-Comparative Fast-Path** | Tested `SYN-EN-01` (`INDIA` mode) | **PASS** — Fast-path preserved, zero projection anchors |
| **Relevance-Aware Selection** | Tested sub-threshold mock chunks with threshold 0.50 | **PASS** — Irrelevant chunks excluded, gaps reported |
| **Citation Provenance & Pinpoints** | Inspected 16-field metadata on retrieved chunks | **PASS** — 100% provenance preserved |
| **Production Guard Flags** | Inspected `config.py` settings | **PASS** — All speech/hybrid flags `False`/`0.0` |
| **Zero Regressions** | Evaluated all 59 other benchmark scenarios | **PASS** — Zero regressions |

---

## 5. Artifacts and Source Links

- Initial Inspection: [POST_PHASE7_RQ1_3_INITIAL_INSPECTION.md](file:///d:/projects/ip-sakti-sahayak/POST_PHASE7_RQ1_3_INITIAL_INSPECTION.md)
- Remediated Retriever: [backend/app/services/multilingual/retrieval.py](file:///d:/projects/ip-sakti-sahayak/backend/app/services/multilingual/retrieval.py#L150-L177)
- Remediated Selector: [backend/app/services/multilingual/comparative_selector.py](file:///d:/projects/ip-sakti-sahayak/backend/app/services/multilingual/comparative_selector.py#L48-L180)
- Dedicated Test Suite: [tests/test_rq1_3_english_comparative_retrieval.py](file:///d:/projects/ip-sakti-sahayak/tests/test_rq1_3_english_comparative_retrieval.py)
- Test Report: [POST_PHASE7_RQ1_3_TEST_REPORT.md](file:///d:/projects/ip-sakti-sahayak/POST_PHASE7_RQ1_3_TEST_REPORT.md)
- Benchmark Comparison: [POST_PHASE7_RQ1_3_BENCHMARK_COMPARISON.md](file:///d:/projects/ip-sakti-sahayak/POST_PHASE7_RQ1_3_BENCHMARK_COMPARISON.md)
