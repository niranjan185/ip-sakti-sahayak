"""Multilingual Legal Claim Extraction and Canonical Concept Normalization Service.

Phase 7 — Task 7.3: Extracts discrete propositional legal assertions from multilingual text
across 6 languages (en, hi, te, ta, kn, ml), normalizes cross-lingual legal expressions
into canonical concepts, and preserves exact surface statements with citation provenance.

Adheres strictly to ADR-009, ADR-011, and ADR-015.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.schemas.multilingual import (
    LanguageCode,
    MultilingualClaim,
    MultilingualClaimVerificationStatus,
)
from backend.app.services.multilingual.glossary import ProtectedLegalGlossaryService
from backend.app.services.multilingual.language_detector import LanguageDetectionService
from backend.app.services.multilingual.legal_reference_extractor import LegalReferenceExtractor
from backend.app.services.multilingual.normalizer import QueryNormalizationService

logger = logging.getLogger(__name__)


class MultilingualClaimExtractor:
    """Decomposes multilingual legal text into structured, normalized claims."""

    # Indic & Latin sentence splitters: Handles full stops, Devanagari Danda (।), double danda (॥), newlines, and list bullets
    SENTENCE_SPLIT_REGEX = re.compile(
        r"(?:[\.\!\?।॥]\s+|\n+|(?:^|\n)\s*[\d\-\*•]+\.?\s+)"
    )

    CITATION_TAG_REGEX = re.compile(r"\[Ref:\s*[^\]]+\]", re.IGNORECASE)
    RENDERED_REF_REGEX = re.compile(r"\[[^\]]+—[^\]]+\]", re.IGNORECASE)

    # Core canonical legal concept definitions mapped across 6 languages
    # Key: concept_id -> {canonical_ref, instrument, keywords per language}
    CANONICAL_CONCEPT_DEFINITIONS: Dict[str, Dict[str, Any]] = {
        "traditional_knowledge_patent_exclusion": {
            "canonical_reference": "Section 3(p)",
            "legal_instrument": "The Patents Act, 1970",
            "jurisdiction": JurisdictionMode.INDIA,
            "patterns": {
                LanguageCode.ENGLISH: [
                    r"\btraditional\s+knowledge\b",
                    r"\bsection\s*3\s*\(\s*p\s*\)",
                    r"\bnot\s+an\s+invention\b",
                    r"\bnot\s+patentable\b",
                    r"\bpatents?\s+act\b",
                ],
                LanguageCode.HINDI: [
                    r"पारंपरिक\s*ज्ञान",
                    r"धारा\s*3\s*\(\s*p\s*\)",
                    r"पेटेंट\s*योग्यता\s*अपवर्जन",
                    r"पेटेंट\s*नहीं",
                    r"अविष्कार\s*नहीं",
                ],
                LanguageCode.TELUGU: [
                    r"సాంప్రదాయ\s*పరిజ్ఞానం",
                    r"సాంప్రదాయక\s*జ్ఞానం",
                    r"సెక్షన్\s*3\s*\(\s*p\s*\)",
                    r"పేటెంట్\s*చేయబడదు",
                    r"పేటెంట్\s*రాదు",
                ],
                LanguageCode.TAMIL: [
                    r"பாரம்பரிய\s*அறிவு",
                    r"பிரிவு\s*3\s*\(\s*p\s*\)",
                    r"காப்புரிமை\s*பெற\s*முடியாது",
                    r"காப்புரிமை\s*விலக்கு",
                ],
                LanguageCode.KANNADA: [
                    r"ಸಾಂಪ್ರದಾಯಿಕ\s*ಜ್ಞಾನ",
                    r"ವಿಭಾಗ\s*3\s*\(\s*p\s*\)",
                    r"ಪೇಟೆಂಟ್\s*ನೀಡಲಾಗುವುದಿಲ್ಲ",
                    r"ಪೇಟೆಂಟ್\s*ಅರ್ಹವಲ್ಲ",
                ],
                LanguageCode.MALAYALAM: [
                    r"പരമ്പരാഗത\s*അറിവ്",
                    r"വകുപ്പ്\s*3\s*\(\s*p\s*\)",
                    r"പേറ്റന്റ്\s*അനുവദിക്കില്ല",
                    r"പേറ്റന്റ്\s*ലഭിക്കില്ല",
                ],
            },
        },
        "classical_formulary_first_schedule": {
            "canonical_reference": "First Schedule",
            "legal_instrument": "The Drugs and Cosmetics Act, 1940",
            "jurisdiction": JurisdictionMode.INDIA,
            "patterns": {
                LanguageCode.ENGLISH: [
                    r"\bfirst\s+schedule\b",
                    r"\bclassical\s+books?\b",
                    r"\bayurvedic\s+samhitas?\b",
                    r"\bcharaka\b",
                    r"\bsushruta\b",
                    r"\brule\s*158b\b",
                ],
                LanguageCode.HINDI: [
                    r"प्रथम\s*अनुसूची",
                    r"शास्त्रीय\s*संहिता",
                    r"चरक",
                    r"सुश्रुत",
                    r"आयुर्वेदिक\s*ग्रंथ",
                ],
                LanguageCode.TELUGU: [
                    r"మొదటి\s*షెడ్యూల్",
                    r"శాస్త్రీయ\s*గ్రంథాలు",
                    r"చరక",
                    r"సుశ్రుత",
                    r"ఆయుర్వేద\s*సంహితలు",
                ],
                LanguageCode.TAMIL: [
                    r"முதல்\s*அட்டவணை",
                    r"பாரம்பரிய\s*நூல்கள்",
                    r"சரகர்",
                    r"சுஸ்ருதர்",
                    r"ஆயுர்வேத\s*நூல்கள்",
                ],
                LanguageCode.KANNADA: [
                    r"ಮೊದಲ\s*ಅನುಸೂಚಿ",
                    r"ಶಾಸ್ತ್ರೀಯ\s*ಗ್ರಂಥಗಳು",
                    r"ಚರಕ",
                    r"ಸುಶ್ರುತ",
                    r"ಆಯುರ್ವೇದ\s*ಸಂಹಿತೆಗಳು",
                ],
                LanguageCode.MALAYALAM: [
                    r"ഒന്നാം\s*പട്ടിക",
                    r"ക്ലാസിക്കൽ\s*ഗ്രന്ഥങ്ങൾ",
                    r"ചരകൻ",
                    r"സുശ്രുതൻ",
                    r"ആയുർവേദ\s*ഗ്രന്ഥങ്ങൾ",
                ],
            },
        },
        "biodiversity_foreign_access_prior_approval": {
            "canonical_reference": "Section 3(2)",
            "legal_instrument": "The Biological Diversity Act, 2002",
            "jurisdiction": JurisdictionMode.INDIA,
            "patterns": {
                LanguageCode.ENGLISH: [
                    r"\bsection\s*3\s*\(\s*2\s*\)",
                    r"\bbiodiversity\s+act\b",
                    r"\bnational\s+biodiversity\s+authority\b",
                    r"\bprior\s+approval\b",
                    r"\bnon-indian\b",
                    r"\bforeign\s+entity\b",
                ],
                LanguageCode.HINDI: [
                    r"जैविक\s*विविधता\s*अधिनियम",
                    r"धारा\s*3\s*\(\s*2\s*\)",
                    r"राष्ट्रीय\s*जैव\s*विविधता\s*प्राधिकरण",
                    r"पूर्व\s*अनुमति",
                    r"विदेशी\s*संस्था",
                ],
                LanguageCode.TELUGU: [
                    r"జీవవైవిధ్య\s*చట్టం",
                    r"సెక్షన్\s*3\s*\(\s*2\s*\)",
                    r"జాతీయ\s*జీవవైవిధ్య\s*ప్రాధికార\s*సంస్థ",
                    r"ముందస్తు\s*అనుమతి",
                    r"విదేశీ\s*సంస్థ",
                ],
                LanguageCode.TAMIL: [
                    r"உயிரியல்\s*பன்முகத்தன்மை\s*சட்டம்",
                    r"பிரிவு\s*3\s*\(\s*2\s*\)",
                    r"தேசிய\s*உயிரியல்\s*பன்முகத்தன்மை\s*ஆணையம்",
                    r"முன்\s*அனுமதி",
                    r"வெளிநாட்டு\s*நிறுவனம்",
                ],
                LanguageCode.KANNADA: [
                    r"ಜೈವಿಕ\s*ವೈವಿಧ್ಯತೆ\s*ಕಾಯ್ದೆ",
                    r"ವಿಭಾಗ\s*3\s*\(\s*2\s*\)",
                    r"ರಾಷ್ಟ್ರೀಯ\s*ಜೈವಿಕ\s*ವೈವಿಧ್ಯ\s*ಪ್ರಾಧಿಕಾರ",
                    r"ಪೂರ್ವಾನುಮತಿ",
                    r"ವಿದೇಶಿ\s*ಸಂಸ್ಥೆ",
                ],
                LanguageCode.MALAYALAM: [
                    r"ജൈവവൈവിധ്യ\s*നിയമം",
                    r"വകുപ്പ്\s*3\s*\(\s*2\s*\)",
                    r"ദേശീയ\s*ജൈവവൈവിധ്യ\s*അതോറിറ്റി",
                    r"മുൻകൂർ\s*അനുമതി",
                    r"വിദേശ\s*സ്ഥാപനം",
                ],
            },
        },
        "fair_equitable_benefit_sharing": {
            "canonical_reference": "Section 21",
            "legal_instrument": "The Biological Diversity Act, 2002",
            "jurisdiction": JurisdictionMode.INDIA,
            "patterns": {
                LanguageCode.ENGLISH: [
                    r"\bbenefit\s+sharing\b",
                    r"\babs\b",
                    r"\bsection\s*21\b",
                    r"\bfair\s+and\s+equitable\b",
                ],
                LanguageCode.HINDI: [
                    r"लाभ\s*साझाकरण",
                    r"उचित\s*और\s*न्यायसंगत",
                    r"धारा\s*21",
                ],
                LanguageCode.TELUGU: [
                    r"ప్రయోజనాల\s*భాగస్వామ్యం",
                    r"సెక్షన్\s*21",
                    r"సమాన\s*వాటా",
                ],
                LanguageCode.TAMIL: [
                    r"பயன்\s*பகிர்வு",
                    r"பிரிவு\s*21",
                    r"செக்ஷன்\s*21",
                    r"நியாயமான\s*பகிர்வு",
                ],
                LanguageCode.KANNADA: [
                    r"ಪ್ರಯೋಜನ\s*ಹಂಚಿಕೆ",
                    r"ವಿಭಾಗ\s*21",
                    r"ಸೆಕ್ಷನ್\s*21",
                ],
                LanguageCode.MALAYALAM: [
                    r"നേട്ട\s*പങ്കുവെക്കൽ",
                    r"വകുപ്പ്\s*21",
                    r"സെക്ഷൻ\s*21",
                ],
            },
        },
        "controller_general_institutional_powers": {
            "canonical_reference": "Section 73",
            "legal_instrument": "The Patents Act, 1970",
            "jurisdiction": JurisdictionMode.INDIA,
            "patterns": {
                LanguageCode.ENGLISH: [
                    r"\bcontroller\s+general\b",
                    r"\bsection\s*73\b",
                    r"\bpatent\s+office\b",
                    r"\bofficers?\s+and\s+employees\b",
                ],
                LanguageCode.HINDI: [
                    r"महानियंत्रक",
                    r"धारा\s*73",
                    r"पेटेंट\s*कार्यालय",
                ],
                LanguageCode.TELUGU: [
                    r"కంట్రోలర్\s*జనరల్",
                    r"సెక్షన్\s*73",
                    r"పేటెంట్\s*కార్యాలయం",
                ],
                LanguageCode.TAMIL: [
                    r"தலைமை\s*கட்டுப்பாட்டாளர்",
                    r"பிரிவு\s*73",
                    r"காப்புரிமை\s*அலுவலகம்",
                ],
                LanguageCode.KANNADA: [
                    r"ಕಂಟ್ರೋಲರ್\s*ಜನರಲ್",
                    r"ವಿಭಾಗ\s*73",
                    r"ಪೇಟೆಂಟ್\s*ಕಚೇರಿ",
                ],
                LanguageCode.MALAYALAM: [
                    r"കൺട്രോളർ\s*ജനറൽ",
                    r"വകുപ്പ്\s*73",
                    r"പേറ്റന്റ്\s*ഓഫീസ്",
                ],
            },
        },
        "ayurveda_aahar_regulatory_exclusion": {
            "canonical_reference": "Ayurveda Aahara Regulations, 2022",
            "legal_instrument": "Food Safety and Standards (Ayurveda Aahara) Regulations, 2022",
            "jurisdiction": JurisdictionMode.INDIA,
            "patterns": {
                LanguageCode.ENGLISH: [
                    r"\bayurved(?:a|ic)\s+aahar[a]?\b",
                    r"\bfssai\b",
                    r"\bnot\s+a\s+drug\b",
                    r"\bdrugs\s+excluded\b",
                    r"\bproprietary\s+medicines?\s+excluded\b",
                ],
                LanguageCode.HINDI: [
                    r"\bayurved(?:a|ic)\s+aahar[a]?\b",
                    r"आयुर्वेद(?:िक)?\s*आहार",
                    r"खाद्य\s*सुरक्षा",
                    r"औषधि\s*नहीं",
                ],
                LanguageCode.TELUGU: [
                    r"\bayurved(?:a|ic)\s+aahar[a]?\b",
                    r"ఆయుర్వేద\s*ఆహార",
                    r"ఆహార\s*భద్రత",
                    r"ఔషధం\s*కాదు",
                ],
                LanguageCode.TAMIL: [
                    r"\bayurved(?:a|ic)\s+aahar[a]?\b",
                    r"ஆயுர்வேத\s*ஆ[கா]ஹார",
                    r"மருந்து\s*அல்ல",
                ],
                LanguageCode.KANNADA: [
                    r"\bayurved(?:a|ic)\s+aahar[a]?\b",
                    r"ಆಯುರ್ವೇದ\s*ಆಹಾರ",
                    r"ಔಷಧವಲ್ಲ",
                ],
                LanguageCode.MALAYALAM: [
                    r"\bayurved(?:a|ic)\s+aahar[a]?\b",
                    r"ആയുർവേദ\s*ആഹാര",
                    r"മരുന്നല്ല",
                ],
            },
        },
        "trips_patentability_standards": {
            "canonical_reference": "Article 27",
            "legal_instrument": "TRIPS Agreement, 1994",
            "jurisdiction": JurisdictionMode.INTERNATIONAL,
            "patterns": {
                LanguageCode.ENGLISH: [
                    r"\btrips\b",
                    r"\barticle\s*27\b",
                    r"\bpatentable\s+subject\s+matter\b",
                    r"\bwto\b",
                ],
                LanguageCode.HINDI: [
                    r"ट्रिप्स",
                    r"अनुच्छेद\s*27",
                    r"विश्व\s*व्यापार\s*संगठन",
                ],
                LanguageCode.TELUGU: [
                    r"ట్రిప్స్",
                    r"ఆర్టికల్\s*27",
                ],
                LanguageCode.TAMIL: [
                    r"டிரிப்ஸ்",
                    r"பிரிவு\s*27",
                ],
                LanguageCode.KANNADA: [
                    r"ಟ್ರಿಪ್ಸ್",
                    r"ವಿಧಿ\s*27",
                ],
                LanguageCode.MALAYALAM: [
                    r"ട്രിപ്സ്",
                    r"അനുച്ഛേദം\s*27",
                ],
            },
        },
        "cbd_sovereign_rights_abs": {
            "canonical_reference": "Article 15",
            "legal_instrument": "Convention on Biological Diversity (CBD), 1992",
            "jurisdiction": JurisdictionMode.INTERNATIONAL,
            "patterns": {
                LanguageCode.ENGLISH: [
                    r"\bcbd\b",
                    r"\bnagoya\s+protocol\b",
                    r"\barticle\s*15\b",
                    r"\bsovereign\s+rights\b",
                    r"\bprior\s+informed\s+consent\b",
                    r"\bpic\b",
                ],
                LanguageCode.HINDI: [
                    r"जैव\s*विविधता\s*सम्मेलन",
                    r"नागोया\s*प्रोटोकॉल",
                    r"अनुच्छेद\s*15",
                    r"संप्रभु\s*अधिकार",
                ],
                LanguageCode.TELUGU: [
                    r"సిబిడి",
                    r"నగోయా\s*ప్రోటోకాల్",
                    r"ఆర్టికల్\s*15",
                    r"సార్వభౌమ\s*హక్కులు",
                ],
                LanguageCode.TAMIL: [
                    r"சிபிடி",
                    r"நகோயா\s*நெறிமுறை",
                    r"பிரிவு\s*15",
                ],
                LanguageCode.KANNADA: [
                    r"ಸಿಬಿಡಿ",
                    r"ನಗೋಯಾ\s*ಪ್ರೋಟೋಕಾಲ್",
                    r"ವಿಧಿ\s*15",
                ],
                LanguageCode.MALAYALAM: [
                    r"സിബിഡി",
                    r"നഗോയ\s*പ്രോട്ടോക്കോൾ",
                    r"അനുച്ഛേദം\s*15",
                ],
            },
        },
        "botanical_multispecies_ambiguity": {
            "canonical_reference": "ADR-011",
            "legal_instrument": "Ayurvedic Pharmacopoeia of India",
            "jurisdiction": JurisdictionMode.INDIA,
            "patterns": {
                LanguageCode.ENGLISH: [
                    r"\bbrahmi\b",
                    r"\bshankhapushpi\b",
                    r"\bbacopa\s+monnieri\b",
                    r"\bcentella\s+asiatica\b",
                    r"\bconvolvulus\s+pluricaulis\b",
                    r"\bmulti-species\b",
                ],
                LanguageCode.HINDI: [
                    r"ब्राह्मी",
                    r"शंखपुष्पी",
                    r"बहु-प्रजाति",
                ],
                LanguageCode.TELUGU: [
                    r"బ్రాహ్మి",
                    r"శంఖపుష్పి",
                    r"సరస్వతి\s*ఆకు",
                ],
                LanguageCode.TAMIL: [
                    r"பிராமி",
                    r"சங்குபுஷ்பி",
                    r"வல்லாரை",
                ],
                LanguageCode.KANNADA: [
                    r"ಬ್ರಾಹ್ಮಿ",
                    r"ಶಂಖಪುಷ್ಪಿ",
                    r"ಒಂದೆಲಗ",
                ],
                LanguageCode.MALAYALAM: [
                    r"ബ്രാഹ്മി",
                    r"ശംഖുപുഷ്പം",
                    r"മുത്തിൾ",
                ],
            },
        },
        "temporal_unknown_in_force_status": {
            "canonical_reference": "UNKNOWN",
            "legal_instrument": "The Patents Act, 1970",
            "jurisdiction": JurisdictionMode.INDIA,
            "patterns": {
                LanguageCode.ENGLISH: [
                    r"\btemporal\s+validity\s+notice\b",
                    r"\bin-force\s+temporal\s+status\b",
                    r"\bunverified\s+draft\b",
                    r"\bunnotified\b",
                    r"\bstatus\s+is\s+unknown\b",
                    r"\bunknown\b",
                ],
                LanguageCode.HINDI: [
                    r"सामयिक\s*वैधता\s*सूचना",
                    r"प्रभावी\s*स्थिति",
                    r"अनिश्चित",
                    r"अधिसूचित",
                    r"unknown",
                ],
                LanguageCode.TELUGU: [
                    r"సమయ\s*ప్రామాణికత",
                    r"చట్టబద్ధ\s*స్థితి",
                    r"నిర్ధారణ\s*కాలేదు",
                    r"unknown",
                ],
                LanguageCode.TAMIL: [
                    r"கால\s*செல்லுபடி",
                    r"அதிகாரப்பூர்வ\s*நிலை",
                    r"அறியப்படவில்லை",
                    r"unknown",
                ],
                LanguageCode.KANNADA: [
                    r"ಕಾಲಮಿತಿ\s*ಸಿಂಧುತ್ವ",
                    r"ಜಾರಿ\s*ಸ್ಥಿತಿ",
                    r"ಅನಿಶ್ಚಿತ",
                    r"unknown",
                ],
                LanguageCode.MALAYALAM: [
                    r"കാലിക\s*സാധുത",
                    r"പ്രാബല്യ\s*നില",
                    r"അജ്ഞാതം",
                    r"unknown",
                ],
            },
        },
    }

    def __init__(
        self,
        language_detector: Optional[LanguageDetectionService] = None,
        normalizer: Optional[QueryNormalizationService] = None,
        legal_extractor: Optional[LegalReferenceExtractor] = None,
        glossary_service: Optional[ProtectedLegalGlossaryService] = None,
    ):
        self.language_detector = language_detector or LanguageDetectionService()
        self.normalizer = normalizer or QueryNormalizationService()
        self.legal_extractor = legal_extractor or LegalReferenceExtractor()
        self.glossary_service = glossary_service or ProtectedLegalGlossaryService()

    def extract_claims(
        self,
        text: str,
        source_language: Optional[LanguageCode] = None,
        active_jurisdiction: JurisdictionMode = JurisdictionMode.INDIA,
    ) -> List[MultilingualClaim]:
        """Extract atomic propositions and normalize them into structured MultilingualClaim objects."""
        if not text or not text.strip():
            return []

        # 1. Detect language if not provided
        if not source_language or source_language in [LanguageCode.UNKNOWN, LanguageCode.UNSUPPORTED]:
            detection_res = self.language_detector.detect_language(text)
            detected_lang = detection_res[0] if isinstance(detection_res, tuple) else detection_res
            lang = detected_lang if detected_lang not in [LanguageCode.UNKNOWN, LanguageCode.UNSUPPORTED] else LanguageCode.ENGLISH
        else:
            lang = source_language

        # 2. Decompose into discrete sentence blocks
        # Strip structural markdown headers or disclaimer notes
        note_prefixes = (
            "note:", "disclaimer:", "#",
            "टिप्पणी:", "గమనిక:", "குறிப்பு:", "ಟಿಪ್ಪಣಿ:", "കുറിപ്പ്:",
            "वैधानिक अस्वीकरण", "చట్టపరమైన నిరాకరణ", "சட்ட மறுப்புரை", "ಶಾಸನಬದ್ಧ ಹಕ್ಕುತ್ಯಾಗ", "നിയമപരമായ നിരാകരണം"
        )
        clean_lines = []
        for line in text.split("\n"):
            line_s = line.strip()
            if not line_s:
                continue
            line_s_lower = line_s.lower()
            if line_s.endswith(":") or any(line_s_lower.startswith(p) for p in note_prefixes):
                continue
            clean_lines.append(line_s)

        merged_content = " ".join(clean_lines)
        if "DISCLAIMER:" in merged_content:
            merged_content = merged_content.split("DISCLAIMER:")[0].strip()

        raw_statements = [
            s.strip()
            for s in self.SENTENCE_SPLIT_REGEX.split(merged_content)
            if s and len(s.strip()) >= 12
        ]

        claims: List[MultilingualClaim] = []
        for idx, statement in enumerate(raw_statements, 1):
            claim_id = f"ml-claim-{lang.value}-{idx}"

            # Extract attached citation tags [Ref: ...]
            cited_tags = [m.group(0) for m in self.CITATION_TAG_REGEX.finditer(statement)]
            clean_statement = self.CITATION_TAG_REGEX.sub("", statement).strip(" -*•\t")

            # Match canonical concepts and statutory references
            concepts, canonical_ref, instrument, jur, conditions, exceptions = self._resolve_canonical_concepts(
                statement=clean_statement,
                language=lang,
                default_jurisdiction=active_jurisdiction,
            )

            # Build standardized normalized claim string in English
            normalized_stmt = self._build_normalized_english_claim(
                statement=clean_statement,
                language=lang,
                concepts=concepts,
                canonical_ref=canonical_ref,
                instrument=instrument,
            )

            claims.append(
                MultilingualClaim(
                    claim_id=claim_id,
                    original_text=clean_statement,
                    normalized_claim=normalized_stmt,
                    source_language=lang,
                    canonical_legal_concepts=concepts,
                    jurisdiction=jur,
                    legal_instrument=instrument,
                    legal_reference=canonical_ref,
                    conditions=conditions,
                    exceptions=exceptions,
                    temporal_scope="UNKNOWN" if "temporal_unknown_in_force_status" in concepts else "ACTIVE",
                    evidence_ids=cited_tags,
                    verification_status=MultilingualClaimVerificationStatus.UNSUPPORTED,
                    confidence=1.0 if concepts else 0.8,
                    uncertainty_reasons=[],
                )
            )

        return claims

    def _resolve_canonical_concepts(
        self,
        statement: str,
        language: LanguageCode,
        default_jurisdiction: JurisdictionMode,
    ) -> Tuple[List[str], Optional[str], Optional[str], JurisdictionMode, List[str], List[str]]:
        """Identify canonical concepts, statutory reference, instrument, jurisdiction, and conditions."""
        matched_concepts: List[str] = []
        found_ref: Optional[str] = None
        found_instrument: Optional[str] = None
        jur = default_jurisdiction
        conditions: List[str] = []
        exceptions: List[str] = []

        stmt_lower = statement.lower()

        # 1. Match against multi-language canonical concepts
        for concept_id, defn in self.CANONICAL_CONCEPT_DEFINITIONS.items():
            patterns_for_lang = defn["patterns"].get(language, []) + defn["patterns"].get(LanguageCode.ENGLISH, [])
            matched = False
            for pat in patterns_for_lang:
                if re.search(pat, stmt_lower, re.IGNORECASE):
                    matched = True
                    break
            if matched:
                matched_concepts.append(concept_id)
                if not found_ref:
                    found_ref = defn["canonical_reference"]
                if not found_instrument:
                    found_instrument = defn["legal_instrument"]
                if defn.get("jurisdiction"):
                    jur = defn["jurisdiction"]

        # 2. Extract statutory references via LegalReferenceExtractor
        extracted_refs = self.legal_extractor.extract_legal_references(statement)
        for ref_cand in extracted_refs:
            if not found_ref:
                found_ref = ref_cand.canonical_reference
            if ref_cand.instrument_hint and not found_instrument:
                found_instrument = ref_cand.instrument_hint

        # 3. Detect conditions and exceptions
        cond_signals = ["if", "provided that", "subject to", "requiring", "यदि", "बशर्ते", "అయితే", "ఒకవేళ", "என்றால்", "ಆದರೆ", "എങ്കിൽ"]
        if any(cs in stmt_lower for cs in cond_signals):
            conditions.append("Statutory condition or prerequisite stated")

        exc_signals = ["except", "excluding", "exclusion", "shall not apply", "के सिवाय", "छोड़कर", "మినహాయించి", "தவிர", "ಹೊರತುಪಡಿಸಿ", "ഒഴികെ"]
        if any(es in stmt_lower for es in exc_signals):
            exceptions.append("Statutory exception or exclusion stated")

        return matched_concepts, found_ref, found_instrument, jur, conditions, exceptions

    def _build_normalized_english_claim(
        self,
        statement: str,
        language: LanguageCode,
        concepts: List[str],
        canonical_ref: Optional[str],
        instrument: Optional[str],
    ) -> str:
        """Create a standardized English propositional statement representing the claim."""
        if language == LanguageCode.ENGLISH:
            return statement

        # Map to structured canonical proposition if recognized
        if "traditional_knowledge_patent_exclusion" in concepts:
            return f"Traditional knowledge as such is excluded from patentability under {instrument or 'The Patents Act, 1970'} {canonical_ref or 'Section 3(p)'}."
        if "classical_formulary_first_schedule" in concepts:
            return f"Classical Ayurvedic formulations are governed by authoritative books specified in the {canonical_ref or 'First Schedule'} of {instrument or 'The Drugs and Cosmetics Act, 1940'}."
        if "biodiversity_foreign_access_prior_approval" in concepts:
            return f"Non-Indian individuals and foreign entities require prior approval from the National Biodiversity Authority under {canonical_ref or 'Section 3(2)'} of {instrument or 'The Biological Diversity Act, 2002'}."
        if "fair_equitable_benefit_sharing" in concepts:
            return f"Commercial utilization of biological resources mandates fair and equitable benefit sharing under {canonical_ref or 'Section 21'} of {instrument or 'The Biological Diversity Act, 2002'}."
        if "controller_general_institutional_powers" in concepts:
            return f"The Controller General of Patents is established as the principal statutory officer under {canonical_ref or 'Section 73'} of {instrument or 'The Patents Act, 1970'}."
        if "ayurveda_aahar_regulatory_exclusion" in concepts:
            return "Ayurveda Aahara formulations exclude classical Ayurvedic drugs and proprietary medicines under FSSAI regulations."
        if "trips_patentability_standards" in concepts:
            return f"Patentable subject matter criteria are governed by {canonical_ref or 'Article 27'} of {instrument or 'TRIPS Agreement'}."
        if "cbd_sovereign_rights_abs" in concepts:
            return f"Sovereign rights over biological resources and prior informed consent are governed by {canonical_ref or 'Article 15'} of {instrument or 'Convention on Biological Diversity'}."
        if "botanical_multispecies_ambiguity" in concepts:
            return "Botanical taxon encompasses multiple candidate species under ADR-011 ambiguity guidelines."
        if "temporal_unknown_in_force_status" in concepts:
            return "The in-force temporal status of this rule or draft notification is UNKNOWN and pending official gazette confirmation."

        # Fallback normalized format preserving surface text
        ref_part = f" [Ref: {instrument} {canonical_ref}]" if canonical_ref else ""
        return f"Asserted proposition in {language.value.upper()}: {statement[:120]}{ref_part}"
