# IP-SAKTI Sahayak — Language Support Matrix
## Linguistic Specifications, Tokenization Profiling & Terminology Mapping for 6 Indic Languages

**Project:** IP-SAKTI Sahayak  
**Document Identifier:** PHASE7-LANG-001  
**Milestone:** Phase 7.0 — Multilingual Indic Architecture Assessment  
**Date:** 2026-11-08  
**Status:** DRAFT / PENDING ARCHITECTURAL APPROVAL  

---

## 1. Overview & Classification Framework

IP-SAKTI Sahayak targets **6 languages** divided into two linguistic families:
- **Indo-European (Indo-Aryan Branch)**: English (`en`), Hindi (`hi`).
- **Dravidian Family (Southern Branch)**: Telugu (`te`), Tamil (`ta`), Kannada (`kn`), Malayalam (`ml`).

Each language exhibits distinct morphological, tokenization, and legal phraseology characteristics requiring tailored normalization and entity projection rules.

---

## 2. Comprehensive 6-Language Support Matrix

| Dimension | English (`en`) | Hindi (`hi`) | Telugu (`te`) | Tamil (`ta`) | Kannada (`kn`) | Malayalam (`ml`) |
|---|---|---|---|---|---|---|
| **Language Family** | Germanic (Indo-European) | Indo-Aryan (Indo-European) | Dravidian (South-Central) | Dravidian (Southern) | Dravidian (Southern) | Dravidian (Southern) |
| **Official Script** | Latin (`U+0000..U+007F`) | Devanagari (`U+0900..U+097F`) | Telugu (`U+0C00..U+0C7F`) | Tamil (`U+0B80..U+0BFF`) | Kannada (`U+0C80..U+0CFF`) | Malayalam (`U+0D00..U+0D7F`) |
| **Typology** | Analytic / Weak Inflection | Fusional / Postpositional | Agglutinative | Agglutinative | Agglutinative | Agglutinative |
| **Word Order** | S-V-O | S-O-V | S-O-V | S-O-V | S-O-V | S-O-V |
| **E5-Small Tokenization Profile** | Baseline (1.0x tokens/word) | 1.4x tokens/word (Moderate) | 2.1x tokens/word (High) | 2.1x tokens/word (High) | 2.3x tokens/word (High) | 1.9x tokens/word (Moderate-High) |
| **Subword Fragmentation Risk** | Low | Low-Medium | High (Agglutinative suffixes) | High (Agglutinative suffixes) | High (Agglutinative suffixes) | Medium-High (Chillu / Ligatures) |
| **Transliteration Demand** | None | High (Hinglish) | High (Tenglish) | High (Tanglish) | High (Kanglish) | High (Manglish) |
| **Corpus Alignment in ChromaDB** | 100% Native (5,946 Chunks) | Cross-Lingual Projection | Cross-Lingual Projection | Cross-Lingual Projection | Cross-Lingual Projection | Cross-Lingual Projection |
| **Support Tier** | **Tier 1 (Authoritative Baseline)** | **Tier 1 (Full Bilingual & Speech)** | **Tier 1 (Full Bilingual & Speech)** | **Tier 1 (Full Bilingual & Speech)** | **Tier 1 (Full Bilingual & Speech)** | **Tier 1 (Full Bilingual & Speech)** |

---

## 3. Granular Language Profiles

### 3.1. English (`en`) — Authoritative Statutory Baseline
- **Role**: Primary statutory source of truth. All 5,946 chunks in `ayurveda_legal_corpus` and 23 official gazette instruments are enacted in English.
- **Normalization**: Standard lowercase ASCII, punctuation strip, legal section regexes.
- **Key Statutory Terms**:
  - *"Section 3(p) — Traditional knowledge exclusion"*
  - *"Section 3(e) — Mere admixture / Synergism"*
  - *"Section 2(a) — Biological resources"*
  - *"Prior Informed Consent (PIC) & Mutually Agreed Terms (MAT)"*
  - *"National Biodiversity Authority (NBA)"*
  - *"Rule 158B — Drugs & Cosmetics Rules"*

---

### 3.2. Hindi (`hi`) — Devanagari Script
- **Unicode Block**: `U+0900` to `U+097F`
- **Empirical Tokenization**:
  - Sample sentence: `"क्या अश्वगंधा अर्क धारा 3(p) के तहत पेटेंट योग्य है?"`
  - Token count in `multilingual-e5-small`: **19 tokens** (compared to 14 tokens in English).
  - Tokens: `['▁क्या', '▁अ', 'श्व', 'गंध', 'ा', '▁अ', 'र्क', '▁धारा', '▁3', '(', 'p', ')', '▁के', '▁तहत', '▁पेट', 'ेंट', '▁योग', '्य', '▁है?']`
