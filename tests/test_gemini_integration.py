"""Automated Mock Test Suite for Gemini Flash Integration (google-genai SDK).

Covers all controlled integration invariants:
- Default disabled state and zero external calls when LLM_ENABLED=False or production blocked
- Exclusive backend GEMINI_API_KEY loading (ignoring legacy LLM_API_KEY) and non-exposure
- Exact model enforcement (gemini-3.5-flash-lite) without silent model switching
- Bounded request timeout (ms HttpOptions) and max_output_tokens config
- Invalid API key, timeout, rate-limit (429), safety blocks, and malformed outputs
- Mandatory post-generation validation (ClaimAlignmentVerifier, CitationVerifier, SafeAbstentionService)
- Automatic rejection of fabricated citations, unsupported claims, jurisdiction leaks,
  independent patentability determinations, and lost temporal UNKNOWN status
- Seamless fallback to GroundedAnswerGenerator.generate_deterministic_synthesis and
  SynthesisEngine / ReportComposer.compose_report -> GroundedResearchReport
- Privacy guard preventing TKDL/confidential/unverified chunks from leaving local boundary
"""

from datetime import date
import logging
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import pytest

from backend.app.core.config import Settings, get_settings
from backend.app.core.constants import (
    DocumentType,
    EvidenceLevel,
    Jurisdiction,
    JurisdictionMode,
    LegalStatus,
)
from backend.app.schemas.evidence import (
    AggregatedEvidencePackage,
    AggregationStatus,
    EvidenceClaimAlignmentStatus,
    EvidenceRecord,
    EvidenceTemporalStatus,
    EvidenceVerificationStatus,
    SpecialistFinding,
)
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
from backend.app.schemas.orchestrator import SpecialistServiceId, TaskType, WorkflowStatus
from backend.app.schemas.report import GroundedClaim, GroundedResearchReport, TemporalUncertaintyItem
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.services.generation.generator import GroundedAnswerGenerator
from backend.app.services.generation.llm_service import LLMService
from backend.app.services.orchestration.synthesis_engine import SynthesisEngine


def _make_chunk(
    chunk_id: str = "doc-patents-1970-sec-3-p",
    doc_id: str = "doc-patents-1970",
    sec_ref: str = "Section 3(p)",
    version_id: str = "v1",
    title: str = "The Patents Act, 1970",
    authority: str = "Controller General of Patents",
    jurisdiction: Jurisdiction = Jurisdiction.INDIA,
    doc_type: DocumentType = DocumentType.STATUTE,
    status: LegalStatus = LegalStatus.ACTIVE,
    content: str = (
        "Section 3(p) states that an invention which, in effect, is traditional knowledge "
        "or which is an aggregation or duplication of known properties of traditionally known "
        "components is not an invention and is excluded from patentability."
    ),
    score: float = 0.90,
) -> RetrievedChunk:
    meta = LegalDocumentChunkMetadata(
        document_id=doc_id,
        version_id=version_id,
        title=title,
        authority=authority,
        jurisdiction=jurisdiction,
        document_type=doc_type,
        section_ref=sec_ref,
        effective_from=date(1972, 4, 20),
        status=status,
        retrieval_date=date(2026, 12, 6),
    )
    return RetrievedChunk(
        chunk_id=chunk_id,
        content=content,
        parent_context=f"[{title} > {sec_ref}]",
        structure_type="Section",
        page_start=12,
        page_end=12,
        score=score,
        distance=round(1.0 - score, 4),
        metadata=meta,
    )


def _make_mock_genai_response(
    text: str = "Under Section 3(p), traditional knowledge is excluded from patentability [Ref: doc-patents-1970 | Section 3(p) | v1].",
    prompt_tokens: int = 120,
    cand_tokens: int = 35,
    finish_reason: str = "STOP",
    block_reason: str | None = None,
):
    usage = SimpleNamespace(
        prompt_token_count=prompt_tokens,
        candidates_token_count=cand_tokens,
        total_token_count=prompt_tokens + cand_tokens,
    )
    candidate = SimpleNamespace(finish_reason=finish_reason)
    prompt_feedback = SimpleNamespace(block_reason=block_reason) if block_reason else None
    return SimpleNamespace(
        text=text,
        usage_metadata=usage,
        candidates=[candidate],
        prompt_feedback=prompt_feedback,
    )


