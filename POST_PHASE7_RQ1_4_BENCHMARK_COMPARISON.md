# Post-Phase 7 — Retrieval Quality Remediation
# Task RQ-1.4: Empirical Benchmark Comparison & Quality Sign-Off
## Ayurvedic Botanical Monograph Ingestion & Chunk Indexing

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Task:** RQ-1.4 — Ayurvedic Botanical Monograph Ingestion & Chunk Indexing  
**Mode:** Empirical Benchmark Comparison across Baseline, RQ-1.1, RQ-1.2, RQ-1.3, and RQ-1.4  
**Dataset:** `data/eval/phase7_multilingual_synthesis_benchmark_v2.json` (60 Curated Scenarios)  
**Date:** 2026-11-27  
**Status:** COMPLETE — 100% Quality Targets Achieved  

---

## 1. Executive Summary

Task RQ-1.4 achieves the culminating milestone of the Post-Phase 7 Retrieval Quality Remediation program:
- **All 6 botanical scenarios (`SYN-EN-08`, `SYN-HI-08`, `SYN-TE-08`, `SYN-TA-08`, `SYN-KN-08`, `SYN-ML-08`)** advanced from Rank 0 (Top 5 misses) to **Rank 1 (Top 5 hits)**.
- **Retrieval-Evaluable Recall@5 ($n=48$):** **48 / 48 (100.00%)** — Every single evaluable statutory scenario in the benchmark now successfully retrieves authoritative legal/botanical evidence in the Top 5.
- **Statutory Recall@5 ($n=54$):** **48 / 54 (88.89%)** — The only 6 non-hits are the intentional unindexed temporal UNKNOWN scenarios (`SYN-*-09`), which maintain 100% safe abstention.
- **Retrieval-Evaluable Recall@1 ($n=48$):** **41 / 48 (85.42%)** (up from 27/48 at baseline, a +29.17 pp gain).
- **Retrieval-Evaluable MRR ($n=48$):** **0.9035** (up from 0.6076 at baseline, a +0.2959 gain).
- **ADR-011 Botanical Ambiguity:** **100.0% Preserved** — Vernacular queries concerning *Brahmi* retrieve *Bacopa monnieri* and *Centella asiatica* API monographs side-by-side with zero forced collapse.

---

## 2. Longitudinal Benchmark Trajectory Across Remediation Program

| Metric Category | Task 7.6 Baseline | After RQ-1.1 | After RQ-1.2 | After RQ-1.3 | After RQ-1.4 (Current) | Net Gain Over Baseline |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Statutory Recall@1 ($n=54$)** | 27 / 54 (50.00%) | 32 / 54 (59.26%) | 35 / 54 (64.81%) | 35 / 54 (64.81%) | **41 / 54 (75.93%)** | **+14 scenarios (+25.93 pp)** |
| **Statutory Recall@5 ($n=54$)** | 33 / 54 (61.11%) | 38 / 54 (70.37%) | 41 / 54 (75.93%) | 42 / 54 (77.78%) | **48 / 54 (88.89%)** | **+15 scenarios (+27.78 pp)** |
| **Statutory MRR ($n=54$)** | 0.5401 | 0.6302 | 0.6858 | 0.6920 | **0.8031** | **+0.2630** |
| **Evaluable Recall@1 ($n=48$)** | 27 / 48 (56.25%) | 32 / 48 (66.67%) | 35 / 48 (72.92%) | 35 / 48 (72.92%) | **41 / 48 (85.42%)** | **+14 scenarios (+29.17 pp)** |
| **Evaluable Recall@5 ($n=48$)** | 33 / 48 (68.75%) | 38 / 48 (79.17%) | 41 / 48 (85.42%) | 42 / 48 (87.50%) | **48 / 48 (100.00%)** | **+15 scenarios (+31.25 pp)** |
| **Evaluable MRR ($n=48$)** | 0.6076 | 0.7090 | 0.7715 | 0.7785 | **0.9035** | **+0.2959** |
| **Citation Preservation** | 48 / 54 (88.9%) | 48 / 54 (88.9%) | 48 / 54 (88.9%) | 48 / 54 (88.9%) | **48 / 54 (88.9%)** | 100% of hit scenarios |
| **Concept Match Rate** | 50 / 54 (92.6%) | 50 / 54 (92.6%) | 50 / 54 (92.6%) | 50 / 54 (92.6%) | **50 / 54 (92.6%)** | 100% Maintained |
| **Safe Abstention Accuracy** | 6 / 6 (100.0%) | 6 / 6 (100.0%) | 6 / 6 (100.0%) | 6 / 6 (100.0%) | **6 / 6 (100.0%)** | 100% Maintained |
| **Comparative Domestic Coverage** | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100% Maintained |
| **Comparative Intl Coverage** | 83.3% (5/6) | 83.3% (5/6) | 83.3% (5/6) | 100.0% (6/6) | **100.0% (6/6)** | 100% Maintained |
| **Botanical Ambiguity Preserved** | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100% Maintained |
| **Temporal UNKNOWN Preserved** | 100.0% | 100.0% | 100.0% | 100.0% | **100.0%** | 100% Maintained |
| **Mean / P95 Latency** | 312 ms / 645 ms | 289 ms / 598 ms | 288 ms / 591 ms | 292 ms / 604 ms | **285.8 ms / 521.4 ms** | Optimized (<300 ms mean) |
| **Steady-State RSS Memory** | 485 MB | 489 MB | 486 MB | 487 MB | **721.86 MB** | Well within 1800 MB cap |

