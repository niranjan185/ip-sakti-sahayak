"""Multilingual structural legal reference extractor.

Phase 7 — Task 7.1: Extracts Section, Rule, Article, and Schedule pinpoints across all 6 languages
without loss of meaning or false invention of statutory authorities.
"""

import re
from typing import List, Optional, Tuple
from backend.app.schemas.multilingual import (
    LegalProvisionKind,
    LegalReferenceCandidate,
)


class LegalReferenceExtractor:
    """Safe, non-destructive extractor of statutory, regulatory, and treaty references across 6 languages."""

    # Combined multilingual patterns for Section references
    # English: Section / Sec, Hindi: धारा / सेक्शन, Telugu: సెక్షన్ / విభాగం,
    # Tamil: பிரிவு / செக்ஷன், Kannada: ಕಲಂ / ಸೆಕ್ಷನ್ / ವಿಭಾಗ, Malayalam: വകുപ്പ് / സെക്ഷൻ
    SECTION_REGEX = re.compile(
        r"(?:^|[\s,;:(])(?P<keyword>section|sec\.?|धारा|सेक्शन|సెక్షన్|విభాగం|பிரிவு|செக்ஷன்|ಕಲಂ|ವಿಭಾಗ|ಸೆಕ್ಷನ್|\u0d35\u0d15\u0d41\u0d2a\u0d4d\u0d2a\u0d4d|സെക്ഷൻ)"
        r"(?:\s+(?P<number>\d+[A-Za-z]?)(?:\s*\((?P<subclause>[A-Za-z0-9]+)\))*)?",
        re.IGNORECASE,
    )

    # Combined multilingual patterns for Rule references
    # English: Rule, Hindi: नियम, Telugu: నియమం / రూల్, Tamil: விதி, Kannada: ನಿಯಮ, Malayalam: ചട്ടം
    RULE_REGEX = re.compile(
        r"(?:^|[\s,;:(])(?P<keyword>rule|नियम|నియమం|రూల్|விதி|ನಿಯಮ|ರೂಲ್|ചട്ടം|റൂൾ)"
        r"(?:\s+(?P<number>\d+[A-Za-z]?)(?:\s*\((?P<subclause>[A-Za-z0-9]+)\))*)?",
        re.IGNORECASE,
    )

    # Combined multilingual patterns for Article references (Treaties / Multilateral Conventions)
    # English: Article / Art, Hindi: अनुच्छेद, Telugu: ఆర్టికల్ / అనుచ్ఛేదం,
    # Tamil: சரத்து / உறுப்பு / ஆர்டிகிள், Kannada: ಅನುಚ್ಛೇದ / ವಿಧಿ, Malayalam: അനുച്ഛേദം
    ARTICLE_REGEX = re.compile(
        r"(?:^|[\s,;:(])(?P<keyword>article|art\.?|अनुच्छेद|आर्टिकल|ఆర్టికల్|అనుచ్ఛేదం|சரத்து|உறுப்பு|ஆர்டிகிள்|ಅನುಚ್ಛೇದ|ವಿಧಿ|ആർട്ടിക്കിൾ|അനുച്ഛേദം)"
        r"(?:\s+(?P<number>\d+[A-Za-z]?)(?:\s*\((?P<subclause>[A-Za-z0-9]+)\)|\.(?P<subnum>\d+))*)?",
        re.IGNORECASE,
    )

    # Schedule patterns across all 6 languages (Unicode boundary safe, supporting inflected Dravidian forms)
    # English: First Schedule, Second Schedule
    SCHEDULE_REGEX = re.compile(
        r"(?:^|[\s,;:(])(?P<schedule>(?:first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|प्रथम|द्वितीय|पहला|మొదటి|இரண்டாவது|முதல்|ಒಂದನೇ|ಮೊದಲ|ಒನ್ನാം|രണ്ടാം)\s+"
        r"(?:schedule|अनुसूची|షెడ్యూల్(?:[\u200c\u200d]*లో(?:ని)?|్లో)?|அட்டவணை(?:யில்)?|ಅನುಸೂಚಿ(?:ಯಲ್ಲಿ|ಯ|ಗೆ|ಯಿಂದ)?|ವೇಳಾಪಟ್ಟಿ(?:ಯಲ್ಲಿ|ಯ)?|ಪಟ್ಟಿಕ|പട്ടിക(?:യിൽ)?))(?:$|[\s,;:?)])",
        re.IGNORECASE,
    )

    # Contextual signals for inferring instrument hints without guessing
    # Prioritizes explicit treaty acronyms over broad generic terms
    INSTRUMENT_HINTS = [
        (
            re.compile(r"\b(trips|trips\s+agreement|wto)\b", re.IGNORECASE),
            "WTO TRIPS Agreement",
        ),
        (
            re.compile(r"\b(nagoya|nagoya\s+protocol)\b", re.IGNORECASE),
            "Nagoya Protocol on ABS",
        ),
        (
            re.compile(r"(?:\b(cbd|convention\s+on\s+biological\s+diversity)\b|सीबीडी|సిబిడి|சிபிடி|ಸಿಬಿಡಿ|സിബിഡി)", re.IGNORECASE),
            "Convention on Biological Diversity",
        ),
        (
            re.compile(r"\b(patent|patents?|patentable|patentability|पेटेंट|పేటెంట్|காப்புரிமை|ಪೇಟೆಂಟ್|പേറ്റന്റ്)\b", re.IGNORECASE),
            "The Patents Act, 1970",
        ),
        (
            re.compile(r"\b(biodiversity|biological\s+diversity|nba|sbb|जैव\s+विविधता|జీవవైవిధ్య|பல்லுயிர்|ಜೀವವೈವಿಧ್ಯ|ജൈവവൈവിധ്യ)\b", re.IGNORECASE),
            "The Biological Diversity Act, 2002",
        ),
        (
            re.compile(
                r"(?:\b(drugs?|cosmetics?|dca|asu|ayurvedic\s+medicine)\b|"
                r"औषधि|प्रसाधन|दवा|మందులు|డ్రగ్స్|కాస్మెటిక్స్|ఔషధ|மருந்து|அழகுசாதன|ಔಷಧ|ಔಷಧಿ|ಸೌಂದರ್ಯವರ್ಧಕ|മരുന്ന്|ഡ്രഗ്സ്|കോസ്മെറ്റിക്സ്|സൗന്ദര്യവർദ്ധക)",
                re.IGNORECASE,
            ),
            "The Drugs and Cosmetics Act, 1940",
        ),
    ]

    def _infer_instrument(self, query: str) -> Optional[str]:
        """Infer statutory instrument context only when explicit contextual signals exist."""
        for pattern, instrument_name in self.INSTRUMENT_HINTS:
            if pattern.search(query):
                return instrument_name
        return None

    def extract_legal_references(self, query: str) -> List[LegalReferenceCandidate]:
        """Extract all legal reference candidates across 6 languages.

        Args:
            query: Input user query text.

        Returns:
            List of LegalReferenceCandidate objects.
        """
        if not query:
            return []

        candidates: List[LegalReferenceCandidate] = []
        instrument_hint = self._infer_instrument(query)
        seen_spans = set()

        # 1. Extract Section references
        for match in self.SECTION_REGEX.finditer(query):
            full_match = match.group(0).strip(" \t\n,;:.")
            num = match.group("number")
            sub = match.group("subclause")

            if not num:
                # Standalone section keyword lacking provision number
                candidates.append(
                    LegalReferenceCandidate(
                        surface_text=full_match,
                        canonical_reference="Section [Unspecified]",
                        provision_kind=LegalProvisionKind.SECTION,
                        primary_number="",
                        sub_pinpoint=None,
                        instrument_hint=instrument_hint,
                        is_verified_format=False,
                        is_ambiguous=True,
                        notes="Incomplete statutory reference missing provision number",
                    )
                )
                seen_spans.add(match.span())
                continue

            canonical = f"Section {num}" + (f"({sub})" if sub else "")
            candidates.append(
                LegalReferenceCandidate(
                    surface_text=full_match,
                    canonical_reference=canonical,
                    provision_kind=LegalProvisionKind.SECTION,
                    primary_number=num,
                    sub_pinpoint=sub,
                    instrument_hint=instrument_hint,
                    is_verified_format=True,
                    is_ambiguous=False,
                )
            )
            seen_spans.add(match.span())

        # 2. Extract Rule references
        for match in self.RULE_REGEX.finditer(query):
            if match.span() in seen_spans:
                continue
            full_match = match.group(0).strip(" \t\n,;:.")
            num = match.group("number")
            sub = match.group("subclause")

            if not num:
                candidates.append(
                    LegalReferenceCandidate(
                        surface_text=full_match,
                        canonical_reference="Rule [Unspecified]",
                        provision_kind=LegalProvisionKind.RULE,
                        primary_number="",
                        sub_pinpoint=None,
                        instrument_hint=instrument_hint,
                        is_verified_format=False,
                        is_ambiguous=True,
                        notes="Incomplete rule reference missing number",
                    )
                )
                seen_spans.add(match.span())
                continue

            canonical = f"Rule {num}" + (f"({sub})" if sub else "")
            candidates.append(
                LegalReferenceCandidate(
                    surface_text=full_match,
                    canonical_reference=canonical,
                    provision_kind=LegalProvisionKind.RULE,
                    primary_number=num,
                    sub_pinpoint=sub,
                    instrument_hint=instrument_hint,
                    is_verified_format=True,
                    is_ambiguous=False,
                )
            )
            seen_spans.add(match.span())

        # 3. Extract Article references
        for match in self.ARTICLE_REGEX.finditer(query):
            if match.span() in seen_spans:
                continue
            full_match = match.group(0).strip(" \t\n,;:.")
            num = match.group("number")
            sub = match.group("subclause") or match.group("subnum")

            if not num:
                candidates.append(
                    LegalReferenceCandidate(
                        surface_text=full_match,
                        canonical_reference="Article [Unspecified]",
                        provision_kind=LegalProvisionKind.ARTICLE,
                        primary_number="",
                        sub_pinpoint=None,
                        instrument_hint=instrument_hint,
                        is_verified_format=False,
                        is_ambiguous=True,
                        notes="Incomplete article reference missing number",
                    )
                )
                seen_spans.add(match.span())
                continue

            canonical = f"Article {num}" + (f"({sub})" if sub else "")
            candidates.append(
                LegalReferenceCandidate(
                    surface_text=full_match,
                    canonical_reference=canonical,
                    provision_kind=LegalProvisionKind.ARTICLE,
                    primary_number=num,
                    sub_pinpoint=sub,
                    instrument_hint=instrument_hint,
                    is_verified_format=True,
                    is_ambiguous=False,
                )
            )
            seen_spans.add(match.span())

        # 4. Extract Schedule references
        for match in self.SCHEDULE_REGEX.finditer(query):
            if match.span() in seen_spans:
                continue
            full_match = match.group("schedule").strip(" \t\n,;:.")
            lower = full_match.lower()
            ord_name = "First"
            if any(k in lower for k in ["second", "2nd", "द्वितीय", "இரண்டாவது", "രണ്ടാം"]):
                ord_name = "Second"
            elif any(k in lower for k in ["third", "3rd"]):
                ord_name = "Third"

            candidates.append(
                LegalReferenceCandidate(
                    surface_text=full_match,
                    canonical_reference=f"The {ord_name} Schedule",
                    provision_kind=LegalProvisionKind.SCHEDULE,
                    primary_number=ord_name,
                    sub_pinpoint=None,
                    instrument_hint=instrument_hint,
                    is_verified_format=True,
                    is_ambiguous=False,
                )
            )
            seen_spans.add(match.span())

        return candidates
