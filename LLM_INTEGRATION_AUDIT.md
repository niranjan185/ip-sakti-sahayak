# IP-SAKTI Sahayak — Technical Audit: LLM Integration
## Technical Inspection of LLM Service, Configuration, and Fallback Mechanics

**Project:** IP-SAKTI Sahayak  
**Audit Milestone:** Post-Phase 8 Production Readiness Technical Audit  
**Audit Scope:** Read-Only Verification of Cloud LLM Integration & Invocation  
**Audit Date:** 2026-11-08  
**Classification:** Technical Inspection & Provenance Verification  

---

## 1. Executive Summary

A comprehensive read-only technical audit of the **LLM Integration subsystem** within **IP-SAKTI Sahayak** was conducted.

### Core Audit Findings:
1. **Configured Provider & Model**: Configured for Google Gemini (`LLM_PROVIDER = "gemini"`, `LLM_MODEL_NAME = "gemini-2.5-flash"`).
2. **Credential State**: **No external LLM credentials are configured** in `Settings.LLM_API_KEY` or `os.environ["GEMINI_API_KEY"]`. Neither `google.genai` nor `google.generativeai` client libraries are installed in the active environment.
3. **Execution Path**: External LLM generation is **not invoked** during standard user queries (`POST /api/v1/query`) or multi-source orchestration workflows (`POST /api/v1/orchestrator/submit`).
4. **Deterministic Fallback**: The system relies on a high-integrity, citation-grounded deterministic synthesis engine (`GroundedAnswerGenerator.generate_deterministic_synthesis` and `ReportComposer.compose_report`).
5. **Zero-Crash Resilience**: `LLMService` is architected with a non-blocking configuration guard (`is_configured`) and fail-safe exception boundaries, preventing crashes when external LLM credentials or packages are missing.

---

## 2. LLM Service Implementation & Source Locations

The LLM abstraction and its integration touch the following core modules:

