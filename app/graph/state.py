"""
app/graph/state.py
------------------
Re-export of EmailAgentState for graph-local imports.

The canonical definition lives in ``app/schemas/graph_state.py`` (schemas
are the single source of truth).  This module re-exports it so graph nodes
and edges can use a clean local import path.
"""

from app.schemas.graph_state import EmailAgentState

__all__ = ["EmailAgentState"]
