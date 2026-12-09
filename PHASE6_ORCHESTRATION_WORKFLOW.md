# Phase 6 — Orchestration Workflow & Lifecycle Specification
## Query Decomposition, DAG Task Planning, State Transitions & Synthesis

**Document Version:** 1.0.0  
**Phase:** Phase 6.0 (Workflow Specification Baseline)  
**Project:** IP-SAKTI Sahayak  
**Target Environment:** Local Windows 10/11 x64, 8 GB RAM, Python 3.13, FastAPI, React 19 / Vite  

---

## 1. Overview of the Orchestration Lifecycle

The IP-SAKTI Sahayak Orchestration Workflow transitions an incoming multi-domain research query through six distinct, observable stages:

```
[ Stage 1: Intake & Query Understanding ]
                     |
                     v
[ Stage 2: Decomposition & DAG Task Planning ]
                     |
                     v
[ Stage 3: Topological Sorting & Validation ]
                     |
                     v
[ Stage 4: Coordinated In-Process Execution ]
                     |
                     v
[ Stage 5: Multi-Source Evidence Verification ]
                     |
                     v
[ Stage 6: Grounded Synthesis & Aggregation ]
```

Every stage produces typed, immutable data structures that are inspectable at runtime, enabling the frontend to display live execution progress, intermediate findings, and final reports.

---

## 2. Stage 1: Query Understanding & Entity Extraction

### 2.1 Domain Identification Heuristics
When a user submits a natural language inquiry, `QueryUnderstandingEngine` inspects the query string using deterministic keyword and entity matchers:

1. **`PRODUCT_CLASSIFICATION` Signals:**
   - Mentions: "classical medicine", "proprietary", "patent medicine", "ayurvedic aahar", "cosmetic", "food supplement", "shelf life", "manufacturing license", "Form 24", "Form 25".
2. **`PATENT_ELIGIBILITY` Signals:**
   - Mentions: "patent", "patentable", "patentability", "Section 3(p)", "Section 3(e)", "Section 3(j)", "traditional knowledge", "synergism", "efficacy", "Form 1", "complete specification".
3. **`BIODIVERSITY_ABS` Signals:**
   - Mentions: "biological resources", "access and benefit sharing", "ABS", "National Biodiversity Authority", "NBA", "State Biodiversity Board", "SBB", "Form I", "Form II", "Form III", "Section 3", "Section 7", "foreign entity", "NRI", "commercial utilization".
4. **`CLASSICAL_FORMULARY` Signals:**
   - Mentions: "classical formulation", "Churna", "Vati", "Ghrita", "Taila", "Asava", "Arishta", "Bhasma", "First Schedule", "Sarangadhara Samhita", "Charaka", "Sushruta", specific formulation names (e.g., "Trikatu", "Triphala").
5. **`PRIOR_ART_SIMILARITY` Signals:**
   - Mentions: "prior art", "novelty", "existing formulations", "known ingredients", "overlap", "similarity", "anticipation".
6. **`INTERNATIONAL_TREATY` Signals:**
   - Mentions: "export", "PCT", "international patent", "TRIPS", "CBD", "Nagoya Protocol", "foreign patent office", "Article 27.3(b)".

### 2.2 Parameter & Context Extraction
The engine extracts four structured context dictionaries:
- `ApplicantContext`: Nationality, incorporation jurisdiction, foreign control status, AYUSH practitioner registration.
- `FormulationContext`: Formulation name, constituent ingredients (Sanskrit and binomials), plant parts, prescribed proportions, dosage form, classical treatise references.
- `CommercialContext`: Research only, commercial manufacturing, domestic marketing, foreign export, IPR application.
- `TemporalContext`: Point-in-time date (`as_of_date`), defaults to current active law if omitted.

---

## 3. Stage 2: Decomposition & DAG Task Planning

### 3.1 Canonical Commercialization Example
Consider the complex user query:
> *"I am an Indian entrepreneur planning to commercialize an Ayurvedic formulation based on Trikatu Churna with added honey in India. What product classification, patent restrictions under Section 3(p), Biological Diversity Act approvals, and prior-art similarities should I evaluate?"*

The `TaskPlanner` decomposes this request into five typed, interrelated subtasks:

```
                          [Task 1: Classical Monograph Lookup]
                                         |
                                         v
                         [Task 2: Botanical Disambiguation]
                                   /            \
                                  v              v
           [Task 3: Product Classification]   [Task 4: Prior-Art Similarity]
                         |                                |
                         v                                v
           [Task 5: ABS Pathway Assessment]   [Task 6: Patent Section 3(p) Bar]
                         \                                /
                          \                              /
                           v                            v
                            [Task 7: Final Synthesis]
```

### 3.2 Task Node Schema
Each task is represented by a `TaskNode` object:

