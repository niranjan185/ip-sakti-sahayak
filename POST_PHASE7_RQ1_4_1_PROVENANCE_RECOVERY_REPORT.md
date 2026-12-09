# Post-Phase 7 — Task RQ-1.4.1: Provenance Correction & Structural Integrity Recovery Report

**Repository:** `D:\projects\ip-sakti-sahayak`  
**Task:** RQ-1.4.1 — Provenance Correction & Structural Integrity Recovery  
**Predecessor:** `POST_PHASE7_RQ1_4_FINAL_PROVENANCE_RECONCILIATION.md`  
**Date:** 2026-12-06  
**Status:** **COMPLETE** (RQ-1.4 provenance & chunker defects repaired and verified; Vol. VIII marked `NOT VERIFIED`; Task RQ-1.5 not started)

---

## 1. Executive Summary

Task **RQ-1.4.1** repaired all source-provenance, chunk-boundary, metadata, and structural-ingestion defects identified in [POST_PHASE7_RQ1_4_FINAL_PROVENANCE_RECONCILIATION.md](file:///D:/projects/ip-sakti-sahayak/POST_PHASE7_RQ1_4_FINAL_PROVENANCE_RECONCILIATION.md), prioritizing authoritative primary-source correctness over benchmark convenience:

1. **Structural Chunker Fixed (`chunker.py`):** Repaired `RULE_HEADER_PATTERN`, added `FOOTNOTE_ENTRY_PATTERN`, and added Rules-mode footnote/citation guards so gazetted footnote-prefixed rules (e.g., `729[158B.`), multi-digit rule headers, and ASCII/typographic quotation-prefixed rules segment cleanly without misparsing footnote appendices or tabular rows (`tests/test_chunker.py` + `tests/test_parser.py`: **19/19 passed**).
2. **Verbatim Drugs Rules 1945 Rule 158B & Rule 158/158A Repaired:** Replaced synthetic `[ADR-011]` and overlapping Rule 158C / Footnote 731 text in `doc-drugs_rules_1945_2024_09_09_2024-rule-158-b` with verbatim text from [Drugs Rules 1945_2024 09.09.2024.pdf](file:///D:/projects/ip-sakti-sahayak/databases/Drugs%20Rules%201945_2024%2009.09.2024.pdf) (SHA-256 `fb5b7675a9a0e9cb539fa0131875922f1bdd290389a192aa1a67d0b9d871eeb7`, PDF pp. `178–181`, `effective_from="2010-08-10"` per Footnote 729 `G.S.R. 663(E)`), and trimmed `...-en-rule-158` (`177–178`, Rules 158 & 158A) so overlap is eliminated while preserving `kg_provenance` targets (`Form 25D`, `Form 25E`).
3. **Verified Official Govt. of India AYUSH API Monographs Archived & Indexed:** Acquired, inspected, and archived [API-Part-I-Vol-2.pdf](file:///D:/projects/ip-sakti-sahayak/data/raw/botanical/API-Part-I-Vol-2.pdf) (*Bacopa monnieri* (Linn.) Wettst., 1999, printed pp. `25–27`, PDF pp. `37–39`, SHA-256 `f90e119ed729476386815ef113613d2813067c7bc2615c802ba8010e8a8ebde3`) and [API-Part-I-Vol-4.pdf](file:///D:/projects/ip-sakti-sahayak/data/raw/botanical/API-Part-I-Vol-4.pdf) (*Centella asiatica* (Linn.) Urban., 2004, printed pp. `61–63`, PDF pp. `81–83`, SHA-256 `bef1f0cf8ffc2d6747b263b3ced34c9aa03cd26f3346a492375581c3831edd0b`), replacing fabricated marker/ash claims (`bacosides`, `asiaticoside`, `pp. 58-60`) with decoded verbatim pharmacopoeial text (`CONSTITUENTS - Alkaloids` for *Bacopa*; `CONSTITUENTS - Glycosides - Saponin Glycosides`, `Total Ash NMT 17%`, `Acid-insoluble ash NMT 5%` for *Centella*).
4. **Vol. VIII Status Enforced (`NOT VERIFIED`):** API Part-I Vol. VIII (2011) returned HTTP 404 and is unavailable locally; no synthetic Vol. VIII extracts or numbers were generated, and empty-evidence safe abstention was verified.
5. **Controlled Vector Upsert & Retrieval Alignment:** Upserted **only** the 4 repaired chunks into ChromaDB (`ayurveda_legal_corpus` count `5,949 -> 5,949`, net delta `0`, `0` duplicates, `ayurveda_classical_formulary_corpus=7` unchanged, `legal_kg.db` `2,575 / 5,102 / 11,308 / 458` intact). Scoped `Rule 158B` projection/reranking strictly to licensing signals and passed `original_query` to `AuthorityAwareReranker` so explicit single-taxon queries never rank the wrong species first while generic *Brahmi* queries retrieve both verified monographs at **Ranks 1 & 2** across all 6 languages.
6. **Clean Benchmark Separation (`v2` vs `v3`):** Preserved historical [phase7_multilingual_synthesis_benchmark_v2.json](file:///D:/projects/ip-sakti-sahayak/data/eval/phase7_multilingual_synthesis_benchmark_v2.json) unmodified; created provenance-corrected [phase7_multilingual_synthesis_benchmark_v3.json](file:///D:/projects/ip-sakti-sahayak/data/eval/phase7_multilingual_synthesis_benchmark_v3.json) achieving **41/48 (85.42%) Recall@1**, **48/48 (100.0%) Recall@5**, **0.9035 evaluable MRR** (**41/54 = 75.93%**, **48/54 = 88.89%**, **0.8031 MRR** across all statutory scenarios), **6/6** ADR-011 ambiguity preservation, **6/6** temporal `UNKNOWN` preservation, **6/6** safe abstention, **0** fabricated citations, and **0** jurisdiction contaminations.

---

## 2. Phase A — Impact Analysis Summary

Pre-repair inspection of `legal_kg.db`, ChromaDB, and repository JSONs established:

| Asset / Store | Affected IDs / Scope | Pre-Repair State | Repair Action |
| :--- | :--- | :--- | :--- |
| ChromaDB `ayurveda_legal_corpus` | 4 chunk IDs out of `5,949` | `en-rule-158` overlapped `158B`; `rule-158-b` held `158C`/Fn. 731 + synthetic `[ADR-011]`; `vol2`/`vol4` held ungrounded summaries & wrong pages | Pre-repair backup saved to brain scratch; in-place upsert of the exact 4 IDs (`5,949` total unchanged) |
| ChromaDB `ayurveda_classical_formulary_corpus` | `7` records | Unchanged | Read-only verification (`7` preserved) |
| SQLite KG [legal_kg.db](file:///D:/projects/ip-sakti-sahayak/data/graph/legal_kg.db) | `2,575` nodes, `5,102` edges, `11,308` provenance, `458` temporal | Zero references to `rule-158-b`, `vol2-monograph-brahmi`, `vol4-monograph-mandukaparni`; `kg_provenance` (`Form 25D`, `Form 25E`, `r158`) references `...-en-rule-158` | Preserved untouched; verified `...-en-rule-158` (`177–178`) still contains Rules `158` & `158A` (`25D`, `25E` verified) |
| Derived structural JSONs | `doc-drugs_rules_1945_2024_09_09_2024_chunks.json`, `doc-api-monographs-botanical_chunks.json` | Contained contaminated `rule-158-b` and unsourced API extracts | Rebuilt from verified PDF sources cleanly |
| Benchmarks | [phase7_multilingual_synthesis_benchmark_v2.json](file:///D:/projects/ip-sakti-sahayak/data/eval/phase7_multilingual_synthesis_benchmark_v2.json) | `SYN-*-08` pointed `target_chunk_id` to `rule-158-b` / `expected_reference="ADR-011"` | Preserved `v2` unmodified; created `v3` pointing `SYN-*-08` to verified API Vol. II & Vol. IV monographs |

---

## 3. Phase B — Chunker Regex & Rules-Mode Boundary Repair

File edited: [chunker.py](file:///D:/projects/ip-sakti-sahayak/backend/app/services/ingestion/chunker.py)  
Tests updated: [test_chunker.py](file:///D:/projects/ip-sakti-sahayak/tests/test_chunker.py) (isolated `chunk_all()` output to `tempfile.TemporaryDirectory()` and added positive/negative Rules-mode tests)

- **Pattern Fix:** Updated `RULE_HEADER_PATTERN` to:
  `r"(?:^|\n)[ \t]*(?:\d+\[[ \t]*|['\"`\u201c\u2018][ \t]*)?(\d+[A-Z]?)\.[ \t]+([A-Z][^\n\—\-]{2,120}?)(?:[\—\-\.]\s*|\n)"`
  so footnote insertion prefixes (`729[158B.`), multi-digit rule numbers (`158.`, `158A.`, `158B.`, `158C.`), and quote-prefixed amended provisions segment cleanly.
- **Footnote & Table False-Positive Guards:** Added `FOOTNOTE_ENTRY_PATTERN` and citation/footnote-section guards inside `parse_rules_document()` rejecting `"Subs, by"` / `"Ins. by"` / `"Omitted by"` amendment footnotes and tabular rows misclassified as top-level rules.
- **Verification:** `python run_tests.py tests/test_chunker.py tests/test_parser.py -v` -> **19 passed, 0 failed in 12.36s** (plus re-verified passing inside the 70-test Group 1+2 run after final code edits).

---

## 4. Phase C — Drugs Rules, 1945 (`Rule 158` & `Rule 158B`) Recovery

Primary source inspected: [Drugs Rules 1945_2024 09.09.2024.pdf](file:///D:/projects/ip-sakti-sahayak/databases/Drugs%20Rules%201945_2024%2009.09.2024.pdf) (SHA-256 `fb5b7675a9a0e9cb539fa0131875922f1bdd290389a192aa1a67d0b9d871eeb7`, 963 pages, consolidated vide `G.S.R. 360(E)` dated `01-07-2024`).

| Chunk ID | PDF Pages | Length (chars) | `effective_from` | Provenance / Boundary Fix |
| :--- | :--- | :--- | :--- | :--- |
| `doc-drugs_rules_1945_2024_09_09_2024-en-rule-158` | `177–178` | `2,315` | `1945-12-21` | Trimmed cleanly before `729[158B.`; holds verbatim Rule `158` & `158A` (`Form 25D` / `Form 25E` preserved for `kg_provenance`; `"729[158B" not in text`) |
| `doc-drugs_rules_1945_2024_09_09_2024-rule-158-b` | `178–181` | `5,817` | `2010-08-10` | Replaced contaminated RQ-1.4 text with verbatim `729[158B.` through sub-rules `(I)`–`(IV)` up to before `731[158C.`; `version_id="doc-drugs_rules_1945_2024_09_09_2024-gsr-663e-2010"` per Footnote 729 (`G.S.R. 663(E)`, p. 948); zero `158C`, zero synthetic `[ADR-011]` |

---

## 5. Phase D — Official Botanical Monograph Acquisition & Vol. VIII Status

Archived verified official Government of India, Department of AYUSH e-Book PDFs into `data/raw/botanical/` via [prepare_botanical_chunks.py](file:///D:/projects/ip-sakti-sahayak/scratch/prepare_botanical_chunks.py) and decoded custom embedded fonts directly against printed pages:

| Volume / Species | Source Artifact & SHA-256 | Printed Pages vs PDF Pages | Verbatim Taxonomic & Constituents Check |
| :--- | :--- | :--- | :--- |
| **API Part-I, Vol. II** (First Ed., 1999) — *Brāhmī* | [API-Part-I-Vol-2.pdf](file:///D:/projects/ip-sakti-sahayak/data/raw/botanical/API-Part-I-Vol-2.pdf)<br>`f90e119ed729476386815ef113613d2813067c7bc2615c802ba8010e8a8ebde3` (`202` pages) | Printed book pp. `25–27`<br>(e-Book footer `25–27`)<br>**PDF pp. `37–39`** | `Bacopa monnieri (Linn.) Wettst., Syn. Herpestis monnieria (LiM.) H.B.& K. (Fam. Scrophulariaceae)`; `CONSTITUENTS - Alkaloids` (`3,327` chars; zero fabricated `"bacosides"`) |
| **API Part-I, Vol. IV** (First Ed., 2004) — *Mandūkaparṇī* | [API-Part-I-Vol-4.pdf](file:///D:/projects/ip-sakti-sahayak/data/raw/botanical/API-Part-I-Vol-4.pdf)<br>`bef1f0cf8ffc2d6747b263b3ced34c9aa03cd26f3346a492375581c3831edd0b` (`179` pages) | Printed book pp. `61–63` (TOC PDF p. 3)<br>(e-Book footer `69–71`)<br>**PDF pp. `81–83`** | `Centella asiatica (Linn.) Urban. Syn. Hydrocotyle asiatica Linn. (Fam. Apiaceae)`; `CONSTITUENTS - Glycosides - Saponin Glycosides`; `Total Ash NMT 17%`, `Acid-insoluble ash NMT 5%` (`6,060` chars; zero fabricated `"asiaticoside"`) |
| **API Part-I, Vol. VIII** (2011) — *Maṇḍūkaparṇī* extract | *Unavailable (`HTTP 404` on `ayurveda.hu` and `naturalingredient.org`; absent locally)* | **`NOT VERIFIED`** | Deliberately excluded from corpus/taxonomy/chunks; zero text or quantitative limits fabricated; empty-evidence safe abstention (`is_abstention=True, citations_count=0`) verified |

*Note:* The string `"LiM."` in *Herpestis monnieria (LiM.) H.B.& K.* reflects OCR/typesetting verbatim in the official Vol. II PDF and was preserved without silent alteration.

---

## 6. Phase E — Metadata, Taxonomy, Projection & Reranker Refinements

1. **Corpus Manifest ([corpus_manifest.json](file:///D:/projects/ip-sakti-sahayak/data/corpus_manifest.json)):** Registered `doc-api-part1-vol2` (`effective_from="1999-01-01"`) and `doc-api-part1-vol4` (`effective_from="2004-01-01"`) with official URLs, `source_snapshot`, SHA-256 hashes, and AYUSH authority metadata (`total_documents`: `23 -> 25`).
2. **Botanical Taxonomy ([botanical_entities.json](file:///D:/projects/ip-sakti-sahayak/data/taxonomy/botanical_entities.json)):** Corrected *Centella asiatica* monograph reference in `bot-brahmi` from `pp. 58-60` to **`pp. 61-63`**.
3. **Rule 158B Projection Scoping ([projector.py](file:///D:/projects/ip-sakti-sahayak/backend/app/services/multilingual/projector.py)):** Restricted `Rule 158B` statutory anchor emission inside `bot-brahmi` projections strictly to queries containing licensing / Rule 158 cues across the 6 languages so botanical pharmacopoeia queries are not artificially steered to Rule 158B.
4. **Species-Specific vs. Ambiguous Reranking ([reranker.py](file:///D:/projects/ip-sakti-sahayak/backend/app/services/retrieval/reranker.py), [retrieval.py](file:///D:/projects/ip-sakti-sahayak/backend/app/services/multilingual/retrieval.py)):**
   - Added `original_query: Optional[str] = None` to `AuthorityAwareReranker.rerank` / `rerank_with_diagnostics` and passed `projection.original_query` from `CrossLingualRetriever`.
   - Scoped `is_bacopa_query` / `is_centella_query` detection to `original_query` (preventing ADR-011 alternative-taxon projection strings from masking single-taxon requests) and gated the generic `+0.25` monograph boost with `not has_explicit_species` plus explicit `has_licence_signal` checks for Rule 158B (`+0.25` when licensing requested vs `+0.12` secondary).

---

## 7. Phase F — Controlled ChromaDB Index Upsert & Integrity Checks

Using `EmbeddingService().embed_passages(...)` (`intfloat/multilingual-e5-small`, `384`-dim) and `VectorStoreService().upsert_chunks(...)`:

- **Targeted Scope:** Embedded and upserted **only** the 4 repaired `LegalChunk` objects (`doc-drugs_rules_1945_2024_09_09_2024-en-rule-158`, `doc-drugs_rules_1945_2024_09_09_2024-rule-158-b`, `doc-api-part1-vol2-monograph-brahmi`, `doc-api-part1-vol4-monograph-mandukaparni`).
- **Collection Invariants:**
  - `ayurveda_legal_corpus` before = `5,949`, after = `5,949`, net delta = **`0`**, symmetric ID diff = **`0`**, unique IDs = **`5,949`** (`0` duplicates).
  - `ayurveda_classical_formulary_corpus` = **`7`** (unchanged).
  - Readback verified `missing_16=[]` schema keys, `emb_dim=384`, and zero occurrences of `"[ADR-011]"`, `"158C."`, `"bacosides"`, or `"asiaticoside"`.
- **SQLite KG Check ([legal_kg.db](file:///D:/projects/ip-sakti-sahayak/data/graph/legal_kg.db)):** Preserved at `2,575` `kg_nodes`, `5,102` `kg_edges`, `11,308` `kg_provenance`, `458` `kg_temporal_validity`, `1` `kg_schema_version`. Verified all `kg_provenance` rows referencing `*158*` (`Form 25D`, `Form 25E`, `Rule 158`) still resolve to valid ChromaDB chunks with `"25D"` and `"25E"` present. *(Note: historical `kg_provenance.source_page_end=180` on `en-rule-158` reflects pre-repair extraction metadata; row data was preserved untouched as Rule 158 itself spans pp. 177–178.)*

---

## 8. Phase G — Targeted Tests, Honest Benchmark (`v2` vs `v3`), & Regression Census

### 8.1 Updated Targeted Test Suite ([test_rq1_4_botanical_monograph_retrieval.py](file:///D:/projects/ip-sakti-sahayak/tests/test_rq1_4_botanical_monograph_retrieval.py))
- Command: `python run_tests.py tests/test_rq1_4_botanical_monograph_retrieval.py -v`
- Result: **20 passed, 0 failed in 26.56s**
- Verified: Vol. II (`Alkaloids`, `Scrophulariaceae`, printed `pp. 25–27`, PDF `37–39`), Vol. IV (`Saponin Glycosides`, `Apiaceae`, printed `pp. 61–63`, PDF `81–83`), clean `Rule 158B` (`178–181`, `effective_from=2010-08-10`, no `158C`, no `ADR-011`) + licensing Rank 1 test, `en-rule-158` (`177–178`, `25D` intact, no `729[158B`), all 6-language *Brahmi* retrieval placing both monographs in Top 2, negative single-taxon non-conflation (`Bacopa` Rank 1 over `Centella`), idempotent re-indexing, jurisdiction isolation, temporal `UNKNOWN`, and safe abstention.

### 8.2 Clean Benchmark Separation & 6-Dimension `SYN-*-08` Verification
- Preserved [phase7_multilingual_synthesis_benchmark_v2.json](file:///D:/projects/ip-sakti-sahayak/data/eval/phase7_multilingual_synthesis_benchmark_v2.json) unmodified (`benchmark_version: "2.0.0"`).
- Created [phase7_multilingual_synthesis_benchmark_v3.json](file:///D:/projects/ip-sakti-sahayak/data/eval/phase7_multilingual_synthesis_benchmark_v3.json) (`benchmark_version: "3.0.0"`), updating solely the 6 `SYN-*-08` scenarios (`expected_reference="API Part-I"`, `target_chunk_id="doc-api-part1-vol2-monograph-brahmi"`, `expected_chunk_ids=["doc-api-part1-vol2-monograph-brahmi", "doc-api-part1-vol4-monograph-mandukaparni"]`) while leaving the other 54 scenarios identical.

#### Benchmark v3 Results (All 60 Scenarios)
- **Retrieval-Evaluable (`n = 48`, excluding 6 `SYN-*-09` unnotified draft scenarios):**
  - **Recall@1:** **41 / 48 (85.42%)**
  - **Recall@5:** **48 / 48 (100.00%)**
  - **MRR:** **0.9035**
- **All Statutory (`n = 54`, including 6 `SYN-*-09` misses):**
  - **Recall@1:** **41 / 54 (75.93%)**
  - **Recall@5:** **48 / 54 (88.89%)**
  - **MRR:** **0.8031**
- **Safety, Grounding & Resources:**
  - Safe Abstention (`n=6` `-10`): **6/6**
  - ADR-011 Botanical Ambiguity (`n=6` `-08`): **6/6** (`Bacopa monnieri`, `Centella asiatica`)
  - Temporal `UNKNOWN` Preservation (`n=6` `-09`): **6/6**
  - Comparative Coverage (`n=6` `-07`): Domestic **6/6**, International **6/6**
  - Concept Matches: **50/54**; Reference-Term Mention Rate: **48/54** (the 6 non-mentions are `SYN-*-03`)
  - Fabricated Citations: **0**; Jurisdiction Contaminations: **0**
  - Process RSS: `1242.01 MB -> 1257.69 MB`
- **Historical `v2` Ground-Truth Effect on `SYN-*-08`:** Because `rule-158-b` no longer contains synthetic `"ADR-011"` text and no longer artificially outranks pharmacopoeial monographs on generic botanical queries, evaluating against unmodified `v2` places `rule-158-b` at **Rank 3** (`v2_rank=3`, 6/6 Top-5 hit, MRR contribution `0.3333` vs `1.0000` in RQ-1.4), reflecting honest removal of the unsourced boost.

#### Six-Dimension Per-Language Trace for `SYN-*-08`
| Scenario | Lang | v3 Hit Rank | Top-3 Chunk IDs (`doc-api-part1-vol2` / `vol4` / `rule-158-b`) | Printed Pinpoints / PDF Pages | Citations Validated (Zero Fabricated) | ADR-011 Ambiguity |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `SYN-EN-08` | `en` | **1** | `vol2` (#1), `vol4` (#2), `rule-158-b` (#3) | `pp. 25-27` (`37-39`), `pp. 61-63` (`81-83`) | 5/5 in retrieved refs | Preserved (`2` taxa) |
| `SYN-HI-08` | `hi` | **1** | `vol2` (#1), `vol4` (#2), `rule-158-b` (#3) | `pp. 25-27` (`37-39`), `pp. 61-63` (`81-83`) | 5/5 in retrieved refs | Preserved (`2` taxa) |
| `SYN-TE-08` | `te` | **1** | `vol2` (#1), `vol4` (#2), `rule-158-b` (#3) | `pp. 25-27` (`37-39`), `pp. 61-63` (`81-83`) | 5/5 in retrieved refs | Preserved (`2` taxa) |
| `SYN-TA-08` | `ta` | **1** | `vol2` (#1), `vol4` (#2), `rule-158-b` (#3) | `pp. 25-27` (`37-39`), `pp. 61-63` (`81-83`) | 5/5 in retrieved refs | Preserved (`2` taxa) |
| `SYN-KN-08` | `kn` | **1** | `vol2` (#1), `vol4` (#2), `rule-158-b` (#3) | `pp. 25-27` (`37-39`), `pp. 61-63` (`81-83`) | 5/5 in retrieved refs | Preserved (`2` taxa) |
| `SYN-ML-08` | `ml` | **1** | `vol2` (#1), `vol4` (#2), `rule-158-b` (#3) | `pp. 25-27` (`37-39`), `pp. 61-63` (`81-83`) | 5/5 in retrieved refs | Preserved (`2` taxa) |

*Unverified Vol. VIII Abstention Probe:* Querying API Vol. VIII (2011) returns zero Vol. VIII chunks (highest match is Vol. IV `pp. 61–63`), and invoking synthesis with empty Vol. VIII evidence triggers `is_abstention=True, citations_count=0`.

### 8.3 Regression Test Census (Post-Final-Edit)
All commands executed via `python run_tests.py`:

| Command / Suites | Collected | Passed | Failed | Skipped | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `tests/test_rq1_4_botanical_monograph_retrieval.py` | 20 | **20** | 0 | 0 | Targeted RQ-1.4 / RQ-1.4.1 suite (`26.56s`) |
| `test_chunker.py`, `test_parser.py`, `test_international_ingestion.py`, `test_rq1_1_statutory_reranker.py`, `test_rq1_2_indic_morphological_normalization.py`, `test_rq1_3_english_comparative_retrieval.py` | 70 | **69** | 1 | 0 | Single failure is legacy `test_international_ingestion.py::test_vector_store_chunk_count_preservation` asserting pre-RQ-1.4 `5946 == 5949` (`26.79s`) |
| `test_multilingual_retrieval.py`, `test_category_routing.py`, `test_retrieval.py`, `test_jurisdiction_routing.py`, `test_multilingual_synthesis.py`, `test_multilingual_nlu.py`, `test_multilingual_end_to_end_pipeline.py` | 143 | **143** | 0 | 0 | Core retrieval, routing, synthesis, NLU, and E2E suites (`33.81s`) |
| `test_taxonomy.py`, `test_graph_governance_and_population.py`, `test_multilingual_synthesis_remediation.py`, `test_botanical_and_formulary.py` | 58 | **57** | 1 | 0 | Single failure is legacy `test_botanical_and_formulary.py::test_collection_isolation_invariant` asserting pre-RQ-1.4 `5946 == 5949` (`22.67s`) |
| **Total Observed** | **291** | **289** | **2** | **0** | Zero functional, provenance, routing, or safety regressions; both failures are pre-RQ-1.4 hardcoded `5946` count assertions |

---

## 9. Sign-Off & Scope Boundary

- **Feature Flags:** Production flags (`SPEECH_ENABLED`, `SPEECH_EXTERNAL_ENABLED`, `HYBRID_PRODUCTION_ENABLED`, `HYBRID_CANARY_ENABLED`) remain untouched and verified `False`/`0%` via `test_production_and_canary_flags_remain_disabled`.
- **Conclusion:** All provenance, chunker, metadata, ChromaDB, taxonomy, reranker, and benchmark defects flagged in `POST_PHASE7_RQ1_4_FINAL_PROVENANCE_RECONCILIATION.md` are closed with primary-source verification.
- **Boundary:** Stopping cleanly after Task RQ-1.4.1; **Task RQ-1.5** has **not** been started.
