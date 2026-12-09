"""Production Hybrid Graph-RAG Integration and Canary Rollout Service.

Phase 5 — Task 5.9: Canary-Based Production Hybrid Graph-RAG Integration.

Implements controlled, observable, and reversible participation of Hybrid Graph-RAG
in production evidence construction and answer generation.

Core Non-Negotiable Invariants:
1. Production hybrid retrieval is STRICTLY DISABLED by default.
2. Canary routing is STRICTLY DISABLED by default with 0% traffic.
3. Deterministic pseudonymous cohort selection (SHA-256 bucketing).
4. Strict 10-point evidence admission gating for all graph candidates.
5. Immediate, transparent vector-only fallback on any failure or timeout (Fail-Open).
6. Absolute kill switch: Disabling HYBRID_PRODUCTION_ENABLED instantly forces 100% vector-only.
7. Complete citation verification and grounded answer generation remain authoritative.
8. Zero database or ChromaDB mutations.
"""

from collections import deque
import concurrent.futures
import copy
from datetime import date
from enum import Enum
import hashlib
import hmac
import json
import logging
from pathlib import Path
import re
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from pydantic import BaseModel, Field

from backend.app.core.config import Settings, get_settings
from backend.app.core.constants import (
    DocumentType,
    Jurisdiction,
    JurisdictionMode,
    LegalStatus,
)
from backend.app.schemas.legal_document import LegalChunk, LegalDocumentChunkMetadata
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.services.graph.models import TemporalEvaluationResult
from backend.app.services.hybrid.hybrid_retriever import HybridRetriever
from backend.app.services.hybrid.models import (
    HybridCandidate,
    HybridRetrievalRequest,
    HybridRetrievalResponse,
    RetrievalOrigin,
)
from backend.app.services.hybrid.shadow_service import CircuitBreakerState

logger = logging.getLogger(__name__)


# =============================================================================
# 1. CANARY ROUTING & DIAGNOSTIC MODELS
# =============================================================================

class CanaryRoutingDecision(BaseModel):
    """Deterministic routing decision for incoming request."""
    is_canary_eligible: bool = Field(..., description="Whether request is permitted to use hybrid retrieval")
    retrieval_mode: str = Field(..., description="VECTOR_ONLY or HYBRID_CANARY")
    cohort_bucket: Optional[int] = Field(default=None, description="Deterministic bucket [0, 99] if request_id supplied")
    routing_reason: str = Field(..., description="Reason for routing decision")
    request_id: Optional[str] = Field(default=None, description="Pseudonymous request identifier")


class ProductionHybridDiagnostics(BaseModel):
    """Structured telemetry record for production hybrid / canary retrieval executions."""
    request_id: Optional[str] = Field(default=None, description="Pseudonymous client request ID")
    query_fingerprint: str = Field(..., description="Deterministic SHA-256 digest of normalized query")
    raw_query: Optional[str] = Field(default=None, description="Raw query text, logged only if explicitly configured")
    jurisdiction_mode: str = Field(..., description="Jurisdiction scope (INDIA, INTERNATIONAL, or COMPARATIVE)")
    retrieval_mode: str = Field(..., description="VECTOR_ONLY, HYBRID_CANARY, or VECTOR_ONLY_FALLBACK")
    canary_cohort: Optional[int] = Field(default=None, description="Cohort bucket (0-99)")
    canary_percentage: int = Field(default=0, description="Active canary percentage setting")

    # Candidate and evidence counts
    vector_candidate_count: int = Field(default=0, description="Baseline vector candidates")
    graph_candidate_count: int = Field(default=0, description="Graph candidates discovered")
    verified_graph_candidate_count: int = Field(default=0, description="Graph candidates passing 10-point admission")
    excluded_graph_candidate_count: int = Field(default=0, description="Graph candidates excluded by admission gate")
    final_admitted_evidence_count: int = Field(default=0, description="Total evidence chunks admitted to generator")
    citations_generated_count: int = Field(default=0, description="Count of citations in final response")

    # Observability & Fallback
    fallback_reason: Optional[str] = Field(default=None, description="Reason for falling back to vector-only")
    error_category: Optional[str] = Field(default=None, description="Exception class or failure category")
    error_message: Optional[str] = Field(default=None, description="Detailed diagnostic error message")
    circuit_state: str = Field(default="CLOSED", description="Circuit breaker state at dispatch")

    # Latencies
    vector_latency_ms: float = Field(default=0.0, description="Vector retrieval duration")
    hybrid_latency_ms: float = Field(default=0.0, description="Hybrid retrieval duration")
    total_latency_ms: float = Field(default=0.0, description="Total production integration duration")
    timestamp: float = Field(default_factory=time.time, description="Epoch timestamp")


# =============================================================================
# 2. DETERMINISTIC CANARY ROUTER
# =============================================================================

