"""Multilingual Legal Answer Synthesis Service.

Phase 7 — Task 7.3: Produces reliable, citation-grounded, multi-section legal explanations
across 6 languages (en, hi, te, ta, kn, ml), enforcing ADR-009 citation preservation,
ADR-011 botanical ambiguity preservation, and strict two-tier post-synthesis verification.

Adheres strictly to ADR-009, ADR-011, and ADR-015.
"""

import copy
import logging
import re
from typing import Any, Dict, List, Optional, Tuple, Union

from backend.app.core.constants import (
    DocumentType,
    EvidenceLevel,
    Jurisdiction,
    JurisdictionMode,
    LEGAL_DISCLAIMER,
)
from backend.app.schemas.multilingual import (
    BotanicalEntityMatch,
    ClaimVerificationSummary,
    LanguageCode,
    MultilingualClaim,
    MultilingualClaimVerificationStatus,
    MultilingualContradiction,
    MultilingualSynthesisMode,
    MultilingualSynthesisResult,
)
from backend.app.schemas.query import Citation, QueryResponse
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.schemas.verification import AbstentionDecision
from backend.app.services.multilingual.citation_preserver import MultilingualCitationPreserver
from backend.app.services.multilingual.claim_extractor import MultilingualClaimExtractor
from backend.app.services.multilingual.claim_verifier import MultilingualClaimEvidenceVerifier
from backend.app.services.multilingual.comparative_selector import ComparativeEvidenceSelector
from backend.app.services.multilingual.contradiction_detector import MultilingualContradictionDetector
from backend.app.services.multilingual.language_detector import LanguageDetectionService

logger = logging.getLogger(__name__)


