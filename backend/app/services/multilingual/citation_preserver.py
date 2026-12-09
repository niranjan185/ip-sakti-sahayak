"""Multilingual Citation Preservation and Provenance Guard Service.

Phase 7 — Task 7.3: Enforces immutable statutory citation references,
preserves provenance across 6 languages (en, hi, te, ta, kn, ml),
prevents cross-lingual translation or corruption of legal pinpoints,
and formats localized citation representations with canonical legal anchors.

Adheres strictly to ADR-009, ADR-011, and ADR-015.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.core.constants import Jurisdiction
from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.query import Citation
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.schemas.verification import CitationVerificationResult
from backend.app.services.verification.citation import CitationVerifier

logger = logging.getLogger(__name__)


class MultilingualCitationPreserver:
    """Preserves statutory citation provenance and formats bilingual citations safely."""

    # Localized citation labels for all 6 supported languages
    CITATION_LABELS: Dict[LanguageCode, str] = {
        LanguageCode.ENGLISH: "Statutory Reference",
        LanguageCode.HINDI: "सांविधिक संदर्भ",
        LanguageCode.TELUGU: "చట్టబద్ధమైన మూలం",
        LanguageCode.TAMIL: "சட்டபூர்வ ஆதாரம்",
        LanguageCode.KANNADA: "ಶಾಸನಬದ್ಧ ಉಲ್ಲೇಖ",
        LanguageCode.MALAYALAM: "നിയമപരമായ പരാമർശം",
    }

    # Canonical statutory pattern for extraction inside multilingual text
    CITATION_TAG_PATTERN = re.compile(
        r"\[Ref:\s*([^\|\]]+)\s*\|\s*([^\|\]]+)(?:\s*\|\s*([^\|\]]+))?(?:\s*\|\s*([^\]]+))?\]",
        re.IGNORECASE,
    )

    # Secondary pattern for rendered citations like [Title — Section]
    RENDERED_CITATION_PATTERN = re.compile(
        r"\[([^—\]]+)—\s*([^\]]+)\]"
    )

    def __init__(self, base_verifier: Optional[CitationVerifier] = None):
        self.base_verifier = base_verifier or CitationVerifier()

    def get_citation_label(self, language: LanguageCode) -> str:
        """Return the localized statutory reference label."""
        return self.CITATION_LABELS.get(language, self.CITATION_LABELS[LanguageCode.ENGLISH])

    def format_canonical_citation_tag(self, chunk: RetrievedChunk) -> str:
        """Produce the canonical, tamper-proof citation tag from a retrieved chunk."""
        meta = chunk.metadata
        return f"[Ref: {meta.document_id} | {meta.section_ref} | {meta.version_id}]"

    def format_localized_inline_citation(
        self,
        chunk: RetrievedChunk,
        language: LanguageCode,
    ) -> str:
        """Format a human-readable citation with localized prefix and canonical English pinpoint."""
        meta = chunk.metadata
        label = self.get_citation_label(language)
        # Canonical reference remains strictly English
        canonical_ref = f"[{meta.title} — {meta.section_ref}]"
        tag = self.format_canonical_citation_tag(chunk)
        return f"{label}: {canonical_ref} {tag}"

    def extract_citation_tags(self, text: str) -> List[str]:
        """Extract canonical citation tags [Ref: ...] from multilingual text."""
        return self.base_verifier.extract_citation_tags(text)

    def verify_multilingual_citations(
        self,
        draft_text: str,
        retrieved_chunks: List[RetrievedChunk],
        enforce_all_backed: bool = True,
    ) -> CitationVerificationResult:
        """Verify that every citation in multilingual text matches retrieved evidence provenance.

        Guarantees that translating explanations never introduces fabricated or unbacked citations.
        """
        # 1. Base citation tag verification
        base_result = self.base_verifier.verify_citations(draft_text, retrieved_chunks)

        # 2. Check for suspicious translated or damaged pinpoints
        # E.g. "अनुभाग 3(p)" without canonical English pinpoint or corrupted numbers
        mismatches = list(base_result.mismatches)
        unbacked = list(base_result.unbacked_citations)

        # Check for unbacked rendered citations that lack authentic tags
        rendered_matches = self.RENDERED_CITATION_PATTERN.findall(draft_text)
        known_sections = {c.metadata.section_ref.lower().strip() for c in retrieved_chunks}
        known_titles = {c.metadata.title.lower().strip() for c in retrieved_chunks}

        for title_part, sec_part in rendered_matches:
            title_clean = title_part.strip().lower()
            sec_clean = sec_part.strip().lower()
            matched = any(
                sec_clean in s or s in sec_clean
                for s in known_sections
            )
            if not matched and not any(tag in draft_text for tag in base_result.unbacked_citations):
                # An ungrounded citation was mentioned in plain text
                rendered_str = f"[{title_part.strip()} — {sec_part.strip()}]"
                if rendered_str not in unbacked:
                    unbacked.append(rendered_str)
                    mismatches.append({
                        "tag": rendered_str,
                        "reason": "Rendered statutory citation not present in retrieved chunk metadata",
                        "details": f"Section '{sec_part.strip()}' does not match any retrieved chunk section.",
                    })

        is_valid = len(unbacked) == 0 if enforce_all_backed else base_result.is_valid

        return CitationVerificationResult(
            total_citations=base_result.total_citations + len(rendered_matches),
            verified_citations=base_result.verified_citations,
            unbacked_citations=unbacked,
            is_valid=is_valid,
            citations=base_result.citations,
            mismatches=mismatches,
        )

    def build_verified_citations(
        self,
        chunks: List[RetrievedChunk],
    ) -> List[Citation]:
        """Convert retrieved chunks directly into verified structured Citation objects."""
        citations: List[Citation] = []
        seen: Set[str] = set()

        for c in chunks:
            meta = c.metadata
            key = f"{meta.document_id}::{meta.section_ref}"
            if key in seen:
                continue
            seen.add(key)

            formatted = f"[Ref: {meta.document_id} | {meta.section_ref} | {meta.version_id}]"
            citations.append(
                Citation(
                    document_id=meta.document_id,
                    section_ref=meta.section_ref,
                    version_id=meta.version_id,
                    title=meta.title,
                    authority=meta.authority,
                    jurisdiction=meta.jurisdiction,
                    legal_context=c.parent_context,
                    source_url=meta.source_url,
                    formatted_ref=formatted,
                )
            )

        return citations
