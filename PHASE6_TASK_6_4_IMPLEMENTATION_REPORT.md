# Phase 6.4 — Synthesis, Citation Integration & Natural-Language Research Report Generator Implementation Report

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Phase:** Phase 6 — Agentic Multi-Source Orchestration  
**Task:** Phase 6.4 — Synthesis, Citation Integration & Natural-Language Research Report Generator  
**Architectural Authority:** ADR-014: Bounded Deterministic DAG-Based Multi-Source Orchestration; `PHASE6_REQUIREMENTS.md`; `PHASE6_ARCHITECTURE_DESIGN.md`; `PHASE6_ORCHESTRATION_WORKFLOW.md`; `PHASE6_EXECUTION_GOVERNANCE.md`; `PHASE6_API_CONTRACTS.md`  
**Evaluation Status:** PASS (35 / 35 Phase 6.4 synthesis tests passing; 106 / 106 cumulative Phase 6 tests passing; all database & corpus invariants intact)

---

## 1. Actual Synthesis Architecture

Task 6.4 implements a grounded, citation-integrated natural-language research report synthesis subsystem. Consuming the normalized `AggregatedEvidencePackage` produced by Task 6.3, it produces a structured, fully auditable, and citation-grounded research report (`GroundedResearchReport`).

```
+---------------------------------------------------------------------------------------------------+
|                        AggregatedEvidencePackage (from Task 6.3 Aggregator)                       |
+---------------------------------------------------------------------------------------------------+
                                                  |
                                                  v
+---------------------------------------------------------------------------------------------------+
|                                        SynthesisEngine                                            |
|  - Coordinates synthesis workflow                                                                 |
|  - Ingests TaskPlan, WorkflowState, and evaluation anchor date                                    |
|  - Audits execution outcomes (completed, failed, skipped, needs clarification)                    |
+---------------------------------------------------------------------------------------------------+
           |                             |                             |
           v                             v                             v
+----------------------+      +----------------------+      +----------------------+
|    ClaimSelector     |      |  CitationIntegrator  |      |  UncertaintyHandler  |
| - Extracts findings  |      | - Filters to VERIFIED|      | - Preserves branches |
| - Maps claim IDs     |      | - Deduplicates keys  |      | - Formats conflicts  |
| - Enforces evidence  |      | - Links to claims    |      | - Flags UNKNOWN/     |
| - Distinguishes recs |      | - Rejects fabricated |      |   INACTIVE temporal  |
+----------------------+      +----------------------+      +----------------------+
           \                             |                             /
            \                            |                            /
             v                           v                           v
+---------------------------------------------------------------------------------------------------+
|                                        ReportComposer                                             |
|  - Deterministic Markdown composition (hallucination-free primary baseline & fallback)            |
|  - Synthesizes 13 canonical sections: Executive Summary, Classification, Regulatory,              |
|    IP & Section 3(p), Biological Diversity ABS, Classical Monographs, Prior Art Leads,           |
|    International Treaties, Conflicts, Temporal Disclosures, Missing Information, and Disclaimer   |
+---------------------------------------------------------------------------------------------------+
                                                  |
                                                  v
+---------------------------------------------------------------------------------------------------+
|                           Optional LLM Narrative Enhancement (LLMService)                         |
|  - Strictly constrained by verified claims and citations                                          |
|  - Skipped if unconfigured or times out; falls back seamlessly to deterministic output            |
+---------------------------------------------------------------------------------------------------+
                                                  |
                                                  v
+---------------------------------------------------------------------------------------------------+
|                                      SynthesisValidator                                           |
|  - Audits claim-evidence relationships (downgrades unsupported/contradicted claims)               |
|  - Verifies citations against authoritative package records                                       |
|  - Scans text for fabricated or unregistered statutory tags                                       |
|  - Enforces sovereign jurisdiction partition separation                                           |
|  - Enforces maximum character bounds (MAX_REPORT_CHARACTERS = 50,000)                             |
+---------------------------------------------------------------------------------------------------+
                                                  |
                                                  v
+---------------------------------------------------------------------------------------------------+
|                               Validated GroundedResearchReport                                    |
+---------------------------------------------------------------------------------------------------+
```

---

## 2. Existing Generation Services Reused

Task 6.4 reuses existing generation, verification, and disclaimer modules from Phases 1–5:

1. **`LLMService` (`backend/app/services/generation/llm_service.py`):**
   - Reused for controlled LLM text generation with safe API key handling. If unconfigured or failing, it safely returns `None`, allowing seamless deterministic fallback without raising unhandled exceptions.
