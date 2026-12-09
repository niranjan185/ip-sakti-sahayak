# Phase 7 — Task 7.1: Protected Legal & Ayurvedic Glossary Schema

**Document Version:** 1.0.0  
**Phase:** 7 — Indic Multilingual Grounded Legal RAG  
**Task:** 7.1 — Indic Language Understanding, Normalization & Protected Legal Glossaries  
**Status:** Approved & Verified  
**Date:** November 2026  

---

## 1. Architectural Purpose & Legal Safeguards

The **Protected Legal Glossary** (`ProtectedLegalGlossaryService`) is a deterministic, controlled legal ontology designed to safeguard critical statutory citations, regulatory phrases, international treaties, and botanical terms against semantic drifting, lossy translation, or hallucination during cross-lingual query processing.

Under Indian jurisprudence and international IP conventions:
1. **Statutory Non-Translation**: Legal terms such as *"Section 3(p)"*, *"Rule 158B"*, or *"Access and Benefit Sharing"* possess exact judicial definitions in Indian statutes (Patents Act 1970, Biological Diversity Act 2002, Drugs and Cosmetics Act 1940). They must not be translated into loose colloquial approximations.
2. **Controlled Multilingual Linking**: When queries arrive in Hindi, Telugu, Tamil, Kannada, or Malayalam, the glossary provides direct bidirectional pointers to canonical English statutory forms and verified vernacular equivalents.
3. **ADR-011 Botanical Integrity**: Vernacular botanical names that encompass taxonomically divergent species (*Brahmi*, *Shankhapushpi*) explicitly trigger ambiguity flags and prevent premature or erroneous taxonomic narrowing.

---

## 2. 10 Protected Categories (Taxonomy Version 1.0.0)

| Category Code | Category Name | Scope & Statutory Context | Example Canonical Terms |
|:---:|:---|:---|:---|
| **A** | **Statutory Exclusion Provisions** | Provisions under the Indian Patents Act 1970 governing non-patentable subject matter. | `Section 3(p)` (Traditional Knowledge), `Section 3(e)` (Admixture), `Section 3(d)` (Efficacy), `Section 3(j)` (Plants/Animals). |
| **B** | **Regulatory Compliance Provisions** | Licensing, trial exemption, and schedule requirements under the Drugs and Cosmetics Rules 1945 and Biological Diversity Rules 2004. | `Rule 158B` (Proof of effectiveness for ASU drugs), `Form 1` (Approval for foreign access), `Form 3` (Prior approval for IPR). |
| **C** | **Constitutional & International Treaties** | International IP instruments, multilateral agreements, and traditional knowledge repositories. | `Article 27(3)(b)` TRIPS, `Nagoya Protocol`, `Convention on Biological Diversity (CBD)`, `TKDL`, `Patent Cooperation Treaty (PCT)`. |
| **D** | **Biodiversity Governance & ABS** | Statutory bodies and legal concepts established under the Biological Diversity Act 2002. | `National Biodiversity Authority (NBA)`, `State Biodiversity Board (SBB)`, `Access and Benefit Sharing (ABS)`, `Section 40 (NTC)`. |
| **E** | **Drug Regulatory Governance** | Statutory regulatory entities governing traditional medicine manufacturing, sales, and clinical trials. | `Ministry of Ayush`, `Drugs and Cosmetics Act 1940`, `DCGI`, `State Licensing Authority (SLA)`, `ASU Drugs`. |
| **F** | **Classical Formulary Authorities** | Treatises recognized under the First Schedule to the Drugs and Cosmetics Act 1940. | `First Schedule`, `Charaka Samhita`, `Sushruta Samhita`, `Ashtanga Hridaya`, `Ayurvedic Pharmacopoeia of India (API)`. |
| **G** | **Core Ayurvedic Terminology** | Fundamental pharmacological, physiological, and dosage-form concepts in Ayurveda. | `Prakriti`, `Dosha`, `Rasa`, `Guna`, `Veerya`, `Vipaka`, `Prabhava`, `Shodhana`, `Bhasma`, `Asava`, `Arishta`, `Kwatha`. |
| **H** | **Botanical Entities** | Medicinal plants utilized in Ayurvedic formulations, cross-mapped to PCIM&H and BSI taxonomy. | `Ashwagandha`, `Brahmi` (Dual-species), `Shankhapushpi` (Tri-species), `Haridra`, `Neem`, `Tulsi`, `Guduchi`, `Guggulu`. |
| **I** | **Prior Art & Patentability Mechanics** | Jurisprudential doctrines governing novelty, obviousness, and statutory challenges. | `Prior Art`, `Anticipation`, `Novelty`, `Inventive Step`, `Non-obviousness`, `Biopiracy`, `Revocation Section 64`. |
| **J** | **Compliance Verbs & Obligations** | Statutory operational terms imposing mandatory compliance or legal exemptions. | `Prior Approval Required`, `Exempt from Approval`, `Mandatory Disclosure`, `Commercial Utilization`, `Benefit Sharing Agreement`. |

