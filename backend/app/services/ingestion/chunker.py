"""Statutory structural document chunker.

Parses extracted legal document text along statutory structural boundaries:
- Acts: Chapter -> Section -> Subsection -> Clause -> Proviso / Explanation.
- Rules: Part -> Rule -> Sub-rule -> Clause.
- Schedules and Forms where reliably identifiable.
- Ambiguous / narrative documents: Preserves text units and flags for manual review.

Preserves exact source text, page provenance, parent context, and full 16-field
metadata provenance according to ARCHITECTURE.md and ADR-004.
"""

from datetime import date, datetime
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.core.constants import DocumentType, Jurisdiction, LegalStatus
from backend.app.schemas.legal_document import (
    ExtractedDocument,
    ExtractedPage,
    LegalChunk,
    LegalDocumentChunkMetadata,
)

logger = logging.getLogger(__name__)


class StructuralLegalChunker:
    """Hierarchical structural chunker for Indian legal acts, rules, and gazettes."""

    # Regex patterns for Acts
    CHAPTER_PATTERN = re.compile(
        r"(?:^|\n)\s*(CHAPTER\s+[IVXLCDM\d]+[^\n]*)\n+([A-Z\s,–—\-]{3,100})(?=\n|$)",
        re.MULTILINE,
    )
    # Section pattern: e.g. "3. What are not inventions.—" or "\n 3. Definitions.—"
    # Negative lookahead prevents matching footnote lines like "1. Ins. by" or "2. Subs. by"
    SECTION_HEADER_PATTERN = re.compile(
        r"(?:^|\n)\s*(\d+[A-Z]?)\.\s+([A-Z][^\n\—\-]{2,120}?)(?:[\—\-\.]\s*|\n)(?!\s*(?:Ins\.|Subs\.|Omitted\s+by|Added\s+by|The\s+words|The\s+proviso|Clause|Sub-clause))",
        re.MULTILINE,
    )
    # Subsections: e.g. "(1)", "(2A)"
    SUBSECTION_PATTERN = re.compile(r"(?:^|\n)\s*\(([0-9]+[A-Z]?)\)\s+([^\n]+)", re.MULTILINE)
    # Clauses: e.g. "(a)", "(p)"
    CLAUSE_PATTERN = re.compile(r"(?:^|\n)\s*\(([a-z]+)\)\s+([^\n]+)", re.MULTILINE)
    # Proviso pattern
    PROVISO_PATTERN = re.compile(
        r"(Provided\s+(?:further\s+|also\s+)?that[\s\S]*?)(?=(?:Provided\s+(?:further\s+|also\s+)?that|\([0-9a-z]+\)|\Z))",
        re.IGNORECASE,
    )
    # Explanation pattern
    EXPLANATION_PATTERN = re.compile(
        r"(Explanation(?:\s*\d+)?\.?[\s\S]*?)(?=(?:\([0-9a-z]+\)|\n\s*\d+[A-Z]?\.|\Z))",
        re.IGNORECASE,
    )

    # Regex patterns for Rules
    PART_PATTERN = re.compile(
        r"(?:^|\n)\s*(PART\s+[IVXLCDM\d]+[^\n]*)\n+([A-Z\s,–—\-]{3,100})(?=\n|$)",
        re.MULTILINE | re.IGNORECASE,
    )
    RULE_HEADER_PATTERN = re.compile(
        r"(?:^|\n)[ \t]*(?:\d+\[[ \t]*|['\"`\u201c\u2018][ \t]*)?(\d+[A-Z]?)\.[ \t]+([A-Z][^\n\—\-]{2,120}?)(?:[\—\-\.]\s*|\n)",
        re.MULTILINE,
    )
    FOOTNOTE_ENTRY_PATTERN = re.compile(
        r"^(?:Ins\.?|Subs\.?,?|Substituted|Inserted|Added|Omitted|Re-?numbered|The\s+words?|Vide|Earlier)\b",
        re.IGNORECASE,
    )

    # Schedules and Forms
    SCHEDULE_PATTERN = re.compile(
        r"(?:^|\n)\s*['\"`]?\s*\d*\[?\s*(THE\s+(?:FIRST|SECOND|THIRD|FOURTH|FIFTH|[IVXLCDM\d]+)\s+SCHEDULE)\b(?:\s*\[?([Ss]ee\s+section[^\n]*))?",
    )
    FORM_PATTERN = re.compile(
        r"(?:^|\n)\s*(FORM\s+[A-Z\d\-]+|प्ररूप\s+[A-Z\d\-]+)[^\n]*\n*([^\n]*)",
        re.MULTILINE | re.IGNORECASE,
    )

    # International Treaty & Convention Patterns
    TREATY_ARTICLE_PATTERN = re.compile(
        r"(?:^|\n)[ \t]*(?:ARTICLE|Article|article)[ \t\r\n]+(\d+[A-Z]?)[ \t]*[\.\:\-\—]?[ \t\r\n]+([A-Z][A-Za-z0-9\s,\–\—\-\(\)\/]{1,100})(?=\n|$)",
        re.MULTILINE,
    )
    TREATY_PART_PATTERN = re.compile(
        r"(?:^|\n)[ \t]*(PART\s+[IVXLCDM\d]+[^\n]*|SECTION\s+\d+[^\n]*|ANNEX[^\n]*)",
        re.IGNORECASE | re.MULTILINE,
    )

    def __init__(
        self,
        manifest_path: Optional[str] = None,
        max_chunk_chars: int = 2500,
        overlap_chars: int = 150,
    ):
        """Initialize chunker with corpus manifest metadata."""
        self.manifest_path = Path(manifest_path) if manifest_path else Path("data/corpus_manifest.json")
        self.max_chunk_chars = max_chunk_chars
        self.overlap_chars = overlap_chars
        self._manifest_cache: Optional[Dict[str, Any]] = None

    @property
    def manifest(self) -> Dict[str, Any]:
        """Lazy loader for corpus manifest."""
        if self._manifest_cache is None:
            if self.manifest_path.exists():
                with open(self.manifest_path, "r", encoding="utf-8") as f:
                    self._manifest_cache = json.load(f)
            else:
                self._manifest_cache = {"documents": []}
        return self._manifest_cache

    def get_manifest_entry(self, source_filename: str) -> Optional[Dict[str, Any]]:
        """Find manifest record for a given source PDF filename or document ID."""
        for doc in self.manifest.get("documents", []):
            if doc.get("original_filename") == source_filename or doc.get("document_id") == source_filename:
                return doc
        return None

    @staticmethod
    def is_devanagari_text(text: str) -> bool:
        """Detect whether text contains predominantly Hindi/Devanagari characters."""
        devanagari_chars = sum(1 for c in text if "\u0900" <= c <= "\u097f")
        return devanagari_chars > 30

    @staticmethod
    def strip_footnote_blocks(page_text: str) -> Tuple[str, List[str]]:
        """Separate bottom-of-page statutory footnotes from substantive provision text."""
        lines = page_text.split("\n")
        body_lines = []
        footnote_lines = []
        in_footnote_section = False

        footnote_start_re = re.compile(
            r"^\s*\d+\.\s+(?:Ins\.|Subs\.|Omitted|Added|The\s+words|The\s+proviso|See\s+|Clause|Sub-clause)"
        )

        for line in lines:
            if footnote_start_re.match(line):
                in_footnote_section = True
            if in_footnote_section:
                footnote_lines.append(line)
            else:
                body_lines.append(line)

        return "\n".join(body_lines), footnote_lines

    def build_page_offset_map(self, pages: List[ExtractedPage]) -> Tuple[str, List[Tuple[int, int, int]]]:
        """Concatenate page texts while recording exact character offset ranges per page.

        Returns:
            Tuple of (full_concatenated_text, list of (start_char, end_char, page_number)).
        """
        full_text = ""
        offset_map: List[Tuple[int, int, int]] = []

        for p in pages:
            clean_body, _ = self.strip_footnote_blocks(p.text)
            start_pos = len(full_text)
            full_text += clean_body + "\n\n"
            end_pos = len(full_text)
            offset_map.append((start_pos, end_pos, p.page_number))

        return full_text, offset_map

    def resolve_page_range(
        self,
        start_idx: int,
        end_idx: int,
        offset_map: List[Tuple[int, int, int]],
    ) -> Tuple[int, int]:
        """Determine 1-indexed (start_page, end_page) for character offset range."""
        start_page = 1
        end_page = 1

        for s, e, p_num in offset_map:
            if s <= start_idx < e:
                start_page = p_num
            if s <= end_idx <= e or (s < end_idx and end_pos_matches(s, e, end_idx)):
                end_page = p_num

        if end_page < start_page:
            end_page = start_page

        return start_page, end_page

    def create_metadata_envelope(
        self,
        manifest_doc: Dict[str, Any],
        section_ref: str,
        applicable_domains: Optional[List[str]] = None,
    ) -> LegalDocumentChunkMetadata:
        """Construct the exact 16-field LegalDocumentChunkMetadata envelope."""
        doc_id = manifest_doc.get("document_id", "doc-unknown")
        title = manifest_doc.get("canonical_title") or manifest_doc.get("original_filename", "Untitled")
        authority = manifest_doc.get("source_provenance") or manifest_doc.get("issuing_authority") or "Government of India"

        # Determine jurisdiction enum
        raw_jurisdiction = manifest_doc.get("jurisdiction", "INDIA")
        if raw_jurisdiction == "INTERNATIONAL" or raw_jurisdiction == Jurisdiction.INTERNATIONAL:
            jurisdiction = Jurisdiction.INTERNATIONAL
        else:
            jurisdiction = Jurisdiction.INDIA

        # Determine document type enum
        raw_type = manifest_doc.get("document_type", "Statute").lower()
        if "rule" in raw_type:
            doc_type = DocumentType.RULE
        elif "regulation" in raw_type:
            doc_type = DocumentType.REGULATION
        elif "notification" in raw_type:
            doc_type = DocumentType.NOTIFICATION
        elif "guideline" in raw_type:
            doc_type = DocumentType.GUIDELINE
        elif "treaty" in raw_type or "protocol" in raw_type or "convention" in raw_type or "international" in raw_type:
            doc_type = DocumentType.TREATY
        elif "directive" in raw_type:
            doc_type = DocumentType.REGULATION
        else:
            doc_type = DocumentType.STATUTE

        # Parse publication date if valid ISO format
        pub_date_str = manifest_doc.get("publication_or_amendment_date")
        eff_from: Optional[date] = None
        if pub_date_str:
            try:
                eff_from = datetime.strptime(pub_date_str, "%Y-%m-%d").date()
            except ValueError:
                eff_from = None

        # Build domain list
        if applicable_domains:
            domains = applicable_domains
        elif jurisdiction == Jurisdiction.INTERNATIONAL:
            domains = ["International Law", "IPR", "TRIPS", "Traditional Knowledge", "Access and Benefit-Sharing", "Genetic Resources"]
        else:
            domains = ["IPR", "Ayurveda", "Traditional Knowledge", "Regulatory"]

        orig_fn = manifest_doc.get("original_filename")
        if orig_fn:
            if jurisdiction == Jurisdiction.INTERNATIONAL:
                source_snapshot = f"data/raw/international/{orig_fn}"
            else:
                source_snapshot = f"databases/{orig_fn}"
        else:
            source_snapshot = None

        snapshot_hash = manifest_doc.get("sha256") or manifest_doc.get("snapshot_hash")
        source_url = manifest_doc.get("source_url")

        return LegalDocumentChunkMetadata(
            document_id=doc_id,
            version_id=f"{doc_id}-v1",
            parent_version_id=None,
            title=title,
            authority=authority,
            jurisdiction=jurisdiction,
            document_type=doc_type,
            section_ref=section_ref,
            effective_from=eff_from,
            effective_until=None,
            status=LegalStatus.ACTIVE,
            source_url=source_url,
            source_snapshot=source_snapshot,
            snapshot_hash=snapshot_hash,
            retrieval_date=date.today(),
            applicable_domain=domains,
        )

    def generate_unique_chunk_id(self, base_id: str, used_ids: Set[str]) -> str:
        """Guarantee 100% chunk ID uniqueness within a document."""
        if base_id not in used_ids:
            used_ids.add(base_id)
            return base_id

        counter = 2
        candidate = f"{base_id}-{counter}"
        while candidate in used_ids:
            counter += 1
            candidate = f"{base_id}-{counter}"

        used_ids.add(candidate)
        return candidate

    def parse_act_document(
        self,
        extracted_doc: ExtractedDocument,
        manifest_doc: Dict[str, Any],
    ) -> List[LegalChunk]:
        """Parse statutory Act into Chapter -> Section -> Subsection -> Clause hierarchy."""
        doc_title = manifest_doc.get("canonical_title") or extracted_doc.source_filename
        doc_id = manifest_doc.get("document_id")
        full_text, offset_map = self.build_page_offset_map(extracted_doc.pages)
        used_ids: Set[str] = set()

        # Detect start of substantive sections (skip preliminary TOC/Arrangement of Sections)
        substantive_start = 0
        act_header_match = re.search(
            r"(?:ACT\s+NO\.\s+\d+\s+OF\s+\d+|An\s+Act\s+to\s+amend|BE\s+it\s+enacted\s+by\s+Parliament)",
            full_text,
            re.IGNORECASE,
        )
        if act_header_match:
            substantive_start = act_header_match.start()

        # Find all Chapter markers
        chapters: List[Tuple[int, str]] = []
        for ch_match in self.CHAPTER_PATTERN.finditer(full_text[substantive_start:]):
            ch_num = ch_match.group(1).strip()
            ch_title = " ".join(ch_match.group(2).split())
            chapters.append((substantive_start + ch_match.start(), f"{ch_num}: {ch_title}"))

        # Find Schedules at end of Act
        schedules: List[Tuple[int, str]] = []
        for sched_match in self.SCHEDULE_PATTERN.finditer(full_text[substantive_start:]):
            sched_name = sched_match.group(1).strip()
            sched_desc = sched_match.group(2).strip("[] \t\r\n") if sched_match.group(2) else ""
            title_str = f"{sched_name} ({sched_desc})" if sched_desc else sched_name
            schedules.append((substantive_start + sched_match.start(), title_str))

        # Find all Section headers
        section_matches = list(self.SECTION_HEADER_PATTERN.finditer(full_text[substantive_start:]))
        chunks: List[LegalChunk] = []

        if not section_matches:
            # Fallback if standard section headers are not detected
            return self.parse_unstructured_document(extracted_doc, manifest_doc)

        # Process Schedules first if identifiable as distinct terminal sections
        first_schedule_idx = schedules[0][0] if schedules else len(full_text)

        for i, match in enumerate(section_matches):
            sec_start = substantive_start + match.start()
            if sec_start >= first_schedule_idx:
                # Text belongs to statutory schedules at the end
                break

            sec_end = substantive_start + section_matches[i + 1].start() if (i + 1 < len(section_matches) and substantive_start + section_matches[i + 1].start() < first_schedule_idx) else first_schedule_idx

            sec_num = match.group(1).strip()
            sec_title = " ".join(match.group(2).split())
            sec_text = full_text[sec_start:sec_end].strip()

            # Identify current chapter context
            current_chapter = "General Provisions"
            for ch_pos, ch_name in chapters:
                if ch_pos <= sec_start:
                    current_chapter = ch_name

            page_start, page_end = self.resolve_page_range(sec_start, sec_end, offset_map)
            parent_context = f"[{doc_title} > {current_chapter} > Section {sec_num} ({sec_title})]"

            # Check for substantive clauses (e.g. Section 3 in Patents Act)
            clauses = list(self.CLAUSE_PATTERN.finditer(sec_text))

            if len(clauses) >= 4 and len(sec_text) > 1000:
                # Create main section overview chunk
                intro_text = sec_text[: clauses[0].start()].strip()
                if intro_text:
                    meta = self.create_metadata_envelope(manifest_doc, section_ref=f"Section {sec_num}")
                    cid = self.generate_unique_chunk_id(f"{doc_id}-sec-{sec_num.lower()}-intro", used_ids)
                    chunks.append(
                        LegalChunk(
                            chunk_id=cid,
                            content=intro_text,
                            parent_context=parent_context,
                            structure_type="Section",
                            page_start=page_start,
                            page_end=page_end,
                            is_ambiguous_structure=False,
                            notes=None,
                            metadata=meta,
                        )
                    )

                # Create discrete clause chunks
                for c_idx, c_match in enumerate(clauses):
                    c_start = c_match.start()
                    c_end = clauses[c_idx + 1].start() if (c_idx + 1 < len(clauses)) else len(sec_text)
                    clause_letter = c_match.group(1).strip()
                    clause_text = sec_text[c_start:c_end].strip()

                    clause_meta = self.create_metadata_envelope(
                        manifest_doc,
                        section_ref=f"Section {sec_num}({clause_letter})",
                    )
                    cid = self.generate_unique_chunk_id(f"{doc_id}-sec-{sec_num.lower()}-{clause_letter}", used_ids)
                    chunks.append(
                        LegalChunk(
                            chunk_id=cid,
                            content=clause_text,
                            parent_context=f"[{doc_title} > {current_chapter} > Section {sec_num} > ({clause_letter})]",
                            structure_type="Clause",
                            page_start=page_start,
                            page_end=page_end,
                            is_ambiguous_structure=False,
                            notes=None,
                            metadata=clause_meta,
                        )
                    )
            else:
                # Standard Section Chunk
                meta = self.create_metadata_envelope(manifest_doc, section_ref=f"Section {sec_num}")
                cid = self.generate_unique_chunk_id(f"{doc_id}-sec-{sec_num.lower()}", used_ids)
                chunks.append(
                    LegalChunk(
                        chunk_id=cid,
                        content=sec_text,
                        parent_context=parent_context,
                        structure_type="Section",
                        page_start=page_start,
                        page_end=page_end,
                        is_ambiguous_structure=False,
                        notes=None,
                        metadata=meta,
                    )
                )

        # Parse Schedules if present at end of Act
        for s_idx, (s_start, s_title) in enumerate(schedules):
            s_end = schedules[s_idx + 1][0] if s_idx + 1 < len(schedules) else len(full_text)
            sched_text = full_text[s_start:s_end].strip()
            p_start, p_end = self.resolve_page_range(s_start, s_end, offset_map)

            meta = self.create_metadata_envelope(manifest_doc, section_ref=s_title.split("(")[0].strip())
            cid = self.generate_unique_chunk_id(f"{doc_id}-sched-{s_idx + 1}", used_ids)
            chunks.append(
                LegalChunk(
                    chunk_id=cid,
                    content=sched_text,
                    parent_context=f"[{doc_title} > {s_title}]",
                    structure_type="Schedule",
                    page_start=p_start,
                    page_end=p_end,
                    is_ambiguous_structure=False,
                    notes="Statutory Schedule",
                    metadata=meta,
                )
            )

        return chunks

    def parse_rules_document(
        self,
        extracted_doc: ExtractedDocument,
        manifest_doc: Dict[str, Any],
    ) -> List[LegalChunk]:
        """Parse regulatory Rules document into Part -> Rule -> Sub-rule hierarchy."""
        doc_title = manifest_doc.get("canonical_title") or extracted_doc.source_filename
        doc_id = manifest_doc.get("document_id")
        chunks: List[LegalChunk] = []
        used_ids: Set[str] = set()

        # Group pages by language (for bilingual gazette notifications)
        pages_by_lang: Dict[str, List[ExtractedPage]] = {"hi": [], "en": []}
        for p in extracted_doc.pages:
            lang = "hi" if self.is_devanagari_text(p.text) else "en"
            pages_by_lang[lang].append(p)

        # Process each language stream separately to prevent conflation
        for lang, lang_pages in pages_by_lang.items():
            if not lang_pages:
                continue

            full_text, offset_map = self.build_page_offset_map(lang_pages)
            if not full_text.strip():
                continue

            # Identify Parts
            parts: List[Tuple[int, str]] = []
            for part_match in self.PART_PATTERN.finditer(full_text):
                part_num = part_match.group(1).strip()
                part_title = " ".join(part_match.group(2).split())
                parts.append((part_match.start(), f"{part_num}: {part_title}"))

            # Identify Rules while filtering out footnote-appendix entries and non-rule table lines
            raw_matches = list(self.RULE_HEADER_PATTERN.finditer(full_text))
            rule_matches = []
            footnote_section_pos: Optional[int] = None
            fn_marker = re.search(
                r"(?:^|\n)[ \t]*\d+\.[ \t\n]*(?:Ins\.?|Subs\.?,?|Added|Omitted)\s+by\s+(?:G\.S\.R\.|S\.O\.|Notification)",
                full_text,
                re.IGNORECASE | re.MULTILINE,
            )
            # Only treat as terminal footnote appendix if it occurs in the latter half of a long document
            if fn_marker and len(full_text) > 50000 and fn_marker.start() > int(len(full_text) * 0.70):
                footnote_section_pos = fn_marker.start()

            for m in raw_matches:
                if footnote_section_pos is not None and m.start() >= footnote_section_pos:
                    continue
                r_num = m.group(1).strip()
                r_title = " ".join(m.group(2).split())
                line_snippet = full_text[m.start() : m.end() + 120]
                if self.FOOTNOTE_ENTRY_PATTERN.match(r_title):
                    continue
                if re.search(r"\b(?:by\s+G\.S\.R\.|by\s+S\.O\.|by\s+Notification|w\.e\.f\.)\b", line_snippet, re.IGNORECASE):
                    # Allow authentic amending gazette rules like "2. In the said rules..."
                    if not re.search(r"\b(?:in\s+the\s+said\s+rules|for\s+rule|after\s+rule)\b", line_snippet, re.IGNORECASE):
                        continue
                rule_matches.append(m)

            if not rule_matches:
                # Fallback to structured text block
                sub_chunks = self.parse_unstructured_document(
                    ExtractedDocument(
                        document_id=extracted_doc.document_id,
                        source_filename=extracted_doc.source_filename,
                        file_path=extracted_doc.file_path,
                        file_hash_sha256=extracted_doc.file_hash_sha256,
                        total_pages=len(lang_pages),
                        pages_extracted=len(lang_pages),
                        pages_requiring_ocr=[],
                        ocr_needed=False,
                        total_characters=sum(p.char_count for p in lang_pages),
                        total_words=sum(p.word_count for p in lang_pages),
                        extraction_status="extracted",
                        pages=lang_pages,
                    ),
                    manifest_doc,
                )
                for sc in sub_chunks:
                    sc.notes = f"Language: {lang}. Ambiguous rule numbering; preserved as structural text block."
                    sc.chunk_id = self.generate_unique_chunk_id(f"{doc_id}-{lang}-{sc.chunk_id}", used_ids)
                chunks.extend(sub_chunks)
                continue

            for i, match in enumerate(rule_matches):
                r_start = match.start()
                r_end = rule_matches[i + 1].start() if (i + 1 < len(rule_matches)) else len(full_text)

                rule_num = match.group(1).strip()
                rule_title = " ".join(match.group(2).split())
                rule_text = full_text[r_start:r_end].strip()

                current_part = "General Rules"
                for p_pos, p_name in parts:
                    if p_pos <= r_start:
                        current_part = p_name

                page_start, page_end = self.resolve_page_range(r_start, r_end, offset_map)
                parent_context = f"[{doc_title} > {current_part} > Rule {rule_num} ({rule_title})]"

                meta = self.create_metadata_envelope(
                    manifest_doc,
                    section_ref=f"Rule {rule_num}",
                )
                cid = self.generate_unique_chunk_id(f"{doc_id}-{lang}-rule-{rule_num.lower()}", used_ids)
                chunks.append(
                    LegalChunk(
                        chunk_id=cid,
                        content=rule_text,
                        parent_context=parent_context,
                        structure_type="Rule",
                        page_start=page_start,
                        page_end=page_end,
                        is_ambiguous_structure=False,
                        notes=f"Language: {lang}",
                        metadata=meta,
                    )
                )

        return chunks

    def parse_unstructured_document(
        self,
        extracted_doc: ExtractedDocument,
        manifest_doc: Dict[str, Any],
    ) -> List[LegalChunk]:
        """Fallback parser for press releases, advisories, or ambiguous legal layouts."""
        chunks: List[LegalChunk] = []
        doc_title = manifest_doc.get("canonical_title") or extracted_doc.source_filename
        doc_id = manifest_doc.get("document_id")
        used_ids: Set[str] = set()

        for p in extracted_doc.pages:
            text = p.text.strip()
            if len(text) < 50:
                continue

            meta = self.create_metadata_envelope(manifest_doc, section_ref=f"Page {p.page_number}")
            cid = self.generate_unique_chunk_id(f"{doc_id}-p{p.page_number}", used_ids)
            chunks.append(
                LegalChunk(
                    chunk_id=cid,
                    content=text,
                    parent_context=f"[{doc_title} > Page {p.page_number}]",
                    structure_type="Narrative / Advisory",
                    page_start=p.page_number,
                    page_end=p.page_number,
                    is_ambiguous_structure=True,
                    notes="Ambiguous or narrative text layout; preserved as page-level units for manual review.",
                    metadata=meta,
                )
            )

        return chunks

    def parse_treaty_document(
        self,
        extracted_doc: ExtractedDocument,
        manifest_doc: Dict[str, Any],
    ) -> List[LegalChunk]:
        """Parse international treaty or convention into Article -> Paragraph hierarchy."""
        doc_title = manifest_doc.get("canonical_title") or extracted_doc.source_filename
        doc_id = manifest_doc.get("document_id")
        full_text, offset_map = self.build_page_offset_map(extracted_doc.pages)
        used_ids: Set[str] = set()
        chunks: List[LegalChunk] = []

        # Find parts / sections
        parts: List[Tuple[int, str]] = []
        for part_match in self.TREATY_PART_PATTERN.finditer(full_text):
            parts.append((part_match.start(), part_match.group(1).strip()))

        # Find all Article headers
        article_matches = list(self.TREATY_ARTICLE_PATTERN.finditer(full_text))
        if not article_matches:
            return self.parse_unstructured_document(extracted_doc, manifest_doc)

        # Optional Preamble chunk if text exists before first article
        first_art_pos = article_matches[0].start()
        if first_art_pos > 200:
            preamble_text = full_text[:first_art_pos].strip()
            if len(preamble_text) > 100:
                p_start, p_end = self.resolve_page_range(0, first_art_pos, offset_map)
                meta = self.create_metadata_envelope(manifest_doc, section_ref="Preamble")
                cid = self.generate_unique_chunk_id(f"{doc_id}-preamble", used_ids)
                chunks.append(
                    LegalChunk(
                        chunk_id=cid,
                        content=preamble_text[:self.max_chunk_chars],
                        parent_context=f"[{doc_title} > Preamble]",
                        structure_type="Preamble",
                        page_start=p_start,
                        page_end=p_end,
                        is_ambiguous_structure=False,
                        notes=None,
                        metadata=meta,
                    )
                )

        for i, match in enumerate(article_matches):
            art_start = match.start()
            art_end = article_matches[i + 1].start() if i + 1 < len(article_matches) else len(full_text)
            art_num = match.group(1).strip()
            raw_title = match.group(2).strip() if match.group(2) else ""
            art_title = " ".join(raw_title.split())
            art_text = full_text[art_start:art_end].strip()

            current_part = "General Provisions"
            for p_pos, p_name in parts:
                if p_pos <= art_start:
                    current_part = p_name

            page_start, page_end = self.resolve_page_range(art_start, art_end, offset_map)
            parent_context = f"[{doc_title} > {current_part} > Article {art_num} ({art_title})]" if art_title else f"[{doc_title} > {current_part} > Article {art_num}]"

            # 1. TRIPS Article 27 (Patentable Subject Matter)
            if "trips" in doc_id and art_num == "27":
                meta_main = self.create_metadata_envelope(manifest_doc, section_ref="Article 27")
                cid_main = self.generate_unique_chunk_id(f"{doc_id}-art-27", used_ids)
                chunks.append(
                    LegalChunk(
                        chunk_id=cid_main,
                        content=art_text,
                        parent_context=parent_context,
                        structure_type="Article",
                        page_start=page_start,
                        page_end=page_end,
                        is_ambiguous_structure=False,
                        notes="Patentable subject matter and statutory exclusions.",
                        metadata=meta_main,
                    )
                )
                para_matches = list(re.finditer(r"(?:^|\n)\s*(\d+)\.\s*", art_text))
                for p_idx, pm in enumerate(para_matches):
                    p_num = pm.group(1).strip()
                    p_s = pm.start()
                    p_e = para_matches[p_idx + 1].start() if p_idx + 1 < len(para_matches) else len(art_text)
                    p_content = art_text[p_s:p_e].strip()
                    meta_p = self.create_metadata_envelope(manifest_doc, section_ref=f"Article 27({p_num})")
                    cid_p = self.generate_unique_chunk_id(f"{doc_id}-art-27-para-{p_num}", used_ids)
                    chunks.append(
                        LegalChunk(
                            chunk_id=cid_p,
                            content=p_content,
                            parent_context=f"[{doc_title} > Section 5: Patents > Article 27({p_num})]",
                            structure_type="Paragraph",
                            page_start=page_start,
                            page_end=page_end,
                            is_ambiguous_structure=False,
                            notes=None,
                            metadata=meta_p,
                        )
                    )
                continue

            # 2. CBD Article 8 (In-situ Conservation & 8(j) Traditional Knowledge)
            if "cbd" in doc_id and "nagoya" not in doc_id and art_num == "8":
                meta_main = self.create_metadata_envelope(manifest_doc, section_ref="Article 8")
                cid_main = self.generate_unique_chunk_id(f"{doc_id}-art-8", used_ids)
                chunks.append(
                    LegalChunk(
                        chunk_id=cid_main,
                        content=art_text[:self.max_chunk_chars],
                        parent_context=parent_context,
                        structure_type="Article",
                        page_start=page_start,
                        page_end=page_end,
                        is_ambiguous_structure=False,
                        notes="In-situ conservation general framework.",
                        metadata=meta_main,
                    )
                )
                clause_j_match = re.search(r"(\(j\)[\s\S]*?)(?=(?:\([a-z]\)|\Z))", art_text)
                if clause_j_match:
                    meta_j = self.create_metadata_envelope(
                        manifest_doc,
                        section_ref="Article 8(j)",
                        applicable_domains=["International Law", "Traditional Knowledge", "CBD", "IPR", "Indigenous Rights"],
                    )
                    cid_j = self.generate_unique_chunk_id(f"{doc_id}-art-8-j", used_ids)
                    chunks.append(
                        LegalChunk(
                            chunk_id=cid_j,
                            content=clause_j_match.group(1).strip(),
                            parent_context=f"[{doc_title} > Article 8 (In-situ Conservation) > Clause (j)]",
                            structure_type="Clause",
                            page_start=page_start,
                            page_end=page_end,
                            is_ambiguous_structure=False,
                            notes="Foundational international provision for traditional knowledge, innovations, practices, and benefit sharing.",
                            metadata=meta_j,
                        )
                    )
                continue

            # 3. WIPO GRATK Treaty Article 3 (Disclosure Requirement)
            if "wipo" in doc_id and art_num == "3":
                meta_main = self.create_metadata_envelope(manifest_doc, section_ref="Article 3")
                cid_main = self.generate_unique_chunk_id(f"{doc_id}-art-3", used_ids)
                chunks.append(
                    LegalChunk(
                        chunk_id=cid_main,
                        content=art_text,
                        parent_context=parent_context,
                        structure_type="Article",
                        page_start=page_start,
                        page_end=page_end,
                        is_ambiguous_structure=False,
                        notes="Mandatory patent disclosure requirement for genetic resources and associated traditional knowledge.",
                        metadata=meta_main,
                    )
                )
                for sub_num, sub_pattern in [("3.1", r"(3\.1[\s\S]*?)(?=(?:3\.2|\Z))"), ("3.2", r"(3\.2[\s\S]*?)(?=(?:3\.3|\Z))")]:
                    sub_match = re.search(sub_pattern, art_text)
                    if sub_match:
                        meta_sub = self.create_metadata_envelope(manifest_doc, section_ref=f"Article {sub_num}")
                        cid_sub = self.generate_unique_chunk_id(f"{doc_id}-art-{sub_num.replace('.', '-')}", used_ids)
                        chunks.append(
                            LegalChunk(
                                chunk_id=cid_sub,
                                content=sub_match.group(1).strip(),
                                parent_context=f"[{doc_title} > Article 3 (Disclosure Requirement) > {sub_num}]",
                                structure_type="Paragraph",
                                page_start=page_start,
                                page_end=page_end,
                                is_ambiguous_structure=False,
                                notes=None,
                                metadata=meta_sub,
                            )
                        )
                continue

            # Standard article handling
            if len(art_text) <= self.max_chunk_chars:
                meta = self.create_metadata_envelope(manifest_doc, section_ref=f"Article {art_num}")
                cid = self.generate_unique_chunk_id(f"{doc_id}-art-{art_num.lower()}", used_ids)
                chunks.append(
                    LegalChunk(
                        chunk_id=cid,
                        content=art_text,
                        parent_context=parent_context,
                        structure_type="Article",
                        page_start=page_start,
                        page_end=page_end,
                        is_ambiguous_structure=False,
                        notes=None,
                        metadata=meta,
                    )
                )
            else:
                paragraphs = [
                    p.strip() for p in art_text.split("\n\n")
                    if p.strip() and not re.match(r"^GRATK/DC/\d+\s+page\s+\d+$", p.strip(), re.IGNORECASE)
                ]
                current_chunk_text = ""
                part_counter = 1
                for para in paragraphs:
                    if len(current_chunk_text) + len(para) + 2 > self.max_chunk_chars and current_chunk_text:
                        meta = self.create_metadata_envelope(manifest_doc, section_ref=f"Article {art_num} (Part {part_counter})")
                        cid = self.generate_unique_chunk_id(f"{doc_id}-art-{art_num.lower()}-p{part_counter}", used_ids)
                        chunks.append(
                            LegalChunk(
                                chunk_id=cid,
                                content=current_chunk_text,
                                parent_context=parent_context,
                                structure_type="Article",
                                page_start=page_start,
                                page_end=page_end,
                                is_ambiguous_structure=False,
                                notes=None,
                                metadata=meta,
                            )
                        )
                        part_counter += 1
                        current_chunk_text = para
                    else:
                        if current_chunk_text:
                            current_chunk_text += "\n\n" + para
                        else:
                            current_chunk_text = para

                if current_chunk_text:
                    if len(current_chunk_text.strip()) < 50 and chunks:
                        chunks[-1].content += "\n\n" + current_chunk_text
                    else:
                        meta = self.create_metadata_envelope(manifest_doc, section_ref=f"Article {art_num} (Part {part_counter})" if part_counter > 1 else f"Article {art_num}")
                        cid = self.generate_unique_chunk_id(f"{doc_id}-art-{art_num.lower()}-p{part_counter}", used_ids)
                        chunks.append(
                            LegalChunk(
                                chunk_id=cid,
                                content=current_chunk_text,
                                parent_context=parent_context,
                                structure_type="Article",
                                page_start=page_start,
                                page_end=page_end,
                                is_ambiguous_structure=False,
                                notes=None,
                                metadata=meta,
                            )
                        )

        return chunks

    def chunk_document(self, extracted_doc: ExtractedDocument) -> List[LegalChunk]:
        """Route extracted document to appropriate structural parser based on type."""
        manifest_doc = self.get_manifest_entry(extracted_doc.source_filename)
        if not manifest_doc:
            manifest_doc = self.get_manifest_entry(extracted_doc.document_id)
        if not manifest_doc:
            # Fallback metadata if not found in manifest
            manifest_doc = {
                "document_id": extracted_doc.document_id,
                "original_filename": extracted_doc.source_filename,
                "canonical_title": extracted_doc.source_filename,
                "document_type": "Statute",
                "jurisdiction": "INDIA",
                "source_provenance": "Unverified",
                "snapshot_hash": extracted_doc.file_hash_sha256,
            }

        # Check if document has 0 text (OCR required)
        if extracted_doc.total_characters == 0 or extracted_doc.extraction_status == "ocr_required":
            logger.warning(f"Skipping structural chunking for {extracted_doc.source_filename}: OCR required (0 text).")
            return []

        doc_type = manifest_doc.get("document_type", "Statute").lower()
        jurisdiction = manifest_doc.get("jurisdiction", "INDIA")

        if (
            jurisdiction == "INTERNATIONAL"
            or "treaty" in doc_type
            or "protocol" in doc_type
            or "convention" in doc_type
            or "international" in doc_type
        ):
            chunks = self.parse_treaty_document(extracted_doc, manifest_doc)
        elif "statute" in doc_type or "act" in doc_type:
            chunks = self.parse_act_document(extracted_doc, manifest_doc)
        elif "rule" in doc_type or "notification" in doc_type:
            chunks = self.parse_rules_document(extracted_doc, manifest_doc)
        elif "compilation" in doc_type:
            chunks = self.parse_act_document(extracted_doc, manifest_doc)
        else:
            chunks = self.parse_unstructured_document(extracted_doc, manifest_doc)

        return chunks

    def chunk_all(
        self,
        processed_dir: Optional[Path] = None,
        output_dir: Optional[Path] = None,
    ) -> Dict[str, Any]:
        """Process all extracted documents, detect duplicates, and serialize chunks.

        Returns:
            Dictionary containing chunking statistics and summary report.
        """
        source_dir = processed_dir if processed_dir else Path("data/processed")
        dest_dir = output_dir if output_dir else Path("data/processed/structural_chunks")
        dest_dir.mkdir(parents=True, exist_ok=True)

        extracted_files = sorted(list(source_dir.glob("doc-*.json")))
        seen_hashes: Dict[str, str] = {}  # sha256 -> canonical_document_id

        total_chunks = 0
        chunks_by_type: Dict[str, int] = {}
        processed_documents: List[Dict[str, Any]] = []
        skipped_duplicates: List[Dict[str, str]] = []
        skipped_ocr_required: List[str] = []

        for jf in extracted_files:
            with open(jf, "r", encoding="utf-8") as f:
                doc_dict = json.load(f)
            extracted_doc = ExtractedDocument.model_validate(doc_dict)

            # Check for OCR required
            if extracted_doc.extraction_status == "ocr_required" or extracted_doc.total_characters == 0:
                skipped_ocr_required.append(extracted_doc.source_filename)
                continue

            # Duplicate detection by SHA-256
            file_hash = extracted_doc.file_hash_sha256
            if file_hash in seen_hashes:
                canonical_id = seen_hashes[file_hash]
                skipped_duplicates.append({
                    "duplicate_filename": extracted_doc.source_filename,
                    "canonical_document_id": canonical_id,
                    "sha256": file_hash,
                })
                continue
            seen_hashes[file_hash] = extracted_doc.document_id

            # Generate chunks
            chunks = self.chunk_document(extracted_doc)
            total_chunks += len(chunks)

            # Update distribution
            for c in chunks:
                chunks_by_type[c.structure_type] = chunks_by_type.get(c.structure_type, 0) + 1

            # Save chunks to JSON
            out_file = dest_dir / f"{extracted_doc.document_id}_chunks.json"
            with open(out_file, "w", encoding="utf-8") as f:
                f.write(json.dumps([c.model_dump(mode="json") for c in chunks], indent=2, ensure_ascii=False))

            processed_documents.append({
                "document_id": extracted_doc.document_id,
                "source_filename": extracted_doc.source_filename,
                "chunks_count": len(chunks),
                "output_file": str(out_file.name),
            })

        summary = {
            "chunking_date": date.today().isoformat(),
            "total_documents_evaluated": len(extracted_files),
            "documents_chunked": len(processed_documents),
            "total_structural_chunks": total_chunks,
            "chunks_by_structure_type": chunks_by_type,
            "skipped_duplicates": skipped_duplicates,
            "skipped_ocr_required": skipped_ocr_required,
            "processed_documents": processed_documents,
        }

        # Write master summary
        summary_file = dest_dir / "chunks_summary.json"
        with open(summary_file, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)

        return summary


def end_pos_matches(start: int, end: int, pos: int) -> bool:
    """Helper for offset range boundary evaluation."""
    return start <= pos <= end
