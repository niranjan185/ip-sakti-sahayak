# IP-SAKTI Sahayak — Model Pre-Warming Architecture & Benchmarks
## Phase 8.4: Lifespan Model Pre-Warming, Health Probes & Graceful Shutdown

**Project:** IP-SAKTI Sahayak  
**Milestone:** Phase 8.4  
**Architectural Authority:** ADR-015  

---

## 1. Executive Summary

Phase 8.0 identified a significant latency bottleneck in the IP-SAKTI Sahayak backend: cold model initialization for the primary dense embedding model (`intfloat/multilingual-e5-small`) incurred a **17.0 to 21.4 second delay** upon receiving the first user query. During this cold initialization window, concurrent requests would queue or time out, and health probes could falsely report healthy status while the retrieval pipeline was incapable of serving traffic.

Phase 8.4 introduces controlled, deterministic lifespan model pre-warming executed during application startup before the web server begins accepting incoming traffic. This pre-warming routine loads the SentenceTransformer model from local disk cache, executes a forward inference pass under `torch.inference_mode()`, validates vector dimensional integrity (384-d finite float vectors), and guarantees that user-facing queries experience sub-35 millisecond embedding latencies immediately upon service availability.

---

## 2. Model Architecture & Local Cache Isolation

| Attribute | Specification |
|---|---|
| **Model Name** | `intfloat/multilingual-e5-small` |
| **Framework** | PyTorch CPU Inference (`torch.inference_mode()`, multi-threaded BLAS) |
| **Embedding Dimension** | 384 dimensions (`float32`) |
| **Normalization** | L2-normalized unit vectors |
| **Passage Prefix** | `passage: ` (conforming to E5 model training protocol) |
| **Query Prefix** | `query: ` (conforming to E5 query embedding protocol) |
| **Cache Location** | Local Hugging Face cache directory (`~/.cache/huggingface/hub/`) |
| **Network Boundary** | Strict offline local loading (`local_files_only=True` fallback) |
| **Process Singleton** | `_SHARED_MODELS` thread-safe registry in `backend.app.services.retrieval.embeddings` |

---

## 3. Pre-Warming Methodology

Pre-warming is orchestrated as Stage 8 & 9 of the application lifespan startup sequence (`run_startup_sequence` in `backend.app.core.lifecycle`):

1. **Singleton Retrieval**: Calls `EmbeddingService(model_name="intfloat/multilingual-e5-small")` which accesses or populates `_SHARED_MODELS`. This ensures no secondary duplicate model instances are allocated.
2. **Deterministic Passage Forward Pass**:
   A canonical Ayurvedic legal domain sentence is passed to `model.encode()`:
   ```python
   MODEL_PREWARM_TEXT = "passage: Ayurvedic intellectual property and regulatory guidance"
   ```
3. **Inference Context**:
   The computation is wrapped in `torch.inference_mode()`, preventing autograd graph construction and disabling gradient tracking to conserve host RAM.
4. **Vector Validation Invariants**:
   - **Dimension check**: `len(vector) == 384`.
   - **Finiteness check**: `np.all(np.isfinite(vector))`.
   - **Non-empty array**: `isinstance(vector, np.ndarray)` and `vector.shape == (384,)`.
5. **Memory and Latency Telemetry**:
   RSS memory before and after pre-warming is measured via `psutil.Process()`. Start and end timestamps are recorded with nanosecond resolution (`time.perf_counter()`).

---

## 4. Empirical Benchmark Results

Empirical benchmarks executed on the reference host environment (Windows 11, Intel Core CPU, 8 GB RAM):

| Metric | Cold Startup (Phase 8.0 Baseline) | Pre-Warmed Startup (Phase 8.4) | Improvement / Delta |
|---|---|---|---|
| **Model Disk Loading Time** | 17,200 ms – 21,400 ms | 24,509.7 ms | One-time startup cost |
| **Warm-Up Forward Pass** | N/A (Deferred to first query) | 129.1 ms | Under 250 ms target |
| **First Real User Query Latency** | 21,400 ms (Blocked) | **30.11 ms** | **~710x speedup** |
| **Subsequent Query 1 Latency** | 35.2 ms | 31.66 ms | Consistently sub-35 ms |
| **Subsequent Query 2 Latency** | 32.1 ms | 25.44 ms | Stable CPU inference |
| **Process RSS (Pre-Warm)** | 84.1 MB | 84.1 MB | Baseline FastAPI footprint |
| **Process RSS (Post-Warm)** | 1,180.0 MB (unpredictable spike) | **1,194.4 MB** | **+1,058.8 MB** delta |
| **RAM Budget Margin** | Marginal (Spike caused timeouts) | Safe (< 1.8 GB budget) | Fully contained |

---

## 5. Configuration & Safeguards

The pre-warming subsystem is governed by declarative settings in `backend.app.core.config`:

```python
# Lifespan & Model Pre-warming
MODEL_PREWARM_ENABLED: bool = True
MODEL_PREWARM_TIMEOUT_SECONDS: float = 30.0
MODEL_PREWARM_TEXT: str = "passage: Ayurvedic intellectual property and regulatory guidance"
```

### 5.1. Error Handling & Readiness Gate
If pre-warming fails (e.g. disk corruption, missing weight files, invalid vector dimensionality):
- An error is logged at `ERROR` level: `Failed to pre-warm embedding model: <exception>`.
- The `ApplicationStateManager` records the failure and sets `is_ready = False`.
- `GET /health/ready` returns **HTTP 503 Service Unavailable** with `{"status": "unready", "components": {"embedding_model": "failed"}}`.
- The application will **never** accept user traffic into a degraded retrieval state.

### 5.2. Controlled Bypass Policy
If `MODEL_PREWARM_ENABLED = False`:
- The startup sequence skips the forward inference pass and logs an audit notice:
  `Model pre-warming is disabled via MODEL_PREWARM_ENABLED=False. First query will incur cold initialization latency.`
- The readiness probe marks `embedding_model: "ready (prewarm disabled)"` and allows the application to serve traffic (supporting lightweight container environments or unit testing).