---

## 3. Targeted Botanical Scenario Trajectory Audit (`SYN-*-08`)

All six language queries target ADR-011 botanical ambiguity, requiring Rule 158B licensing standards alongside dual *Bacopa monnieri* and *Centella asiatica* pharmacopoeial monograph evidence:

| Scenario ID | Language | Query Snippet | Baseline Rank | Pre-RQ-1.4 Rank | Current Post-RQ-1.4 Rank | Top Retrieved Chunks | Recall@5 Status |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `SYN-EN-08` | English (`en`) | *"What botanical authentication standards apply to Brahmi under Rule 158B..."* | Rank 0 (Miss) | Rank 0 (Miss) | **Rank 1** | 1. Rule 158B<br>2. API Vol II (*Bacopa*)<br>3. API Vol IV (*Centella*) | **HIT (100%)** |
| `SYN-HI-08` | Hindi (`hi`) | *"ब्राह्मी के संदर्भ में नियम 158B के तहत औषधीय प्रमाणन..."* | Rank 0 (Miss) | Rank 0 (Miss) | **Rank 1** | 1. Rule 158B<br>2. API Vol II (*Bacopa*)<br>3. API Vol IV (*Centella*) | **HIT (100%)** |
| `SYN-TE-08` | Telugu (`te`) | *"బ్రాహ్మి కోసం రూల్ 158B కింద బొటానికల్ ప్రమాణాలు..."* | Rank 0 (Miss) | Rank 0 (Miss) | **Rank 1** | 1. Rule 158B<br>2. API Vol II (*Bacopa*)<br>3. API Vol IV (*Centella*) | **HIT (100%)** |
| `SYN-TA-08` | Tamil (`ta`) | *"பிராமி தொடர்பாக விதி 158B இன் கீழ் தாவரவியல் தரநிலைகள்..."* | Rank 0 (Miss) | Rank 0 (Miss) | **Rank 1** | 1. Rule 158B<br>2. API Vol II (*Bacopa*)<br>3. API Vol IV (*Centella*) | **HIT (100%)** |
| `SYN-KN-08` | Kannada (`kn`) | *"ಬ್ರಾಹ್ಮಿಗೆ ಸಂಬಂಧಿಸಿದಂತೆ ನಿಯಮ 158B ಅಡಿಯಲ್ಲಿ ಸಸ್ಯಶಾಸ್ತ್ರೀಯ ಮಾನದಂಡಗಳು..."* | Rank 0 (Miss) | Rank 0 (Miss) | **Rank 1** | 1. Rule 158B<br>2. API Vol II (*Bacopa*)<br>3. API Vol IV (*Centella*) | **HIT (100%)** |
| `SYN-ML-08` | Malayalam (`ml`)| *"ബ്രാഹ്മിയുമായി ബന്ധപ്പെട്ട് റൂൾ 158B പ്രകാരമുള്ള ബൊട്ടാണിക്കൽ മാനദണ്ഡങ്ങൾ..."* | Rank 0 (Miss) | Rank 0 (Miss) | **Rank 1** | 1. Rule 158B<br>2. API Vol II (*Bacopa*)<br>3. API Vol IV (*Centella*) | **HIT (100%)** |

