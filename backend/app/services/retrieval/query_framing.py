"""Deterministic query framing and entity classification layer.

Classifies incoming queries into semantic legal categories (Authority, Provision/Definition,
Procedure, Patentability/Exclusion, Labelling, Traditional Knowledge, Biodiversity ABS)
and extracts target legal entities to guide authority-aware reranking without inventing facts.
"""

from enum import Enum
import re
from typing import Any, List, Optional
from pydantic import BaseModel, Field

from backend.app.core.constants import DocumentType


class QueryCategory(str, Enum):
    """Semantic legal categories governing intent and authority weighting."""
    AUTHORITY_INSTITUTION = "authority_institution"
    PROVISION_DEFINITION = "provision_definition"
    PROCEDURE_APPLICATION = "procedure_application"
    ELIGIBILITY_PATENTABILITY = "eligibility_patentability"
    LABELLING_REGULATORY = "labelling_regulatory"
    TRADITIONAL_KNOWLEDGE_ASU = "traditional_knowledge_asu"
    BIODIVERSITY_ABS = "biodiversity_abs"
    GENERAL_LEGAL = "general_legal"


class StatutoryIntent(str, Enum):
    """Specific statutory intent taxonomy for intent-aware authority reranking (RQ-1.1)."""
    SUBSTANTIVE_STATUTORY_MANDATE = "substantive_statutory_mandate"
    PROCEDURAL_REQUIREMENT = "procedural_requirement"
    FEES_AND_SCHEDULES = "fees_and_schedules"
    RULE_SPECIFIC_QUERY = "rule_specific_query"
    SECTION_SPECIFIC_QUERY = "section_specific_query"
    GENERAL_LEGAL_QUERY = "general_legal_query"


class QueryFraming(BaseModel):
    """Deterministic framing metadata extracted from user query."""
    query: str = Field(..., description="Original search query text")
    primary_category: QueryCategory = Field(..., description="Dominant legal inquiry category")
    categories: List[QueryCategory] = Field(default_factory=list, description="All identified category signals")
    statutory_intent: StatutoryIntent = Field(
        default=StatutoryIntent.GENERAL_LEGAL_QUERY,
        description="Specific statutory inquiry intent governing authority weighting (RQ-1.1)",
    )
    extracted_entities: List[str] = Field(default_factory=list, description="Specific legal or institutional entities identified")
    preferred_document_types: List[DocumentType] = Field(default_factory=list, description="Document types prioritized by intent")
    boost_terms: List[str] = Field(default_factory=list, description="Domain terms relevant for authority alignment")


