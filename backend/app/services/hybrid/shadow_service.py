"""Shadow-Mode Hybrid Graph-RAG Integration, Lifecycle & Diagnostics Service.

Phase 5 — Task 5.8 & Task 5.8.1: Shadow Execution Lifecycle, Concurrency & Isolation Audit.

Executes Hybrid Graph-RAG in SHADOW MODE ONLY alongside production vector retrieval:
- Strictly isolated: Never mutates, supplements, reorders, or influences production evidence or generated answers.
- Authoritative production path: Existing vector retrieval determines the user-facing answer.
- Observability and diagnostics: Compares vector vs hybrid retrieval candidates, overlap, provenance, and latencies.
- Bounded and non-blocking: Protected by timeouts, concurrency limits, circuit breaker, and total exception isolation.
- Strict concurrency enforcement: Permits are tied to actual worker thread execution lifecycle, guaranteeing that
  concurrency never exceeds the configured ceiling even during or after worker timeouts.
- Privacy-conscious: Raw queries are never logged by default; 64-character SHA-256 fingerprints are logged instead.
"""

from collections import deque
import concurrent.futures
from datetime import datetime, timezone
from enum import Enum
import hashlib
import logging
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from uuid import uuid4

from pydantic import BaseModel, Field

from backend.app.core.config import Settings, get_settings
from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.services.hybrid.exceptions import (
    GraphRetrievalError,
    GraphUnavailableError,
    HybridRetrievalError,
)
from backend.app.services.hybrid.hybrid_retriever import HybridRetriever
from backend.app.services.hybrid.models import (
    HybridCandidate,
    HybridRetrievalRequest,
    HybridRetrievalResponse,
    RetrievalOrigin,
    TemporalEvaluationResult,
)

logger = logging.getLogger("backend.app.services.hybrid.shadow_service")


class CircuitBreakerState(str, Enum):
    """Tri-state circuit breaker operational states."""
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


class ShadowRetrievalDiagnostics(BaseModel):
    """Structured audit and comparison record produced by shadow hybrid retrieval."""

    shadow_request_id: str = Field(default_factory=lambda: str(uuid4()), description="Unique tracking ID")
    timestamp_iso: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
        description="Execution timestamp (UTC ISO)"
    )
    query_fingerprint: str = Field(..., description="64-character SHA-256 hex digest of normalized query")
    raw_query: Optional[str] = Field(default=None, description="Raw query text (only if HYBRID_SHADOW_LOG_QUERY_TEXT=True)")
    jurisdiction_mode: str = Field(..., description="Active jurisdiction mode (INDIA, INTERNATIONAL, COMPARATIVE)")
    as_of_date: Optional[str] = Field(default=None, description="Point-in-time evaluation date if provided")
    product_category: Optional[str] = Field(default=None, description="Product category context if provided")

    # Execution status
    shadow_status: str = Field(
        ...,
        description="Status: SUCCESS, DISABLED, TIMEOUT, ERROR, CIRCUIT_OPEN, CONCURRENCY_LIMIT_EXCEEDED, or SHUTDOWN"
    )
    error_category: Optional[str] = Field(default=None, description="Error classification if failed")
    error_message: Optional[str] = Field(default=None, description="Sanitized error description")

    # Candidate counts and overlap
    vector_candidate_count: int = Field(default=0, description="Total candidates returned by production vector retriever")
    hybrid_candidate_count: int = Field(default=0, description="Total candidates returned by shadow hybrid retriever")
    shared_chunk_count: int = Field(default=0, description="Number of source chunks returned by both retrievers")
    vector_only_chunk_count: int = Field(default=0, description="Chunks returned solely by vector retrieval")
    hybrid_only_chunk_count: int = Field(default=0, description="Chunks returned solely by hybrid retrieval")
    shared_chunk_ids: List[str] = Field(default_factory=list, description="IDs of shared source chunks")
    vector_only_chunk_ids: List[str] = Field(default_factory=list, description="IDs of chunks unique to vector retrieval")
    hybrid_only_chunk_ids: List[str] = Field(default_factory=list, description="IDs of chunks unique to hybrid retrieval")

    # Ranking agreement
    top_ranked_vector_chunk_id: Optional[str] = Field(default=None, description="Top-ranked chunk ID from vector retrieval")
    top_ranked_hybrid_chunk_id: Optional[str] = Field(default=None, description="Top-ranked chunk ID from hybrid retrieval")
    top_ranked_match: bool = Field(default=False, description="Whether both retrievers selected the same #1 chunk")
    jaccard_similarity: float = Field(default=0.0, description="Jaccard similarity between candidate chunk ID sets")

    # Evidence and provenance metrics
    retrieval_origins: Dict[str, int] = Field(
        default_factory=lambda: {"VECTOR": 0, "GRAPH": 0, "BOTH": 0},
        description="Distribution of candidate origins in hybrid results"
    )
    graph_derived_candidate_count: int = Field(default=0, description="Total candidates derived from graph relationships")
    verified_graph_candidate_count: int = Field(default=0, description="Graph candidates with verified 10-point provenance")
    excluded_graph_candidate_count: int = Field(default=0, description="Graph candidates quarantined due to provenance/validation gaps")
    provenance_validation_failures: int = Field(default=0, description="Count of invalid or unverified graph candidates")
    temporal_status_distribution: Dict[str, int] = Field(
        default_factory=lambda: {"ACTIVE": 0, "INACTIVE": 0, "UNKNOWN": 0},
        description="Temporal evaluation status breakdown among hybrid candidates"
    )
    ambiguity_preserved: bool = Field(default=False, description="Whether entity linker detected and preserved entity ambiguities")
    linked_entity_count: int = Field(default=0, description="Total entities resolved by canonical linker")
    ambiguous_entity_count: int = Field(default=0, description="Total ambiguous entities retained without collapse")

    # Latencies
    vector_latency_ms: float = Field(default=0.0, description="Production vector retrieval latency in milliseconds")
    hybrid_latency_ms: float = Field(default=0.0, description="Shadow hybrid retrieval latency in milliseconds")
    shadow_execution_latency_ms: float = Field(default=0.0, description="Total shadow service execution latency in milliseconds")