- **Linguistic Characteristics**:
  - Fusional inflection: Postpositions (`के तहत`, `का`, `की`, `के लिए`) are written as separated words, keeping root nouns cleaner than in Dravidian languages.
  - Conjunct consonants (*Samyuktaksara*, e.g., `श्व`, `र्क`, `ेंट`) decompose into consonant + virama + consonant.
- **Protected Legal Anchor Mapping**:
  - `धारा 3(p)` $\leftrightarrow$ `Section 3(p)`
  - `पेटेंट अधिनियम, 1970` $\leftrightarrow$ `The Patents Act, 1970`
  - `जैविक विविधता अधिनियम, 2002` $\leftrightarrow$ `The Biological Diversity Act, 2002`
  - `राष्ट्रीय जैव विविधता प्राधिकरण (एनबीए)` $\leftrightarrow$ `National Biodiversity Authority (NBA)`
  - `पारंपरिक ज्ञान डिजिटल लाइब्रेरी (टीकेडीएल)` $\leftrightarrow$ `Traditional Knowledge Digital Library (TKDL)`
- **Vernacular Botanical Mapping**:
  - *Withania somnifera* $\rightarrow$ अश्वगंधा (Ashwagandha), असगंध (Asgandh)
  - *Curcuma longa* $\rightarrow$ हल्दी (Haldi), हरिद्रा (Haridra)
  - *Tinospora cordifolia* $\rightarrow$ गिलोय (Giloy), गुडूची (Guduchi)

---

### 3.3. Telugu (`te`) — Telugu Script
- **Unicode Block**: `U+0C00` to `U+0C7F`
- **Empirical Tokenization**:
  - Sample sentence: `"అశ్వగంధ సారం సెక్షన్ 3(p) కింద పేటెంట్ పొందగలదా?"`
  - Token count in `multilingual-e5-small`: **21 tokens**.
  - Tokens: `['▁అ', 'శ్', 'వ', 'గం', 'ధ', '▁సా', 'రం', '▁సె', 'క్షన్', '▁3', '(', 'p', ')', '▁కిం', 'ద', '▁పే', 'టెంట్', '▁పొంద', 'గల', 'దా', '?']`
- **Linguistic Characteristics**:
  - Agglutinative morphology: Postpositions (e.g., `-కింద` [under], `-యొక్క` [of], `-ద్వారా` [through]) often attach directly to root stems, creating long compound tokens.
  - Subword fragmentation: The word `అశ్వగంధ` (Ashwagandha) fragments into 5 sub-tokens (`అ`, `శ్`, `వ`, `గం`, `ధ`), requiring entity protection before vector search.
- **Protected Legal Anchor Mapping**:
  - `సెక్షన్ 3(p)` $\leftrightarrow$ `Section 3(p)`
  - `పేటెంట్ చట్టం, 1970` $\leftrightarrow$ `The Patents Act, 1970`
  - `జీవవైవిధ్య చట్టం, 2002` $\leftrightarrow$ `The Biological Diversity Act, 2002`
  - `జాతీయ జీవవైవిధ్య ప్రాధికార సంస్థ` $\leftrightarrow$ `National Biodiversity Authority (NBA)`
  - `సాంప్రదాయ విజ్ఞానం` $\leftrightarrow$ `Traditional Knowledge`
- **Vernacular Botanical Mapping**:
  - *Withania somnifera* $\rightarrow$ అశ్వగంధ (Ashwagandha), పెన్నేరు (Penneru), దోమడొలుపు (Dommadolu)
  - *Curcuma longa* $\rightarrow$ పసుపు (Pasupu)
  - *Tinospora cordifolia* $\rightarrow$ తిప్పతీగ (Tippatiga)

---

### 3.4. Tamil (`ta`) — Tamil Script
- **Unicode Block**: `U+0B80` to `U+0BFF`
- **Empirical Tokenization**:
  - Sample sentence: `"அஸ்வகந்தா சாறு பிரிவு 3(p) இன் கீழ் காப்புரிமை பெற முடியுமா?"`
  - Token count in `multilingual-e5-small`: **21 tokens**.
  - Tokens: `['▁அ', 'ஸ்', 'வ', 'க', 'ந்தா', '▁சா', 'று', '▁பிரிவு', '▁3', '(', 'p', ')', '▁இன்', '▁கீழ்', '▁கா', 'ப்பு', 'ரிமை', '▁பெற', '▁முடி', 'யுமா', '?']`