2. **`LEGAL_DISCLAIMER` (`backend/app/core/constants.py`):**
   - Reused the standard mandatory statutory legal and medical informational disclaimer, injected into every generated report.
3. **`Citation` Schema (`backend/app/schemas/query.py`):**
   - Reused the existing frontend-compatible `Citation` model (`document_id`, `section_ref`, `version_id`, `title`, `authority`, `jurisdiction`, `formatted_ref`).
4. **`CitationVerifier` Tag Syntax (`backend/app/services/verification/citation.py`):**
   - Maintained strict compatibility with standardized bracketed citation tags: `[Ref: <document_id> | <section_ref> | <version_id>]`.

---

## 3. Report Schema

Implemented in `backend/app/schemas/report.py`:

- **`GroundedClaim`:**
  - `claim_id`: Deterministic ID (e.g. `claim-01`).
  - `statement`: Propositional assertion statement.
  - `domain`: Legal/technical domain (`CLASSIFICATION`, `STATUTORY_LEGAL`, `BIODIVERSITY_ABS`, `PRIOR_ART`, `CLASSICAL_FORMULATION`, `INTERNATIONAL_TREATY`, `COMPARATIVE_LAW`).
  - `finding_id`: Traceability to originating specialist finding.
  - `support_level`: `EvidenceClaimAlignmentStatus` (`SUPPORTED`, `PARTIALLY_SUPPORTED`, `UNSUPPORTED`, `CONTRADICTED`, `CONDITIONAL`, `INSUFFICIENT_EVIDENCE`).
  - `supporting_evidence_ids`: Verified evidence items grounding the claim.
  - `contradicting_evidence_ids`: Evidence items refuting the claim.
  - `citations`: Formatted citation reference strings linked to this claim.
  - `jurisdiction`: `JurisdictionMode` (`INDIA`, `INTERNATIONAL`, `COMPARATIVE`).
  - `temporal_status`: `EvidenceTemporalStatus` (`ACTIVE`, `INACTIVE`, `UNKNOWN`).
  - `is_conditional`: True if reliant on unconfirmed factual assumptions.
  - `conditional_assumptions`: Dictionary of assumed facts.
  - `is_recommendation`: True if procedural suggestion rather than statutory fact.

- **`ConditionalScenarioReport`:**
  - `branch_id`, `hypothesis`, `assumptions`, `applicable_provisions`, `findings`, `evidence_ids`, `needed_clarifications`.

- **`ConflictReportItem`:**
  - `conflict_id`, `conflict_type`, `severity`, `provision_ref`, `description`, `source_a_summary`, `source_b_summary`, `citations`, `human_review_guidance`.

- **`TemporalUncertaintyItem`:**
  - `provision_ref`, `document_id`, `temporal_status`, `explanation`, `valid_from`, `valid_to`.

- **`FailedWorkstreamReport`:**
  - `task_id`, `task_type`, `specialist_id`, `status` (`FAILED`, `SKIPPED`, `NEEDS_CLARIFICATION`), `reason`, `impact_on_report`.

- **`GroundedResearchReport`:**
  - Full canonical report structure with 26 typed fields covering metadata, executive summary, domain sections (classification, regulatory, IP, ABS, classical, prior art, international), uncertainty ledgers, audit indices, citations, limitations, and legal disclaimer.

---

## 4. Claim Selection

Implemented in `backend/app/services/orchestration/claim_selector.py`:

1. Consumes `AggregatedEvidencePackage.findings` and `claim_mappings`.
2. Inspects candidate supporting evidence IDs and filters them strictly to those present in `package.verified_evidence`.
3. Evaluates evidentiary entailment support level:
   - If `finding.is_conditional`: `CONDITIONAL`.
   - If refuted by contradicting evidence: `CONTRADICTED`.
   - If lacking verified supporting evidence: `INSUFFICIENT_EVIDENCE`.
   - If verified evidence is attached: `SUPPORTED`.
4. Procedural recommendations are generated with `is_recommendation=True` and do not require statutory evidence.

---

## 5. Citation Integration

Implemented in `backend/app/services/orchestration/citation_integrator.py`:

1. Filters exclusively to `EvidenceVerificationStatus.VERIFIED` evidence records. Unverified, unresolved, or invalid records are strictly excluded.
2. Canonical deduplication: prevents duplicate citations in the report by keying on `(document_id, section_ref, version_id)`.
3. Standardized formatting: produces `Citation` models matching frontend expectations with `[Ref: doc_id | provision | version]`.
4. Rejects fabricated or malformed citation tags.