class CanaryRouter:
    """Evaluates deterministic canary cohort eligibility with strict precedence and safety-first defaults."""

    @staticmethod
    def evaluate(
        request_id: Optional[str],
        settings: Settings,
        auth_token: Optional[str] = None,
        is_internal_authorized: Optional[bool] = None,
    ) -> CanaryRoutingDecision:
        """Evaluate canary eligibility with clear hierarchical precedence:
        
        Precedence:
        1. Global production hybrid disabled (HYBRID_PRODUCTION_ENABLED=False) -> VECTOR_ONLY.
        2. Canary disabled (HYBRID_CANARY_ENABLED=False) -> VECTOR_ONLY.
        3. Missing or empty identifier -> VECTOR_ONLY (Explicit safe policy for unlabelled traffic).
        4. Internal authorized prefix match (verified with auth token) -> HYBRID_CANARY.
        5. Canary percentage is 0% -> VECTOR_ONLY.
        6. Deterministic Salted SHA-256 hash bucket < HYBRID_CANARY_PERCENTAGE -> HYBRID_CANARY.
        7. Deterministic Salted SHA-256 hash bucket >= HYBRID_CANARY_PERCENTAGE -> VECTOR_ONLY.
        """
        # 1. Kill Switch / Global Production Enablement
        if not getattr(settings, "HYBRID_PRODUCTION_ENABLED", False):
            return CanaryRoutingDecision(
                is_canary_eligible=False,
                retrieval_mode="VECTOR_ONLY",
                cohort_bucket=None,
                routing_reason="PRODUCTION_HYBRID_DISABLED",
                request_id=request_id,
            )

        # 2. Canary Gate Enablement
        if not getattr(settings, "HYBRID_CANARY_ENABLED", False):
            return CanaryRoutingDecision(
                is_canary_eligible=False,
                retrieval_mode="VECTOR_ONLY",
                cohort_bucket=None,
                routing_reason="CANARY_DISABLED",
                request_id=request_id,
            )

        # 3. Missing Identifier Safe Policy
        if not request_id or not str(request_id).strip():
            return CanaryRoutingDecision(
                is_canary_eligible=False,
                retrieval_mode="VECTOR_ONLY",
                cohort_bucket=None,
                routing_reason="MISSING_CANARY_IDENTIFIER",
                request_id=None,
            )

        clean_id = str(request_id).strip()

        # 4. Internal Authorized Canary Prefixes (Stage 1)
        internal_prefixes = getattr(
            settings,
            "HYBRID_CANARY_INTERNAL_PREFIXES",
            None,
        ) or ["internal-", "test-canary-", "authorized-"]
        if any(clean_id.startswith(p) for p in internal_prefixes):
            # Check internal authorization with constant-time comparison
            configured_token = getattr(settings, "HYBRID_CANARY_AUTH_TOKEN", None)
            has_auth = False
            if configured_token and auth_token:
                has_auth = hmac.compare_digest(str(auth_token), str(configured_token))
            elif is_internal_authorized is True:
                has_auth = True

            if has_auth:
                return CanaryRoutingDecision(
                    is_canary_eligible=True,
                    retrieval_mode="HYBRID_CANARY",
                    cohort_bucket=0,
                    routing_reason="INTERNAL_CANARY_AUTHORIZED",
                    request_id=clean_id,
                )
            else:
                logger.warning(
                    f"[UNAUTHORIZED_CANARY_ATTEMPT] Internal prefix claimed without authorization: {clean_id[:16]}"
                )
                return CanaryRoutingDecision(
                    is_canary_eligible=False,
                    retrieval_mode="VECTOR_ONLY",
                    cohort_bucket=None,
                    routing_reason="UNAUTHORIZED_INTERNAL_CANARY_ATTEMPT",
                    request_id=clean_id,
                )

        # 5. Percentage Boundary Check
        canary_pct = getattr(settings, "HYBRID_CANARY_PERCENTAGE", 0)
        try:
            canary_pct = max(0, min(100, int(canary_pct)))
        except (ValueError, TypeError):
            canary_pct = 0

        if canary_pct <= 0:
            return CanaryRoutingDecision(
                is_canary_eligible=False,
                retrieval_mode="VECTOR_ONLY",
                cohort_bucket=None,
                routing_reason="CANARY_PERCENTAGE_ZERO",
                request_id=request_id,
            )

        # 6. Canary Secret Verification & HMAC-SHA256 Cohort Assignment
        salt = None
        if hasattr(settings, "get_canary_salt"):
            salt = settings.get_canary_salt()
        if not salt:
            salt = getattr(settings, "HYBRID_CANARY_SALT", None)

        if not salt or not str(salt).strip():
            logger.warning("[CANARY_SECRET_MISSING] HYBRID_CANARY_SALT is not configured; failing safely to vector-only.")
            return CanaryRoutingDecision(
                is_canary_eligible=False,
                retrieval_mode="VECTOR_ONLY",
                cohort_bucket=None,
                routing_reason="MISSING_CANARY_SECRET",
                request_id=clean_id,
            )

        # Cryptographically secure deterministic HMAC-SHA256 cohort assignment
        h = hmac.new(str(salt).encode("utf-8"), clean_id.encode("utf-8"), hashlib.sha256)
        hash_digest = h.hexdigest()
        bucket = int(hash_digest[:8], 16) % 100

        if bucket < canary_pct:
            return CanaryRoutingDecision(
                is_canary_eligible=True,
                retrieval_mode="HYBRID_CANARY",
                cohort_bucket=bucket,
                routing_reason="CANARY_COHORT_SELECTED",
                request_id=clean_id,
            )
        else:
            return CanaryRoutingDecision(
                is_canary_eligible=False,
                retrieval_mode="VECTOR_ONLY",
                cohort_bucket=bucket,
                routing_reason="CANARY_COHORT_NOT_SELECTED",
                request_id=clean_id,
            )


# =============================================================================
# 3. PRODUCTION HYBRID INTEGRATION SERVICE
# =============================================================================

