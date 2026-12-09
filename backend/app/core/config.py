"""Application configuration management using pydantic-settings.

Loads environment variables from .env files or the host environment,
providing typed and validated configuration across the application.
"""

from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings schema with sensible defaults for development."""

    # Project metadata
    PROJECT_NAME: str = "IP-SAKTI Sahayak"
    VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Server settings
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Paths
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent.parent
    RAW_DATA_DIRECTORY: str = "./databases"
    PROCESSED_DATA_DIRECTORY: str = "./data/processed"
    CHROMA_PERSIST_DIRECTORY: str = "./data/chroma_db"

    # Embeddings & Vector Store
    EMBEDDING_MODEL_NAME: str = "intfloat/multilingual-e5-small"
    EMBEDDING_QUERY_PREFIX: str = "query: "
    EMBEDDING_PASSAGE_PREFIX: str = "passage: "
    EMBEDDING_BATCH_SIZE: int = 32
    CHROMA_PERSIST_DIRECTORY: str = "./data/chroma_db"
    CHROMA_COLLECTION_NAME: str = "ayurveda_legal_corpus"
    CHROMA_FORMULARY_COLLECTION_NAME: str = "ayurveda_classical_formulary_corpus"
    STRUCTURAL_CHUNKS_DIRECTORY: str = "./data/processed/structural_chunks"
    CLASSICAL_FORMULARY_DIRECTORY: str = "./data/processed/classical_formulary"
    RETRIEVAL_TOP_K_DEFAULT: int = 5
    GRAPH_DATABASE_PATH: str = "./data/graph/legal_kg.db"

    # Cloud LLM Configuration (Gemini Flash — disabled by default)
    LLM_ENABLED: bool = Field(
        default=False,
        description="Controlled development toggle for external LLM synthesis (disabled by default; deterministic baseline preserved)",
    )
    LLM_PRODUCTION_ENABLED: bool = Field(
        default=False,
        description="Production LLM gate (must remain False unless explicitly authorized for production)",
    )
    LLM_PROVIDER: str = "gemini"
    GEMINI_API_KEY: Optional[str] = Field(
        default=None,
        description="Google Gemini API key read exclusively from backend environment configuration",
    )
    LLM_MODEL_NAME: str = Field(
        default="gemini-3.5-flash-lite",
        description="Configured Gemini model identifier (no silent fallback to another model)",
    )
    LLM_ALLOWED_MODELS: List[str] = Field(
        default_factory=lambda: ["gemini-3.5-flash-lite"],
        description="Explicitly permitted Gemini model identifiers",
    )
    LLM_TIMEOUT_SECONDS: float = Field(
        default=15.0,
        ge=1.0,
        le=60.0,
        description="Bounded HTTP request timeout in seconds for external Gemini calls",
    )
    LLM_MAX_OUTPUT_TOKENS: int = Field(
        default=768,
        ge=64,
        le=2048,
        description="Maximum output token budget per Gemini request",
    )
    LLM_TEMPERATURE: float = Field(
        default=0.1,
        ge=0.0,
        le=0.5,
        description="Low temperature for grounded reformulation fidelity",
    )

    # Hybrid Graph-RAG Shadow-Mode Configuration (Phase 5 - Task 5.8)
    # Strictly disabled by default; does not alter production answer generation.
    HYBRID_SHADOW_MODE_ENABLED: bool = False
    HYBRID_SHADOW_TIMEOUT_SECONDS: float = Field(default=3.0, ge=0.1, le=30.0)
    HYBRID_SHADOW_MAX_CONCURRENCY: int = Field(default=2, ge=1, le=10)
    HYBRID_SHADOW_CIRCUIT_BREAKER_FAILURES: int = Field(default=3, ge=1, le=20)
    HYBRID_SHADOW_CIRCUIT_BREAKER_COOLDOWN_SECONDS: float = Field(default=30.0, ge=1.0, le=300.0)
    HYBRID_SHADOW_LOG_QUERY_TEXT: bool = False
    HYBRID_SHADOW_SYNC_EXECUTION: bool = False

    # Hybrid Graph-RAG Canary Production Configuration (Phase 5 - Task 5.9 & 5.9.1)
    # Strictly disabled by default; controls live participation in production answer generation.
    HYBRID_PRODUCTION_ENABLED: bool = False
    HYBRID_CANARY_ENABLED: bool = False
    HYBRID_CANARY_PERCENTAGE: int = Field(default=0, ge=0, le=100)
    HYBRID_PRODUCTION_MAX_CONCURRENCY: int = Field(default=2, ge=1, le=10)
    HYBRID_PRODUCTION_TIMEOUT_SECONDS: float = Field(default=3.0, ge=0.1, le=30.0)
    HYBRID_PRODUCTION_CIRCUIT_BREAKER_FAILURES: int = Field(default=3, ge=1, le=20)
    HYBRID_PRODUCTION_CIRCUIT_BREAKER_COOLDOWN_SECONDS: float = Field(default=30.0, ge=1.0, le=300.0)
    HYBRID_PRODUCTION_FAIL_OPEN: bool = True
    HYBRID_PRODUCTION_LOG_QUERY_TEXT: bool = False
    HYBRID_CANARY_INTERNAL_PREFIXES: List[str] = Field(
        default_factory=lambda: ["internal-", "test-canary-", "authorized-"]
    )
    HYBRID_CANARY_SALT: Optional[str] = None
    HYBRID_CANARY_AUTH_TOKEN: Optional[str] = None

    # Phase 6 Multi-Source Orchestration Configuration
    ORCHESTRATOR_MAX_TASKS: int = Field(default=8, ge=1, le=10)
    ORCHESTRATOR_MAX_DAG_DEPTH: int = Field(default=3, ge=1, le=4)
    ORCHESTRATOR_INITIAL_WORKERS: int = Field(default=1, ge=1, le=2)
    ORCHESTRATOR_MAX_WORKERS: int = Field(default=2, ge=1, le=4)
    ORCHESTRATOR_MAX_RETRIES_PER_TASK: int = Field(default=1, ge=0, le=2)
    ORCHESTRATOR_MAX_PLANNING_ITERATIONS: int = Field(default=1, ge=1, le=1)
    ORCHESTRATOR_TASK_TIMEOUT_SECONDS: float = Field(default=5.0, ge=1.0, le=10.0)
    ORCHESTRATOR_WORKFLOW_TIMEOUT_SECONDS: float = Field(default=20.0, ge=5.0, le=30.0)
    ORCHESTRATOR_MAX_EVIDENCE_PER_TASK: int = Field(default=5, ge=1, le=10)
    ORCHESTRATOR_MAX_TOTAL_EVIDENCE: int = Field(default=20, ge=5, le=40)
    ORCHESTRATOR_STATE_CACHE_SIZE: int = Field(default=50, ge=10, le=200)

    # Phase 8.1 SQLite Workflow Persistence Configuration
    ORCHESTRATION_DB_PATH: str = "./data/orchestration/workflows.db"
    ORCHESTRATOR_STATE_RETENTION_DAYS: int = Field(default=7, ge=1, le=365)
    ORCHESTRATOR_DEFAULT_PRINCIPAL: str = "default_local_user"
    ORCHESTRATION_BUSY_TIMEOUT_MS: int = Field(default=5000, ge=1000, le=30000)

    # Phase 8.2 Authentication & Authorization Configuration
    JWT_SECRET_KEY: str = Field(
        default="insecure-dev-secret-key-change-in-production-min-32-bytes-long",
        description="HMAC SHA-256 secret key for signing JWTs",
    )
    JWT_ALGORITHM: str = Field(default="HS256")
    AUTH_ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, ge=1, le=1440)
    AUTH_REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, ge=1, le=30)
    AUTH_ISSUER: str = Field(default="ip-sakti-sahayak")
    AUTH_AUDIENCE: str = Field(default="ip-sakti-sahayak-api")
    ENABLE_DEMO_ACCOUNTS: bool = Field(default=True, description="Enable pre-seeded demo accounts in non-production")

    # Phase 8.3 API Hardening, CORS & Middleware Configuration
    CORS_ALLOWED_ORIGINS: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ],
        description="Explicitly allowed CORS origins; wildcard '*' disallowed when credentials are enabled",
    )
    CORS_ALLOW_CREDENTIALS: bool = Field(default=True)
    CORS_ALLOWED_METHODS: List[str] = Field(default_factory=lambda: ["GET", "POST", "OPTIONS"])
    CORS_ALLOWED_HEADERS: List[str] = Field(
        default_factory=lambda: [
            "Authorization",
            "Content-Type",
            "Accept",
            "X-Request-ID",
            "Last-Event-ID",
            "X-Canary-Auth-Token",
        ]
    )
    CORS_EXPOSE_HEADERS: List[str] = Field(
        default_factory=lambda: ["Last-Event-ID", "Retry-After", "Content-Disposition"]
    )

    SECURITY_HEADERS_ENABLED: bool = Field(default=True)
    ENFORCE_HTTPS: bool = Field(default=False, description="Strict-Transport-Security (HSTS) strictly enabled only in HTTPS production")
    CSP_POLICY: str = Field(
        default=(
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; "
            "connect-src 'self'; "
            "font-src 'self'; "
            "object-src 'none'; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'"
        )
    )

    MAX_REQUEST_BODY_SIZE_BYTES: int = Field(default=65536, ge=1024, le=10485760, description="Max request body size (64 KB)")
    MAX_JSON_DEPTH: int = Field(default=20, ge=5, le=100, description="Max allowed JSON nesting depth to prevent parser recursion attacks")

    RATE_LIMIT_ENABLED: bool = Field(default=True)
    RATE_LIMIT_LOGIN_PER_MINUTE: int = Field(default=5, ge=1, le=100)
    RATE_LIMIT_REFRESH_PER_MINUTE: int = Field(default=10, ge=1, le=200)
    RATE_LIMIT_QUERY_PER_MINUTE: int = Field(default=20, ge=1, le=500)
    RATE_LIMIT_ORCHESTRATOR_PER_MINUTE: int = Field(default=10, ge=1, le=200)
    RATE_LIMIT_DEFAULT_PER_MINUTE: int = Field(default=60, ge=5, le=1000)
    RATE_LIMIT_SPEECH_PER_MINUTE: int = Field(default=10, ge=1, le=100)
    TRUSTED_PROXIES: List[str] = Field(
        default_factory=lambda: ["127.0.0.1", "::1"],
        description="IP addresses of trusted reverse proxies allowed to set X-Forwarded-For",
    )

    # Phase 7.4 Multilingual Speech Subsystem Configuration
    SPEECH_ENABLED: bool = Field(default=False, description="Master toggle for speech endpoints")
    SPEECH_PROVIDER: str = Field(default="mock", description="Default speech provider identifier ('mock', 'bhashini', 'browser')")
    SPEECH_EXTERNAL_ENABLED: bool = Field(default=False, description="Enable external cloud speech provider calls")
    SPEECH_MAX_UPLOAD_MB: int = Field(default=10, ge=1, le=50, description="Max audio upload size in MB")
    SPEECH_MAX_DURATION_SECONDS: int = Field(default=60, ge=5, le=300, description="Max audio duration in seconds")
    SPEECH_ALLOWED_MIME_TYPES: List[str] = Field(
        default_factory=lambda: [
            "audio/wav",
            "audio/x-wav",
            "audio/wave",
            "audio/webm",
            "audio/ogg",
            "audio/mpeg",
            "audio/mp3",
            "audio/mp4",
            "audio/x-m4a",
        ],
        description="Permitted audio MIME types for upload",
    )

    # Phase 7.4.2 Bhashini ULCA / Dhruva Cloud Provider Configuration
    BHASHINI_USER_ID: Optional[str] = Field(default=None, description="Bhashini ULCA User ID")
    BHASHINI_ULCA_API_KEY: Optional[str] = Field(default=None, description="Bhashini ULCA API Key")
    BHASHINI_PIPELINE_ID: Optional[str] = Field(default=None, description="Default fallback Bhashini Pipeline ID")
    BHASHINI_STT_PIPELINES: Dict[str, str] = Field(
        default_factory=dict,
        description="Language-specific pipeline ID mapping for STT (e.g. {'hi': 'pipeline_id'})",
    )
    BHASHINI_TTS_PIPELINES: Dict[str, str] = Field(
        default_factory=dict,
        description="Language-specific pipeline ID mapping for TTS (e.g. {'hi': 'pipeline_id'})",
    )
    BHASHINI_CONFIG_URL: str = Field(
        default="https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline",
        description="Bhashini ULCA pipeline configuration endpoint",
    )
    BHASHINI_ALLOWED_HOSTS: List[str] = Field(
        default_factory=lambda: [
            "meity-auth.ulcacontrib.org",
            "dhruva-api.bhashini.gov.in",
            "bhashini.gov.in",
            "ulcacontrib.org",
        ],
        description="Allowed hostnames for Bhashini pipeline and inference endpoints (SSRF protection)",
    )
    BHASHINI_CONNECT_TIMEOUT_SECONDS: float = Field(default=5.0, ge=1.0, le=30.0)
    BHASHINI_READ_TIMEOUT_SECONDS: float = Field(default=20.0, ge=2.0, le=60.0)
    BHASHINI_TOTAL_TIMEOUT_SECONDS: float = Field(default=30.0, ge=5.0, le=90.0)
    BHASHINI_MAX_RETRIES: int = Field(default=1, ge=0, le=3)
    BHASHINI_CIRCUIT_FAILURE_THRESHOLD: int = Field(default=5, ge=1, le=20)
    BHASHINI_CIRCUIT_RESET_SECONDS: float = Field(default=30.0, ge=5.0, le=120.0)

    # Phase 8.4 Model Pre-Warming, Health Probes & Graceful Shutdown Configuration
    MODEL_PREWARM_ENABLED: bool = Field(
        default=True,
        description="Pre-warm SentenceTransformer embedding model during application startup",
    )
    MODEL_PREWARM_TIMEOUT_SECONDS: float = Field(
        default=30.0,
        ge=1.0,
        le=120.0,
        description="Max seconds to wait for model loading and warm-up inference",
    )
    MODEL_PREWARM_TEXT: str = Field(
        default="passage: Ayurvedic intellectual property and regulatory guidance",
        description="Sample input used for pre-warming the embedding model",
    )
    SHUTDOWN_GRACE_PERIOD_SECONDS: float = Field(
        default=5.0,
        ge=0.5,
        le=30.0,
        description="Maximum seconds to allow active workflows to drain during application shutdown",
    )
    LIVENESS_PROBE_PATH: str = Field(
        default="/health/live",
        description="Path for Kubernetes / container orchestrator liveness probe",
    )
    READINESS_PROBE_PATH: str = Field(
        default="/health/ready",
        description="Path for Kubernetes / container orchestrator readiness probe",
    )

    @field_validator("CORS_ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    @field_validator("TRUSTED_PROXIES", mode="before")
    @classmethod
    def parse_trusted_proxies(cls, v):
        if isinstance(v, str):
            return [p.strip() for p in v.split(",") if p.strip()]
        return v

    def get_canary_salt(self) -> Optional[str]:
        """Safely retrieve the canary HMAC salt without exposing it in dumps or logs."""
        return self.HYBRID_CANARY_SALT

    def get_gemini_api_key(self) -> Optional[str]:
        """Safely retrieve GEMINI_API_KEY without exposing it in logs or public config."""
        return self.GEMINI_API_KEY

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache()
def get_settings() -> Settings:
    """Cached settings dependency."""
    return Settings()
