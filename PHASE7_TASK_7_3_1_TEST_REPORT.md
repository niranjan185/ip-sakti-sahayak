# Phase 7 — Task 7.3.1: Multilingual Retrieval & Comparative Evidence Remediation
# Automated Test Report

**Project:** IP-SAKTI Sahayak  
**Repository:** `d:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.3.1 — Multilingual Retrieval & Comparative Evidence Remediation  
**Status:** ALL TESTS PASSED (161 / 161 — 100% Success Rate)  
**Date:** November 22, 2026  
**Execution Environment:** Windows 11, Python 3.13.0, PyTorch CPU, ChromaDB

---

## 1. Executive Summary

A comprehensive automated test campaign was executed to validate the Task 7.3.1 remediation changes. The verification strategy covered:
1. **Dedicated Remediation Tests:** Authoring `tests/test_multilingual_synthesis_remediation.py` containing 14 focused tests verifying dataset corrections, cross-lingual retrieval, bilingual projection disambiguation, comparative evidence selection, and temporal UNKNOWN claim extraction.
2. **Full Subsystem Regressions:** Executing existing test suites across multilingual synthesis (25 tests), multilingual NLU (57 tests), multilingual retrieval (10 tests), standard retrieval (12 tests), jurisdiction routing (13 tests), and API security (30 tests).
3. **Outcome:** All **161 automated tests passed** with **zero failures**, **zero errors**, and **zero regressions**.

---

## 2. Test Execution Summary Table

| Test Suite File | Subsystem / Focus Area | Tests Executed | Passed | Failed | Duration | Status |
|---|---|:---:|:---:|:---:|:---:|:---:|
| `tests/test_multilingual_synthesis_remediation.py` | Task 7.3.1 Remediation Core | 14 | 14 | 0 | 2.53s | **PASSED** |
| `tests/test_multilingual_synthesis.py` | Multilingual Synthesis & Verification | 25 | 25 | 0 | 3.70s | **PASSED** |
| `tests/test_multilingual_nlu.py` | Indic NLU, Language ID & Normalization | 57 | 57 | 0 | 2.23s | **PASSED** |
| `tests/test_multilingual_retrieval.py` | Cross-Lingual Retrieval & Projections | 10 | 10 | 0 | 33.33s | **PASSED** |
| `tests/test_retrieval.py` | ChromaDB & Legal Retrieval MVP | 12 | 12 | 0 | 5.10s | **PASSED** |
| `tests/test_jurisdiction_routing.py` | Dual-Jurisdiction Routing & Isolation | 13 | 13 | 0 | 14.20s | **PASSED** |
| `tests/test_api_security.py` | API Hardening & Middleware Security | 30 | 30 | 0 | 23.29s | **PASSED** |
| **Total Cumulative Verification** | **Full Remediation & Regression Envelope** | **161** | **161** | **0** | **84.38s** | **100% SUCCESS** |

---

## 3. Dedicated Remediation Test Suite Breakdown (`test_multilingual_synthesis_remediation.py`)

The 14 tests in `tests/test_multilingual_synthesis_remediation.py` provide targeted regression guards for the root causes remediated in Task 7.3.1:

### Group 1: Benchmark Dataset Corrections & Immutability
- **`test_v2_benchmark_dataset_corrections` (PASSED):**
  - Asserts that `phase7_multilingual_synthesis_benchmark_v2.json` contains exactly 60 scenarios.
  - Verifies that Scenario 06 (`SYN-*-06`) points to the authoritative PIB Delhi press release chunk (`doc-ayurvedic_aahar_products-p1`) with section reference `Page 1` across all 6 languages.
  - Verifies that Scenario 09 (`SYN-*-09`) is classified as a scope limitation with `temporal_status: "UNKNOWN"`, expected reference `UNKNOWN`, and target chunk `scope_limitation_unnotified_draft_rules`.
- **`test_historical_v1_benchmark_dataset_untouched` (PASSED):**
  - Verifies that the historical benchmark file (`data/eval/phase7_multilingual_synthesis_benchmark.json`) has not been modified or overwritten, preserving the historical baseline.

### Group 2: Cross-Lingual Retrieval Weaknesses
- **`test_ayurveda_aahar_reranker_boost` (PASSED):**
  - Verifies that `AuthorityAwareReranker` applies the Rule 1 exemption and +0.18 boost to `doc-ayurvedic_aahar_products-p1` when query framing is `QueryCategory.LABELLING_REGULATORY`, ranking it at position 1.
- **`test_ayurveda_aahar_query_framing` (PASSED):**
  - Verifies that queries containing "ayurveda aahar" or "fssai" without patent terms are classified as `QueryCategory.LABELLING_REGULATORY`.
- **`test_ayurveda_aahar_claim_extraction` (PASSED):**
  - Verifies that `MultilingualClaimExtractor` extracts `ayurveda_aahar_regulatory_exclusion` claims from synthesized statements in English and Indic languages.
- **`test_kannada_article_vidhi_extraction` (PASSED):**
  - Verifies that Kannada queries mentioning `ವಿಧಿ 15` under CBD extract `Article 15` and `Convention on Biological Diversity` as projection anchors.
- **`test_tamil_section_to_article_disambiguation` (PASSED):**
  - Verifies that Tamil queries mentioning `சிபிடி பிரிவு 15` properly disambiguate the vernacular "section" term to `Article 15` of the CBD.
- **`test_scenario_01_concept_only_projection` (PASSED):**
  - Verifies that concept-only Traditional Knowledge queries without explicit section numbers project `Section 3(p)` across English, Hindi, Kannada, and Malayalam.

### Group 3: Comparative Evidence Selector Architecture
- **`test_comparative_selector_balanced_partition` (PASSED):**
  - Verifies that when both domestic (India) and international partitions have $\ge 2$ candidates, `ComparativeEvidenceSelector` selects exactly 2 domestic + 2 international + 1 next-best candidate.
- **`test_comparative_selector_sparse_international` (PASSED):**
  - Verifies graceful fallback when only 1 international candidate exists: includes the 1 international candidate, backfills 4 domestic candidates, and records an evidentiary gap warning in explainability metadata.
- **`test_comparative_selector_deduplication` (PASSED):**
  - Verifies strict chunk deduplication by `chunk_id` while preserving candidate ranking.
- **`test_comparative_selector_fail_closed_isolation` (PASSED):**
  - Verifies fail-closed isolation in single-jurisdiction modes: international chunks are blocked when mode is `INDIA`, and Indian chunks are blocked when mode is `INTERNATIONAL`.

### Group 4: Answer Synthesis & Temporal Governance
- **`test_comparative_synthesis_preserves_both_jurisdictions` (PASSED):**
  - Verifies that `MultilingualAnswerSynthesisService` renders both domestic (`Part A`) and international (`Part B`) sections with citations from both jurisdictions for comparative queries.
- **`test_temporal_unknown_synthesis_and_claim_extraction` (PASSED):**
  - Verifies that queries evaluated with `temporal_status="UNKNOWN"` produce explicit temporal validity notices and extract `temporal_unknown_in_force_status` claims with `temporal_scope="UNKNOWN"`.

---

## 4. Subsystem Regression Suite Verification

### 4.1 Multilingual Synthesis Suite (`test_multilingual_synthesis.py` — 25/25 PASSED)
- Verified deterministic template generation across all 6 languages (`en`, `hi`, `te`, `ta`, `kn`, `ml`).
- Verified exact citation provenance formatting with canonical tag preservation.
- Verified claim extraction and two-tier semantic entailment alignment.
- Verified cross-lingual contradiction detection on Section 3(p) patentability claims.
- Verified safe abstention triggering when evidence is empty or below threshold.

### 4.2 Indic NLU Suite (`test_multilingual_nlu.py` — 57/57 PASSED)
- Verified script-based language identification for Devanagari, Telugu, Tamil, Kannada, Malayalam, and Latin.
- Verified Indic Unicode text normalization (NFC, zero-width space/joiner stripping, punctuation unification).
- Verified legal reference extraction for acts, sections, rules, and articles across Indic scripts.
- Verified protected legal glossary term matching without lexical corruption.
- Verified ADR-011 botanical taxonomy recognition and ambiguity detection (Brahmi $\rightarrow$ *Bacopa monnieri* / *Centella asiatica*).

### 4.3 Multilingual Retrieval Suite (`test_multilingual_retrieval.py` — 10/10 PASSED)
- Verified bilingual query projection across all four retrieval strategies (Strategy A, B, C, D).
- Verified pure English bypass preservation (0% query mutation for explicit statutory queries).
- Verified candidate deduplication and authority-aware score computation.
- Verified dual-pool candidate retrieval with jurisdiction boundary enforcement.

### 4.4 Jurisdiction Routing & Security (`test_jurisdiction_routing.py` & `test_api_security.py` — 43/43 PASSED)
- Verified fail-closed jurisdiction routing: 0% cross-jurisdiction leakage.
- Verified API middleware security: CSP headers, request size limits (64 KB cap), rate limiting, and 500 error sanitization.
- Verified zero secret or internal path disclosure.

---

## 5. Security & Safety Invariant Audit

| Legal Safety Invariant | Check Description | Automated Test Result |
|---|---|:---:|
| **Zero Citation Hallucination** | Every generated citation maps to a verified chunk ID in the evidence pool. | **0 fabricated citations** |
| **Jurisdiction Boundary Isolation** | Mode `INDIA` never returns international treaties; Mode `INTERNATIONAL` never returns Indian acts. | **0 contaminations** |
| **Temporal Tri-State Preservation** | Status `UNKNOWN` is never promoted to `ACTIVE` or assumed valid without gazette proof. | **100% compliant** |
| **ADR-011 Botanical Ambiguity** | Vernacular taxon names with multiple species are never collapsed into a single species. | **100% compliant** |
| **Zero External Network Calls** | Embedding and vector retrieval operate completely offline using local weights. | **100% compliant** |
| **Production Guard Enforcement** | Production and canary flags remain explicitly disabled (`False`). | **100% compliant** |

---

## 6. Conclusion

Task 7.3.1 has been verified with 100% pass rates across all 161 automated test cases. The implementation is mathematically stable, architecturally sound, and ready for formal sign-off.
