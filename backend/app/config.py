from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env", override=False)


def _resolve_database_url() -> str:
    raw = os.getenv("DATABASE_URL")
    if raw:
        return raw
    db_path = PROJECT_ROOT / "backend" / "twiggy.db"
    return f"sqlite:///{db_path.as_posix()}"


def _resolve_dataset_dir() -> Path:
    raw = os.getenv("DATASET_DIR")
    if raw:
        p = Path(raw)
        return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()
    return (PROJECT_ROOT / "twiggy_genie_v1").resolve()


@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=_resolve_database_url)
    dataset_dir: Path = field(default_factory=_resolve_dataset_dir)
    backend_base_url: str = field(
        default_factory=lambda: os.getenv("BACKEND_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    )
    mcp_server_url: str = field(
        default_factory=lambda: os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8001/mcp")
    )
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            o.strip()
            for o in os.getenv(
                "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
            ).split(",")
            if o.strip()
        )
    )
    high_value_threshold: int = field(
        default_factory=lambda: int(os.getenv("HIGH_VALUE_THRESHOLD", "2000"))
    )
    travel_speed_kmh: float = field(
        default_factory=lambda: float(os.getenv("TRAVEL_SPEED_KMH", "25.0"))
    )
    min_travel_minutes: int = field(
        default_factory=lambda: int(os.getenv("MIN_TRAVEL_MINUTES", "5"))
    )
    llm_provider: str = field(
        default_factory=lambda: os.getenv("LLM_PROVIDER", "auto").strip().lower()
    )
    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip())
    gemini_model: str = field(
        default_factory=lambda: os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
    )
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", "").strip())
    openai_base_url: str = field(default_factory=lambda: os.getenv("OPENAI_BASE_URL", "").strip())
    openai_model: str = field(
        default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
    )

    def resolved_llm_provider(self) -> str:
        if self.llm_provider in {"gemini", "openai", "deterministic"}:
            return self.llm_provider
        if self.gemini_api_key:
            return "gemini"
        if self.openai_api_key:
            return "openai"
        return "deterministic"


settings = Settings()