---

## 3. Schema Structure & Typed Representation

### 3.1 Pydantic Model (`ProtectedTermMatch`)

```python
class ProtectedTermMatch(BaseModel):
    category: GlossaryCategory
    canonical_term: str
    matched_surface: str
    target_language: LanguageCode
    statutory_definition_ref: Optional[str] = None
    is_statutorily_protected: bool = True
    context_notes: Optional[str] = None
```

### 3.2 Category Definition (`GlossaryCategory`)

```python
class GlossaryCategory(str, Enum):
    STATUTORY_EXCLUSIONS = "A_statutory_exclusions"
    REGULATORY_COMPLIANCE = "B_regulatory_compliance"
    INTERNATIONAL_TREATIES = "C_international_treaties"
    BIODIVERSITY_ABS = "D_biodiversity_abs"
    DRUG_REGULATORY_GOVERNANCE = "E_drug_regulatory_governance"
    CLASSICAL_FORMULARIES = "F_classical_formularies"
    AYURVEDIC_CONCEPTS = "G_ayurvedic_concepts"
    BOTANICAL_ENTITIES = "H_botanical_entities"
    PATENTABILITY_MECHANICS = "I_patentability_mechanics"
    COMPLIANCE_OBLIGATIONS = "J_compliance_obligations"
```

---

## 4. Multilingual Surface Variant Mapping Matrix

