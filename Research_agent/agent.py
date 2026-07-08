"""
ResearchAgent: orchestrates the full pipeline.

    query
      -> plan_query()                         (LLM picks sources + subqueries)
      -> parallel search across chosen sources  (ThreadPoolExecutor)
      -> parallel full-text extraction          (ThreadPoolExecutor)
      -> dedupe_and_filter()                    (remove dupes/irrelevant docs)
      -> summarize()                            (LLM -> structured JSON)
      -> save_search()                          (persist to sqlite memory)
      -> export_markdown() / export_pdf()       (on demand)
"""

import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Optional

from config import MAX_WORKERS
from llm import plan_query, summarize
from sources import SOURCE_FUNCTIONS, extract_full_text
from dedup import dedupe_and_filter
from memory import save_search, find_similar_past_search
from exporter import export_markdown, export_pdf

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("research_agent.agent")


class ResearchAgent:

    def __init__(self, use_cache: bool = True):
        self.use_cache = use_cache

    # ---------------------------------------------------------- gather --
    def _gather(self, plan: Dict) -> List[Dict]:
        sources = plan.get("sources", ["web"])
        subqueries = plan.get("subqueries", {})

        all_docs: List[Dict] = []
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            futures = {}
            for src in sources:
                fn = SOURCE_FUNCTIONS.get(src)
                if not fn:
                    continue
                q = subqueries.get(src, src)
                futures[pool.submit(fn, q)] = src

            for fut in as_completed(futures):
                src = futures[fut]
                try:
                    docs = fut.result()
                    logger.info(f"[{src}] returned {len(docs)} results")
                    all_docs.extend(docs)
                except Exception as e:
                    logger.warning(f"[{src}] search failed: {e}")

        # parallel full-text extraction for the top few docs per source
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            future_to_doc = {
                pool.submit(extract_full_text, d["url"]): d
                for d in all_docs if d.get("url")
            }
            for fut in as_completed(future_to_doc):
                doc = future_to_doc[fut]
                try:
                    doc["full_text"] = fut.result()
                except Exception:
                    doc["full_text"] = ""

        return all_docs

    # ------------------------------------------------------------ run --
    def run(self, query: str, force_refresh: bool = False) -> Dict:
        if self.use_cache and not force_refresh:
            cached = find_similar_past_search(query)
            if cached:
                logger.info("Returning cached result for identical past query.")
                return {"query": query, "summary": cached["summary"],
                         "from_cache": True, "documents_used": None}

        plan = plan_query(query)
        logger.info(f"Plan: {plan}")

        raw_docs = self._gather(plan)
        clean_docs = dedupe_and_filter(raw_docs, query)
        logger.info(f"{len(raw_docs)} raw docs -> {len(clean_docs)} after dedup/filter")

        summary = summarize(query, clean_docs)
        save_search(query, summary)

        return {"query": query, "summary": summary, "from_cache": False,
                "documents_used": len(clean_docs), "plan": plan}

    # -------------------------------------------------------- exports --
    def export(self, query: str, summary: Dict, fmt: str, path: str) -> str:
        if fmt == "markdown":
            return export_markdown(query, summary, path)
        elif fmt == "pdf":
            return export_pdf(query, summary, path)
        raise ValueError(f"Unknown export format: {fmt}")
