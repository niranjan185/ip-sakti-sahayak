"""Evidence Extraction Adapter for Phase 6 Multi-Source Orchestration.

Extracts normalized EvidenceRecord items and SpecialistFinding propositions from completed
specialist task execution results across all 8 domain services, enforcing per-task evidence limits,
preserving jurisdiction boundaries, and isolating conditional ABS hypotheses.
"""

from datetime import date
import logging
from typing import Any, Dict, List, Optional, Tuple

from backend.app.core.config import get_settings
from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.schemas.evidence import (
    EvidenceRecord,
    EvidenceTemporalStatus,
    EvidenceVerificationStatus,
    SpecialistFinding,
)
from backend.app.schemas.orchestrator import (
    SpecialistServiceId,
    TaskNode,
    TaskStatus,
    TaskType,
)
from backend.app.schemas.retrieval import RetrievalResponse, RetrievedChunk
from backend.app.schemas.abs import ABSAssessmentResponse
from backend.app.schemas.classical_retrieval import ClassicalRetrievalResponse, FormulationComparisonResponse
from backend.app.schemas.prior_art import PriorArtMatchResponse
from backend.app.schemas.product_classification import DiagnosticResponse
from backend.app.services.orchestration.task_executor import TaskExecutionResult
from backend.app.services.orchestration.workflow_state import TaskExecutionRecord

logger = logging.getLogger(__name__)


