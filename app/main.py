"""
app/main.py
------------
FastAPI application entrypoint.

Startup sequence:
  1. Load settings (validates .env — will raise if API keys are missing).
  2. Compile the LangGraph StateGraph with MemorySaver (singleton).
  3. Register routers: /generate-reply  and  /evaluate.

Endpoints:
  GET  /health                  Health check (always available).
  POST /generate-reply          LangGraph email reply pipeline.
  POST /evaluate                Single-record evaluation.
  GET  /evaluate/report         Aggregate evaluation report.
  GET  /docs                    Interactive Swagger UI.
  GET  /redoc                   ReDoc documentation.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.logging import get_logger
from app.routers import evaluate, generate

logger = get_logger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Lifespan — pre-warm expensive singletons at startup
# ──────────────────────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Pre-warm the LangGraph compiled graph on startup so the first request
    does not pay the compilation cost.

    Settings are validated here — the app will fail fast if .env is missing
    required API keys, rather than surfacing the error mid-request.
    """
    logger.info('"main: application startup — loading settings and pre-warming graph"')
    try:
        settings = get_settings()
        logger.info(
            f'"main: settings loaded — env={settings.app_env} '
            f'log_level={settings.log_level}"'
        )
    except Exception as exc:  # noqa: BLE001
        logger.info(f'"main: settings validation failed — {exc!s}"')
        raise

    # Pre-compile the LangGraph StateGraph (cached singleton).
    from app.graph.email_graph import get_compiled_graph
    get_compiled_graph()
    logger.info('"main: LangGraph compiled and ready"')

    yield  # Application runs here.

    logger.info('"main: application shutdown"')


# ──────────────────────────────────────────────────────────────────────────────
# App construction
# ──────────────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Gen-AI Email Suggested-Reply System",
    description=(
        "LangGraph-orchestrated email reply generator with multi-layer guardrails "
        "(Llama Guard 3 via Groq) and a 4-metric evaluation pipeline "
        "(semantic similarity, ROUGE-L, faithfulness, LLM-as-judge via NVIDIA NIM)."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS — permissive for development; restrict origins in production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────
app.include_router(generate.router)
app.include_router(evaluate.router)


# ──────────────────────────────────────────────────────────────────────────────
# Health check
# ──────────────────────────────────────────────────────────────────────────────

@app.get(
    "/health",
    tags=["Health"],
    summary="Service health check",
    response_class=JSONResponse,
)
async def health_check():
    """
    Returns 200 OK when the service is running.

    Checks that the compiled graph singleton exists without making any
    external API calls — safe to use as a liveness probe.
    """
    from app.graph.email_graph import get_compiled_graph
    graph = get_compiled_graph()
    return {
        "status": "ok",
        "graph_compiled": graph is not None,
        "version": "1.0.0",
    }
