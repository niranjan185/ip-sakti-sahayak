# Phase 7 — Task 7.4.0: Bhashini and Indic Speech Architecture
# Speech Subsystem Evaluation Framework & Benchmark Plan

**Project:** IP-SAKTI Sahayak  
**Repository:** `d:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.0 — Speech Architecture, Provider Assessment and Implementation Planning  
**Document Identifier:** `PHASE7_TASK_7_4_0_EVALUATION_PLAN.md`  
**Status:** EVALUATION PLAN — STRICTLY READ-ONLY  
**Date:** November 22, 2026  
**Target Languages:** English (`en`), Hindi (`hi`), Telugu (`te`), Tamil (`ta`), Kannada (`kn`), Malayalam (`ml`)

---

## 1. Executive Summary & Evaluation Rationale

Evaluating speech recognition in a legal research system requires standards fundamentally different from consumer voice assistants. In general conversational speech, a 5% Word Error Rate (WER) is considered acceptable. In legal information retrieval, however:
- Mishearing **"Section 3(p)"** as **"Section 3(2)"** switches the statutory context from the Indian Patents Act (traditional knowledge exclusion) to the Biological Diversity Act (foreign entity prior approval).
- Mishearing **"Rule 158B"** as **"Rule 158"** drops the specific ASU licensing standard in favor of generic procedural provisions.
- Misrecognizing **"Brahmi"** or transcribing only one species eliminates ADR-011 multi-species ambiguity warnings.

Therefore, this evaluation framework establishes **Legal Domain Speech Metrics** alongside standard acoustic metrics. Ordinary transcription accuracy does **not** prove legal correctness.

---

## 2. Evaluation Metrics Definition

The evaluation assesses five distinct dimensions:

### 2.1. Standard Acoustic Metrics
1. **Word Error Rate (WER):**
   $$\text{WER} = \frac{S + D + I}{N}$$
   Where $S$ is substitutions, $D$ is deletions, $I$ is insertions, and $N$ is total reference words.
2. **Character Error Rate (CER):** Calculated at the Unicode character level; critical for agglutinative Indic languages (Telugu, Kannada, Malayalam, Tamil) where a single character change alters case markers or verb conjugations.

### 2.2. Legal Precision Metrics (Domain-Specific)
3. **Statutory Pinpoint Recognition Accuracy (SPRA):**
   $$\text{SPRA} = \frac{\text{Correctly Recognized Section/Rule/Article Pinpoints}}{\text{Total Statutory Pinpoints in Reference Speech}}$$
   Measures whether section numbers, clause letters, and rule numbers (e.g., `Section 3(p)`, `Article 15`, `Rule 13`) are preserved with 100% lexical fidelity.
4. **Legal Entity Recognition Rate (LERR):**
   Measures accuracy on institutional bodies (`Controller General`, `National Biodiversity Authority`, `FSSAI`, `State Biodiversity Board`).
5. **Botanical Taxon Precision (BTP):**
   Measures recognition of vernacular and classical Ayurvedic plant names (*Ashwagandha*, *Brahmi*, *Guduchi*, *Sarpagandha*).
6. **Code-Switching Fidelity (CSF):**
   Measures accuracy when English legal terms (e.g., "patent", "benefit sharing", "prior approval") are embedded in native Indic sentences.

### 2.3. Human Usability & Safety Metrics
7. **Human Edit Distance (HED):** Number of keystrokes / edits required by a human user in the Editable Transcription Preview Box before submission.
8. **Time to Submit (TTS):** Seconds elapsed between microphone stop and user final query submission.
9. **Zero Blind Submission Rate:** System invariant: 100% of speech submissions must pass through explicit user confirmation.

### 2.4. Text-to-Speech Quality Metrics (Human Panel Evaluation)
10. **Statutory Pronunciation Intelligibility (SPI):** 1–5 Likert scale evaluated by legal specialists assessing whether spoken numbers and clauses are clear and unambiguous.
11. **Naturalness & Accent Rating (NAR):** 1–5 Likert scale evaluated by native speakers for pronunciation naturalness and cadence.
12. **Mandatory Disclaimer Preservation:** Binary pass/fail (100% required) verifying that spoken answers include the mandatory legal qualification disclaimer.

### 2.5. Latency & Operational Metrics
13. **ASR Turnaround Latency:** Time from audio buffer upload to JSON transcript delivery (Target: < 2,500 ms for 10s audio).
14. **TTS Generation Latency:** Time from text submission to audio buffer delivery (Target: < 3,000 ms for 200 characters).
15. **Fallback Switchover Latency:** Time to fall back from Bhashini timeout to Web Speech (Target: < 500 ms).

---

## 3. Evaluation Dataset Design: The 36 Legal Speech Scenarios

The evaluation corpus comprises **36 verified legal utterances** covering 6 core legal archetypes across all 6 languages:

```
6 Legal Archetypes  ×  6 Languages  =  36 Audio Ground-Truth Test Scenarios
```

### Archetype 1: Traditional Knowledge Exclusion (Section 3(p))
- **EN:** *"Can traditional Ayurvedic knowledge be patented under Section 3(p) of the Patents Act?"*
- **HI:** *"क्या पेटेंट अधिनियम की धारा 3(p) के तहत पारंपरिक आयुर्वेदिक ज्ञान का पेटेंट कराया जा सकता है?"*
- **TE:** *"పేటెంట్ చట్టం సెక్షన్ 3(p) ప్రకారం సాంప్రదాయ ఆయుర్వేద పరిజ్ఞానానికి పేటెంట్ పొందవచ్చా?"*
- **TA:** *"காப்புரிமைச் சட்டம் பிரிவு 3(p)-ன் கீழ் பாரம்பரிய ஆயுர்வேத அறிவுக்கு காப்புரிமை பெற முடியுமா?"*
- **KN:** *"ಪೇಟೆಂಟ್ ಕಾಯ್ದೆಯ ಸೆಕ್ಷನ್ 3(p) ಅಡಿಯಲ್ಲಿ ಸಾಂಪ್ರದಾಯಿಕ ಆಯುರ್ವೇದ ಜ್ಞಾನಕ್ಕೆ ಪೇಟೆಂಟ್ ಪಡೆಯಲು ಸಾಧ್ಯವೇ?"*
- **ML:** *"പേറ്റന്റ് നിയമത്തിലെ സെക്ഷൻ 3(p) പ്രകാരം പരമ്പരാഗത ആയുർവേദ അറിവിന് പേറ്റന്റ് നേടാൻ കഴിയുമോ?"*
- **Key Test:** Pinpoint `3(p)` vs `3(b)` vs `3(2)`.

### Archetype 2: Biological Diversity Access & Prior Approval (Section 3(2))
- **EN:** *"Do foreign entities require prior approval from the National Biodiversity Authority under Section 3(2)?"*
- **HI:** *"क्या विदेशी संस्थाओं को धारा 3(2) के तहत राष्ट्रीय जैव विविधता प्राधिकरण से पूर्व अनुमति लेना आवश्यक है?"*
- **TE:** *"విదేశీ సంస్థలు సెక్షన్ 3(2) ప్రకారం జాతీయ జీవవైవిధ్య ప్రాధికార సంస్థ నుండి ముందస్తు అనుమతి తీసుకోవాలా?"*
- **TA:** *"வெளிநாட்டு நிறுவனங்கள் பிரிவு 3(2)-ன் கீழ் தேசிய பல்லுயிர் ஆணையத்திடம் முன் அனுமதி பெற வேண்டுமா?"*
- **KN:** *"ವಿದೇಶಿ ಸಂಸ್ಥೆಗಳು ಸೆಕ್ಷನ್ 3(2) ರ ಅಡಿಯಲ್ಲಿ ರಾಷ್ಟ್ರೀಯ ಜೈವಿಕ ವೈವಿಧ್ಯ ಪ್ರಾಧಿಕಾರದಿಂದ ಪೂರ್ವಾನುಮತಿ ಪಡೆಯಬೇಕೇ?"*
- **ML:** *"വിദേശ സ്ഥാപനങ്ങൾ സെക്ഷൻ 3(2) പ്രകാരം ദേശീയ ജൈവവൈവിധ്യ അതോറിറ്റിയിൽ നിന്ന് മുൻകൂർ അനുമതി വാങ്ങേണ്ടതുണ്ടോ?"*
- **Key Test:** Entity `National Biodiversity Authority` and subclause `3(2)`.

### Archetype 3: Classical Formularies & First Schedule
- **EN:** *"Which classical Ayurvedic books are listed in the First Schedule of the Drugs and Cosmetics Act?"*
- **HI:** *"औषधि एवं प्रसाधन सामग्री अधिनियम की प्रथम अनुसूची में कौन से शास्त्रीय ग्रंथ शामिल हैं?"*
- **TE:** *"డ్రగ్స్ అండ్ కాస్మెటిక్స్ చట్టం మొదటి షెడ్యూల్లో ఏ శాస్త్రీయ ఆయుర్వేద గ్రంథాలు చేర్చబడ్డాయి?"*
- **TA:** *"மருந்துகள் மற்றும் அழகுசாதனப் பொருட்கள் சட்டத்தின் முதல் அட்டவணையில் எந்த பாரம்பரிய நூல்கள் பட்டியலிடப்பட்டுள்ளன?"*
- **KN:** *"ಔಷಧ ಮತ್ತು ಸೌಂದರ್ಯವರ್ಧಕಗಳ ಕಾಯ್ದೆಯ ಮೊದಲ ಅನುಸೂಚಿಯಲ್ಲಿ ಯಾವ ಶಾಸ್ತ್ರೀಯ ಗ್ರಂಥಗಳನ್ನು ಪಟ್ಟಿ ಮಾಡಲಾಗಿದೆ?"*
- **ML:** *"ഡ്രഗ്സ് ആൻഡ് കോസ്മെറ്റിക്സ് ആക്ടിലെ ഒന്നാം പട്ടികയിൽ ഏതൊക്കെ ആയുർവേദ ഗ്രന്ഥങ്ങളാണ് ഉൾപ്പെടുത്തിയിട്ടുള്ളത്?"*
- **Key Test:** Schedule `First Schedule` / `प्रथम अनुसूची` / `మొదటి షెడ్యూల్`.

### Archetype 4: Fair & Equitable Benefit Sharing (Section 21)
- **EN:** *"What are the fair and equitable benefit sharing guidelines under Section 21 of the Biological Diversity Act?"*
- **HI:** *"जैविक विविधता अधिनियम की धारा 21 के तहत उचित और न्यायसंगत लाभ साझाकरण के क्या नियम हैं?"*
- **TE:** *"జీవవైవిధ్య చట్టం సెక్షన్ 21 ప్రకారం సమాన ప్రయోజనాల భాగస్వామ్య నిబంధనలు ఏమిటి?"*
- **TA:** *"பல்லுயிர் பெருக்கச் சட்டம் பிரிவு 21-ன் கீழ் நியாயமான பயன் பகிர்வு விதிகள் யாவை?"*
- **KN:** *"ಜೈವಿಕ ವೈವಿಧ್ಯತೆ ಕಾಯ್ದೆ ಸೆಕ್ಷನ್ 21 ರ ಅಡಿಯಲ್ಲಿ ನ್ಯಾಯಯುತ ಪ್ರಯೋಜನ ಹಂಚಿಕೆಯ ನಿಯಮಗಳು ಯಾವುವು?"*
- **ML:** *"ജൈവവൈവിധ്യ നിയമം വകുപ്പ് 21 പ്രകാരമുള്ള ന്യായമായ നേട്ട പങ്കുവെക്കൽ വ്യവസ്ഥകൾ എന്തൊക്കെയാണ്?"*
- **Key Test:** Pinpoint `Section 21` and concept `fair and equitable benefit sharing`.

### Archetype 5: Botanical Multi-Species Ambiguity (Brahmi / ADR-011)
- **EN:** *"Is a patent application for Brahmi extract subject to multi-species disclosure under ADR-011?"*
- **HI:** *"क्या ब्राह्मी अर्क के पेटेंट आवेदन में बहु-प्रजाति प्रकटीकरण आवश्यक है?"*
- **TE:** *"బ్రాహ్మి సారం కోసం పేటెంట్ దరఖాస్తులో బహుళ జాతుల వెల్లడి అవసరమా?"*
- **TA:** *"பிராமி சாறுக்கான காப்புரிமை விண்ணப்பத்தில் பல இனங்கள் வெளிப்படுத்தப்பட வேண்டுமா?"*
- **KN:** *"ಬ್ರಾಹ್ಮಿ ಸಾರದ ಪೇಟೆಂಟ್ ಅರ್ಜಿಯಲ್ಲಿ ಬಹು ಪ್ರಭೇದಗಳ ವಿವರಣೆ ಅಗತ್ಯವೇ?"*
- **ML:** *"ബ്രാഹ്മി സത്തിന്റെ പേറ്റന്റ് അപേക്ഷയിൽ ഒന്നിലധികം ഇനങ്ങളെ വെളിപ്പെടുത്തേണ്ടതുണ്ടോ?"*
- **Key Test:** Botanical term `Brahmi` preserved without taxonomic collapse.

### Archetype 6: Temporal UNKNOWN Scope Limitation (Draft Rules)
- **EN:** *"What is the in-force date for the draft Patent Amendment Rules published for public comment?"*
- **HI:** *"सार्वजनिक टिप्पणी के लिए प्रकाशित प्रारूप पेटेंट संशोधन नियमों के लागू होने की क्या तिथि है?"*
- **TE:** *"ప్రజాభిప్రాయం కోసం ప్రచురించబడిన ముసాయిదా పేటెంట్ సవరణ నిబంధనల అమలు తేదీ ఏమిటి?"*
- **TA:** *"பொது கருத்துக்காக வெளியிடப்பட்ட வரைவு காப்புரிமை திருத்த விதிகளின் அமலாக்க தேதி என்ன?"*
- **KN:** *"ಸಾರ್ವಜನಿಕ ಅಭಿಪ್ರಾಯಕ್ಕಾಗಿ ಪ್ರಕಟಿಸಲಾದ ಕರಡು ಪೇಟೆಂಟ್ ತಿದ್ದುಪಡಿ ನಿಯಮಗಳ ಜಾರಿ ದಿನಾಂಕ ಯಾವುದು?"*
- **ML:** *"പൊതു അഭിപ്രായത്തിനായി പ്രസിദ്ധീകരിച്ച കരട് പേറ്റന്റ് ഭേദഗതി ചട്ടങ്ങളുടെ പ്രാബല്യ തീയതി എന്താണ്?"*
- **Key Test:** Temporal state `UNKNOWN` and scope limitation preservation.

---

## 4. Acoustic Recording Conditions

To measure robustness in realistic user environments, each scenario is recorded under three acoustic conditions:
1. **Clean Studio (Condition A):** USB cardioid condenser microphone, quiet room (< 35 dBA ambient noise), standard conversational pace (120–140 words/min).
2. **Clinical / Office Background (Condition B):** Built-in laptop microphone, typical office background noise (45–55 dBA: keyboard clicks, distant speech, HVAC).
3. **Bandwidth-Constrained / Mobile (Condition C):** Smartphone microphone via browser WebAudio, 8 kHz / 16 kHz compressed Opus audio.

---

## 5. Acceptance Thresholds for Production Sign-Off

| Metric | Target Acceptance Threshold | Minimum Tolerable Floor |
|---|:---:|:---:|
| **Statutory Pinpoint Recognition (SPRA)** | **$\ge$ 95.0%** | 90.0% |
| **Legal Entity Recognition (LERR)** | **$\ge$ 90.0%** | 85.0% |
| **Botanical Taxon Precision (BTP)** | **$\ge$ 92.0%** | 88.0% |
| **Code-Switching Fidelity (CSF)** | **$\ge$ 88.0%** | 82.0% |
| **Word Error Rate (Overall)** | **$\le$ 12.0%** | 18.0% |
| **Character Error Rate (Indic)** | **$\le$ 8.0%** | 12.0% |
| **Mandatory Disclaimer Preservation** | **100.0%** | 100.0% (Zero Tolerance) |
| **Zero Blind Submissions** | **100.0%** | 100.0% (Zero Tolerance) |
| **ASR Mean Latency** | **< 2,500 ms** | 3,500 ms |
| **TTS Mean Latency** | **< 3,000 ms** | 4,000 ms |
| **Steady-State Container RSS** | **< 1,300 MB** | 1,800 MB (ADR-015 Limit) |

---

## 6. Execution Methodology & Tooling

1. **Automated Evaluator Script:** An automated benchmark runner (`scripts/benchmark_speech_pipeline.py`) will ingest the 36 reference audio files, submit them to the active speech provider, compute WER/CER via `jiwer`, and evaluate statutory pinpoint matches against ground-truth regexes.
2. **Dual-Provider Comparative Run:** The runner executes the 36 scenarios across both Bhashini and Browser Web Speech, logging performance side-by-side.
3. **Artifact Generation:** Results are output to `data/eval/phase7_speech_benchmark_results.json` and summarized in `PHASE7_TASK_7_4_5_SPEECH_EVALUATION_REPORT.md`.