- **Linguistic Characteristics**:
  - Phonemic economy: Tamil uses a single series of plosives (`க`, `ச`, `ட`, `த`, `ப`) without separate aspirated/voiced graphemes, causing loanwords like "Patent" to be written as `காப்புரிமை` (traditional) or `பேட்டண்ட்` (phonetic).
  - Sandhi mutations: Boundary changes between words occur frequently.
- **Protected Legal Anchor Mapping**:
  - `பிரிவு 3(p)` $\leftrightarrow$ `Section 3(p)`
  - `காப்புரிமைச் சட்டம், 1970` $\leftrightarrow$ `The Patents Act, 1970`
  - `உயிரியல் பன்முகத்தன்மை சட்டம், 2002` $\leftrightarrow$ `The Biological Diversity Act, 2002`
  - `தேசிய பல்லுயிர் ஆணையம்` $\leftrightarrow$ `National Biodiversity Authority (NBA)`
  - `பாரம்பரிய அறிவு` $\leftrightarrow$ `Traditional Knowledge`
- **Vernacular Botanical Mapping**:
  - *Withania somnifera* $\rightarrow$ அமுக்கரா (Amukkara), அஸ்வகந்தா (Ashwagandha)
  - *Curcuma longa* $\rightarrow$ மஞ்சள் (Manjal)
  - *Tinospora cordifolia* $\rightarrow$ சீந்தில் (Seenthil)

---

### 3.5. Kannada (`kn`) — Kannada Script
- **Unicode Block**: `U+0C80` to `U+0CFF`
- **Empirical Tokenization**:
  - Sample sentence: `"ಅಶ್ವಗಂಧ ಸಾರವು ಸೆಕ್ಷನ್ 3(p) ಅಡಿಯಲ್ಲಿ ಪೇಟೆಂಟ್ ಪಡೆಯಬಹುದೇ?"`
  - Token count in `multilingual-e5-small`: **23 tokens** (highest token fragmentation ratio).
  - Tokens: `['▁ಅ', 'ಶ್', 'ವ', 'ಗ', 'ಂಧ', '▁ಸಾ', 'ರ', 'ವು', '▁ಸೆ', 'ಕ್ಷನ್', '▁3', '(', 'p', ')', '▁ಅಡಿ', 'ಯಲ್ಲಿ', '▁ಪೇ', 'ಟೆಂಟ್', '▁ಪಡೆ', 'ಯ', 'ಬಹು', 'ದೇ', '?']`
- **Linguistic Characteristics**:
  - Heavily inflected nominal and verbal morphology with case suffixes (`-ಅಡಿಯಲ್ಲಿ` [under], `-ಇಂದ` [from], `-ಗೆ` [to]) welded to substantives.
  - Ottakshara (subscript consonants) produce complex character clusters.
- **Protected Legal Anchor Mapping**:
  - `ಸೆಕ್ಷನ್ 3(p)` $\leftrightarrow$ `Section 3(p)`
  - `ಪೇಟೆಂಟ್ ಕಾಯ್ದೆ, 1970` $\leftrightarrow$ `The Patents Act, 1970`
  - `ಜೈವಿಕ ವೈವಿಧ್ಯತೆ ಕಾಯ್ದೆ, 2002` $\leftrightarrow$ `The Biological Diversity Act, 2002`
  - `ರಾಷ್ಟ್ರೀಯ ಜೀವವೈವಿಧ್ಯ ಪ್ರಾಧಿಕಾರ` $\leftrightarrow$ `National Biodiversity Authority (NBA)`
  - `ಪಾರಂಪರಿಕ ಜ್ಞಾನ` $\leftrightarrow$ `Traditional Knowledge`
- **Vernacular Botanical Mapping**:
  - *Withania somnifera* $\rightarrow$ ಅಶ್ವಗಂಧ (Ashwagandha), ಅಸಗದ್ದಿ (Asagaddi), ಹಿರೇಮದ್ದಿನ ಗಿಡ (Hiremaddina Gida)
  - *Curcuma longa* $\rightarrow$ ಅರಸಿನ (Arisina)
  - *Tinospora cordifolia* $\rightarrow$ ಅಮೃತ ಬಳ್ಳಿ (Amrutha Balli)

---

