"""Grounded answer generation orchestrator with two-tier verification.

Executes the post-retrieval verification pipeline defined in ARCHITECTURE.md Section 4:
    Draft Answer
    -> Claim Extraction
    -> Claim-to-Evidence Alignment
    -> Citation Verification
    -> Safety / Safe Abstention Gate
    -> Final Grounded Answer with Disclaimers
"""

import re
from typing import Any, Dict, List, Optional, Union

from backend.app.core.constants import (
    DocumentType,
    EvidenceLevel,
    Jurisdiction,
    JurisdictionMode,
    LEGAL_DISCLAIMER,
    LegalStatus,
)
from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.query import QueryResponse
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.schemas.verification import AbstentionDecision, AlignmentStatus, AtomicClaim, CitationVerificationResult
from backend.app.services.generation.language_policy import ResponseLanguageValidator
from backend.app.services.generation.llm_service import LLMService
from backend.app.services.multilingual.language_detector import LanguageDetectionService
from backend.app.services.retrieval.query_framing import QueryFraming
from backend.app.services.retrieval.reranker import VALID_PRODUCT_CATEGORIES
from backend.app.services.verification.abstention import SafeAbstentionService
from backend.app.services.verification.citation import CitationVerifier
from backend.app.services.verification.claim_alignment import ClaimAlignmentVerifier