---

## 6. Conditional Findings

Implemented across `UncertaintyHandler`, `ReportComposer`, and `SynthesisValidator`:

1. **Bifurcated Pathways Preserved:** Alternative conditional branches (e.g., Indian domestic entity vs foreign corporation under Section 3 vs Section 7 of the BD Act) are presented as distinct scenarios in `report.conditional_scenarios`.
2. **No Automatic Selection:** The engine never automatically selects one branch without confirmed applicant nationality or legal status.
3. **Traceable Assumptions:** Each branch retains its explicit hypotheses and lists the precise missing factual inputs needed for confirmation in `report.missing_information`.

---

## 7. Conflict Presentation

Implemented in `UncertaintyHandler` and `ReportComposer`:

1. Translates `AggregatedEvidencePackage.conflict_records` into transparent `ConflictReportItem`s.
2. Reports both sides of statutory or specialist divergences (e.g. Section 3(p) exclusion vs Section 3(e) synergy) along with citations for each position.
3. Never automatically resolves legal conflicts using similarity scores orrecency heuristics.
4. Includes practical guidance for human legal practitioner review.

---

## 8. Jurisdiction Handling

Implemented across all synthesis modules:

1. **`INDIA` Mode:** The report includes only Indian domestic statutory citations and authorities (CGPDTM, NBA, SLA, Ministry of AYUSH). Any international citations are rejected by `SynthesisValidator`.
2. **`INTERNATIONAL` Mode:** The report includes only multilateral treaty citations and frameworks (CBD, Nagoya Protocol, TRIPS, WIPO GRATK).
3. **`COMPARATIVE` Mode:** Domestic and international positions are segregated into distinct sections, accompanied by explicit guidance on jurisdictional boundaries (national legislation governs local compliance; international treaties set overarching multilateral standards).

---

## 9. Temporal Handling

Implemented in `UncertaintyHandler` and `ReportComposer`:

1. Anchors all temporal checks to an explicit `evaluation_date`.
2. Provisions marked `INACTIVE` (repealed or superseded) are flagged in `report.temporal_uncertainties` and presented as historical context rather than active law.
3. Provisions with unindexed commencement dates are preserved as `UNKNOWN` without temporal guesswork.

---

## 10. Partial Workflow Behavior

Implemented in `SynthesisEngine` and `ReportComposer`:

1. Incomplete workflows (where some tasks succeeded and others failed or were skipped) synthesize a partial report with `overall_status = WorkflowStatus.PARTIALLY_COMPLETED`.
2. Failed and skipped tasks are recorded in `report.failed_workstreams` detailing the task type, failure reason, and missing domain analysis.
3. Skipped dependent tasks are never falsely represented as completed or verified.

---

## 11. Deterministic Fallback

Implemented in `ReportComposer`:

1. Operates as the robust primary baseline and fallback generator if LLM inference is unconfigured, times out, or produces unverified content.
2. Generates comprehensive, structured Markdown prose from validated claims, citations, and ledgers.
3. Omits absent domains (`None`) rather than generating generic boilerplate.
4. Guarantees deterministic, reproducible report output across multiple invocations.

---

## 12. Validation Behavior

Implemented in `backend/app/services/orchestration/synthesis_validator.py`:

The `SynthesisValidator` performs exhaustive pre-release checks:
- **Report Size Bound:** Enforces `MAX_REPORT_CHARACTERS = 50,000`.
- **Claim-Evidence Integrity:** Ensures every referenced evidence ID exists in the package ledger.
- **Entailment Integrity:** Downgrades claims falsely claiming `SUPPORTED` without verified evidence to `INSUFFICIENT_EVIDENCE`.
- **Citation Provenance:** Ensures every citation matches an authenticated record in `package.verified_evidence`.
- **Prose Scan:** Scans generated text for unregistered bracketed citation tags (e.g. `[Ref: doc-fake | Sec 999 | v1]`).
- **Jurisdiction Boundary:** Detects international citations in domestic Indian reports.
- **Status Consistency:** Rejects `overall_status == COMPLETED` if failed workstreams exist.

---

## 13. Test Results

All 35 tests in `tests/test_orchestrator_synthesis.py` pass cleanly:

