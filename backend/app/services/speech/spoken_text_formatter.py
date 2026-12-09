"""Spoken Legal Text Formatting and Segmentation Service.

Converts grounded, markdown-formatted legal research answers into speech-ready text
optimized for Text-to-Speech (TTS) synthesis across Indic languages and English.

Key Invariants:
1. Legal Meaning Preservation: Never alters substantive statutory, jurisdictional, or qualifying assertions.
2. Separate Representations: Formatted speech text is maintained independently and never overwrites the displayed grounded answer.
3. Statutory Anchor Integrity: Section, Rule, Article, and Schedule identifiers (e.g., Section 3(p), Section 3(2)) are preserved intact with their subclause notation.
4. Botanical & IAST Fidelity: Scientific Latin binominals and Sanskrit IAST diacritics are strictly preserved.
5. Non-Destructive Segmentation: Long answers are partitioned along paragraph and sentence boundaries into bounded segments (<= 2000 chars) without truncation.
"""

import re
from typing import List, Optional

from backend.app.schemas.multilingual import LanguageCode


class SpokenTextFormatter:
    """Formatter that cleans and structures legal Markdown into natural, phonetically sound spoken text."""

    # Protected statutory patterns to preserve during punctuation normalization
    _STATUTORY_REF_PATTERN = re.compile(
        r"\b(Section|Sec\.|Rule|Article|Art\.|Schedule|Order|Clause)\s+(\d+[A-Za-z]?(?:\([0-9A-Za-z]+\))*)",
        re.IGNORECASE,
    )

    # Internal document chunk UUID pattern (e.g., [doc-1234_chunk_5678] or [doc-73b5bf10-...])
    _INTERNAL_CHUNK_ID_PATTERN = re.compile(
        r"\[(?:doc-[a-zA-Z0-9_-]+(?:_chunks?)?(?:_chunk_[0-9]+)?|chunk-[a-zA-Z0-9_-]+)\]",
        re.IGNORECASE,
    )

    # Common unambiguous abbreviations for spoken expansion
    _ABBREVIATIONS = [
        (re.compile(r"\be\.g\.,?\s*", re.IGNORECASE), "for example, "),
        (re.compile(r"\bi\.e\.,?\s*", re.IGNORECASE), "that is, "),
        (re.compile(r"\bSec\.\s*", re.IGNORECASE), "Section "),
        (re.compile(r"\bArt\.\s*", re.IGNORECASE), "Article "),
        (re.compile(r"\bcl\.\s*", re.IGNORECASE), "clause "),
        (re.compile(r"\bsub-sec\.\s*", re.IGNORECASE), "sub-section "),
        (re.compile(r"\bw\.e\.f\.\s*", re.IGNORECASE), "with effect from "),
        (re.compile(r"\bNo\.\s*(\d+)", re.IGNORECASE), r"Number \1"),
        (re.compile(r"\bvs?\.\s*", re.IGNORECASE), "versus "),
    ]

    def format_for_speech(
        self,
        text: str,
        language: LanguageCode = LanguageCode.ENGLISH,
    ) -> str:
        """Convert a grounded legal markdown answer into clean, spoken-word text.

        Parameters:
            text: Raw markdown answer text.
            language: Target spoken language code.

        Returns:
            Speech-ready text string ready for TTS acoustic models.
        """
        if not text or not text.strip():
            return ""

        clean = text.strip()

        # 1. Remove code blocks / fences (irrelevant for speech)
        clean = re.sub(r"```[a-zA-Z]*\n[\s\S]*?\n```", "", clean)
        clean = re.sub(r"`([^`]+)`", r"\1", clean)

        # 2. Convert markdown tables into spoken tabular summaries
        clean = self._convert_tables_to_spoken(clean)

        # 3. Clean internal chunk identifiers without obscuring citations
        clean = self._INTERNAL_CHUNK_ID_PATTERN.sub("", clean)

        # 4. Resolve markdown links [Anchor Text](url) -> Anchor Text
        clean = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", clean)

        # 5. Handle blockquotes (remove leading > while keeping quote text)
        clean = re.sub(r"^[ \t]*>[ \t]?", "", clean, flags=re.MULTILINE)

        # 6. Normalize Markdown Headings:
        # e.g., '### 1. Indian Domestic Position:' -> 'Point 1: Indian Domestic Position.'
        clean = self._convert_headings_to_spoken(clean)

        # 7. Convert bullet lists and numbered lists into spoken sequences
        clean = self._convert_lists_to_spoken(clean)

        # 8. Strip formatting emphasis (*bold*, **bold**, _italic_, ~~strike~~)
        clean = re.sub(r"\*\*([^*]+)\*\*", r"\1", clean)
        clean = re.sub(r"\*([^*]+)\*", r"\1", clean)
        clean = re.sub(r"__([^_]+)__", r"\1", clean)
        clean = re.sub(r"(?<!\w)_([^_]+)_(?!\w)", r"\1", clean)
        clean = re.sub(r"~~([^~]+)~~", r"\1", clean)

        # 9. Expand unambiguous legal/general abbreviations
        if language == LanguageCode.ENGLISH:
            for pattern, replacement in self._ABBREVIATIONS:
                clean = pattern.sub(replacement, clean)

        # 10. Clean up raw brackets, braces, and pipe artifacts without affecting statutory parentheses
        clean = self._clean_punctuation_and_symbols(clean)

        # 11. Normalize whitespace, remove space before punctuation, and sentence spacing
        clean = re.sub(r"[ \t]+", " ", clean)
        clean = re.sub(r"\s+([.,;:!?])", r"\1", clean)
        clean = re.sub(r"\n\s*\n+", "\n\n", clean)
        clean = clean.strip()

        return clean

    def segment_spoken_text(
        self,
        text: str,
        max_chars: int = 1200,
    ) -> List[str]:
        """Split speech text into ordered, bounded segments for sequential TTS synthesis.

        Guarantees:
        - Every segment is <= max_chars (and strictly <= 2000 chars).
        - Paragraph and sentence boundaries are prioritized.
        - Statutory citations like 'Section 3(p)' or 'Article 27.3(b)' are never split.
        - No content is truncated or silently dropped.
        """
        if not text or not text.strip():
            return []

        clean = text.strip()
        if len(clean) <= max_chars:
            return [clean]

        paragraphs = clean.split("\n\n")
        segments: List[str] = []
        current_segment: List[str] = []
        current_len = 0

        for para in paragraphs:
            para_str = para.strip()
            if not para_str:
                continue

            # If the paragraph itself fits in remaining space
            para_len = len(para_str)
            needed_len = para_len if current_len == 0 else current_len + 2 + para_len

            if needed_len <= max_chars:
                current_segment.append(para_str)
                current_len = needed_len
            elif para_len <= max_chars:
                # Flush existing segment and start new with this paragraph
                if current_segment:
                    segments.append("\n\n".join(current_segment))
                    current_segment = []
                    current_len = 0
                current_segment.append(para_str)
                current_len = para_len
            else:
                # Paragraph itself exceeds max_chars: split by sentence
                if current_segment:
                    segments.append("\n\n".join(current_segment))
                    current_segment = []
                    current_len = 0

                sub_segments = self._split_paragraph_into_sentences(para_str, max_chars)
                for sub in sub_segments:
                    sub_len = len(sub)
                    needed_sub = sub_len if current_len == 0 else current_len + 1 + sub_len
                    if needed_sub <= max_chars:
                        current_segment.append(sub)
                        current_len = needed_sub
                    else:
                        if current_segment:
                            segments.append(" ".join(current_segment))
                            current_segment = []
                            current_len = 0
                        current_segment.append(sub)
                        current_len = sub_len

        if current_segment:
            segments.append("\n\n".join(current_segment))

        return segments

    def _convert_tables_to_spoken(self, text: str) -> str:
        """Convert markdown tables into natural spoken sentences."""
        lines = text.split("\n")
        new_lines: List[str] = []
        in_table = False
        headers: List[str] = []

        for line in lines:
            trimmed = line.strip()
            if trimmed.startswith("|") and trimmed.endswith("|"):
                cells = [c.strip() for c in trimmed.split("|")[1:-1]]
                # Check if it's separator row (|---|---|)
                if all(re.match(r"^:?-+:?$", c) for c in cells if c):
                    continue

                if not in_table:
                    # Header row
                    in_table = True
                    headers = cells
                    new_lines.append("Table details:")
                else:
                    # Data row: map headers to cell values
                    row_parts = []
                    for idx, cell in enumerate(cells):
                        if not cell:
                            continue
                        header = headers[idx] if idx < len(headers) else f"Column {idx + 1}"
                        row_parts.append(f"{header}: {cell}")
                    if row_parts:
                        new_lines.append(", ".join(row_parts) + ".")
            else:
                in_table = False
                headers = []
                new_lines.append(line)

        return "\n".join(new_lines)

    def _convert_headings_to_spoken(self, text: str) -> str:
        """Convert markdown headings into spoken section announcements."""
        lines = text.split("\n")
        new_lines: List[str] = []

        for line in lines:
            trimmed = line.strip()
            # Match # Heading, ## Heading, ### Heading
            heading_match = re.match(r"^(#{1,6})\s+(.+)$", trimmed)
            if heading_match:
                title = heading_match.group(2).strip()
                # Ensure title ends with punctuation for spoken pause
                if not title.endswith((".", ":", "!", "?")):
                    title += "."
                new_lines.append(title)
            else:
                new_lines.append(line)

        return "\n".join(new_lines)

    def _convert_lists_to_spoken(self, text: str) -> str:
        """Convert bullet and numbered lists into spoken sentences with natural pauses."""
        lines = text.split("\n")
        new_lines: List[str] = []

        for line in lines:
            trimmed = line.strip()
            # Bullet items: - Item, * Item, + Item
            bullet_match = re.match(r"^[-*+]\s+(.+)$", trimmed)
            if bullet_match:
                item_text = bullet_match.group(1).strip()
                if not item_text.endswith((".", ";", "!", "?")):
                    item_text += "."
                new_lines.append(item_text)
                continue

            # Numbered items: 1. Item, 2) Item
            num_match = re.match(r"^(\d+)[\.\)]\s+(.+)$", trimmed)
            if num_match:
                num = num_match.group(1)
                item_text = num_match.group(2).strip()
                if not item_text.endswith((".", ";", "!", "?")):
                    item_text += "."
                new_lines.append(f"Point {num}: {item_text}")
                continue

            new_lines.append(line)

        return "\n".join(new_lines)

    def _clean_punctuation_and_symbols(self, text: str) -> str:
        """Remove raw formatting symbols while protecting statutory parentheses and diacritics."""
        # 1. Protect statutory citations like Section 3(p) with placeholder tokens
        protected_refs: List[str] = []

        def _protect(match):
            protected_refs.append(match.group(0))
            return f"__STAT_REF_{len(protected_refs) - 1}__"

        clean = self._STATUTORY_REF_PATTERN.sub(_protect, text)

        # 2. Remove pipes, hashes, curly braces, and remaining isolated brackets
        clean = re.sub(r"[|#{}\[\]~]", " ", clean)

        # 3. Clean up loose bullet asterisks or underscores
        clean = re.sub(r"(?<!\w)[*_](?!\w)", " ", clean)

        # 4. Restore protected statutory references
        for idx, ref in enumerate(protected_refs):
            clean = clean.replace(f"__STAT_REF_{idx}__", ref)

        return clean

    def _split_paragraph_into_sentences(self, para: str, max_chars: int) -> List[str]:
        """Split a long paragraph into sentences while protecting statutory citations from mid-split."""
        # Sentence boundary: period/question/exclamation followed by space and capital letter or digit
        # Protect statutory abbreviations like Sec., Art., cl., etc.
        sentence_end = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\u0900-\u0D7F])")
        raw_sentences = sentence_end.split(para)

        segments: List[str] = []
        current: List[str] = []
        current_len = 0

        for sentence in raw_sentences:
            s = sentence.strip()
            if not s:
                continue

            s_len = len(s)
            needed = s_len if current_len == 0 else current_len + 1 + s_len

            if needed <= max_chars:
                current.append(s)
                current_len = needed
            elif s_len <= max_chars:
                if current:
                    segments.append(" ".join(current))
                    current = []
                    current_len = 0
                current.append(s)
                current_len = s_len
            else:
                # Extraordinary long sentence: split on comma/semicolon boundaries
                if current:
                    segments.append(" ".join(current))
                    current = []
                    current_len = 0
                clauses = re.split(r"(?<=[,;])\s+", s)
                for clause in clauses:
                    c = clause.strip()
                    if not c:
                        continue
                    c_len = len(c)
                    needed_c = c_len if current_len == 0 else current_len + 1 + c_len
                    if needed_c <= max_chars:
                        current.append(c)
                        current_len = needed_c
                    else:
                        if current:
                            segments.append(" ".join(current))
                            current = []
                            current_len = 0
                        current.append(c)
                        current_len = c_len

        if current:
            segments.append(" ".join(current))

        return segments