```python
class TaskNode(BaseModel):
    task_id: str                      # e.g., "task-01-classical-lookup"
    task_type: TaskType               # e.g., TaskType.CLASSICAL_FORMULARY_LOOKUP
    objective: str                    # Concise task description
    specialist_service: str           # e.g., "ClassicalRetrievalService"
    dependencies: List[str]           # Prerequisite task_ids
    jurisdiction: Jurisdiction        # INDIA, INTERNATIONAL, or COMPARATIVE
    input_context: Dict[str, Any]     # Parameters required by specialist adapter
    status: TaskStatus                # PENDING, READY, RUNNING, COMPLETED, etc.
    timeout_seconds: float = 5.0      # Task execution timeout
    max_retries: int = 1              # Maximum execution attempts
    retry_count: int = 0              # Current attempt counter
    execution_start_time: Optional[float] = None
    execution_duration_ms: Optional[float] = None
    evidence_items: List[EvidenceItem] = Field(default_factory=list)
    result_data: Optional[Dict[str, Any]] = None
    failure_reason: Optional[str] = None
```

### 3.3 Dependency Rules & Cycle Prevention
1. **Upstream Data Ingestion:**
   - If Task B requires the output of Task A (e.g., Task 3 `Product Classification` determines whether Task 5 `ABS Assessment` qualifies for AYUSH practitioner exemptions), Task B explicitly declares `dependencies = ["task-03-classification"]`.
2. **Cycle Prevention via Kahn's Algorithm:**
   - The planner computes in-degrees for all nodes.
   - Nodes with in-degree 0 are queued.
   - The queue is drained, decrementing neighbor in-degrees.
   - If the count of visited nodes does not equal total nodes $N$, a cycle exists; the planner rejects the plan with `CyclicDependencyError`.
3. **Depth Guard:**
   - The longest path in the DAG must not exceed depth **$D = 3$**. Any plan exceeding depth 3 is pruned or flattened.

---

## 4. Stage 3: Finite State Machine & Execution Engine

Each task within the DAG transitions through a strictly governed finite state machine:

```
                     +---------------------------------------+
                     |               PENDING                 |
                     +---------------------------------------+
                                         |
                                         | (All dependencies COMPLETED)
                                         v
                     +---------------------------------------+
                     |                READY                  |
                     +---------------------------------------+
                                         |
                                         | (Thread pool dispatches task)
                                         v
                     +---------------------------------------+
                     |               RUNNING                 |
                     +---------------------------------------+
                       /          |             \          \
        (Success)     /   (Error) |   (Timeout)  \          \ (Missing blocking fact)
                     v            v               v          v
               +-----------+ +----------+ +-----------+ +--------------------+
               | COMPLETED | |  FAILED  | |  FAILED   | | NEEDS_CLARIFICATION|
               +-----------+ +----------+ +-----------+ +--------------------+
                                  |
                                  | (Triggers downstream dependency skip)
                                  v
                            +-----------+
                            |  SKIPPED  |
                            +-----------+
```

### 4.1 State Descriptions & Triggers
- **`PENDING`:** Initial state. The task is waiting for one or more upstream prerequisite tasks to finish.
- **`READY`:** All declared dependencies have reached `COMPLETED`. The task is queued for thread pool allocation.
- **`RUNNING`:** The task has acquired a thread in the `ThreadPoolExecutor` and is actively invoking its specialist adapter.
- **`COMPLETED`:** The specialist adapter executed successfully, returned structured output, and passed evidence verification.
- **`FAILED`:** The specialist threw an unhandled exception, returned invalid data, or exceeded its `timeout_seconds`.
- **`SKIPPED`:** One or more upstream dependencies failed or needed clarification. This task cannot execute safely and is marked skipped without stalling the workflow.
- **`NEEDS_CLARIFICATION`:** The task encountered missing critical information (e.g., applicant nationality) that prevents legal pathway determination.

---

## 5. Stage 4: In-Process Specialist Execution & Context Propagation

Execution occurs via the `SpecialistCoordinator` using an in-process `concurrent.futures.ThreadPoolExecutor(max_workers=2)`.

### 5.1 Context Propagation Protocol
When Task B depends on Task A:
1. When Task A reaches `COMPLETED`, its `result_data` dictionary is published to the shared `WorkflowContext`.
2. Before Task B transitions from `READY` to `RUNNING`, the coordinator runs the `ContextPropagationHook`:
   - It extracts needed fields from Task A's `result_data` (e.g., `primary_category = "classical_ayurvedic_medicine"`).
   - It merges these fields into Task B's `input_context`.
   - The specialist adapter for Task B receives the enriched parameter bundle.

