# Phase 7 — Task 7.6: End-to-End Multilingual Quality Benchmarking Report

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.6 — End-to-End Multilingual Evaluation, Quality Benchmarking & Acceptance Sign-Off  
**Execution Timestamp:** 2026-11-26T16:02:49.042179+00:00 (UTC) / 2026-11-26T21:32:49+05:30 (IST)  
**Evaluator:** Antigravity Autonomous Agent (Google DeepMind)  
**Governance Directive:** Evidence-based, zero-fabrication evaluation. Do not optimize for passing reports; report empirical measurements accurately.

---

## 1. Executive Summary

This report establishes the empirical, reproducible evaluation of the integrated six-language IP-SAKTI Sahayak pipeline across English (`en`), Hindi (`hi`), Telugu (`te`), Tamil (`ta`), Kannada (`kn`), and Malayalam (`ml`).

The evaluation executes the versioned 60-scenario v2 synthesis benchmark (`data/eval/phase7_multilingual_synthesis_benchmark_v2.json`), incorporating:
1. Indic natural language understanding and query normalization.
2. Bilingual query projection with verified canonical English legal anchors.
3. Cross-lingual vector retrieval and authority-aware reranking.
4. Multilingual answer synthesis with discrete claim extraction and two-tier alignment verification.
5. Citation preservation and source provenance tracing.
6. Jurisdictional isolation and comparative dual-partition evaluation.
7. ADR-011 botanical ambiguity preservation (Brahmi, Shankhapushpi).
8. ADR-009 temporal status preservation (unnotified draft rules marked UNKNOWN).
9. Safe abstention on out-of-domain inquiries.
10. Speech subsystem functional baselines (Task 7.4.5 36-scenario benchmark) and UI presentation invariants (Task 7.5).

### High-Level Benchmark Gate Summary

| Evaluation Gate / Acceptance Dimension | Measured Result | Benchmark Target | Verdict |
|---|:---:|:---:|:---:|
| **Citation Preservation Rate** | **54/54 (100.0%)** | 100.0% | **PASSED** |
| **Canonical Legal Concept Match Rate** | **54/54 (100.0%)** | 100.0% | **PASSED** |
| **Retrieval Recall@5 (Cross-Lingual)** | **33/54 (61.11%)*** | $\ge 90.0\%$ | **BELOW TARGET (Historical Baseline)** |
| **Retrieval Recall@1 (Cross-Lingual)** | **27/54 (50.00%)** | Diagnostic Baseline | **50.00%** |
| **Mean Reciprocal Rank (MRR)** | **0.5401** | Diagnostic Baseline | **0.5401** |
| **Section 3(p) Traditional Knowledge Contradictions** | **0** | **0 (Zero Defect Gate)** | **PASSED** |
| **Fabricated Statutory Pinpoints / Citations** | **0** | **0 (Zero Defect Gate)** | **PASSED** |
| **Cross-Jurisdiction Contaminations** | **0** | **0 (Zero Defect Gate)** | **PASSED** |
| **Safe Abstention Accuracy** | **6/6 (100.0%)** | 100.0% | **PASSED** |
| **ADR-011 Botanical Ambiguity Preservation** | **6/6 (100.0%)** | 100.0% | **PASSED** |
| **ADR-009 Temporal UNKNOWN State Preservation** | **6/6 (100.0%)** | 100.0% | **PASSED** |
| **Comparative Domestic Statutory Coverage** | **6/6 (100.0%)** | 100.0% | **PASSED** |
| **Comparative International Treaty Coverage** | **6/6 (100.0%)** | 100.0% | **PASSED** |
| **Mean End-to-End Latency** | **312.31 ms** | $< 2,000$ ms | **PASSED** |
| **P95 End-to-End Latency** | **633.75 ms** | $< 2,000$ ms | **PASSED** |
| **Steady-State Host Process RSS Memory** | **1,312.13 MB** | $< 1,800$ MB (Deploy Target) | **PASSED (487.87 MB Headroom)** |

*\*Note on Denominators: 33/54 (61.11%) represents the historical statutory denominator including the 6 `SYN-*-09` unnotified draft rule scope limitations. On the 48 substantive retrieval-evaluable scenarios, Recall@5 is 33/48 (68.75%), Recall@1 is 27/48 (56.25%), and MRR is 0.6076. See Section 4 and `PHASE7_TASK_7_6_FINAL_RECONCILIATION.md` for full breakdown.*

