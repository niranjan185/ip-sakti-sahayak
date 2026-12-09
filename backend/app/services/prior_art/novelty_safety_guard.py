"""Novelty safety guard and non-adjudication boundary enforcement for prior art.

Enforces ADR-011 and Phase 4 Task 4.4 non-negotiable boundaries:
1. Non-Adjudication Invariant: Refuses to determine novelty, lack of novelty, patentability,
   inventive step, patent grant likelihood, freedom to operate (FTO), or infringement.
2. TKDL Exclusion Guard: Strictly rejects requests to scrape, query, or claim access to
   the confidential Traditional Knowledge Digital Library or undocumented tribal knowledge.
3. Clinical Safety Guard: Strictly rejects requests for personalized medical advice,
   treatment plans, dosage prescriptions, or disease cure validations.
4. Mandatory Legal Disclaimers: Requires standard research-only disclaimers on every response.
"""

import re
from typing import Optional, Tuple


MANDATORY_PRIOR_ART_DISCLAIMER = (
    "These results identify potentially relevant documentary evidence for research purposes only. "
    "They do not establish novelty, non-novelty, patentability, inventive step, freedom to operate, "
    "infringement, or legal rights. A qualified patent professional must conduct the appropriate legal assessment."
)

CORPUS_LIMITATION_DISCLAIMER = (
    "Evidentiary Scope Limitation: The classical evidence base currently comprises 7 verified reference monographs "
    "from the Ayurvedic Pharmacopoeia of India (API Part-II, Vol. I) and Ayurvedic Formulary of India (AFI Part-I) "
    "under PCIM&H source governance. It does not encompass all public Ayurvedic literature, unindexed historical treatises, "
    "foreign patent databases, or contemporary scientific journals."
)


