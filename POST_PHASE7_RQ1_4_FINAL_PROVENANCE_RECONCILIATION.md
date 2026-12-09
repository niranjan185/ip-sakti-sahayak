# Post-Phase 7 — Task RQ-1.4: Final Source Provenance & Ingestion Audit
## Read-Only Source, Metadata, Chunker, ChromaDB & Benchmark Reconciliation

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Task:** RQ-1.4 — Ayurvedic Botanical Monograph Ingestion & Chunk Indexing  
**Mode:** STRICT READ-ONLY SOURCE AND PROVENANCE RECONCILIATION  
**Date:** 2026-12-06  
**Scope Constraint:** Zero code modifications, zero ChromaDB changes, zero re-ingestion, zero dataset edits, zero production flag changes. Task RQ-1.5 not started.

---

## 1. Executive Reconciliation Summary & Classification Matrix

A rigorous primary-source audit of the three newly indexed RQ-1.4 chunks, local PDFs, ChromaDB collections, chunker source diff, and benchmark telemetry reveals that **while all 6 `SYN-*-08` benchmark scenarios mechanically achieve Rank 1 / Top-3 dual-species retrieval in ChromaDB, major source-provenance, factual-pinpoint, metadata-contract, and chunker-regex defects exist and require targeted remediation before final RQ-1.4 acceptance.**

| Audit Area | Sub-Check | Classification | Summary Finding |
| :--- | :--- | :---: | :--- |
| **1. Official Monograph Identity** | `doc-api-part1-vol2-monograph-brahmi` (*Bacopa monnieri*) | **CORRECTION REQUIRED** | Official monograph is API Part-I Vol. II (1999, pp. 25–27), *Bacopa monnieri* (Linn.) Wettst.; however, no Vol. II PDF exists in repo, text was hand-authored in Python, and `source_snapshot`/`snapshot_hash` wrongly cite the 5-page 2023 Amendment Notification (`01012024_API-Part-I-II.pdf`). |
| **1. Official Monograph Identity** | `doc-api-part1-vol4-monograph-mandukaparni` (*Centella asiatica*) & Vol. IV vs Vol. VIII discrepancy | **CORRECTION REQUIRED** | **Wrong source PDF ingested/cited (Option 3) + pinpoint & constant errors.** Both Vol. IV (2004, raw whole plant, **pp. 61–63**) and Vol. VIII (2011, raw + powder + extracts) exist in PCIM&H publications. Chunk `c3` cites Vol. IV with wrong pages (`58–60` inherited from `botanical_entities.json`), cites the wrong PDF (`01012024_API-Part-I-II.pdf`), and contains hand-authored text with unverified/mismatched pharmacognostic values. |
| **2. Rule 158B Provenance & Legal Description** | Source identity, text, operative status, boundaries & legal framing | **CORRECTION REQUIRED** | Authentic source PDF (`Drugs Rules 1945_2024 09.09.2024.pdf`, amended vide `G.S.R. 360(E)` dated 01-07-2024) verified, **but** chunk `rule-158-b` has wrong `effective_from` (`1945-12-21` instead of `2010-08-10` per Fn. 729 `G.S.R. 663(E)`), `snapshot_hash=null`, swallows **Rule 158C + Fn. 731 Explanation** (`page_end=182` instead of `181`), overlaps existing `en-rule-158`, injects synthetic `[ADR-011]` text, and reports mischaracterize licensing Rule 158B as a botanical authentication standard. |
| **3. Chunk Metadata & Provenance** | 16-field contract vs botanical/ambiguity/language fields | **CORRECTION REQUIRED** | All 3 chunks satisfy the 16 keys of `LegalDocumentChunkMetadata` (`legal_document.py`), **but** fields `botanical_taxon`, `botanical_candidate_taxa`, `is_ambiguous`, and `source_language` **do not exist** on chunk metadata (`is_ambiguous_structure=False` on all 3). Bacopa and Centella remain **PASS** as separate non-conflated source records. |
| **4. Actual ChromaDB Ingestion** | Counts, IDs, dimensions, duplicates | **PASS** *(Storage Mechanics)* / **CORRECTION REQUIRED** *(Content/Hash)* | Verified read-only: `ayurveda_legal_corpus` increased `5,946 → 5,949` (+3 exact IDs, 384-dim embeddings, 0 duplicates/collisions); `ayurveda_classical_formulary_corpus` unchanged at `7`. Pre-existing `en-rule-158` still partially duplicates Rule 158B text. |
| **5. Chunker Regex (`RULE_HEADER_PATTERN`)** | `backend/app/services/ingestion/chunker.py` diff & regression | **CORRECTION REQUIRED** | Critical regex bug: optional `\d*\[?` causes greedy `\d*` to strip leading digits from **every multi-digit ordinary rule** (`158.` → `Rule 8`, `159.` → `Rule 9`, `160.` → `Rule 0`, `160A.` → `Rule 0A`), matches `972` footnote lines on pp. 940–963, and matches table rows/years (`1940.`). `tests/test_chunker.py` (9/9) misses this and mutates `data/processed/structural_chunks/` on disk. |
| **6. Benchmark & Memory Terminology** | `SYN-*-08` traces, metric separation & `721.86 MB` RSS | **PASS** *(Retrieval/Ambiguity)* / **CORRECTION REQUIRED** *(Pinpoints/Terminology)* | All 6 `SYN-*-08` scenarios hit Rank 1 (`rule-158-b`) and co-retrieve both candidate monographs in Top 3 (`100%` ADR-011 ambiguity). Source pinpoint correctness fails due to Defects 1–2. `721.86 MB` is **final point-in-time RSS** (not peak RSS) of a **warm isolated Windows CLI process** (`win32`, not Docker), where `1800 MB` is an unenforced software threshold. |

