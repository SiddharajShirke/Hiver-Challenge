"""
app/routers/generate.py
------------------------
FastAPI router for the email reply generation endpoint.

POST /generate-reply
  - Validates the request with the ``EmailInput`` schema.
  - Invokes the compiled LangGraph with a per-thread checkpointer config.
  - Returns a ``SuggestedReply`` with the final reply, source, and safety flags.

The graph is a singleton compiled at startup — no reconstruction per request.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from app.core.logging import get_logger
from app.graph.email_graph import get_compiled_graph
from app.schemas.email import EmailInput, SuggestedReply

logger = get_logger(__name__)

router = APIRouter(tags=["Generation"])


@router.post(
    "/generate-reply",
    response_model=SuggestedReply,
    status_code=status.HTTP_200_OK,
    summary="Generate a suggested email reply",
    description=(
        "Accepts an incoming customer email and returns a guardrail-protected "
        "suggested reply. The reply passes through input sanitization, Llama Guard "
        "input gate, generation (Groq or NIM), output sanitization, and Llama Guard "
        "output gate before being returned."
    ),
)
async def generate_reply_endpoint(payload: EmailInput) -> SuggestedReply:
    """
    Invoke the LangGraph email reply pipeline and return the result.

    Args:
        payload: ``EmailInput`` containing thread_id, email_body, category, use_nim.

    Returns:
        ``SuggestedReply`` with final_reply, safety flags, and generation source.

    Raises:
        HTTPException 500: If the graph raises an unexpected error.
    """
    logger.info(
        f'"generate_reply: thread_id={payload.thread_id} '
        f'use_nim={payload.use_nim} category={payload.category!r}"'
    )

    # Initialise all required state fields with safe defaults.
    initial_state = {
        "thread_id": payload.thread_id,
        "email_body": payload.email_body,
        "category": payload.category,
        "use_nim": payload.use_nim,
        # Required boolean defaults so edges never hit a KeyError.
        "regeneration_attempted": False,
        "template_rewrite_attempted": False,
        "output_violation_categories": [],
        "eligible_for_evaluation": True,
    }

    try:
        graph = get_compiled_graph()
        result: dict = graph.invoke(
            initial_state,
            config={"configurable": {"thread_id": payload.thread_id}},
        )
    except Exception as exc:  # noqa: BLE001
        logger.info(f'"generate_reply: graph error — {exc!s}"')
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Generation pipeline error: {exc!s}",
        ) from exc

    is_safe = result.get("eligible_for_evaluation", False)

    return SuggestedReply(
        thread_id=result.get("thread_id", payload.thread_id),
        final_reply=result.get("final_reply", ""),
        generation_source=result.get("generation_source"),
        is_safe=is_safe,
        eligible_for_evaluation=is_safe,
        flag_reason=result.get("flag_reason"),
        regeneration_attempted=result.get("regeneration_attempted", False),
        template_rewrite_attempted=result.get("template_rewrite_attempted", False),
    )
