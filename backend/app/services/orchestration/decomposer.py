"""Query Decomposer for Phase 6 Multi-Source Orchestration.

Decomposes structured QueryUnderstandingResult into discrete, typed TaskNodes with
explicit dependencies, bounded DAG depths, and conditional ABS evaluation contexts.
"""

import logging
from typing import Any, Dict, List, Optional

from backend.app.core.config import get_settings
from backend.app.core.constants import JurisdictionMode
from backend.app.schemas.orchestrator import (
    ABSConditionalContext,
    ConditionalBranch,
    QueryUnderstandingResult,
    SpecialistServiceId,
    TaskNode,
    TaskStatus,
    TaskType,
)

logger = logging.getLogger(__name__)


class QueryDecomposer:
    """Transforms semantic understanding results into a finite list of typed subtask nodes."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def decompose(self, understanding: QueryUnderstandingResult) -> List[TaskNode]:
        """Generate structured subtasks based on detected legal and technical domains."""
        tasks: List[TaskNode] = []
        domains = understanding.detected_domains
        query = understanding.query
        as_of_date = understanding.temporal_context
        applicant = understanding.applicant_context
        formulation = understanding.formulation_context
        commercial = understanding.commercial_context

        # Scenario A: Comparative Query
        if understanding.is_comparative or understanding.jurisdiction == JurisdictionMode.COMPARATIVE:
            return self._decompose_comparative(understanding)

        # Scenario B-1: International Query
        if understanding.jurisdiction == JurisdictionMode.INTERNATIONAL or domains == [TaskType.INTERNATIONAL_LEGAL_RESEARCH]:
            task = TaskNode(
                task_id="task-01-international-legal-research",
                task_type=TaskType.INTERNATIONAL_LEGAL_RESEARCH,
                description=f"International treaty and convention legal research: {query}",
                objective=understanding.overall_objective or "Retrieve relevant international treaties, conventions, and foreign provisions",
                specialist=SpecialistServiceId.LEGAL_RETRIEVER,
                jurisdiction=JurisdictionMode.INTERNATIONAL,
                dependencies=[],
                status=TaskStatus.READY,
                input_context={
                    "query": query,
                    "jurisdiction": JurisdictionMode.INTERNATIONAL.value,
                    "as_of_date": as_of_date,
                    "top_k": 5,
                },
                required_evidence=["INTERNATIONAL_TREATY_ARTICLE"],
            )
            return [task]

        # Scenario B-2: Single domain / Simple inquiry
        if len(domains) == 1 and domains[0] == TaskType.LEGAL_RAG:
            task = TaskNode(
                task_id="task-01-legal-rag",
                task_type=TaskType.LEGAL_RAG,
                description=f"Statutory retrieval for query: {query}",
                objective=understanding.overall_objective,
                specialist=SpecialistServiceId.LEGAL_RETRIEVER,
                jurisdiction=understanding.jurisdiction,
                dependencies=[],
                status=TaskStatus.READY,
                input_context={
                    "query": query,
                    "jurisdiction": understanding.jurisdiction.value,
                    "as_of_date": as_of_date,
                    "top_k": 5,
                },
                required_evidence=["ACT_SECTION", "STATUTORY_RULE"],
            )
            return [task]

        # Scenario C: Multi-domain inquiry
        task_idx = 1

        # 1. Botanical Disambiguation (if ambiguous terms present)
        botanical_task_id = None
        if TaskType.BOTANICAL_DISAMBIGUATION in domains or understanding.botanical_ambiguities:
            botanical_task_id = f"task-{task_idx:02d}-botanical-disambiguation"
            task_idx += 1
            terms_to_resolve = [amb["term"] for amb in understanding.botanical_ambiguities]
            if not terms_to_resolve and formulation.get("ingredients"):
                terms_to_resolve = [str(i) for i in formulation["ingredients"]]

            tasks.append(
                TaskNode(
                    task_id=botanical_task_id,
                    task_type=TaskType.BOTANICAL_DISAMBIGUATION,
                    description=f"Botanical entity resolution and multi-species ambiguity check for: {', '.join(terms_to_resolve) or query}",
                    objective="Identify canonical botanical identities and preserve multi-species ambiguities per ADR-011",
                    specialist=SpecialistServiceId.BOTANICAL_GOVERNANCE,
                    jurisdiction=JurisdictionMode.INDIA,
                    dependencies=[],
                    status=TaskStatus.READY,
                    input_context={
                        "query": query,
                        "terms": terms_to_resolve,
                        "botanical_ambiguities": understanding.botanical_ambiguities,
                    },
                    required_evidence=["BOTANICAL_TAXONOMY"],
                )
            )

        # 2. Product Classification
        classification_task_id = None
        if TaskType.PRODUCT_CLASSIFICATION in domains:
            classification_task_id = f"task-{task_idx:02d}-classification"
            task_idx += 1
            tasks.append(
                TaskNode(
                    task_id=classification_task_id,
                    task_type=TaskType.PRODUCT_CLASSIFICATION,
                    description=f"Regulatory product and formulation classification for: {formulation.get('formulation_name') or query}",
                    objective="Determine statutory regulatory category (ASU Classical vs Proprietary Drug vs Health Supplement)",
                    specialist=SpecialistServiceId.PRODUCT_CLASSIFIER,
                    jurisdiction=JurisdictionMode.INDIA,
                    dependencies=[],
                    status=TaskStatus.READY,
                    input_context={
                        "query": query,
                        "formulation_name": formulation.get("formulation_name"),
                        "dosage_form": formulation.get("dosage_form"),
                        "ingredients": formulation.get("ingredients", []),
                    },
                    required_evidence=["REGULATORY_CATEGORY", "SCHEDULE_REFERENCE"],
                )
            )

        # 3. Classical Formulation Retrieval
        classical_task_id = None
        if TaskType.CLASSICAL_FORMULATION in domains or (
            TaskType.PRIOR_ART in domains and formulation.get("formulation_name")
        ):
            classical_task_id = f"task-{task_idx:02d}-classical-retrieval"
            task_idx += 1
            # Classical lookup runs as an independent Level 0 discovery task
            tasks.append(
                TaskNode(
                    task_id=classical_task_id,
                    task_type=TaskType.CLASSICAL_FORMULATION,
                    description=f"Authoritative classical text and formulary lookup for: {formulation.get('formulation_name') or query}",
                    objective="Retrieve First Schedule authoritative treatise monograph and pharmacopoeial recipe",
                    specialist=SpecialistServiceId.CLASSICAL_RETRIEVER,
                    jurisdiction=JurisdictionMode.INDIA,
                    dependencies=[],
                    status=TaskStatus.READY,
                    input_context={
                        "query": query,
                        "formulation_name": formulation.get("formulation_name"),
                        "ingredient_names": formulation.get("ingredients", []),
                    },
                    required_evidence=["FORMULARY_MONOGRAPH", "FIRST_SCHEDULE_TREATISE"],
                )
            )

        # 4. Prior-Art & Novelty Analysis
        prior_art_task_id = None
        if TaskType.PRIOR_ART in domains:
            prior_art_task_id = f"task-{task_idx:02d}-prior-art"
            task_idx += 1
            prior_art_deps = []
            if classical_task_id:
                prior_art_deps.append(classical_task_id)
            elif botanical_task_id:
                prior_art_deps.append(botanical_task_id)

            tasks.append(
                TaskNode(
                    task_id=prior_art_task_id,
                    task_type=TaskType.PRIOR_ART,
                    description=f"Prior-art similarity matching and directional overlap analysis for proposed formulation",
                    objective="Evaluate 5-tier formulation similarity and directional ingredient overlap S(A, B)",
                    specialist=SpecialistServiceId.PRIOR_ART_MATCHER,
                    jurisdiction=JurisdictionMode.INDIA,
                    dependencies=prior_art_deps,
                    status=TaskStatus.READY if not prior_art_deps else TaskStatus.PENDING,
                    input_context={
                        "query": query,
                        "proposed_formulation": {
                            "formulation_name": formulation.get("formulation_name"),
                            "modality": formulation.get("dosage_form"),
                            "ingredients": formulation.get("ingredients", []),
                            "research_context": query,
                        },
                        "max_candidates": 5,
                    },
                    required_evidence=["PRIOR_ART_CANDIDATE", "OVERLAP_METRICS"],
                )
            )

        # 5. Access and Benefit-Sharing (ABS) Assessment
        if TaskType.ABS_ASSESSMENT in domains:
            abs_task_id = f"task-{task_idx:02d}-abs-assessment"
            task_idx += 1
            abs_deps = []
            if botanical_task_id:
                abs_deps.append(botanical_task_id)

            # Build conditional ABS context if applicant status is unconfirmed
            conditional_context = None
            if not applicant.get("is_known", False):
                conditional_context = ABSConditionalContext(
                    applicant_legal_status_known=False,
                    applicant_legal_status_value=None,
                    branches=[
                        ConditionalBranch(
                            branch_id="DOMESTIC_INDIAN",
                            hypothesis="Applicant is an Indian citizen or domestic body corporate without foreign participation",
                            condition_description="Regulated primarily under Section 7 of Biological Diversity Act (prior intimation to SBB)",
                            relevant_sections=["Section 7", "Section 7(2) Exemption", "State Biodiversity Rules"],
                            assumptions={"citizenship": "INDIAN_CITIZEN", "entity_type": "INDIVIDUAL_OR_DOMESTIC_COMPANY"},
                        ),
                        ConditionalBranch(
                            branch_id="FOREIGN_ENTITY",
                            hypothesis="Applicant is a foreign national, NRI, or corporate entity with foreign participation/control",
                            condition_description="Regulated strictly under Section 3(1) and Section 6 of Biological Diversity Act (NBA Form I/III prior approval)",
                            relevant_sections=["Section 3(1)", "Section 6(1)", "Form I", "Form III", "Rule 14 Biological Diversity Rules"],
                            assumptions={"citizenship": "FOREIGN_NATIONAL", "entity_type": "BODY_CORPORATE_FOREIGN"},
                        ),
                    ],
                    uncertainty_areas=[
                        "Applicant nationality or sovereign domicile",
                        "Equity ownership and foreign voting rights (Section 3(2))",
                    ],
                    missing_information=[
                        "Applicant citizenship document or corporate incorporation certificate",
                        "Foreign investment / shareholding declaration",
                    ],
                    clarification_prompt=understanding.clarification_prompt,
                ).model_dump()

            tasks.append(
                TaskNode(
                    task_id=abs_task_id,
                    task_type=TaskType.ABS_ASSESSMENT,
                    description=f"Biological Diversity Act access & benefit-sharing compliance assessment",
                    objective="Determine NBA approval (Sec 3/6) vs SBB intimation (Sec 7) obligations and applicable statutory forms",
                    specialist=SpecialistServiceId.ABS_ENGINE,
                    jurisdiction=JurisdictionMode.INDIA,
                    dependencies=abs_deps,
                    status=TaskStatus.READY if not abs_deps else TaskStatus.PENDING,
                    input_context={
                        "query": query,
                        "applicant": applicant,
                        "resources": formulation.get("ingredients") or [formulation.get("formulation_name")] or [query],
                        "commercial": commercial,
                        "as_of_date": as_of_date,
                    },
                    conditional_context=conditional_context,
                    required_evidence=["ABS_DETERMINATION", "STATUTORY_FORM_REQUIREMENT"],
                )
            )

        # 6. Statutory Legal RAG (Section 3(p), 3(d), etc.)
        if TaskType.LEGAL_RAG in domains or not tasks:
            legal_task_id = f"task-{task_idx:02d}-patent-statutory-rag"
            task_idx += 1
            # Statutory Legal RAG is an independent Level 0 discovery task
            tasks.append(
                TaskNode(
                    task_id=legal_task_id,
                    task_type=TaskType.LEGAL_RAG,
                    description=f"Patents Act statutory provisions & TKDL non-patentability research (Sec 3(p), 3(e), 3(d))",
                    objective="Retrieve statutory provisions, patent examiner guidelines, and prior case law relating to traditional knowledge patent exclusions",
                    specialist=SpecialistServiceId.LEGAL_RETRIEVER,
                    jurisdiction=understanding.jurisdiction,
                    dependencies=[],
                    status=TaskStatus.READY,
                    input_context={
                        "query": query,
                        "jurisdiction": understanding.jurisdiction.value,
                        "as_of_date": as_of_date,
                        "top_k": 5,
                    },
                    required_evidence=["ACT_SECTION", "EXAMINER_GUIDELINES"],
                )
            )

        # Check maximum task limit
        max_tasks = getattr(self.settings, "ORCHESTRATOR_MAX_TASKS", 8)
        if len(tasks) > max_tasks:
            raise ValueError(
                f"Generated task plan exceeds maximum allowable tasks: {len(tasks)} > {max_tasks}."
            )

        return tasks

    def _decompose_comparative(self, understanding: QueryUnderstandingResult) -> List[TaskNode]:
        """Generate parallel, partitioned tasks for comparative cross-jurisdiction research."""
        query = understanding.query
        as_of_date = understanding.temporal_context

        # Task 1: India sovereign research
        task_india = TaskNode(
            task_id="task-01-comparative-india",
            task_type=TaskType.LEGAL_RAG,
            description=f"Indian legal and regulatory framework analysis: {query}",
            objective="Retrieve Indian Patents Act (Sec 3(p)/3(d)) and Biological Diversity Act statutory provisions",
            specialist=SpecialistServiceId.LEGAL_RETRIEVER,
            jurisdiction=JurisdictionMode.INDIA,
            dependencies=[],
            status=TaskStatus.READY,
            input_context={
                "query": query,
                "jurisdiction": JurisdictionMode.INDIA.value,
                "as_of_date": as_of_date,
                "top_k": 5,
            },
            required_evidence=["INDIAN_ACT_SECTION"],
        )

        # Task 2: International treaty research
        task_intl = TaskNode(
            task_id="task-02-comparative-international",
            task_type=TaskType.INTERNATIONAL_LEGAL_RESEARCH,
            description=f"International treaty framework analysis: {query}",
            objective="Retrieve TRIPS (Art 27.3(b)), CBD, and Nagoya Protocol provisions",
            specialist=SpecialistServiceId.LEGAL_RETRIEVER,
            jurisdiction=JurisdictionMode.INTERNATIONAL,
            dependencies=[],
            status=TaskStatus.READY,
            input_context={
                "query": query,
                "jurisdiction": JurisdictionMode.INTERNATIONAL.value,
                "as_of_date": as_of_date,
                "top_k": 5,
            },
            required_evidence=["INTERNATIONAL_TREATY_ARTICLE"],
        )

        return [task_india, task_intl]