```
tests/test_orchestrator_synthesis.py::test_01_complete_workflow_report_generation PASSED [  2%]
tests/test_orchestrator_synthesis.py::test_02_single_domain_legal_report PASSED [  5%]
tests/test_orchestrator_synthesis.py::test_03_complex_commercialization_report PASSED [  8%]
tests/test_orchestrator_synthesis.py::test_04_valid_citation_integration PASSED [ 11%]
tests/test_orchestrator_synthesis.py::test_05_fabricated_citation_rejection PASSED [ 14%]
tests/test_orchestrator_synthesis.py::test_06_unverified_citation_rejection PASSED [ 17%]
tests/test_orchestrator_synthesis.py::test_07_unsupported_claim_rejection PASSED [ 20%]
tests/test_orchestrator_synthesis.py::test_08_claim_without_evidence PASSED [ 22%]
tests/test_orchestrator_synthesis.py::test_09_claim_with_multiple_supporting_sources PASSED [ 25%]
tests/test_orchestrator_synthesis.py::test_10_claim_with_contradicting_evidence PASSED [ 28%]
tests/test_orchestrator_synthesis.py::test_11_conditional_abs_report PASSED [ 31%]
tests/test_orchestrator_synthesis.py::test_12_missing_applicant_information PASSED [ 34%]
tests/test_orchestrator_synthesis.py::test_13_ambiguous_botanical_identity PASSED [ 37%]
tests/test_orchestrator_synthesis.py::test_14_indian_only_report PASSED  [ 40%]
tests/test_orchestrator_synthesis.py::test_15_international_only_report PASSED [ 42%]
tests/test_orchestrator_synthesis.py::test_16_comparative_report PASSED  [ 45%]
tests/test_orchestrator_synthesis.py::test_17_temporal_active PASSED     [ 48%]
tests/test_orchestrator_synthesis.py::test_18_temporal_inactive PASSED   [ 51%]
tests/test_orchestrator_synthesis.py::test_19_temporal_unknown PASSED    [ 54%]
tests/test_orchestrator_synthesis.py::test_20_historical_provision_presentation PASSED [ 57%]
tests/test_orchestrator_synthesis.py::test_21_potential_source_conflict PASSED [ 60%]
tests/test_orchestrator_synthesis.py::test_22_material_source_conflict PASSED [ 62%]
tests/test_orchestrator_synthesis.py::test_23_failed_specialist_task_reporting PASSED [ 65%]
tests/test_orchestrator_synthesis.py::test_24_skipped_specialist_task_reporting PASSED [ 68%]
tests/test_orchestrator_synthesis.py::test_25_partial_workflow_report PASSED [ 71%]
tests/test_orchestrator_synthesis.py::test_26_missing_evidence_requirements PASSED [ 74%]
tests/test_orchestrator_synthesis.py::test_27_llm_unavailable_fallback PASSED [ 77%]
tests/test_orchestrator_synthesis.py::test_28_llm_malformed_output_fallback PASSED [ 80%]
tests/test_orchestrator_synthesis.py::test_29_unsupported_statutory_reference_rejection PASSED [ 82%]
tests/test_orchestrator_synthesis.py::test_30_duplicate_citation_handling PASSED [ 85%]
tests/test_orchestrator_synthesis.py::test_31_deterministic_report_generation PASSED [ 88%]
tests/test_orchestrator_synthesis.py::test_32_claim_evidence_reference_integrity PASSED [ 91%]
tests/test_orchestrator_synthesis.py::test_33_report_status_correctness PASSED [ 94%]
tests/test_orchestrator_synthesis.py::test_34_no_unsupported_legal_conclusions PASSED [ 97%]
tests/test_orchestrator_synthesis.py::test_35_maximum_report_size_and_bounded_processing PASSED [100%]

============================= 35 passed in 1.73s ==============================
```

---

## 14. Regression Results

All 106 cumulative orchestration tests pass cleanly:

| Test Suite | Module | Test Count | Pass Rate |
|---|---|---|---|
| `test_orchestrator_planner.py` | Phase 6.1: Query Understanding & Adapters | 16 | 100% (16/16) |
| `test_orchestrator_execution.py` | Phase 6.2: DAG Execution Engine & Lifecycle | 25 | 100% (25/25) |
| `test_orchestrator_aggregation.py` | Phase 6.3: Evidence Aggregator & Reconciliation | 30 | 100% (30/30) |
| `test_orchestrator_synthesis.py` | Phase 6.4: Report Synthesis & Citation Integration | 35 | 100% (35/35) |
| **Cumulative Orchestration Suite** | **Phases 6.1 – 6.4** | **106** | **100% (106/106)** |