def test_default_feature_flags_and_configuration_safety():
    """Gemini integration must stay disabled by default and leave production/Bhashini flags off."""
    s = get_settings()
    assert s.LLM_ENABLED is False
    assert s.LLM_PRODUCTION_ENABLED is False
    assert s.LLM_PROVIDER == "gemini"
    assert s.LLM_MODEL_NAME == "gemini-3.5-flash-lite"
    assert s.LLM_MODEL_NAME in s.LLM_ALLOWED_MODELS
    assert s.HYBRID_PRODUCTION_ENABLED is False
    assert s.HYBRID_CANARY_ENABLED is False
    assert s.SPEECH_ENABLED is False
    assert s.SPEECH_EXTERNAL_ENABLED is False


def test_gemini_no_external_call_when_disabled():
    """No google-genai client call occurs when LLM_ENABLED=False even if GEMINI_API_KEY is supplied."""
    llm = LLMService(api_key="dummy-key-unused", enabled=False)
    assert llm.is_configured is False

    with patch("google.genai.Client") as mock_client_cls:
        out = llm.generate_text("Explain Section 3(p)")
        assert out is None
        assert llm.last_metadata.status == "disabled"
        mock_client_cls.assert_not_called()


def test_gemini_missing_api_key_fails_closed():
    """Missing GEMINI_API_KEY keeps LLMService unconfigured and falls back deterministically."""
    llm = LLMService(api_key=None, enabled=True)
    assert llm.is_configured is False
    assert llm.generate_text("test prompt") is None
    assert llm.last_metadata.status == "missing_api_key"

    # Legacy LLM_API_KEY alone must NOT activate Gemini (GEMINI_API_KEY is exclusive)
    custom_settings = Settings(LLM_ENABLED=True, LLM_API_KEY="legacy-only", GEMINI_API_KEY=None)
    with patch("backend.app.services.generation.llm_service.get_settings", return_value=custom_settings):
        llm_legacy = LLMService()
        assert llm_legacy.is_configured is False
        assert llm_legacy.has_api_key is False


def test_gemini_unsupported_model_no_silent_switch():
    """Unsupported model must fail closed without silently switching to gemini-3.5-flash-lite."""
    llm = LLMService(
        api_key="dummy-key",
        model_name="gemini-unsupported-99",
        enabled=True,
    )
    assert llm.model_name == "gemini-unsupported-99"
    assert llm.is_model_supported is False
    assert llm.is_configured is False

    with patch("google.genai.Client") as mock_client_cls:
        assert llm.generate_text("Section 3(p)") is None
        assert llm.last_metadata.status == "unsupported_model"
        mock_client_cls.assert_not_called()


def test_gemini_successful_response_and_sdk_bounds():
    """Mocked google-genai Client succeeds, passes bounded timeout/tokens, and captures usage telemetry."""
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = _make_mock_genai_response(
        text="Section 3(p) excludes inventions that in effect comprise traditional knowledge from patentability [Ref: doc-patents-1970 | Section 3(p) | v1]."
    )

    with patch("google.genai.Client", return_value=mock_client) as mock_client_cls:
        llm = LLMService(
            api_key="secret-test-key-1234",
            enabled=True,
            timeout_seconds=12.5,
            max_output_tokens=512,
            temperature=0.1,
        )
        assert llm.is_configured is True
        generator = GroundedAnswerGenerator(llm_service=llm)
        chunk = _make_chunk()
        resp = generator.generate(
            query="Does Section 3(p) exclude traditional knowledge from patentability?",
            jurisdiction=JurisdictionMode.INDIA,
            evidence_chunks=[chunk],
        )

    # Verify SDK initialized with ms timeout and api key
    _, client_kwargs = mock_client_cls.call_args
    assert client_kwargs["api_key"] == "secret-test-key-1234"
    assert client_kwargs["http_options"].timeout == 12500

    # Verify generate_content used exact configured model and bounded token/temperature config
    _, call_kwargs = mock_client.models.generate_content.call_args
    assert call_kwargs["model"] == "gemini-3.5-flash-lite"
    assert call_kwargs["config"].max_output_tokens == 512
    assert call_kwargs["config"].temperature == 0.1

    assert resp.is_abstention is False
    assert len(resp.citations) == 1
    assert resp.citations[0].section_ref == "Section 3(p)"
    assert resp.multilingual_context["generation_metadata"]["synthesis_mode"] == "gemini_validated"
    assert resp.multilingual_context["generation_metadata"]["total_tokens"] == 155
    # Secret key must never leak into response or repr
    assert "secret-test-key-1234" not in repr(llm)
    assert "secret-test-key-1234" not in str(resp.model_dump())


