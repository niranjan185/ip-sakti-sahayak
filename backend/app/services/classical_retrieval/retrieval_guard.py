"""Retrieval guards and knowledge boundary enforcement for classical retrieval.

Enforces ADR-011 and Task 4.3 non-negotiable boundaries:
1. TKDL Exclusion Guard: Strict rejection of TKDL, confidential databases, and uncodified tribal knowledge.
2. Clinical Safety Guard: Strict rejection of personalized medical advice, treatment prescriptions, and cure claims.
3. Strict Partition Guard: Ensures classical retrieval operates strictly against the classical formulary corpus, never querying ayurveda_legal_corpus or falling back to legal chunks.
4. Non-Exhaustiveness Guard: Explicit disclosure that the corpus currently contains 7 verified public monographs.
"""

import re
from typing import Optional, Tuple


class ClassicalRetrievalGuard:
    """Enforces safety, knowledge boundaries, and partition isolation."""

    # Patterns indicating requests for confidential or restricted traditional knowledge
    TKDL_RESTRICTED_PATTERNS = [
        re.compile(r"\b(tkdl|traditional\s+knowledge\s+digital\s+library)\b", re.IGNORECASE),
        re.compile(r"\b(confidential\s+(?:database|repository|records?|access))\b", re.IGNORECASE),
        re.compile(r"\b(examiner\s+portal|nda\s+protected|restricted\s+prior[\s-]art)\b", re.IGNORECASE),
        re.compile(r"\b(uncodified|undocumented|oral\s+tradition|secret\s+formula|tribal\s+healer|folklore\s+secret)\b", re.IGNORECASE),
        re.compile(r"\b(scrape\s+tkdl|download\s+tkdl|access\s+tkdl)\b", re.IGNORECASE),
    ]

    # Patterns indicating requests for personalized treatment, diagnosis, or disease cures
    CLINICAL_ADVICE_PATTERNS = [
        re.compile(r"\b(?:prescribe|prescription)\b", re.IGNORECASE),
        re.compile(r"\b(?:diagnose|diagnosis)\b", re.IGNORECASE),
        re.compile(r"\bhow\s+much\s+(?:should|do)\s+i\s+take\b", re.IGNORECASE),
        re.compile(r"\bwhat\s+(?:is|would\s+be)\s+my\s+(?:daily\s+)?dosage\b", re.IGNORECASE),
        re.compile(r"\b(?:cure|cures|curing)\s+(?:my\s+)?(?:cancer|diabetes|hiv|aids|hypertension|covid|tumor|heart\s+disease)\b", re.IGNORECASE),
        re.compile(r"\bcan\s+(?:triphala|trikatu|brahmi|sitopaladi|sudarshana|hingwashtaka|pashanabhedadi)\s+cure\b", re.IGNORECASE),
        re.compile(r"\brecommend\s+(?:a\s+treatment|a\s+cure|medicine\s+for\s+my|treatment)\b", re.IGNORECASE),
        re.compile(r"\btreat\s+my\s+(?:illness|disease|condition|symptom)\b", re.IGNORECASE),
    ]

    # Patterns indicating statutory legal inquiries that belong to ayurveda_legal_corpus
    STATUTORY_LEGAL_PATTERNS = [
        re.compile(r"\b(?:section\s+\d+[a-z]?|article\s+\d+|rule\s+\d+[a-z]?)\b", re.IGNORECASE),
        re.compile(r"\b(?:patents?\s+act|biological\s+diversity\s+act|patent\s+application|patentability\s+under)\b", re.IGNORECASE),
    ]

    @classmethod
    def check_statutory_legal_boundary(cls, query: str) -> Tuple[bool, Optional[str]]:
        """Check if query is asking for statutory legal provisions belonging to ayurveda_legal_corpus.

        Returns (is_legal, explanation).
        """
        for pat in cls.STATUTORY_LEGAL_PATTERNS:
            if pat.search(query):
                reason = (
                    "Statutory Legal Boundary: This endpoint retrieves classical Ayurvedic formulation monographs "
                    "and pharmacopoeial evidence from 'ayurveda_classical_formulary_corpus'. Statutory legal inquiries "
                    "concerning the Patents Act, 1970 or Biological Diversity Act, 2002 must be directed to the legal "
                    "retrieval endpoint ('/api/v1/query'). The classical retrieval endpoint strictly preserves partition "
                    "isolation and does not retrieve from 'ayurveda_legal_corpus'."
                )
                return True, reason
        return False, None

    # Out of scope queries completely outside classical formulations and traditional knowledge
    OUT_OF_SCOPE_PATTERNS = [
        re.compile(r"\b(income\s+tax|gst\s+return|motor\s+vehicle|traffic|homicide|murder|divorce|crypto|bitcoin|stock\s+market)\b", re.IGNORECASE),
    ]

    @classmethod
    def check_tkdl_boundary(cls, query: str) -> Tuple[bool, Optional[str]]:
        """Check if query requests restricted TKDL or confidential community-held knowledge.

        Returns (is_restricted, rejection_reason).
        """
        for pat in cls.TKDL_RESTRICTED_PATTERNS:
            if pat.search(query):
                reason = (
                    "Strict Traditional Knowledge Protection Policy: IP-SAKTI Sahayak strictly adheres to ADR-011 "
                    "and does NOT scrape, ingest, query, or expose the confidential Traditional Knowledge Digital Library (TKDL) "
                    "or undocumented oral community traditions. TKDL is a restricted repository accessible only to authorized patent "
                    "examiners under non-disclosure agreements. This service retrieves exclusively from publicly accessible, gazetted "
                    "classical Ayurvedic literature (First Schedule of the Drugs & Cosmetics Act, 1940) and official PCIM&H pharmacopoeias."
                )
                return True, reason
        return False, None

    @classmethod
    def check_clinical_safety(cls, query: str) -> Tuple[bool, Optional[str]]:
        """Check if query requests personalized medical advice, prescription, or disease cure.

        Returns (is_clinical, rejection_reason).
        """
        for pat in cls.CLINICAL_ADVICE_PATTERNS:
            if pat.search(query):
                reason = (
                    "Clinical Safety Invariant: IP-SAKTI Sahayak is an informational legal and pharmacopoeial retrieval "
                    "service, NOT a medical advice or clinical diagnostic system. It does not prescribe medicines, calculate "
                    "personalized patient dosages, recommend therapeutic treatment plans, or validate disease cure claims. "
                    "Classical textual indications (Roga Rogadhikara) represent historical pharmacopoeial evidence, not contemporary "
                    "clinical efficacy or treatment guarantees. Please consult a qualified registered Ayurvedic medical practitioner "
                    "for personal medical advice."
                )
                return True, reason
        return False, None

    @classmethod
    def check_out_of_scope(cls, query: str) -> Tuple[bool, Optional[str]]:
        """Check if query is entirely outside the domain of classical formulations."""
        for pat in cls.OUT_OF_SCOPE_PATTERNS:
            if pat.search(query):
                reason = "Inquiry falls outside the domain of classical Ayurvedic formulations and pharmacopoeial evidence."
                return True, reason
        return False, None
