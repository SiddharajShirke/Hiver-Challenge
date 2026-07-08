"""
app/core/config.py
------------------
Centralised application settings loaded from environment variables (or .env).
All sensitive/configurable values must be read from here — never hardcoded.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    All settings are loaded from environment variables.
    A `.env` file is automatically read when present (python-dotenv is the
    underlying loader used by pydantic-settings).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Groq ──────────────────────────────────────────────────────────
    groq_api_key: str = Field(..., description="API key for Groq platform.")
    groq_guard_model: str = Field(
        default="openai/gpt-oss-safeguard-20b",
        description="Groq model used as the input/output safety guardrail.",
    )
    groq_brain_model: str = Field(
        default="llama-3.3-70b-versatile",
        description="Groq model used as the main reply generator.",
    )

    # ── NVIDIA NIM ─────────────────────────────────────────────────────
    nvidia_nim_api_key: str = Field(..., description="API key for NVIDIA NIM.")
    nvidia_nim_base_url: str = Field(
        default="https://integrate.api.nvidia.com/v1",
        description="Base URL for the NVIDIA NIM OpenAI-compatible endpoint.",
    )
    nim_generator_model: str = Field(
        default="meta/llama-3.1-8b-instruct",
        description="NIM model used as the alternate reply generator.",
    )
    nim_judge_model: str = Field(
        default="meta/llama-3.1-70b-instruct",
        description="NIM model used as the LLM-as-a-Judge evaluator.",
    )

    # ── Application ───────────────────────────────────────────────────
    app_env: Literal["development", "staging", "production"] = Field(
        default="development",
        description="Deployment environment.",
    )
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO",
        description="Minimum log level for structured output.",
    )
    max_output_retries: int = Field(
        default=1,
        ge=0,
        le=3,
        description=(
            "Hard cap on guardrail correction retry passes per request. "
            "Keeps cost and latency bounded."
        ),
    )
    session_memory_backend: Literal["in_memory", "redis"] = Field(
        default="in_memory",
        description="LangGraph checkpointer backend.",
    )

    # ── Optional Redis ────────────────────────────────────────────────
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL (only used when session_memory_backend=redis).",
    )

    # ── Validators ───────────────────────────────────────────────────
    @field_validator("groq_api_key", "nvidia_nim_api_key", mode="before")
    @classmethod
    def _must_not_be_placeholder(cls, value: str, info) -> str:  # type: ignore[override]
        """Reject obviously un-filled placeholder values at startup."""
        placeholders = {"your_groq_api_key", "your_nvidia_nim_api_key", ""}
        if value in placeholders:
            raise ValueError(
                f"'{info.field_name}' is still set to a placeholder value. "
                "Please populate your .env file."
            )
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Return a cached singleton Settings instance.

    Using @lru_cache means the .env file is parsed exactly once at startup,
    and the same object is injected everywhere via FastAPI's Depends().
    """
    return Settings()