class QueryFramer:
    """Rule-based, deterministic query entity framing and classification."""

    # Categorization patterns
    AUTHORITY_PATTERNS = [
        re.compile(r"\b(who|which\s+authority|which\s+body|which\s+institution|responsible|appoint|officer|controller|office|board|commission|ministry|fssai|cdsco|nba|sbb)\b", re.IGNORECASE),
        re.compile(r"\b(where\s+to\s+apply|jurisdiction\s+of|authority\s+for|statutory\s+authority)\b", re.IGNORECASE),
        re.compile(r"(प्राधिकरण|अधिकारी|महानियंत्रक|ప్రాధికార\s*సంస్థ|ஆணையம்|ಪ್ರಾಧಿಕಾರ|അതോറിറ്റി)", re.IGNORECASE),
    ]

    PROVISION_PATTERNS = [
        re.compile(r"\b(section|sec\b|rule|clause|sub-section|proviso|schedule|article)\s*(\d+[A-Za-z]?(\([A-Za-z0-9]+\))*)?", re.IGNORECASE),
        re.compile(r"\b(meaning|defined|definition|what\s+is\s+the\s+definition|what\s+does\s+section|statutory\s+meaning)\b", re.IGNORECASE),
        re.compile(r"(धारा|नियम|अनुच्छेद|अनुसूची|సెక్షన్|రూల్|ఆర్టికల్|பிரிவு|விதி|கட்டுரை|ಕಲಂ|ನಿಯಮ|ಲೇಖನ|വകുപ്പ്|ചട്ടം|അനുച്ഛേദം)", re.IGNORECASE),
    ]

    PROCEDURE_PATTERNS = [
        re.compile(r"\b(how\s+to\s+apply|procedure|application\s+process|form\s+[A-Za-z0-9\-]+|fee|timeline|deadline|filing|grant\s+of|registration\s+process)\b", re.IGNORECASE),
        re.compile(r"(प्रक्रिया|आवेदन|फीस|आवेदन\s+कैसे|దరఖాస్తు\s+విధానం|விண்ணப்ப\s+முறை|ಅರ್ಜಿ\s+ವಿಧಾನ|അപേക്ഷാ\s+നടപടിക്രമം)", re.IGNORECASE),
    ]

    ELIGIBILITY_PATTERNS = [
        re.compile(r"\b(patentable|patentability|patented|patenting|allows?\s+.*patent|exclude[sd]?|exclusion[s]?|not\s+an?\s+inventions?|not\s+inventions?|novelty|inventive\s+step|prior\s+art|revocation|grounds\s+for\s+rejection)\b", re.IGNORECASE),
        re.compile(r"\b(section\s*3\s*\([a-p]\)|section\s*3\b)", re.IGNORECASE),
        re.compile(r"(पेटेंट|पेटेंट\s+योग्य|पेटेंट\s+पात्रता|పేటెంట్|పేటెంటబిలిటీ|காப்புரிமை|காப்புரிமை\s+தகுதி|ಪೇಟೆಂಟ್|ಪೇಟೆಂಟ್\s+ಅರ್ಹತೆ|പേറ്റന്റ്|പേറ്റന്റ്\s+യോഗ്യത)", re.IGNORECASE),
        re.compile(r"(धारा\s*3|సెక్షన్\s*3|பிரிவு\s*3|ಕಲಂ\s*3|വകുപ്പ്\s*3)", re.IGNORECASE),
    ]

    LABELLING_PATTERNS = [
        re.compile(r"\b(labels?|labelling|logos?|warnings?|packagings?|dietary\s+use|ayurveda\s+aahar|poshan|ayush\s+aahar|fssai\s+regulations?)\b", re.IGNORECASE),
        re.compile(r"(लेबलिंग|पैकेजिंग|आहार|ஆயுர்வேத\s+ஆஹார்|ఆయుర్వేద\s+ఆహారం)", re.IGNORECASE),
    ]

    TK_PATTERNS = [
        re.compile(r"\b(traditional\s+knowledge|ayurveda|ayurvedic|siddha|unani|asu|samhita[s]?|charaka|sushruta|ashtanga|first\s+schedule|classical\s+books?)\b", re.IGNORECASE),
        re.compile(r"\b(3\s*\(p\)|3p\b)", re.IGNORECASE),
        re.compile(r"\b(brahmi|pharmacopoeia|pharmacopoeial|mandukaparni|bacopa|centella|herpestis|monnieria|hydrocotyle|botanical|adr-011|species|multispecies)\b", re.IGNORECASE),
        re.compile(r"(पारंपरिक\s+ज्ञान|आयुर्वेद|संहिता|चरक|सुश्रुत|संప్రదాయ\s+జ్ఞానం|பாரம்பரிய\s+அறிவு|ಸಾಂಪ್ರದಾಯಿಕ\s+ಜ್ಞಾನ|പരമ്പരാഗത\s+അറിവ്)", re.IGNORECASE),
        re.compile(r"(ब्राह्मी|मंडूकपर्णी|वानस्पतिक|बहु-प्रजाति|प्रजातियां|अस्पष्टता|బ్రాహ్మి|మండూకపర్ణి|వృక్ష\s*జాతులు|వృక్ష|జాతులు|பிராமி|வல்லாரை|தாவரவியல்\s*இனங்கள்|தாவரவியல்|இனங்கள்|ಬ್ರಾಹ್ಮಿ|ಒಂದೆಲಗ|ಸಸ್ಯ\s*ಪ್ರಭೇದಗಳು|ಸಸ್ಯ|ಪ್ರಭೇದ|ബ്രാഹ്മി|ബ്രഹ്മി|മുത്തിൾ|സസ്യ\s*ഇനങ്ങൾ|സസ്യ|ഇനങ്ങൾ)", re.IGNORECASE),
        re.compile(r"(3\s*\(p\)|३\s*\(p\)|౩\s*\(p\)|೩\s*\(p\)|൩\s*\(p\))", re.IGNORECASE),
    ]

    ABS_PATTERNS = [
        re.compile(r"\b(biological\s+diversity|biodiversity|access\s+and\s+benefit|benefit\s+sharing|nba|national\s+biodiversity|biological\s+resources?|prior\s+approvals?)\b", re.IGNORECASE),
        re.compile(r"(जैव\s*विविधता|लाभ\s*साझाकरण|जीव\s*వైవిధ్యం|ప్రాప్యత\s*మరియు\s*లాభాల\s*పంపిణీ|பல்லுயிர்|பலன்\s*பகிர்வு|ಜೀವವೈವಿಧ್ಯ|ಲಾಭ\s*ಹಂಚಿಕೆ|ജൈവവൈവിധ്യം|നേട്ട\s*പങ്കിടൽ)", re.IGNORECASE),
    ]

    # Specific entity extractors
    SECTION_EXTRACTOR = re.compile(r"(?:section|sec\.?|धारा|సెక్షన్|பிரிவு|ಕಲಂ|വകുപ്പ്)\s*(\d+[A-Za-z]?(?:\s*\([a-z0-9]+\))*)", re.IGNORECASE)
    RULE_EXTRACTOR = re.compile(r"(?:rule|नियम|రూల్|விதி|ನಿಯಮ|ചട്ടം)\s*(\d+[A-Za-z]?(?:\s*\([a-z0-9]+\))*)", re.IGNORECASE)
    SCHEDULE_EXTRACTOR = re.compile(r"(?:first|second|third|fourth|fifth|\d+(?:st|nd|rd|th)?|प्रथम|द्वितीय|మొదటి|இரண்டாவது|ಮೊದಲ|ഒന്നാം)\s+(?:schedule|अनुसूची|షెడ్యూల్|அட்டவணை|ಅನುಸೂಚಿ|പട്ടിക)\b", re.IGNORECASE)
    INSTITUTION_EXTRACTOR = re.compile(r"\b(controller\s+general|controller\s+of\s+patents|patent\s+office|national\s+biodiversity\s+authority|state\s+biodiversity\s+board|fssai|cdsco|ministry\s+of\s+ayush|महानियंत्रक|एनबीए|एसबीबी)\b", re.IGNORECASE)

    # Statutory Intent Patterns for RQ-1.1
    FEE_INTENT_PATTERNS = [
        re.compile(r"\b(fees?|prescribed\s+fees?|official\s+charges?|schedule\s+of\s+fees?|cost\s+of\s+application|payment)\b", re.IGNORECASE),
        re.compile(r"(शुल्क|फीस|रुसुము|ఫీజు|கட்டணம்|ಶುಲ್ಕ|ಫೀಸ್|ഫീസ്)", re.IGNORECASE),
    ]

    PROCEDURAL_INTENT_PATTERNS = [
        re.compile(r"\b(how\s+to\s+apply|procedure|application\s+process|filing\s+process|form\s+[a-z0-9\-]+|step\s+by\s+step|timeline|deadline|filing\s+steps?|registration\s+process|manner\s+of\s+application|prescribed\s+forms?)\b", re.IGNORECASE),
        re.compile(r"(आवेदन\s+प्रक्रिया|प्रक्रिया|आवेदन\s+कैसे|प्रपत्र|फॉर्म|समय\s*सीमा)", re.IGNORECASE),
        re.compile(r"(దరఖాస్తు\s+విధానం|విధానం|దరఖాస్తు\s+ఎలా|ఫారమ్|సమయ\s*పరిమితి)", re.IGNORECASE),
        re.compile(r"(விண்ணப்ப\s+முறை|செயல்முறை|விண்ணப்பிப்பது\s+எப்படி|படிவம்|காலக்கெடு)", re.IGNORECASE),
        re.compile(r"(ಅರ್ಜಿ\s+ವಿಧಾನ|ವಿಧಾನ|ಅರ್ಜಿ\s+ಸಲ್ಲಿಸುವುದು\s+ಹೇಗೆ|ನಮೂನೆ|ಫಾರ್ಮ್|ಗಡುವು)", re.IGNORECASE),
        re.compile(r"(അപേക്ഷാ\s+നടപടിക്രമം|നടപടിക്രമം|എങ്ങനെ\s+അപേക്ഷിക്കാം|ഫോം|സമയപരിധി)", re.IGNORECASE),
    ]

    SUBSTANTIVE_INTENT_PATTERNS = [
        re.compile(r"\b(prior\s+approvals?|require\s+prior\s+approval|approval\s+required|prohibit|prohibited|prohibition|statutory\s+obligation|mandatory|powers?\s+of|who\s+can|patentable|patentability|allows?\s+.*patent|not\s+patentable|novelty|inventive\s+step|grounds?\s+for\s+revocation|grounds?\s+for\s+opposition|certain\s+persons\s+not\s+to\s+undertake|accessing?\s+.*biological\s+resources?|benefit\s+sharing)\b", re.IGNORECASE),
        re.compile(r"(पूर्व\s+अनुमति\s+आवश्यक|पूर्व\s+अनुमति|अनुमति\s+आवश्यक|प्रतिबंधित|प्रतिबंध|वैधानिक\s+दायित्व|पेटेंट\s+योग्य|पेटेंट\s+पात्रता|अधिकार|शक्तियां|रद्द\s+करने\s+के\s+आधार|विरोध\s+के\s+आधार)", re.IGNORECASE),
        re.compile(r"(ముందస్తు\s+అనుమతి\s+తప్పనిసరా|ముందస్తు\s+అనుమతి|అనుమతి\s+అవసరమా|నిషేధించబడిన|నిషేధం|చట్టబద్ధమైన\s+బాధ్యత|పేటెంట్\s+అర్హత|అధికారాలు|రద్దు\s+చేసే\s+ఆధారాలు)", re.IGNORECASE),
        re.compile(r"(முன்\s+அனுமதி\s+பெற\s+வேண்டுமா|முன்\s+அனுமதி|அனுமதி\s+தேவையா|தடைசெய்யப்பட்ட|தடை|சட்டரீதியான\s+கடமை|காப்புரிமை\s+தகுதி|அதிகாரங்கள்|ரத்து\s+செய்வதற்கான\s+காரணங்கள்)", re.IGNORECASE),
        re.compile(r"(ಪೂರ್ವಾನುಮತಿ\s+ಅಗತ್ಯವೇ|ಪೂರ್ವಾನುಮತಿ|ಅನುಮತಿ\s+ಅಗತ್ಯವಿದೆಯೇ|ನಿಷೇಧಿತ|ನಿಷೇಧ|ಶಾಸನಬದ್ಧ\s+ಬಾಧ್ಯತೆ|ಪೇಟೆಂಟ್\s+ಅರ್ಹತೆ|ಅಧಿಕಾರಗಳು|ರದ್ದುಗೊಳಿಸುವ\s+ಆಧಾರಗಳು)", re.IGNORECASE),
        re.compile(r"(മുൻകൂർ\s+അനുമതി\s+ആവശ്യമുണ്ടോ|മുൻകൂർ\s+അനുമതി|അനുമതി\s+ആവശ്യമുണ്ടോ|നിരോധിച്ച|നിരോധനം|നിയമപരമായ\s+ബാധ്യത|പേറ്റന്റ്\s+യോഗ്യത|അധികാരങ്ങൾ|റദ്ദാക്കാനുള്ള\s+കാരണങ്ങൾ)", re.IGNORECASE),
    ]

    def frame_query(self, query: str, projection: Optional[Any] = None) -> QueryFraming:
        """Analyze search query and return deterministic framing metadata."""
        cleaned = query.strip()
        matched_categories: List[QueryCategory] = []

        # Check category signals
        if any(p.search(cleaned) for p in self.AUTHORITY_PATTERNS):
            matched_categories.append(QueryCategory.AUTHORITY_INSTITUTION)
        if any(p.search(cleaned) for p in self.ELIGIBILITY_PATTERNS):
            matched_categories.append(QueryCategory.ELIGIBILITY_PATENTABILITY)
        if any(p.search(cleaned) for p in self.LABELLING_PATTERNS):
            matched_categories.append(QueryCategory.LABELLING_REGULATORY)
        if any(p.search(cleaned) for p in self.TK_PATTERNS):
            matched_categories.append(QueryCategory.TRADITIONAL_KNOWLEDGE_ASU)
        if any(p.search(cleaned) for p in self.ABS_PATTERNS):
            matched_categories.append(QueryCategory.BIODIVERSITY_ABS)
        if any(p.search(cleaned) for p in self.PROCEDURE_PATTERNS):
            matched_categories.append(QueryCategory.PROCEDURE_APPLICATION)
        if any(p.search(cleaned) for p in self.PROVISION_PATTERNS):
            matched_categories.append(QueryCategory.PROVISION_DEFINITION)

        if not matched_categories:
            matched_categories.append(QueryCategory.GENERAL_LEGAL)

        # Determine primary category based on priority
        # Authority questions prioritize institutional chunks
        primary = matched_categories[0]
        if QueryCategory.AUTHORITY_INSTITUTION in matched_categories and (
            re.search(r"\b(who|which\s+authority|which\s+body|responsible)\b", cleaned, re.IGNORECASE)
        ):
            primary = QueryCategory.AUTHORITY_INSTITUTION
        elif QueryCategory.BIODIVERSITY_ABS in matched_categories and not re.search(
            r"\b(patent|patents?|patentable|patentability|पेटेंट|పేటెంట్|காப்புரிமை|ಪೇಟೆಂಟ್|പേറ്റന്റ്)\b", cleaned, re.IGNORECASE
        ):
            primary = QueryCategory.BIODIVERSITY_ABS
        elif QueryCategory.LABELLING_REGULATORY in matched_categories or any(
            k in cleaned.lower()
            for k in [
                "ayurveda aahar", "ayurvedic aahar", "aahara",
                "आहार", "ఆహార", "ஆகார", "ಆಹಾರ",
                "ആഹാര", "ആയുർവേദ ആഹാര", "ആയുർവേദ ആഹാരം",
            ]
        ):
            primary = QueryCategory.LABELLING_REGULATORY
        elif QueryCategory.ELIGIBILITY_PATENTABILITY in matched_categories:
            primary = QueryCategory.ELIGIBILITY_PATENTABILITY
        elif QueryCategory.TRADITIONAL_KNOWLEDGE_ASU in matched_categories:
            primary = QueryCategory.TRADITIONAL_KNOWLEDGE_ASU
        elif QueryCategory.BIODIVERSITY_ABS in matched_categories:
            primary = QueryCategory.BIODIVERSITY_ABS
        elif QueryCategory.PROCEDURE_APPLICATION in matched_categories:
            primary = QueryCategory.PROCEDURE_APPLICATION
        elif QueryCategory.PROVISION_DEFINITION in matched_categories:
            primary = QueryCategory.PROVISION_DEFINITION

        # Extract specific entities
        entities: List[str] = []
        for match in self.SECTION_EXTRACTOR.finditer(cleaned):
            entities.append(f"Section {match.group(1).strip()}")
        for match in self.RULE_EXTRACTOR.finditer(cleaned):
            entities.append(f"Rule {match.group(1).strip()}")
        for match in self.SCHEDULE_EXTRACTOR.finditer(cleaned):
            entities.append(match.group(0).title())
        for match in self.INSTITUTION_EXTRACTOR.finditer(cleaned):
            entities.append(match.group(0).title())

        # Determine preferred document types based on category
        preferred_doc_types: List[DocumentType] = []
        if primary in [QueryCategory.AUTHORITY_INSTITUTION, QueryCategory.ELIGIBILITY_PATENTABILITY, QueryCategory.PROVISION_DEFINITION]:
            preferred_doc_types.append(DocumentType.STATUTE)
            preferred_doc_types.append(DocumentType.RULE)
        elif primary in [QueryCategory.PROCEDURE_APPLICATION, QueryCategory.LABELLING_REGULATORY]:
            preferred_doc_types.append(DocumentType.RULE)
            preferred_doc_types.append(DocumentType.REGULATION)
            preferred_doc_types.append(DocumentType.STATUTE)
        else:
            preferred_doc_types = [DocumentType.STATUTE, DocumentType.RULE, DocumentType.REGULATION]

        # Boost terms
        boost_terms: List[str] = []
        if primary == QueryCategory.AUTHORITY_INSTITUTION:
            boost_terms.extend(["controller", "controller general", "patent office", "national biodiversity authority"])
        elif primary == QueryCategory.ELIGIBILITY_PATENTABILITY:
            boost_terms.extend(["traditional knowledge", "not patentable", "section 3(p)"])
        elif primary == QueryCategory.LABELLING_REGULATORY:
            boost_terms.extend(["ayurveda aahara", "warning", "dietary use", "logo"])

        # Incorporate verified anchors from cross-lingual projection if provided
        if projection is not None:
            anchors = getattr(projection, "anchors", [])
            for anchor in anchors:
                a_text = getattr(anchor, "anchor_text", None)
                if a_text:
                    if a_text not in entities:
                        entities.append(a_text)
                    if a_text.lower() not in [b.lower() for b in boost_terms]:
                        boost_terms.append(a_text)

        # Determine specific statutory intent (RQ-1.1)
        statutory_intent = StatutoryIntent.GENERAL_LEGAL_QUERY
        if any(p.search(cleaned) for p in self.FEE_INTENT_PATTERNS):
            statutory_intent = StatutoryIntent.FEES_AND_SCHEDULES
        elif self.RULE_EXTRACTOR.search(cleaned) and not any(p.search(cleaned) for p in self.SUBSTANTIVE_INTENT_PATTERNS):
            statutory_intent = StatutoryIntent.RULE_SPECIFIC_QUERY
        elif self.SECTION_EXTRACTOR.search(cleaned) and not any(p.search(cleaned) for p in self.PROCEDURAL_INTENT_PATTERNS):
            statutory_intent = StatutoryIntent.SECTION_SPECIFIC_QUERY
        elif any(p.search(cleaned) for p in self.SUBSTANTIVE_INTENT_PATTERNS):
            statutory_intent = StatutoryIntent.SUBSTANTIVE_STATUTORY_MANDATE
        elif any(p.search(cleaned) for p in self.PROCEDURAL_INTENT_PATTERNS):
            statutory_intent = StatutoryIntent.PROCEDURAL_REQUIREMENT
        elif primary in [QueryCategory.ELIGIBILITY_PATENTABILITY, QueryCategory.AUTHORITY_INSTITUTION]:
            statutory_intent = StatutoryIntent.SUBSTANTIVE_STATUTORY_MANDATE
        elif primary == QueryCategory.PROCEDURE_APPLICATION:
            statutory_intent = StatutoryIntent.PROCEDURAL_REQUIREMENT

        return QueryFraming(
            query=cleaned,
            primary_category=primary,
            categories=matched_categories,
            statutory_intent=statutory_intent,
            extracted_entities=entities,
            preferred_document_types=preferred_doc_types,
            boost_terms=boost_terms,
        )