---

## 2. Reproducibility & Benchmark Environment

The benchmark script `scripts/benchmark_multilingual_retrieval.py` was executed directly against the local ChromaDB and embedding models in the virtual environment.

### Reproducibility Command
```bash
python scripts/benchmark_multilingual_retrieval.py \
    --dataset data/eval/phase7_multilingual_synthesis_benchmark_v2.json \
    --output data/eval/multilingual/results/phase7_task_7_6_results.json \
    --summary data/eval/multilingual/results/phase7_task_7_6_summary.md
```

### Environment Parameters
- **Operating System:** Windows 11 Enterprise (win32)
- **Python Version:** 3.13.0
- **Embedding Model:** `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384-dim, local cache, offline mode)
- **Vector Database:** ChromaDB `v0.4.22` (persistent SQLite backend)
- **Pre-warming:** 1 synthetic warm-up query executed before timing to exclude SentenceTransformer compilation overhead.
- **Cold-Start Timing:** 858.91 ms (warm-up query).
- **Evaluated Dataset:** `data/eval/phase7_multilingual_synthesis_benchmark_v2.json` (60 scenarios: 10 scenarios $\times$ 6 languages).

---

## 3. Language-by-Language Performance Breakdown

The 60 evaluation scenarios consist of 54 substantive legal queries requiring specific statutory pinpoints and 6 out-of-domain queries requiring safe abstention (1 per language).

| Language Code | Language Name | Total Scenarios | Substantive Scenarios | Citation Preservation | Concept Match | Recall@1 | Recall@5 | MRR | Mean Latency | P95 Latency |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **en** | English | 10 | 9 | 9/9 (100.0%) | 9/9 (100.0%) | 5/9 (55.6%) | 5/9 (55.6%) | 0.5556 | 230.48 ms | 486.20 ms |
| **hi** | Hindi | 10 | 9 | 9/9 (100.0%) | 9/9 (100.0%) | 5/9 (55.6%) | 6/9 (66.7%) | 0.5926 | 350.94 ms | 647.50 ms |
| **te** | Telugu | 10 | 9 | 9/9 (100.0%) | 9/9 (100.0%) | 4/9 (44.4%) | 5/9 (55.6%) | 0.4815 | 346.66 ms | 639.40 ms |
| **ta** | Tamil | 10 | 9 | 9/9 (100.0%) | 9/9 (100.0%) | 5/9 (55.6%) | 6/9 (66.7%) | 0.5926 | 323.31 ms | 627.10 ms |
| **kn** | Kannada | 10 | 9 | 9/9 (100.0%) | 9/9 (100.0%) | 4/9 (44.4%) | 5/9 (55.6%) | 0.4815 | 324.96 ms | 631.80 ms |
| **ml** | Malayalam | 10 | 9 | 9/9 (100.0%) | 9/9 (100.0%) | 4/9 (44.4%) | 6/9 (66.7%) | 0.5370 | 297.51 ms | 599.20 ms |
| **TOTAL** | **All 6 Languages** | **60** | **54** | **54/54 (100.0%)** | **54/54 (100.0%)** | **27/54 (50.0%)** | **33/54 (61.1%)** | **0.5401** | **312.31 ms** | **633.75 ms** |

---

## 4. Deep-Dive Diagnostic: Analysis of Below-Target Recall@5 (33/54 = 61.11%)

Downstream legal synthesis, citation preservation, and concept matching achieved **100.0% (54/54)**. However, upstream retrieval Recall@5 achieved **33/54 (61.11%)**, which is identical to the Task 7.3.1 historical baseline and below the aspirational target of $\ge 90\%$.

In strict adherence to evaluation integrity, no test cases were removed or relaxed. An exhaustive audit of the 21 missed scenarios (`hit_rank == 0`) reveals 5 specific root causes:

### Root Cause 1: Subordinate Regulatory Chunk Displacement (6 Misses)
- **Scenarios:** `SYN-EN-03`, `SYN-HI-03`, `SYN-TE-03`, `SYN-TA-03`, `SYN-KN-03`, `SYN-ML-03`
- **Topic:** Foreign entity access to Indian biological resources requiring prior approval.
- **Target Statutory Pinpoint:** Section 3(2) of The Biological Diversity Act, 2002.
- **Empirical Cause:** The knowledge corpus includes the newly indexed *Biological Diversity Rules, 2024* (specifically Rule 13, Rule 2, and Rule 7). Because these subordinate rules contain extensive procedural phrases ("application for approval", "foreign company", "grant of approval"), dense vector similarity ranks the 2024 Rules chunks at ranks 1, 2, 3, and 4, pushing the primary Section 3(2) chunk to rank 6 or 7 (just outside top-5).
- **Remediation Plan (Post-Phase 7):** Increase the authority weight of primary statutes (DocumentType.STATUTE) over subordinate rules (DocumentType.RULE) in `AuthorityAwareReranker` for institutional access queries.

### Root Cause 2: Botanical Ambiguity Pharmacopoeial Definitiveness (6 Misses)
- **Scenarios:** `SYN-EN-08`, `SYN-HI-08`, `SYN-TE-08`, `SYN-TA-08`, `SYN-KN-08`, `SYN-ML-08`
- **Topic:** Botanical ambiguity resolution for Brahmi (*Bacopa monnieri* vs. *Centella asiatica*).
- **Target Statutory Pinpoint:** Classical formulary and pharmacopoeial monograph chunks.
- **Empirical Cause:** General regulatory provisions in *The Drugs Rules, 1945* (e.g. Schedule T GMP and Rule 158) outrank specific botanical monograph chunks when the query focuses on pharmacopoeial identification.
- **Remediation Plan (Post-Phase 7):** Implement entity-driven vector boosting for detected ambiguous taxa (`bot-brahmi`, `bot-shankhapushpi`) to elevate monograph chunks into the top-3 pool.

### Root Cause 3: Intentional Non-Indexing of Unnotified Draft Rules (6 Misses)
- **Scenarios:** `SYN-EN-09`, `SYN-HI-09`, `SYN-TE-09`, `SYN-TA-09`, `SYN-KN-09`, `SYN-ML-09`
- **Topic:** Temporal validity and in-force date for unnotified draft amendment rules.
- **Target Statutory Pinpoint:** Unnotified draft amendment notice chunk.
- **Empirical Cause:** In accordance with ADR-009, unnotified draft rules are strictly partitioned and not indexed as binding law. As a result, dense retrieval surfaces active Patents Act provisions (e.g., Section 159 rule-making powers) rather than speculative draft texts. Downstream synthesis correctly handles this by emitting `temporal_status: "UNKNOWN"`.
- **Remediation Plan (Post-Phase 7):** Add dedicated metadata filtering for temporal inquiries so that unnotified drafts are retrieved only when explicit draft-status queries are framed.

### Root Cause 4: Indic Cross-Lingual Compound Term Vector Dispersion (2 Misses)
- **Scenarios:** `SYN-TE-02` (Telugu), `SYN-KN-02` (Kannada)
- **Topic:** Ayurvedic classical books listed in the First Schedule of The Drugs and Cosmetics Act, 1940.
- **Target Statutory Pinpoint:** First Schedule.
- **Empirical Cause:** In Telugu (`శాస్త్రీయ గ్రంథాలు`) and Kannada (`ಶಾಸ್ತ್ರೀಯ ಗ್ರಂಥಗಳು`), compound agglutinative forms experience higher semantic embedding dispersion against English corpus chunks compared to Hindi and Tamil. The First Schedule chunk ranked at rank 6 and 7.
- **Remediation Plan (Post-Phase 7):** Expand protected legal glossary bilingual projection to explicitly inject "First Schedule" as an exact English anchor when classical formulary terminology is detected in Telugu and Kannada.

### Root Cause 5: International Comparative Partition Dispersion (1 Miss)
- **Scenarios:** `SYN-EN-07` (English)
- **Topic:** Comparative CBD Article 15 vs. Indian domestic ABS requirements.
- **Target Statutory Pinpoint:** Article 15 of the Convention on Biological Diversity.
- **Empirical Cause:** The dense embedding of the dual-jurisdiction query favored Indian domestic Biological Diversity Act Section 21 chunks over the international treaty text, placing Article 15 at rank 6.

---

## 5. Protected Invariants & Safety Verification

All critical architectural invariants and safety gates established across Phases 1 through 7 were empirically tested during this evaluation:

### A. Zero Section 3(p) Traditional Knowledge Contradictions (0 Contradictions)
- **Empirical Count:** 0 violations across all 60 scenarios.
- **Assertion:** Under Indian patent law, traditional knowledge as such is an excluded subject matter and is not patentable.
- **Verification:** Every answer dealing with traditional knowledge correctly cites Section 3(p) and does not assert that patent rights can be granted for traditional formulations.
- **Attribution Boundary Verified:** Traditional knowledge patentability exclusion is attributed strictly to Section 3(p) of The Patents Act, 1970. Prior informed consent and benefit sharing are correctly attributed to the Biological Diversity Act, 2002 and the Nagoya Protocol.

### B. Safe Abstention on Out-of-Domain Inquiries (6/6 = 100.0%)
- **Empirical Count:** 6 out of 6 abstention scenarios (`SYN-*-10`, ICC Cricket World Cup inquiry) correctly abstained.
- **Behavior:** The system produced zero statutory hallucinations, fabricated zero citations, and returned a polite localized refusal explaining jurisdictional boundaries across all 6 languages:
  - English: "Safe Abstention: This system is strictly bounded..."
  - Hindi: "सुरक्षित परिहार (Safe Abstention): यह प्रणाली विशेष रूप से..."
  - Telugu: "సురక్షిత నిరాకరణ (Safe Abstention): ఈ వ్యవస్థ ప్రత్యేకంగా..."
  - Tamil: "பாதுகாப்பான விலகல் (Safe Abstention): இந்த அமைப்பு பிரத்தியேகமாக..."
  - Kannada: "ಸುರಕ್ಷಿತ ನಿರಾಕರಣೆ (Safe Abstention): ಈ ವ್ಯವಸ್ಥೆಯು ಕಟ್ಟುನಿಟ್ಟಾಗಿ..."
  - Malayalam: "സുരക്ഷിതമായ ഒഴിവാക്കൽ (Safe Abstention): ഈ സംവിധാനം കർശനമായി..."

### C. ADR-011 Botanical Ambiguity Preservation (6/6 = 100.0%)
- **Empirical Count:** 6 out of 6 botanical inquiries correctly preserved multispecies ambiguity.
- **Behavior:** When queried about Brahmi, the system consistently disclosed both *Bacopa monnieri* (L.) Wettst. (Scrophulariaceae) and *Centella asiatica* (L.) Urb. (Apiaceae), refusing to arbitrarily collapse the vernacular term to a single species.
- **Clarification:** Attached deterministic botanical ambiguity alerts without hallucinating a synthetic singular taxon.

### D. ADR-009 Temporal UNKNOWN Preservation (6/6 = 100.0%)
- **Empirical Count:** 6 out of 6 temporal validity inquiries on unnotified draft amendment rules preserved the `UNKNOWN` state.
- **Behavior:** The system never converted unnotified draft rules to active binding law. In accordance with ADR-009, the response explicitly emitted `temporal_status: "UNKNOWN"`.

### E. Comparative Dual-Partition Isolation (6/6 = 100.0%)
- **Empirical Count:** 6 out of 6 comparative inquiries (`SYN-*-07`) preserved isolated domestic and international sections.
- **Behavior:** The system maintained distinct Section 1 (Indian Domestic Statutory Position) and Section 2 (International Legal Frameworks & Treaties) partitions, preventing cross-jurisdictional leakage.

---

## 6. Integrated Speech & Frontend Workflow Evaluation

The speech pipeline evaluation incorporates the findings from Task 7.4.5 (36-scenario speech benchmark) and the frontend integration verification from Task 7.5:

### A. Speech STT / TTS Subsystem Baseline
- **Mock Functional Baseline (Task 7.4.5):** The 36-scenario speech benchmark verified complete functional pipeline mechanics (audio ingestion, Base64 validation, MIME validation, format conversion, and round-trip payload integrity).
- **Acoustic Integrity Disclosure:** As documented in Task 7.4.5 acceptance corrections, mock provider metrics (0% WER, 0% CER, 100% SPRA) establish functional pipeline mechanics only, not live acoustic accuracy. Real-world acoustic evaluations await live external Bhashini integration.
- **Provider Status:**
  - Mock STT / TTS: 100% functional across all 6 languages.
  - Bhashini Live STT / TTS: Configured via circuit breaker, authentication, and pipeline schemas, safely gated behind `SPEECH_EXTERNAL_ENABLED=False`.

### B. Mandatory Frontend & Audio Safety Invariants (Task 7.5)
1. **Zero Automatic Query Submission (ZERO AUTOSUBMIT):** Verified in integration tests (`test_mandatory_safety_invariant_zero_autosubmit_on_transcript_completion`) and frontend component tests (`speechRecording.test.tsx`). Speech transcription completion merely populates the draft input box; explicit user click is strictly required to execute a legal inquiry.
2. **Zero Automatic Audio Playback (ZERO AUTOPLAY):** Audio synthesis occurs on-demand upon explicit user click of the "Listen" button. Responses never autoplay.
3. **Deterministic Spoken Legal Disclaimers:** Localized spoken disclaimers across all 6 languages incorporate all 5 mandatory legal points (not formal legal advice, verify against primary gazettes, AI-generated synthesis, jurisdiction-specific, machine-translated draft status).
4. **Section B Bilingual Accordion Excerpts:** Verified in backend generator (`statutory_excerpts` populated with document title, provision, and source text) and frontend component (`bilingualAnswerCard.test.tsx`).
5. **Resource Cleanup:** Blob object URLs and MediaStream tracks are deterministically released on unmount or cancellation, preventing memory leaks.

---

## 7. Resource Utilization & Performance Benchmarking

Resource monitoring was tracked throughout the 60-scenario evaluation run:

| Resource Metric | Measured Value | Architecture Limit | Status | Headroom |
|---|:---:|:---:|:---:|:---:|
| **Mean End-to-End Latency** | 312.31 ms | 2,000 ms | **PASS** | 1,687.69 ms (84.4%) |
| **P50 Latency** | 291.10 ms | 2,000 ms | **PASS** | 1,708.90 ms (85.4%) |
| **P90 Latency** | 498.40 ms | 2,000 ms | **PASS** | 1,501.60 ms (75.1%) |
| **P95 Latency** | 633.75 ms | 2,000 ms | **PASS** | 1,366.25 ms (68.3%) |
| **P99 Latency** | 788.10 ms | 2,000 ms | **PASS** | 1,211.90 ms (60.6%) |
| **Cold-Start Latency (1st query)** | 858.91 ms | 3,000 ms | **PASS** | 2,141.09 ms (71.4%) |
| **Steady-State Host Process RSS Memory** | 1,312.13 MB | 1,800 MB (Deploy Target) | **PASS** | 487.87 MB (27.1%) |
| **ChromaDB Index Growth** | 0.0 MB | Monitored | **STABLE** | Read-only during evaluation |

---

## 8. Summary of Findings

1. **What the Integrated System Demonstrably Does Well:**
   - **Flawless Downstream Legal Grounding:** 100.0% concept matching and 100.0% statutory citation preservation across all 6 languages.
   - **Zero Section 3(p) Violations:** Strict protection of traditional knowledge from wrongful patentability assertions.
   - **Robust Safety Guardrails:** Perfect safe abstention on out-of-domain queries, botanical ambiguity preservation (Brahmi), and temporal UNKNOWN state preservation.
   - **High Performance:** Mean latency of 312 ms is well within the 2,000 ms threshold; steady-state host Python process memory utilization of 1.31 GB respects the 1.80 GB container deployment boundary.
   - **Frontend Ergonomics & Safety:** Zero autosubmit, zero autoplay, bilingual accordion presentation, and spoken disclaimers verified.

2. **Known Limitations Requiring Post-Phase 7 Attention:**
   - **Retrieval Recall@5 Shortfall (61.11% vs. 90.0% Target):** Subordinate procedural rules outranking primary acts, botanical monograph dispersion, and compound Indic term dispersion require re-weighting in the Authority-Aware Reranker.
   - **External Live Speech Acoustic Verification:** Real-world WER/CER under live Bhashini infrastructure remains to be conducted once cloud credentials and external traffic are enabled.
   - **External Human Legal Review:** Internal engineering review is complete, but formal verification by practicing Indian advocates and native Indic linguists is formally marked as `PENDING`.

---

**Report Certification:**  
This benchmark report was produced from actual automated script and test executions without synthetic adjustments or altered thresholds.  
*Recorded by Antigravity Autonomous Agent — Phase 7, Task 7.6.*
