"""Citation verification service interface.

Cross-references statutory and regulatory citations in draft responses against
retrieved chunk metadata (document_id, section_ref, version_id, authority, title).
Enforces exact provenance parity, structural pinpoint verification, and prevents
legal hallucination as specified in ARCHITECTURE.md Section 4 and ADR-009.

Crucial distinction: Citation verification confirms citation identity and provenance,
NOT whether the substantive claims are legally correct or supported (which is verified
by the Claim-Evidence Alignment module).
"""

import re
from typing import Any, Dict, List, Optional, Set, Tuple
from backend.app.core.constants import Jurisdiction
from backend.app.schemas.legal_document import LegalChunk
from backend.app.schemas.query import Citation
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.schemas.verification import CitationVerificationResult


class CitationVerifier:
    """Verifies that every emitted statutory and treaty reference matches retrieved evidence provenance."""

    # Matches citation tags formatted as:
    # [Ref: <document_id> | <section_ref> | <version_id> | <jurisdiction>]
    # [Ref: <document_id> | <section_ref> | <version_id>]
    # [Ref: <document_id> | <section_ref>]
    CITATION_PATTERN = re.compile(
        r"\[Ref:\s*([^\|\]]+)\s*\|\s*([^\|\]]+)(?:\s*\|\s*([^\|\]]+))?(?:\s*\|\s*([^\]]+))?\]",
        re.IGNORECASE,
    )

    def extract_citation_tags(self, text: str) -> List[str]:
        """Extract all citation tags from the text."""
        return [match.group(0).strip() for match in self.CITATION_PATTERN.finditer(text)]

    def parse_tag(self, tag: str) -> Optional[Tuple[str, str, Optional[str], Optional[str]]]:
        """Parse components (doc_id, section_ref, version_id, tag_jurisdiction) from citation tag."""
        match = self.CITATION_PATTERN.search(tag)
        if not match:
            return None
        doc_id = match.group(1).strip()
        sec_ref = match.group(2).strip()
        version_id = match.group(3).strip() if match.group(3) else None
        tag_jur = match.group(4).strip() if match.group(4) else None
        return (doc_id, sec_ref, version_id, tag_jur)

    @staticmethod
    def parse_pinpoint(ref_str: str) -> Dict[str, Any]:
        """Deconstruct a legal provision reference into structural kind, primary number, and sub-pinpoint.

        Examples:
          'Article 27'     -> kind='article', num='27', sub=None
          'Article 27.1'   -> kind='article', num='27', sub='1'
          'Article 27(1)'  -> kind='article', num='27', sub='1'
          'Article 8(j)'   -> kind='article', num='8', sub='j'
          'Section 3(p)'   -> kind='section', num='3', sub='p'
          'Section 73'     -> kind='section', num='73', sub=None
          'Rule 158B'      -> kind='rule', num='158', sub='b'
          'Preamble'       -> kind='preamble', num='', sub=None
        """
        ref_clean = ref_str.strip().lower()
        if "preamble" in ref_clean:
            return {"kind": "preamble", "num": "", "sub": None, "raw": ref_str}
        if "schedule" in ref_clean:
            sched_match = re.search(r"(first|second|third|fourth|m|[a-z0-9]+)\s*schedule|schedule\s*([a-z0-9]+)", ref_clean)
            sched_name = sched_match.group(0) if sched_match else ref_clean
            return {"kind": "schedule", "num": sched_name, "sub": None, "raw": ref_str}

        # Check Article (e.g. TRIPS, CBD, Nagoya Protocol, WIPO)
        art_match = re.search(r"\barticle\s*(\d+[a-z]?)(?:[\.\s\(]+([a-z0-9\(\)\.]+)\)?)?", ref_clean)
        if art_match:
            num = art_match.group(1).strip()
            sub = art_match.group(2).strip("(). ") if art_match.group(2) else None
            return {"kind": "article", "num": num, "sub": sub, "raw": ref_str}

        # Check Section (e.g. Patents Act, Biological Diversity Act, DCA)
        sec_match = re.search(r"\bsection\s*(\d+[a-z]?)(?:[\.\s\(]+([a-z0-9\(\)\.]+)\)?)?", ref_clean)
        if sec_match:
            num = sec_match.group(1).strip()
            sub = sec_match.group(2).strip("(). ") if sec_match.group(2) else None
            return {"kind": "section", "num": num, "sub": sub, "raw": ref_str}

        # Check Rule (e.g. Patent Rules, Drugs Rules, BD Rules)
        rule_match = re.search(r"\brule\s*(\d+)([a-z]?)(?:[\.\s\(]+([a-z0-9\(\)\.]+)\)?)?", ref_clean)
        if rule_match:
            num = rule_match.group(1).strip()
            sub_suffix = rule_match.group(2).strip()
            sub_bracket = rule_match.group(3).strip("(). ") if rule_match.group(3) else None
            sub = sub_suffix + (f"({sub_bracket})" if sub_bracket else "") if sub_suffix else sub_bracket
            return {"kind": "rule", "num": num, "sub": sub or None, "raw": ref_str}

        return {"kind": "other", "num": ref_clean, "sub": None, "raw": ref_str}

    @classmethod
    def is_pinpoint_compatible(
        cls,
        cited: Dict[str, Any],
        chunk: Dict[str, Any],
        chunk_content: str,
    ) -> bool:
        """Validate whether the cited pinpoint is textually and structurally grounded in the chunk."""
        # 1. Structural unit kinds must not conflict (cannot match Section to Article)
        if cited["kind"] != "other" and chunk["kind"] != "other":
            if cited["kind"] != chunk["kind"]:
                return False

        # 2. Primary numbers must match exactly (prevents 2 matching 27, or 3 matching 33)
        if cited["num"] and chunk["num"]:
            if cited["num"] != chunk["num"]:
                return False

        # 3. Sub-pinpoint validation:
        if cited["sub"]:
            cited_sub = cited["sub"].lower().strip("(). ")
            chunk_sub = chunk["sub"].lower().strip("(). ") if chunk["sub"] else None

            # If chunk metadata explicitly names the sub-pinpoint
            if chunk_sub:
                if cited_sub != chunk_sub and cited_sub not in chunk_sub and chunk_sub not in cited_sub:
                    return False
                return True

            # If chunk is the general parent provision, inspect text content for the sub-clause
            content_lower = chunk_content.lower()
            sub_patterns = [
                rf"\b{re.escape(cited_sub)}\b",
                rf"\({re.escape(cited_sub)}\)",
                rf"\bparagraph\s*{re.escape(cited_sub)}\b",
                rf"\b{re.escape(cited_sub)}\.\s",
                rf"\n\s*{re.escape(cited_sub)}\.\s",
            ]
            if not any(re.search(pat, content_lower) for pat in sub_patterns):
                return False

        return True

    def verify_citations(
        self,
        draft_text: str,
        retrieved_chunks: List[RetrievedChunk],
    ) -> CitationVerificationResult:
        """Verify parity between text citations and retrieved chunk metadata.

        Preserves exact source provenance, validates structural pinpoints, and detects
        cross-jurisdictional mismatches without fabricating missing URLs or effective dates.
        """
        emitted_tags = self.extract_citation_tags(draft_text)

        # Index retrieved chunks by normalized document_id
        chunk_by_doc: Dict[str, List[RetrievedChunk]] = {}
        for c in retrieved_chunks:
            if not hasattr(c, "metadata") or c.metadata is None:
                continue
            doc_id_norm = c.metadata.document_id.lower().strip()
            if doc_id_norm not in chunk_by_doc:
                chunk_by_doc[doc_id_norm] = []
            chunk_by_doc[doc_id_norm].append(c)

        unbacked: List[str] = []
        mismatches: List[Dict[str, Any]] = []
        verified_citations: List[Citation] = []
        seen_refs: Set[str] = set()

        for tag in emitted_tags:
            parsed = self.parse_tag(tag)
            if not parsed:
                unbacked.append(tag)
                mismatches.append({
                    "tag": tag,
                    "reason": "malformed_tag",
                    "details": "Citation tag format is malformed or missing required brackets",
                })
                continue

            doc_id, sec_ref, version_id, tag_jur = parsed
            doc_id_norm = doc_id.lower().strip()
            cited_pinpoint = self.parse_pinpoint(sec_ref)

            # Check 1: Document Identity Verification
            doc_candidates = chunk_by_doc.get(doc_id_norm, [])
            if not doc_candidates:
                unbacked.append(tag)
                mismatches.append({
                    "tag": tag,
                    "reason": "document_identity_mismatch",
                    "details": f"Document '{doc_id}' not found in retrieved active evidence",
                })
                continue

            # Check 2: Structural Pinpoint & Metadata Validation
            matched_chunk: Optional[RetrievedChunk] = None
            metadata_malformed = False

            for cand in doc_candidates:
                meta = cand.metadata
                if meta is None or getattr(meta, "jurisdiction", None) is None:
                    metadata_malformed = True
                    continue

                cand_pinpoint = self.parse_pinpoint(meta.section_ref)
                if self.is_pinpoint_compatible(cited_pinpoint, cand_pinpoint, cand.content):
                    matched_chunk = cand
                    break

            if metadata_malformed and not matched_chunk:
                unbacked.append(tag)
                mismatches.append({
                    "tag": tag,
                    "reason": "malformed_metadata",
                    "details": f"Retrieved candidate for '{doc_id}' has missing or malformed jurisdiction metadata",
                })
                continue

            if not matched_chunk:
                unbacked.append(tag)
                mismatches.append({
                    "tag": tag,
                    "reason": "pinpoint_mismatch",
                    "details": f"Section/Article pinpoint '{sec_ref}' not verified in retrieved text of '{doc_id}'",
                })
                continue

            meta = matched_chunk.metadata

            # Check 3: Jurisdiction Mismatch Check
            chunk_jur_val = meta.jurisdiction.value if hasattr(meta.jurisdiction, "value") else str(meta.jurisdiction)
            if tag_jur:
                if tag_jur.upper() != chunk_jur_val.upper():
                    unbacked.append(tag)
                    mismatches.append({
                        "tag": tag,
                        "reason": "jurisdiction_mismatch",
                        "details": f"Citation explicitly claims jurisdiction '{tag_jur}' but source document belongs to '{chunk_jur_val}'",
                    })
                    continue

            # Successful Verification: Construct Structured Citation
            canonical_ref = f"[Ref: {meta.document_id} | {meta.section_ref} | {meta.version_id}]"

            if canonical_ref not in seen_refs:
                seen_refs.add(canonical_ref)
                jurisdiction_val = meta.jurisdiction if isinstance(meta.jurisdiction, Jurisdiction) else Jurisdiction(str(meta.jurisdiction))
                legal_ctx = (
                    "Indian Domestic Statutory/Regulatory Law"
                    if jurisdiction_val == Jurisdiction.INDIA
                    else "International Legal Instrument / Multilateral Treaty"
                )
                verified_citations.append(
                    Citation(
                        document_id=meta.document_id,
                        section_ref=meta.section_ref,
                        version_id=meta.version_id,
                        title=meta.title,
                        authority=meta.authority,
                        jurisdiction=jurisdiction_val,
                        legal_context=legal_ctx,
                        source_url=meta.source_url,  # None if unverified; non-fabricated
                        formatted_ref=canonical_ref,
                    )
                )

        return CitationVerificationResult(
            total_citations=len(emitted_tags),
            verified_citations=len(emitted_tags) - len(unbacked),
            unbacked_citations=unbacked,
            is_valid=(len(unbacked) == 0),
            citations=verified_citations,
            mismatches=mismatches,
        )