class GroundedAnswerGenerator:
    """Coordinates grounded text synthesis and strict two-tier post-generation verification."""

    _LANGUAGE_LABELS: Dict[LanguageCode, str] = {
        LanguageCode.ENGLISH: "English (en)",
        LanguageCode.HINDI: "Hindi in Devanagari script (hi)",
        LanguageCode.TELUGU: "Telugu in Telugu script (te)",
        LanguageCode.TAMIL: "Tamil in Tamil script (ta)",
        LanguageCode.KANNADA: "Kannada in Kannada script (kn)",
        LanguageCode.MALAYALAM: "Malayalam in Malayalam script (ml)",
    }

    def __init__(
        self,
        llm_service: Optional[LLMService] = None,
        citation_verifier: Optional[CitationVerifier] = None,
        claim_verifier: Optional[ClaimAlignmentVerifier] = None,
        abstention_service: Optional[SafeAbstentionService] = None,
        multilingual_synthesis: Optional[Any] = None,
        language_detector: Optional[LanguageDetectionService] = None,
        language_validator: Optional[ResponseLanguageValidator] = None,
    ):
        self.llm_service = llm_service or LLMService()
        self.citation_verifier = citation_verifier or CitationVerifier()
        self.claim_verifier = claim_verifier or ClaimAlignmentVerifier()
        self.abstention_service = abstention_service or SafeAbstentionService()
        self.multilingual_synthesis = multilingual_synthesis
        self.language_detector = language_detector or LanguageDetectionService()
        self.language_validator = language_validator or ResponseLanguageValidator(self.language_detector)

    @classmethod
    def _coerce_language_code(cls, lang: Optional[Union[LanguageCode, str]]) -> Optional[LanguageCode]:
        """Safely coerce a language enum or code string into LanguageCode."""
        if not lang:
            return None
        if isinstance(lang, LanguageCode):
            return lang
        try:
            return LanguageCode(str(lang).strip().lower())
        except ValueError:
            return None

    def _resolve_languages(
        self,
        clean_query: str,
        query_language: Optional[Union[LanguageCode, str]],
        response_language: Optional[Union[LanguageCode, str]],
        bilingual_projection: Optional[Dict[str, Any]],
    ) -> tuple[LanguageCode, LanguageCode]:
        """Resolve query_language independently from target response_language."""
        source_lang = self._coerce_language_code(query_language)
        if source_lang in (LanguageCode.UNKNOWN, LanguageCode.UNSUPPORTED, None):
            proj_lang = bilingual_projection.get("source_language") if bilingual_projection else None
            source_lang = self._coerce_language_code(proj_lang)
        if source_lang in (LanguageCode.UNKNOWN, LanguageCode.UNSUPPORTED, None):
            det_res = self.language_detector.detect_language(clean_query)
            source_lang = det_res[0] if isinstance(det_res, tuple) else det_res
        if source_lang in (LanguageCode.UNKNOWN, LanguageCode.UNSUPPORTED, None):
            source_lang = LanguageCode.ENGLISH

        target_lang = self._coerce_language_code(response_language)
        if target_lang in (LanguageCode.UNKNOWN, LanguageCode.UNSUPPORTED, None):
            target_lang = source_lang

        return source_lang, target_lang

    def get_multilingual_synthesis(self):
        """Lazily initialize MultilingualAnswerSynthesisService to prevent circular imports."""
        if self.multilingual_synthesis is None:
            from backend.app.services.multilingual.synthesis import MultilingualAnswerSynthesisService
            self.multilingual_synthesis = MultilingualAnswerSynthesisService()
        return self.multilingual_synthesis

    def build_grounding_prompt(
        self,
        query: str,
        jurisdiction: JurisdictionMode,
        evidence_chunks: List[RetrievedChunk],
        query_language: Optional[Union[LanguageCode, str]] = None,
        response_language: Optional[Union[LanguageCode, str]] = None,
    ) -> str:
        """Construct constrained system prompt enforcing citation, jurisdiction, and response-language separation."""
        q_lang = self._coerce_language_code(query_language) or LanguageCode.ENGLISH
        r_lang = self._coerce_language_code(response_language) or LanguageCode.ENGLISH
        q_label = self._LANGUAGE_LABELS.get(q_lang, "English (en)")
        r_label = self._LANGUAGE_LABELS.get(r_lang, "English (en)")

        language_block = (
            f"LANGUAGE SEPARATION POLICY:\n"
            f"- QUERY LANGUAGE: {q_label} (language in which the user asked the question)\n"
            f"- MANDATORY RESPONSE LANGUAGE: {r_label} (ALL explanatory prose MUST be written strictly in {r_label}, even if the query is in another language)\n"
            f"- CITATION LANGUAGE: English (en) — Canonical Source Language (NEVER translate citation tags [Ref: ...], statutory section/article/rule numbers, Act/Treaty titles, Latin botanical binomials, or direct statutory quotations; preserve quoted excerpts verbatim in double quotes labeled '(Original Source — en)')\n\n"
        )

        if jurisdiction == JurisdictionMode.COMPARATIVE:
            india_chunks = [c for c in evidence_chunks if c.metadata.jurisdiction == Jurisdiction.INDIA]
            intl_chunks = [c for c in evidence_chunks if c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL]

            context_blocks = []
            context_blocks.append("=== JURISDICTION 1: INDIAN DOMESTIC STATUTORY EVIDENCE ===")
            if india_chunks:
                for i, c in enumerate(india_chunks[:4], 1):
                    meta = c.metadata
                    tag = f"[Ref: {meta.document_id} | {meta.section_ref} | {meta.version_id}]"
                    temp_val = meta.status.value if hasattr(meta.status, "value") else str(meta.status)
                    context_blocks.append(
                        f"-- Indian Source {i} ({meta.document_type.value}) --\n"
                        f"Citation Tag: {tag}\n"
                        f"Document: {meta.title}\n"
                        f"Authority: {meta.authority}\n"
                        f"Provision: {meta.section_ref}\n"
                        f"Temporal Status: {temp_val}\n"
                        f"Content:\n{c.content}\n"
                    )
            else:
                context_blocks.append("(No Indian domestic statutory chunks retrieved for this inquiry)\n")

            context_blocks.append("=== JURISDICTION 2: INTERNATIONAL INSTRUMENTS EVIDENCE ===")
            if intl_chunks:
                for i, c in enumerate(intl_chunks[:4], 1):
                    meta = c.metadata
                    tag = f"[Ref: {meta.document_id} | {meta.section_ref} | {meta.version_id}]"
                    temp_val = meta.status.value if hasattr(meta.status, "value") else str(meta.status)
                    context_blocks.append(
                        f"-- International Source {i} ({meta.document_type.value}) --\n"
                        f"Citation Tag: {tag}\n"
                        f"Document: {meta.title}\n"
                        f"Authority: {meta.authority}\n"
                        f"Provision: {meta.section_ref}\n"
                        f"Temporal Status: {temp_val}\n"
                        f"Content:\n{c.content}\n"
                    )
            else:
                context_blocks.append("(No international instrument chunks retrieved for this inquiry)\n")

            context_str = "\n".join(context_blocks)
            prompt = (
                f"You are IP-SAKTI Sahayak, an AI research assistant specializing in Ayurvedic intellectual "
                f"property rights (IPR), traditional knowledge, access and benefit sharing (ABS), and regulatory compliance.\n\n"
                f"{language_block}"
                f"STRICT COMPARATIVE INSTRUCTIONS:\n"
                f"1. Write all explanatory prose strictly in {r_label}.\n"
                f"2. Structure your guidance into 3 clear headings (translated or labeled clearly for {r_label}, preserving English domain terms where canonical):\n"
                f"   - '1. Indian Domestic Statutory Position'\n"
                f"   - '2. International Legal Frameworks'\n"
                f"   - '3. Comparative Observations & Jurisdictional Boundaries'\n"
                f"3. Every substantive assertion must be followed immediately by its exact unchanged Citation Tag [Ref: ...].\n"
                f"4. NEVER cite Indian sections under international headings or vice versa.\n"
                f"5. Explicitly preserve Temporal Status (ACTIVE, INACTIVE, or UNKNOWN); never convert UNKNOWN or INACTIVE to ACTIVE.\n"
                f"6. Do NOT invent statutory provisions, citations, or legal conclusions.\n"
                f"7. Do NOT independently determine patentability or regulatory approval eligibility.\n"
                f"8. If evidence is missing on either side, explicitly state the evidentiary gap in {r_label}.\n\n"
                f"ACTIVE JURISDICTION: COMPARATIVE (Dual-Retrieval)\n"
                f"USER QUERY ({q_lang.value}): {query}\n\n"
                f"RELIABLE EVIDENCE CONTEXT (Source Language: en):\n{context_str}\n\n"
                f"GROUNDED COMPARATIVE ANSWER (in {r_label}):"
            )
            return prompt

        scoped_chunks = [
            c for c in evidence_chunks if c.metadata.jurisdiction.value == jurisdiction.value
        ]
        context_blocks = []
        for i, c in enumerate(scoped_chunks[:5], 1):
            meta = c.metadata
            tag = f"[Ref: {meta.document_id} | {meta.section_ref} | {meta.version_id}]"
            source_nature = "Primary Statute / Treaty" if meta.document_type in [DocumentType.STATUTE, DocumentType.TREATY] else "Subordinate Rule / Advisory"
            if meta.status == LegalStatus.PENDING:
                temp_val = "UNKNOWN (Pending / Unnotified)"
            elif meta.status in (LegalStatus.REPEALED, LegalStatus.SUPERSEDED):
                temp_val = f"INACTIVE ({meta.status.value})"
            else:
                temp_val = f"ACTIVE ({meta.status.value})"
            context_blocks.append(
                f"--- SOURCE CHUNK {i} ({source_nature}) ---\n"
                f"Citation Tag: {tag}\n"
                f"Document: {meta.title}\n"
                f"Authority: {meta.authority}\n"
                f"Provision: {meta.section_ref} (Pages {c.page_start}-{c.page_end})\n"
                f"Temporal Status: {temp_val}\n"
                f"Hierarchy: {c.parent_context}\n"
                f"Content:\n{c.content}\n"
            )

        context_str = "\n".join(context_blocks)

        prompt = (
            f"You are IP-SAKTI Sahayak, an AI research assistant specializing in Ayurvedic intellectual "
            f"property rights (IPR), traditional knowledge, access and benefit sharing (ABS), and regulatory compliance.\n\n"
            f"{language_block}"
            f"STRICT INSTRUCTIONS:\n"
            f"1. Answer the query concisely using ONLY the provided Source Chunks below, writing ALL explanatory prose strictly in {r_label}.\n"
            f"2. Every substantive assertion must be immediately followed by the exact unchanged Citation Tag [Ref: ...] provided (do NOT translate tags or section numbers).\n"
            f"3. Keep any quoted statutory excerpts in verbatim English inside double quotes labeled '(Original Source — en)'.\n"
            f"4. Preserve exact jurisdiction boundaries ({jurisdiction.value}) and distinguish primary legislation from subordinate rules.\n"
            f"5. Preserve Temporal Status distinctions (ACTIVE, INACTIVE, UNKNOWN); never present UNKNOWN or INACTIVE rules as in force.\n"
            f"6. Do NOT invent legal provisions, section numbers, citations, or effective dates.\n"
            f"7. Do NOT provide legal advice or independently determine patentability or legal eligibility.\n"
            f"8. If the provided chunks are insufficient to answer the query, state what is missing in {r_label}.\n\n"
            f"ACTIVE JURISDICTION: {jurisdiction.value}\n"
            f"USER QUERY ({q_lang.value}): {query}\n\n"
            f"RELIABLE EVIDENCE CONTEXT (Source Language: en):\n{context_str}\n\n"
            f"GROUNDED ANSWER (in {r_label}):"
        )
        return prompt

    @staticmethod
    def _contains_restricted_evidence(evidence_chunks: List[RetrievedChunk]) -> bool:
        """Prevent confidential, TKDL-referenced, or unverified chunks from leaving the local boundary."""
        for c in evidence_chunks:
            meta = getattr(c, "metadata", None)
            if meta is None:
                return True
            meta_blob = " ".join(
                str(x or "")
                for x in (meta.document_id, meta.title, meta.source_url, meta.source_snapshot, getattr(c, "notes", None))
            ).lower()
            if any(tok in meta_blob for tok in ("tkdl", "confidential", "unverified")):
                return True
        return False

    @staticmethod
    def _build_comparative_breakdown(
        active_jurisdiction: JurisdictionMode,
        evidence_chunks: List[RetrievedChunk],
    ) -> Optional[Dict[str, Any]]:
        if active_jurisdiction != JurisdictionMode.COMPARATIVE:
            return None
        india_count = sum(1 for c in evidence_chunks if c.metadata.jurisdiction == Jurisdiction.INDIA)
        intl_count = sum(1 for c in evidence_chunks if c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL)
        return {
            "india_chunks_retrieved": india_count,
            "international_chunks_retrieved": intl_count,
            "india_gap_detected": (india_count == 0),
            "international_gap_detected": (intl_count == 0),
        }

    @staticmethod
    def _build_statutory_excerpts(evidence_chunks: List[RetrievedChunk]) -> List[Dict[str, Any]]:
        return [
            {
                "chunk_id": getattr(c, "id", None) or getattr(c, "chunk_id", None) or f"chunk-{i}",
                "document_id": c.metadata.document_id,
                "title": c.metadata.title,
                "section_ref": c.metadata.section_ref,
                "version_id": c.metadata.version_id,
                "authority": c.metadata.authority,
                "jurisdiction": (
                    c.metadata.jurisdiction.value
                    if hasattr(c.metadata.jurisdiction, "value")
                    else str(c.metadata.jurisdiction)
                ),
                "temporal_status": (
                    c.metadata.status.value
                    if hasattr(c.metadata.status, "value")
                    else str(getattr(c.metadata, "status", "IN_FORCE"))
                ),
                "formatted_ref": f"[Ref: {c.metadata.document_id} | {meta_sec} | {c.metadata.version_id}]"
                if (meta_sec := c.metadata.section_ref) is not None
                else f"[Ref: {c.metadata.document_id} | | {c.metadata.version_id}]",
                "excerpt_text": c.content,
            }
            for i, c in enumerate(evidence_chunks[:5], 1)
        ]

    def _build_generation_metadata(
        self,
        *,
        synthesis_mode: str,
        fallback_reason: Optional[str],
        query_language: LanguageCode,
        response_language: LanguageCode,
    ) -> Dict[str, Any]:
        llm_meta = getattr(self.llm_service, "last_metadata", None)
        return {
            "synthesis_mode": synthesis_mode,
            "fallback_reason": fallback_reason,
            "query_language": query_language.value,
            "response_language": response_language.value,
            "citation_language": "en",
            "llm_status": getattr(llm_meta, "status", None) if llm_meta else None,
            "model_name": getattr(llm_meta, "model_name", None) if llm_meta else None,
            "latency_ms": getattr(llm_meta, "latency_ms", None) if synthesis_mode == "gemini_validated" and llm_meta else None,
            "total_tokens": getattr(llm_meta, "total_tokens", None) if synthesis_mode == "gemini_validated" and llm_meta else None,
        }

    def _check_jurisdiction_boundaries(
        self,
        active_jurisdiction: JurisdictionMode,
        citations: List[Any],
        evidence_chunks: List[RetrievedChunk],
    ) -> bool:
        cit_jurs = {c.jurisdiction for c in citations}
        if active_jurisdiction == JurisdictionMode.INDIA and Jurisdiction.INTERNATIONAL in cit_jurs:
            return False
        if active_jurisdiction == JurisdictionMode.INTERNATIONAL and Jurisdiction.INDIA in cit_jurs:
            return False
        if active_jurisdiction == JurisdictionMode.COMPARATIVE:
            has_india_ev = any(c.metadata.jurisdiction == Jurisdiction.INDIA for c in evidence_chunks)
            has_intl_ev = any(c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL for c in evidence_chunks)
            if has_india_ev and Jurisdiction.INDIA not in cit_jurs:
                return False
            if has_intl_ev and Jurisdiction.INTERNATIONAL not in cit_jurs:
                return False
        return True

    def _validate_external_draft(
        self,
        draft_text: str,
        *,
        clean_query: str,
        active_jurisdiction: JurisdictionMode,
        evidence_chunks: List[RetrievedChunk],
        framing: Optional[QueryFraming],
        target_lang: LanguageCode = LanguageCode.ENGLISH,
        failure_reason_out: Optional[List[str]] = None,
    ) -> Optional[tuple[str, List[AtomicClaim], CitationVerificationResult, AbstentionDecision]]:
        """Validate Gemini response strictly across language policy, claims, citations, jurisdiction, temporal state, and abstention."""
        def _reject(reason: str) -> None:
            if failure_reason_out is not None:
                failure_reason_out.append(reason)
            return None

        if not isinstance(draft_text, str) or not draft_text.strip():
            return _reject("gemini_validation_rejected")

        stripped = draft_text.strip()
        if len(stripped) > 12000:
            return _reject("gemini_validation_rejected")

        # 0. Deterministic Response-Language Enforcement
        lang_res = self.language_validator.validate(stripped, target_lang)
        if not lang_res.is_valid:
            return _reject("response_language_mismatch")

        # Reject unauthorized independent patentability or legal eligibility determinations
        if re.search(
            r"\b(we\s+(?:grant|certify|approve)|guaranteed\s+(?:to\s+(?:obtain|receive)\s+a?\s*)?patent|"
            r"is\s+definitely\s+patentable|hereby\s+determine\s+patentability)\b",
            stripped,
            re.IGNORECASE,
        ):
            return _reject("gemini_validation_rejected")

        # Check temporal preservation when evidence or query indicates UNKNOWN or INACTIVE status
        evidence_statuses = {
            (c.metadata.status.value if hasattr(c.metadata.status, "value") else str(c.metadata.status)).upper()
            for c in evidence_chunks
        }
        requires_unknown = "PENDING" in evidence_statuses or "UNKNOWN" in evidence_statuses or bool(
            re.search(r"\b(unnotified|draft\s+.*rules?)\b", clean_query, re.IGNORECASE)
        )
        requires_inactive = (
            "INACTIVE" in evidence_statuses
            or "REPEALED" in evidence_statuses
            or "SUPERSEDED" in evidence_statuses
        )
        if requires_unknown and "unknown" not in stripped.lower() and "unnotified" not in stripped.lower():
            return _reject("gemini_validation_rejected")
        if requires_inactive and not any(tok in stripped.lower() for tok in ("inactive", "repealed", "superseded")):
            return _reject("gemini_validation_rejected")

        # 1. Citation Verification: must verify cleanly and preserve at least 1 valid tag
        citation_result = self.citation_verifier.verify_citations(stripped, evidence_chunks)
        if not citation_result.is_valid or not citation_result.citations:
            return _reject("gemini_validation_rejected")

        # 2. Jurisdiction Boundary Verification on emitted citations
        if not self._check_jurisdiction_boundaries(active_jurisdiction, citation_result.citations, evidence_chunks):
            return _reject("gemini_validation_rejected")

        # 3. Claim Extraction & Strict Alignment Verification (zero contradicted or unsupported claims)
        claims = self.claim_verifier.extract_atomic_claims(stripped)
        if not claims:
            return _reject("gemini_validation_rejected")
        claims = self.claim_verifier.verify_alignment(claims, evidence_chunks, jurisdiction=active_jurisdiction)
        if any(
            not c.is_supported or c.alignment_status in (AlignmentStatus.CONTRADICTED, AlignmentStatus.UNSUPPORTED)
            for c in claims
        ):
            return _reject("gemini_validation_rejected")

        # 4. Post-generation Safe Abstention Verification
        decision = self.abstention_service.evaluate_abstention(
            query=clean_query,
            retrieved_chunks=evidence_chunks,
            jurisdiction=active_jurisdiction,
            claims=claims,
            citation_result=citation_result,
            framing=framing,
        )
        if decision.should_abstain:
            return _reject("gemini_validation_rejected")

        return stripped, claims, citation_result, decision

    def _validate_external_multilingual_draft(
        self,
        draft_text: str,
        *,
        target_lang: LanguageCode,
        clean_query: str,
        active_jurisdiction: JurisdictionMode,
        evidence_chunks: List[RetrievedChunk],
        framing: Optional[QueryFraming],
        botanical_entities: Optional[List[Any]] = None,
        failure_reason_out: Optional[List[str]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Validate cross-lingual Indic Gemini output against script policy, canonical citations, and claims."""
        def _reject(reason: str) -> None:
            if failure_reason_out is not None:
                failure_reason_out.append(reason)
            return None

        if not isinstance(draft_text, str) or not draft_text.strip():
            return _reject("gemini_validation_rejected")

        stripped = draft_text.strip()
        if len(stripped) > 12000:
            return _reject("gemini_validation_rejected")

        # 0. Deterministic Response-Language Enforcement
        lang_res = self.language_validator.validate(stripped, target_lang)
        if not lang_res.is_valid:
            return _reject("response_language_mismatch")

        # Reject unauthorized independent patentability determinations
        if re.search(
            r"\b(we\s+(?:grant|certify|approve)|guaranteed\s+(?:to\s+(?:obtain|receive)\s+a?\s*)?patent|"
            r"is\s+definitely\s+patentable|hereby\s+determine\s+patentability)\b",
            stripped,
            re.IGNORECASE,
        ):
            return _reject("gemini_validation_rejected")

        # Temporal preservation check
        evidence_statuses = {
            (c.metadata.status.value if hasattr(c.metadata.status, "value") else str(c.metadata.status)).upper()
            for c in evidence_chunks
        }
        requires_unknown = "PENDING" in evidence_statuses or "UNKNOWN" in evidence_statuses or bool(
            re.search(r"\b(unnotified|draft\s+.*rules?)\b", clean_query, re.IGNORECASE)
        )
        requires_inactive = (
            "INACTIVE" in evidence_statuses
            or "REPEALED" in evidence_statuses
            or "SUPERSEDED" in evidence_statuses
        )
        lowered = stripped.lower()
        if requires_unknown and not any(
            tok in lowered
            for tok in ("unknown", "unnotified", "pending", "अज्ञात", "గుర్తించబడలేదు", "తెలియదు", "தெரியாத", "ಅಜ್ಞಾತ", "അജ്ഞാതമായ")
        ):
            return _reject("gemini_validation_rejected")
        if requires_inactive and not any(
            tok in lowered
            for tok in ("inactive", "repealed", "superseded", "निष्क्रिय", "निरस्त", "నిష్క్రియ", "రద్దు", "செயலற்ற", "ನಿಷ್ಕ್ರಿಯ", "നിഷ്ക്രിയ")
        ):
            return _reject("gemini_validation_rejected")

        ml_synth = self.get_multilingual_synthesis()

        # 1. Canonical Citation Preservation
        citation_result = ml_synth.citation_preserver.verify_multilingual_citations(stripped, evidence_chunks)
        if not citation_result.is_valid or not citation_result.citations:
            return _reject("gemini_validation_rejected")

        # 2. Jurisdiction Boundary Verification
        if not self._check_jurisdiction_boundaries(active_jurisdiction, citation_result.citations, evidence_chunks):
            return _reject("gemini_validation_rejected")

        # 3. Multilingual Claim Extraction, Evidence Alignment, and Contradiction Checks
        claims = ml_synth.claim_extractor.extract_claims(
            text=stripped,
            source_language=target_lang,
            active_jurisdiction=active_jurisdiction,
        )
        if not claims:
            return _reject("gemini_validation_rejected")
        verified_claims, verification_summary = ml_synth.claim_verifier.verify_multilingual_claims(
            claims=claims,
            evidence_chunks=evidence_chunks,
            active_jurisdiction=active_jurisdiction,
        )
        if not verification_summary.is_admissible or verification_summary.contradicted_claims > 0:
            return _reject("gemini_validation_rejected")
        contradictions = ml_synth.contradiction_detector.detect_contradictions(
            claims=verified_claims,
            evidence_chunks=evidence_chunks,
            active_jurisdiction=active_jurisdiction,
        )
        if contradictions:
            return _reject("gemini_validation_rejected")

        # 4. Safe Abstention Gate
        decision = self.abstention_service.evaluate_abstention(
            query=clean_query,
            retrieved_chunks=evidence_chunks,
            jurisdiction=active_jurisdiction,
            claims=None,
            citation_result=citation_result,
            framing=framing,
        )
        if decision.should_abstain:
            return _reject("gemini_validation_rejected")

        # Botanical & temporal metadata alignment
        botanical_ambiguous = False
        botanical_candidates: List[str] = []
        if botanical_entities:
            for b in botanical_entities:
                if getattr(b, "is_ambiguous", False) or getattr(b, "ambiguity_status", "") != "UNAMBIGUOUS":
                    botanical_ambiguous = True
                    for cand in getattr(b, "candidate_species", []):
                        botanical_candidates.append(cand.binomial)

        return {
            "answer": stripped,
            "claims": verified_claims,
            "verification_summary": verification_summary,
            "contradictions": contradictions,
            "citation_result": citation_result,
            "decision": decision,
            "botanical_ambiguity_present": botanical_ambiguous,
            "botanical_candidate_taxa": botanical_candidates,
            "temporal_status": next(iter(evidence_statuses), "IN_FORCE") if evidence_statuses else "IN_FORCE",
        }

    def generate_deterministic_synthesis(
        self,
        query: str,
        jurisdiction: JurisdictionMode,
        evidence_chunks: List[RetrievedChunk],
    ) -> str:
        """Deterministic rule-based synthesis when cloud LLM is unconfigured or in offline mode."""
        clean_q = query.lower()

        # Handle COMPARATIVE mode deterministic synthesis
        if jurisdiction == JurisdictionMode.COMPARATIVE:
            india_chunks = [c for c in evidence_chunks if c.metadata.jurisdiction == Jurisdiction.INDIA]
            intl_chunks = [c for c in evidence_chunks if c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL]

            lines = [
                "Comparative Legal Guidance (Indian Domestic Law vs. International Instruments):",
                "",
                "1. Indian Domestic Statutory Position:",
            ]
            if india_chunks:
                for i, c in enumerate(india_chunks[:3], 1):
                    meta = c.metadata
                    tag = f"[Ref: {meta.document_id} | {meta.section_ref} | {meta.version_id}]"
                    clean_text = " ".join(c.content.split()[:40])
                    lines.append(f"{i}. Under {meta.title}, {meta.section_ref} provides: {clean_text}... {tag}")
            else:
                lines.append("Evidentiary Gap: No Indian domestic statutory or regulatory provisions were retrieved for this inquiry.")

            lines.append("")
            lines.append("2. International Legal Frameworks & Treaties:")
            if intl_chunks:
                for i, c in enumerate(intl_chunks[:3], 1):
                    meta = c.metadata
                    tag = f"[Ref: {meta.document_id} | {meta.section_ref} | {meta.version_id}]"
                    clean_text = " ".join(c.content.split()[:40])
                    lines.append(f"{i}. Under {meta.title}, {meta.section_ref} provides: {clean_text}... {tag}")
            else:
                lines.append("Evidentiary Gap: No international instruments or treaty provisions were retrieved for this inquiry.")

            lines.append("")
            lines.append("3. Comparative Observations & Jurisdictional Boundaries:")
            lines.append("- Indian domestic compliance is governed by national statutory bodies (e.g., National Biodiversity Authority, Controller General of Patents) under Indian legislation.")
            lines.append("- International treaties establish overarching multilateral frameworks, sovereign rights, prior informed consent (PIC), and patent minimum standards across contracting parties.")
            lines.append("- Substantive legal obligations in India require compliance with Indian domestic statutes regardless of broader international treaty provisions.")
            lines.append("")
            lines.append("Note: Generated via deterministic comparative synthesis (LLM inference unconfigured).")
            return "\n".join(lines)

        # Handle INTERNATIONAL mode deterministic synthesis
        if jurisdiction == JurisdictionMode.INTERNATIONAL:
            intl_scoped = [c for c in evidence_chunks if c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL]
            lines = [
                f"Statutory and regulatory guidance based on the curated knowledge corpus for {jurisdiction.value}:",
                "",
            ]
            for i, c in enumerate(intl_scoped[:3], 1):
                meta = c.metadata
                tag = f"[Ref: {meta.document_id} | {meta.section_ref} | {meta.version_id}]"
                clean_text = " ".join(c.content.split()[:40])
                lines.append(f"{i}. Under {meta.title}, {meta.section_ref} establishes provisions regarding {clean_text}... {tag}")
            lines.append("")
            lines.append("Note: Generated via deterministic statutory synthesis (LLM inference unconfigured).")
            return "\n".join(lines)

        # Handle INDIA domestic mode deterministic synthesis (preserves exact baseline)
        india_scoped = [c for c in evidence_chunks if c.metadata.jurisdiction == Jurisdiction.INDIA]
        # Premise correction for queries incorrectly presuming traditional knowledge is patentable
        is_tk_patent_premise = (
            re.search(r"\b(allow|allows|permit|permits|grant|grants|enable|enables|protect|protects)\b", clean_q)
            and re.search(r"\b(traditional\s+knowledge)\b", clean_q)
            and re.search(r"\bpatent\w*\b", clean_q)
        )

        lines = [
            f"Statutory and regulatory guidance based on the curated knowledge corpus for {jurisdiction.value}:",
            "",
        ]

        if is_tk_patent_premise:
            lines.append("Clarification on Statutory Premise: Under Indian patent law, traditional knowledge as such is NOT patentable. The Patents Act, 1970 does not contain a provision allowing traditional knowledge to be patented; on the contrary, it expressly excludes traditional knowledge from patentability.")
            lines.append("")

        # Use top 3 chunks strictly scoped to INDIA
        for i, c in enumerate(india_scoped[:3], 1):
            meta = c.metadata
            tag = f"[Ref: {meta.document_id} | {meta.section_ref} | {meta.version_id}]"
            clean_text = " ".join(c.content.split()[:40])
            lines.append(f"{i}. Under {meta.title}, {meta.section_ref} establishes provisions regarding {clean_text}... {tag}")

        lines.append("")
        lines.append("Note: Generated via deterministic statutory synthesis (LLM inference unconfigured).")
        return "\n".join(lines)

    def generate(
        self,
        query: str,
        jurisdiction: Optional[Union[Jurisdiction, JurisdictionMode, str]],
        evidence_chunks: List[RetrievedChunk],
        framing: Optional[QueryFraming] = None,
        product_category: Optional[str] = None,
        response_language: Optional[Union[LanguageCode, str]] = None,
        query_language: Optional[Union[LanguageCode, str]] = None,
        bilingual_projection: Optional[Dict[str, Any]] = None,
        botanical_entities: Optional[List[Any]] = None,
    ) -> QueryResponse:
        """Run the end-to-end RAG generation, claim alignment, and citation verification pipeline."""
        clean_query = query.strip()
        applied_cat = product_category if (product_category and product_category in VALID_PRODUCT_CATEGORIES) else None

        # Resolve typed active jurisdiction
        if jurisdiction is None:
            active_jurisdiction = JurisdictionMode.INDIA
        else:
            raw_jur = jurisdiction.value if hasattr(jurisdiction, "value") else str(jurisdiction)
            try:
                active_jurisdiction = JurisdictionMode(raw_jur)
            except ValueError:
                active_jurisdiction = JurisdictionMode.INDIA

        # Resolve source query language independently from target response language
        source_query_lang, target_lang = self._resolve_languages(
            clean_query, query_language, response_language, bilingual_projection
        )

        # Step 1: Pre-generation early abstention evaluation
        early_decision = self.abstention_service.evaluate_abstention(
            query=clean_query,
            retrieved_chunks=evidence_chunks,
            jurisdiction=jurisdiction,
            claims=None,
            citation_result=None,
            framing=framing,
        )

        if early_decision.should_abstain:
            abstention_gen_meta = {
                "synthesis_mode": "abstention",
                "fallback_reason": None,
                "query_language": source_query_lang.value,
                "response_language": target_lang.value,
                "citation_language": "en",
            }
            if target_lang != LanguageCode.ENGLISH:
                ml_synth = self.get_multilingual_synthesis()
                abstain_text = ml_synth._generate_abstention_text(target_lang, active_jurisdiction)
                disclaimer = ml_synth.LOCALIZED_DISCLAIMERS.get(target_lang, LEGAL_DISCLAIMER)
                return QueryResponse(
                    query=clean_query,
                    jurisdiction=active_jurisdiction,
                    answer=f"{abstain_text} ({early_decision.reason})",
                    citations=[],
                    evidence_indicator=early_decision.evidence_indicator,
                    is_abstention=True,
                    applied_category=applied_cat,
                    disclaimer=disclaimer,
                    multilingual_context={
                        "query_language": source_query_lang.value,
                        "response_language": target_lang.value,
                        "citation_language": "en",
                        "is_abstention": True,
                        "abstention_reason": early_decision.reason,
                        "generation_metadata": abstention_gen_meta,
                    },
                )
            return QueryResponse(
                query=clean_query,
                jurisdiction=active_jurisdiction,
                answer=f"Unable to provide substantive guidance: {early_decision.reason}",
                citations=[],
                evidence_indicator=early_decision.evidence_indicator,
                is_abstention=True,
                applied_category=applied_cat,
                disclaimer=LEGAL_DISCLAIMER,
                multilingual_context={
                    "query_language": source_query_lang.value,
                    "response_language": LanguageCode.ENGLISH.value,
                    "citation_language": "en",
                    "is_abstention": True,
                    "abstention_reason": early_decision.reason,
                    "generation_metadata": abstention_gen_meta,
                },
            )

        comparative_bd = self._build_comparative_breakdown(active_jurisdiction, evidence_chunks)

        # Step 2: Handle Multilingual Response Synthesis if Target Language is Indic
        # Preserve existing deterministic bypass of Gemini for same-language Indic requests (e.g., hi -> hi).
        # For cross-lingual Indic targets (e.g., en -> hi), allow Gemini with mandatory language + citation
        # validation and clean deterministic multilingual fallback on any mismatch or rejection.
        if target_lang != LanguageCode.ENGLISH:
            ml_synth = self.get_multilingual_synthesis()
            is_same_language_indic = source_query_lang == target_lang
            indic_fallback_reason: Optional[str] = None

            if not is_same_language_indic and self.llm_service.is_configured:
                if self._contains_restricted_evidence(evidence_chunks):
                    indic_fallback_reason = "restricted_evidence_local_only"
                else:
                    prompt = self.build_grounding_prompt(
                        clean_query,
                        active_jurisdiction,
                        evidence_chunks,
                        query_language=source_query_lang,
                        response_language=target_lang,
                    )
                    gemini_draft = self.llm_service.generate_text(prompt)
                    if gemini_draft:
                        val_reasons: List[str] = []
                        ml_validated = self._validate_external_multilingual_draft(
                            gemini_draft,
                            target_lang=target_lang,
                            clean_query=clean_query,
                            active_jurisdiction=active_jurisdiction,
                            evidence_chunks=evidence_chunks,
                            framing=framing,
                            botanical_entities=botanical_entities,
                            failure_reason_out=val_reasons,
                        )
                        if ml_validated is not None:
                            gen_meta = self._build_generation_metadata(
                                synthesis_mode="gemini_validated",
                                fallback_reason=None,
                                query_language=source_query_lang,
                                response_language=target_lang,
                            )
                            disclaimer = ml_synth.LOCALIZED_DISCLAIMERS.get(target_lang, LEGAL_DISCLAIMER)
                            return QueryResponse(
                                query=clean_query,
                                jurisdiction=active_jurisdiction,
                                answer=ml_validated["answer"],
                                citations=ml_validated["citation_result"].citations,
                                evidence_indicator=EvidenceLevel.HIGH
                                if any(c.metadata.document_type == DocumentType.STATUTE for c in evidence_chunks)
                                else EvidenceLevel.MEDIUM,
                                is_abstention=False,
                                applied_category=applied_cat,
                                comparative_breakdown=comparative_bd,
                                disclaimer=disclaimer,
                                multilingual_context={
                                    "query_language": source_query_lang.value,
                                    "response_language": target_lang.value,
                                    "citation_language": "en",
                                    "synthesis_mode": "gemini_validated",
                                    "generation_metadata": gen_meta,
                                    "claims": [c.model_dump() for c in ml_validated["claims"]],
                                    "claim_verification_summary": ml_validated["verification_summary"].model_dump(),
                                    "contradictions": [c.model_dump() for c in ml_validated["contradictions"]],
                                    "botanical_ambiguity_present": ml_validated["botanical_ambiguity_present"],
                                    "botanical_candidate_taxa": ml_validated["botanical_candidate_taxa"],
                                    "temporal_status": ml_validated["temporal_status"],
                                    "statutory_excerpts": self._build_statutory_excerpts(evidence_chunks),
                                },
                            )
                        indic_fallback_reason = val_reasons[0] if val_reasons else "gemini_validation_rejected"
                    else:
                        llm_meta = getattr(self.llm_service, "last_metadata", None)
                        indic_fallback_reason = getattr(llm_meta, "status", None) or "gemini_generation_failed"

            ml_res = ml_synth.synthesize(
                query=clean_query,
                jurisdiction=active_jurisdiction,
                evidence_chunks=evidence_chunks,
                query_language=source_query_lang,
                response_language=target_lang,
                botanical_entities=botanical_entities,
            )

            indic_synth_mode = "deterministic_fallback" if indic_fallback_reason else ml_res.synthesis_mode.value
            indic_gen_meta = self._build_generation_metadata(
                synthesis_mode=indic_synth_mode,
                fallback_reason=indic_fallback_reason,
                query_language=source_query_lang,
                response_language=target_lang,
            )

            # Post-generation abstention evaluation if claims contradicted or majority unsupported
            if ml_res.claim_verification_summary.contradicted_claims > 0 or not ml_res.claim_verification_summary.is_admissible:
                disclaimer = ml_synth.LOCALIZED_DISCLAIMERS.get(target_lang, LEGAL_DISCLAIMER)
                abstain_text = ml_synth._generate_abstention_text(target_lang, active_jurisdiction)
                return QueryResponse(
                    query=clean_query,
                    jurisdiction=active_jurisdiction,
                    answer=f"{abstain_text} ({ml_res.claim_verification_summary.notes})",
                    citations=[],
                    evidence_indicator=EvidenceLevel.ABSTAIN,
                    is_abstention=True,
                    applied_category=applied_cat,
                    disclaimer=disclaimer,
                    multilingual_context={
                        "query_language": source_query_lang.value,
                        "response_language": target_lang.value,
                        "citation_language": "en",
                        "synthesis_mode": indic_synth_mode,
                        "generation_metadata": indic_gen_meta,
                        "claims": [c.model_dump() for c in ml_res.claims],
                        "claim_verification_summary": ml_res.claim_verification_summary.model_dump(),
                        "contradictions": [c.model_dump() for c in ml_res.contradictions],
                        "is_abstention": True,
                    },
                )

            return QueryResponse(
                query=clean_query,
                jurisdiction=active_jurisdiction,
                answer=ml_res.answer_text,
                citations=ml_res.citations,
                evidence_indicator=EvidenceLevel.HIGH
                if any(c.metadata.document_type == DocumentType.STATUTE for c in evidence_chunks)
                else EvidenceLevel.MEDIUM,
                is_abstention=False,
                applied_category=applied_cat,
                comparative_breakdown=comparative_bd,
                disclaimer=ml_res.disclaimer,
                multilingual_context={
                    "query_language": source_query_lang.value,
                    "response_language": target_lang.value,
                    "citation_language": "en",
                    "synthesis_mode": indic_synth_mode,
                    "generation_metadata": indic_gen_meta,
                    "claims": [c.model_dump() for c in ml_res.claims],
                    "claim_verification_summary": ml_res.claim_verification_summary.model_dump(),
                    "contradictions": [c.model_dump() for c in ml_res.contradictions],
                    "botanical_ambiguity_present": ml_res.botanical_ambiguity_present,
                    "botanical_candidate_taxa": ml_res.botanical_candidate_taxa,
                    "temporal_status": ml_res.temporal_status,
                    "statutory_excerpts": self._build_statutory_excerpts(evidence_chunks),
                },
            )

        # Standard & Cross-Lingual English Target Pipeline (target_lang == en; e.g., en -> en, hi -> en, te -> en)
        # Step 2: Generate Draft Answer via Gemini (when enabled & permitted) + Mandatory Validation
        draft_answer: Optional[str] = None
        claims: List[AtomicClaim] = []
        citation_result: Optional[CitationVerificationResult] = None
        final_decision: Optional[AbstentionDecision] = None
        synthesis_mode = "deterministic"
        fallback_reason: Optional[str] = None

        if self.llm_service.is_configured and not self._contains_restricted_evidence(evidence_chunks):
            prompt = self.build_grounding_prompt(
                clean_query,
                active_jurisdiction,
                evidence_chunks,
                query_language=source_query_lang,
                response_language=LanguageCode.ENGLISH,
            )
            gemini_draft = self.llm_service.generate_text(prompt)
            if gemini_draft:
                val_reasons = []
                validated = self._validate_external_draft(
                    gemini_draft,
                    clean_query=clean_query,
                    active_jurisdiction=active_jurisdiction,
                    evidence_chunks=evidence_chunks,
                    framing=framing,
                    target_lang=LanguageCode.ENGLISH,
                    failure_reason_out=val_reasons,
                )
                if validated is not None:
                    draft_answer, claims, citation_result, final_decision = validated
                    synthesis_mode = "gemini_validated"
                else:
                    fallback_reason = val_reasons[0] if val_reasons else "gemini_validation_rejected"
            else:
                llm_meta = getattr(self.llm_service, "last_metadata", None)
                fallback_reason = getattr(llm_meta, "status", None) or "gemini_generation_failed"
        elif self.llm_service.is_configured:
            fallback_reason = "restricted_evidence_local_only"

        # Fallback to deterministic grounded synthesis whenever Gemini is disabled, unavailable, or rejected
        if not draft_answer:
            if fallback_reason and synthesis_mode == "deterministic":
                synthesis_mode = "deterministic_fallback"
            draft_answer = self.generate_deterministic_synthesis(clean_query, active_jurisdiction, evidence_chunks)

            # Step 3: Two-Tier Verification on deterministic baseline
            claims = self.claim_verifier.extract_atomic_claims(draft_answer)
            claims = self.claim_verifier.verify_alignment(claims, evidence_chunks, jurisdiction=active_jurisdiction)
            citation_result = self.citation_verifier.verify_citations(draft_answer, evidence_chunks)

            # Step 4: Post-generation Safety & Abstention Evaluation
            final_decision = self.abstention_service.evaluate_abstention(
                query=clean_query,
                retrieved_chunks=evidence_chunks,
                jurisdiction=jurisdiction,
                claims=claims,
                citation_result=citation_result,
                framing=framing,
            )

        assert citation_result is not None and final_decision is not None

        if final_decision.should_abstain:
            return QueryResponse(
                query=clean_query,
                jurisdiction=active_jurisdiction,
                answer=f"Safe Abstention: {final_decision.reason}",
                citations=[],
                evidence_indicator=final_decision.evidence_indicator,
                is_abstention=True,
                applied_category=applied_cat,
                disclaimer=LEGAL_DISCLAIMER,
                multilingual_context={
                    "query_language": source_query_lang.value,
                    "response_language": LanguageCode.ENGLISH.value,
                    "citation_language": "en",
                    "is_abstention": True,
                    "abstention_reason": final_decision.reason,
                },
            )

        gen_meta = self._build_generation_metadata(
            synthesis_mode=synthesis_mode,
            fallback_reason=fallback_reason,
            query_language=source_query_lang,
            response_language=LanguageCode.ENGLISH,
        )

        # Step 5: Successful Response with Verified Citations
        return QueryResponse(
            query=clean_query,
            jurisdiction=active_jurisdiction,
            answer=draft_answer,
            citations=citation_result.citations,
            evidence_indicator=final_decision.evidence_indicator,
            is_abstention=False,
            applied_category=applied_cat,
            comparative_breakdown=comparative_bd,
            disclaimer=LEGAL_DISCLAIMER,
            multilingual_context={
                "response_language": LanguageCode.ENGLISH.value,
                "query_language": source_query_lang.value,
                "citation_language": "en",
                "synthesis_mode": synthesis_mode,
                "generation_metadata": gen_meta,
                "statutory_excerpts": self._build_statutory_excerpts(evidence_chunks),
            },
        )