### 3.6. Malayalam (`ml`) — Malayalam Script
- **Unicode Block**: `U+0D00` to `U+0D7F`
- **Empirical Tokenization**:
  - Sample sentence: `"അശ്വഗന്ധ സത്ത് സെക്ഷൻ 3(p) പ്രകാരം പേറ്റന്റ് ചെയ്യാൻ കഴിയുമോ?"`
  - Token count in `multilingual-e5-small`: **19 tokens**.
  - Tokens: `['▁അ', 'ശ്വ', 'ഗന്ധ', '▁സ', 'ത്ത്', '▁സെക്', 'ഷൻ', '▁3', '(', 'p', ')', '▁പ്രകാരം', '▁പേ', 'റ്റ', 'ന്റ്', '▁ചെയ്യാൻ', '▁കഴിയു', 'മോ', '?']`
- **Linguistic Characteristics**:
  - Rich consonant ligatures and Chillu characters (`ൺ`, `ൻ`, `ർ`, `ൽ`, `ൾ`, `ൿ`).
  - High frequency of Sanskrit loanwords with agglutinative Malayalam postpositions (`-പ്രകാരം` [according to], `-സംബന്ധിച്ച്` [regarding]).
- **Protected Legal Anchor Mapping**:
  - `സെക്ഷൻ 3(p)` $\leftrightarrow$ `Section 3(p)`
  - `പേറ്റന്റ് നിയമം, 1970` $\leftrightarrow$ `The Patents Act, 1970`
  - `ജൈവവൈവിധ്യ നിയമം, 2002` $\leftrightarrow$ `The Biological Diversity Act, 2002`
  - `ദേശീയ ജൈവവൈവിധ്യ അതോറിറ്റി` $\leftrightarrow$ `National Biodiversity Authority (NBA)`
  - `പരമ്പരാഗത അറിവ്` $\leftrightarrow$ `Traditional Knowledge`
- **Vernacular Botanical Mapping**:
  - *Withania somnifera* $\rightarrow$ അമുക്കുരം (Amukkuram), അശ്വഗന്ധ (Ashwagandha)
  - *Curcuma longa* $\rightarrow$ മഞ്ഞൾ (Manjal)
  - *Tinospora cordifolia* $\rightarrow$ ചിറ്റമൃത് (Chithramruthu)

---

## 4. Sanskrit & Classical Formulation Terminology Policy

Sanskrit technical terminology codified in classical texts (*Charaka Samhita*, *Sushruta Samhita*, *Ashtanga Hridaya*) and the First Schedule of the Drugs and Cosmetics Act, 1940 must be governed by strict preservation policies:

| Classical Term | Acceptable Hindi | Acceptable Telugu | Acceptable Tamil | Acceptable Kannada | Acceptable Malayalam | Strictly Forbidden Substitutions |
|---|---|---|---|---|---|---|
| *Rasa* (Taste) | रस (Rasa) | రసం (Rasam) | சுவை / ரசம் | ರಸ (Rasa) | രസം (Rasam) | "Chemical Flavor", "Sugar" |
| *Bhasma* (Incinerated ash) | भस्म (Bhasma) | భస్మం (Bhasmam) | பற்பம் / பஸ்மம் | ಭಸ್ಮ (Bhasma) | ഭസ്മം (Bhasmam) | "Metal Oxide Powder", "Soot" |
| *Shodhana* (Purification) | शोधन (Shodhana) | శోధన (Shodhana) | சுத்தி (Suddhi) | ಶೋಧನೆ (Shodhana) | ശോധന (Shodhana) | "Filtration", "Industrial Wash" |
| *Asava / Arishta* (Fermented decoction) | आसव / अरिष्ट | ఆసవం / అరిష్టం | ஆசவம் / அரிஷ்டம் | ಆಸವ / ಅರಿಷ್ಟ | ആസവം / അരിഷ്ടം | "Alcoholic Beverage", "Wine" |
| *Ayurveda Aahar* | आयुर्वेद आहार | ఆయుర్వేద ఆహార | ஆயுர்வேத ஆஹார் | ಆಯುರ್ವೇದ ಆಹಾರ | ആയുർവേദ ആഹാരം | "Health Snack", "Diet Food" |

---

## 5. Language Support Tier Governance

- **Tier 1 (English, Hindi, Telugu, Tamil, Kannada, Malayalam)**:
  - Supported for: Language auto-detection, Unicode normalization, protected legal glossary, botanical synonym expansion, cross-lingual dual-representation retrieval, deterministic bilingual synthesis, optional LLM generation, dual-panel UI presentation, and speech ASR/TTS.
  - Evaluation threshold: $\ge 85\%$ Recall@5 on bilingual retrieval benchmarks, 100% citation verification rate, zero contradiction rate on Section 3(p) exclusion.
- **Unsupported Languages (Other 16 Scheduled Languages)**:
  - Automatic detection flags language as unsupported.
  - System responds with a polite localized message in English and Hindi inviting the user to select one of the 6 supported languages.