---

## 15. Database and Corpus Invariant Verification

Verified via `scratch/verify_invariants.py`:

```
=== SQLITE INVARIANTS ===
Nodes: 2575 (expected 2575) -> PASS
Edges: 5102 (expected 5102) -> PASS
Provenance: 11308 (expected 11308) -> PASS
Temporal: 458 (expected 458) -> PASS

=== CHROMADB INVARIANTS ===
ayurveda_legal_corpus: 5946 (expected 5946) -> PASS
ayurveda_classical_formulary_corpus: 7 (expected 7) -> PASS

ALL DATA INVARIANTS PRESERVED: True
```

Zero modifications were made to the legal knowledge graph, vector collections, or historical datasets.

---

## 16. Production Flag Verification

Verified against `backend/app/core/config.py`:

```python
s = get_settings()
s.HYBRID_PRODUCTION_ENABLED   == False  # PASS
s.HYBRID_CANARY_ENABLED       == False  # PASS
s.HYBRID_CANARY_PERCENTAGE    == 0      # PASS
```

Production hybrid and canary flags remain strictly disabled (`False`, `False`, `0`).

---

## 17. Files Created and Modified

### Created:
1. `backend/app/schemas/report.py` — Canonical Pydantic schemas for `GroundedResearchReport`, `GroundedClaim`, `ConditionalScenarioReport`, `ConflictReportItem`, `TemporalUncertaintyItem`, and `FailedWorkstreamReport`.
2. `backend/app/services/orchestration/claim_selector.py` — Claim selection, evidentiary entailment mapping, and recommendation tagging.
3. `backend/app/services/orchestration/citation_integrator.py` — Verified citation extraction, deduplication, and linkage.
4. `backend/app/services/orchestration/uncertainty_handler.py` — Conditional scenario builder, conflict formatter, and temporal uncertainty handler.
5. `backend/app/services/orchestration/report_composer.py` — Deterministic Markdown narrative synthesis across all 13 canonical sections.
6. `backend/app/services/orchestration/synthesis_validator.py` — Comprehensive post-synthesis validation audit.
7. `backend/app/services/orchestration/synthesis_engine.py` — High-level synthesis entry point and coordinator.
8. `tests/test_orchestrator_synthesis.py` — 35 exhaustive unit and integration test scenarios.
9. `PHASE6_TASK_6_4_IMPLEMENTATION_REPORT.md` — This implementation report.

### Modified:
1. `backend/app/services/orchestration/provenance_validator.py` — Refined chunk ownership matching and structural pinpoint grounding via `CitationVerifier`.
2. `backend/app/services/orchestration/__init__.py` — Re-exported all Phase 6.4 synthesis classes and schemas.
3. `TODO.md` — Updated task tracking for Phase 6.4.
4. `CHANGELOG.md` — Documented Phase 6.4 deliverables.

---

## 18. Known Limitations

1. **REST Endpoints Not Yet Mounted:** The synthesis subsystem is exposed as a Python service (`SynthesisEngine`); public REST endpoints under `/api/v1/orchestrator/` and Server-Sent Events (SSE) streaming are the explicit deliverable of Task 6.5.
2. **Frontend UI Integration Pending:** Interactive rendering of the 13-section report viewer and DAG visualizer is scheduled for Task 6.6.
3. **LLM Dependency Decoupled:** When external LLM credentials are absent, the deterministic report composer generates structured Markdown reports; rich conversational prose is generated only when API keys are configured and passes validation.

---

## 19. Recommendation for Task 6.5

The synthesis, citation integration, and natural-language report generation subsystem is complete, validated, and fully functional. It operates deterministically, protects sovereign jurisdiction boundaries, presents cross-source conflicts transparently, and strictly enforces claim-evidence grounding.

Proceed to **Phase 6.5 — FastAPI Orchestration Endpoints & Streaming Interface**, which will expose:
1. `POST /api/v1/orchestrator/workflows` (workflow initiation)
2. `GET /api/v1/orchestrator/workflows/{id}` (workflow inspection)
3. `GET /api/v1/orchestrator/workflows/{id}/events` (Server-Sent Events streaming)
4. `GET /api/v1/orchestrator/workflows/{id}/report` (retrieval of synthesized `GroundedResearchReport`)
5. `DELETE /api/v1/orchestrator/workflows/{id}` (cooperative cancellation)

