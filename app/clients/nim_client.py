"""
app/clients/nim_client.py
--------------------------
Wrapper around the NVIDIA NIM OpenAI-compatible endpoint.

NVIDIA NIM exposes ``https://integrate.api.nvidia.com/v1``, which is fully
compatible with the standard ``openai`` Python client — all that changes are
``base_url`` and ``api_key``.  No new SDK is required (per PLAN.md §2).

Two responsibilities:
  1. ``chat_complete``  — calls the NIM generator model (alternate generator).
  2. ``judge_complete`` — calls the NIM judge model (LLM-as-a-Judge scorer).

Protocol
--------
``NIMClient.chat_complete`` satisfies the same implicit ``LLMClient``
duck-type as ``GroqClient.chat_complete`` so the generator node can swap
providers via a single boolean flag without touching any other code.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from openai import OpenAI

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class NIMClient:
    """
    Wrapper around the NVIDIA NIM OpenAI-compatible chat completions endpoint.

    Attributes:
        _client:          Shared ``openai.OpenAI`` instance pointed at NIM.
        _generator_model: Model name for reply generation.
        _judge_model:     Model name for LLM-as-a-Judge evaluation.
    """

    def __init__(self) -> None:
        settings = get_settings()

        # Standard openai.OpenAI — only base_url and api_key differ from OpenAI.
        self._client = OpenAI(
            base_url=settings.nvidia_nim_base_url,
            api_key=settings.nvidia_nim_api_key,
        )
        self._generator_model = settings.nim_generator_model
        self._judge_model = settings.nim_judge_model

        logger.info(
            f'"NIMClient initialised — generator={self._generator_model} '
            f'judge={self._judge_model} base_url={settings.nvidia_nim_base_url}"'
        )

    # ──────────────────────────────────────────────────────────────────
    # Generator model (alternate reply generator — NIM 1)
    # ──────────────────────────────────────────────────────────────────

    def chat_complete(
        self,
        messages: list[dict[str, Any]],
        temperature: float = 0.3,
        max_tokens: int = 1024,
    ) -> str:
        """
        Run a chat completion against the NIM generator model.

        Satisfies the same interface as ``GroqClient.chat_complete`` so the
        generator node can switch providers via a flag, not a code change.

        Args:
            messages:    OpenAI-style message list.
            temperature: Sampling temperature (default 0.3).
            max_tokens:  Max reply tokens (default 1024).

        Returns:
            The assistant's reply as a plain string.

        Raises:
            openai.APIError: On HTTP / auth errors from NIM.
        """
        logger.info(
            f'"NIMClient.chat_complete — model={self._generator_model} '
            f'messages={len(messages)}"'
        )
        response = self._client.chat.completions.create(
            model=self._generator_model,
            messages=messages,  # type: ignore[arg-type]
            temperature=temperature,
            max_tokens=max_tokens,
        )
        result: str = response.choices[0].message.content.strip()
        return result

    # ──────────────────────────────────────────────────────────────────
    # Judge model (LLM-as-a-Judge — NIM 2)
    # ──────────────────────────────────────────────────────────────────

    def judge_complete(
        self,
        messages: list[dict[str, Any]],
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ) -> str:
        """
        Run a structured evaluation completion against the NIM judge model.

        Using a *different* model (NIM 2) from the generator (GROQ 2 / NIM 1)
        avoids self-preference bias — per PLAN.md §2 design rationale.

        Args:
            messages:    OpenAI-style message list containing the rubric prompt.
            temperature: 0.0 for fully deterministic judge output.
            max_tokens:  Allow longer responses for written justifications.

        Returns:
            Raw judge response as a string (JSON or structured text).

        Raises:
            openai.APIError: On HTTP / auth errors from NIM.
        """
        logger.info(
            f'"NIMClient.judge_complete — model={self._judge_model} '
            f'messages={len(messages)}"'
        )
        response = self._client.chat.completions.create(
            model=self._judge_model,
            messages=messages,  # type: ignore[arg-type]
            temperature=temperature,
            max_tokens=max_tokens,
        )
        result: str = response.choices[0].message.content.strip()
        return result


@lru_cache(maxsize=1)
def get_nim_client() -> NIMClient:
    """
    Return a cached singleton ``NIMClient``.

    Same caching rationale as ``get_groq_client`` — one HTTP session pool
    shared across all requests.
    """
    return NIMClient()
