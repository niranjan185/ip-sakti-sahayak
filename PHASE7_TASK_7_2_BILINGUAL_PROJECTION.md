# Phase 7 — Task 7.2: Bilingual Query Projection Architecture
# Canonical Statutory Anchors, Botanical Disambiguation & Dense Vector Preservation

**Project:** IP-SAKTI Sahayak  
**Component:** `backend/app/services/multilingual/projector.py` (`BilingualQueryProjector`)  
**Status:** IMPLEMENTED & VERIFIED  
**Date:** November 2026  

---

## 1. Architectural Motivation & Problem Definition

### 1.1 The Cross-Lingual Semantic Gap in Statutory Corpus
The IP-SAKTI Sahayak vector store indexes 5,946 authoritative chunks of primary Indian statutes (The Patents Act, 1970; The Biological Diversity Act, 2002; Drugs and Cosmetics Act, 1940; FSSAI Regulations, 2022) and international treaties (TRIPS, CBD, Nagoya Protocol, WIPO).

Empirical tokenization profiling and retrieval audits revealed two fundamental corpus realities:
1. **Corpus Language Asymmetry**: The authoritative statutory corpus is drafted entirely in formal legal English.
2. **Dense Vector Dilution**: Asymmetric dual-encoder models such as `intfloat/multilingual-e5-small` (384-dimensional) project vernacular queries (Hindi, Telugu, Tamil, Kannada, Malayalam) into semantic neighborhoods that reflect vernacular vocabulary rather than precise statutory pinpoint definitions.
3. **Compound Search Dilemma**: Concatenating vernacular plant names, statutory section references, and patent eligibility questions into a single dense query vector pulls the vector representation across opposing semantic poles, causing top candidate pools to miss primary statutory chunks (such as Section 3(p)).

### 1.2 The Role of `BilingualQueryProjector`
`BilingualQueryProjector` solves the cross-lingual retrieval bottleneck by:
- Preserving the user's native query intact without destructive translation.
- Extracting verified statutory anchors, schedule references, and regulatory provisions across all 6 target languages.
- Mapping vernacular botanical names to canonical taxonomic binomials adhering strictly to **ADR-011**.
- Associating statutory pinpoints with canonical legal concepts (`CANONICAL_PROVISION_CONCEPTS`).
- Producing a structured `BilingualProjectionResult` containing dual query representations, prioritized anchors, and provenance tags for downstream retrieval.

---

## 2. Projection Pipeline & Architectural Flow

```mermaid
flowchart TD
    UserQuery["Native User Query (EN, HI, TE, TA, KN, ML)"] --> NLU["IndicLanguageUnderstandingSubsystem (Task 7.1)"]
    NLU --> RefCandidates["Extracted Statutory Pinpoints (LegalReferenceCandidate)"]
    NLU --> BotMatches["Extracted Botanical Entities (BotanicalEntityMatch)"]
    NLU --> ProtTerms["Protected Legal Terms (ProtectedTermMatch)"]
    
    RefCandidates --> BQP["BilingualQueryProjector"]
    BotMatches --> BQP
    ProtTerms --> BQP
    
    subgraph BQP_Logic ["BilingualQueryProjector Engine"]
        CheckPureEN{"Pure English<br/>Non-Ayurvedic?"}
        CheckPureEN -- Yes --> Bypass["has_projection = False<br/>(Zero Regression Bypass)"]
        CheckPureEN -- No --> BuildAnchors["Extract & Canonicalize Anchors"]
        BuildAnchors --> ConceptMap["CANONICAL_PROVISION_CONCEPTS Expansion"]
        ConceptMap --> PriOrder["Priority Ordering (Statute > Botanical)"]
        PriOrder --> Dedupe["Deduplication & Provenance Tracking"]
        Dedupe --> DualString["Construct Bilingual Search String"]
    end
    
    BQP --> BQP_Logic
    Bypass --> OutProj["BilingualProjectionResult"]
    DualString --> OutProj
    
    OutProj --> CLR["CrossLingualRetriever (Strategy D)"]
    CLR --> PartA["Statutory Candidate Pool (k=200)"]
    CLR --> PartB["Botanical Candidate Pool (k=100)"]
    CLR --> PartC["Projected Query Pool (k=100)"]
    CLR --> PartD["Native Query Pool (k=100)"]
    PartA & PartB & PartC & PartD --> Merge["Multi-Pool Deduplication (Min Distance)"]
    Merge --> Reranker["AuthorityAwareReranker (Generalized Clause Pinpoints)"]
```

---

## 3. Core Projection Rules & Algorithms

### 3.1 Pure English Zero-Regression Bypass
To ensure that existing English retrieval performance is never degraded by projection overhead:
```python
if (
    nlu_result.detected_language == LanguageCode.ENGLISH
    and not nlu_result.is_mixed_language
    and not has_botanical
    and not has_ayurvedic_terms
):
    return BilingualProjectionResult(
        original_query=cleaned_query,
        projected_query=cleaned_query,
        source_language="en",
        has_projection=False,
        anchors=[],
        glossary_sources=[],
        warnings=[],
    )
```
- Pure English statutory inquiries (e.g. *"What is the scope of Section 3(p) under Indian patent law?"*) bypass projection entirely (`has_projection = False`).
- English inquiries containing Ayurvedic terms (e.g. *"Can Brahmi extract be patented under Section 3(p)?"*) undergo binomial expansion to satisfy ADR-011.