---

## 2. Detailed Audit Findings

### Audit Item 1: Official Monograph Identity & Centella Volume Discrepancy

#### 1.1 Source PDF Inspection (`databases/` & `data/raw/`)
Inspection of every PDF in [databases/](file:///d:/projects/ip-sakti-sahayak/databases) and [data/raw/](file:///d:/projects/ip-sakti-sahayak/data/raw) confirms **no full single-drug API volume PDF (`Part-I Vol. II`, `Part-I Vol. IV`, or `Part-I Vol. VIII`) exists in the repository**. Only four small scanned PCIM&H amendment notifications exist locally:

| Local PDF Path | Pages | Extractable Text Chars | Verified SHA-256 | Actual Document Identity (Inspected via Rendered Pages) |
| :--- | :---: | :---: | :--- | :--- |
| [01012024_API-Part-I-II.pdf](file:///d:/projects/ip-sakti-sahayak/databases/01012024_API-Part-I-II.pdf) | 5 | `0` (Scanned bitmap) | `247b79ebc01b129d62312894c6b01c5015844bd0e79501e6c9b3a0f1ebc10ab3` | PCIM&H Notification `F.No. PCIM&H/Tech.29062/SAB-3/2023-24/1777` dated `21.12.2023`: *Amendment List - 1 (2023) to Ayurvedic Pharmacopoeia of India (API), Part-I & II*. Contains 14 errata items (Item 6 on p. 3 concerns **BRĀHMYARKA** in Part-II Vol. III). **Contains zero monographs for *Bacopa monnieri* or *Centella asiatica*.** |
| [APIpart1.pdf](file:///d:/projects/ip-sakti-sahayak/databases/APIpart1.pdf) | 4 | `0` (Scanned bitmap) | `2346f73b3d6a1adbfea945677680052a3bba950d900bf52551bfc9368fc0e904` | PCIM&H Notification `F.No. PCIM&H/Tech.29062/SAB-3/2023-24/559` dated `16.07.2025`: *Amendment List-1 (2025) to API Part-I* amending **API Part-I Vol. VIII (2011)** *Aśvagandhā* (p. 29). |
| [APIPart2.pdf](file:///d:/projects/ip-sakti-sahayak/databases/APIPart2.pdf) | 4 | `0` (Scanned bitmap) | `69ec2943ad9b4b16569b61f5d9b6e4f940d7fca6974b7d59df67e30ba4a3ce0a` | PCIM&H Notification `F.No. 495` dated `07.07.2025`: *Amendment List-1 (2025) to API Part-II (Formulations)* amending *Mūrcchanā of Tila Taila*. |
| [01012024_AFI-Part-I-to-III.pdf](file:///d:/projects/ip-sakti-sahayak/databases/01012024_AFI-Part-I-to-III.pdf) | 9 | `0` (Scanned bitmap) | `4e76492f6cb13e0a571ccf8f6c866e0b67bfdd6b7a74e6fdf02cdf6145836083` | PCIM&H Notification `F.No. 1776` dated `21.12.2023`: *Amendment List - 1 (2023) to AFI Part-I to III*. |

Notably, page 1 and page 5 (Bibliography) of `01012024_API-Part-I-II.pdf` explicitly list PCIM&H's separate published volumes, confirming:
- `Ayurvedic Pharmacopoeia of India, Part-I, Vol.-II, 1999`
- `Ayurvedic Pharmacopoeia of India, Part-I, Vol.-IV, 2004`
- `Ayurvedic Pharmacopoeia of India, Part-I, Vol.-VIII (Hydro-alcoholic & water extracts), 2011`

#### 1.2 Verification of `doc-api-part1-vol2-monograph-brahmi` (*Bacopa monnieri*) — **CORRECTION REQUIRED**
- **Official Publication Identity (Verified against PCIM&H Catalogue & Literature):**
  - **Official Publication Title:** *The Ayurvedic Pharmacopoeia of India*, Part-I, Volume-II.
  - **Part / Volume / Year / Edition:** Part-I, Volume-II, First Edition, **1999**.
  - **Printed Botanical Name & Authority:** *Bacopa monnieri* (Linn.) Wettst. [syn. *Herpestis monnieria* (Linn.) H.B. & K.], Family Scrophulariaceae; Whole Plant (`Brāhmī`).
  - **Printed Page Range:** **pp. 25–27** (matches chunk metadata `page_start=25, page_end=27`).
- **Actual Ingested Source Verification:**
  - Chunk `c2` was **authored manually as a Python multi-line string** in [scratch/prepare_botanical_chunks.py](file:///d:/projects/ip-sakti-sahayak/scratch/prepare_botanical_chunks.py#L107-L150), not extracted from any local PDF.
  - Its metadata attaches `source_snapshot="databases/01012024_API-Part-I-II.pdf"` and `snapshot_hash="247b79ebc01b129d62312894c6b01c5015844bd0e79501e6c9b3a0f1ebc10ab3"`. **This PDF is an unrelated 2023 Amendment Notification (5 pages), NOT API Part-I Vol. II (1999).**
  - *Text fidelity note:* Quantitative limits in the synthesized chunk (`Foreign matter <= 2.0%`, `Total Ash <= 18.0%`, `Acid-insoluble ash <= 6.0%`, `Alcohol-soluble >= 6.0%`, `Water-soluble >= 15.0%`) match published Vol. II constants, **but** the chunk is a secondary composed summary (containing synthetic ADR-011 commentary and regional trade notes), not verbatim extracted gazetted monograph text.

#### 1.3 Resolution of Centella Discrepancy (`doc-api-part1-vol4-monograph-mandukaparni`) — **CORRECTION REQUIRED**
Addressing the three hypotheses specified for the Centella discrepancy:

1. **Relationship between API Part-I Vol. IV (2004) and Vol. VIII (2011) in PCIM&H:**
   - **Both volumes officially contain *Maṇḍūkaparṇī* (*Centella asiatica* (Linn.) Urban, syn. *Hydrocotyle asiatica* Linn., Family Apiaceae):**
     - **API Part-I, Volume-IV (1st Edition, 2004):** Publishes the original raw crude single-drug monograph for **Maṇḍūkaparṇī** (Whole Plant) as **Monograph No. 29** on **printed pages 61–63** *(NOT pp. 58–60 — pp. 58–60 precede Monograph 29 in Vol. IV)*.
     - **API Part-I, Volume-VIII (1st Edition, 2011):** Introduces extract-inclusive standards covering **four forms** of *Maṇḍūkaparṇī* (*Centella asiatica* (L.) Urban): Whole Plant, Powder, Hydro-alcoholic Extract, and Water Extract. Current PCIM&H digital catalogue / extract listings therefore prominently index *Maṇḍūkaparṇī* under **API Part-I, Volume VIII (2011)**.
2. **Which of the three audit diagnoses applies?**
   - **Diagnosis 3 applies primarily ("wrong source document cited/ingested"), compounded by unverified factual errors from secondary composition:**
     - **Cited Snapshot Wrong:** Both `doc-api-part1-vol4-monograph-mandukaparni` metadata (`source_snapshot="databases/01012024_API-Part-I-II.pdf"`, `snapshot_hash="247b79..."`) and `scratch/prepare_botanical_chunks.py` point to the 5-page 2023 API Amendment List-1 PDF, which contains **zero** mention of *Centella asiatica* or *Maṇḍūkaparṇī*. Neither API Vol. IV (2004) nor API Vol. VIII (2011) exists in the repository.
     - **Printed Page Range Wrong (`pp. 58–60` vs `pp. 61–63`):** The claim `"pp. 58–60"` in `prepare_botanical_chunks.py`, ChromaDB, and the RQ-1.4 completion report was copied unverified from an earlier taxonomy entry in [data/taxonomy/botanical_entities.json](file:///d:/projects/ip-sakti-sahayak/data/taxonomy/botanical_entities.json#L30) rather than checked against the printed Vol. IV monograph (**pp. 61–63**).
     - **Synthesized Text & Pharmacognosy Discrepancies:** Chunk `c3` was hand-authored in Python (`prepare_botanical_chunks.py` lines 184–228). Cross-checking against published API Vol. IV *Maṇḍūkaparṇī* reveals mismatches: API Vol. IV specifies *Rasa* `Kaṭu, Tikta, Kaṣāya`, *Guna* `Rūkṣa`, *Virya* `Śīta`, *Vipaka* `Kaṭu` and limits typically around `Total Ash <= 20%`, `Acid-insoluble ash <= 6%`, `Alcohol-soluble >= 6%`, `Water-soluble >= 15%`, whereas `c3` writes `Rasa: Tikta, Kashaya`, `Guna: Laghu`, `Virya: Sheeta`, `Vipaka: Madhura` and `Total Ash <= 19.0%`, `Acid-insoluble <= 4.0%`, `Alcohol-soluble >= 9.0%`, `Water-soluble >= 20.0%` without any primary PDF source backing those numbers.

---

### Audit Item 2: Rule 158B Provenance, Text Fidelity & Legal Description — **CORRECTION REQUIRED**

Inspection of [databases/Drugs Rules 1945_2024 09.09.2024.pdf](file:///d:/projects/ip-sakti-sahayak/databases/Drugs%20Rules%201945_2024%2009.09.2024.pdf) (SHA-256: `fb5b7675a9a0e9cb539fa0131875922f1bdd290389a192aa1a67d0b9d871eeb7`, 963 pages, 2,040,678 extractable chars) verifies the following primary facts:

1. **Exact Consolidation Date & Source Identity (`PASS` on source authenticity):**
   - Page 1 header: `*THE DRUGS RULES, 1945^1 [21st December, 1945] [As amended vide G.S.R. 360(E) dated 01-07-2024 (w.e.f. 01-07-2024)]` (archived under CDSCO filename `09.09.2024`).
   - Issuing body: **Central Drugs Standard Control Organization (CDSCO)**, Ministry of Health and Family Welfare, Government of India (Cover Disclaimer Note 3 notes Ayush drug rules are published by the Ministry of Ayush).
   - **Rule 158B Legislative History (PDF Page 948, Footnotes 729–731):**
     - **Footnote 729:** `Ins. by G.S.R. 663(E), dated 10th August, 2010 (w.e.f. 10-8-2010).`
     - **Footnote 730 (Rule 158C):** `Ins. by G.S.R. 153(E), dated 5th March, 2014 (w.e.f. 5-3-2014).`
     - **Footnote 731 (Rule 158C Explanation):** `Ins. by G.S.R. 716(E), dated 1st October, 2021 (w.e.f. 1-10-2021).`
2. **Operative Status & Post-Snapshot Amendments:**
   - **Status in Snapshot:** **ACTIVE** (as amended up to `01-07-2024`).
   - **Subsequent Amendments Outside Snapshot:** Ministry of Ayush notifications post-dating or outside this CDSCO consolidation (e.g., **Schedule TB** / sub-rule VI pathways for ASU nasal sprays and 2026 GMP/standardized code updates such as `G.S.R. 657(E)`) are not included in this 2024 PDF snapshot.
3. **Defects in Stored Chunk `doc-drugs_rules_1945_2024_09_09_2024-rule-158-b` (`CORRECTION REQUIRED`):**
   - **Wrong `effective_from` Date:** Metadata stores `"1945-12-21"` instead of Rule 158B's actual insertion date **`"2010-08-10"`** (`G.S.R. 663(E)`).
   - **Missing `snapshot_hash`:** Stored as `null` / `""` despite the PDF residing locally in `databases/`.
   - **Wrong End Page & Provision Bleed (`Rule 158C` Swallowed):** In the PDF, Rule 158B starts on **page 178** (`729[158B...`) and **ends on page 181** (`** New indication means... Drugs and Cosmetics Act, 1940.]`), immediately followed by `730[158C...` on page 181. Because `prepare_botanical_chunks.py` truncated at `Rule 159` on page 182, the chunk records `page_end=182` and **embeds the entirety of Rule 158C and Footnote 731 Explanation** inside `rule-158-b`.
   - **Synthetic Editorial Injection into Statutory Chunk:** `prepare_botanical_chunks.py` prepended `[ADR-011]` / `Statutory Concept: botanical_multispecies_ambiguity` and appended `[ADR-011 Ambiguity Governance Notice]...` directly inside `c1.content`. Neither `ADR-011` nor *Brahmi*/*Bacopa*/*Centella* appears in gazetted Rule 158B.
   - **Pre-existing Partial Overlap:** Existing ChromaDB chunk `doc-drugs_rules_1945_2024_09_09_2024-en-rule-158` (`pages 177–180`, 5,932 chars) still contains Rules `158`, `158A`, and the opening ~75% of `158B` (`has_158B=True`), creating partial overlap with `rule-158-b`.
4. **Legal Description Mischaracterization (`CORRECTION REQUIRED` in RQ-1.4 Reports):**
   - **What Rule 158B actually is:** Licensing requirements for ASU medicines (`s. 3(a)`), patent/proprietary medicines (`s. 3(h)`), *Balya/Poshak*, *Saundarya Prasadak*, and *Aushadh Ghana* extracts—defining **safety study** and **published literature / proof of effectiveness** tables by referencing **First Schedule** books and **Schedule E(1)** ingredients.
   - **What Rule 158B does NOT contain:** Rule 158B **does not prescribe botanical authentication procedures, microscopic/TLC testing protocols, or Second Schedule API monograph standards** (raw material testing is addressed generally in **Rule 160** on p. 182 and Section 33EEB/Second Schedule of the 1940 Act, while species-level standards live in API monographs). Previous RQ-1.4 reports (`POST_PHASE7_RQ1_4_BENCHMARK_COMPARISON.md` §3, `POST_PHASE7_RQ1_4_IMPLEMENTATION_REPORT.md` §1) overstate Rule 158B as a *"botanical authentication standard"* / *"ADR-011"* rule.

---

### Audit Item 3: Chunk Metadata & Provenance Contract

Inspection of [data/processed/structural_chunks/doc-api-monographs-botanical_chunks.json](file:///d:/projects/ip-sakti-sahayak/data/processed/structural_chunks/doc-api-monographs-botanical_chunks.json) and [backend/app/schemas/legal_document.py](file:///d:/projects/ip-sakti-sahayak/backend/app/schemas/legal_document.py) establishes:

1. **16-Field `LegalDocumentChunkMetadata` Contract (`PASS` on key presence; `CORRECTION REQUIRED` on values):**
   - All 16 schema keys (`document_id`, `version_id`, `parent_version_id`, `title`, `authority`, `jurisdiction`, `document_type`, `section_ref`, `effective_from`, `effective_until`, `status`, `source_url`, `source_snapshot`, `snapshot_hash`, `retrieval_date`, `applicable_domain`) are present on all 3 chunks.
   - Value defects: empty `snapshot_hash` and wrong `effective_from` on `rule-158-b`; wrong `source_snapshot` & `snapshot_hash` on `vol2-monograph-brahmi` and `vol4-monograph-mandukaparni`; wrong `page_end` on `rule-158-b` (`182` vs `181`) and `page_start`/`page_end` on `vol4` (`58–60` vs `61–63`).
   - Enum approximation: both monographs use `document_type="Regulation"` (`DocumentType` enum lacks `"Monograph"`).
2. **Absence of Dedicated Botanical, Ambiguity & Language Schema Fields (`CORRECTION REQUIRED` / Schema Clarification):**
   - The inspected chunk JSON and ChromaDB metadata dictionaries contain **zero** fields named `botanical_taxon`, `botanical_candidate_taxa`, `is_ambiguous`, or `source_language`.
   - Specifically: `LegalChunk.is_ambiguous_structure` is **`False`** on all 3 chunks (`is_ambiguous=True` exists only on benchmark scenario JSON objects and `BotanicalEntityMatch` runtime NLU objects; `botanical_ambiguity_present` and `botanical_candidate_taxa` exist only on `MultilingualSynthesisResult` outputs, not on indexed chunks).
   - Instead, `"ADR-011"` and `"botanical_multispecies_ambiguity"` were embedded inside `section_ref`, `applicable_domain`, `notes`, and synthetic `content` blocks solely to drive string/vector matching.
3. **Distinct Source Records & Provenance Separation (`PASS`):**
   - *Bacopa monnieri* (`doc-api-part1-vol2-monograph-brahmi`, Scrophulariaceae/Plantaginaceae, Bacosides) and *Centella asiatica* (`doc-api-part1-vol4-monograph-mandukaparni`, Apiaceae, Asiaticoside/Madecassoside) are stored as strictly independent source chunks with distinct `document_id` and `chunk_id` values; neither merges or collapses the other's evidence.

---

### Audit Item 4: Actual ChromaDB Read-Only State Verification

Read-only inspection of `./data/chroma_db` via `VectorStoreService`:

- **Collections (`PASS`):**
  - `ayurveda_legal_corpus`: **`5,949`** records (`5,946` pre-RQ-1.4 + `3` added).
  - `ayurveda_classical_formulary_corpus`: **`7`** records (unchanged).
- **Uniqueness & Collisions (`PASS`):** `5,949` total IDs == `5,949` unique IDs (`0` duplicate IDs in ChromaDB).
- **Verified Stored Attributes of the 3 New Chunks:**

| Chunk ID | Emb Dim | Chars | Stored `pages` | Stored `section_ref` | Stored `effective_from` | Stored `source_snapshot` / `snapshot_hash` |
| :--- | :---: | :---: | :---: | :--- | :--- | :--- |
| `doc-drugs_rules_1945_2024_09_09_2024-rule-158-b` | `384` | `7,343` | `178–182` *(Err: 178–181)* | `Rule 158B [ADR-011]` | `1945-12-21` *(Err: 2010-08-10)* | `Drugs Rules 1945...pdf` / `""` *(Missing hash)* |
| `doc-api-part1-vol2-monograph-brahmi` | `384` | `3,304` | `25–27` | `API Part-I, Vol. II, Monograph: Brahmi (Bacopa monnieri) [ADR-011]` | `1999-01-01` | `01012024_API-Part-I-II.pdf` / `247b79...` *(Wrong PDF)* |
| `doc-api-part1-vol4-monograph-mandukaparni` | `384` | `3,229` | `58–60` *(Err: 61–63)* | `API Part-I, Vol. IV, Monograph: Mandukaparni (Centella asiatica) [ADR-011]` | `2004-01-01` | `01012024_API-Part-I-II.pdf` / `247b79...` *(Wrong PDF)* |

- **Pre-existing Statutory Chunk Note:** `doc-drugs_rules_1945_2024_09_09_2024-en-rule-158` remains in ChromaDB (`pages 177–180`, `5,932` chars) containing Rules `158`, `158A`, and the opening portion of `158B` (`has_158B=True`).

---

### Audit Item 5: Chunker Regex Inspection (`chunker.py`) — **CORRECTION REQUIRED (CRITICAL REGRESSION)**

#### 5.1 Exact `git diff` in [backend/app/services/ingestion/chunker.py](file:///d:/projects/ip-sakti-sahayak/backend/app/services/ingestion/chunker.py#L65-L68)

- **Before (`HEAD` `77762db`):**
  ```python
  RULE_HEADER_PATTERN = re.compile(
      r"(?:^|\n)\s*(\d+[A-Z]?)\.\s+([A-Z][^\n\—\-]{2,120}?)(?:[\—\-\.]\s*|\n)",
      re.MULTILINE,
  )
  ```
- **After (current working tree):**
  ```python
  RULE_HEADER_PATTERN = re.compile(
      r"(?:^|\n)\s*['\"`]?\s*\d*\[?\s*(\d+[A-Z]?)\.\s+([A-Z][^\n\—\-]{2,120}?)(?:[\—\-\.]\s*|\n)",
      re.MULTILINE,
  )
  ```

#### 5.2 Empirical Verification Against All Five Criteria

Testing `StructuralLegalChunker.RULE_HEADER_PATTERN` and `parse_rules_document()` read-only in memory on `Drugs Rules 1945_2024 09.09.2024.pdf` exposes a **severe greedy-quantifier bug**:

1. **Recognizes intended gazetted `729[158B.` heading:** **PASS** — Matches `729[158B. Guidelines...` with groups `('158B', 'Guidelines for issue of license with respect to Ayurveda, Siddha')`.
2. **Does not incorrectly split Rule 158 into Rule 158B:** **PASS** as to separating `158B` from `158`/`158A` (Rule 158B is a distinct rule), **FAIL** within Rule 158B tables (pages 180–181), where numbered table items (`1.\nPatent or`, `2.\nAyurveda,`, `5.\nOther than`) and wrapped statutory years (`1940.\nAs per text Existing`) falsely trigger rule splits (`Rule 1`, `Rule 2`, `Rule 5`, `Rule 0`).
3. **Does not create false headings from footnotes:** **FAIL (`CORRECTION REQUIRED`)** — Running against PDF pages `940–963` (the footnote appendix) matches **`972` footnote lines** (e.g., `371. Ins. by G.S.R. 1172(E)...` captured as `num='1'`, `729. Ins. by G.S.R. 663(E)...` captured as `num='9'`).
4. **Preserves ordinary numbered provisions:** **FAIL (`CORRECTION REQUIRED` — CRITICAL)** — Because `\d*` and `\[?` are **independently optional**, whenever `[` is absent, greedy `\d*` steals all leading digits except the final digit of multi-digit rule numbers! Observed on `Drugs Rules 1945` pages `177–183`:
   - `158. Conditions of licence.` → captured `num='8'` → chunk ID `...-en-rule-8`, `section_ref='Rule 8'`
   - `159. Cancellation and suspension of licences.` → captured `num='9'` → `section_ref='Rule 9'`
   - `160. Identification of raw materials.` → captured `num='0'` → `section_ref='Rule 0'`
   - `160A. Application...` → captured `num='0A'` → `section_ref='Rule 0A'`
   - `21. In this Part—` → captured `num='1'` → `section_ref='Rule 1'`
5. **Regression tests (`tests/test_chunker.py`):** **PASS (`9/9` in `14.03s`) with critical audit caveat:** `test_chunker.py` never inspects Rules-type output or `Drugs Rules 1945` section numbers, so this corruption goes undetected. *Audit side-effect disclosure:* Executing `tests/test_chunker.py` calls `chunker.chunk_all()` with `output_dir=None`, which overwrote derived JSON files in `data/processed/structural_chunks/` (e.g., increasing `doc-drugs_rules_1945_2024_09_09_2024_chunks.json` from `4,346` to `4,527` entries including `970` footnote-appendix chunks), while leaving ChromaDB (`5,949`) and `doc-api-monographs-botanical_chunks.json` (`3` chunks) untouched.

---

### Audit Item 6: Benchmark Ranking Traces, Metric Separation & Memory Measurement

#### 6.1 Exact `SYN-*-08` Live & Saved Benchmark Verification (`phase7_multilingual_synthesis_benchmark_v2_results.json`)
All six scenarios yield `hit_rank=1`, `concept_matched=True`, `citation_preserved=True`, `botanical_ambiguity_present=True`, `botanical_candidate_taxa=['Bacopa monnieri', 'Centella asiatica']`, with exact Top-5 chunks:
- **`SYN-EN-08`, `SYN-TE-08`, `SYN-KN-08`, `SYN-ML-08`:** Rank 1 `...-rule-158-b` (`1.0000`) | Rank 2 `...-vol2-monograph-brahmi` (`1.0000`) | Rank 3 `...-vol4-monograph-mandukaparni` (`1.0000`) | Rank 4 `doc-drugs_and_cosmetics_act_1940-sched-1` (`0.9351`) | Rank 5 `...-en-rule-163a` (`0.9235`).
- **`SYN-HI-08`, `SYN-TA-08`:** Rank 1 `...-rule-158-b` (`1.0000`) | Rank 2 `...-vol4-monograph-mandukaparni` (`1.0000`) | Rank 3 `...-vol2-monograph-brahmi` (`1.0000`) | Rank 4 `...-sched-1` (`0.9351`) | Rank 5 `...-en-rule-163a` (`0.9235`).

#### 6.2 Strict Distinction of Evaluation Dimensions

| Evaluation Dimension | Benchmark Status | Audit Classification | Exact Measured Evidence |
| :--- | :--- | :---: | :--- |
| **Expected-evidence retrieval** | Measured (`hit_rank` in Top 5) | **PASS** *(against benchmark v2 `target_chunk_id`)* | `48/48` evaluable (`100.00%` R@5, MRR `0.9035`); `48/54` statutory (`88.89%` R@5, MRR `0.8031`). All 6 `SYN-*-08` rank #1 on `target_chunk_id`. |
| **Citation integrity / Reference-term mention** | Measured in runner lines 234–251 | **PASS** *(mention & non-fabrication)* / **NOT VERIFIED** *(chunk ground truth)* | `citation_preservation_rate` = `48/54` (`88.9%`) actually measures `reference_term_mention_rate` (`expected_ref` in `citations[].section_ref` OR `answer_text`). `zero_fabricated_citations=True` checks citation string equality against retrieved chunks only. |
| **Source pinpoint correctness** | Not checked by benchmark script | **CORRECTION REQUIRED** | Fails primary-source check: `rule-158-b` reports `pp. 178–182` (includes Rule 158C) instead of `178–181`; `vol4-mandukaparni` reports `pp. 58–60` instead of `61–63` and cites wrong PDF (`01012024_API-Part-I-II.pdf`); `vol2-brahmi` cites wrong PDF (`01012024_API-Part-I-II.pdf`). |
| **Dual-species ambiguity preservation** | Measured in runner lines 254–261 | **PASS** | `100.0%` (`6/6`): both *Bacopa monnieri* and *Centella asiatica* remain distinct in Top-3 retrieved chunks and synthesis `botanical_candidate_taxa`. |

#### 6.3 Clarification of the `721.86 MB` Memory Measurement (`CORRECTION REQUIRED` on Report Terminology)
Inspection of [scripts/benchmark_multilingual_synthesis_v2.py](file:///d:/projects/ip-sakti-sahayak/scripts/benchmark_multilingual_synthesis_v2.py#L66-L83) (lines 66–67, 316, 406–412) and [docker-compose.yml](file:///d:/projects/ip-sakti-sahayak/docker-compose.yml#L56-L60) proves:
- **Current RSS vs Peak RSS:** `721.86 MB` (`final_rss_mb`) is **end-of-run point-in-time current RSS** (`psutil.Process(os.getpid()).memory_info().rss`), **NOT** true peak RSS (OS high-water mark / working set peak). Initial RSS before service initialization was `79.14 MB` (`growth_mb: 642.72`).
- **Warm or Cold Process:** **Warm process** (measured after model loading, ChromaDB initialization, a pre-warming query, and sequential execution of all 60 benchmark scenarios).
- **Native Windows or Docker:** **Native Windows (`platform: "win32"`)** bare-metal host execution, NOT Docker.
- **Process Scope:** **Standalone Python benchmark CLI process alone** (`scripts/benchmark_multilingual_synthesis_v2.py`), NOT the full FastAPI + Uvicorn + React/Nginx application stack.
- **1.8 GB Ceiling Enforcement:** **Only a software comparison constant (`"adr015_ceiling_mb": 1800.0`)** printed for reference; zero OS or cgroup memory cap was enforced during the Windows benchmark run (the `memory: 1800M` limit in `docker-compose.yml` applies only under Docker Compose).

---

## 3. Recommended Smallest Safe Repairs (Not Executed Here)

Before granting final Task RQ-1.4 sign-off, apply these minimal targeted fixes in order:

1. **Acquire & OCR/Extract Primary PCIM&H Monograph PDFs (or Honestly Downgrade Provenance):**
   - Download official PCIM&H e-book PDFs for **API Part-I, Vol. II (1999)** (*Brāhmī*, pp. 25–27) and **API Part-I, Vol. IV (2004)** (*Maṇḍūkaparṇī*, **pp. 61–63**) — and optionally **API Part-I, Vol. VIII (2011)** for *Maṇḍūkaparṇī* extracts — add them to `data/corpus_manifest.json` with true SHA-256 hashes, extract verbatim text via OCR/parser, and replace the hand-authored strings in `c2`/`c3` (correcting Vol. IV `pp. 61–63`, `source_snapshot`, `snapshot_hash`, and actual *Rasapanchaka* / physicochemical values; also correct `pcimh_source_ref` in `data/taxonomy/botanical_entities.json` line 30 from `58-60` to `61-63`).
   - *Minimal alternative if primary monograph PDFs cannot be hosted locally:* remove the false `01012024_API-Part-I-II.pdf` `source_snapshot`/`snapshot_hash`, mark `source_snapshot=null` / `snapshot_hash=null`, correct Vol. IV page refs (`61–63`) and pharmacognostic constants to match the actual printed API text, and document them explicitly as curated reference summaries rather than raw PDF extractions.
2. **Repair `doc-drugs_rules_1945_2024_09_09_2024-rule-158-b` Boundary & Metadata:**
   - Bound text strictly between `729[158B.` (PDF page **178**) and `730[158C.` (PDF page **181**), excluding `158C` and Footnote `731`.
   - Set `page_start=178`, `page_end=181`, `effective_from="2010-08-10"`, and `snapshot_hash="fb5b7675a9a0e9cb539fa0131875922f1bdd290389a192aa1a67d0b9d871eeb7"`.
   - Remove synthetic `[ADR-011]` / `Statutory Concept` text from verbatim statutory `content` (move ADR-011 regulatory cross-linkage into `notes` or a separate curated commentary/mapping chunk, and update benchmark v2 metadata/reranker accordingly if needed).
   - Re-index only the corrected `rule-158-b` chunk and trim `rule-158B` out of `en-rule-158` so no duplicate partial copy remains.
3. **Fix `RULE_HEADER_PATTERN` in `backend/app/services/ingestion/chunker.py`:**
   - Replace `(?:^|\n)\s*['\"`]?\s*\d*\[?\s*(\d+[A-Z]?)\.` with a grouped non-greedy bracketed footnote prefix so `\d+` cannot steal digits when `[` is absent, and reject trailing years/footnotes/table rows:
     ```python
     RULE_HEADER_PATTERN = re.compile(
         r"(?:^|\n)[ \t]*['\"`]?(?:\d+\[)?[ \t]*(\d+[A-Z]?)\.\s+([A-Z][^\n\—\-]{2,120}?)(?:[\—\-\.]\s*|\n)",
         re.MULTILINE,
     )
     ```
     Additionally, guard `parse_rules_document()` against footnote appendices (`Ins. by G.S.R.`, `Subs. by G.S.R.`), make `tests/test_chunker.py` write `chunk_all()` to a temporary directory (`tmp_path` / `tempfile.TemporaryDirectory`) instead of mutating workspace `data/processed/structural_chunks/`, and add unit tests asserting `Rule 158`, `Rule 158A`, `Rule 158B`, `Rule 158C`, `Rule 159`, and `Rule 160` parse with exact rule numbers.
4. **Clarify Report Claims & Re-run Affected Artifacts:**
   - Update RQ-1.4 reports to distinguish Rule 158B (ASU licensing effectiveness/safety framework) from Second Schedule API botanical standards, clarify `721.86 MB` as warm Windows point-in-time CLI RSS (`adr015_ceiling_mb=1800` unenforced in native Windows), and note that `botanical_taxon` / `botanical_candidate_taxa` / `is_ambiguous` reside on synthesis/NLU schemas rather than chunk metadata.