### 5.2 Failure Containment
If Task A transitions to `FAILED`:
1. Task B's dependencies are inspected.
2. If Task B has hard dependencies on Task A, Task B transitions directly to `SKIPPED` with `failure_reason = "Prerequisite Task A failed"`.
3. If Task B can execute with partial context (soft dependency), Task B executes with default or conservative assumptions, noting the limitation in its metadata.
4. Independent branches in the DAG continue executing unimpeded.

---

## 6. Stage 5: Multi-Source Evidence Verification

Before task outputs are admitted into the final aggregation pool, the `EvidenceVerificationCoordinator` validates all extracted evidence records:

### 6.1 Provenance Cross-Check
For each emitted citation tag `[Ref: doc_id | section_ref | version_id]`:
- The coordinator verifies that `doc_id` exists in `data/corpus_manifest.json` or `legal_kg.db`.
- The coordinator verifies that the chunk text contains the cited statutory language.
- Citations that fail cross-checking are quarantined and omitted from the final report.

### 6.2 Jurisdictional & Temporal Filtering
- **Jurisdictional Boundary:** If a subtask is tagged `INDIA`, any international treaty chunk accidentally surfaced is dropped.
- **Temporal Validity:** For queries evaluating current active law, provisions marked `SUPERSEDED` or `REPEALED` are flagged. If a provision is marked `UNKNOWN` (e.g., notification commencement unindexed), it is labeled:
  > *"Statutory provision temporal status is UNKNOWN as of the requested evaluation date. Evaluated based on enacted statutory text."*

---

## 7. Stage 6: Grounded Synthesis & Aggregation

The `ResultSynthesizer` consolidates outputs from all completed tasks into the final research synthesis:

### 7.1 Mandatory 13-Section Synthesis Structure

```json
{
  "user_objective": "Commercialization of classical Ayurvedic formulation with additives in India",
  "workflow_status": "COMPLETED",
  "product_classification": {
    "status": "CLASSIFIED",
    "primary_category": "proprietary_ayurvedic_medicine",
    "statutory_basis": "Section 3(h), Drugs and Cosmetics Act, 1940",
    "conditions": "Addition of modern excipients or non-classical additives transitions the formulation from classical to proprietary Ayurvedic medicine."
  },
  "completed_workstreams": [
    "task-01-classical-lookup",
    "task-02-botanical-disambiguation",
    "task-03-classification",
    "task-04-prior-art-similarity",
    "task-05-abs-assessment",
    "task-06-patent-section-3p"
  ],
  "evidence_grounded_findings": {
    "classification": "...",
    "patentability": "...",
    "biodiversity_abs": "...",
    "prior_art": "..."
  },
  "verified_citations": [
    {
      "formatted_ref": "[Ref: doc-drugs_and_cosmetics_act_1940 | Section 3(h) | v1940 | INDIA]",
      "title": "The Drugs and Cosmetics Act, 1940",
      "authority": "Ministry of Health and Family Welfare / AYUSH"
    },
    {
      "formatted_ref": "[Ref: doc-73b5bf10_b04e_4f45_abef_87ff117315dc | Section 3(p) | v1970 | INDIA]",
      "title": "The Patents Act, 1970",
      "authority": "Legislative Department, Ministry of Law and Justice"
    }
  ],
  "jurisdiction_breakdown": {
    "domestic_india_findings": "...",
    "international_treaty_findings": null
  },
  "missing_information": [
    "Applicant citizenship / entity ownership structure (assumed Indian citizen)",
    "Exact source state of procured biological raw materials (wild vs cultivated)"
  ],
  "failed_or_unavailable_workstreams": [],
  "conflicting_evidence": [],
  "safe_abstentions": [],
  "recommended_next_steps": [
    "1. Obtain manufacturing license under Form 25-D from State Licensing Authority.",
    "2. Submit prior intimation under Section 7 to State Biodiversity Board prior to commercial procurement.",
    "3. Ensure patent claims demonstrate synergistic efficacy over classical formulation to overcome Section 3(p) and 3(e) bars."
  ],
  "statutory_disclaimer": "Mandatory Legal & Medical Informational Disclaimer: ..."
}
```

---

## 8. Workflow Concurrency and Cancellation Mechanics

1. **Cancellation Propagation:**
   - When a user cancels an active workflow via the UI or API (`DELETE /api/v1/orchestrator/workflows/{workflow_id}`), a thread-safe `threading.Event` cancellation token is flagged.
   - All currently executing specialist adapters check the token at function entry and after each retrieval call.
   - Pending tasks in the queue are purged immediately.
   - The workflow transitions to `CANCELLED` within $\le 500$ ms.
2. **Deterministic Timeouts:**
   - The master coordinator monitors total elapsed time against `workflow_timeout_seconds` (default: 20.0 s).
   - If the timeout expires before all tasks finish, running tasks are signalled to abort, completed tasks are retained, and the synthesizer produces a `PARTIALLY_COMPLETED` report clearly noting which workstreams timed out.

