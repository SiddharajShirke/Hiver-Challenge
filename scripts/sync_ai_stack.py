"""
scripts/sync_ai_stack.py
------------------------
Utility script to synchronize the local workspace state, Graphify outputs,
and agent memory with the AI Stack storage directories.
"""

import json
import shutil
import sys
from pathlib import Path

# Paths
WORKSPACE = Path("C:/Users/siddh/Hiver-Challenge")
AI_STACK_ROOT = Path("C:/AI_STACK")
PROJECT_SLUG = "hiver-challenge-74342f"
PROJECT_DIR = AI_STACK_ROOT / "projects" / PROJECT_SLUG

# 1. Copy Graphify Assets
src_graphify_dir = WORKSPACE / "graphify-out"
dst_graphify_dir = PROJECT_DIR / "graphs" / "graphify"

if src_graphify_dir.exists():
    print(f"Copying Graphify assets from {src_graphify_dir} to {dst_graphify_dir}...")
    dst_graphify_dir.mkdir(parents=True, exist_ok=True)
    
    # Files to copy
    files_to_copy = [
        "graph.json",
        "graph.html",
        "GRAPH_REPORT.md",
        "manifest.json",
        ".graphify_labels.json",
        ".graphify_root"
    ]
    
    copied_count = 0
    for name in files_to_copy:
        src_file = src_graphify_dir / name
        dst_file = dst_graphify_dir / name
        if src_file.exists():
            shutil.copy2(src_file, dst_file)
            copied_count += 1
            
    # Copy cache folder if exists
    src_cache = src_graphify_dir / "cache"
    dst_cache = dst_graphify_dir / "cache"
    if src_cache.exists():
        if dst_cache.exists():
            shutil.rmtree(dst_cache)
        shutil.copytree(src_cache, dst_cache)
        
    print(f"Successfully copied {copied_count} Graphify files & cache folder.")
else:
    print(f"Warning: Graphify source dir {src_graphify_dir} not found.")

# 2. Update Graphify config.json
graphify_config_path = dst_graphify_dir / "config.json"
if graphify_config_path.exists():
    with open(graphify_config_path, "r", encoding="utf-8") as f:
        graphify_config = json.load(f)
else:
    graphify_config = {
        "workspace": str(WORKSPACE),
        "output_dir": str(dst_graphify_dir),
        "initialized_at": "2026-07-08T10:10:55.760408+00:00"
    }

# Read graph stats to count files
graph_json_path = dst_graphify_dir / "graph.json"
file_count = 0
if graph_json_path.exists():
    try:
        with open(graph_json_path, "r", encoding="utf-8") as f:
            gdata = json.load(f)
            # Count distinct files from nodes (filter by type file or class File)
            file_count = sum(1 for node in gdata.get("nodes", []) if node.get("type") == "file" or node.get("group") == "file")
    except Exception as e:
        print(f"Could not read graph stats: {e}")

if file_count == 0:
    # Fallback/count python files in workspace
    file_count = len(list(WORKSPACE.glob("app/**/*.py"))) + len(list(WORKSPACE.glob("scripts/*.py"))) + 2

graphify_config["file_count"] = file_count
graphify_config["graph_built"] = True

with open(graphify_config_path, "w", encoding="utf-8") as f:
    json.dump(graphify_config, f, indent=2)
print(f"Updated Graphify config.json with file_count={file_count} and graph_built=true.")

# 3. Invoke load_context.py save_session_context
sys.path.insert(0, str(AI_STACK_ROOT / "scripts"))
try:
    from load_context import save_session_context
    
    decisions = [
        {"decision": "Single-provider allocation for evaluation (NIM) vs generation (Groq/NIM) to prevent self-preference bias."},
        {"decision": "Multi-layer input/output guardrails using regex-based sanitization and Llama Guard (fail-open strategy for robustness)."},
        {"decision": "LangGraph workflow orchestration with checkpointing (MemorySaver) and thread segregation for session history."},
        {"decision": "Corrective loop for safety (targeted correction with specific violation reason, fallback to template, fallback to neutral reply)."},
        {"decision": "Corrective loop for hallucination (faithfulness check, re-prompting with grounding instructions if < 0.8 faithfulness)."},
        {"decision": "Decoupled guardrail and evaluation layers with zero cross-imports."},
        {"decision": "Frontend built using Next.js 16 + Tailwind CSS v4 CSS-first theme configuration under globals.css."},
        {"decision": "Removal of brand-specific references ('ferrari') from code, renaming `--font-ferrari` to `--font-brand`."},
        {"decision": "Strict styling via typed TypeScript token reference mapping (lib/tokens.ts) to eliminate inline hex/px values."}
    ]
    
    conventions = [
        "Keep static prompts/rubrics in dedicated prompt_templates.py or metric files rather than embedding them directly in generation/evaluation services.",
        "Clamping scores to [0.0, 1.0] at instantiation of MetricScore.",
        "Pre-warming settings and LangGraph model caches at app startup in lifespan context manager.",
        "PII and safety logging structured to NDJSON format in output/ folder.",
        "Adhere strictly to DESIGN.md styling specs: sharp (0px) corners for CTAs and Cards, 4px corners for TextInput, and rounded-full ONLY for BadgePills."
    ]
    
    tasks = [
        {"task": "Phase 1: Core Setup & Schemas", "priority": "high", "status": "completed"},
        {"task": "Phase 2: LLM Clients & Guardrail Services", "priority": "high", "status": "completed"},
        {"task": "Phase 3: Generator & LangGraph Orchestration", "priority": "high", "status": "completed"},
        {"task": "Phase 4: Evaluator & FastAPI Integration", "priority": "high", "status": "completed"},
        {"task": "Frontend: Phase 1: Design Tokens Map (No Brand Names)", "priority": "high", "status": "completed"},
        {"task": "Frontend: Phase 2: Spec-Compliant Shared Components", "priority": "high", "status": "completed"},
        {"task": "Frontend: Phase 3: Home Page Integration", "priority": "high", "status": "pending"},
        {"task": "Frontend: Phase 4: Workspace Page Integration", "priority": "high", "status": "pending"}
    ]
    
    issues = [
        {"issue": "urllib3 and requests dependency version warnings (non-blocking warning, resolved/silenced)", "severity": "low"}
    ]
    
    save_res = save_session_context(
        workspace_path=WORKSPACE,
        decisions=decisions,
        tasks=tasks,
        conventions=conventions,
        issues=issues
    )
    print(f"Saved session context to agent-memory & simple-memory: {save_res}")
except Exception as e:
    print(f"Error saving session context: {e}")
