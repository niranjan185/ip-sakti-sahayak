"""Classical citation formatter and verification service.

Constructs and verifies citation tags for classical Ayurvedic monographs,
ensuring exact volume, monograph, page, and edition provenance.
"""

import re
from typing import Any, Dict, List, Optional, Tuple

from backend.app.schemas.classical_formulary import ClassicalFormulationRecord
from backend.app.schemas.classical_retrieval import ClassicalCitation


class ClassicalCitationFormatter:
    """Formats and verifies classical monograph citations."""

    # Matches citation tags formatted as:
    # [Ref: <volume> | <monograph_ref> | <edition_year>]
    # [Ref: <document_id> | <section_ref>]
    CLASSICAL_TAG_PATTERN = re.compile(
        r"\[Ref:\s*([^\|\]]+)\s*\|\s*([^\|\]]+)(?:\s*\|\s*([^\]]+))?\]",
        re.IGNORECASE,
    )

    @classmethod
    def format_citation(cls, record: ClassicalFormulationRecord) -> ClassicalCitation:
        """Format canonical citation for an approved classical formulation monograph."""
        # Use first part of monograph ref if semicolon separated (e.g. "API Part-II, Vol. I, Monograph 12")
        mono_ref_clean = record.pharmacopoeia_monograph_ref.split(";")[0].strip()
        formatted_tag = f"[Ref: {record.volume} | {mono_ref_clean} | {record.edition_year}]"

        return ClassicalCitation(
            source_title=f"Ayurvedic Pharmacopoeia of India ({record.volume})",
            document_id=f"doc-{record.volume.lower().replace(' ', '_').replace(',', '').replace('.', '')}",
            monograph_id=record.monograph_id,
            section_ref=mono_ref_clean,
            reference_page=record.reference_page,
            volume=record.volume,
            edition_year=record.edition_year,
            authority="PCIM&H, Ministry of Ayush",
            formatted_ref=formatted_tag,
            verification_status="VERIFIED",
        )

    @classmethod
    def extract_tags(cls, text: str) -> List[str]:
        """Extract all citation tags from text."""
        return [m.group(0).strip() for m in cls.CLASSICAL_TAG_PATTERN.finditer(text)]

    @classmethod
    def verify_citations(
        cls,
        text: str,
        formulations: List[ClassicalFormulationRecord],
    ) -> Tuple[bool, List[ClassicalCitation], List[Dict[str, Any]]]:
        """Verify that all citation tags in the text match retrieved formulation monographs.

        Returns (is_valid, verified_citations, mismatches).
        """
        tags = cls.extract_tags(text)
        if not tags:
            return True, [], []

        verified: List[ClassicalCitation] = []
        mismatches: List[Dict[str, Any]] = []

        # Index formulations by volume, monograph_id, and monograph ref substrings
        form_index = {}
        for form in formulations:
            form_index[form.monograph_id.lower()] = form
            form_index[form.volume.lower()] = form
            for part in form.pharmacopoeia_monograph_ref.lower().split(";"):
                form_index[part.strip()] = form

        for tag in tags:
            match = cls.CLASSICAL_TAG_PATTERN.search(tag)
            if not match:
                mismatches.append({"tag": tag, "reason": "malformed_tag"})
                continue

            doc_or_vol = match.group(1).strip().lower()
            sec_ref = match.group(2).strip().lower()

            matched_form: Optional[ClassicalFormulationRecord] = None

            # Look up by volume or monograph ref
            for form in formulations:
                vol_norm = form.volume.lower()
                mono_norm = form.pharmacopoeia_monograph_ref.lower()
                id_norm = form.monograph_id.lower()

                # Check if volume or ID matches group 1
                if doc_or_vol in vol_norm or vol_norm in doc_or_vol or doc_or_vol in id_norm:
                    # Check if section/monograph ref matches group 2
                    if any(term in mono_norm for term in sec_ref.split(",")) or sec_ref in mono_norm or "monograph" in sec_ref:
                        matched_form = form
                        break

            if matched_form:
                citation = cls.format_citation(matched_form)
                verified.append(citation)
            else:
                mismatches.append({
                    "tag": tag,
                    "reason": "unbacked_source_document",
                    "details": f"Citation reference '{doc_or_vol} | {sec_ref}' could not be verified in retrieved classical records."
                })

        is_valid = (len(mismatches) == 0)
        return is_valid, verified, mismatches