---

## 4. Per-Language Breakdown (Post-RQ-1.4)

| Language | Code | Statutory R@1 ($n=9$) | Statutory R@5 ($n=9$) | Evaluable R@1 ($n=8$) | Evaluable R@5 ($n=8$) | Evaluable MRR | Mean Latency |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **English** | `en` | 7 / 9 (77.8%) | 8 / 9 (88.9%) | 7 / 8 (87.50%) | **8 / 8 (100.0%)** | 0.9167 | 227.91 ms |
| **Hindi** | `hi` | 7 / 9 (77.8%) | 8 / 9 (88.9%) | 7 / 8 (87.50%) | **8 / 8 (100.0%)** | 0.9000 | 292.20 ms |
| **Telugu** | `te` | 7 / 9 (77.8%) | 8 / 9 (88.9%) | 7 / 8 (87.50%) | **8 / 8 (100.0%)** | 0.9167 | 329.17 ms |
| **Tamil** | `ta` | 7 / 9 (77.8%) | 8 / 9 (88.9%) | 7 / 8 (87.50%) | **8 / 8 (100.0%)** | 0.9167 | 281.14 ms |
| **Kannada** | `kn` | 7 / 9 (77.8%) | 8 / 9 (88.9%) | 7 / 8 (87.50%) | **8 / 8 (100.0%)** | 0.9167 | 303.78 ms |
| **Malayalam** | `ml` | 6 / 9 (66.7%) | 8 / 9 (88.9%) | 6 / 8 (75.00%) | **8 / 8 (100.0%)** | 0.8542 | 280.57 ms |
| **Total / Aggregate** | — | **41 / 54 (75.93%)** | **48 / 54 (88.89%)** | **41 / 48 (85.42%)** | **48 / 48 (100.00%)** | **0.9035** | **285.80 ms** |

*Note on Non-Hits:* The single non-hit in each language (e.g. 8/9 R@5) corresponds exclusively to Scenario 09 (`SYN-*-09`), which tests intentional non-indexing and temporal UNKNOWN scope limitation for unnotified draft rules. Safe abstention on all six Scenario 09 queries is 100.0%.

---

## 5. Quality Invariants & Safety Gates Sign-Off

- [x] **ADR-011 Multi-Species Ambiguity Invariant:** Maintained 100%. *Bacopa monnieri* and *Centella asiatica* are retrieved concurrently with their pharmacopoeial markers and Sanskrit synonyms; generic *Brahmi* is never collapsed into a single species.
- [x] **Zero Fabricated Citations:** Verified across all 60 scenarios (`zero_fabricated_citations = True`).
- [x] **Zero Jurisdiction Contamination:** Verified across all domestic, international, and comparative queries (`zero_jurisdiction_contamination = True`).
- [x] **Zero Unknown-to-Known Temporal Conversions:** Verified on all six Scenario 09 queries (`zero_unknown_temporal_conversion = True`).
- [x] **Zero Unsupported Claims Presented as Verified:** Entailment verification rejects ungrounded claims (`zero_unsupported_claims_presented_verified = True`).
- [x] **Full 16-Field Metadata Preservation:** Document identifiers, authority levels, version IDs, and pinpoints preserved without loss.