class ProductionIntegrationService:
    """Orchestrates controlled production hybrid retrieval, evidence admission, and vector-only fallback."""

    def __init__(
        self,
        retriever: Optional[HybridRetriever] = None,
        settings: Optional[Settings] = None,
        manifest_path: str = "data/corpus_manifest.json",
        structural_chunks_dir: str = "data/processed/structural_chunks",
        formulary_path: str = "data/processed/classical_formulary/approved_formulations.json",
    ):
        self.settings = settings or get_settings()
        self._retriever = retriever
        self._lock = threading.RLock()
        self._state_lock = threading.RLock()

        # Paths
        self.manifest_path = Path(manifest_path)
        self.structural_chunks_dir = Path(structural_chunks_dir)
        self.formulary_path = Path(formulary_path)

        # Concurrency & thread pool
        max_concurrency = max(1, getattr(self.settings, "HYBRID_PRODUCTION_MAX_CONCURRENCY", 2))
        self._semaphore = threading.BoundedSemaphore(value=max_concurrency)
        self._executor = concurrent.futures.ThreadPoolExecutor(
            max_workers=max_concurrency,
            thread_name_prefix="HybridProductionWorker"
        )

        # Lifecycle & task accounting
        self._epoch: int = 0
        self._submitted_tasks: int = 0
        self._pending_tasks: int = 0
        self._running_tasks: int = 0
        self._timed_out_running_tasks: int = 0
        self._completed_tasks: int = 0
        self._is_shutdown: bool = False

        # Circuit breaker state
        self._circuit_state: CircuitBreakerState = CircuitBreakerState.CLOSED
        self._consecutive_failures: int = 0
        self._circuit_open_until: float = 0.0
        self._half_open_probe_in_progress: bool = False
        self._clock: Callable[[], float] = time.time

        # Diagnostics & Ring Buffer (max 100 entries)
        self._recent_diagnostics: deque = deque(maxlen=100)

        # Aggregate metrics counters
        self._total_requests: int = 0
        self._canary_assigned_requests: int = 0
        self._vector_only_requests: int = 0
        self._hybrid_attempts: int = 0
        self._total_hybrid_success: int = 0
        self._total_fallbacks: int = 0
        self._total_errors: int = 0
        self._total_timeouts: int = 0
        self._total_circuit_trips: int = 0
        self._total_rejected_candidates: int = 0

        # Authoritative reference registries for evidence admission
        self.manifest_docs: Dict[str, str] = {}  # doc_id_lower -> sha256_lower
        self.chunk_cache: Dict[str, LegalChunk] = {}  # chunk_id -> LegalChunk
        self._load_reference_registries()

    @property
    def retriever(self) -> HybridRetriever:
        """Lazy loader for HybridRetriever singleton."""
        if self._retriever is None:
            with self._lock:
                if self._retriever is None:
                    from backend.app.api.v1.endpoints.hybrid import get_hybrid_retriever
                    self._retriever = get_hybrid_retriever()
        return self._retriever

    def set_clock(self, clock_fn: Callable[[], float]):
        """Inject controllable clock for deterministic testing."""
        with self._lock:
            self._clock = clock_fn

    @staticmethod
    def compute_query_fingerprint(query: str) -> str:
        """Generate deterministic 64-char hex SHA-256 digest of normalized query."""
        normalized = query.strip().lower().encode("utf-8")
        return hashlib.sha256(normalized).hexdigest()

    def is_enabled(self) -> bool:
        """Check whether production hybrid is actively enabled."""
        try:
            return bool(getattr(self.settings, "HYBRID_PRODUCTION_ENABLED", False))
        except Exception:
            return False

    def is_canary_enabled(self) -> bool:
        """Check whether canary routing is enabled."""
        try:
            return bool(getattr(self.settings, "HYBRID_CANARY_ENABLED", False))
        except Exception:
            return False

    def is_shutdown(self) -> bool:
        """Check whether service is shut down."""
        with self._state_lock:
            return self._is_shutdown

    def get_circuit_state(self) -> str:
        """Return circuit breaker state string (CLOSED, OPEN, HALF_OPEN)."""
        with self._lock:
            now = self._clock()
            if self._circuit_state == CircuitBreakerState.OPEN:
                if now >= self._circuit_open_until:
                    return CircuitBreakerState.HALF_OPEN.value
            return self._circuit_state.value

    def is_circuit_open(self) -> bool:
        """Check if circuit breaker is open."""
        with self._lock:
            now = self._clock()
            if self._circuit_state == CircuitBreakerState.OPEN:
                if now < self._circuit_open_until:
                    return True
                else:
                    return False
            return False

    def _try_acquire_circuit_slot(self) -> Tuple[bool, Optional[str]]:
        """Atomically test if request may proceed through circuit breaker."""
        with self._lock:
            now = self._clock()
            if self._circuit_state == CircuitBreakerState.OPEN:
                if now < self._circuit_open_until:
                    remaining = round(self._circuit_open_until - now, 2)
                    return False, f"Circuit open. Cooling down ({remaining}s remaining)."
                else:
                    self._circuit_state = CircuitBreakerState.HALF_OPEN
                    self._half_open_probe_in_progress = True
                    logger.info("Production hybrid circuit breaker entered HALF_OPEN (trial probe).")
                    return True, None

            elif self._circuit_state == CircuitBreakerState.HALF_OPEN:
                if self._half_open_probe_in_progress:
                    return False, "Circuit half-open: recovery trial probe in progress."
                else:
                    self._half_open_probe_in_progress = True
                    return True, None

            return True, None  # CLOSED

    def _record_failure(self):
        """Record failure and trip circuit breaker if threshold exceeded."""
        with self._lock:
            self._consecutive_failures += 1
            threshold = max(
                1,
                getattr(
                    self.settings,
                    "HYBRID_PRODUCTION_CIRCUIT_BREAKER_FAILURES",
                    getattr(self.settings, "HYBRID_SHADOW_CIRCUIT_BREAKER_FAILURES", 3),
                ),
            )
            cooldown = max(
                1.0,
                getattr(
                    self.settings,
                    "HYBRID_PRODUCTION_CIRCUIT_BREAKER_COOLDOWN_SECONDS",
                    getattr(self.settings, "HYBRID_SHADOW_CIRCUIT_BREAKER_COOLDOWN_SECONDS", 30.0),
                ),
            )

            if self._circuit_state == CircuitBreakerState.HALF_OPEN or self._consecutive_failures >= threshold:
                self._circuit_state = CircuitBreakerState.OPEN
                self._circuit_open_until = self._clock() + cooldown
                self._half_open_probe_in_progress = False
                self._total_circuit_trips += 1
                logger.warning(
                    f"Production hybrid circuit breaker TRIPPED to OPEN after {self._consecutive_failures} failures. "
                    f"Cooldown: {cooldown}s."
                )

    def _record_success(self):
        """Reset circuit breaker failure counter to CLOSED."""
        with self._lock:
            if self._circuit_state != CircuitBreakerState.CLOSED or self._consecutive_failures > 0:
                logger.info("Production hybrid circuit breaker RESET to CLOSED normal operation.")
            self._circuit_state = CircuitBreakerState.CLOSED
            self._half_open_probe_in_progress = False
            self._consecutive_failures = 0

    def register_chunk(self, chunk: LegalChunk):
        """Register a chunk in memory cache (useful for testing and dynamic monographs)."""
        with self._lock:
            self.chunk_cache[chunk.chunk_id] = chunk

    def _load_reference_registries(self):
        """Load manifest documents and structural chunks for instantaneous evidence admission."""
        # 1. Corpus Manifest
        if self.manifest_path.exists():
            try:
                with open(self.manifest_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for doc in data.get("documents", []):
                        did = doc.get("document_id")
                        sha = doc.get("sha256_hash", "").strip().lower()
                        if did:
                            self.manifest_docs[did.lower().strip()] = sha
            except Exception as e:
                logger.warning(f"Error loading corpus manifest from {self.manifest_path}: {e}")

        # 2. Structural Legal Chunks
        if self.structural_chunks_dir.exists():
            for p in self.structural_chunks_dir.glob("*.json"):
                if p.name == "chunks_summary.json":
                    continue
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        raw_chunks = json.load(f)
                        if isinstance(raw_chunks, list):
                            for rc in raw_chunks:
                                try:
                                    lc = LegalChunk.model_validate(rc)
                                    self.chunk_cache[lc.chunk_id] = lc
                                except Exception:
                                    pass
                except Exception as e:
                    logger.warning(f"Error loading chunk file {p.name}: {e}")

        # 3. Classical Formulary Chunks
        if self.formulary_path.exists():
            try:
                with open(self.formulary_path, "r", encoding="utf-8") as f:
                    f_data = json.load(f)
                    monographs = f_data.get("monographs", []) if isinstance(f_data, dict) else f_data
                    for m in monographs:
                        cid = m.get("chunk_id") or m.get("monograph_id")
                        if cid:
                            try:
                                lc = LegalChunk.model_validate(m)
                                self.chunk_cache[cid] = lc
                            except Exception:
                                pass
            except Exception as e:
                logger.warning(f"Error loading formulary from {self.formulary_path}: {e}")

    # =========================================================================
    # 4. EVIDENCE ADMISSION GATE (Section 6)
    # =========================================================================

    def admit_and_convert_candidates(
        self,
        candidates: List[HybridCandidate],
        requested_jurisdiction: JurisdictionMode,
        as_of_date: Optional[str] = None,
        vector_chunks_by_id: Optional[Dict[str, RetrievedChunk]] = None,
    ) -> Tuple[List[RetrievedChunk], List[Dict[str, Any]]]:
        """Apply the 10-point evidence admission gate and convert to typed RetrievedChunk objects.
        
        Strict Requirements:
        - Manifest document identity verified
        - SHA-256 matches manifest hash
        - Source chunk physically exists in corpus
        - Non-fabricated pinpoint citation
        - Strict sovereign jurisdiction isolation
        - Inactive temporal provisions excluded
        - Ambiguity preserved without collapse
        """
        v_map = vector_chunks_by_id or {}
        admitted_by_id: Dict[str, RetrievedChunk] = {}
        excluded_candidates: List[Dict[str, Any]] = []

        for cand in candidates:
            cid = cand.chunk_id
            doc_id_norm = (cand.document_id or "").lower().strip()

            # 1. Manifest Document Existence
            if not doc_id_norm or doc_id_norm not in self.manifest_docs:
                diag = {"chunk_id": cid, "document_id": cand.document_id, "reason": "DOCUMENT_NOT_IN_MANIFEST"}
                excluded_candidates.append(diag)
                logger.warning(f"[ADMISSION_REJECTED] {diag}")
                continue

            # 2. SHA-256 Provenance Parity Check
            expected_sha = self.manifest_docs[doc_id_norm]
            cand_sha = (cand.provenance_sha256 or "").lower().strip()
            if cand.retrieval_origin in (RetrievalOrigin.GRAPH, RetrievalOrigin.BOTH):
                if not cand_sha:
                    diag = {"chunk_id": cid, "reason": "MISSING_PROVENANCE_SHA256"}
                    excluded_candidates.append(diag)
                    logger.warning(f"[ADMISSION_REJECTED] {diag}")
                    continue
                if expected_sha and len(expected_sha) == 64 and cand_sha != expected_sha:
                    diag = {"chunk_id": cid, "expected": expected_sha[:16], "actual": cand_sha[:16], "reason": "MANIFEST_SHA256_MISMATCH"}
                    excluded_candidates.append(diag)
                    logger.warning(f"[ADMISSION_REJECTED] {diag}")
                    continue

            # 3. Non-Fabricated Pinpoint Citation Check
            cit = (cand.pinpoint_citation or "").strip()
            if not cit or any(bad in cit.lower() for bad in ["graph_derived", "synthetic", "unverified", "placeholder", "unknown"]):
                diag = {"chunk_id": cid, "citation": cit, "reason": "INVALID_OR_FABRICATED_CITATION"}
                excluded_candidates.append(diag)
                logger.warning(f"[ADMISSION_REJECTED] {diag}")
                continue

            # 4. Jurisdiction Firewall & Metadata Parity Check
            cand_jur_val = cand.jurisdiction.value if hasattr(cand.jurisdiction, "value") else str(cand.jurisdiction or "").upper()
            if cand_jur_val in (Jurisdiction.INDIA.value, "INDIA"):
                cand_jur_norm = Jurisdiction.INDIA.value
            elif cand_jur_val in (Jurisdiction.INTERNATIONAL.value, "INTERNATIONAL"):
                cand_jur_norm = Jurisdiction.INTERNATIONAL.value
            else:
                cand_jur_norm = None

            if requested_jurisdiction == JurisdictionMode.INDIA:
                if cand_jur_norm != Jurisdiction.INDIA.value:
                    diag = {"chunk_id": cid, "cand_jur": cand_jur_val, "reason": "JURISDICTION_CONTAMINATION_INDIA"}
                    excluded_candidates.append(diag)
                    logger.warning(f"[ADMISSION_REJECTED] {diag}")
                    continue
            elif requested_jurisdiction == JurisdictionMode.INTERNATIONAL:
                if cand_jur_norm != Jurisdiction.INTERNATIONAL.value:
                    diag = {"chunk_id": cid, "cand_jur": cand_jur_val, "reason": "JURISDICTION_CONTAMINATION_INTERNATIONAL"}
                    excluded_candidates.append(diag)
                    logger.warning(f"[ADMISSION_REJECTED] {diag}")
                    continue
            elif requested_jurisdiction == JurisdictionMode.COMPARATIVE:
                if cand_jur_norm not in (Jurisdiction.INDIA.value, Jurisdiction.INTERNATIONAL.value):
                    diag = {"chunk_id": cid, "cand_jur": cand_jur_val, "reason": "INVALID_JURISDICTION_COMPARATIVE"}
                    excluded_candidates.append(diag)
                    logger.warning(f"[ADMISSION_REJECTED] {diag}")
                    continue

            # Check chunk cache jurisdiction metadata if chunk is pre-cached
            if cid in self.chunk_cache:
                chunk_meta_jur = self.chunk_cache[cid].metadata.jurisdiction
                c_jur_val = chunk_meta_jur.value if hasattr(chunk_meta_jur, "value") else str(chunk_meta_jur or "").upper()
                c_jur_norm = Jurisdiction.INDIA.value if c_jur_val in (Jurisdiction.INDIA.value, "INDIA") else (Jurisdiction.INTERNATIONAL.value if c_jur_val in (Jurisdiction.INTERNATIONAL.value, "INTERNATIONAL") else None)
                if cand_jur_norm and c_jur_norm and cand_jur_norm != c_jur_norm:
                    diag = {"chunk_id": cid, "cand_jur": cand_jur_val, "chunk_jur": c_jur_val, "reason": "JURISDICTION_METADATA_CONFLICT"}
                    excluded_candidates.append(diag)
                    logger.warning(f"[ADMISSION_REJECTED] {diag}")
                    continue

            # 5. Temporal Status Check
            if cand.temporal_status == TemporalEvaluationResult.INACTIVE:
                diag = {"chunk_id": cid, "status": "INACTIVE", "reason": "INACTIVE_TEMPORAL_PROVISION"}
                excluded_candidates.append(diag)
                logger.warning(f"[ADMISSION_REJECTED] {diag}")
                continue

            # 6. Source Chunk Existence Check
            if cid not in v_map and cid not in self.chunk_cache:
                diag = {"chunk_id": cid, "reason": "CHUNK_NOT_FOUND_IN_CORPUS"}
                excluded_candidates.append(diag)
                logger.warning(f"[ADMISSION_REJECTED] {diag}")
                continue

            # 7. Deduplication & Construct / Enhance Normalized RetrievedChunk
            if cid in admitted_by_id:
                # Merge duplicate candidate: retain maximum hybrid score
                existing = admitted_by_id[cid]
                cand_score = round(float(cand.final_hybrid_score), 4)
                if cand_score > existing.score:
                    existing.score = cand_score
                continue

            if cid in v_map:
                # Chunk already retrieved in vector search; enhance score and provenance
                base_ret_chunk = v_map[cid]
                enhanced_chunk = copy.deepcopy(base_ret_chunk)
                # Preserve independently verified vector score if hybrid score is lower
                enhanced_chunk.score = round(max(float(cand.final_hybrid_score), float(base_ret_chunk.score)), 4)
                if cand.provenance_sha256 and not enhanced_chunk.metadata.snapshot_hash:
                    enhanced_chunk.metadata.snapshot_hash = cand.provenance_sha256
                admitted_by_id[cid] = enhanced_chunk
            else:
                # Graph-only chunk: build from verified LegalChunk in cache
                legal_chunk = self.chunk_cache[cid]
                meta = copy.deepcopy(legal_chunk.metadata)
                if cand.provenance_sha256 and not meta.snapshot_hash:
                    meta.snapshot_hash = cand.provenance_sha256

                ret_chunk = RetrievedChunk(
                    chunk_id=cid,
                    content=legal_chunk.content,
                    parent_context=cand.parent_context or legal_chunk.parent_context,
                    structure_type=cand.structure_type or legal_chunk.structure_type,
                    page_start=int(getattr(legal_chunk, "page_start", 1)),
                    page_end=int(getattr(legal_chunk, "page_end", 1)),
                    is_ambiguous_structure=bool(getattr(legal_chunk, "is_ambiguous_structure", False)),
                    score=round(float(cand.final_hybrid_score), 4),
                    distance=round(float(cand.vector_distance or 0.0), 4),
                    metadata=meta,
                )
                admitted_by_id[cid] = ret_chunk

        admitted_chunks = list(admitted_by_id.values())
        return admitted_chunks, excluded_candidates

    # =========================================================================
    # 5. INTEGRATE HYBRID EVIDENCE FOR PRODUCTION
    # =========================================================================

    def integrate_evidence(
        self,
        query: str,
        jurisdiction: JurisdictionMode,
        vector_chunks: List[RetrievedChunk],
        product_category: Optional[str] = None,
        as_of_date: Optional[str] = None,
        request_id: Optional[str] = None,
        auth_token: Optional[str] = None,
        is_internal_authorized: Optional[bool] = None,
        vector_latency_ms: float = 0.0,
        top_k: int = 5,
    ) -> Tuple[List[RetrievedChunk], str, Optional[str]]:
        """Evaluate canary eligibility, execute hybrid retrieval, apply admission gating,
        and fall back safely to vector chunks on any safety failure.

        Returns:
            Tuple[admitted_chunks, retrieval_mode, fallback_reason]
        """
        start_wall_time = time.time()
        query_fp = self.compute_query_fingerprint(query)
        v_chunks = vector_chunks or []
        v_map = {c.chunk_id: c for c in v_chunks}
        jur_mode_str = jurisdiction.value if isinstance(jurisdiction, JurisdictionMode) else str(jurisdiction or "NONE")
        raw_q_text = query if getattr(self.settings, "HYBRID_PRODUCTION_LOG_QUERY_TEXT", False) else None

        with self._lock:
            self._total_requests += 1

        # Check service shutdown state upfront
        if self.is_shutdown():
            fallback_decision = CanaryRoutingDecision(
                is_canary_eligible=False,
                retrieval_mode="VECTOR_ONLY_FALLBACK",
                routing_reason="SERVICE_SHUTDOWN",
                request_id=request_id,
            )
            return self._execute_fallback(
                query_fp=query_fp,
                raw_q_text=raw_q_text,
                jur_mode_str=jur_mode_str,
                request_id=request_id,
                decision=fallback_decision,
                v_chunks=v_chunks,
                vector_latency_ms=vector_latency_ms,
                start_wall_time=start_wall_time,
                fallback_reason="SERVICE_SHUTDOWN",
                error_category="ServiceShutdown",
                error_message="Production hybrid service is shutting down.",
            )

        # Step 1: Evaluate Canary Routing
        decision = CanaryRouter.evaluate(
            request_id=request_id,
            settings=self.settings,
            auth_token=auth_token,
            is_internal_authorized=is_internal_authorized,
        )

        if not decision.is_canary_eligible:
            with self._lock:
                self._vector_only_requests += 1
            # Vector-only production path
            diag = ProductionHybridDiagnostics(
                request_id=request_id,
                query_fingerprint=query_fp,
                raw_query=raw_q_text,
                jurisdiction_mode=jur_mode_str,
                retrieval_mode="VECTOR_ONLY",
                canary_cohort=decision.cohort_bucket,
                canary_percentage=getattr(self.settings, "HYBRID_CANARY_PERCENTAGE", 0),
                vector_candidate_count=len(v_chunks),
                final_admitted_evidence_count=len(v_chunks),
                circuit_state=self.get_circuit_state(),
                vector_latency_ms=vector_latency_ms,
                total_latency_ms=round((time.time() - start_wall_time) * 1000, 2),
            )
            self._store_diagnostic(diag)
            return v_chunks, "VECTOR_ONLY", None

        with self._lock:
            self._canary_assigned_requests += 1
            self._hybrid_attempts += 1

        # Step 2: Canary Eligible - Evaluate Circuit Breaker
        allowed, circuit_err = self._try_acquire_circuit_slot()
        if not allowed:
            return self._execute_fallback(
                query_fp=query_fp,
                raw_q_text=raw_q_text,
                jur_mode_str=jur_mode_str,
                request_id=request_id,
                decision=decision,
                v_chunks=v_chunks,
                vector_latency_ms=vector_latency_ms,
                start_wall_time=start_wall_time,
                fallback_reason="CIRCUIT_BREAKER_ACTIVE",
                error_category="CircuitBreakerOpen",
                error_message=circuit_err or "Circuit breaker prevented hybrid execution.",
            )

        # Step 3: Concurrency Throttling via Semaphore
        sem = self._semaphore
        acquired = sem.acquire(blocking=False)
        if not acquired:
            return self._execute_fallback(
                query_fp=query_fp,
                raw_q_text=raw_q_text,
                jur_mode_str=jur_mode_str,
                request_id=request_id,
                decision=decision,
                v_chunks=v_chunks,
                vector_latency_ms=vector_latency_ms,
                start_wall_time=start_wall_time,
                fallback_reason="CONCURRENCY_LIMIT_EXCEEDED",
                error_category="ConcurrencyLimitExceeded",
                error_message=f"Concurrency ceiling of {getattr(self.settings, 'HYBRID_PRODUCTION_MAX_CONCURRENCY', 2)} reached.",
            )

        # Step 4: Dispatch Bounded Execution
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
            return self._execute_fallback(
                query_fp=query_fp,
                raw_q_text=raw_q_text,
                jur_mode_str=jur_mode_str,
                request_id=request_id,
                decision=decision,
                v_chunks=v_chunks,
                vector_latency_ms=vector_latency_ms,
                start_wall_time=start_wall_time,
                fallback_reason="REQUEST_CONSTRUCTION_ERROR",
                error_category=req_err.__class__.__name__,
                error_message=f"Hybrid request validation failed: {req_err}",
            )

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
                logger.error(f"[PRODUCTION_HYBRID_WORKER_CRASH] {w_exc}", exc_info=True)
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
            return self._execute_fallback(
                query_fp=query_fp,
                raw_q_text=raw_q_text,
                jur_mode_str=jur_mode_str,
                request_id=request_id,
                decision=decision,
                v_chunks=v_chunks,
                vector_latency_ms=vector_latency_ms,
                start_wall_time=start_wall_time,
                fallback_reason="EXECUTOR_SUBMIT_FAILURE",
                error_category=submit_exc.__class__.__name__,
                error_message=f"Executor submit failed: {submit_exc}",
            )

        timeout_sec = max(0.1, float(getattr(self.settings, "HYBRID_PRODUCTION_TIMEOUT_SECONDS", 3.0)))

        try:
            hybrid_resp: HybridRetrievalResponse = future.result(timeout=timeout_sec)
        except concurrent.futures.TimeoutError:
            is_timed_out.set()
            with self._state_lock:
                if self._epoch == current_epoch and not permit_released and worker_started.is_set():
                    self._timed_out_running_tasks += 1

            cancelled = future.cancel()
            if cancelled:
                with self._state_lock:
                    if self._epoch == current_epoch:
                        self._pending_tasks = max(0, self._pending_tasks - 1)
                _release_permit_once()

            self._record_failure()
            with self._lock:
                self._total_timeouts += 1

            return self._execute_fallback(
                query_fp=query_fp,
                raw_q_text=raw_q_text,
                jur_mode_str=jur_mode_str,
                request_id=request_id,
                decision=decision,
                v_chunks=v_chunks,
                vector_latency_ms=vector_latency_ms,
                start_wall_time=start_wall_time,
                fallback_reason="TIMEOUT",
                error_category="TimeoutError",
                error_message=f"Hybrid retrieval exceeded timeout of {timeout_sec}s.",
            )
        except Exception as exec_err:
            self._record_failure()
            with self._lock:
                self._total_errors += 1

            return self._execute_fallback(
                query_fp=query_fp,
                raw_q_text=raw_q_text,
                jur_mode_str=jur_mode_str,
                request_id=request_id,
                decision=decision,
                v_chunks=v_chunks,
                vector_latency_ms=vector_latency_ms,
                start_wall_time=start_wall_time,
                fallback_reason="HYBRID_RETRIEVAL_EXCEPTION",
                error_category=exec_err.__class__.__name__,
                error_message=f"Hybrid retrieval raised exception: {exec_err}",
            )

        # Step 5: Admission Gating on Hybrid Candidates
        raw_candidates = hybrid_resp.candidates or []
        if not raw_candidates:
            # Empty hybrid candidates -> immediate fallback
            return self._execute_fallback(
                query_fp=query_fp,
                raw_q_text=raw_q_text,
                jur_mode_str=jur_mode_str,
                request_id=request_id,
                decision=decision,
                v_chunks=v_chunks,
                vector_latency_ms=vector_latency_ms,
                start_wall_time=start_wall_time,
                fallback_reason="EMPTY_HYBRID_RESULT",
                error_category="EmptyResult",
                error_message="Hybrid retriever returned 0 candidates.",
            )

        admitted_chunks, excluded_cands = self.admit_and_convert_candidates(
            candidates=raw_candidates,
            requested_jurisdiction=jurisdiction,
            as_of_date=as_of_date,
            vector_chunks_by_id=v_map,
        )

        if excluded_cands:
            with self._lock:
                self._total_rejected_candidates += len(excluded_cands)

        if not admitted_chunks:
            # All candidates excluded by admission gate -> immediate fallback
            return self._execute_fallback(
                query_fp=query_fp,
                raw_q_text=raw_q_text,
                jur_mode_str=jur_mode_str,
                request_id=request_id,
                decision=decision,
                v_chunks=v_chunks,
                vector_latency_ms=vector_latency_ms,
                start_wall_time=start_wall_time,
                fallback_reason="ALL_CANDIDATES_EXCLUDED_BY_ADMISSION_GATE",
                error_category="AdmissionGateFailure",
                error_message=f"All {len(raw_candidates)} hybrid candidates were rejected by provenance/manifest checks.",
            )

        # Evidence preservation: if admitted hybrid evidence has fewer than top_k chunks,
        # supplement with verified vector chunks to ensure evidence completeness
        if len(admitted_chunks) < top_k and v_chunks:
            admitted_ids = {c.chunk_id for c in admitted_chunks}
            for vc in v_chunks:
                if vc.chunk_id not in admitted_ids and len(admitted_chunks) < top_k:
                    admitted_chunks.append(vc)
                    admitted_ids.add(vc.chunk_id)

        # Step 6: Success! Record metrics and return verified hybrid evidence
        self._record_success()
        with self._lock:
            self._total_hybrid_success += 1

        total_lat = round((time.time() - start_wall_time) * 1000, 2)
        diag = ProductionHybridDiagnostics(
            request_id=request_id,
            query_fingerprint=query_fp,
            raw_query=raw_q_text,
            jurisdiction_mode=jur_mode_str,
            retrieval_mode="HYBRID_CANARY",
            canary_cohort=decision.cohort_bucket,
            canary_percentage=getattr(self.settings, "HYBRID_CANARY_PERCENTAGE", 0),
            vector_candidate_count=len(v_chunks),
            graph_candidate_count=hybrid_resp.total_graph_candidates,
            verified_graph_candidate_count=len([c for c in admitted_chunks if c.chunk_id not in v_map]),
            excluded_graph_candidate_count=len(excluded_cands),
            final_admitted_evidence_count=len(admitted_chunks),
            circuit_state=self.get_circuit_state(),
            vector_latency_ms=vector_latency_ms,
            hybrid_latency_ms=hybrid_resp.latency_ms,
            total_latency_ms=total_lat,
        )
        self._store_diagnostic(diag)
        self._log_structured_event(diag)

        return admitted_chunks, "HYBRID_CANARY", None

    def _execute_fallback(
        self,
        query_fp: str,
        raw_q_text: Optional[str],
        jur_mode_str: str,
        request_id: Optional[str],
        decision: CanaryRoutingDecision,
        v_chunks: List[RetrievedChunk],
        vector_latency_ms: float,
        start_wall_time: float,
        fallback_reason: str,
        error_category: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> Tuple[List[RetrievedChunk], str, Optional[str]]:
        """Log fallback diagnostic, update metrics, and return authoritative vector chunks."""
        with self._lock:
            self._total_fallbacks += 1

        # Redact filesystem paths from error messages for privacy and security
        clean_error_msg = error_message
        if clean_error_msg:
            clean_error_msg = re.sub(r'[A-Za-z]:\\[^"\'\s]+', '[REDACTED_PATH]', clean_error_msg)
            clean_error_msg = re.sub(r'/(?:[a-zA-Z0-9_\.\-]+/)+[a-zA-Z0-9_\.\-]+', '[REDACTED_PATH]', clean_error_msg)

        total_lat = round((time.time() - start_wall_time) * 1000, 2)
        diag = ProductionHybridDiagnostics(
            request_id=request_id,
            query_fingerprint=query_fp,
            raw_query=raw_q_text,
            jurisdiction_mode=jur_mode_str,
            retrieval_mode="VECTOR_ONLY_FALLBACK",
            canary_cohort=decision.cohort_bucket,
            canary_percentage=getattr(self.settings, "HYBRID_CANARY_PERCENTAGE", 0),
            vector_candidate_count=len(v_chunks),
            final_admitted_evidence_count=len(v_chunks),
            fallback_reason=fallback_reason,
            error_category=error_category,
            error_message=clean_error_msg,
            circuit_state=self.get_circuit_state(),
            vector_latency_ms=vector_latency_ms,
            total_latency_ms=total_lat,
        )
        self._store_diagnostic(diag)
        logger.warning(
            f"[PRODUCTION_HYBRID_FALLBACK] Reason={fallback_reason} "
            f"QueryFP={query_fp[:16]} Error={error_category}: {clean_error_msg}"
        )
        return v_chunks, "VECTOR_ONLY_FALLBACK", fallback_reason

    def _store_diagnostic(self, diag: ProductionHybridDiagnostics):
        """Append diagnostic record to thread-safe ring buffer."""
        with self._lock:
            self._recent_diagnostics.append(diag)

    def _log_structured_event(self, diag: ProductionHybridDiagnostics):
        """Emit privacy-safe structured audit event."""
        logger.info(
            f"[PRODUCTION_HYBRID_RAG] mode={diag.retrieval_mode} "
            f"cohort={diag.canary_cohort} fp={diag.query_fingerprint[:16]} "
            f"jur={diag.jurisdiction_mode} admitted={diag.final_admitted_evidence_count} "
            f"hyb_lat={diag.hybrid_latency_ms}ms total_lat={diag.total_latency_ms}ms"
        )

    # =========================================================================
    # 6. LIFECYCLE & SHUTDOWN MANAGEMENT
    # =========================================================================

    def shutdown(self, wait: bool = False, cancel_futures: bool = True):
        """Non-blocking graceful shutdown."""
        with self._state_lock:
            self._is_shutdown = True
        try:
            self._executor.shutdown(wait=wait, cancel_futures=cancel_futures)
        except Exception as e:
            logger.warning(f"Error during production integration executor shutdown: {e}")

    def reset_metrics(self):
        """Reset metrics and registries for test isolation."""
        with self._lock:
            self._circuit_state = CircuitBreakerState.CLOSED
            self._consecutive_failures = 0
            self._circuit_open_until = 0.0
            self._half_open_probe_in_progress = False
            self._recent_diagnostics.clear()
            self._total_requests = 0
            self._canary_assigned_requests = 0
            self._vector_only_requests = 0
            self._hybrid_attempts = 0
            self._total_hybrid_success = 0
            self._total_fallbacks = 0
            self._total_errors = 0
            self._total_timeouts = 0
            self._total_circuit_trips = 0
            self._total_rejected_candidates = 0
            self._clock = time.time

        with self._state_lock:
            self._epoch += 1
            self._submitted_tasks = 0
            self._pending_tasks = 0
            self._running_tasks = 0
            self._timed_out_running_tasks = 0
            self._completed_tasks = 0
            self._is_shutdown = False

        max_concurrency = max(1, getattr(self.settings, "HYBRID_PRODUCTION_MAX_CONCURRENCY", 2))
        self._semaphore = threading.BoundedSemaphore(value=max_concurrency)

        old_executor = getattr(self, "_executor", None)
        self._executor = concurrent.futures.ThreadPoolExecutor(
            max_workers=max_concurrency,
            thread_name_prefix="HybridProductionWorker"
        )
        if old_executor is not None:
            try:
                old_executor.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass

    def get_recent_diagnostics(self, limit: int = 50) -> List[ProductionHybridDiagnostics]:
        """Return recent diagnostics from ring buffer."""
        with self._lock:
            items = list(self._recent_diagnostics)
        return items[-limit:]

    def get_active_task_counts(self) -> Dict[str, int]:
        """Return snapshot of active task lifecycle counters."""
        with self._state_lock:
            return {
                "submitted": self._submitted_tasks,
                "pending": self._pending_tasks,
                "actually_running": self._running_tasks,
                "timed_out_still_running": self._timed_out_running_tasks,
                "completed": self._completed_tasks,
            }

    def get_summary_metrics(self) -> Dict[str, Any]:
        """Compute aggregate metrics for diagnostics endpoint."""
        with self._lock:
            total_req = self._total_requests
            canary_req = self._canary_assigned_requests
            vector_req = self._vector_only_requests
            hybrid_att = self._hybrid_attempts
            total_suc = self._total_hybrid_success
            total_fb = self._total_fallbacks
            total_err = self._total_errors
            total_tout = self._total_timeouts
            total_trips = self._total_circuit_trips
            total_rejected = self._total_rejected_candidates
            circuit_st = self._circuit_state.value
            recent = list(self._recent_diagnostics)

        recent_latencies = [d.total_latency_ms for d in recent if d.total_latency_ms > 0]
        avg_lat = round(sum(recent_latencies) / len(recent_latencies), 2) if recent_latencies else 0.0

        task_counts = self.get_active_task_counts()

        return {
            "total_requests": total_req,
            "canary_assigned_requests": canary_req,
            "vector_only_requests": vector_req,
            "hybrid_attempts": hybrid_att,
            "total_hybrid_success": total_suc,
            "total_fallbacks": total_fb,
            "total_errors": total_err,
            "total_timeouts": total_tout,
            "total_circuit_trips": total_trips,
            "rejected_evidence_candidates": total_rejected,
            "circuit_state": circuit_st,
            "task_counts": task_counts,
            "avg_latency_ms": avg_lat,
            "recent_count": len(recent),
        }


# =============================================================================
# 7. SINGLETON DEPENDENCY PROVIDER
# =============================================================================

_production_service_instance: Optional[ProductionIntegrationService] = None
_prod_instance_lock = threading.Lock()


def get_hybrid_production_service() -> ProductionIntegrationService:
    """Dependency provider for ProductionIntegrationService singleton."""
    global _production_service_instance
    if _production_service_instance is None:
        with _prod_instance_lock:
            if _production_service_instance is None:
                _production_service_instance = ProductionIntegrationService()
    return _production_service_instance
