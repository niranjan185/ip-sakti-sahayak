"""Protected Legal and Ayurvedic Glossary Subsystem.

Phase 7 — Task 7.1: Versioned, structured glossary across 10 canonical categories (A-J),
preserving exact statutory anchors, Sanskrit IAST terms, and botanical ambiguity.
Adheres to ADR-011 and ADR-009.
"""

from typing import Any, Dict, List, Optional, Set, Tuple
from backend.app.schemas.multilingual import (
    GlossaryCategory,
    LanguageCode,
    ProtectedTermMatch,
)


class ProtectedLegalGlossaryService:
    """Manages the canonical, immutable multilingual glossary of statutory and Ayurvedic terminology."""

    VERSION = "1.0.0"

    # Core canonical glossary entries across Categories A through J
    _ENTRIES: List[Dict[str, Any]] = [
        # =========================================================================
        # Category A: Statutory Terminology
        # =========================================================================
        {
            "canonical_term": "Traditional Knowledge Exclusion",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.ENGLISH,
            "native_term": "Traditional Knowledge Exclusion",
            "transliteration": None,
            "jurisdiction": "INDIA",
            "source_reference": "Section 3(p), The Patents Act, 1970",
            "recognized_variants": [
                "TK exclusion",
                "traditional knowledge not an invention",
                "section 3(p) exclusion",
                "traditional knowledge",
                "traditional ayurvedic knowledge",
                "traditional ayurveda knowledge",
                "ayurvedic traditional knowledge",
                "traditional knowledge patents",
            ],
        },
        {
            "canonical_term": "Traditional Knowledge Exclusion",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.HINDI,
            "native_term": "पारंपरिक ज्ञान अपवर्जन",
            "transliteration": "Paramparik Gyan Apavarjan",
            "jurisdiction": "INDIA",
            "source_reference": "Section 3(p), The Patents Act, 1970",
            "recognized_variants": [
                "पारंपरिक ज्ञान बहिष्कार",
                "धारा 3(p) अपवर्जन",
                "पारंपरिक ज्ञान",
                "पारंपरिक आयुर्वेदिक ज्ञान",
                "पारंपरिक आयुर्वेद ज्ञान",
                "paramparik gyan",
            ],
        },
        {
            "canonical_term": "Traditional Knowledge Exclusion",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.TELUGU,
            "native_term": "సాంప్రదాయ విజ్ఞాన మినహాయింపు",
            "transliteration": "Sampradaya Vijnana Minahayimpu",
            "jurisdiction": "INDIA",
            "source_reference": "Section 3(p), The Patents Act, 1970",
            "recognized_variants": [
                "సాంప్రదాయ విజ్ఞానం పేటెంట్ కాదు",
                "సెక్షన్ 3(p) మినహాయింపు",
                "సంప్రదాయ విజ్ఞానం",
                "సాంప్రదాయ విజ్ఞానం",
                "సాంప్రదాయ పరిజ్ఞానం",
                "సాంప్రదాయ ఆయుర్వేద పరిజ్ఞానం",
                "సాంప్రదాయ ఆయుర్వేద పరిజ్ఞానాన్ని",
                "సాంప్రదాయక ఆయుర్వేద పరిజ్ఞానం",
                "sampradaya vijnanam",
            ],
        },
        {
            "canonical_term": "Traditional Knowledge Exclusion",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.TAMIL,
            "native_term": "பாரம்பரிய அறிவு விலக்கு",
            "transliteration": "Paarambariya Arivu Vilakku",
            "jurisdiction": "INDIA",
            "source_reference": "Section 3(p), The Patents Act, 1970",
            "recognized_variants": [
                "பாரம்பரிய அறிவு காப்புரிமை விலக்கு",
                "பிரிவு 3(p) விலக்கு",
                "பாரம்பரிய அறிவு",
                "பாரம்பரிய ஆயுர்வேத அறிவு",
                "பாரம்பரிய ஆயுர்வேத அறிவுக்கு",
                "parambariya arivu",
            ],
        },
        {
            "canonical_term": "Traditional Knowledge Exclusion",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.KANNADA,
            "native_term": "ಪಾರಂಪರಿಕ ಜ್ಞಾನ ಹೊರತುಪಡಿಸುವಿಕೆ",
            "transliteration": "Paramparika Jnana Horatupadisuveke",
            "jurisdiction": "INDIA",
            "source_reference": "Section 3(p), The Patents Act, 1970",
            "recognized_variants": [
                "ಪಾರಂಪರಿಕ ಜ್ಞಾನ ಪೇಟೆಂಟ್ ವಿನಾಯಿತಿ",
                "ಸೆಕ್ಷನ್ 3(p) ವಿನಾಯಿತಿ",
                "ಪಾರಂಪರಿಕ ಜ್ಞಾನ",
                "ಸಾಂಪ್ರದಾಯಿಕ ಜ್ಞಾನ",
                "ಸಾಂಪ್ರದಾಯಿಕ ಆಯುರ್ವೇದ ಜ್ಞಾನ",
                "ಸಾಂಪ್ರದಾಯಿಕ ಆಯುರ್ವೇದ ಜ್ಞಾನಕ್ಕೆ",
                "parampariya jnana",
            ],
        },
        {
            "canonical_term": "Traditional Knowledge Exclusion",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.MALAYALAM,
            "native_term": "പരമ്പരാഗത വിജ്ഞാന ഒഴിവാക്കൽ",
            "transliteration": "Paramparagatha Vijnana Ozhivakkal",
            "jurisdiction": "INDIA",
            "source_reference": "Section 3(p), The Patents Act, 1970",
            "recognized_variants": [
                "പരമ്പരാഗത അറിവ് പേറ്റന്റ് ഇളവ്",
                "സെക്ഷൻ 3(p) ഒഴിവാക്കൽ",
                "പരമ്പരാഗത അറിവ്",
                "പരമ്പരാഗത വിജ്ഞാനം",
                "പരമ്പരാഗത ആയുർവേദ അറിവ്",
                "പരമ്പരാഗത ആയുർവേദ അറിവിന്",
                "paramparagatha arivu",
            ],
        },
        {
            "canonical_term": "Controller General of Patents",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.ENGLISH,
            "native_term": "Controller General of Patents",
            "transliteration": "CGPDTM",
            "jurisdiction": "INDIA",
            "source_reference": "Section 73, The Patents Act, 1970",
            "recognized_variants": ["Controller General", "CGPDTM", "Controller General of Patents Designs and Trade Marks"],
        },
        {
            "canonical_term": "Controller General of Patents",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.HINDI,
            "native_term": "पेटेंट महानियंत्रक",
            "transliteration": "Patent Mahaniyantrak",
            "jurisdiction": "INDIA",
            "source_reference": "Section 73, The Patents Act, 1970",
            "recognized_variants": ["महानियंत्रक", "पेटेंट नियंत्रक"],
        },
        {
            "canonical_term": "Controller General of Patents",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.TELUGU,
            "native_term": "కంట్రోలర్ జనరల్",
            "transliteration": "Controller General",
            "jurisdiction": "INDIA",
            "source_reference": "Section 73, The Patents Act, 1970",
            "recognized_variants": ["పేటెంట్ కంట్రోలర్ జనరల్", "కంట్రోలర్ జనరల్"],
        },
        {
            "canonical_term": "Controller General of Patents",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.TAMIL,
            "native_term": "தலைமை கட்டுப்பாட்டாளர்",
            "transliteration": "Thalaimai Kattuppaattalar",
            "jurisdiction": "INDIA",
            "source_reference": "Section 73, The Patents Act, 1970",
            "recognized_variants": ["காப்புரிமை தலைமை கட்டுப்பாட்டாளர்", "தலைமை கட்டுப்பாட்டாளர்"],
        },
        {
            "canonical_term": "Controller General of Patents",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.KANNADA,
            "native_term": "ಕಂಟ್ರೋಲರ್ ಜನರಲ್",
            "transliteration": "Controller General",
            "jurisdiction": "INDIA",
            "source_reference": "Section 73, The Patents Act, 1970",
            "recognized_variants": ["ಪೇಟೆಂಟ್ ಕಂಟ್ರೋಲರ್ ಜನರಲ್", "ಕಂಟ್ರೋಲರ್ ಜನರಲ್", "ಕಂಟ್ರೋಲರ್"],
        },
        {
            "canonical_term": "Controller General of Patents",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.MALAYALAM,
            "native_term": "കൺട്രോളർ ജനറൽ",
            "transliteration": "Controller General",
            "jurisdiction": "INDIA",
            "source_reference": "Section 73, The Patents Act, 1970",
            "recognized_variants": ["പേറ്റന്റ് കൺട്രോളർ ജനറൽ", "കൺട്രോളർ ജനറൽ", "കൺട്രോളർ"],
        },
        {
            "canonical_term": "National Biodiversity Authority Prior Approval",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.ENGLISH,
            "native_term": "NBA Prior Approval",
            "transliteration": None,
            "jurisdiction": "INDIA",
            "source_reference": "Section 3(2), The Biological Diversity Act, 2002",
            "recognized_variants": [
                "foreign companies prior approval",
                "foreign entities prior approval",
                "non-indians prior approval",
                "accessing indian biological resources prior approval",
                "nba prior approval",
            ],
        },
        {
            "canonical_term": "National Biodiversity Authority Prior Approval",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.HINDI,
            "native_term": "राष्ट्रीय जैव विविधता प्राधिकरण पूर्व अनुमति",
            "transliteration": "Rashtriya Jaiv Vividhata Pradhikaran Purva Anumati",
            "jurisdiction": "INDIA",
            "source_reference": "Section 3(2), The Biological Diversity Act, 2002",
            "recognized_variants": ["विदेशी कंपनियों को पूर्व अनुमति", "विदेशी संस्थाओं को पूर्व अनुमति", "पूर्व अनुमति"],
        },
        {
            "canonical_term": "National Biodiversity Authority Prior Approval",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.TELUGU,
            "native_term": "జాతీయ జీవవైవిధ్య ప్రాధికార సంస్థ ముందస్తు అనుమతి",
            "transliteration": "Jathiya Jeevavaividhya Pradhikara Samstha Mundastu Anumathi",
            "jurisdiction": "INDIA",
            "source_reference": "Section 3(2), The Biological Diversity Act, 2002",
            "recognized_variants": ["విదేశీ సంస్థలు ముందస్తు అనుమతి", "విదేశీ సంస్థలు భారతీయ జీవ వనరులు", "ముందస్తు అనుమతి"],
        },
        {
            "canonical_term": "National Biodiversity Authority Prior Approval",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.TAMIL,
            "native_term": "தேசிய பல்லுயிர் ஆணையத்தின் முன் அனுமதி",
            "transliteration": "Thesiya Palluyir Aanaiyathin Mun Anumathi",
            "jurisdiction": "INDIA",
            "source_reference": "Section 3(2), The Biological Diversity Act, 2002",
            "recognized_variants": ["வெளிநாட்டு நிறுவனங்கள் முன் அனுமதி", "வெளிநாட்டு நிறுவனங்கள் உயிரியல் வளங்கள்", "முன் அனுமதி"],
        },
        {
            "canonical_term": "National Biodiversity Authority Prior Approval",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.KANNADA,
            "native_term": "ರಾಷ್ಟ್ರೀಯ ಜೈವಿಕ ವೈವಿಧ್ಯ ಪ್ರಾಧಿಕಾರದ ಪೂರ್ವಾನುಮತಿ",
            "transliteration": "Rashtriya Jaivika Vaividhya Pradhikarada Poorvanumathi",
            "jurisdiction": "INDIA",
            "source_reference": "Section 3(2), The Biological Diversity Act, 2002",
            "recognized_variants": ["ವಿದೇಶಿ ಸಂಸ್ಥೆಗಳು ಪೂರ್ವಾನುಮತಿ", "ವಿದೇಶಿ ಸಂಸ್ಥೆಗಳು ಜೈವಿಕ ಸಂಪನ್ಮೂಲಗಳು", "ಪೂರ್ವಾನುಮತಿ"],
        },
        {
            "canonical_term": "National Biodiversity Authority Prior Approval",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.MALAYALAM,
            "native_term": "ദേശീയ ജൈവവൈവിധ്യ അതോറിറ്റിയുടെ മുൻകൂർ അനുമതി",
            "transliteration": "Desheeya Jaivavaividhya Authorityyude Munkoor Anumathi",
            "jurisdiction": "INDIA",
            "source_reference": "Section 3(2), The Biological Diversity Act, 2002",
            "recognized_variants": ["വിദേശ സ്ഥാപനങ്ങൾ മുൻകൂർ അനുമതി", "വിദേശ സ്ഥാപനങ്ങൾ ജൈവവിഭവങ്ങൾ", "മുൻകൂർ അനുമതി"],
        },
        {
            "canonical_term": "Prior Informed Consent",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.ENGLISH,
            "native_term": "Prior Informed Consent",
            "transliteration": "PIC",
            "jurisdiction": "INTERNATIONAL",
            "source_reference": "Article 15(5), CBD; Article 6, Nagoya Protocol",
            "recognized_variants": ["PIC", "prior informed consent mechanism"],
        },
        {
            "canonical_term": "Prior Informed Consent",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.HINDI,
            "native_term": "पूर्व सूचित सहमति",
            "transliteration": "Poorva Soochit Sahamati",
            "jurisdiction": "INTERNATIONAL",
            "source_reference": "Article 15(5), CBD; Article 6, Nagoya Protocol",
            "recognized_variants": ["पूर्व सहमति", "पीआईसी"],
        },
        {
            "canonical_term": "Access and Benefit Sharing",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.ENGLISH,
            "native_term": "Access and Benefit Sharing",
            "transliteration": "ABS",
            "jurisdiction": "INDIA",
            "source_reference": "Section 21, Biological Diversity Act, 2002",
            "recognized_variants": ["ABS", "fair and equitable benefit sharing"],
        },
        {
            "canonical_term": "Access and Benefit Sharing",
            "category": GlossaryCategory.STATUTORY_TERMINOLOGY,
            "language": LanguageCode.HINDI,
            "native_term": "पहुंच और लाभ साझाकरण",
            "transliteration": "Pahunch aur Labh Sajhakaran",
            "jurisdiction": "INDIA",
            "source_reference": "Section 21, Biological Diversity Act, 2002",
            "recognized_variants": ["लाभ साझाकरण", "एबीएस"],
        },

        # =========================================================================
        # Category B: Legal References
        # =========================================================================
        {
            "canonical_term": "Section 3(p)",
            "category": GlossaryCategory.LEGAL_REFERENCES,
            "language": LanguageCode.ENGLISH,
            "native_term": "Section 3(p)",
            "transliteration": None,
            "jurisdiction": "INDIA",
            "source_reference": "The Patents Act, 1970",
            "recognized_variants": ["Sec 3(p)", "Sec. 3(p)", "Section 3p"],
        },
        {
            "canonical_term": "Section 3(p)",
            "category": GlossaryCategory.LEGAL_REFERENCES,
            "language": LanguageCode.HINDI,
            "native_term": "धारा 3(p)",
            "transliteration": "Dhara 3(p)",
            "jurisdiction": "INDIA",
            "source_reference": "The Patents Act, 1970",
            "recognized_variants": ["धारा 3(पी)", "धारा 3 प"],
        },
        {
            "canonical_term": "Section 3(p)",
            "category": GlossaryCategory.LEGAL_REFERENCES,
            "language": LanguageCode.TELUGU,
            "native_term": "సెక్షన్ 3(p)",
            "transliteration": "Section 3(p)",
            "jurisdiction": "INDIA",
            "source_reference": "The Patents Act, 1970",
            "recognized_variants": ["సెక్షన్ 3(పి)", "విభాగం 3(p)"],
        },
        {
            "canonical_term": "Section 3(p)",
            "category": GlossaryCategory.LEGAL_REFERENCES,
            "language": LanguageCode.TAMIL,
            "native_term": "பிரிவு 3(p)",
            "transliteration": "Pirivu 3(p)",
            "jurisdiction": "INDIA",
            "source_reference": "The Patents Act, 1970",
            "recognized_variants": ["பிரிவு 3(பி)", "பிரிவு 3 பி"],
        },
        {
            "canonical_term": "Section 3(p)",
            "category": GlossaryCategory.LEGAL_REFERENCES,
            "language": LanguageCode.KANNADA,
            "native_term": "ಕಲಂ 3(p)",
            "transliteration": "Kalam 3(p)",
            "jurisdiction": "INDIA",
            "source_reference": "The Patents Act, 1970",
            "recognized_variants": ["ಸೆಕ್ಷನ್ 3(p)", "ಕಲಂ 3(ಪಿ)"],
        },
        {
            "canonical_term": "Section 3(p)",
            "category": GlossaryCategory.LEGAL_REFERENCES,
            "language": LanguageCode.MALAYALAM,
            "native_term": "വകുപ്പ് 3(p)",
            "transliteration": "Vakuppu 3(p)",
            "jurisdiction": "INDIA",
            "source_reference": "The Patents Act, 1970",
            "recognized_variants": ["സെക്ഷൻ 3(p)", "വകുപ്പ് 3(പി)"],
        },
        {
            "canonical_term": "Rule 158B",
            "category": GlossaryCategory.LEGAL_REFERENCES,
            "language": LanguageCode.ENGLISH,
            "native_term": "Rule 158B",
            "transliteration": None,
            "jurisdiction": "INDIA",
            "source_reference": "Drugs and Cosmetics Rules, 1945",
            "recognized_variants": ["Rule 158-B", "Rule 158 B"],
        },
        {
            "canonical_term": "Rule 158B",
            "category": GlossaryCategory.LEGAL_REFERENCES,
            "language": LanguageCode.HINDI,
            "native_term": "नियम 158B",
            "transliteration": "Niyam 158B",
            "jurisdiction": "INDIA",
            "source_reference": "Drugs and Cosmetics Rules, 1945",
            "recognized_variants": ["नियम 158 बी", "नियम 158-B"],
        },

        # =========================================================================
        # Category C: Indian Acts and Rules
        # =========================================================================
        {
            "canonical_term": "The Patents Act, 1970",
            "category": GlossaryCategory.INDIAN_ACTS_RULES,
            "language": LanguageCode.ENGLISH,
            "native_term": "The Patents Act, 1970",
            "transliteration": None,
            "jurisdiction": "INDIA",
            "source_reference": "Act No. 39 of 1970",
            "recognized_variants": ["Patents Act", "Indian Patents Act", "Patents Act 1970"],
        },
        {
            "canonical_term": "The Patents Act, 1970",
            "category": GlossaryCategory.INDIAN_ACTS_RULES,
            "language": LanguageCode.HINDI,
            "native_term": "पेटेंट अधिनियम, 1970",
            "transliteration": "Patent Adhiniyam, 1970",
            "jurisdiction": "INDIA",
            "source_reference": "Act No. 39 of 1970",
            "recognized_variants": ["भारतीय पेटेंट अधिनियम", "पेटेंट कानून 1970"],
        },
        {
            "canonical_term": "The Biological Diversity Act, 2002",
            "category": GlossaryCategory.INDIAN_ACTS_RULES,
            "language": LanguageCode.ENGLISH,
            "native_term": "The Biological Diversity Act, 2002",
            "transliteration": None,
            "jurisdiction": "INDIA",
            "source_reference": "Act No. 18 of 2003",
            "recognized_variants": ["Biological Diversity Act", "BD Act", "BDA 2002"],
        },
        {
            "canonical_term": "The Biological Diversity Act, 2002",
            "category": GlossaryCategory.INDIAN_ACTS_RULES,
            "language": LanguageCode.HINDI,
            "native_term": "जैविक विविधता अधिनियम, 2002",
            "transliteration": "Jaivik Vividhata Adhiniyam, 2002",
            "jurisdiction": "INDIA",
            "source_reference": "Act No. 18 of 2003",
            "recognized_variants": ["जैविक विविधता अधिनियम", "जैव विविधता अधिनियम", "बीडीए 2002"],
        },
        {
            "canonical_term": "The Drugs and Cosmetics Act, 1940",
            "category": GlossaryCategory.INDIAN_ACTS_RULES,
            "language": LanguageCode.ENGLISH,
            "native_term": "The Drugs and Cosmetics Act, 1940",
            "transliteration": None,
            "jurisdiction": "INDIA",
            "source_reference": "Act No. 23 of 1940",
            "recognized_variants": ["DCA 1940", "Drugs Act", "Drugs and Cosmetics Act", "Drugs and Cosmetics Rules", "Drugs Rules"],
        },
        {
            "canonical_term": "The Drugs and Cosmetics Act, 1940",
            "category": GlossaryCategory.INDIAN_ACTS_RULES,
            "language": LanguageCode.HINDI,
            "native_term": "औषधि एवं प्रसाधन सामग्री अधिनियम, 1940",
            "transliteration": "Aushadhi evam Prasadhana Samagri Adhiniyam, 1940",
            "jurisdiction": "INDIA",
            "source_reference": "Act No. 23 of 1940",
            "recognized_variants": ["ड्रग्स एंड कॉस्मेटिक्स एक्ट", "दवा अधिनियम 1940"],
        },
        {
            "canonical_term": "The Drugs and Cosmetics Act, 1940",
            "category": GlossaryCategory.INDIAN_ACTS_RULES,
            "language": LanguageCode.TELUGU,
            "native_term": "డ్రగ్స్ అండ్ కాస్మెటిక్స్ చట్టం",
            "transliteration": "Drugs and Cosmetics Chattam",
            "jurisdiction": "INDIA",
            "source_reference": "Act No. 23 of 1940",
            "recognized_variants": [
                "డ్రగ్స్ అండ్ కాస్మెటిక్స్ చట్టంలోని",
                "డ్రగ్స్ అండ్ కాస్మెటిక్స్ చట్టం, 1940",
                "మందులు మరియు సౌందర్య సాధనాల చట్టం",
                "మందుల చట్టం 1940",
            ],
        },
        {
            "canonical_term": "The Drugs and Cosmetics Act, 1940",
            "category": GlossaryCategory.INDIAN_ACTS_RULES,
            "language": LanguageCode.TAMIL,
            "native_term": "மருந்துகள் மற்றும் அழகுசாதனப் பொருட்கள் சட்டம்",
            "transliteration": "Marunthukal matrum Azhagusathana Porutkal Sattam",
            "jurisdiction": "INDIA",
            "source_reference": "Act No. 23 of 1940",
            "recognized_variants": [
                "மருந்துகள் மற்றும் அழகுசாதனப் பொருட்கள் சட்டத்தின்",
                "மருந்துகள் சட்டம் 1940",
            ],
        },
        {
            "canonical_term": "The Drugs and Cosmetics Act, 1940",
            "category": GlossaryCategory.INDIAN_ACTS_RULES,
            "language": LanguageCode.KANNADA,
            "native_term": "ಔಷಧಿಗಳು ಮತ್ತು ಸೌಂದರ್ಯವರ್ಧಕಗಳ ಕಾಯ್ದೆ",
            "transliteration": "Aushadhigalu mattu Saundaryavardhakagala Kayde",
            "jurisdiction": "INDIA",
            "source_reference": "Act No. 23 of 1940",
            "recognized_variants": [
                "ಔಷಧಿಗಳು ಮತ್ತು ಸೌಂದರ್ಯವರ್ಧಕಗಳ ಕಾಯ್ದೆಯ",
                "ಔಷಧ ಕಾಯ್ದೆ 1940",
                "ಔಷಧಿಗಳ ಕಾಯ್ದೆ",
            ],
        },
        {
            "canonical_term": "The Drugs and Cosmetics Act, 1940",
            "category": GlossaryCategory.INDIAN_ACTS_RULES,
            "language": LanguageCode.MALAYALAM,
            "native_term": "ഡ്രഗ്സ് ആൻഡ് കോസ്മെറ്റിക്സ് ആക്ട്",
            "transliteration": "Drugs and Cosmetics Act",
            "jurisdiction": "INDIA",
            "source_reference": "Act No. 23 of 1940",
            "recognized_variants": [
                "മരുന്നുകളും സൗന്ദര്യവർദ്ധക വസ്തുക്കളും നിയമം",
                "ഡ്രഗ്സ് ആക്ട് 1940",
            ],
        },

        # =========================================================================
        # Category D: International Treaties
        # =========================================================================
        {
            "canonical_term": "WTO TRIPS Agreement",
            "category": GlossaryCategory.INTERNATIONAL_TREATIES,
            "language": LanguageCode.ENGLISH,
            "native_term": "WTO TRIPS Agreement",
            "transliteration": "TRIPS",
            "jurisdiction": "INTERNATIONAL",
            "source_reference": "Marrakesh Agreement Annex 1C, 1994",
            "recognized_variants": ["TRIPS", "TRIPS Agreement", "Trade-Related Aspects of IPR"],
        },
        {
            "canonical_term": "Convention on Biological Diversity",
            "category": GlossaryCategory.INTERNATIONAL_TREATIES,
            "language": LanguageCode.ENGLISH,
            "native_term": "Convention on Biological Diversity",
            "transliteration": "CBD",
            "jurisdiction": "INTERNATIONAL",
            "source_reference": "1760 UNTS 79, 1992",
            "recognized_variants": ["CBD", "Biodiversity Convention"],
        },
        {
            "canonical_term": "Nagoya Protocol on ABS",
            "category": GlossaryCategory.INTERNATIONAL_TREATIES,
            "language": LanguageCode.ENGLISH,
            "native_term": "Nagoya Protocol on ABS",
            "transliteration": "Nagoya Protocol",
            "jurisdiction": "INTERNATIONAL",
            "source_reference": "UN Doc UNEP/CBD/COP/DEC/X/1, 2010",
            "recognized_variants": ["Nagoya Protocol", "Nagoya ABS Protocol"],
        },

        # =========================================================================
        # Category E: Ayurveda Terminology
        # =========================================================================
        {
            "canonical_term": "Ayurveda Aahar",
            "category": GlossaryCategory.AYURVEDA_TERMINOLOGY,
            "language": LanguageCode.ENGLISH,
            "native_term": "Ayurveda Aahar",
            "transliteration": "Ayurveda Aahara",
            "jurisdiction": "INDIA",
            "source_reference": "Page 1, Ayurvedic Aahar Products (PIB Delhi Press Release)",
            "recognized_variants": ["Ayurvedic food", "Ayush Aahar", "Ayurveda Aahara", "Ayurveda Aahar regulations", "Ayurvedic proprietary medicine Ayurveda Aahar"],
        },
        {
            "canonical_term": "Ayurveda Aahar",
            "category": GlossaryCategory.AYURVEDA_TERMINOLOGY,
            "language": LanguageCode.HINDI,
            "native_term": "आयुर्वेद आहार",
            "transliteration": "Ayurveda Aahar",
            "jurisdiction": "INDIA",
            "source_reference": "Page 1, Ayurvedic Aahar Products (PIB Delhi Press Release)",
            "recognized_variants": ["आयुर्वेदिक आहार", "आयुष आहार", "आयुर्वेदिक दवा आयुर्वेद आहार", "आयुर्वेद आहार नियम"],
        },
        {
            "canonical_term": "Ayurveda Aahar",
            "category": GlossaryCategory.AYURVEDA_TERMINOLOGY,
            "language": LanguageCode.TELUGU,
            "native_term": "ఆయుర్వేద ఆహార",
            "transliteration": "Ayurveda Aahara",
            "jurisdiction": "INDIA",
            "source_reference": "Page 1, Ayurvedic Aahar Products (PIB Delhi Press Release)",
            "recognized_variants": ["ఆయుర్వేద ఆహారం", "ఆయుర్వేద ఔషధాలు ఆయుర్వేద ఆహారం"],
        },
        {
            "canonical_term": "Ayurveda Aahar",
            "category": GlossaryCategory.AYURVEDA_TERMINOLOGY,
            "language": LanguageCode.TAMIL,
            "native_term": "ஆயுர்வேத ஆகாரம்",
            "transliteration": "Ayurveda Aahaaram",
            "jurisdiction": "INDIA",
            "source_reference": "Page 1, Ayurvedic Aahar Products (PIB Delhi Press Release)",
            "recognized_variants": ["ஆயுர்வேத உணவு", "ஆயுர்வேத மருந்துகள் ஆயுர்வேத ஆகாரம்"],
        },
        {
            "canonical_term": "Ayurveda Aahar",
            "category": GlossaryCategory.AYURVEDA_TERMINOLOGY,
            "language": LanguageCode.KANNADA,
            "native_term": "ಆಯುರ್ವೇದ ಆಹಾರ",
            "transliteration": "Ayurveda Aahara",
            "jurisdiction": "INDIA",
            "source_reference": "Page 1, Ayurvedic Aahar Products (PIB Delhi Press Release)",
            "recognized_variants": ["ಆಯುರ್ವೇದ ಆಹಾರ ನಿಯಮಗಳು", "ಆಯುರ್ವೇದ ಔಷಧಗಳು ಆಯುರ್ವೇದ ಆಹಾರ"],
        },
        {
            "canonical_term": "Ayurveda Aahar",
            "category": GlossaryCategory.AYURVEDA_TERMINOLOGY,
            "language": LanguageCode.MALAYALAM,
            "native_term": "ആയുർവേദ ആഹാരം",
            "transliteration": "Ayurveda Aahaaram",
            "jurisdiction": "INDIA",
            "source_reference": "Page 1, Ayurvedic Aahar Products (PIB Delhi Press Release)",
            "recognized_variants": [
                "ആയുർവേദ ആഹാരമായി",
                "ആയുർവേദ ആഹാര",
                "ആയുർവേദ ആഹാര ചട്ടങ്ങൾ",
                "ആയുർവേദ മരുന്നുകൾ ആയുർവേദ ആഹാരം",
                "ആയുർവേദ ആഹാരം",
                "ആഹാരമായി",
            ],
        },
        {
            "canonical_term": "Shodhana",
            "category": GlossaryCategory.AYURVEDA_TERMINOLOGY,
            "language": LanguageCode.ENGLISH,
            "native_term": "Shodhana",
            "transliteration": "Śodhana",
            "jurisdiction": "INDIA",
            "source_reference": "Ayurvedic Pharmacopoeia of India (API)",
            "recognized_variants": ["Sodhana", "classical purification process"],
        },
        {
            "canonical_term": "Shodhana",
            "category": GlossaryCategory.AYURVEDA_TERMINOLOGY,
            "language": LanguageCode.HINDI,
            "native_term": "शोधन",
            "transliteration": "Shodhana",
            "jurisdiction": "INDIA",
            "source_reference": "API",
            "recognized_variants": ["शुद्धिकरण", "आयुर्वेदिक शोधन"],
        },

        # =========================================================================
        # Category F: Classical Formulations
        # =========================================================================
        {
            "canonical_term": "Chyawanprash",
            "category": GlossaryCategory.CLASSICAL_FORMULATIONS,
            "language": LanguageCode.ENGLISH,
            "native_term": "Chyawanprash",
            "transliteration": "Cyavanaprāśa",
            "jurisdiction": "INDIA",
            "source_reference": "Charaka Samhita, Chikitsasthana 1:1; AFI Part-I",
            "recognized_variants": ["Chyawanprasha", "Chyavanaprash", "Chyavanprash"],
        },
        {
            "canonical_term": "Triphala Churna",
            "category": GlossaryCategory.CLASSICAL_FORMULATIONS,
            "language": LanguageCode.ENGLISH,
            "native_term": "Triphala Churna",
            "transliteration": "Triphalā Cūrṇa",
            "jurisdiction": "INDIA",
            "source_reference": "Sharngadhara Samhita; AFI Part-I",
            "recognized_variants": ["Triphala", "Trifala", "Triphala powder"],
        },

        # =========================================================================
        # Category G & H: Botanical Common & Scientific Names
        # =========================================================================
        {
            "canonical_term": "Ashwagandha",
            "category": GlossaryCategory.BOTANICAL_COMMON_NAMES,
            "language": LanguageCode.ENGLISH,
            "native_term": "Ashwagandha",
            "transliteration": "Aśvagandhā",
            "scientific_name": "Withania somnifera",
            "jurisdiction": "INDIA",
            "source_reference": "PCIM&H API Part-I Vol. I",
            "recognized_variants": ["Asgandh", "Indian Ginseng", "Winter Cherry"],
        },
        {
            "canonical_term": "Ashwagandha",
            "category": GlossaryCategory.BOTANICAL_COMMON_NAMES,
            "language": LanguageCode.HINDI,
            "native_term": "अश्वगंधा",
            "transliteration": "Ashwagandha",
            "scientific_name": "Withania somnifera",
            "jurisdiction": "INDIA",
            "source_reference": "API Part-I Vol. I",
            "recognized_variants": ["असगंध", "अश्वगन्ध"],
        },
        {
            "canonical_term": "Ashwagandha",
            "category": GlossaryCategory.BOTANICAL_COMMON_NAMES,
            "language": LanguageCode.TELUGU,
            "native_term": "అశ్వగంధ",
            "transliteration": "Ashwagandha",
            "scientific_name": "Withania somnifera",
            "jurisdiction": "INDIA",
            "source_reference": "API Part-I Vol. I",
            "recognized_variants": ["పెన్నేరు", "దోమడొలుపు"],
        },
        {
            "canonical_term": "Ashwagandha",
            "category": GlossaryCategory.BOTANICAL_COMMON_NAMES,
            "language": LanguageCode.TAMIL,
            "native_term": "அஸ்வகந்தா",
            "transliteration": "Ashwagandha",
            "scientific_name": "Withania somnifera",
            "jurisdiction": "INDIA",
            "source_reference": "API Part-I Vol. I",
            "recognized_variants": ["அமுக்கரா", "அமுக்கிரா"],
        },
        {
            "canonical_term": "Ashwagandha",
            "category": GlossaryCategory.BOTANICAL_COMMON_NAMES,
            "language": LanguageCode.KANNADA,
            "native_term": "ಅಶ್ವಗಂಧ",
            "transliteration": "Ashwagandha",
            "scientific_name": "Withania somnifera",
            "jurisdiction": "INDIA",
            "source_reference": "API Part-I Vol. I",
            "recognized_variants": ["ಅಸಗದ್ದಿ", "ಹಿರೇಮದ್ದಿನ ಗಿಡ"],
        },
        {
            "canonical_term": "Ashwagandha",
            "category": GlossaryCategory.BOTANICAL_COMMON_NAMES,
            "language": LanguageCode.MALAYALAM,
            "native_term": "അശ്വഗന്ധ",
            "transliteration": "Ashwagandha",
            "scientific_name": "Withania somnifera",
            "jurisdiction": "INDIA",
            "source_reference": "API Part-I Vol. I",
            "recognized_variants": ["അമുക്കുരം", "അമുക്കിരം"],
        },
        {
            "canonical_term": "Withania somnifera",
            "category": GlossaryCategory.BOTANICAL_SCIENTIFIC_NAMES,
            "language": LanguageCode.ENGLISH,
            "native_term": "Withania somnifera",
            "transliteration": None,
            "scientific_name": "Withania somnifera",
            "jurisdiction": "INDIA",
            "source_reference": "BSI Flora of India Checklist",
            "recognized_variants": ["Withania somnifera (L.) Dunal"],
        },

        # =========================================================================
        # Category I: Sanskrit and IAST Terminology
        # =========================================================================
        {
            "canonical_term": "Aśvagandhā",
            "category": GlossaryCategory.SANSKRIT_IAST_TERMINOLOGY,
            "language": LanguageCode.ENGLISH,
            "native_term": "Aśvagandhā",
            "transliteration": "Aśvagandhā",
            "scientific_name": "Withania somnifera",
            "jurisdiction": "INDIA",
            "source_reference": "PCIM&H API Monograph",
            "recognized_variants": ["Asvagandha", "Ashwagandha (IAST)"],
        },
        {
            "canonical_term": "Haridrā",
            "category": GlossaryCategory.SANSKRIT_IAST_TERMINOLOGY,
            "language": LanguageCode.ENGLISH,
            "native_term": "Haridrā",
            "transliteration": "Haridrā",
            "scientific_name": "Curcuma longa",
            "jurisdiction": "INDIA",
            "source_reference": "PCIM&H API Monograph",
            "recognized_variants": ["Haridra", "Curcuma longa (IAST)"],
        },

        # =========================================================================
        # Category J: Common Transliterations and Spelling Variants
        # =========================================================================
        {
            "canonical_term": "Ashwagandha",
            "category": GlossaryCategory.TRANSLITERATIONS_VARIANTS,
            "language": LanguageCode.ENGLISH,
            "native_term": "Asgandh",
            "transliteration": "Asgandh",
            "scientific_name": "Withania somnifera",
            "jurisdiction": "INDIA",
            "source_reference": "Unani & Ayurvedic vernacular trade name",
            "recognized_variants": ["Asgand", "Ashgandha", "Ashwaganda"],
        },
        {
            "canonical_term": "Giloy",
            "category": GlossaryCategory.TRANSLITERATIONS_VARIANTS,
            "language": LanguageCode.ENGLISH,
            "native_term": "Giloe",
            "transliteration": "Giloy",
            "scientific_name": "Tinospora cordifolia",
            "jurisdiction": "INDIA",
            "source_reference": "API Part-I under Guduchi",
            "recognized_variants": ["Gilo", "Guduchi", "Amrita"],
        },
    ]

    def __init__(self) -> None:
        self._term_index: Dict[Tuple[str, str], Dict[str, Any]] = {}
        self._canonical_index: Dict[str, List[Dict[str, Any]]] = {}
        self._build_indexes()

    def _build_indexes(self) -> None:
        """Construct normalized fast-lookup indices."""
        for entry in self._ENTRIES:
            lang_code = entry["language"].value
            canon = entry["canonical_term"]
            self._canonical_index.setdefault(canon.lower(), []).append(entry)

            # Index primary native term
            norm_native = entry["native_term"].strip().lower()
            self._term_index[(lang_code, norm_native)] = entry
            self._term_index[("any", norm_native)] = entry

            # Index recognized variants
            for var in entry.get("recognized_variants", []):
                norm_var = var.strip().lower()
                self._term_index[(lang_code, norm_var)] = entry
                self._term_index[("any", norm_var)] = entry

    def find_protected_terms(
        self,
        query: str,
        language: Optional[LanguageCode] = None,
    ) -> List[ProtectedTermMatch]:
        """Find protected terms appearing in query text across target language.

        Args:
            query: Input user query text.
            language: Optional language scope; if omitted or UNKNOWN, tests against all language terms.

        Returns:
            List of unique ProtectedTermMatch objects.
        """
        if not query:
            return []

        lower_query = query.lower()
        matched: List[ProtectedTermMatch] = []
        seen_keys: Set[Tuple[str, str]] = set()

        # Target language code
        lang_key = language.value if language and language != LanguageCode.UNKNOWN else "any"

        # Search term index
        for (idx_lang, term), entry in self._term_index.items():
            if lang_key != "any" and idx_lang != lang_key and idx_lang != "any":
                continue

            # Word boundary matching or substring search for Indic terms
            if term in lower_query:
                dedup_key = (entry["canonical_term"], entry["category"].value)
                if dedup_key not in seen_keys:
                    seen_keys.add(dedup_key)
                    matched.append(
                        ProtectedTermMatch(
                            surface_term=term,
                            canonical_term=entry["canonical_term"],
                            category=entry["category"],
                            language=entry["language"],
                            jurisdiction=entry.get("jurisdiction"),
                            source_reference=entry.get("source_reference"),
                        )
                    )

        return matched

    def get_canonical_term(self, surface_term: str) -> Optional[str]:
        """Retrieve canonical term for a given surface variant."""
        norm = surface_term.strip().lower()
        entry = self._term_index.get(("any", norm))
        return entry["canonical_term"] if entry else None

    def get_entries_by_category(self, category: GlossaryCategory) -> List[Dict[str, Any]]:
        """Retrieve all entries under a specific glossary category."""
        return [e for e in self._ENTRIES if e["category"] == category]