class EvidenceExtractor:
    """Extracts typed EvidenceRecord models and SpecialistFinding objects from task execution results."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self.max_evidence_per_task = getattr(self.settings, "ORCHESTRATOR_MAX_EVIDENCE_PER_TASK", 5)

    def extract_from_task(
        self,
        workflow_id: str,
        task: TaskNode,
        record: TaskExecutionRecord,
    ) -> Tuple[List[EvidenceRecord], List[SpecialistFinding]]:
        """Extract evidence records and findings from a single task execution record.
        
        Requirements:
        - Only process completed tasks or tasks requiring clarification.
        - Failed or skipped tasks yield NO successful evidence or findings.
        - Enforce per-task evidence limit (max 5 items).
        - Preserve originating task_id, specialist_id, and sovereign jurisdiction.
        """
        if record.status in [TaskStatus.FAILED, TaskStatus.SKIPPED, TaskStatus.PENDING, TaskStatus.READY]:
            logger.debug("Task '%s' is in non-completed state '%s'; skipping evidence extraction.", task.task_id, record.status)
            return [], []

        raw_result = record.result_data
        evidence_items: List[EvidenceRecord] = []
        findings: List[SpecialistFinding] = []

        # Determine target jurisdiction for task
        target_jur = Jurisdiction.INDIA
        if task.jurisdiction == JurisdictionMode.INTERNATIONAL:
            target_jur = Jurisdiction.INTERNATIONAL
        elif task.jurisdiction == JurisdictionMode.COMPARATIVE:
            target_jur = Jurisdiction.INDIA  # default comparative partition; chunks specify exact

        # Handle tasks in NEEDS_CLARIFICATION state
        if record.status == TaskStatus.NEEDS_CLARIFICATION:
            clarification_prompt = record.failure_reason or "Clarification required from user."
            findings.append(
                SpecialistFinding(
                    finding_id=f"finding-{task.task_id}-clarification",
                    task_id=task.task_id,
                    task_type=task.task_type,
                    specialist_id=task.specialist,
                    statement=f"Analysis unresolved: {clarification_prompt}",
                    evidence_ids=[],
                    jurisdiction=task.jurisdiction,
                    is_conditional=True,
                    requires_clarification=True,
                    clarification_prompt=clarification_prompt,
                )
            )
            return [], findings

        # ---------------------------------------------------------------------
        # 1. Legal RAG & Treaty Research (RetrievalResponse)
        # ---------------------------------------------------------------------
        if task.task_type in [TaskType.LEGAL_RAG, TaskType.INTERNATIONAL_LEGAL_RESEARCH, TaskType.COMPARATIVE_RESEARCH]:
            if isinstance(raw_result, RetrievalResponse):
                chunks = raw_result.chunks
                if task.jurisdiction == JurisdictionMode.COMPARATIVE and not chunks:
                    chunks = raw_result.india_chunks + raw_result.international_chunks

                for idx, chunk in enumerate(chunks[:self.max_evidence_per_task]):
                    meta = getattr(chunk, "metadata", None)
                    ev_id = f"ev-{task.task_id}-chunk-{idx + 1}"
                    
                    doc_id = meta.document_id if meta else "unknown"
                    sec_ref = meta.section_ref if meta else chunk.structure_type
                    version_id = meta.version_id if meta else None
                    title = meta.title if meta else doc_id
                    auth = meta.authority if meta else None
                    jur = meta.jurisdiction if meta and meta.jurisdiction else target_jur
                    
                    # Compute temporal status from metadata
                    temp_status = EvidenceTemporalStatus.UNKNOWN
                    if meta and getattr(meta, "status", None):
                        stat_val = str(meta.status.value if hasattr(meta.status, "value") else meta.status).lower()
                        if "active" in stat_val:
                            # Check explicit dates if available
                            temp_status = EvidenceTemporalStatus.ACTIVE
                        elif "repealed" in stat_val or "superseded" in stat_val:
                            temp_status = EvidenceTemporalStatus.INACTIVE

                    rec = EvidenceRecord(
                        evidence_id=ev_id,
                        workflow_id=workflow_id,
                        task_id=task.task_id,
                        task_type=task.task_type,
                        specialist_id=task.specialist,
                        source_document_id=doc_id,
                        source_title=title,
                        source_type="STATUTORY",
                        jurisdiction=jur,
                        legal_provision=sec_ref,
                        section=sec_ref,
                        chunk_id=chunk.chunk_id,
                        source_hash=meta.snapshot_hash if meta else None,
                        citation_text=f"[Ref: {doc_id} | {sec_ref} | {version_id}]" if version_id else f"[Ref: {doc_id} | {sec_ref}]",
                        supporting_excerpt=chunk.content,
                        page=chunk.page_start,
                        temporal_status=temp_status,
                        valid_from=meta.effective_from if meta else None,
                        valid_to=meta.effective_until if meta else None,
                        verification_status=EvidenceVerificationStatus.UNRESOLVED,
                        retrieval_metadata={"score": chunk.score, "distance": chunk.distance, "authority": auth},
                        referencing_task_ids=[task.task_id],
                    )
                    evidence_items.append(rec)

                # Generate finding for Legal RAG
                if chunks:
                    top_chunk = chunks[0]
                    sec_name = top_chunk.metadata.section_ref if top_chunk.metadata else top_chunk.structure_type
                    doc_name = top_chunk.metadata.title if top_chunk.metadata else "authoritative corpus"
                    findings.append(
                        SpecialistFinding(
                            finding_id=f"finding-{task.task_id}-rag",
                            task_id=task.task_id,
                            task_type=task.task_type,
                            specialist_id=task.specialist,
                            statement=f"Retrieved {len(evidence_items)} relevant statutory provisions from {doc_name} relating to {sec_name}.",
                            evidence_ids=[e.evidence_id for e in evidence_items],
                            jurisdiction=task.jurisdiction,
                        )
                    )

        # ---------------------------------------------------------------------
        # 2. Product Classification (DiagnosticResponse)
        # ---------------------------------------------------------------------
        elif task.task_type == TaskType.PRODUCT_CLASSIFICATION:
            if isinstance(raw_result, DiagnosticResponse):
                cat = raw_result.primary_category
                if cat:
                    ev_id = f"ev-{task.task_id}-category"
                    evidence_items.append(
                        EvidenceRecord(
                            evidence_id=ev_id,
                            workflow_id=workflow_id,
                            task_id=task.task_id,
                            task_type=task.task_type,
                            specialist_id=task.specialist,
                            source_document_id="drugs-and-cosmetics-act-1940",
                            source_title="Drugs and Cosmetics Act, 1940 & Rules 1945",
                            source_type="REGULATORY_TAXONOMY",
                            jurisdiction=Jurisdiction.INDIA,
                            legal_provision="Section 3(a) / Rule 158B",
                            citation_text="[Ref: drugs-and-cosmetics-act-1940 | Section 3(a)]",
                            supporting_excerpt=f"Product classified as {cat.display_name} ({cat.category_id}) under regulatory criteria.",
                            temporal_status=EvidenceTemporalStatus.ACTIVE,
                            verification_status=EvidenceVerificationStatus.UNRESOLVED,
                            retrieval_metadata={"confidence": raw_result.confidence.value, "category_id": cat.category_id},
                            referencing_task_ids=[task.task_id],
                        )
                    )
                    findings.append(
                        SpecialistFinding(
                            finding_id=f"finding-{task.task_id}-classification",
                            task_id=task.task_id,
                            task_type=task.task_type,
                            specialist_id=task.specialist,
                            statement=f"Product determined to be {cat.display_name} with {raw_result.confidence.value} confidence.",
                            evidence_ids=[ev_id],
                            jurisdiction=JurisdictionMode.INDIA,
                        )
                    )

        # ---------------------------------------------------------------------
        # 3. ABS Assessment (ABSAssessmentResponse & Conditional Context)
        # ---------------------------------------------------------------------
        elif task.task_type == TaskType.ABS_ASSESSMENT:
            cond = task.conditional_context or {}
            is_known = cond.get("applicant_legal_status_known", False)
            branches = cond.get("branches", [])

            if isinstance(raw_result, (ABSAssessmentResponse, dict)):
                # Check if evaluation is conditional under applicant uncertainty
                if not is_known and len(branches) >= 2:
                    for b in branches:
                        b_id = b.get("branch_id", "BRANCH")
                        hyp = b.get("hypothesis", "")
                        ev_id = f"ev-{task.task_id}-abs-{b_id.lower()}"
                        
                        sec = "Section 7" if "DOMESTIC" in b_id else "Section 3(2)"
                        rule_name = "Biological Diversity Act, 2002"
                        excerpt = (
                            "Domestic Indian entities: Prior intimation to State Biodiversity Board (SBB) under Section 7."
                            if "DOMESTIC" in b_id
                            else "Foreign entities/NRIs: Mandatory prior approval from National Biodiversity Authority (NBA) via Form I under Section 3(2)."
                        )

                        evidence_items.append(
                            EvidenceRecord(
                                evidence_id=ev_id,
                                workflow_id=workflow_id,
                                task_id=task.task_id,
                                task_type=task.task_type,
                                specialist_id=task.specialist,
                                source_document_id="biological-diversity-act-2002",
                                source_title=rule_name,
                                source_type="STATUTORY_ABS",
                                jurisdiction=Jurisdiction.INDIA,
                                legal_provision=sec,
                                section=sec,
                                citation_text=f"[Ref: biological-diversity-act-2002 | {sec}]",
                                supporting_excerpt=excerpt,
                                temporal_status=EvidenceTemporalStatus.ACTIVE,
                                verification_status=EvidenceVerificationStatus.UNRESOLVED,
                                conditional_status=b_id,
                                referencing_task_ids=[task.task_id],
                            )
                        )

                        findings.append(
                            SpecialistFinding(
                                finding_id=f"finding-{task.task_id}-abs-{b_id.lower()}",
                                task_id=task.task_id,
                                task_type=task.task_type,
                                specialist_id=task.specialist,
                                statement=f"Conditional ABS: If applicant is {hyp}, pathway is governed by {sec} of the Biological Diversity Act.",
                                evidence_ids=[ev_id],
                                jurisdiction=JurisdictionMode.INDIA,
                                is_conditional=True,
                                branch_id=b_id,
                                assumptions={"applicant_status_assumed": hyp},
                                requires_clarification=True,
                                clarification_prompt=cond.get("clarification_prompt", "Confirm applicant nationality and incorporation status."),
                            )
                        )
                else:
                    # Confirmed single ABS pathway
                    ev_id = f"ev-{task.task_id}-abs-confirmed"
                    pathway_val = (
                        raw_result.decision_state.value
                        if hasattr(raw_result, "decision_state")
                        else (raw_result.get("decision_state") or raw_result.get("regulatory_pathway") or "POTENTIAL_FORM_I")
                        if isinstance(raw_result, dict)
                        else "POTENTIAL_FORM_I"
                    )
                    approval_req = (
                        raw_result.approval_required
                        if hasattr(raw_result, "approval_required")
                        else (raw_result.get("approval_required", True) if isinstance(raw_result, dict) else True)
                    )
                    evidence_items.append(
                        EvidenceRecord(
                            evidence_id=ev_id,
                            workflow_id=workflow_id,
                            task_id=task.task_id,
                            task_type=task.task_type,
                            specialist_id=task.specialist,
                            source_document_id="biological-diversity-act-2002",
                            source_title="Biological Diversity Act, 2002",
                            source_type="STATUTORY_ABS",
                            jurisdiction=Jurisdiction.INDIA,
                            legal_provision=str(pathway_val),
                            supporting_excerpt=f"ABS determination: approval_required={approval_req}, pathway={pathway_val}.",
                            temporal_status=EvidenceTemporalStatus.ACTIVE,
                            verification_status=EvidenceVerificationStatus.UNRESOLVED,
                            referencing_task_ids=[task.task_id],
                        )
                    )
                    findings.append(
                        SpecialistFinding(
                            finding_id=f"finding-{task.task_id}-abs",
                            task_id=task.task_id,
                            task_type=task.task_type,
                            specialist_id=task.specialist,
                            statement=f"ABS compliance: pathway is {pathway_val}, approval required = {approval_req}.",
                            evidence_ids=[ev_id],
                            jurisdiction=JurisdictionMode.INDIA,
                        )
                    )

        # ---------------------------------------------------------------------
        # 4. Classical Formulation Retrieval (ClassicalRetrievalResponse)
        # ---------------------------------------------------------------------
        elif task.task_type == TaskType.CLASSICAL_FORMULATION:
            if isinstance(raw_result, ClassicalRetrievalResponse):
                for idx, form in enumerate(raw_result.formulations[:self.max_evidence_per_task]):
                    ev_id = f"ev-{task.task_id}-mono-{idx + 1}"
                    doc_id = form.pharmacopoeia_monograph_ref or form.monograph_id
                    evidence_items.append(
                        EvidenceRecord(
                            evidence_id=ev_id,
                            workflow_id=workflow_id,
                            task_id=task.task_id,
                            task_type=task.task_type,
                            specialist_id=task.specialist,
                            source_document_id=doc_id,
                            source_title=form.classical_source_treatise or "Ayurvedic Formulary of India",
                            source_type="FORMULARY_MONOGRAPH",
                            jurisdiction=Jurisdiction.INDIA,
                            legal_provision=f"Monograph {form.monograph_id}",
                            section=form.monograph_id,
                            citation_text=f"[Monograph: {form.monograph_id} | {form.formulation_name_english}]",
                            supporting_excerpt=f"Classical formulation '{form.formulation_name_english}' ({form.formulation_name_sanskrit}) documented in {form.classical_source_treatise}.",
                            temporal_status=EvidenceTemporalStatus.ACTIVE,
                            verification_status=EvidenceVerificationStatus.UNRESOLVED,
                            retrieval_metadata={"monograph_id": form.monograph_id, "ingredients_count": len(form.ingredients)},
                            referencing_task_ids=[task.task_id],
                        )
                    )
                if evidence_items:
                    findings.append(
                        SpecialistFinding(
                            finding_id=f"finding-{task.task_id}-classical",
                            task_id=task.task_id,
                            task_type=task.task_type,
                            specialist_id=task.specialist,
                            statement=f"Identified {len(evidence_items)} classical formulary monographs matching formulation ingredients.",
                            evidence_ids=[e.evidence_id for e in evidence_items],
                            jurisdiction=JurisdictionMode.INDIA,
                        )
                    )

        # ---------------------------------------------------------------------
        # 5. Prior-Art Matching (PriorArtMatchResponse)
        # ---------------------------------------------------------------------
        elif task.task_type == TaskType.PRIOR_ART:
            if isinstance(raw_result, PriorArtMatchResponse):
                for idx, cand in enumerate(raw_result.candidates[:self.max_evidence_per_task]):
                    ev_id = f"ev-{task.task_id}-pa-{idx + 1}"
                    tier_obj = getattr(cand, "primary_similarity_tier", getattr(cand, "similarity_tier", None))
                    tier = tier_obj.value if hasattr(tier_obj, "value") else str(tier_obj or "EXACT_FORMULATION_MATCH")
                    mono_id = getattr(cand, "monograph_id", getattr(cand, "reference_monograph_id", "monograph-1"))
                    form_name = getattr(cand, "formulation_name_english", getattr(cand, "reference_formulation_name", "Classical Formulation"))
                    overlap_obj = getattr(cand, "ingredient_overlap", getattr(cand, "overlap_detail", None))
                    overlap_score = getattr(overlap_obj, "overlap_score", 1.0) if overlap_obj else 1.0
                    evidence_items.append(
                        EvidenceRecord(
                            evidence_id=ev_id,
                            workflow_id=workflow_id,
                            task_id=task.task_id,
                            task_type=task.task_type,
                            specialist_id=task.specialist,
                            source_document_id=mono_id,
                            source_title=form_name,
                            source_type="PRIOR_ART_MATCH",
                            jurisdiction=Jurisdiction.INDIA,
                            legal_provision=mono_id,
                            citation_text=f"[PriorArt: {mono_id} | {form_name}]",
                            supporting_excerpt=f"Prior-art candidate '{form_name}' categorized as {tier} match.",
                            temporal_status=EvidenceTemporalStatus.ACTIVE,
                            verification_status=EvidenceVerificationStatus.UNRESOLVED,
                            retrieval_metadata={"similarity_tier": tier, "overlap_score": overlap_score},
                            referencing_task_ids=[task.task_id],
                        )
                    )
                if evidence_items:
                    findings.append(
                        SpecialistFinding(
                            finding_id=f"finding-{task.task_id}-prior-art",
                            task_id=task.task_id,
                            task_type=task.task_type,
                            specialist_id=task.specialist,
                            statement=f"Evaluated prior-art overlap across {len(evidence_items)} reference classical formulations.",
                            evidence_ids=[e.evidence_id for e in evidence_items],
                            jurisdiction=JurisdictionMode.INDIA,
                        )
                    )

        # ---------------------------------------------------------------------
        # 6. Botanical Disambiguation
        # ---------------------------------------------------------------------
        elif task.task_type == TaskType.BOTANICAL_DISAMBIGUATION:
            entities = raw_result if isinstance(raw_result, list) else []
            for idx, ent in enumerate(entities[:self.max_evidence_per_task]):
                ev_id = f"ev-{task.task_id}-botanical-{idx + 1}"
                s_name = getattr(ent, "sanskrit_name", str(ent))
                binomial = getattr(ent, "accepted_botanical_binomial", "Unresolved species")
                ambiguity = getattr(ent, "ambiguity_status", "UNKNOWN")
                evidence_items.append(
                    EvidenceRecord(
                        evidence_id=ev_id,
                        workflow_id=workflow_id,
                        task_id=task.task_id,
                        task_type=task.task_type,
                        specialist_id=task.specialist,
                        source_document_id="botanical-taxonomy-registry",
                        source_title="Medicinal Plant Botanical Taxonomy Registry",
                        source_type="BOTANICAL_TAXONOMY",
                        jurisdiction=Jurisdiction.INDIA,
                        legal_provision=s_name,
                        citation_text=f"[Taxonomy: {s_name} -> {binomial}]",
                        supporting_excerpt=f"Sanskrit term '{s_name}' resolved to accepted binomial '{binomial}' (ambiguity: {ambiguity}).",
                        temporal_status=EvidenceTemporalStatus.ACTIVE,
                        verification_status=EvidenceVerificationStatus.UNRESOLVED,
                        retrieval_metadata={"ambiguity_status": ambiguity, "binomial": binomial},
                        referencing_task_ids=[task.task_id],
                    )
                )
            if evidence_items:
                findings.append(
                    SpecialistFinding(
                        finding_id=f"finding-{task.task_id}-botanical",
                        task_id=task.task_id,
                        task_type=task.task_type,
                        specialist_id=task.specialist,
                        statement=f"Disambiguated botanical nomenclature across {len(evidence_items)} botanical entities.",
                        evidence_ids=[e.evidence_id for e in evidence_items],
                        jurisdiction=JurisdictionMode.INDIA,
                    )
                )

        # ---------------------------------------------------------------------
        # 7. Generic / Dict Fallback for Mock and Custom Adapters
        # ---------------------------------------------------------------------
        elif isinstance(raw_result, dict):
            # If the specialist returned a dict containing pre-formatted evidence items
            raw_items = raw_result.get("evidence_items", [])
            for idx, item in enumerate(raw_items[:self.max_evidence_per_task]):
                ev_id = item.get("evidence_id", f"ev-{task.task_id}-dict-{idx + 1}")
                evidence_items.append(
                    EvidenceRecord(
                        evidence_id=ev_id,
                        workflow_id=workflow_id,
                        task_id=task.task_id,
                        task_type=task.task_type,
                        specialist_id=task.specialist,
                        source_document_id=item.get("document_id", item.get("source_document_id", "doc-generic")),
                        source_title=item.get("title", item.get("source_title", "Authoritative Source")),
                        source_type=item.get("source_type", "GENERIC_RECORD"),
                        jurisdiction=target_jur,
                        legal_provision=item.get("section_ref", item.get("legal_provision", "General")),
                        citation_text=item.get("citation_text", f"[Ref: {item.get('document_id', 'doc')} | {item.get('section_ref', 'General')}]"),
                        supporting_excerpt=item.get("content", item.get("supporting_excerpt", "Extracted evidence proposition.")),
                        temporal_status=EvidenceTemporalStatus.UNKNOWN,
                        verification_status=EvidenceVerificationStatus.UNRESOLVED,
                        referencing_task_ids=[task.task_id],
                    )
                )
            findings.append(
                SpecialistFinding(
                    finding_id=f"finding-{task.task_id}-generic",
                    task_id=task.task_id,
                    task_type=task.task_type,
                    specialist_id=task.specialist,
                    statement=f"Completed specialist subtask {task.task_id}.",
                    evidence_ids=[e.evidence_id for e in evidence_items],
                    jurisdiction=task.jurisdiction,
                )
            )

        return evidence_items, findings