class HybridShadowService:
    """Manages isolated, non-blocking execution of Hybrid Graph-RAG in shadow mode."""

    def __init__(
        self,
        retriever: Optional[HybridRetriever] = None,
        settings: Optional[Settings] = None,
    ):
        self.settings = settings or get_settings()
        self._retriever = retriever
        self._lock = threading.Lock()
        self._state_lock = threading.Lock()

        # Concurrency control
        max_concurrency = max(1, getattr(self.settings, "HYBRID_SHADOW_MAX_CONCURRENCY", 2))
        self._semaphore = threading.BoundedSemaphore(value=max_concurrency)

        # Thread pool executor for bounded execution
        self._executor = concurrent.futures.ThreadPoolExecutor(
            max_workers=max_concurrency,
            thread_name_prefix="HybridShadowWorker"
        )

        # Lifecycle & task state accounting
        self._epoch: int = 0
        self._submitted_tasks: int = 0
        self._pending_tasks: int = 0
        self._running_tasks: int = 0
        self._timed_out_running_tasks: int = 0
        self._completed_tasks: int = 0
        self._is_shutdown: bool = False

        # Circuit breaker state machine
        self._circuit_state: CircuitBreakerState = CircuitBreakerState.CLOSED
        self._consecutive_failures: int = 0
        self._circuit_open_until: float = 0.0
        self._half_open_probe_in_progress: bool = False
        self._clock: Callable[[], float] = time.time

        # In-memory diagnostics ring buffer (max 100 entries)
        self._recent_diagnostics: deque = deque(maxlen=100)

        # Aggregate counters
        self._total_requests: int = 0
        self._total_success: int = 0
        self._total_errors: int = 0
        self._total_timeouts: int = 0
        self._total_circuit_trips: int = 0

    @property
    def retriever(self) -> HybridRetriever:
        """Lazy-loaded HybridRetriever instance."""
        if self._retriever is None:
            with self._lock:
                if self._retriever is None:
                    from backend.app.api.v1.endpoints.hybrid import get_hybrid_retriever
                    self._retriever = get_hybrid_retriever()
        return self._retriever

    def set_clock(self, clock_fn: Callable[[], float]):
        """Inject controllable clock for deterministic temporal testing."""
        with self._lock:
            self._clock = clock_fn

    @staticmethod
    def compute_query_fingerprint(query: str) -> str:
        """Generate deterministic 64-char hex SHA-256 digest of normalized query text."""
        normalized = query.strip().lower().encode("utf-8")
        return hashlib.sha256(normalized).hexdigest()

    def is_enabled(self) -> bool:
        """Check whether shadow mode is actively enabled by configuration."""
        try:
            return bool(getattr(self.settings, "HYBRID_SHADOW_MODE_ENABLED", False))
        except Exception:
            return False

    def is_shutdown(self) -> bool:
        """Check whether shadow service has been shut down."""
        with self._state_lock:
            return self._is_shutdown

    def get_circuit_state(self) -> str:
        """Return current circuit breaker state string (CLOSED, OPEN, or HALF_OPEN)."""
        with self._lock:
            now = self._clock()
            if self._circuit_state == CircuitBreakerState.OPEN:
                if now >= self._circuit_open_until:
                    return CircuitBreakerState.HALF_OPEN.value
            return self._circuit_state.value

    def is_circuit_open(self) -> bool:
        """Check if circuit breaker is currently preventing general request flow."""
        with self._lock:
            now = self._clock()
            if self._circuit_state == CircuitBreakerState.OPEN:
                if now < self._circuit_open_until:
                    return True
                else:
                    # Cooldown expired: half-open probe will be evaluated in try_acquire
                    return False
            return False

    def _try_acquire_circuit_slot(self) -> Tuple[bool, Optional[str]]:
        """Atomically determine if request may proceed through circuit breaker."""
        with self._lock:
            now = self._clock()
            if self._circuit_state == CircuitBreakerState.OPEN:
                if now < self._circuit_open_until:
                    remaining = round(self._circuit_open_until - now, 2)
                    return False, f"Shadow circuit open. Cooling down ({remaining}s remaining)."
                else:
                    # Cooldown expired: transition to HALF_OPEN and permit single probe
                    self._circuit_state = CircuitBreakerState.HALF_OPEN
                    self._half_open_probe_in_progress = True
                    logger.info("Hybrid shadow circuit breaker entered HALF_OPEN (trial probe initiated).")
                    return True, None

            elif self._circuit_state == CircuitBreakerState.HALF_OPEN:
                if self._half_open_probe_in_progress:
                    return False, "Circuit half-open: recovery trial probe currently in progress."
                else:
                    self._half_open_probe_in_progress = True
                    return True, None

            return True, None  # CLOSED

    def _record_failure(self):
        """Register execution failure and transition circuit breaker state if threshold exceeded."""
        with self._lock:
            self._consecutive_failures += 1
            failures_threshold = max(1, getattr(self.settings, "HYBRID_SHADOW_CIRCUIT_BREAKER_FAILURES", 3))
            cooldown_sec = max(1.0, getattr(self.settings, "HYBRID_SHADOW_CIRCUIT_BREAKER_COOLDOWN_SECONDS", 30.0))

            if self._circuit_state == CircuitBreakerState.HALF_OPEN or self._consecutive_failures >= failures_threshold:
                self._circuit_state = CircuitBreakerState.OPEN
                self._circuit_open_until = self._clock() + cooldown_sec
                self._half_open_probe_in_progress = False
                self._total_circuit_trips += 1
                logger.warning(
                    f"Hybrid shadow circuit breaker TRIPPED to OPEN after {self._consecutive_failures} failures. "
                    f"Cooling down for {cooldown_sec}s."
                )

    def _record_success(self):
        """Reset circuit breaker failure counter and transition state to CLOSED."""
        with self._lock:
            if self._circuit_state != CircuitBreakerState.CLOSED or self._consecutive_failures > 0:
                logger.info("Hybrid shadow circuit breaker RESET to CLOSED normal operation.")
            self._circuit_state = CircuitBreakerState.CLOSED
            self._half_open_probe_in_progress = False
            self._consecutive_failures = 0

    def get_active_task_counts(self) -> Dict[str, int]:
        """Return snapshot of task lifecycle counts."""
        with self._state_lock:
            return {
                "submitted_tasks": self._submitted_tasks,
                "pending_tasks": self._pending_tasks,
                "actually_running_tasks": self._running_tasks,
                "timed_out_still_running_tasks": self._timed_out_running_tasks,
                "completed_tasks": self._completed_tasks,
            }

    def execute_shadow_comparison(
        self,
        query: str,
        jurisdiction: Optional[JurisdictionMode],
        product_category: Optional[str] = None,
        as_of_date: Optional[str] = None,
        vector_chunks: Optional[List[RetrievedChunk]] = None,
        vector_latency_ms: float = 0.0,
        top_k: int = 5,
    ) -> ShadowRetrievalDiagnostics:
        """Execute shadow hybrid retrieval, compare against vector results, and log diagnostics.

        Strict invariant: NEVER raises exceptions. Any failure is captured as an error diagnostic.
        Strict invariant: Does NOT mutate vector_chunks or any production data structures.
        Strict invariant: Concurrency ceiling is strictly respected even during and after task timeouts.
        """
        start_wall_time = time.time()
        query_fp = self.compute_query_fingerprint(query)
        v_chunks = vector_chunks or []
        jur_mode_str = jurisdiction.value if isinstance(jurisdiction, JurisdictionMode) else str(jurisdiction or "NONE")

        raw_q_text = query if getattr(self.settings, "HYBRID_SHADOW_LOG_QUERY_TEXT", False) else None

        with self._lock:
            self._total_requests += 1

        # 1. Gate: Shutdown Check
        if self.is_shutdown():
            diag = ShadowRetrievalDiagnostics(
                query_fingerprint=query_fp,
                raw_query=raw_q_text,
                jurisdiction_mode=jur_mode_str,
                as_of_date=as_of_date,
                product_category=product_category,
                shadow_status="SHUTDOWN",
                error_category="SERVICE_SHUTDOWN",
                error_message="Shadow service has been shut down.",
                vector_candidate_count=len(v_chunks),
                vector_latency_ms=vector_latency_ms,
                shadow_execution_latency_ms=round((time.time() - start_wall_time) * 1000, 2),
            )
            self._store_diagnostic(diag)
            return diag

        # 2. Gate: Disabled Check
        if not self.is_enabled():
            diag = ShadowRetrievalDiagnostics(
                query_fingerprint=query_fp,
                raw_query=raw_q_text,
                jurisdiction_mode=jur_mode_str,
                as_of_date=as_of_date,
                product_category=product_category,
                shadow_status="DISABLED",
                vector_candidate_count=len(v_chunks),
                vector_latency_ms=vector_latency_ms,
                shadow_execution_latency_ms=round((time.time() - start_wall_time) * 1000, 2),
            )
            return diag

        # 3. Gate: Missing Jurisdiction (Production abstention parity)
        if jurisdiction is None:
            diag = ShadowRetrievalDiagnostics(
                query_fingerprint=query_fp,
                raw_query=raw_q_text,
                jurisdiction_mode="NONE",
                as_of_date=as_of_date,
                product_category=product_category,
                shadow_status="SKIPPED_ABSTENTION",
                vector_candidate_count=len(v_chunks),
                vector_latency_ms=vector_latency_ms,
                error_category="UNSPECIFIED_JURISDICTION",
                error_message="Production pipeline safely abstained due to missing jurisdiction boundary.",
                shadow_execution_latency_ms=round((time.time() - start_wall_time) * 1000, 2),
            )
            self._store_diagnostic(diag)
            return diag

        # 4. Gate: Circuit Breaker Check
        can_proceed, circuit_reason = self._try_acquire_circuit_slot()
        if not can_proceed:
            with self._lock:
                self._total_errors += 1
            diag = ShadowRetrievalDiagnostics(
                query_fingerprint=query_fp,
                raw_query=raw_q_text,
                jurisdiction_mode=jur_mode_str,
                as_of_date=as_of_date,
                product_category=product_category,
                shadow_status="CIRCUIT_OPEN",
                error_category="CIRCUIT_BREAKER_ACTIVE",
                error_message=circuit_reason or "Shadow circuit open.",
                vector_candidate_count=len(v_chunks),
                vector_latency_ms=vector_latency_ms,
                shadow_execution_latency_ms=round((time.time() - start_wall_time) * 1000, 2),
            )
            self._store_diagnostic(diag)
            return diag

        # 5. Gate: Concurrency Control Check
        sem = self._semaphore
        acquired = sem.acquire(blocking=False)
        if not acquired:
            # If we reserved a probe slot in half-open, release it on concurrency rejection
            with self._lock:
                if self._circuit_state == CircuitBreakerState.HALF_OPEN:
                    self._half_open_probe_in_progress = False

            with self._lock:
                self._total_errors += 1
            max_conc = getattr(self.settings, 'HYBRID_SHADOW_MAX_CONCURRENCY', 2)
            diag = ShadowRetrievalDiagnostics(
                query_fingerprint=query_fp,
                raw_query=raw_q_text,
                jurisdiction_mode=jur_mode_str,
                as_of_date=as_of_date,
                product_category=product_category,
                shadow_status="CONCURRENCY_LIMIT_EXCEEDED",
                error_category="RESOURCE_THROTTLE",
                error_message=f"Concurrent shadow requests exceeded maximum limit of {max_conc}.",
                vector_candidate_count=len(v_chunks),
                vector_latency_ms=vector_latency_ms,
                shadow_execution_latency_ms=round((time.time() - start_wall_time) * 1000, 2),
            )
            self._store_diagnostic(diag)
            return diag

        # =========================================================================
        # Strict Concurrency & Permit Management Architecture
        # =========================================================================
        # The semaphore permit acquired above is transferred to the worker thread.
        # It is released EXACTLY ONCE on the captured semaphore instance (sem):
        # - By _worker_task in its finally block when thread execution terminates.
        # - By the caller IF submission fails or if a pending (queued) task was cancelled.
        # - Crucially: A Future timeout DOES NOT release the permit while the thread
        #   remains running in the background, guaranteeing that actual running concurrency
        #   never exceeds HYBRID_SHADOW_MAX_CONCURRENCY.
        # =========================================================================
        is_timed_out = threading.Event()
        worker_started = threading.Event()
        permit_released = False
        permit_lock = threading.Lock()

        def _release_permit_once():
            nonlocal permit_released
            with permit_lock:
                if not permit_released:
                    permit_released = True
                    try:
                        sem.release()
                    except ValueError:
                        pass

        # Ensure query satisfies min_length=3 requirement for HybridRetrievalRequest
        safe_query = query if len(query.strip()) >= 3 else query.strip().ljust(3, ".")

        try:
            req = HybridRetrievalRequest(
                query=safe_query,
                jurisdiction=jurisdiction,
                product_category=product_category,
                top_k=top_k,
                as_of_date=as_of_date,
                max_graph_depth=2,
            )
        except Exception as req_err:
            _release_permit_once()
            self._record_failure()
            with self._lock:
                self._total_errors += 1
            diag = ShadowRetrievalDiagnostics(
                query_fingerprint=query_fp,
                raw_query=raw_q_text,
                jurisdiction_mode=jur_mode_str,
                as_of_date=as_of_date,
                product_category=product_category,
                shadow_status="ERROR",
                error_category=req_err.__class__.__name__,
                error_message=f"Request construction failed: {str(req_err)[:250]}",
                vector_candidate_count=len(v_chunks),
                vector_latency_ms=vector_latency_ms,
                shadow_execution_latency_ms=round((time.time() - start_wall_time) * 1000, 2),
            )
            self._store_diagnostic(diag)
            return diag

        current_epoch = self._epoch

        def _worker_task():
            with self._state_lock:
                if self._epoch == current_epoch:
                    self._pending_tasks = max(0, self._pending_tasks - 1)
                    self._running_tasks += 1
            worker_started.set()
            try:
                return self.retriever.retrieve(req)
            except Exception as w_exc:
                logger.error(f"[WORKER_TASK_CRASH] {w_exc}", exc_info=True)
                raise
            finally:
                with self._state_lock:
                    if self._epoch == current_epoch:
                        self._running_tasks = max(0, self._running_tasks - 1)
                        if is_timed_out.is_set():
                            self._timed_out_running_tasks = max(0, self._timed_out_running_tasks - 1)
                        self._completed_tasks += 1
                _release_permit_once()

        with self._state_lock:
            if self._epoch == current_epoch:
                self._submitted_tasks += 1
                self._pending_tasks += 1

        try:
            future = self._executor.submit(_worker_task)
        except Exception as submit_exc:
            with self._state_lock:
                if self._epoch == current_epoch:
                    self._pending_tasks = max(0, self._pending_tasks - 1)
            _release_permit_once()
            self._record_failure()
            with self._lock:
                self._total_errors += 1
            diag = ShadowRetrievalDiagnostics(
                query_fingerprint=query_fp,
                raw_query=raw_q_text,
                jurisdiction_mode=jur_mode_str,
                as_of_date=as_of_date,
                product_category=product_category,
                shadow_status="ERROR",
                error_category=submit_exc.__class__.__name__,
                error_message=f"Executor submission failed: {str(submit_exc)[:250]}",
                vector_candidate_count=len(v_chunks),
                vector_latency_ms=vector_latency_ms,
                shadow_execution_latency_ms=round((time.time() - start_wall_time) * 1000, 2),
            )
            self._store_diagnostic(diag)
            return diag

        timeout_sec = max(0.1, float(getattr(self.settings, "HYBRID_SHADOW_TIMEOUT_SECONDS", 3.0)))

        try:
            hybrid_resp: HybridRetrievalResponse = future.result(timeout=timeout_sec)

            # 6. Build Comparison Metrics on success
            diag = self._build_comparison_record(
                query_fp=query_fp,
                raw_query=raw_q_text,
                jurisdiction_mode=jur_mode_str,
                as_of_date=as_of_date,
                product_category=product_category,
                vector_chunks=v_chunks,
                hybrid_resp=hybrid_resp,
                vector_latency_ms=vector_latency_ms,
                start_wall_time=start_wall_time,
            )

            self._record_success()
            with self._lock:
                self._total_success += 1

            self._store_diagnostic(diag)
            self._log_structured_event(diag)
            return diag

        except concurrent.futures.TimeoutError:
            is_timed_out.set()
            with self._state_lock:
                if self._epoch == current_epoch and not permit_released and worker_started.is_set():
                    self._timed_out_running_tasks += 1

            # Cancel if queued and not yet started
            cancelled = future.cancel()
            if cancelled:
                with self._state_lock:
                    if self._epoch == current_epoch:
                        self._pending_tasks = max(0, self._pending_tasks - 1)
                _release_permit_once()

            self._record_failure()
            with self._lock:
                self._total_timeouts += 1
                self._total_errors += 1

            tout_val = getattr(self.settings, "HYBRID_SHADOW_TIMEOUT_SECONDS", 3.0)
            diag = ShadowRetrievalDiagnostics(
                query_fingerprint=query_fp,
                raw_query=raw_q_text,
                jurisdiction_mode=jur_mode_str,
                as_of_date=as_of_date,
                product_category=product_category,
                shadow_status="TIMEOUT",
                error_category="TIMEOUT_ERROR",
                error_message=f"Hybrid shadow retrieval exceeded execution budget of {tout_val}s.",
                vector_candidate_count=len(v_chunks),
                vector_latency_ms=vector_latency_ms,
                shadow_execution_latency_ms=round((time.time() - start_wall_time) * 1000, 2),
            )
            self._store_diagnostic(diag)
            logger.warning(
                f"[SHADOW_TIMEOUT] Hybrid retrieval timed out for query_fp={query_fp[:16]} "
                f"after {tout_val}s."
            )
            return diag

        except Exception as e:
            self._record_failure()
            with self._lock:
                self._total_errors += 1

            err_cls = e.__class__.__name__
            err_msg = str(e)[:250]
            diag = ShadowRetrievalDiagnostics(
                query_fingerprint=query_fp,
                raw_query=raw_q_text,
                jurisdiction_mode=jur_mode_str,
                as_of_date=as_of_date,
                product_category=product_category,
                shadow_status="ERROR",
                error_category=err_cls,
                error_message=err_msg,
                vector_candidate_count=len(v_chunks),
                vector_latency_ms=vector_latency_ms,
                shadow_execution_latency_ms=round((time.time() - start_wall_time) * 1000, 2),
            )
            self._store_diagnostic(diag)
            logger.error(
                f"[SHADOW_ERROR] Hybrid retrieval failed for query_fp={query_fp[:16]}: {err_cls}: {err_msg}"
            )
            return diag

    def _build_comparison_record(
        self,
        query_fp: str,
        raw_query: Optional[str],
        jurisdiction_mode: str,
        as_of_date: Optional[str],
        product_category: Optional[str],
        vector_chunks: List[RetrievedChunk],
        hybrid_resp: HybridRetrievalResponse,
        vector_latency_ms: float,
        start_wall_time: float,
    ) -> ShadowRetrievalDiagnostics:
        """Compute set overlaps, ranking alignments, and evidence metrics."""
        v_ids: List[str] = []
        for c in vector_chunks:
            cid = getattr(c, "id", None) or getattr(c, "chunk_id", None)
            if cid:
                v_ids.append(str(cid))

        h_ids: List[str] = [str(c.chunk_id) for c in hybrid_resp.candidates if c.chunk_id]

        v_set = set(v_ids)
        h_set = set(h_ids)

        shared = sorted(list(v_set & h_set))
        v_only = sorted(list(v_set - h_set))
        h_only = sorted(list(h_set - v_set))

        union_len = len(v_set | h_set)
        jaccard = round(len(shared) / union_len, 4) if union_len > 0 else 0.0

        top_v = v_ids[0] if v_ids else None
        top_h = h_ids[0] if h_ids else None
        top_match = bool(top_v and top_h and top_v == top_h)

        origin_counts = {"VECTOR": 0, "GRAPH": 0, "BOTH": 0}
        temporal_counts = {"ACTIVE": 0, "INACTIVE": 0, "UNKNOWN": 0}
        graph_derived_count = 0

        for cand in hybrid_resp.candidates:
            orig = cand.retrieval_origin.value if hasattr(cand.retrieval_origin, "value") else str(cand.retrieval_origin)
            if orig in origin_counts:
                origin_counts[orig] += 1
            if orig in ("GRAPH", "BOTH"):
                graph_derived_count += 1

            t_status = cand.temporal_status
            if t_status:
                s_val = t_status.value if hasattr(t_status, "value") else str(t_status)
                if s_val in temporal_counts:
                    temporal_counts[s_val] += 1

        linking = hybrid_resp.entity_linking
        linked_cnt = len(linking.linked_entities) if linking else 0
        ambig_cnt = len(linking.ambiguous_entities) if linking else 0
        ambig_preserved = ambig_cnt > 0

        exc_count = len(hybrid_resp.excluded_graph_candidates) if hybrid_resp.excluded_graph_candidates else 0
        verified_graph_count = graph_derived_count

        total_shadow_latency = round((time.time() - start_wall_time) * 1000, 2)

        return ShadowRetrievalDiagnostics(
            query_fingerprint=query_fp,
            raw_query=raw_query,
            jurisdiction_mode=jurisdiction_mode,
            as_of_date=as_of_date,
            product_category=product_category,
            shadow_status="SUCCESS",
            vector_candidate_count=len(v_ids),
            hybrid_candidate_count=len(h_ids),
            shared_chunk_count=len(shared),
            vector_only_chunk_count=len(v_only),
            hybrid_only_chunk_count=len(h_only),
            shared_chunk_ids=shared,
            vector_only_chunk_ids=v_only,
            hybrid_only_chunk_ids=h_only,
            top_ranked_vector_chunk_id=top_v,
            top_ranked_hybrid_chunk_id=top_h,
            top_ranked_match=top_match,
            jaccard_similarity=jaccard,
            retrieval_origins=origin_counts,
            graph_derived_candidate_count=graph_derived_count,
            verified_graph_candidate_count=verified_graph_count,
            excluded_graph_candidate_count=exc_count,
            provenance_validation_failures=exc_count,
            temporal_status_distribution=temporal_counts,
            ambiguity_preserved=ambig_preserved,
            linked_entity_count=linked_cnt,
            ambiguous_entity_count=ambig_cnt,
            vector_latency_ms=round(vector_latency_ms, 2),
            hybrid_latency_ms=round(hybrid_resp.latency_ms, 2),
            shadow_execution_latency_ms=total_shadow_latency,
        )

    def _store_diagnostic(self, diag: ShadowRetrievalDiagnostics):
        """Store diagnostic in ring buffer."""
        with self._lock:
            self._recent_diagnostics.append(diag)

    def _log_structured_event(self, diag: ShadowRetrievalDiagnostics):
        """Emit structured JSON-style log event."""
        logger.info(
            f"[SHADOW_HYBRID_RAG] status={diag.shadow_status} req_id={diag.shadow_request_id[:8]} "
            f"query_fp={diag.query_fingerprint[:12]} jur={diag.jurisdiction_mode} "
            f"vec_cnt={diag.vector_candidate_count} hyb_cnt={diag.hybrid_candidate_count} "
            f"shared={diag.shared_chunk_count} top_match={diag.top_ranked_match} "
            f"graph_cands={diag.graph_derived_candidate_count} excluded={diag.excluded_graph_candidate_count} "
            f"v_lat={diag.vector_latency_ms}ms h_lat={diag.hybrid_latency_ms}ms "
            f"shadow_lat={diag.shadow_execution_latency_ms}ms"
        )

    def schedule_or_execute(
        self,
        query: str,
        jurisdiction: Optional[JurisdictionMode],
        product_category: Optional[str] = None,
        as_of_date: Optional[str] = None,
        vector_chunks: Optional[List[RetrievedChunk]] = None,
        vector_latency_ms: float = 0.0,
        top_k: int = 5,
        background_tasks: Any = None,
    ) -> Optional[ShadowRetrievalDiagnostics]:
        """Dispatch shadow execution either asynchronously via BackgroundTasks or synchronously."""
        if not self.is_enabled() or self.is_shutdown():
            return None

        # Immutable copy of chunks to guarantee production evidence cannot be mutated
        v_chunks_copy = list(vector_chunks) if vector_chunks else []

        if getattr(self.settings, "HYBRID_SHADOW_SYNC_EXECUTION", False) or background_tasks is None:
            return self.execute_shadow_comparison(
                query=query,
                jurisdiction=jurisdiction,
                product_category=product_category,
                as_of_date=as_of_date,
                vector_chunks=v_chunks_copy,
                vector_latency_ms=vector_latency_ms,
                top_k=top_k,
            )

        if hasattr(background_tasks, "add_task"):
            background_tasks.add_task(
                self.execute_shadow_comparison,
                query=query,
                jurisdiction=jurisdiction,
                product_category=product_category,
                as_of_date=as_of_date,
                vector_chunks=v_chunks_copy,
                vector_latency_ms=vector_latency_ms,
                top_k=top_k,
            )
            return None

        return self.execute_shadow_comparison(
            query=query,
            jurisdiction=jurisdiction,
            product_category=product_category,
            as_of_date=as_of_date,
            vector_chunks=v_chunks_copy,
            vector_latency_ms=vector_latency_ms,
            top_k=top_k,
        )

    def shutdown(self, wait: bool = False, cancel_futures: bool = True, timeout: Optional[float] = None):
        """Gracefully shut down the shadow service.

        In accordance with Python threading semantics, already-running threads cannot be forcibly
        killed. Setting wait=False and cancel_futures=True ensures pending tasks are cancelled
        immediately, new tasks are rejected, and shutdown returns promptly without hanging.
        """
        with self._state_lock:
            self._is_shutdown = True

        try:
            self._executor.shutdown(wait=wait, cancel_futures=cancel_futures)
        except Exception as e:
            logger.warning(f"Exception during shadow executor shutdown: {e}")

    def get_recent_diagnostics(self, limit: int = 50) -> List[ShadowRetrievalDiagnostics]:
        """Retrieve recent diagnostics records from ring buffer."""
        with self._lock:
            items = list(self._recent_diagnostics)
        return items[-limit:]

    def get_summary_metrics(self) -> Dict[str, Any]:
        """Compute aggregate performance and diagnostic metrics."""
        with self._lock:
            total_req = self._total_requests
            total_suc = self._total_success
            total_err = self._total_errors
            total_tout = self._total_timeouts
            total_trips = self._total_circuit_trips
            recent = list(self._recent_diagnostics)

        task_counts = self.get_active_task_counts()

        if not recent:
            return {
                "total_requests": total_req,
                "total_success": total_suc,
                "total_errors": total_err,
                "total_timeouts": total_tout,
                "total_circuit_trips": total_trips,
                "circuit_state": self.get_circuit_state(),
                "task_counts": task_counts,
                "recent_count": 0,
                "avg_jaccard_similarity": 0.0,
                "avg_hybrid_latency_ms": 0.0,
                "top_ranked_match_rate_pct": 0.0,
            }

        successful = [d for d in recent if d.shadow_status == "SUCCESS"]
        avg_jaccard = (
            round(sum(d.jaccard_similarity for d in successful) / len(successful), 4)
            if successful else 0.0
        )
        avg_hyb_lat = (
            round(sum(d.hybrid_latency_ms for d in successful) / len(successful), 2)
            if successful else 0.0
        )
        top_matches = sum(1 for d in successful if d.top_ranked_match)
        top_match_pct = (
            round((top_matches / len(successful)) * 100, 2)
            if successful else 0.0
        )

        return {
            "total_requests": total_req,
            "total_success": total_suc,
            "total_errors": total_err,
            "total_timeouts": total_tout,
            "total_circuit_trips": total_trips,
            "circuit_state": self.get_circuit_state(),
            "task_counts": task_counts,
            "recent_count": len(recent),
            "recent_success_count": len(successful),
            "avg_jaccard_similarity": avg_jaccard,
            "avg_hybrid_latency_ms": avg_hyb_lat,
            "top_ranked_match_rate_pct": top_match_pct,
        }

    def reset_metrics(self):
        """Clear metrics and ring buffer, and reset semaphore (for test isolation)."""
        with self._lock:
            self._circuit_state = CircuitBreakerState.CLOSED
            self._consecutive_failures = 0
            self._circuit_open_until = 0.0
            self._half_open_probe_in_progress = False
            self._recent_diagnostics.clear()
            self._total_requests = 0
            self._total_success = 0
            self._total_errors = 0
            self._total_timeouts = 0
            self._total_circuit_trips = 0
            self._clock = time.time

        with self._state_lock:
            self._epoch += 1
            self._submitted_tasks = 0
            self._pending_tasks = 0
            self._running_tasks = 0
            self._timed_out_running_tasks = 0
            self._completed_tasks = 0
            self._is_shutdown = False

        max_concurrency = max(1, getattr(self.settings, "HYBRID_SHADOW_MAX_CONCURRENCY", 2))
        self._semaphore = threading.BoundedSemaphore(value=max_concurrency)

        # Allocate fresh executor to prevent thread pollution across test lifecycles
        old_executor = getattr(self, "_executor", None)
        self._executor = concurrent.futures.ThreadPoolExecutor(
            max_workers=max_concurrency,
            thread_name_prefix="HybridShadowWorker"
        )
        if old_executor is not None:
            try:
                old_executor.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass


# Shared service singleton
_shadow_service_instance: Optional[HybridShadowService] = None
_instance_lock = threading.Lock()


def get_hybrid_shadow_service() -> HybridShadowService:
    """Dependency provider for HybridShadowService singleton."""
    global _shadow_service_instance
    if _shadow_service_instance is None:
        with _instance_lock:
            if _shadow_service_instance is None:
                _shadow_service_instance = HybridShadowService()
    return _shadow_service_instance
