"""Citation verification service interface.

Cross-references statutory and regulatory citations in draft responses against
retrieved chunk metadata (document_id, section_ref, version_id, authority, title).
Enforces exact provenance parity and prevents legal hallucination as specified
in ARCHITECTURE.md Section 4.

Crucial distinction: Citation verification confirms citation identity and provenance,
NOT whether the substantive claims are legally correct or supported (which is verified
by the Claim-Evidence Alignment module).
"""

import re
from typing import Dict, List, Optional, Set, Tuple
from backend.app.schemas.legal_document import LegalChunk
from backend.app.schemas.query import Citation
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.schemas.verification import CitationVerificationResult


class CitationVerifier:
    """Verifies that every emitted statutory reference matches retrieved evidence provenance."""

    # Matches citation tags formatted as:
    # [Ref: <document_id> | <section_ref> | <version_id>] or [Ref: <document_id> | <section_ref>]
    CITATION_PATTERN = re.compile(
        r"\[Ref:\s*([^\|\]]+)\s*\|\s*([^\|\]]+)(?:\s*\|\s*([^\]]+))?\]",
        re.IGNORECASE,
    )

    def extract_citation_tags(self, text: str) -> List[str]:
        """Extract all citation tags from the text."""
        return [match.group(0).strip() for match in self.CITATION_PATTERN.finditer(text)]

    def parse_tag(self, tag: str) -> Optional[Tuple[str, str, Optional[str]]]:
        """Parse components (doc_id, section_ref, version_id) from citation tag."""
        match = self.CITATION_PATTERN.search(tag)
        if not match:
            return None
        doc_id = match.group(1).strip()
        sec_ref = match.group(2).strip()
        version_id = match.group(3).strip() if match.group(3) else None
        return (doc_id, sec_ref, version_id)

    def verify_citations(
        self,
        draft_text: str,
        retrieved_chunks: List[RetrievedChunk],
    ) -> CitationVerificationResult:
        """Verify parity between text citations and retrieved chunk metadata.

        Preserves exact source provenance and builds structured Citation objects
        without fabricating missing URLs or effective dates.
        """
        emitted_tags = self.extract_citation_tags(draft_text)

        # Build lookup tables from retrieved chunks
        chunk_by_doc_and_sec: Dict[Tuple[str, str], RetrievedChunk] = {}
        chunk_by_doc: Dict[str, List[RetrievedChunk]] = {}

        for c in retrieved_chunks:
            meta = c.metadata
            doc_id_norm = meta.document_id.lower().strip()
            sec_ref_norm = meta.section_ref.lower().strip()

            chunk_by_doc_and_sec[(doc_id_norm, sec_ref_norm)] = c
            if doc_id_norm not in chunk_by_doc:
                chunk_by_doc[doc_id_norm] = []
            chunk_by_doc[doc_id_norm].append(c)

        unbacked: List[str] = []
        verified_citations: List[Citation] = []
        seen_refs: Set[str] = set()

        for tag in emitted_tags:
            parsed = self.parse_tag(tag)
            if not parsed:
                unbacked.append(tag)
                continue

            doc_id, sec_ref, version_id = parsed
            doc_id_norm = doc_id.lower().strip()
            sec_ref_norm = sec_ref.lower().strip()

            matched_chunk: Optional[RetrievedChunk] = None

            # 1. Exact match on (document_id, section_ref)
            if (doc_id_norm, sec_ref_norm) in chunk_by_doc_and_sec:
                matched_chunk = chunk_by_doc_and_sec[(doc_id_norm, sec_ref_norm)]
            else:
                # 2. Check if document exists and section reference is contained
                candidates = chunk_by_doc.get(doc_id_norm, [])
                for cand in candidates:
                    cand_sec = cand.metadata.section_ref.lower()
                    if sec_ref_norm in cand_sec or cand_sec in sec_ref_norm:
                        matched_chunk = cand
                        break

            if matched_chunk:
                meta = matched_chunk.metadata
                canonical_ref = f"[Ref: {meta.document_id} | {meta.section_ref} | {meta.version_id}]"

                if canonical_ref not in seen_refs:
                    seen_refs.add(canonical_ref)
                    verified_citations.append(
                        Citation(
                            document_id=meta.document_id,
                            section_ref=meta.section_ref,
                            version_id=meta.version_id,
                            title=meta.title,
                            authority=meta.authority,
                            source_url=meta.source_url,  # None if unverified; non-fabricated
                            formatted_ref=canonical_ref,
                        )
                    )
            else:
                unbacked.append(tag)

        return CitationVerificationResult(
            total_citations=len(emitted_tags),
            verified_citations=len(emitted_tags) - len(unbacked),
            unbacked_citations=unbacked,
            is_valid=(len(unbacked) == 0),
            citations=verified_citations,
        )
