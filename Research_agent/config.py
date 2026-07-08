"""
Central configuration for the Autonomous Research Agent.

All secrets are read from environment variables so the code never
hard-codes credentials. Set these before running:

    export ANTHROPIC_API_KEY="sk-ant-..."

Optional (only needed if you want extra premium search sources):
    export SERPAPI_KEY="..."
"""

import os

# --- LLM settings -----------------------------------------------------
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
LLM_MODEL = "claude-sonnet-4-6"          # planner + summarizer model
LLM_MAX_TOKENS = 2000

# --- Search settings ----------------------------------------------------
MAX_RESULTS_PER_SOURCE = 5
MAX_WORKERS = 6                          # thread pool size for parallel fetch
REQUEST_TIMEOUT = 10                     # seconds, per HTTP request

# --- Deduplication --------------------------------------------------
DEDUP_SIMILARITY_THRESHOLD = 0.85        # 0-1, higher = stricter match

# --- Storage ----------------------------------------------------------
DB_PATH = os.path.join(os.path.dirname(__file__), "memory.sqlite3")

# --- Sources available to the planner --------------------------------
# The planner (LLM) picks a subset of these based on the query.
AVAILABLE_SOURCES = ["web", "wikipedia", "arxiv"]