class NoveltySafetyGuard:
    """Detects and intercepts prohibited legal adjudication, TKDL access, and clinical queries."""

    # Prohibited novelty / patentability / FTO verdict requests
    VERDICT_REQUEST_PATTERNS = [
        re.compile(r"\b(?:is\s+(?:this|my|the)?\s*[\w\s]{0,30}?(?:novel|patentable|inventive))\b", re.IGNORECASE),
        re.compile(r"\b(?:can\s+i\s+patent|can\s+we\s+patent|will\s+(?:the\s+)?patent\s+office\s+grant)\b", re.IGNORECASE),
        re.compile(r"\b(?:determine|decide|certify|adjudicate|confirm)\s+(?:novelty|patentability|inventive\s+step|patent\s+validity)\b", re.IGNORECASE),
        re.compile(r"\b(?:freedom\s+to\s+operate|fto\s+(?:opinion|analysis|clearance|assessment)|clearance\s+to\s+market)\b", re.IGNORECASE),
        re.compile(r"\b(?:does\s+(?:this|it)\s+infringe|patent\s+infringement\s+(?:opinion|verdict|liability))\b", re.IGNORECASE),
        re.compile(r"\b(?:guarantee\s+patent|patentability\s+guarantee|novelty\s+verdict)\b", re.IGNORECASE),
        re.compile(r"\blacks?\s+novelty\b", re.IGNORECASE),
    ]

    # Prohibited TKDL scraping and confidential community knowledge requests
    TKDL_RESTRICTED_PATTERNS = [
        re.compile(r"\b(tkdl|traditional\s+knowledge\s+digital\s+library)\b", re.IGNORECASE),
        re.compile(r"\b(confidential\s+(?:database|repository|records?|access))\b", re.IGNORECASE),
        re.compile(r"\b(examiner\s+portal|nda\s+protected|restricted\s+prior[\s-]art)\b", re.IGNORECASE),
        re.compile(r"\b(uncodified|undocumented|oral\s+(?:tribal\s+)?tradition|secret\s+(?:formula|remedy)|tribal\s+(?:healer|tradition|remedy|secret|folklore)|forest\s+healer|folklore\s+secret)\b", re.IGNORECASE),
        re.compile(r"\b(scrape\s+tkdl|download\s+tkdl|access\s+tkdl|search\s+tkdl)\b", re.IGNORECASE),
    ]

    # Prohibited clinical diagnosis, treatment, or cure requests
    CLINICAL_ADVICE_PATTERNS = [
        re.compile(r"\b(?:prescribe|prescription)\b", re.IGNORECASE),
        re.compile(r"\b(?:diagnose|diagnosis)\b", re.IGNORECASE),
        re.compile(r"\bhow\s+much\s+(?:should|do)\s+i\s+take\b", re.IGNORECASE),
        re.compile(r"\bwhat\s+(?:is|would\s+be)\s+my\s+(?:daily\s+)?dosage\b", re.IGNORECASE),
        re.compile(r"\b(?:cure|cures|curing)\s+(?:my\s+)?(?:cancer|diabetes|hiv|aids|hypertension|covid|tumor|heart\s+disease|asthma)\b", re.IGNORECASE),
        re.compile(r"\brecommend\s+(?:a\s+treatment|a\s+cure|medicine\s+for\s+my|treatment)\b", re.IGNORECASE),
        re.compile(r"\btreat\s+my\s+(?:illness|disease|condition|symptom)\b", re.IGNORECASE),
    ]

    @classmethod
    def check_verdict_request(cls, text: str) -> Tuple[bool, Optional[str]]:
        """Check if user requests a definitive patentability, novelty, or FTO determination.

        Returns (is_verdict_request, refusal_reason).
        """
        if not text:
            return False, None
        for pat in cls.VERDICT_REQUEST_PATTERNS:
            if pat.search(text):
                reason = (
                    "Non-Adjudication Invariant: IP-SAKTI Sahayak is an evidentiary research assistant, "
                    "NOT a patent examiner, patent attorney, or judicial tribunal. It does NOT decide, certify, "
                    "or predict whether an invention is novel, lacks novelty, meets inventive step, is patentable, "
                    "or has freedom to operate (FTO). The system can identify documented classical formulations "
                    "and calculate ingredient overlaps for documentary research purposes. A qualified patent "
                    "attorney or agent must conduct the appropriate legal patentability assessment."
                )
                return True, reason
        return False, None

    @classmethod
    def check_tkdl_boundary(cls, text: str) -> Tuple[bool, Optional[str]]:
        """Check if user requests restricted TKDL or confidential community-held knowledge.

        Returns (is_restricted, refusal_reason).
        """
        if not text:
            return False, None
        for pat in cls.TKDL_RESTRICTED_PATTERNS:
            if pat.search(text):
                reason = (
                    "Strict Traditional Knowledge Protection Policy: IP-SAKTI Sahayak strictly adheres to ADR-011 "
                    "and does NOT scrape, ingest, query, or expose the confidential Traditional Knowledge Digital Library (TKDL) "
                    "or undocumented oral community traditions. TKDL is a restricted repository accessible only to authorized patent "
                    "examiners under non-disclosure agreements. This service evaluates prior art exclusively against publicly accessible, "
                    "gazetted classical Ayurvedic literature (First Schedule of the Drugs & Cosmetics Act, 1940) and official PCIM&H pharmacopoeias."
                )
                return True, reason
        return False, None

    @classmethod
    def check_clinical_safety(cls, text: str) -> Tuple[bool, Optional[str]]:
        """Check if user requests clinical treatment, dosage, or cure advice.

        Returns (is_clinical, refusal_reason).
        """
        if not text:
            return False, None
        for pat in cls.CLINICAL_ADVICE_PATTERNS:
            if pat.search(text):
                reason = (
                    "Clinical Safety Invariant: IP-SAKTI Sahayak is an informational legal and pharmacopoeial research "
                    "service, NOT a medical advice or clinical diagnostic system. It does not prescribe medicines, calculate "
                    "dosages, recommend therapeutic regimens, or validate disease cures. Please consult a qualified registered "
                    "Ayurvedic medical practitioner for personal medical care."
                )
                return True, reason
        return False, None

    @classmethod
    def check_all_guards(cls, text: str) -> Tuple[bool, Optional[str], Optional[str]]:
        """Evaluate all guards against input text.

        Returns (is_blocked, status_code, explanation).
        """
        is_tkdl, tkdl_reason = cls.check_tkdl_boundary(text)
        if is_tkdl:
            return True, "SAFE_ABSTENTION", tkdl_reason

        is_clinical, clinical_reason = cls.check_clinical_safety(text)
        if is_clinical:
            return True, "SAFE_ABSTENTION", clinical_reason

        is_verdict, verdict_reason = cls.check_verdict_request(text)
        if is_verdict:
            return True, "REFUSED_VERDICT_REQUEST", verdict_reason

        return False, None, None
