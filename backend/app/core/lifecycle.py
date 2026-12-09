"""Centralized Application Lifespan, Model Pre-Warming, Probes & Graceful Shutdown Service.

Implements Phase 8.4 requirements:
- Explicit 11-stage startup sequence.
- Controlled SentenceTransformer pre-warming with finite 384-d output verification.
- Lightweight liveness and readiness health probes (GET /health/live, GET /health/ready).
- Cooperative graceful shutdown and active workflow draining.
- Thread-safe singleton state management.
"""

from datetime import datetime, timezone
import logging
from pathlib import Path
import sqlite3
import threading
import time
from typing import Any, Dict, Optional, Tuple

import numpy as np
import psutil

from backend.app.core.config import get_settings
from backend.app.services.retrieval.embeddings import _SHARED_MODELS, EmbeddingService

logger = logging.getLogger("backend.app.lifecycle")


class ApplicationStateManager:
    """Thread-safe singleton tracking application startup, readiness, and shutdown states."""

    _instance: Optional["ApplicationStateManager"] = None
    _lock = threading.Lock()

    def __init__(self):
        self.is_startup_complete: bool = False
        self.is_ready: bool = False
        self.is_shutting_down: bool = False
        self.startup_error: Optional[str] = None
        self.startup_stats: Dict[str, Any] = {}
        self.components: Dict[str, str] = {
            "workflow_db": "uninitialized",
            "chromadb": "uninitialized",
            "legal_kg": "uninitialized",
            "embedding_model": "uninitialized",
            "orchestrator": "uninitialized",
        }

    @classmethod
    def get_instance(cls) -> "ApplicationStateManager":
        with cls._lock:
            if cls._instance is None:
                cls._instance = ApplicationStateManager()
            return cls._instance

    @classmethod
    def reset(cls) -> None:
        """Reset application state (used for testing clean lifecycles)."""
        with cls._lock:
            cls._instance = ApplicationStateManager()

    def mark_ready(self, stats: Optional[Dict[str, Any]] = None) -> None:
        with self._lock:
            self.is_startup_complete = True
            self.is_ready = True
            self.is_shutting_down = False
            self.startup_error = None
            if stats:
                self.startup_stats.update(stats)

    def mark_unready(self, error: Optional[str] = None) -> None:
        with self._lock:
            self.is_ready = False
            if error:
                self.startup_error = error

    def mark_shutting_down(self) -> None:
        with self._lock:
            self.is_shutting_down = True
            self.is_ready = False

    def check_liveness(self) -> Tuple[bool, Dict[str, Any]]:
        """Fast liveness check: indicates if the process is alive and able to receive traffic.
        
        Avoids expensive model inference, DB scans, or recovery.
        """
        with self._lock:
            if self.is_shutting_down:
                return False, {
                    "status": "shutting_down",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            return True, {
                "status": "alive",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

    def check_readiness(self) -> Tuple[bool, Dict[str, Any]]:
        """Comprehensive readiness check: verifies all critical subsystems are initialized and available.
        
        Performs short bounded checks without expensive vector searches or heavy graph traversals.
        Never discloses credentials, internal paths, or secrets.
        """
        with self._lock:
            if self.is_shutting_down:
                return False, {
                    "status": "not_ready",
                    "reason": "Application is shutting down",
                    "components": self.components,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
            if not self.is_startup_complete or not self.is_ready:
                return False, {
                    "status": "not_ready",
                    "reason": self.startup_error or "Startup sequence incomplete",
                    "components": self.components,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }

        settings = get_settings()
        components_status = dict(self.components)
        all_ready = True

        # 1. Bounded check: Workflow persistence SQLite database
        try:
            from backend.app.services.orchestration.persistence import get_orchestration_store
            store = get_orchestration_store()
            with store.get_connection() as conn:
                conn.execute("SELECT 1;").fetchone()
            components_status["workflow_db"] = "healthy"
        except Exception as exc:
            logger.warning("Readiness probe: workflow_db check failed: %s", exc)
            components_status["workflow_db"] = "unhealthy"
            all_ready = False

        # 2. Bounded check: ChromaDB accessibility
        try:
            from backend.app.services.retrieval.vector_store import VectorStoreService
            vs = VectorStoreService()
            _ = vs.client  # Quick client connectivity check
            components_status["chromadb"] = "healthy"
        except Exception as exc:
            logger.warning("Readiness probe: chromadb check failed: %s", exc)
            components_status["chromadb"] = "unhealthy"
            all_ready = False

        # 3. Bounded check: Legal Knowledge Graph accessibility
        try:
            kg_path = Path(settings.GRAPH_DATABASE_PATH)
            if not kg_path.is_file():
                components_status["legal_kg"] = "missing"
                all_ready = False
            else:
                with sqlite3.connect(str(kg_path), timeout=2.0) as conn:
                    conn.execute("SELECT count(*) FROM kg_nodes;").fetchone()
                components_status["legal_kg"] = "healthy"
        except Exception as exc:
            logger.warning("Readiness probe: legal_kg check failed: %s", exc)
            components_status["legal_kg"] = "unhealthy"
            all_ready = False

        # 4. Check embedding model loaded if pre-warming enabled
        if getattr(settings, "MODEL_PREWARM_ENABLED", True):
            if settings.EMBEDDING_MODEL_NAME not in _SHARED_MODELS:
                components_status["embedding_model"] = "unloaded"
                all_ready = False
            else:
                components_status["embedding_model"] = "healthy"
        else:
            components_status["embedding_model"] = "healthy"

        # 5. Check orchestration coordinator
        try:
            from backend.app.services.orchestration.workflow_coordinator import get_workflow_coordinator
            coord = get_workflow_coordinator()
            if getattr(coord, "_is_shutting_down", False):
                components_status["orchestrator"] = "shutting_down"
                all_ready = False
            else:
                components_status["orchestrator"] = "healthy"
        except Exception as exc:
            logger.warning("Readiness probe: orchestrator check failed: %s", exc)
            components_status["orchestrator"] = "unhealthy"
            all_ready = False

        payload = {
            "status": "ready" if all_ready else "not_ready",
            "environment": settings.ENVIRONMENT,
            "components": components_status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        return all_ready, payload


def prewarm_embedding_model(
    timeout_seconds: Optional[float] = None,
    sample_text: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute controlled pre-warming of the shared SentenceTransformer embedding model.
    
    Loads intfloat/multilingual-e5-small into _SHARED_MODELS, executes warm-up encoding
    under torch.inference_mode(), and validates that output dimensionality is exactly 384
    and all elements are finite real numbers.
    """
    settings = get_settings()
    if not getattr(settings, "MODEL_PREWARM_ENABLED", True):
        logger.info("SentenceTransformer pre-warming is disabled by configuration.")
        return {"prewarm_enabled": False, "status": "skipped"}

    model_name = settings.EMBEDDING_MODEL_NAME
    text = sample_text or getattr(
        settings, "MODEL_PREWARM_TEXT", "passage: Ayurvedic intellectual property and regulatory guidance"
    )
    timeout = timeout_seconds or getattr(settings, "MODEL_PREWARM_TIMEOUT_SECONDS", 30.0)

    process = psutil.Process()
    rss_before = process.memory_info().rss
    t_start = time.perf_counter()

    logger.info("Initializing and pre-warming embedding model '%s'...", model_name)

    # 1. Shared model loading
    svc = EmbeddingService(model_name=model_name)
    t_load_start = time.perf_counter()
    model = svc.model
    t_load_end = time.perf_counter()
    load_duration = t_load_end - t_load_start

    # 2. Warm-up inference in torch.inference_mode()
    import torch

    t_warm_start = time.perf_counter()
    with torch.inference_mode():
        vector = model.encode(text, convert_to_numpy=True, normalize_embeddings=True)
    t_warm_end = time.perf_counter()
    warmup_duration = t_warm_end - t_warm_start

    # 3. Output validation
    dim = len(vector)
    if dim != 384:
        raise ValueError(f"Pre-warm output dimension mismatch: expected 384, got {dim}")

    if not np.isfinite(vector).all():
        raise ValueError("Pre-warm output contains non-finite values (NaN/Inf)")

    rss_after = process.memory_info().rss
    rss_delta_mb = (rss_after - rss_before) / (1024 * 1024)
    total_prewarm_duration = time.perf_counter() - t_start

    stats = {
        "prewarm_enabled": True,
        "status": "completed",
        "model_name": model_name,
        "dimension": dim,
        "is_finite": True,
        "load_duration_seconds": round(load_duration, 4),
        "warmup_duration_seconds": round(warmup_duration, 4),
        "total_prewarm_seconds": round(total_prewarm_duration, 4),
        "rss_before_bytes": rss_before,
        "rss_after_bytes": rss_after,
        "rss_delta_mb": round(rss_delta_mb, 2),
    }

    logger.info(
        "Model '%s' pre-warmed successfully in %.3fs (load: %.3fs, warmup: %.3fs, RSS: +%.1f MB).",
        model_name,
        total_prewarm_duration,
        load_duration,
        warmup_duration,
        rss_delta_mb,
    )
    return stats


def run_startup_sequence(app: Any = None) -> Dict[str, Any]:
    """Execute the centralized 11-stage application startup sequence."""
    app_state = ApplicationStateManager.get_instance()
    settings = get_settings()
    t_startup_start = time.perf_counter()

    logger.info("=== IP-SAKTI Sahayak Startup Sequence Initiated ===")

    try:
        # Stage 1: Load and validate configuration
        logger.info("[Stage 1/11] Configuration loaded (Environment: %s, Version: %s)", settings.ENVIRONMENT, settings.VERSION)

        # Stage 2: Initialize application logging
        logger.info("[Stage 2/11] Application logging configured.")

        # Stage 3: Initialize SQLite workflow persistence store
        logger.info("[Stage 3/11] Initializing SQLite workflow persistence store at %s...", settings.ORCHESTRATION_DB_PATH)
        from backend.app.services.orchestration.persistence import get_orchestration_store, MigrationManager
        store = get_orchestration_store()
        app_state.components["workflow_db"] = "initialized"

        # Stage 4: Apply and validate database migrations
        logger.info("[Stage 4/11] Applying database migrations...")
        with store.get_connection() as conn:
            MigrationManager.apply_migrations(conn)
        app_state.components["workflow_db"] = "healthy"

        # Stage 5: Interrupted workflow crash recovery
        logger.info("[Stage 5/11] Running interrupted workflow crash recovery...")
        from backend.app.services.orchestration.workflow_coordinator import get_workflow_coordinator
        coordinator = get_workflow_coordinator()
        rec_stats = coordinator.recover_interrupted_workflows()
        if rec_stats.get("recovered_workflows", 0) > 0:
            logger.info("Startup crash recovery finalized: %s", rec_stats)
        app_state.components["orchestrator"] = "healthy"

        # Stage 6: Initialize ChromaDB and verify collection availability
        logger.info("[Stage 6/11] Initializing ChromaDB vector store at %s...", settings.CHROMA_PERSIST_DIRECTORY)
        from backend.app.services.retrieval.vector_store import VectorStoreService
        vs = VectorStoreService()
        corpus_count = vs.count()
        logger.info("ChromaDB '%s' collection active with %d legal chunks.", vs.collection_name, corpus_count)
        app_state.components["chromadb"] = "healthy"

        # Stage 7: Initialize Legal Knowledge Graph connection & verify integrity
        logger.info("[Stage 7/11] Verifying Legal Knowledge Graph at %s...", settings.GRAPH_DATABASE_PATH)
        kg_path = Path(settings.GRAPH_DATABASE_PATH)
        if kg_path.is_file():
            with sqlite3.connect(str(kg_path), timeout=5.0) as kg_conn:
                node_cnt = kg_conn.execute("SELECT count(*) FROM kg_nodes;").fetchone()[0]
            logger.info("Legal Knowledge Graph verified (%d nodes).", node_cnt)
            app_state.components["legal_kg"] = "healthy"
        else:
            logger.warning("Legal Knowledge Graph file not found at %s.", settings.GRAPH_DATABASE_PATH)
            app_state.components["legal_kg"] = "missing"

        # Stage 8 & 9: Shared model pre-warming and warm-up inference
        logger.info("[Stage 8/11] Pre-warming SentenceTransformer embedding model...")
        prewarm_stats = prewarm_embedding_model()
        app_state.components["embedding_model"] = "healthy"
        logger.info("[Stage 9/11] Model warm-up inference validated.")

        # Stage 10: Verify critical orchestration dependencies and seed default users
        logger.info("[Stage 10/11] Seeding authentication defaults and verifying orchestration...")
        try:
            from backend.app.services.auth.account_service import get_account_service
            account_svc = get_account_service()
            account_svc.seed_default_users()
        except Exception as exc:
            logger.warning("Auth seeding notice: %s", exc)

        # Stage 11: Mark application ready to receive traffic
        total_startup_duration = time.perf_counter() - t_startup_start
        startup_summary = {
            "total_startup_seconds": round(total_startup_duration, 4),
            "prewarm": prewarm_stats,
            "components": app_state.components,
        }
        app_state.mark_ready(stats=startup_summary)
        logger.info(
            "[Stage 11/11] Application startup sequence complete in %.3fs. Marked READY.",
            total_startup_duration,
        )
        return startup_summary

    except Exception as exc:
        err_msg = f"Fatal error during startup sequence: {exc}"
        logger.exception(err_msg)
        app_state.mark_unready(error=err_msg)
        raise


def run_shutdown_sequence(app: Any = None, grace_period_seconds: Optional[float] = None) -> Dict[str, Any]:
    """Execute the centralized graceful shutdown and resource draining sequence."""
    app_state = ApplicationStateManager.get_instance()
    settings = get_settings()
    timeout = grace_period_seconds if grace_period_seconds is not None else getattr(settings, "SHUTDOWN_GRACE_PERIOD_SECONDS", 5.0)
    t_shutdown_start = time.perf_counter()

    logger.info("=== IP-SAKTI Sahayak Graceful Shutdown Initiated (Grace period: %.1fs) ===", timeout)

    # 1. Mark application shutting down (readiness probe returns 503 immediately)
    app_state.mark_shutting_down()

    # 2. Cooperatively cancel and drain active workflows in coordinator
    try:
        from backend.app.services.orchestration.workflow_coordinator import get_workflow_coordinator
        coordinator = get_workflow_coordinator()
        coord_stats = coordinator.shutdown(wait_seconds=timeout)
        logger.info("Workflow coordinator shutdown: %s", coord_stats)
    except Exception as exc:
        logger.warning("Error draining workflow coordinator: %s", exc)

    # 3. Shut down hybrid background services
    try:
        from backend.app.services.hybrid.shadow_service import get_hybrid_shadow_service
        shadow_svc = get_hybrid_shadow_service()
        shadow_svc.shutdown(wait=False, cancel_futures=True)
    except Exception as exc:
        logger.warning("Error shutting down hybrid shadow service: %s", exc)

    try:
        from backend.app.services.hybrid.production_integration import get_hybrid_production_service
        prod_svc = get_hybrid_production_service()
        prod_svc.shutdown(wait=False, cancel_futures=True)
    except Exception as exc:
        logger.warning("Error shutting down production hybrid service: %s", exc)

    # 4. Safe SQLite WAL flush / checkpoint
    try:
        from backend.app.services.orchestration.persistence import get_orchestration_store
        store = get_orchestration_store()
        with store.get_connection() as conn:
            conn.execute("PRAGMA wal_checkpoint(PASSIVE);")
        logger.info("SQLite WAL checkpoint flush completed.")
    except Exception as exc:
        logger.warning("Error flushing SQLite WAL: %s", exc)

    total_shutdown_duration = time.perf_counter() - t_shutdown_start
    logger.info("=== Graceful Shutdown Completed in %.3fs ===", total_shutdown_duration)
    return {
        "status": "shutdown_complete",
        "duration_seconds": round(total_shutdown_duration, 4),
    }

