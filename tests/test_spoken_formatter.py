"""Unit tests for the Spoken Legal Text Formatter and Segmenter.

Validates:
- Markdown formatting removal (headings, lists, tables, links, code blocks).
- Statutory reference preservation (Section 3(p), Section 3(2), Section 73, Rule 83(1), Article 27.3(b)).
- Botanical Latin names and Sanskrit IAST diacritics preservation.
- Legal qualifications, conditions, and temporal uncertainty (UNKNOWN) preservation.
- Non-destructive bounded segmentation without truncating or splitting citations.
- Edge cases: empty text, whitespace, malformed input.
"""

import pytest
from backend.app.schemas.multilingual import LanguageCode
from backend.app.services.speech.spoken_text_formatter import SpokenTextFormatter


@pytest.fixture
def formatter() -> SpokenTextFormatter:
    return SpokenTextFormatter()


def test_markdown_headings_conversion(formatter: SpokenTextFormatter):
    raw = (
        "# Indian Patent Law Overview\n\n"
        "## Substantive Exclusions\n\n"
        "### Section 3(p) Analysis:\n"
        "Traditional knowledge is non-patentable."
    )
    formatted = formatter.format_for_speech(raw)
    assert "#" not in formatted
    assert "Indian Patent Law Overview." in formatted
    assert "Substantive Exclusions." in formatted
    assert "Section 3(p) Analysis:" in formatted
    assert "Traditional knowledge is non-patentable." in formatted


def test_bullet_and_numbered_lists(formatter: SpokenTextFormatter):
    raw = (
        "Key statutory requirements:\n"
        "- Prior informed consent from NBA\n"
        "- Benefit sharing agreement under Section 21\n"
        "* Compliance with Biological Diversity Act\n\n"
        "Procedure:\n"
        "1. Submit Form 1 to National Biodiversity Authority\n"
        "2. Await regulatory consultation\n"
        "3. Pay prescribed fee under Rule 14"
    )
    formatted = formatter.format_for_speech(raw)
    assert "- Prior informed" not in formatted
    assert "* Compliance" not in formatted
    assert "Prior informed consent from NBA." in formatted
    assert "Point 1: Submit Form 1 to National Biodiversity Authority." in formatted
    assert "Point 2: Await regulatory consultation." in formatted
    assert "Point 3: Pay prescribed fee under Rule 14." in formatted


def test_markdown_tables_conversion(formatter: SpokenTextFormatter):
    raw = (
        "| Section | Scope | Legal Status |\n"
        "| :--- | :--- | :--- |\n"
        "| Section 3(p) | Traditional Knowledge | Active |\n"
        "| Section 3(b) | Commercial Exploitation | Active |"
    )
    formatted = formatter.format_for_speech(raw)
    assert "|" not in formatted
    assert "Table details:" in formatted
    assert "Section: Section 3(p), Scope: Traditional Knowledge, Legal Status: Active." in formatted
    assert "Section: Section 3(b), Scope: Commercial Exploitation, Legal Status: Active." in formatted


def test_links_and_code_blocks(formatter: SpokenTextFormatter):
    raw = (
        "Refer to [The Patents Act, 1970](https://ipindia.gov.in/patents-act.htm) for complete terms.\n"
        "Execute calculation:\n"
        "```python\n"
        "def compute_fee(): return 5000\n"
        "```\n"
        "Ensure variable `grant_status` is verified."
    )
    formatted = formatter.format_for_speech(raw)
    assert "https://ipindia.gov.in" not in formatted
    assert "The Patents Act, 1970" in formatted
    assert "```" not in formatted
    assert "compute_fee" not in formatted  # Code block stripped
    assert "`grant_status`" not in formatted
    assert "grant_status is verified" in formatted


def test_statutory_references_preservation(formatter: SpokenTextFormatter):
    raw = (
        "Under Section 3(p) and Section 3(2) of the Patents Act, traditional knowledge is excluded. "
        "Rule 83(1) governs PCT national phase applications. Article 27.3(b) of TRIPS allows plant variety exclusions. "
        "Schedule 1 provides fee schedules. Section 73 penalizes false representations."
    )
    formatted = formatter.format_for_speech(raw)
    # Critical: parentheses in statutory sections MUST be preserved
    assert "Section 3(p)" in formatted
    assert "Section 3(2)" in formatted
    assert "Rule 83(1)" in formatted
    assert "Article 27.3(b)" in formatted
    assert "Schedule 1" in formatted
    assert "Section 73" in formatted