| Category | Canonical Term | English Variants | Hindi (hi) | Telugu (te) | Tamil (ta) | Kannada (kn) | Malayalam (ml) |
|:---:|:---|:---|:---|:---|:---|:---|:---|
| **A** | `Section 3(p)` | `Sec 3(p)`, `S. 3(p)` | धारा 3(p) | సెక్షన్ 3(p) | பிரிவு 3(p) | ಕಲಂ 3(p) | വകുപ്പ് 3(p) |
| **A** | `Section 3(e)` | `Sec 3(e)`, `S. 3(e)` | धारा 3(e) | సెక్షన్ 3(e) | பிரிவு 3(e) | ಕಲಂ 3(e) | വകുപ്പ് 3(e) |
| **B** | `Rule 158B` | `Rule 158-B` | नियम 158B | రూల్ 158B | விதி 158B | ನಿಯಮ 158B | ചട്ടം 158B |
| **C** | `Nagoya Protocol` | `Nagoya` | नागोया प्रोटोकॉल | నగోయా ప్రోటోకాల్ | நகோயா நெறிமுறை | ನಗೋಯಾ ಪ್ರೋಟೋಕಾಲ್ | നഗോയ പ്രോട്ടോക്കോൾ |
| **C** | `TRIPS Article 27` | `TRIPS Art 27` | ट्रिप्स अनुच्छेद 27 | ట్రిప్స్ ఆర్టికల్ 27 | ட்ரிப்ஸ் பிரிவு 27 | ಟ್ರಿಪ್ಸ್ ಆರ್ಟಿಕಲ್ 27 | ട്രിപ്സ് ആർട്ടിക്കിൾ 27 |
| **D** | `NBA` | `National Biodiversity Authority` | राष्ट्रीय जैव विविधता प्राधिकरण | జాతీయ జీవవైవిధ్య ప్రాధికార సంస్థ | தேசிய பல்லுயிர் ஆணையம் | ರಾಷ್ಟ್ರೀಯ ಜೀವವೈವಿಧ್ಯ ಪ್ರಾಧಿಕಾರ | ദേശീയ ജൈവവൈവിധ്യ അതോറിറ്റി |
| **D** | `ABS` | `Access and Benefit Sharing` | पहुंच और लाभ साझाकरण | సదుపాయం మరియు లాభాల పంపిణీ | அணுகல் மற்றும் பலன் பகிர்வு | ಪ್ರವೇಶ ಮತ್ತು ಲಾಭ ಹಂಚಿಕೆ | പ്രാപ്യതയും നേട്ട പങ്കിടലും |
| **E** | `AYUSH Ministry` | `Ministry of Ayush` | आयुष मंत्रालय | ఆయుష్ మంత్రిత్వ శాఖ | ஆயுஷ் அமைச்சகம் | ಆಯುಷ್ ಸಚಿವಾಲಯ | ആയുഷ് മന്ത്രാലയം |
| **F** | `Charaka Samhita` | `Caraka Samhita` | चरक संहिता | చరక సంహిత | சரக சம்ஹிதை | ಚರಕ ಸಂಹಿತೆ | ചരക സംഹിത |
| **G** | `Bhasma` | `Calcined Ash` | भस्म | భస్మం | பற்பம் / பஸ்மம் | ಭಸ್ಮ | ഭസ്മം |
| **H** | `Ashwagandha` | `Withania somnifera` | अश्वगंधा | అశ్వగంధ | அஸ்வகந்தா / அமுக்கிரா | ಅಶ್ವಗಂಧ | അശ്വഗന്ധ / അമുക്കുരം |
| **H** | `Brahmi` | `Bacopa / Centella` | ब्राह्मी | బ్రాహ్మి | பிராமி / வல்லாரை | ಬ್ರಾಹ್ಮಿ | ബ്രാഹ്മി / മുത്തിൾ |
| **I** | `Prior Art` | `Existing Art` | पूर्व कला / ज्ञात कला | పూర్వ కళ | முன்னைய கலை | ಪೂರ್ವ ಕಲೆ | മുൻകാല അറിവ് |
| **J** | `Prior Approval` | `Mandatory Permission` | पूर्व अनुमोदन | ముందస్తు అనుమతి | முன் அனுமதி | ಪೂರ್ವಾನುಮತಿ | മുൻകൂർ അനുമതി |

---

## 5. Ambiguity Handling & ADR-011 Compliance

### 5.1 Multi-Species Botanical Entities
When a query references vernacular names mapped to multiple distinct botanical species:
1. `BotanicalTerminologyRecognizer` identifies the surface match.
2. The match is correlated with `BotanicalEntityGovernanceService` (established in Phase 4).
3. If `is_ambiguous = True`, the system attaches the full candidate species list (`species_candidates = [...]`) and emits an explicit ADR-011 warning:
   - *Example (Brahmi)*: Emits candidate taxa *Bacopa monnieri* (Scrophulariaceae / Plantaginaceae) and *Centella asiatica* (Apiaceae).
   - *Example (Shankhapushpi)*: Emits candidate taxa *Convolvulus pluricaulis*, *Evolvulus alsinoides*, and *Clitoria ternatea*.
4. Downstream retrieval receives explicit guidance to query both candidate pathways rather than unilaterally selecting one.

### 5.2 Standalone Statutory Keywords
If an Indic query contains statutory keywords (`धारा`, `నెంబరు`, `பிரிவு`, `ಕಲಂ`, `വകുപ്പ്`) lacking an associated provision number:
- `LegalReferenceCandidate` marks `canonical_reference = "Section [Unspecified]"`.
- `is_verified_format = False` and `is_ambiguous = True`.
- Subsystem attaches a user warning: *"Statutory provision reference is incomplete; please provide the section or rule number"*.

