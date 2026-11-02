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
from typing import List, Optional

from backend.app.core.constants import DocumentType, EvidenceLevel, Jurisdiction, LEGAL_DISCLAIMER
from backend.app.schemas.query import QueryResponse
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.services.generation.llm_service import LLMService
from backend.app.services.retrieval.query_framing import QueryFraming
from backend.app.services.retrieval.reranker import VALID_PRODUCT_CATEGORIES
from backend.app.services.verification.abstention import SafeAbstentionService
from backend.app.services.verification.citation import CitationVerifier
from backend.app.services.verification.claim_alignment import ClaimAlignmentVerifier


class GroundedAnswerGenerator:
    """Coordinates grounded text synthesis and strict two-tier post-generation verification."""

    def __init__(
        self,
        llm_service: Optional[LLMService] = None,
        citation_verifier: Optional[CitationVerifier] = None,
        claim_verifier: Optional[ClaimAlignmentVerifier] = None,
        abstention_service: Optional[SafeAbstentionService] = None,
    ):
        self.llm_service = llm_service or LLMService()
        self.citation_verifier = citation_verifier or CitationVerifier()
        self.claim_verifier = claim_verifier or ClaimAlignmentVerifier()
        self.abstention_service = abstention_service or SafeAbstentionService()

    def build_grounding_prompt(
        self,
        query: str,
        jurisdiction: Jurisdiction,
        evidence_chunks: List[RetrievedChunk],
    ) -> str:
        """Construct constrained system prompt enforcing non-fabrication and citation tags."""
        context_blocks = []
        for i, c in enumerate(evidence_chunks[:5], 1):
            meta = c.metadata
            tag = f"[Ref: {meta.document_id} | {meta.section_ref} | {meta.version_id}]"
            source_nature = "Primary Statute / Rule" if meta.document_type in [DocumentType.STATUTE, DocumentType.RULE] else "Informational / Narrative Advisory"
            context_blocks.append(
                f"--- SOURCE CHUNK {i} ({source_nature}) ---\n"
                f"Citation Tag: {tag}\n"
                f"Document: {meta.title}\n"
                f"Authority: {meta.authority}\n"
                f"Provision: {meta.section_ref} (Pages {c.page_start}-{c.page_end})\n"
                f"Hierarchy: {c.parent_context}\n"
                f"Content:\n{c.content}\n"
            )

        context_str = "\n".join(context_blocks)

        prompt = (
            f"You are IP-SAKTI Sahayak, an AI research assistant specializing in Ayurvedic intellectual "
            f"property rights (IPR), traditional knowledge, access and benefit sharing (ABS), and regulatory compliance.\n\n"
            f"STRICT INSTRUCTIONS:\n"
            f"1. Answer the query concisely using ONLY the provided Source Chunks below.\n"
            f"2. Every substantive assertion must be immediately followed by the exact Citation Tag provided.\n"
            f"3. Clearly distinguish primary legislation (Acts and Rules) from secondary informational/narrative material.\n"
            f"4. Do NOT invent legal provisions, section numbers, or effective dates.\n"
            f"5. Do NOT provide legal advice or litigation strategy.\n"
            f"6. If the provided chunks are insufficient to answer the query, state what is missing.\n\n"
            f"ACTIVE JURISDICTION: {jurisdiction.value}\n"
            f"USER QUERY: {query}\n\n"
            f"RELIABLE EVIDENCE CONTEXT:\n{context_str}\n\n"
            f"GROUNDED ANSWER:"
        )
        return prompt

    def generate_deterministic_synthesis(
        self,
        query: str,
        jurisdiction: Jurisdiction,
        evidence_chunks: List[RetrievedChunk],
    ) -> str:
        """Deterministic rule-based synthesis when cloud LLM is unconfigured or in offline mode."""
        clean_q = query.lower()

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

        # Use top 3 chunks
        for i, c in enumerate(evidence_chunks[:3], 1):
            meta = c.metadata
            tag = f"[Ref: {meta.document_id} | {meta.section_ref} | {meta.version_id}]"
            clean_text = " ".join(c.content.split()[:40])
            source_type = "Primary Statutory Enactment" if meta.document_type == DocumentType.STATUTE else "Subordinate Regulation"
            lines.append(f"{i}. Under {meta.title}, {meta.section_ref} establishes provisions regarding {clean_text}... {tag}")

        lines.append("")
        lines.append("Note: Generated via deterministic statutory synthesis (LLM inference unconfigured).")
        return "\n".join(lines)

    def generate(
        self,
        query: str,
        jurisdiction: Optional[Jurisdiction],
        evidence_chunks: List[RetrievedChunk],
        framing: Optional[QueryFraming] = None,
        product_category: Optional[str] = None,
    ) -> QueryResponse:
        """Run the end-to-end RAG generation, claim alignment, and citation verification pipeline."""
        clean_query = query.strip()
        active_jurisdiction = jurisdiction or Jurisdiction.INDIA
        applied_cat = product_category if (product_category and product_category in VALID_PRODUCT_CATEGORIES) else None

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
            return QueryResponse(
                query=clean_query,
                jurisdiction=active_jurisdiction,
                answer=f"Unable to provide substantive guidance: {early_decision.reason}",
                citations=[],
                evidence_indicator=early_decision.evidence_indicator,
                is_abstention=True,
                applied_category=applied_cat,
                disclaimer=LEGAL_DISCLAIMER,
            )

        # Step 2: Generate Draft Answer
        draft_answer: Optional[str] = None
        if self.llm_service.is_configured:
            prompt = self.build_grounding_prompt(clean_query, active_jurisdiction, evidence_chunks)
            draft_answer = self.llm_service.generate_text(prompt)

        # If LLM unconfigured or returned None, use deterministic grounded synthesis
        if not draft_answer:
            draft_answer = self.generate_deterministic_synthesis(clean_query, active_jurisdiction, evidence_chunks)

        # Step 3: Two-Tier Verification
        # 3a. Extract atomic claims from draft text
        claims = self.claim_verifier.extract_atomic_claims(draft_answer)

        # 3b. Verify claim-evidence alignment
        claims = self.claim_verifier.verify_alignment(claims, evidence_chunks)

        # 3c. Verify citation integrity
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
            disclaimer=LEGAL_DISCLAIMER,
        )
