"""Typed settings with identical path semantics in CLI, API, and worker processes."""

from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Process environment wins over backend/.env; optional keys never block startup."""

    model_config = SettingsConfigDict(
        env_file=ROOT / "backend/.env", env_file_encoding="utf-8",
        case_sensitive=False, extra="ignore", env_ignore_empty=True,
        populate_by_name=True,
    )
    app_name: str = "ArchLens"
    app_env: str = "development"
    log_level: str = "INFO"
    api_host: str = "127.0.0.1"
    api_port: int = Field(8000, ge=1, le=65535)
    frontend_origin: str = "http://localhost:4200"
    database_url: str = "sqlite:///./data/db/archlens.db"
    sqlite_busy_timeout_ms: int = Field(5000, ge=1)
    redis_url: SecretStr = SecretStr("redis://127.0.0.1:6379/0")
    rq_queue_name: str = "archlens-scans"
    chroma_host: str = "127.0.0.1"
    chroma_port: int = Field(8001, ge=1, le=65535)
    chroma_collection: str = "architecture_context"
    repository_storage_dir: Path = ROOT / "data/repos"
    artifact_storage_dir: Path = ROOT / "data/artifacts"
    worker_replicas: int = Field(2, ge=1, le=8)
    max_concurrent_scans: int = Field(2, ge=1, le=8)
    rq_job_timeout_seconds: int = Field(660, ge=30)
    max_scan_duration_seconds: int = Field(600, ge=30)
    stale_scan_grace_seconds: int = Field(60, ge=10)
    max_repo_size_mb: int = Field(50, ge=1, le=500)
    max_file_size_kb: int = Field(256, ge=1, le=1024)
    max_files_per_repo: int = Field(5000, ge=1, le=20000)
    git_fetch_timeout_seconds: int = Field(120, ge=5)
    local_samples_enabled: bool = True
    gemini_api_key: SecretStr | None = Field(default=None, validation_alias=AliasChoices("GEMINI_API_KEY", "GOOGLE_API_KEY"))
    gemini_chat_model: str = "gemini-3.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"
    google_genai_use_vertexai: bool = False
    llm_enabled: bool = False
    llm_enrichment_enabled: bool = True
    llm_architecture_review_enabled: bool = True
    llm_max_retries: int = Field(2, ge=0, le=2)
    llm_request_timeout_seconds: int = Field(30, ge=1, le=60)
    llm_initial_retry_delay_seconds: float = Field(2, ge=0)
    llm_max_retry_delay_seconds: float = Field(15, ge=0)
    llm_max_wait_seconds: float = Field(30, ge=0)
    llm_max_calls_per_scan: int = Field(8, ge=1, le=20)
    llm_max_output_tokens: int = Field(4096, ge=128, le=8192)
    ai_max_concurrent_calls: int = Field(1, ge=1, le=2)
    gemini_chat_rpm: int = Field(2, ge=1)
    gemini_chat_tpm: int = Field(12000, ge=100)
    gemini_chat_rpd: int = Field(40, ge=1)
    gemini_embedding_rpm: int = Field(5, ge=1)
    gemini_embedding_tpm: int = Field(30000, ge=100)
    gemini_embedding_rpd: int = Field(100, ge=1)
    embedding_batch_size: int = Field(16, ge=1, le=32)
    max_chunks_per_scan: int = Field(100, ge=1, le=300)
    rag_chunk_size_chars: int = Field(1500, ge=200, le=6000)
    rag_chunk_overlap_chars: int = Field(150, ge=0)
    rag_top_k: int = Field(5, ge=1, le=10)
    max_ai_context_chars: int = Field(20000, ge=1000, le=40000)
    question_max_chars: int = Field(2000, ge=1, le=4000)
    qa_deadline_seconds: int = Field(45, ge=5, le=120)
    langsmith_tracing: bool = False
    langsmith_api_key: SecretStr | None = Field(default=None, validation_alias=AliasChoices("LANGSMITH_API_KEY", "LANGCHAIN_API_KEY"))
    langsmith_endpoint: str = "https://api.smith.langchain.com"
    langsmith_workspace_id: str | None = None
    langsmith_agent_id: str | None = None
    langsmith_agent_environment: str | None = None
    langsmith_project: str | None = Field(default=None, validation_alias=AliasChoices("LANGSMITH_PROJECT", "LANGCHAIN_PROJECT"))
    langsmith_tracing_sampling_rate: float = Field(1, ge=0, le=1)
    langsmith_hide_inputs: bool = True
    langsmith_hide_outputs: bool = True
    calm_schema_version: str = "1.3"
    calm_schema_dir: Path = ROOT / "architecture/schemas/1.3"
    calm_patterns_dir: Path = ROOT / "architecture/patterns"
    calm_policies_dir: Path = ROOT / "architecture/policies"
    calm_cli_bin: Path = ROOT / "tools/node_modules/.bin/calm"
    mermaid_cli_bin: Path = ROOT / "tools/node_modules/.bin/mmdc"
    chromium_executable_path: str | None = None
    diagram_timeout_seconds: int = Field(60, ge=5, le=120)
    poll_interval_seconds: int = Field(10, ge=2, le=60)

    @model_validator(mode="after")
    def resolve_paths(self) -> "Settings":
        for field in ("repository_storage_dir", "artifact_storage_dir", "calm_schema_dir",
                      "calm_patterns_dir", "calm_policies_dir", "calm_cli_bin", "mermaid_cli_bin"):
            value = getattr(self, field)
            setattr(self, field, (ROOT / value).resolve() if not value.is_absolute() else value.resolve())
        url = make_url(self.database_url)
        if url.drivername != "sqlite" or not url.database or url.database == ":memory:":
            raise ValueError("A persistent local SQLite DATABASE_URL is required")
        database = Path(url.database)
        if not database.is_absolute():
            url = url.set(database=str((ROOT / database).resolve()))
        self.database_url = str(url)
        if self.rag_chunk_overlap_chars >= self.rag_chunk_size_chars:
            raise ValueError("RAG chunk overlap must be smaller than chunk size")
        if self.rq_job_timeout_seconds <= self.max_scan_duration_seconds:
            raise ValueError("RQ job timeout must exceed scan deadline")
        if self.google_genai_use_vertexai:
            raise ValueError("This local PoC supports the Gemini Developer API only")
        return self

    @property
    def frontend_origins(self) -> list[str]:
        origin = self.frontend_origin.rstrip("/")
        parsed = urlsplit(origin)
        if parsed.hostname in {"localhost", "127.0.0.1"}:
            port = f":{parsed.port}" if parsed.port else ""
            return [f"{parsed.scheme}://{host}{port}" for host in ("localhost", "127.0.0.1")]
        return [origin]

    @property
    def ai_status(self) -> str:
        if not self.llm_enabled:
            return "DISABLED"
        return "CONFIGURED" if self.gemini_api_key else "NOT_CONFIGURED"

    @property
    def tracing_status(self) -> str:
        if not self.langsmith_tracing:
            return "DISABLED"
        agent = bool(self.langsmith_agent_id and self.langsmith_agent_environment)
        partial = bool(self.langsmith_agent_id) != bool(self.langsmith_agent_environment)
        if partial or (agent and self.langsmith_project):
            return "INVALID_CONFIGURATION"
        return "CONFIGURED" if self.langsmith_api_key and (agent or self.langsmith_project) else "NOT_CONFIGURED"

    def prepare_storage(self) -> None:
        """Create only configured local state directories, never repository-supplied paths."""
        Path(make_url(self.database_url).database).parent.mkdir(parents=True, exist_ok=True)
        self.repository_storage_dir.mkdir(parents=True, exist_ok=True)
        self.artifact_storage_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