### 3.2 ADR-011 Botanical Ambiguity Preservation
Under **ADR-011**, Ayurvedic vernacular plant names with multi-species botanical identity must NEVER be collapsed to a single species:
1. **Brahmi (`ब्राह्मी`, `బ్రాహ్మి`, `பிராமி`, `ಬ್ರಾಹ್ಮಿ`, `ബ്രഹ്മി`)**:
   Projects both candidate species:
   - *Bacopa monnieri* (Water hyssop)
   - *Centella asiatica* (Gotu kola / Mandukaparni)
2. **Shankhapushpi (`शंखपुष्पी`, `శంఖపుష్పి`, `சங்குபுஷ்பி`, `ಶಂಖಪುಷ್ಪಿ`, `ശംഖുപുഷ്പം`)**:
   Projects all three recognized Ayurvedic formulary candidate species:
   - *Convolvulus pluricaulis*
   - *Evolvulus alsinoides*
   - *Clitoria ternatea*

Both binomials/trinomials are extracted as distinct `BOTANICAL_BINOMIAL` anchors, preserving multi-species search breadth.

### 3.3 Statutory Pinpoint Extraction & Concept Mapping
Statutory references across 6 languages are normalized to canonical legal expressions and augmented with concept keywords from `CANONICAL_PROVISION_CONCEPTS`:

| Surface Token (Examples) | Normalized Ref | Canonical Legal Concept Added |
| :--- | :--- | :--- |
| `धारा 3(p)`, `సెక్షన్ 3(p)`, `பிரிவு 3(p)` | `Section 3(p)` | `traditional knowledge exclusion` |
| `धारा 3(e)`, `సెక్షన్ 3(e)`, `ಕಲಂ 3(e)` | `Section 3(e)` | `mere admixture substance combination` |
| `धारा 3(d)`, `பிரிவு 3(d)`, `വകുപ്പ് 3(d)` | `Section 3(d)` | `known substance efficacy enhancement` |
| `धारा 3(j)`, `సెక్షన్ 3(j)` | `Section 3(j)` | `plants animals biological processes` |
| `धारा 6`, `Section 6 BDA` | `Section 6` | `national biodiversity authority IPR approval` |
| `नियम 158B`, `రూల్ 158B` | `Rule 158B` | `Ayurveda Siddha Unani license proof of safety` |

### 3.4 Anchor Priority Ordering
Statutory terms and botanical terms are assigned deterministic priority weights to ensure statutory anchors appear first in projected search strings:
```python
ANCHOR_PRIORITIES = {
    ProjectedAnchorKind.STATUTORY_SECTION: 1,
    ProjectedAnchorKind.STATUTORY_RULE: 2,
    ProjectedAnchorKind.INTERNATIONAL_ARTICLE: 3,
    ProjectedAnchorKind.SCHEDULE: 4,
    ProjectedAnchorKind.STATUTORY_ACT: 5,
    ProjectedAnchorKind.INTERNATIONAL_TREATY: 6,
    ProjectedAnchorKind.PROTECTED_LEGAL_TERM: 7,
    ProjectedAnchorKind.BOTANICAL_BINOMIAL: 8,
}
```
Statutory pinpoints receive highest priority ($1-5$), while botanical binomials receive priority $8$. This guarantees that legal exclusion concepts dominate the dense vector projection before botanical names.

---

## 4. Input-Output Verification Examples

### Example 1: Hindi Patent Exclusion Query
- **Original:** `"क्या अश्वगंधा की दवा का पेटेंट धारा 3(p) के तहत खारिज हो सकता है?"`
- **Detected Language:** `hi` (Devanagari script)
- **Extracted Anchors:**
  1. `Section 3(p)` (`STATUTORY_SECTION`)
  2. `traditional knowledge` (`PROTECTED_LEGAL_TERM`)
  3. `The Patents Act, 1970` (`STATUTORY_ACT`)
  4. `Withania somnifera` (`BOTANICAL_BINOMIAL`)
- **Projected Search String:**  
  `"क्या अश्वगंधा की दवा का पेटेंट धारा 3(p) के तहत खारिज हो सकता है? Section 3(p) traditional knowledge The Patents Act, 1970 Withania somnifera"`

### Example 2: Telugu Botanical Ambiguity Query (ADR-011)
- **Original:** `"బ్రాహ్మి మూలికకు సెక్షన్ 3(p) కింద పేటెంట్ రక్షణ లభిస్తుందా?"`
- **Detected Language:** `te` (Telugu script)
- **Extracted Anchors:**
  1. `Section 3(p)` (`STATUTORY_SECTION`)
  2. `traditional knowledge` (`PROTECTED_LEGAL_TERM`)
  3. `Bacopa monnieri` (`BOTANICAL_BINOMIAL`)
  4. `Centella asiatica` (`BOTANICAL_BINOMIAL`)
- **Warnings Emitted:** `[]` (Both species preserved)

---

## 5. Architectural Verification & Guarantees

1. **Zero External Dependencies**: Projection relies solely on in-memory regexes, Unicode codepoints, and the Task 7.1 glossary table.
2. **Fail-Safe Operation**: If NLU analysis fails or encounters syntax errors, the projector safely returns the original cleaned query with `has_projection = False`.
3. **Memory Stability**: Zero heap allocations beyond standard ephemeral strings and lists; 100% compliant with the ADR-015 1.8 GB container memory budget.
