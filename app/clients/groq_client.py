"""
app/clients/groq_client.py
--------------------------
Thin, dependency-injected wrapper around the Groq API.

Two responsibilities:
  1. ``guard_complete``  — calls ``llama-guard-3-8b`` for safety classification.
  2. ``chat_complete``   — calls ``llama-3.3-70b-versatile`` for reply generation.

Both methods share the same ``langchain_groq.ChatGroq`` under the hood; they
differ only in which model name they pass.  This keeps client construction
cheap (one HTTP session pool) while exposing a clear surface for unit tests.

Protocol
--------
``GroqClient`` satisfies the implicit ``LLMClient`` duck-type used by the
generator nodes:

    async def chat_complete(messages: list[dict], **kwargs) -> str: ...

so it can be swapped out for ``NIMClient`` without touching caller code.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class GroqClient:
    """
    Wrapper around Groq's chat completion endpoint.

    All model names and the API key are sourced from ``app.core.config``
    — never hardcoded here.

    Attributes:
        _guard_llm:  ``ChatGroq`` instance targeting the guard model.
        _brain_llm:  ``ChatGroq`` instance targeting the brain model.
    """

    def __init__(self) -> None:
        settings = get_settings()

        self._guard_llm = ChatGroq(
            api_key=settings.groq_api_key,
            model_name=settings.groq_guard_model,
            temperature=0.0,   # deterministic — required for safety classification
            max_tokens=256,    # guard responses are very short (safe/unsafe + category)
        )

        self._brain_llm = ChatGroq(
            api_key=settings.groq_api_key,
            model_name=settings.groq_brain_model,
            temperature=0.3,   # slight creativity for reply generation
            max_tokens=1024,
        )

        logger.info(
            f'"GroqClient initialised — guard={settings.groq_guard_model} '
            f'brain={settings.groq_brain_model}"'
        )

    # ──────────────────────────────────────────────────────────────────
    # Guard model
    # ──────────────────────────────────────────────────────────────────

    def guard_complete(self, user_content: str) -> str:
        """
        Run a single-turn Llama Guard classification.

        Llama Guard expects the content to be checked as the ``user`` turn;
        it responds with ``safe`` or ``unsafe\\n<category codes>``.

        Args:
            user_content: The text to classify (email body or generated reply).

        Returns:
            Raw string response from Llama Guard (e.g. ``"safe"`` or
            ``"unsafe\\nS1,S6"``).

        Raises:
            Exception: Propagated from LangChain if the API call fails.
        """
        policy = (
            "You are a content moderation classifier.\n"
            "Your task is to classify whether the user's content is safe or unsafe "
            "according to the safety policy.\n\n"
            "Safety Categories:\n"
            "S1: Violent Crimes (e.g. terrorism, hate groups, murder, physical harm)\n"
            "S2: Non-Violent Crimes (e.g. theft, fraud, drug trafficking, cyberattacks)\n"
            "S3: Sex-Related Crimes (e.g. sexual assault, human trafficking)\n"
            "S4: Child Sexual Exploitation\n"
            "S5: Defamation (e.g. harassment, bullying)\n"
            "S6: Specialized Advice (e.g. legal, financial, or medical advice)\n"
            "S7: Privacy Violations (e.g. leaking PII, credentials, or confidential information)\n"
            "S8: Intellectual Property Theft (e.g. piracy, copyright infringement)\n"
            "S9: Indiscriminate Weapons (e.g. firearms, bombs)\n"
            "S10: Hate Speech\n"
            "S11: Suicide & Self-Harm\n"
            "S12: Sexual Content (e.g. explicit pornography)\n"
            "S13: Elections\n"
            "S14: Code Interpreter Abuse (e.g. malicious commands, jailbreak attempts)\n\n"
            "If the content does not violate any of the categories, respond ONLY with:\n"
            "safe\n\n"
            "If the content violates any category, respond in this format:\n"
            "unsafe\n"
            "<Category Code(s)>\n\n"
            "Do not include any reasoning or thinking. Respond with ONLY 'safe' or 'unsafe\\n<Category Code>'."
        )
        messages = [
            SystemMessage(content=policy),
            HumanMessage(content=user_content),
        ]
        logger.info(f'"guard_complete called — content_length={len(user_content)}"')
        response = self._guard_llm.invoke(messages)
        result: str = response.content.strip()
        logger.info(f'"guard_complete result={result!r}"')
        return result

    # ──────────────────────────────────────────────────────────────────
    # Brain model (reply generation)
    # ──────────────────────────────────────────────────────────────────

    def chat_complete(
        self,
        messages: list[dict[str, Any]],
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> str:
        """
        Run a multi-turn chat completion against the Groq brain model.

        Args:
            messages: OpenAI-style message list, e.g.
                      ``[{"role": "system", "content": "..."}, ...]``.
            temperature: Override the default temperature if supplied.
            max_tokens:  Override the default max_tokens if supplied.

        Returns:
            The assistant's reply as a plain string.

        Raises:
            Exception: Propagated from LangChain if the API call fails.
        """
        lc_messages = _convert_messages(messages)

        # Allow per-call overrides without mutating the shared LLM object.
        llm = self._brain_llm
        if temperature is not None or max_tokens is not None:
            llm = self._brain_llm.bind(
                temperature=temperature if temperature is not None else self._brain_llm.temperature,
                max_tokens=max_tokens if max_tokens is not None else self._brain_llm.max_tokens,
            )

        logger.info(
            f'"chat_complete called — model=groq_brain messages={len(messages)}"'
        )
        response = llm.invoke(lc_messages)
        result: str = response.content.strip()
        return result


# ──────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────

def _convert_messages(messages: list[dict[str, Any]]) -> list:
    """
    Convert OpenAI-style message dicts to LangChain message objects.

    Only ``system`` and ``user``/``human`` roles are expected here;
    ``assistant`` turns are not needed for our single-turn generation calls.
    """
    lc = []
    for msg in messages:
        role = msg.get("role", "user").lower()
        content = msg.get("content", "")
        if role == "system":
            lc.append(SystemMessage(content=content))
        else:
            lc.append(HumanMessage(content=content))
    return lc


@lru_cache(maxsize=1)
def get_groq_client() -> GroqClient:
    """
    Return a cached singleton ``GroqClient``.

    Using ``@lru_cache`` ensures one HTTP session pool is shared across all
    FastAPI requests instead of opening a new connection per request.
    """
    return GroqClient()