def test_gemini_invalid_api_key_timeout_rate_limit_and_fallback(caplog):
    """Invalid key (401/403), TimeoutError, and 429 rate-limit cleanly fall back without logging keys."""
    secret = "AIzaTestNeverLogSecret999"
    chunk = _make_chunk()

    class UnauthorizedError(Exception):
        code = 403

    class RateLimitError(Exception):
        code = 429

    scenarios = [
        (UnauthorizedError(f"Invalid API key {secret}"), "api_error"),
        (TimeoutError("Request timed out after 15s"), "timeout"),
        (RateLimitError("429 RESOURCE_EXHAUSTED: quota exceeded"), "rate_limited"),
    ]

    with caplog.at_level(logging.WARNING):
        for exc, expected_status in scenarios:
            mock_client = MagicMock()
            mock_client.models.generate_content.side_effect = exc
            llm = LLMService(api_key=secret, enabled=True, client=mock_client)
            generator = GroundedAnswerGenerator(llm_service=llm)

            resp = generator.generate(
                query="Which provision excludes traditional knowledge from patents?",
                jurisdiction=JurisdictionMode.INDIA,
                evidence_chunks=[chunk],
            )
            assert llm.last_metadata.status == expected_status
            assert resp.is_abstention is False
            assert "deterministic" in resp.answer.lower()
            assert resp.multilingual_context["generation_metadata"]["synthesis_mode"] == "deterministic_fallback"
            assert resp.multilingual_context["generation_metadata"]["fallback_reason"] == expected_status

    assert secret not in caplog.text


def test_gemini_malformed_and_safety_blocked_outputs_fall_back():
    """Empty text, malformed candidates, and safety blocks fall back safely to deterministic synthesis."""
    chunk = _make_chunk()
    bad_responses = [
        (_make_mock_genai_response(text="   "), "malformed_output"),
        (_make_mock_genai_response(text="", finish_reason="SAFETY", block_reason="SAFETY"), "safety_blocked"),
        (SimpleNamespace(text=None, candidates=[]), "malformed_output"),
    ]

    for bad_resp, expected_status in bad_responses:
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = bad_resp
        llm = LLMService(api_key="test-key", enabled=True, client=mock_client)
        generator = GroundedAnswerGenerator(llm_service=llm)
        resp = generator.generate(
            query="Which provision excludes traditional knowledge from patents?",
            jurisdiction=JurisdictionMode.INDIA,
            evidence_chunks=[chunk],
        )
        assert llm.last_metadata.status == expected_status
        assert resp.is_abstention is False
        assert resp.multilingual_context["generation_metadata"]["synthesis_mode"] == "deterministic_fallback"


def test_gemini_rejects_fabricated_citations_and_falls_back():
    """Hallucinated or altered citations in Gemini text are rejected and replaced by deterministic synthesis."""
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = _make_mock_genai_response(
        text="Traditional knowledge is excluded [Ref: doc-fake-act | Section 999 | v9]."
    )
    llm = LLMService(api_key="test-key", enabled=True, client=mock_client)
    generator = GroundedAnswerGenerator(llm_service=llm)

    resp = generator.generate(
        query="Which provision excludes traditional knowledge from patents?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[_make_chunk()],
    )
    assert resp.is_abstention is False
    assert "doc-fake-act" not in resp.answer
    assert "deterministic" in resp.answer.lower()
    assert resp.citations[0].document_id == "doc-patents-1970"
    assert resp.multilingual_context["generation_metadata"]["synthesis_mode"] == "deterministic_fallback"
    assert resp.multilingual_context["generation_metadata"]["fallback_reason"] == "gemini_validation_rejected"


