import os
from dataclasses import dataclass, field


def _env_list(name: str, default: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    app_name: str = "Shortlist — AI Resume Screener"
    version: str = "1.1.0"

    # auto        → try sentence-transformers, fall back to TF-IDF if it can't load
    # transformer → require sentence-transformers; report an error instead of falling back
    #               ("minilm" is accepted as an alias)
    # tfidf       → always use TF-IDF (no model download; used for reproducible results)
    semantic_backend: str = field(default_factory=lambda: os.getenv("SEMANTIC_BACKEND", "auto").lower())
    embedding_model: str = field(
        default_factory=lambda: os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    )
    # How long a screening request waits for the model to finish loading.
    engine_wait_seconds: float = field(default_factory=lambda: _env_float("ENGINE_WAIT_SECONDS", 120))

    # Final score = semantic_weight * semantic + (1 - semantic_weight) * keyword
    semantic_weight: float = field(default_factory=lambda: _env_float("SEMANTIC_WEIGHT", 0.6))

    # Upload limits
    max_file_mb: float = field(default_factory=lambda: _env_float("MAX_FILE_MB", 8))
    max_request_mb: float = field(default_factory=lambda: _env_float("MAX_REQUEST_MB", 64))
    max_files: int = field(default_factory=lambda: _env_int("MAX_FILES", 40))
    max_pages: int = field(default_factory=lambda: _env_int("MAX_PAGES", 15))
    # Guard against zip bombs: limit on the total uncompressed size of a .docx archive
    max_docx_uncompressed_mb: float = field(default_factory=lambda: _env_float("MAX_DOCX_UNCOMPRESSED_MB", 50))
    min_jd_chars: int = field(default_factory=lambda: _env_int("MIN_JD_CHARS", 60))
    max_jd_chars: int = field(default_factory=lambda: _env_int("MAX_JD_CHARS", 20000))
    min_resume_words: int = field(default_factory=lambda: _env_int("MIN_RESUME_WORDS", 40))

    # Concurrency: screening batches running at once. Extra batches get HTTP 429.
    max_concurrent_batches: int = field(default_factory=lambda: _env_int("MAX_CONCURRENT_BATCHES", 2))

    nltk_auto_download: bool = field(default_factory=lambda: os.getenv("NLTK_AUTO_DOWNLOAD", "1") not in ("0", "false"))

    # Logging: "text" for local development, "json" for containers / log shippers
    log_format: str = field(default_factory=lambda: os.getenv("LOG_FORMAT", "text").lower())
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").upper())

    # Folder with the built UI. Empty (the default) means the API doesn't serve it.
    static_dir: str = field(default_factory=lambda: os.getenv("STATIC_DIR", ""))

    cors_origins: list[str] = field(
        default_factory=lambda: _env_list("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    )

    @property
    def max_file_bytes(self) -> int:
        return int(self.max_file_mb * 1024 * 1024)

    @property
    def max_request_bytes(self) -> int:
        return int(self.max_request_mb * 1024 * 1024)

    @property
    def max_docx_uncompressed_bytes(self) -> int:
        return int(self.max_docx_uncompressed_mb * 1024 * 1024)


settings = Settings()
