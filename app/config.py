"""Application configuration and hard security limits."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
WORKSPACE_DIR = Path(os.environ.get("APP_WORKSPACE_DIR", str(ROOT_DIR / "workspace_data"))).resolve()
PROJECTS_DIR = WORKSPACE_DIR / "projects"
APP_STATE_DB = WORKSPACE_DIR / "app_state.sqlite"
ENV_FILE = ROOT_DIR / ".env"

# Hard upper bound requested for external prototype demos.
# Environment variables may lower this for tests, never raise it above 100.
HARD_MAX_EXTRACTED_PAPERS = 100
_env_cap = os.environ.get("APP_MAX_EXTRACTED_PAPERS")
if _env_cap and _env_cap.isdigit():
    MAX_EXTRACTED_PAPERS = max(1, min(HARD_MAX_EXTRACTED_PAPERS, int(_env_cap)))
else:
    MAX_EXTRACTED_PAPERS = HARD_MAX_EXTRACTED_PAPERS

MAX_PAPERS_PER_PROJECT = MAX_EXTRACTED_PAPERS
MAX_PDF_BYTES = 50 * 1024 * 1024  # 50 MB per uploaded PDF
DEFAULT_CONCURRENCY = 3
MAX_CONCURRENCY = 5
MAX_SOLVER_TOOL_ROUNDS = 8
MAX_SOLVER_OUTPUT_TOKENS = 4096
MAX_STAGE2_OUTPUT_TOKENS = 16384

DEFAULT_ORION_BASE_URL = "https://api.orion.cmkl.ai/v1"
DEFAULT_ORION_MODEL = "Qwen 3.8-27B"
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"


def load_dotenv_file(env_path: Path = ENV_FILE) -> None:
    """Load simple KEY=VALUE lines from .env without overriding existing env vars."""
    if not env_path.is_file():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
    except OSError:
        pass


load_dotenv_file()


class RuntimeConfig:
    """In-memory runtime LLM configuration (never persisted to project files or sent raw to clients)."""

    def __init__(self) -> None:
        self._api_key_override: str | None = None
        self._base_url_override: str | None = None
        self._model_override: str | None = None

    @property
    def api_key(self) -> str:
        if self._api_key_override:
            return self._api_key_override
        for var in ("LLM_API_KEY", "ORION_API_KEY", "OPENAI_API_KEY"):
            val = os.environ.get(var, "").strip()
            if val:
                return val
        return ""

    @property
    def base_url(self) -> str:
        if self._base_url_override:
            return self._base_url_override
        explicit = os.environ.get("LLM_BASE_URL", "").strip()
        if explicit:
            return explicit
        if os.environ.get("ORION_API_KEY", "").strip():
            return DEFAULT_ORION_BASE_URL
        if os.environ.get("OPENAI_API_KEY", "").strip() and not os.environ.get("LLM_API_KEY", "").strip():
            return DEFAULT_OPENAI_BASE_URL
        return DEFAULT_ORION_BASE_URL

    @property
    def model(self) -> str:
        if self._model_override:
            return self._model_override
        explicit = os.environ.get("LLM_MODEL", "").strip()
        if explicit:
            return explicit
        if "orion.cmkl.ai" in self.base_url.lower():
            return DEFAULT_ORION_MODEL
        return DEFAULT_OPENAI_MODEL

    def update(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
    ) -> None:
        if api_key is not None and api_key.strip():
            self._api_key_override = api_key.strip()
        if base_url is not None and base_url.strip():
            self._base_url_override = base_url.strip().rstrip("/")
        if model is not None and model.strip():
            self._model_override = model.strip()

    def clear_override(self) -> None:
        self._api_key_override = None
        self._base_url_override = None
        self._model_override = None

    def masked_key(self) -> str:
        key = self.api_key
        if not key:
            return ""
        if len(key) <= 8:
            return "****"
        return f"{key[:4]}...{key[-4:]}"

    def public_dict(self) -> dict[str, Any]:
        return {
            "api_key_configured": bool(self.api_key),
            "api_key_masked": self.masked_key(),
            "base_url": self.base_url,
            "model": self.model,
            "is_orion": "orion.cmkl.ai" in self.base_url.lower(),
            "max_extracted_papers": MAX_EXTRACTED_PAPERS,
        }


runtime_config = RuntimeConfig()