def test_gemini_rejects_unsupported_claims_and_patentability_determinations():
    """Contradicted/unsupported claims or independent patentability determinations fail validation."""
    chunk = _make_chunk()
    bad_texts = [
        # Direct statutory contradiction
        "Traditional knowledge is patentable under Indian law [Ref: doc-patents-1970 | Section 3(p) | v1].",
        # Unsupported claim outside retrieved context
        "Every applicant must pay five lakh rupees fee under maritime shipping rules [Ref: doc-patents-1970 | Section 3(p) | v1].",
        # Unauthorized independent patentability determination
        "We certify your invention is definitely patentable and guaranteed a patent under Section 3(p) [Ref: doc-patents-1970 | Section 3(p) | v1].",
    ]

    for bad_text in bad_texts:
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = _make_mock_genai_response(text=bad_text)
        llm = LLMService(api_key="test-key", enabled=True, client=mock_client)
        generator = GroundedAnswerGenerator(llm_service=llm)

        resp = generator.generate(
            query="Which provision excludes traditional knowledge from patents?",
            jurisdiction=JurisdictionMode.INDIA,
            evidence_chunks=[chunk],
        )
        assert resp.multilingual_context["generation_metadata"]["synthesis_mode"] == "deterministic_fallback"
        assert "deterministic" in resp.answer.lower()
        assert "definitely patentable" not in resp.answer.lower()


def test_gemini_jurisdiction_preservation():
    """Cross-jurisdictional leaks in Gemini output (INTERNATIONAL citation under INDIA) trigger fallback."""
    india_chunk = _make_chunk()
    intl_chunk = _make_chunk(
        chunk_id="doc-cbd-1992-art-15",
        doc_id="doc-cbd-1992",
        sec_ref="Article 15",
        title="Convention on Biological Diversity",
        authority="United Nations",
        jurisdiction=Jurisdiction.INTERNATIONAL,
        doc_type=DocumentType.TREATY,
        content="Article 15 recognizes the sovereign rights of States over their natural resources.",
    )

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = _make_mock_genai_response(
        text="Article 15 governs Indian patents [Ref: doc-cbd-1992 | Article 15 | v1]."
    )
    llm = LLMService(api_key="test-key", enabled=True, client=mock_client)
    generator = GroundedAnswerGenerator(llm_service=llm)

    resp = generator.generate(
        query="Which Indian patent provision excludes traditional knowledge?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[india_chunk, intl_chunk],
    )
    assert resp.multilingual_context["generation_metadata"]["synthesis_mode"] == "deterministic_fallback"
    assert all(c.jurisdiction == Jurisdiction.INDIA for c in resp.citations)


def test_gemini_temporal_unknown_preservation():
    """Gemini response stripping UNKNOWN temporal qualification from UNKNOWN-status chunks is rejected."""
    unknown_chunk = _make_chunk(
        chunk_id="doc-draft-2024-rule-1",
        doc_id="doc-draft-2024",
        sec_ref="Draft Rule 1",
        title="Unnotified Draft Patent Amendment Rules 2024",
        status=LegalStatus.PENDING,
        content="Draft Rule 1 proposes procedural timelines; effective date is unnotified and temporal status is UNKNOWN.",
    )

    # Bad Gemini answer omits UNKNOWN
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = _make_mock_genai_response(
        text="Draft Rule 1 establishes procedural timelines currently in force [Ref: doc-draft-2024 | Draft Rule 1 | v1]."
    )
    llm = LLMService(api_key="test-key", enabled=True, client=mock_client)
    generator = GroundedAnswerGenerator(llm_service=llm)

    resp = generator.generate(
        query="What is the effective status of unnotified Draft Rule 1?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[unknown_chunk],
    )
    assert resp.multilingual_context["generation_metadata"]["synthesis_mode"] == "deterministic_fallback"


def test_gemini_safe_abstention_prevents_external_call():
    """Out-of-domain or empty evidence must abstain BEFORE invoking Gemini API."""
    mock_client = MagicMock()
    llm = LLMService(api_key="test-key", enabled=True, client=mock_client)
    generator = GroundedAnswerGenerator(llm_service=llm)

    resp_empty = generator.generate(
        query="Which provision covers Section 3(p)?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[],
    )
    assert resp_empty.is_abstention is True
    assert resp_empty.evidence_indicator == EvidenceLevel.ABSTAIN

    resp_ood = generator.generate(
        query="What are the GST return deadlines and income tax slabs?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[_make_chunk()],
    )
    assert resp_ood.is_abstention is True
    mock_client.models.generate_content.assert_not_called()