class MultilingualAnswerSynthesisService:
    """Orchestrates deterministic and verified multilingual legal answer synthesis."""

    # Localized disclaimer translations preserving legal fidelity
    LOCALIZED_DISCLAIMERS: Dict[LanguageCode, str] = {
        LanguageCode.ENGLISH: (
            "LEGAL DISCLAIMER: IP-SAKTI Sahayak is an automated legal research assistant designed solely "
            "for informational purposes. This response does not constitute formal legal advice, an official "
            "statutory interpretation, or an attorney-client relationship. Canonical English citations remain "
            "the authoritative legal ground."
        ),
        LanguageCode.HINDI: (
            "वैधानिक अस्वीकरण: आईपी-शक्ति सहायक (IP-SAKTI Sahayak) केवल सूचनात्मक उद्देश्यों के लिए एक स्वचालित "
            "विधिक अनुसंधान सहायक है। यह स्पष्टीकरण औपचारिक कानूनी सलाह, आधिकारिक वैधानिक व्याख्या, या वकील-मुवक्किल "
            "संबंध नहीं है। आधिकारिक मूल अंग्रेजी संदर्भ ही अंतिम रूप से प्रमाणिक हैं।"
        ),
        LanguageCode.TELUGU: (
            "చట్టపరమైన నిరాకరణ: ఐపీ-శక్తి సహాయక్ (IP-SAKTI Sahayak) కేవలం సమాచార ప్రయోజనాల కోసం రూపొందించబడిన "
            "స్వయంప్రతిపత్త న్యాయ పరిశోధనా వేదిక. ఈ సమాచారం అధికారిక చట్ట సలహా కాదు. అసలైన ప్రామాణిక ఆంగ్ల శాసనబద్ధ "
            "ఉల్లేఖనలే అంతిమ అధికారిక ప్రాతిపదిక."
        ),
        LanguageCode.TAMIL: (
            "சட்ட மறுப்புரை: ஐபி-சக்தி சஹாயக் (IP-SAKTI Sahayak) தகவல் நோக்கங்களுக்கான ஒரு தானியங்கி சட்ட ஆராய்ச்சி "
            "உதவியாளர் மட்டுமே. இது முறையான சட்ட ஆலோசனை அல்ல. அசல் ஆங்கில சட்டக் குறிப்புகளே இறுதி அதிகாரப்பூர்வ "
            "ஆதாரமாகும்."
        ),
        LanguageCode.KANNADA: (
            "ಶಾಸನಬದ್ಧ ಹಕ್ಕುತ್ಯಾಗ: ಐಪಿ-ಶಕ್ತಿ ಸಹಾಯಕ (IP-SAKTI Sahayak) ಕೇವಲ ಮಾಹಿತಿ ಉದ್ದೇಶಗಳಿಗಾಗಿ ರಚಿಸಲಾದ ಸ್ವಯಂಚಾಲಿತ "
            "ಕಾನೂನು ಸಂಶೋಧನಾ ಸಹಾಯಕವಾಗಿದೆ. ಇದು ಔಪಚಾರಿಕ ಕಾನೂನು ಸಲಹೆಯಲ್ಲ. ಮೂಲ ಇಂಗ್ಲಿಷ್ ಶಾಸನಬದ್ಧ ಉಲ್ಲೇಖಗಳೇ ಅಂತಿಮ ಅಧಿಕೃತ "
            "ಆಧಾರವಾಗಿದೆ."
        ),
        LanguageCode.MALAYALAM: (
            "നിയമപരമായ നിരാകരണം: ഐപി-ശക്തി സഹായക് (IP-SAKTI Sahayak) വിവര ആവശ്യങ്ങൾക്കായി മാത്രമുള്ള ഒരു ഓട്ടോമേറ്റഡ് "
            "നിയമ ഗവേഷണ സഹായിയാണ്. ഇത് ഔദ്യോഗിക നിയമോപദേശമല്ല. യഥാർത്ഥ ഇംഗ്ലീഷ് നിയമപരമായ പരാമർശങ്ങൾ മാത്രമാണ് അന്തിമ "
            "പ്രാമാണിക അടിസ്ഥാനം."
        ),
    }

    # Section Headers across 6 languages
    SECTION_HEADERS: Dict[str, Dict[LanguageCode, str]] = {
        "header_intro": {
            LanguageCode.ENGLISH: "Statutory and regulatory guidance based on the curated knowledge corpus for {jurisdiction}:",
            LanguageCode.HINDI: "प्रस्तुत विधिक एवं विनियामक मार्गदर्शन {jurisdiction} के आधिकारिक विधिक संग्रह पर आधारित है:",
            LanguageCode.TELUGU: "అధికారిక చట్టబద్ధమైన మరియు నియంత్రణ సమాచారం ఆధారంగా రూపొందించబడిన విశ్లేషణ ({jurisdiction}):",
            LanguageCode.TAMIL: "அங்கீகரிக்கப்பட்ட சட்ட மற்றும் ஒழுங்குமுறை தகவல் களஞ்சியத்தின் அடிப்படையிலான வழிகாட்டுதல் ({jurisdiction}):",
            LanguageCode.KANNADA: "ಅಧಿಕೃತ ಶಾಸನಬದ್ಧ ಮತ್ತು ನಿಯಂತ್ರಕ ದಾಖಲೆಗಳ ಆಧಾರದ ಮೇಲೆ ಸಿದ್ಧಪಡಿಸಲಾದ ಮಾರ್ಗದರ್ಶನ ({jurisdiction}):",
            LanguageCode.MALAYALAM: "അംഗീകൃത നിയമപരവും നിയന്ത്രണപരവുമായ രേഖകളെ അടിസ്ഥാനമാക്കിയുള്ള വിശദീകരണം ({jurisdiction}):",
        },
        "tk_premise_clarification": {
            LanguageCode.ENGLISH: (
                "Clarification on Statutory Premise: Under Indian patent law, traditional knowledge as such is NOT patentable. "
                "The Patents Act, 1970 does not contain a provision allowing traditional knowledge to be patented; on the contrary, "
                "Section 3(p) expressly excludes traditional knowledge from patentability."
            ),
            LanguageCode.HINDI: (
                "वैधानिक आधार का स्पष्टीकरण: भारतीय पेटेंट कानून के तहत, पारंपरिक ज्ञान (Traditional Knowledge) पेटेंट योग्य नहीं है। "
                "पेटेंट अधिनियम, 1970 में पारंपरिक ज्ञान को पेटेंट करने की कोई अनुमति नहीं है; इसके विपरीत, धारा 3(p) पारंपरिक ज्ञान को "
                "पेटेंट योग्यता से स्पष्ट रूप से अपवर्जित (exclude) करती है।"
            ),
            LanguageCode.TELUGU: (
                "చట్టబద్ధమైన ప్రాతిపదిక స్పష్టీకరణ: భారతీయ పేటెంట్ చట్టం ప్రకారం, సాంప్రదాయ పరిజ్ఞానం (Traditional Knowledge) పేటెంట్ "
                "చేయడానికి అర్హత లేదు. పేటెంట్ల చట్టం, 1970 సాంప్రదాయ పరిజ్ఞానాన్ని పేటెంట్ చేయడానికి అనుమతించదు; పైగా, సెక్షన్ 3(p) "
                "సాంప్రదాయ పరిజ్ఞానాన్ని పేటెంట్ పరిధి నుండి స్పష్టంగా మినహాయిస్తుంది."
            ),
            LanguageCode.TAMIL: (
                "சட்ட அடிப்படை விளக்கம்: இந்திய காப்புரிமைச் சட்டத்தின் கீழ், பாரம்பரிய அறிவு (Traditional Knowledge) காப்புரிமைக்கு "
                "உரியது அல்ல. காப்புரிமைச் சட்டம் 1970-ன் பிரிவு 3(p) பாரம்பரிய அறிவை காப்புரிமை தகுதியிலிருந்து வெளிப்படையாக விலக்குகிறது."
            ),
            LanguageCode.KANNADA: (
                "ಶಾಸನಬದ್ಧ ಸ್ಪಷ್ಟೀಕರಣ: ಭಾರತೀಯ ಪೇಟೆಂಟ್ ಕಾಯ್ದೆಯಡಿಯಲ್ಲಿ, ಸಾಂಪ್ರದಾಯಿಕ ಜ್ಞಾನಕ್ಕೆ (Traditional Knowledge) ಪೇಟೆಂಟ್ ಪಡೆಯಲು ಸಾಧ್ಯವಿಲ್ಲ. "
                "ಪೇಟೆಂಟ್ ಕಾಯ್ದೆ, 1970 ರ ಸೆಕ್ಷನ್ 3(p) ಸಾಂಪ್ರದಾಯಿಕ ಜ್ಞಾನವನ್ನು ಪೇಟೆಂಟ್ ಅರ್ಹತೆಯಿಂದ ಸ್ಪಷ್ಟವಾಗಿ ಹೊರಗಿಡುತ್ತದೆ."
            ),
            LanguageCode.MALAYALAM: (
                "നിയമപരമായ വ്യക്തത: ഇന്ത്യൻ പേറ്റന്റ് നിയമപ്രകാരം, പരമ്പരാഗത അറിവിന് (Traditional Knowledge) പേറ്റന്റ് അനുവദിക്കില്ല. "
                "പേറ്റന്റ് ആക്ട്, 1970-ലെ സെക്ഷൻ 3(p) പരമ്പരാഗത അറിവിനെ പേറ്റന്റ് യോഗ്യതയിൽ നിന്ന് പൂർണ്ണമായും ഒഴിവാക്കുന്നു."
            ),
        },
        "botanical_ambiguity_warning": {
            LanguageCode.ENGLISH: (
                "ADR-011 Botanical Ambiguity Notice: The inquiry references an ambiguous botanical taxon which maps to multiple distinct species. "
                "Candidate species include: {candidates}. Under statutory pharmacopoeial standards, precise species verification is required."
            ),
            LanguageCode.HINDI: (
                "ADR-011 वानस्पतिक अस्पष्टता सूचना: इस पूछताछ में संदर्भित वानस्पतिक नाम एक से अधिक पादप प्रजातियों से संबंधित है। "
                "संभावित प्रजातियाँ: {candidates}। विधिक एवं औषधीय मानकों के अनुसार सटीक प्रजाति का उल्लेख आवश्यक है।"
            ),
            LanguageCode.TELUGU: (
                "ADR-011 వృక్షశాస్త్ర సందిగ్ధత నోటీసు: ఈ విచారణలోని వృక్షశాస్త్ర నామం బహుళ జాతులను సూచిస్తుంది. "
                "సంభావ్య జాతులు: {candidates}। చట్టబద్ధమైన ప్రమాణాల ప్రకారం ఖచ్చితమైన జాతి నిర్ధారణ అవసరం."
            ),
            LanguageCode.TAMIL: (
                "ADR-011 தாவரவியல் தெளிவின்மை அறிவிப்பு: இந்த விசாரணையில் குறிப்பிடப்பட்டுள்ள தாவரவியல் பெயர் ஒன்றுக்கு மேற்பட்ட இனங்களை குறிக்கிறது. "
                "பொருந்தக்கூடிய இனங்கள்: {candidates}."
            ),
            LanguageCode.KANNADA: (
                "ADR-011 ಸಸ್ಯಶಾಸ್ತ್ರೀಯ ಸಂದಿಗ್ಧತೆಯ ಸೂಚನೆ: ಈ ವಿಚಾರಣೆಯಲ್ಲಿನ ಸಸ್ಯದ ಹೆಸರು ಬಹು ಪ್ರಭೇದಗಳನ್ನು ಒಳಗೊಂಡಿದೆ. "
                "ಸಂಭಾವ್ಯ ಪ್ರಭೇದಗಳು: {candidates}."
            ),
            LanguageCode.MALAYALAM: (
                "ADR-011 സസ്യശാസ്ത്ര അവ്യക്തതാ അറിയിപ്പ്: ഈ അന്വേഷണത്തിലെ സസ്യനാമം ഒന്നിലധികം ഇനങ്ങളെ സൂചിപ്പിക്കുന്നു. "
                "സാധ്യമായ ഇനങ്ങൾ: {candidates}."
            ),
        },
        "temporal_unknown_notice": {
            LanguageCode.ENGLISH: (
                "Temporal Validity Notice: The in-force temporal status for this specific rule or notification is UNKNOWN or undergoing gazetted amendment. "
                "Legal compliance requires verifying the latest official Gazette publication."
            ),
            LanguageCode.HINDI: (
                "सामयिक वैधता सूचना: इस नियम या अधिसूचना की वर्तमान प्रभावी स्थिति अनिश्चित (UNKNOWN) है। "
                "नवीनतम आधिकारिक राजपत्र (Gazette) की पुष्टि आवश्यक है।"
            ),
            LanguageCode.TELUGU: (
                "సమయ ప్రామాణికత నోటీసు: ఈ నిబంధన యొక్క ప్రస్తుత చట్టబద్ధ స్థితి నిర్ధారణ కాలేదు (UNKNOWN). "
                "తాజా అధికారిక గెಜೆట్ నోటిఫికేషన్ పరిశీలించడం తప్పనిసರಿ."
            ),
            LanguageCode.TAMIL: (
                "கால செல்லுபடி அறிவிப்பு: இந்த விதியின் தற்போதைய அதிகாரப்பூர்வ நிலை அறியப்படவில்லை (UNKNOWN)."
            ),
            LanguageCode.KANNADA: (
                "ಕಾಲಮಿತಿ ಸಿಂಧುತ್ವ ಸೂಚನೆ: ಈ ನಿಯಮದ ಪ್ರಸ್ತುತ ಜಾರಿ ಸ್ಥಿತಿಯು ಅನಿಶ್ಚಿತವಾಗಿದೆ (UNKNOWN)."
            ),
            LanguageCode.MALAYALAM: (
                "കാലിക സാധുത അറിയിപ്പ്: ഈ നിയമത്തിന്റെ നിലവിലെ പ്രാബല്യ നില അജ്ഞാതമാണ് (UNKNOWN)."
            ),
        },
        "header_domestic_part": {
            LanguageCode.ENGLISH: "### Part A: Domestic Statutory Framework (India)",
            LanguageCode.HINDI: "### भाग क: भारतीय संविधिक ढांचा (Domestic Statutory Framework)",
            LanguageCode.TELUGU: "### భాగం A: భారతీయ చట్టబద్ధమైన నిబంధనలు (Domestic Statutory Framework)",
            LanguageCode.TAMIL: "### பகுதி A: இந்திய உள்நாட்டு சட்ட கட்டமைப்பு (Domestic Statutory Framework)",
            LanguageCode.KANNADA: "### ಭಾಗ A: ಭಾರತೀಯ ಶಾಸನಬದ್ಧ ಚೌಕಟ್ಟು (Domestic Statutory Framework)",
            LanguageCode.MALAYALAM: "### ഭാഗം A: ഇന്ത്യൻ ആഭ്യന്തര നിയമ ചട്ടക്കൂട് (Domestic Statutory Framework)",
        },
        "header_international_part": {
            LanguageCode.ENGLISH: "### Part B: International Legal Frameworks & Multilateral Treaties",
            LanguageCode.HINDI: "### भाग ख: अंतरराष्ट्रीय विधिक ढांचा एवं बहुपक्षीय संधियां (International Legal Frameworks)",
            LanguageCode.TELUGU: "### భాగం B: అంతర్జాతీయ న్యాయ చట్టాలు మరియు ఒప్పందాలు (International Legal Frameworks)",
            LanguageCode.TAMIL: "### பகுதி B: சர்வதேச சட்ட கட்டமைப்புகள் மற்றும் உடன்படிக்கைகள் (International Legal Frameworks)",
            LanguageCode.KANNADA: "### ಭಾಗ B: ಅಂತರರಾಷ್ಟ್ರೀಯ ಕಾನೂನು ಚೌಕಟ್ಟುಗಳು ಮತ್ತು ಒಪ್ಪಂದಗಳು (International Legal Frameworks)",
            LanguageCode.MALAYALAM: "### ഭാഗം B: അന്താരാഷ്ട്ര നിയമ ചട്ടക്കൂടുകളും ഉടമ്പടികളും (International Legal Frameworks)",
        },
        "header_comparative_synthesis": {
            LanguageCode.ENGLISH: "### Part C: Comparative Analysis & Jurisdictional Boundaries\nDomestic statutory mandates operate within sovereign territory, whereas multilateral instruments establish international minimum standards and principles.",
            LanguageCode.HINDI: "### भाग ग: तुलनात्मक विश्लेषण एवं क्षेत्राधिकार सीमाएं (Comparative Analysis)\nघरेलू संविधिक प्रावधान संप्रभु क्षेत्र में प्रभावी हैं, जबकि बहुपक्षीय संधियां अंतरराष्ट्रीय मानक स्थापित करती हैं।",
            LanguageCode.TELUGU: "### భాగం C: తులనాత్మక విశ్లేషణ మరియు అధికార పరిధి (Comparative Analysis)\nభారతీయ చట్టాలు సార్వభౌమ పరిధిలో వర్తిస్తాయి, అంతర్జాతీయ ఒప్పందాలు ప్రపంచ ప్రమాణాలను నిర్దేశిస్తాయి.",
            LanguageCode.TAMIL: "### பகுதி C: ஒப்பீட்டு பகுப்பாய்வு மற்றும் அதிகார வரம்புகள் (Comparative Analysis)\nஉள்நாட்டு சட்டங்கள் இறையாண்மை வரம்பிற்குள் செயல்படுகின்றன, சர்வதேச உடன்படிக்கைகள் உலகளாவிய கொள்கைகளை வழங்குகின்றன.",
            LanguageCode.KANNADA: "### ಭಾಗ C: ತುಲನಾತ್ಮಕ ವಿಶ್ಲೇಷಣೆ ಮತ್ತು ನ್ಯಾಯವ್ಯಾಪ್ತಿ ಗಡಿಗಳು (Comparative Analysis)\nಆಂತರಿಕ ಶಾಸನಗಳು ಸಾರ್ವಭೌಮ ಪ್ರದೇಶದಲ್ಲಿ ಅನ್ವಯಿಸುತ್ತವೆ, ಅಂತರರಾಷ್ಟ್ರೀಯ ಒಪ್ಪಂದಗಳು ಜಾಗತಿಕ ಮಾನದಂಡಗಳನ್ನು ರೂಪಿಸುತ್ತವೆ.",
            LanguageCode.MALAYALAM: "### ഭാഗം C: താരതമ്യ വിശകലനവും അധികാരപരിധിയും (Comparative Analysis)\nആഭ്യന്തര നിയമങ്ങൾ പരമാധികാര പരിധിയിൽ ബാധകമാണ്, അന്താരാഷ്ട്ര ഉടമ്പടികൾ പൊതു തത്വങ്ങൾ നിശ്ചയിക്കുന്നു.",
        },
        "explanatory_note": {
            LanguageCode.ENGLISH: "Note: Generated via deterministic legal synthesis (LLM inference unconfigured).",
            LanguageCode.HINDI: "टिप्पणी: यह व्याख्या संरचित विधिक संश्लेषण (Deterministic Legal Synthesis) द्वारा तैयार की गई है; आधिकारिक मूल अंग्रेजी संविधि ही सर्वोपरि है।",
            LanguageCode.TELUGU: "గమనిక: ఈ వివరణ నియమబద్ధ న్యాయ సంశ్లేషణ ద్వారా సిద్ధం చేయబడింది; అసలు ఆంగ్ల చట్టమే ప్రామాణికం.",
            LanguageCode.TAMIL: "குறிப்பு: இந்த விளக்கம் முறையான சட்ட தொகுப்பு மூலம் உருவாக்கப்பட்டது; அசல் ஆங்கில சட்டமே முதன்மையானது.",
            LanguageCode.KANNADA: "ಟಿಪ್ಪಣಿ: ಈ ವಿವರಣೆಯನ್ನು ಶಾಸನಬದ್ಧ ವಿಶ್ಲೇಷಣೆಯ ಮೂಲಕ ರಚಿಸಲಾಗಿದೆ; ಮೂಲ ಇಂಗ್ಲಿಷ್ ಶಾಸನವೇ ಅಂತಿಮ.",
            LanguageCode.MALAYALAM: "കുറിപ്പ്: ഈ വിവരണം നിയമാനുസൃത സിന്തസിസ് വഴി തയ്യാറാക്കിയതാണ്; യഥാർത്ഥ ഇംഗ്ലീഷ് നിയമമാണ് പ്രധാനം.",
        },
    }

    def __init__(
        self,
        citation_preserver: Optional[MultilingualCitationPreserver] = None,
        claim_extractor: Optional[MultilingualClaimExtractor] = None,
        claim_verifier: Optional[MultilingualClaimEvidenceVerifier] = None,
        contradiction_detector: Optional[MultilingualContradictionDetector] = None,
        language_detector: Optional[LanguageDetectionService] = None,
    ):
        self.citation_preserver = citation_preserver or MultilingualCitationPreserver()
        self.claim_extractor = claim_extractor or MultilingualClaimExtractor()
        self.claim_verifier = claim_verifier or MultilingualClaimEvidenceVerifier()
        self.contradiction_detector = contradiction_detector or MultilingualContradictionDetector()
        self.language_detector = language_detector or LanguageDetectionService()

    def synthesize(
        self,
        query: str,
        jurisdiction: JurisdictionMode,
        evidence_chunks: List[RetrievedChunk],
        query_language: Optional[LanguageCode] = None,
        response_language: Optional[LanguageCode] = None,
        botanical_entities: Optional[List[BotanicalEntityMatch]] = None,
        temporal_status: Optional[str] = None,
    ) -> MultilingualSynthesisResult:
        """Synthesize a complete, citation-grounded multilingual legal answer with verification."""
        clean_q = query.strip()

        # 1. Resolve Query and Target Response Languages
        detected_lang = query_language
        if isinstance(detected_lang, str):
            try:
                detected_lang = LanguageCode(detected_lang.lower())
            except ValueError:
                detected_lang = None

        if not detected_lang or detected_lang in [LanguageCode.UNKNOWN, LanguageCode.UNSUPPORTED]:
            detection_res = self.language_detector.detect_language(clean_q)
            detected_lang = detection_res[0] if isinstance(detection_res, tuple) else detection_res

        target_lang = response_language or detected_lang or LanguageCode.ENGLISH
        if isinstance(target_lang, str):
            try:
                target_lang = LanguageCode(target_lang.lower())
            except ValueError:
                target_lang = LanguageCode.ENGLISH

        if target_lang not in self.LOCALIZED_DISCLAIMERS:
            target_lang = LanguageCode.ENGLISH

        # 2. Check for Botanical Ambiguity (ADR-011)
        botanical_ambiguous = False
        botanical_candidates: List[str] = []
        if botanical_entities:
            for b in botanical_entities:
                if b.is_ambiguous or b.ambiguity_status != "UNAMBIGUOUS":
                    botanical_ambiguous = True
                    for c in b.candidate_species:
                        botanical_candidates.append(c.binomial)

        # Fallback keyword botanical detection for Brahmi / Shankhapushpi if not pre-parsed
        clean_q_lower = clean_q.lower()
        if not botanical_ambiguous:
            if any(k in clean_q_lower for k in ["brahmi", "ब्राह्मी", "బ్రాహ్మి", "பிராமி", "ಬ್ರಾಹ್ಮಿ", "ബ്രാഹ്മി"]):
                botanical_ambiguous = True
                botanical_candidates = ["Bacopa monnieri", "Centella asiatica"]
            elif any(k in clean_q_lower for k in ["shankhapushpi", "शंखपुष्पी", "శంఖపుష్పి", "சங்குபுஷ்பி", "ಶಂಖಪುಷ್ಪಿ", "ശംഖുപുഷ്പം"]):
                botanical_ambiguous = True
                botanical_candidates = ["Convolvulus pluricaulis", "Evolvulus alsinoides", "Clitoria ternatea"]

        # 3. Handle Evidence Selection & Safe Abstention Case
        selector = ComparativeEvidenceSelector()
        if jurisdiction == JurisdictionMode.COMPARATIVE:
            selection_res = selector.select_comparative_evidence(evidence_chunks, budget=5)
            active_evidence = selection_res.selected_chunks
            comparative_domestic = selection_res.domestic_chunks
            comparative_intl = selection_res.international_chunks
        else:
            target_jur = Jurisdiction.INDIA if jurisdiction == JurisdictionMode.INDIA else Jurisdiction.INTERNATIONAL
            active_evidence = selector.filter_isolated_jurisdiction(evidence_chunks, target_jur, budget=5)
            comparative_domestic = []
            comparative_intl = []

        if not active_evidence:
            abstain_msg = self._generate_abstention_text(target_lang, jurisdiction)
            disclaimer = self.LOCALIZED_DISCLAIMERS.get(target_lang, LEGAL_DISCLAIMER)
            return MultilingualSynthesisResult(
                answer_text=abstain_msg,
                original_query=clean_q,
                query_language=detected_lang or LanguageCode.ENGLISH,
                response_language=target_lang,
                source_language=LanguageCode.ENGLISH,
                explanation_language=target_lang,
                synthesis_mode=MultilingualSynthesisMode.FALLBACK,
                claims=[],
                claim_verification_summary=ClaimVerificationSummary(total_claims=0, is_admissible=False, notes="Empty evidence"),
                contradictions=[],
                citations=[],
                temporal_status=temporal_status,
                botanical_ambiguity_present=botanical_ambiguous,
                botanical_candidate_taxa=botanical_candidates,
                is_abstention=True,
                abstention_reason="No authoritative legal provisions retrieved from corpus.",
                disclaimer=disclaimer,
                glossary_version="1.0.0",
            )

        # 4. Generate Deterministic Multilingual Draft Text
        draft_text = self._build_deterministic_text(
            query=clean_q,
            jurisdiction=jurisdiction,
            evidence_chunks=active_evidence,
            language=target_lang,
            botanical_candidates=botanical_candidates if botanical_ambiguous else None,
            temporal_status=temporal_status,
            comparative_domestic=comparative_domestic,
            comparative_intl=comparative_intl,
        )

        # 5. Extract Discrete Claims in Target Language
        claims = self.claim_extractor.extract_claims(
            text=draft_text,
            source_language=target_lang,
            active_jurisdiction=jurisdiction,
        )

        # 6. Verify Claim-Evidence Alignment
        verified_claims, verification_summary = self.claim_verifier.verify_multilingual_claims(
            claims=claims,
            evidence_chunks=active_evidence,
            active_jurisdiction=jurisdiction,
        )

        # 7. Detect Cross-Lingual Contradictions
        contradictions = self.contradiction_detector.detect_contradictions(
            claims=verified_claims,
            evidence_chunks=active_evidence,
            active_jurisdiction=jurisdiction,
        )

        # 8. Build Verified Citations
        verified_citations = self.citation_preserver.build_verified_citations(active_evidence)

        # 9. Verify Emitted Citations in Draft Text
        cit_verification = self.citation_preserver.verify_multilingual_citations(
            draft_text=draft_text,
            retrieved_chunks=active_evidence,
        )

        # 10. Compile Final Result
        disclaimer = self.LOCALIZED_DISCLAIMERS.get(target_lang, LEGAL_DISCLAIMER)

        return MultilingualSynthesisResult(
            answer_text=draft_text,
            original_query=clean_q,
            query_language=detected_lang or LanguageCode.ENGLISH,
            response_language=target_lang,
            source_language=LanguageCode.ENGLISH,
            explanation_language=target_lang,
            synthesis_mode=MultilingualSynthesisMode.DETERMINISTIC,
            claims=verified_claims,
            claim_verification_summary=verification_summary,
            contradictions=contradictions,
            citations=verified_citations,
            temporal_status=temporal_status,
            botanical_ambiguity_present=botanical_ambiguous,
            botanical_candidate_taxa=botanical_candidates,
            is_abstention=False,
            abstention_reason=None,
            disclaimer=disclaimer,
            glossary_version="1.0.0",
        )

    def _build_deterministic_text(
        self,
        query: str,
        jurisdiction: JurisdictionMode,
        evidence_chunks: List[RetrievedChunk],
        language: LanguageCode,
        botanical_candidates: Optional[List[str]] = None,
        temporal_status: Optional[str] = None,
        comparative_domestic: Optional[List[RetrievedChunk]] = None,
        comparative_intl: Optional[List[RetrievedChunk]] = None,
    ) -> str:
        """Construct a structured, multi-section legal explanation in the requested language."""
        clean_q = query.lower()
        lines: List[str] = []

        # 1. Section: Intro Banner
        intro_tmpl = self.SECTION_HEADERS["header_intro"].get(language, self.SECTION_HEADERS["header_intro"][LanguageCode.ENGLISH])
        lines.append(intro_tmpl.format(jurisdiction=jurisdiction.value))
        lines.append("")

        # 2. Section: Traditional Knowledge Premise Correction (if applicable)
        is_tk_query = (
            re.search(r"\b(allow|allows|permit|permits|grant|grants|patent\w*)\b", clean_q)
            and re.search(r"\b(traditional\s+knowledge)\b", clean_q)
        ) or any(k in clean_q for k in ["पारंपरिक ज्ञान", "సాంప్రదాయ", "பாரம்பரிய", "ಸಾಂಪ್ರದಾಯಿಕ", "പരമ്പരാഗത"])

        is_patent_term = any(p in clean_q for p in ["patent", "पेटेंट", "పేటెంట్", "காப்புரிமை", "ಪೇಟೆಂಟ್", "പേറ്റന്റ്"])
        if is_tk_query and is_patent_term:
            tk_clarification = self.SECTION_HEADERS["tk_premise_clarification"].get(language, self.SECTION_HEADERS["tk_premise_clarification"][LanguageCode.ENGLISH])
            lines.append(tk_clarification)
            lines.append("")

        # 3. Section: Botanical Ambiguity Alert (ADR-011)
        if botanical_candidates:
            bot_tmpl = self.SECTION_HEADERS["botanical_ambiguity_warning"].get(language, self.SECTION_HEADERS["botanical_ambiguity_warning"][LanguageCode.ENGLISH])
            cand_str = ", ".join(botanical_candidates)
            lines.append(bot_tmpl.format(candidates=cand_str))
            lines.append("")

        # 4. Section: Temporal UNKNOWN Notice (if applicable)
        if temporal_status == "UNKNOWN":
            temp_tmpl = self.SECTION_HEADERS["temporal_unknown_notice"].get(language, self.SECTION_HEADERS["temporal_unknown_notice"][LanguageCode.ENGLISH])
            lines.append(temp_tmpl)
            lines.append("")

        # 5. Section: Statutory Provisions & Verified Citations
        if jurisdiction == JurisdictionMode.COMPARATIVE:
            # Comparative Mode: Render balanced Domestic & International sections
            dom_chunks = comparative_domestic or [c for c in evidence_chunks if c.metadata.jurisdiction == Jurisdiction.INDIA]
            intl_chunks = comparative_intl or [c for c in evidence_chunks if c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL]

            if dom_chunks:
                dom_hdr = self.SECTION_HEADERS["header_domestic_part"].get(language, self.SECTION_HEADERS["header_domestic_part"][LanguageCode.ENGLISH])
                lines.append(dom_hdr)
                for idx, chunk in enumerate(dom_chunks[:2], 1):
                    meta = chunk.metadata
                    snippet = " ".join(chunk.content.split()[:40])
                    tag = self.citation_preserver.format_canonical_citation_tag(chunk)
                    localized_cit = f"[{meta.title} — {meta.section_ref}]"
                    if language == LanguageCode.HINDI:
                        lines.append(f"{idx}. {meta.title} के अंतर्गत, {meta.section_ref} प्रावधान स्थापित करता है: {snippet}... {localized_cit} {tag}")
                    elif language == LanguageCode.TELUGU:
                        lines.append(f"{idx}. {meta.title} ప్రకారం, {meta.section_ref} క్రింది నిబంధనలను నిర్దేశిస్తుంది: {snippet}... {localized_cit} {tag}")
                    elif language == LanguageCode.TAMIL:
                        lines.append(f"{idx}. {meta.title}-ன் கீழ், {meta.section_ref} பின்வரும் விதிகளை வழங்குகிறது: {snippet}... {localized_cit} {tag}")
                    elif language == LanguageCode.KANNADA:
                        lines.append(f"{idx}. {meta.title} ಅಡಿಯಲ್ಲಿ, {meta.section_ref} ಈ ಕೆಳಗಿನ ನಿಬಂಧನೆಗಳನ್ನು ಒದಗಿಸುತ್ತದೆ: {snippet}... {localized_cit} {tag}")
                    elif language == LanguageCode.MALAYALAM:
                        lines.append(f"{idx}. {meta.title}-ന്റെ കീഴിൽ, {meta.section_ref} ഇനിപ്പറയുന്ന വ്യവസ്ഥകൾ സ്ഥാപിക്കുന്നു: {snippet}... {localized_cit} {tag}")
                    else:
                        lines.append(f"{idx}. Under {meta.title}, {meta.section_ref} establishes provisions regarding: {snippet}... {localized_cit} {tag}")
                lines.append("")

            if intl_chunks:
                intl_hdr = self.SECTION_HEADERS["header_international_part"].get(language, self.SECTION_HEADERS["header_international_part"][LanguageCode.ENGLISH])
                lines.append(intl_hdr)
                for idx, chunk in enumerate(intl_chunks[:2], 1):
                    meta = chunk.metadata
                    snippet = " ".join(chunk.content.split()[:40])
                    tag = self.citation_preserver.format_canonical_citation_tag(chunk)
                    localized_cit = f"[{meta.title} — {meta.section_ref}]"
                    if language == LanguageCode.HINDI:
                        lines.append(f"{idx}. {meta.title} के अंतर्गत, {meta.section_ref} प्रावधान स्थापित करता है: {snippet}... {localized_cit} {tag}")
                    elif language == LanguageCode.TELUGU:
                        lines.append(f"{idx}. {meta.title} ప్రకారం, {meta.section_ref} క్రింది నిబంధనలను నిర్దేశిస్తుంది: {snippet}... {localized_cit} {tag}")
                    elif language == LanguageCode.TAMIL:
                        lines.append(f"{idx}. {meta.title}-ன் கீழ், {meta.section_ref} பின்வரும் விதிகளை வழங்குகிறது: {snippet}... {localized_cit} {tag}")
                    elif language == LanguageCode.KANNADA:
                        lines.append(f"{idx}. {meta.title} ಅಡಿಯಲ್ಲಿ, {meta.section_ref} ಈ ಕೆಳಗಿನ ನಿಬಂಧನೆಗಳನ್ನು ಒದಗಿಸುತ್ತದೆ: {snippet}... {localized_cit} {tag}")
                    elif language == LanguageCode.MALAYALAM:
                        lines.append(f"{idx}. {meta.title}-ന്റെ കീഴിൽ, {meta.section_ref} ഇനിപ്പറയുന്ന വ്യവസ്ഥകൾ സ്ഥാപിക്കുന്നു: {snippet}... {localized_cit} {tag}")
                    else:
                        lines.append(f"{idx}. Under {meta.title}, {meta.section_ref} establishes provisions regarding: {snippet}... {localized_cit} {tag}")
                lines.append("")

            comp_syn = self.SECTION_HEADERS["header_comparative_synthesis"].get(language, self.SECTION_HEADERS["header_comparative_synthesis"][LanguageCode.ENGLISH])
            lines.append(comp_syn)
            lines.append("")

        else:
            # Single Jurisdiction Mode: Render top provisions
            for idx, chunk in enumerate(evidence_chunks[:3], 1):
                meta = chunk.metadata
                snippet = " ".join(chunk.content.split()[:40])
                tag = self.citation_preserver.format_canonical_citation_tag(chunk)
                localized_cit = f"[{meta.title} — {meta.section_ref}]"

                if language == LanguageCode.HINDI:
                    lines.append(f"{idx}. {meta.title} के अंतर्गत, {meta.section_ref} प्रावधान स्थापित करता है: {snippet}... {localized_cit} {tag}")
                elif language == LanguageCode.TELUGU:
                    lines.append(f"{idx}. {meta.title} ప్రకారం, {meta.section_ref} క్రింది నిబంధనలను నిర్దేశిస్తుంది: {snippet}... {localized_cit} {tag}")
                elif language == LanguageCode.TAMIL:
                    lines.append(f"{idx}. {meta.title}-ன் கீழ், {meta.section_ref} பின்வரும் விதிகளை வழங்குகிறது: {snippet}... {localized_cit} {tag}")
                elif language == LanguageCode.KANNADA:
                    lines.append(f"{idx}. {meta.title} ಅಡಿಯಲ್ಲಿ, {meta.section_ref} ಈ ಕೆಳಗಿನ ನಿಬಂಧನೆಗಳನ್ನು ಒದಗಿಸುತ್ತದೆ: {snippet}... {localized_cit} {tag}")
                elif language == LanguageCode.MALAYALAM:
                    lines.append(f"{idx}. {meta.title}-ന്റെ കീഴിൽ, {meta.section_ref} ഇനിപ്പറയുന്ന വ്യവസ്ഥകൾ സ്ഥാപിക്കുന്നു: {snippet}... {localized_cit} {tag}")
                else:
                    lines.append(f"{idx}. Under {meta.title}, {meta.section_ref} establishes provisions regarding: {snippet}... {localized_cit} {tag}")
            lines.append("")

        # 6. Section: Explanatory Status Note
        exp_note = self.SECTION_HEADERS["explanatory_note"].get(language, self.SECTION_HEADERS["explanatory_note"][LanguageCode.ENGLISH])
        lines.append(exp_note)

        return "\n".join(lines)

    def _generate_abstention_text(self, language: LanguageCode, jurisdiction: JurisdictionMode) -> str:
        """Generate a localized safe abstention explanation."""
        if language == LanguageCode.HINDI:
            return f"सुरक्षित विलोपन (Safe Abstention): {jurisdiction.value} क्षेत्राधिकार के अंतर्गत इस पूछताछ के संबंध में आधिकारिक विधिक स्रोत उपलब्ध नहीं हैं।"
        elif language == LanguageCode.TELUGU:
            return f"సురక్షిత ఉపసంహరణ (Safe Abstention): {jurisdiction.value} పరిధిలో ఈ విచారణకు తగిన చట్టబద్ధమైన ఆధారాలు అందుబాటులో లేవు."
        elif language == LanguageCode.TAMIL:
            return f"பாதுகாப்பான விலகல் (Safe Abstention): {jurisdiction.value} வரம்பிற்குள் போதுமான சட்டப்பூர்வ ஆதாரங்கள் கிடைக்கவில்லை."
        elif language == LanguageCode.KANNADA:
            return f"ಸುರಕ್ಷಿತ ಹಿಂತೆಗೆದುಕೊಳ್ಳುವಿಕೆ (Safe Abstention): {jurisdiction.value} ವ್ಯಾಪ್ತಿಯಲ್ಲಿ ಈ ವಿಚಾರಣೆಗೆ ಸೂಕ್ತ ಶಾಸನಬದ್ಧ ಮೂಲಗಳು ಲಭ್ಯವಿಲ್ಲ."
        elif language == LanguageCode.MALAYALAM:
            return f"സുരക്ഷിതമായ പിന്മാറ്റം (Safe Abstention): {jurisdiction.value} പരിധിയിൽ ഈ അന്വേഷണത്തിന് മതിയായ നിയമപരമായ തെളിവുകൾ ലഭ്യമല്ല."
        return f"Safe Abstention: The curated legal corpus does not contain sufficiently relevant statutory or regulatory provisions for {jurisdiction.value} to address this inquiry."