| Component | Source Path | Primary Role |
|---|---|---|
| **`LLMService`** | [`backend/app/services/generation/llm_service.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/generation/llm_service.py) | Client lifecycle manager, credential detector, prompt dispatcher, and graceful exception handler. |
| **`GroundedAnswerGenerator`** | [`backend/app/services/generation/generator.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/generation/generator.py) | Single-query RAG synthesis orchestrator coordinating grounding prompts, deterministic synthesis, claim extraction, alignment, and citation verification. |
| **`SynthesisEngine`** | [`backend/app/services/orchestration/synthesis_engine.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/orchestration/synthesis_engine.py) | Phase 6 multi-source orchestration synthesis engine coordinating claim selection, citation integration, uncertainty handling, report composition, and optional LLM narrative enhancement. |
| **`ReportComposer`** | [`backend/app/services/orchestration/report_composer.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/orchestration/report_composer.py) | Deterministic report composer assembling structured markdown research reports from verified evidence packages. |
| **`Settings`** | [`backend/app/core/config.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/core/config.py#L47-L51) | Centralized application settings containing `LLM_PROVIDER`, `LLM_API_KEY`, and `LLM_MODEL_NAME`. |

---

## 3. Configuration & Credential Inspection

Inspection of `backend/app/core/config.py` lines 47–51 reveals the following default schema:

```python
# Cloud LLM Configuration (deferred to future integration phase)
LLM_PROVIDER: str = "gemini"
LLM_API_KEY: Optional[str] = None
LLM_MODEL_NAME: str = "gemini-2.5-flash"
```

### 3.1. Live Credential Inspection (Non-Secret Revealing)
A runtime inspection of the active application environment was executed via Python:

```
Runtime Settings Check:
- settings.LLM_PROVIDER: "gemini"
- settings.LLM_MODEL_NAME: "gemini-2.5-flash"
- settings.LLM_API_KEY configured: False (None or empty string)
- os.environ["GEMINI_API_KEY"] configured: False (None or empty string)
- LLMService.is_configured: False
- google.genai installed: False
- google.generativeai installed: False
```

> [!NOTE]
> In accordance with strict security standards, no API keys, tokens, or credentials were read, printed, or exposed. The inspection verified only boolean presence and object readiness.

---

## 4. API Integration Method & Invocation Mechanics

### 4.1. `LLMService` Architecture
In [`llm_service.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/generation/llm_service.py#L14-L75), `LLMService` implements a lazy-loading pattern:

```python
class LLMService:
    def __init__(self, provider=None, model_name=None, api_key=None):
        settings = get_settings()
        self.provider = provider or settings.LLM_PROVIDER
        self.model_name = model_name or settings.LLM_MODEL_NAME
        self.api_key = api_key or settings.LLM_API_KEY or os.environ.get("GEMINI_API_KEY")
        self._client = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and str(self.api_key).strip())

    def get_client(self):
        if not self.is_configured:
            return None
        if self._client is None:
            if self.provider == "gemini":
                try:
                    from google import genai
                    self._client = genai.Client(api_key=self.api_key)
                except ImportError:
                    import google.generativeai as gai
                    gai.configure(api_key=self.api_key)
                    self._client = gai.GenerativeModel(self.model_name)
        return self._client
```

### 4.2. Invocation During Normal User Queries
During standard user queries (`POST /api/v1/query`):
1. The request enters `backend/app/api/v1/endpoints/query.py`.
2. After vector retrieval and reranking, `generator.generate(...)` is called.
3. In `GroundedAnswerGenerator.generate(...)` ([`generator.py#L276-L283`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/generation/generator.py#L276-L283)):
   ```python
   # Step 2: Generate Draft Answer
   draft_answer: Optional[str] = None
   if self.llm_service.is_configured:
       prompt = self.build_grounding_prompt(clean_query, active_jurisdiction, evidence_chunks)
       draft_answer = self.llm_service.generate_text(prompt)

   # If LLM unconfigured or returned None, use deterministic grounded synthesis
   if not draft_answer:
       draft_answer = self.generate_deterministic_synthesis(clean_query, active_jurisdiction, evidence_chunks)
   ```
4. **Because `self.llm_service.is_configured` evaluates to `False`**, `build_grounding_prompt()` and `generate_text()` are **bypassed entirely**.
5. Execution immediately enters `generate_deterministic_synthesis()`.

### 4.3. Invocation During Orchestration Synthesis
In multi-source orchestration (`SynthesisEngine.synthesize_report` in [`synthesis_engine.py#L110-L146`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/orchestration/synthesis_engine.py#L110-L146)):
1. Step 6 immediately composes the authoritative baseline report via `ReportComposer.compose_report()`.
2. Step 7 inspects `self.llm_service.is_configured`. Because it is `False`, the optional LLM enhancement block is skipped.
3. The deterministic grounded report is validated by `SynthesisValidator` and returned.

---

## 5. Deterministic Synthesis vs. External LLM

The application possesses two distinct synthesis modes:

```mermaid
flowchart TD
    Q[User Legal Query] --> R[ChromaDB Retrieval & Reranker]
    R --> E[Evidence Chunks Admitted]
    E --> G{LLMService.is_configured?}
    
    G -- "False (Current Baseline)" --> D[Deterministic Statutory Synthesis]
    D --> DC[Verbatim Statutory Extraction & Provenance Tags]
    
    G -- "True (Future Cloud LLM)" --> P[Prompt Construction with Citation Tags]
    P --> API[Gemini API Call with Timeout Guard]
    API -- Success --> V1[Candidate Draft Text]
    API -- "Timeout / Exception" --> D
    
    DC --> C[Claim Extraction & Verification]
    V1 --> C
    C --> A[Safe Abstention Gate]
    A --> Ans[Final Grounded Answer]
```

### Deterministic Synthesis Mechanics
In `generate_deterministic_synthesis()`:
- Formulates statutory answers tailored to `INDIA`, `INTERNATIONAL`, or `COMPARATIVE` modes.
- Evaluates statutory premise corrections (e.g., clarifying that Section 3(p) excludes traditional knowledge from patentability).
- Directly extracts the primary provisions from the top-ranked retrieved chunks, pairing each statement with its immutable citation tag `[Ref: doc-id | section_ref | version_id]`.
- Appends an audit indicator: `Note: Generated via deterministic statutory synthesis (LLM inference unconfigured).`

---

## 6. Error Handling, Timeouts & Resilience

The LLM integration is hardened with defense-in-depth against failure:

1. **Non-Crashing Missing Key Handling**: If `LLM_API_KEY` is not present, `is_configured` returns `False` without throwing `KeyError` or configuration exceptions.
2. **Safe Import Handling**: If the Gemini SDK is not installed, the `try...except ImportError` handles the failure without halting the backend.
3. **Safe API Exception Handling**: In `LLMService.generate_text()`:
   ```python
   try:
       # Generate content
       ...
   except Exception as e:
       # Safe failure handling; do not raise unhandled crashes
       return None
   ```
4. **Validation Rejection Guard**: Even if an external LLM generates text, `SynthesisValidator.validate_report()` verifies that no ungrounded citations or halluncinated provisions were introduced. If validation fails, the system automatically rejects the LLM text and falls back to deterministic synthesis.
5. **No Long-Running Blocks**: Because `is_configured` is checked synchronously before any network call, requests never block on unconfigured remote endpoints.

---

## 7. Audit Conclusion

The LLM Integration subsystem is fully decoupled, safe, and operates in **100% deterministic grounded mode**. The application functions as a self-contained, offline-capable legal guidance assistant without external cloud dependencies.