def test_privacy_guard_blocks_restricted_tkdl_external_dispatch():
    """Confidential or TKDL-referenced sources must never be dispatched to external Gemini API."""
    tkdl_chunk = _make_chunk(
        chunk_id="tkdl-restricted-1",
        doc_id="doc-tkdl-internal",
        title="Confidential TKDL Extract",
        sec_ref="TKDL-01",
    )
    mock_client = MagicMock()
    llm = LLMService(api_key="test-key", enabled=True, client=mock_client)
    generator = GroundedAnswerGenerator(llm_service=llm)

    resp = generator.generate(
        query="Summarize Confidential TKDL Extract TKDL-01",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[tkdl_chunk],
    )
    assert resp.multilingual_context["generation_metadata"]["fallback_reason"] == "restricted_evidence_local_only"
    mock_client.models.generate_content.assert_not_called()


def test_report_composer_and_synthesis_engine_gemini_validation_and_fallback():
    """SynthesisEngine reuses ReportComposer.compose_report for GroundedResearchReport and validates Gemini summary."""
    ev = EvidenceRecord(
        evidence_id="ev-01",
        workflow_id="wf-gem-1",
        task_id="t-01",
        task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER,
        source_document_id="doc-patents-1970",
        source_title="The Patents Act, 1970",
        legal_provision="Section 3(p)",
        jurisdiction=Jurisdiction.INDIA,
        temporal_status=EvidenceTemporalStatus.UNKNOWN,
        verification_status=EvidenceVerificationStatus.VERIFIED,
        citation_text="[Ref: doc-patents-1970 | Section 3(p) | v1]",
        supporting_excerpt="Traditional knowledge as such is excluded from patentability.",
        retrieval_metadata={"version_id": "v1", "authority": "Controller General of Patents"},
        referencing_task_ids=["t-01"],
    )
    finding = SpecialistFinding(
        finding_id="f-01",
        task_id="t-01",
        task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER,
        statement="Traditional knowledge as such is excluded from patentability.",
        evidence_ids=["ev-01"],
        jurisdiction=JurisdictionMode.INDIA,
    )
    pkg = AggregatedEvidencePackage(
        workflow_id="wf-gem-1",
        status=AggregationStatus.COMPLETE,
        source_task_ids=["t-01"],
        verified_evidence=[ev],
        findings=[finding],
    )

    # Case 1: Bad Gemini enhancement citing fabricated ref -> ReportComposer deterministic baseline kept
    mock_client_bad = MagicMock()
    mock_client_bad.models.generate_content.return_value = _make_mock_genai_response(
        text="Executive summary with hallucinated tag [Ref: doc-fake | Art 99 | v1]."
    )
    engine_bad = SynthesisEngine(llm_service=LLMService(api_key="test-key", enabled=True, client=mock_client_bad))
    report_bad = engine_bad.synthesize_report(user_objective="Section 3(p) check", package=pkg)
    assert isinstance(report_bad, GroundedResearchReport)
    assert "doc-fake" not in report_bad.executive_summary
    assert "Key Grounded Findings" in report_bad.executive_summary

    # Case 2: Valid Gemini enhancement preserving citation and temporal UNKNOWN note -> accepted
    mock_client_good = MagicMock()
    mock_client_good.models.generate_content.return_value = _make_mock_genai_response(
        text="Section 3(p) excludes traditional knowledge from patentability [Ref: doc-patents-1970 | Section 3(p) | v1]. Temporal status remains UNKNOWN pending verification."
    )
    engine_good = SynthesisEngine(llm_service=LLMService(api_key="test-key", enabled=True, client=mock_client_good))
    report_good = engine_good.synthesize_report(user_objective="Section 3(p) check", package=pkg)
    assert isinstance(report_good, GroundedResearchReport)
    assert "Temporal status remains UNKNOWN" in report_good.executive_summary