def test_botanical_names_and_iast_diacritics(formatter: SpokenTextFormatter):
    raw = (
        "The formulation comprises *Azadirachta indica* (Nimba) and *Curcuma longa* (Haridrā). "
        "Classical texts reference Aśvagandhā (*Withania somnifera*), Guggulu (*Commiphora mukul*), "
        "and Śuṇṭhī (*Zingiber officinale*)."
    )
    formatted = formatter.format_for_speech(raw)
    # Check botanical Latin binominals
    assert "Azadirachta indica" in formatted
    assert "Curcuma longa" in formatted
    assert "Withania somnifera" in formatted
    assert "Commiphora mukul" in formatted
    assert "Zingiber officinale" in formatted
    # Check Sanskrit IAST diacritics preserved
    assert "Aśvagandhā" in formatted
    assert "Haridrā" in formatted
    assert "Śuṇṭhī" in formatted


def test_qualifications_conditions_and_temporal_uncertainty(formatter: SpokenTextFormatter):
    raw = (
        "The patent claim is invalid subject to Section 3(p). Provided that prior approval is obtained, "
        "commercial utilization may proceed unless prohibited by SBB. "
        "Temporal validity: UNKNOWN due to pending gazette notification."
    )
    formatted = formatter.format_for_speech(raw)
    assert "subject to Section 3(p)" in formatted
    assert "Provided that" in formatted
    assert "unless prohibited by SBB" in formatted
    assert "Temporal validity: UNKNOWN" in formatted


def test_internal_chunk_uuid_cleaning(formatter: SpokenTextFormatter):
    raw = (
        "NBA approval is mandatory [doc-1_83_1_patent_amendment_rule_2024_gazette_copy_chunks_chunk_12]. "
        "Benefit sharing applies [chunk-73b5bf10-b04e-4f45-abef-87ff117315dc]."
    )
    formatted = formatter.format_for_speech(raw)
    assert "doc-1_83_1" not in formatted
    assert "73b5bf10" not in formatted
    assert "NBA approval is mandatory." in formatted
    assert "Benefit sharing applies." in formatted


def test_abbreviation_expansion(formatter: SpokenTextFormatter):
    raw = (
        "Applicable statutory terms, e.g., Section 3(p) and Sec. 73. "
        "That is, i.e., prior art is verified w.e.f. 01-01-2005. "
        "Case citation: Novartis vs. Union of India, No. 1234."
    )
    formatted = formatter.format_for_speech(raw, language=LanguageCode.ENGLISH)
    assert "for example," in formatted
    assert "Section 73" in formatted
    assert "that is," in formatted
    assert "with effect from" in formatted
    assert "versus" in formatted
    assert "Number 1234" in formatted


def test_legal_acronym_preservation(formatter: SpokenTextFormatter):
    raw = "NBA, SBB, TKDL, ASU, TRIPS, CBD, PPV&FR, WIPO, and AYUSH guidelines apply."
    formatted = formatter.format_for_speech(raw)
    # Acronyms must remain intact; not arbitrarily invented or altered
    assert "NBA" in formatted
    assert "SBB" in formatted
    assert "TKDL" in formatted
    assert "ASU" in formatted
    assert "TRIPS" in formatted
    assert "CBD" in formatted
    assert "PPV&FR" in formatted
    assert "WIPO" in formatted
    assert "AYUSH" in formatted


def test_bounded_segmentation(formatter: SpokenTextFormatter):
    para1 = "This is the first comprehensive legal paragraph discussing Section 3(p) exclusions. " * 5
    para2 = "This is the second distinct statutory paragraph discussing Section 6 of Biological Diversity Act. " * 5
    para3 = "This is the third paragraph covering comparative cross-border TRIPS obligations under Article 27.3(b). " * 5
    long_text = f"{para1}\n\n{para2}\n\n{para3}"

    segments = formatter.segment_spoken_text(long_text, max_chars=800)

    assert len(segments) >= 3
    # Check that each segment is strictly bounded <= 800
    for idx, seg in enumerate(segments):
        assert len(seg) <= 800, f"Segment {idx} exceeded max length: {len(seg)}"
        assert len(seg) > 0

    # Ensure no content was dropped: all key sections are still present
    combined = " ".join(segments)
    assert "Section 3(p)" in combined
    assert "Section 6" in combined
    assert "Article 27.3(b)" in combined


def test_empty_and_whitespace_input(formatter: SpokenTextFormatter):
    assert formatter.format_for_speech("") == ""
    assert formatter.format_for_speech("   \n\t  ") == ""
    assert formatter.segment_spoken_text("") == []
    assert formatter.segment_spoken_text("   ") == []
