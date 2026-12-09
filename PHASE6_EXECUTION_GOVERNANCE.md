# Phase 6 — Execution Governance & Safety Controls
## Strict Resource Limits, Circuit Breakers, Anti-Hallucination & Anti-Loop Guards

**Document Version:** 1.0.0  
**Phase:** Phase 6.0 (Governance & Controls Baseline)  
**Project:** IP-SAKTI Sahayak  
**Target Environment:** Local Windows 10/11 x64, 8 GB RAM, Python 3.13, FastAPI, React 19 / Vite  

---

## 1. Executive Summary & Purpose

The purpose of Phase 6 Execution Governance is to guarantee that the multi-source orchestration layer operates as a **strictly bounded, resource-contained, and deterministic subsystem**. 

In open agentic systems, uncontrolled agent loops, unbounded tool invocations, recursive planning, and unconstrained memory consumption lead to server hangs, thread starvation, out-of-memory (OOM) crashes, and hallucinated legal advice.

This document formalizes the non-negotiable operational boundaries, configurable thresholds, circuit breaker policies, anti-loop guards, and hardware sizing rules governing all orchestration executions within IP-SAKTI Sahayak.

---

## 2. Configurable Bounds & Recommended Sizing Defaults

Every operational parameter governing orchestration execution is exposed via Pydantic settings in `backend/app/core/config.py` with strict, validated ranges:

| Governance Parameter | Configuration Key | Default Value | Hard Boundary Range | Sizing Justification for 8 GB RAM Windows Laptop |
| :--- | :--- | :---: | :---: | :--- |
| **Max Subtasks per Request** | `ORCHESTRATOR_MAX_TASKS` | **8** | $1 \le N \le 10$ | Limits total workflow complexity. A commercialization inquiry needs at most 5–7 workstreams (Classification, ABS, Classical, Prior-Art, Patents, International, Synthesis). Exceeding 10 indicates unconstrained decomposition. |
| **Max Dependency Depth** | `ORCHESTRATOR_MAX_DAG_DEPTH` | **3** | $1 \le D \le 4$ | Prevents deep sequential dependency chains. In our domain, dependencies never exceed 3 levels (e.g., Classical Lookup $\rightarrow$ Botanical Disambiguation $\rightarrow$ ABS Assessment $\rightarrow$ Synthesis). |
| **Max Concurrent Workers** | `ORCHESTRATOR_MAX_CONCURRENCY` | **2** | $1 \le C \le 3$ | The host laptop has limited CPU cores and 8 GB RAM. Embedding generation and vector search are CPU-bound. Restricting concurrent tasks to 2 prevents CPU saturation and keeps thread overhead $< 30$ MB. |
| **Max Retries per Subtask** | `ORCHESTRATOR_MAX_RETRIES` | **1** | $0 \le R \le 2$ | Prevents retry storms. If an internal service fails once due to a transient glitch, a single immediate retry is allowed; deterministic failures fail fast. |
| **Per-Subtask Timeout** | `ORCHESTRATOR_TASK_TIMEOUT` | **5.0 s** | $1.0 \le T_t \le 10.0$ s | Specialist services execute in $< 300$ ms under normal conditions. A 5.0 s timeout allows for embedding model cold-start while quickly cutting off runaway executions. |
| **Overall Workflow Timeout** | `ORCHESTRATOR_WORKFLOW_TIMEOUT` | **20.0 s** | $5.0 \le T_w \le 30.0$ s | Guarantees that interactive web users receive a synthesized response or clean partial report within 20 seconds, preventing HTTP client timeouts. |
| **Max Evidence per Subtask** | `ORCHESTRATOR_MAX_EVIDENCE_PER_TASK` | **5** | $1 \le E_t \le 10$ | Aligns with existing `top_k = 5` retrieval standard. Prevents prompt bloat and memory inflation. |
| **Max Total Evidence Items** | `ORCHESTRATOR_MAX_TOTAL_EVIDENCE` | **20** | $5 \le E_{total} \le 40$ | Caps aggregate evidence size across all workstreams to $< 100$ KB text, ensuring synthesis prompts fit comfortably within memory and token limits. |
| **Max Planning Iterations** | `ORCHESTRATOR_MAX_PLANNING_STEPS` | **1** | **Strictly 1** | Prohibits dynamic replanning loops. The DAG is constructed once during Stage 2 and executed deterministically. No iterative agent self-prompting. |
| **Max Stored Workflow States** | `ORCHESTRATOR_STATE_CACHE_SIZE` | **50** | $10 \le S \le 200$ | Limits in-memory state tracking to the last 50 completed workflows using LRU eviction, capping total state tracking memory to $< 25$ MB. |

---

## 3. Architectural Prohibitions & Anti-Loop Guards

The orchestration engine enforces nine absolute architectural prohibitions:

1. **NO Recursive Autonomous Loops:** The orchestrator shall never re-invoke itself or allow a subtask to spawn an unbounded child DAG.
2. **NO Uncontrolled Task Generation:** Tasks are created strictly by the static rules of the `TaskPlanner` based on extracted domain signals. The LLM is never given tool-creation authority.
3. **NO Unlimited Retries:** Every subtask has a hard `retry_count <= 1`. A failed retry immediately transitions the task to `FAILED`.
4. **NO Arbitrary External Browsing:** The orchestrator is completely air-gapped from live internet search. It searches only the verified local ChromaDB vector store and SQLite knowledge graph.
5. **NO Dynamic Tool Selection from Untrusted Model Output:** The coordinator dispatches tasks using an enumerated `TaskType` mapping to fixed internal classes. It never executes arbitrary shell commands, Python scripts, or unvetted external APIs.
6. **NO Hidden Background Workflows:** Workflows run only in response to explicit client requests. When a workflow finishes, all worker permits are released immediately.
7. **Deterministic Failure Containment:** If a specialist adapter raises an exception, the coordinator catches it, records the traceback in logs, marks the task `FAILED`, and continues remaining independent tasks.
8. **Thread-Safe Cancellation:** All long-running operations check a cooperative cancellation event (`threading.Event`). When triggered, child threads terminate within $\le 500$ ms.
9. **Strict Bounded Memory Consumption:** Memory allocations are bounded at every pipeline stage. Chunks, nodes, and intermediate text strings are discarded from active heap memory once the final synthesis report is assembled.

---

## 4. Circuit Breakers for Specialist Services

To prevent cascading failures across specialist services, the orchestrator implements independent, in-memory circuit breakers for each specialist capability:

```
                  +-----------------------------------+
                  |              CLOSED               |
                  |     (Normal Operations: OK)       |
                  +-----------------------------------+
                                    |
                                    | (Failures >= 3 consecutive attempts)
                                    v
                  +-----------------------------------+
                  |               OPEN                |
                  |   (Fast-Fail All New Invocations) |
                  +-----------------------------------+
                                    |
                                    | (Cooldown elapsed >= 30.0 s)
                                    v
                  +-----------------------------------+
                  |             HALF-OPEN             |
                  |     (Test Probe Invocation)       |
                  +-----------------------------------+
                       /                         \
         (Success)    /                           \ (Failure)
                     v                             v
               +-----------+                 +-----------+
               |  CLOSED   |                 |   OPEN    |
               +-----------+                 +-----------+
```

### 4.1 Circuit Breaker Parameters:
- **Failure Threshold:** 3 consecutive task failures within a 60-second window.
- **Cooldown Duration:** 30.0 seconds.
- **Action When Open:** Any task targeting an OPEN specialist service is immediately marked `FAILED` with `failure_reason = "Specialist circuit breaker OPEN; service temporarily quarantined"`. Upstream and parallel tasks targeting other specialists continue unaffected.

---

## 5. In-Memory State Registry & LRU Eviction

Because IP-SAKTI Sahayak runs as a lightweight, single-process FastAPI application without an external database server, workflow states are managed in-memory via `WorkflowStateRegistry`:

1. **Storage Structure:** A thread-safe, bounded OrderedDict mapping `workflow_id` $\rightarrow$ `WorkflowState`.
2. **Maximum Capacity:** 50 concurrent or recent workflows (`ORCHESTRATOR_STATE_CACHE_SIZE = 50`).
3. **Eviction Policy:** Least Recently Used (LRU). When the 51st workflow is created, the oldest terminal workflow (`COMPLETED`, `FAILED`, or `CANCELLED`) is evicted from memory.
4. **Memory Footprint:** Each completed workflow state consumes $\sim 200$–$450$ KB. Retaining 50 states consumes $< 25$ MB RAM, preserving system stability on 8 GB RAM machines.

---

## 6. Safety, Clarification & Ethical Guardrails

### 6.1 Distinction Between Missing Facts
The orchestrator applies deterministic categorization to missing information:
- **Type 1: Mandatory Blocking Information $\rightarrow$ `NEEDS_CLARIFICATION`**
  - Example: *Applicant nationality unknown for ABS inquiry.*
  - Action: Halts ABS subtask; emits a structured clarification prompt asking: *"Are you applying as an Indian citizen / Indian-owned entity, or as a foreign national / foreign-controlled company?"*
- **Type 2: Conditional Fact $\rightarrow$ Dual Conditional Evaluation**
  - Example: *Raw material cultivation status unknown.*
  - Action: Evaluates both: (a) If cultivated $\rightarrow$ exempt under Section 7(2); (b) If wild-harvested $\rightarrow$ prior intimation required under Section 7.
- **Type 3: Out-of-Domain Inquiries $\rightarrow$ Immediate Safe Abstention**
  - Example: *Query concerning corporate tax or maritime shipping.*
  - Action: Immediately abstains with zero specialist task execution; emits domain boundary notice.

### 6.2 Non-Negotiable Domain Protections
1. **ABS Non-Calculation Invariant:** Prohibits calculating royalty numbers (e.g., "Pay 0.5% of sales"). Recommends consulting NBA Regulation 11 tables and applying to the SBB/NBA directly.
2. **Botanical Multi-Species Preservation:** Rejects single-species assumptions when classical terms are taxonomically ambiguous (e.g., *Pashanabheda*, *Vidari*, *Brahmi*).
3. **Prior-Art Non-Adjudication:** Replaces legal novelty assertions with objective overlap metrics: *"The candidate formulation shares 3 of 3 ingredients with classical monograph API-012. Consult a registered patent agent for inventive step evaluation."*
4. **Medical & Clinical Disclaimer:** Rejects all diagnosis or prescription requests: *"IP-SAKTI Sahayak provides statutory and pharmacopoeial textual guidance. It does not provide clinical or medical treatment advice."*

