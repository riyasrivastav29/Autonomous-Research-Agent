"""
The two LLM-powered steps in the pipeline:

  1. plan_query(query)       -> decides WHICH sources to search and how to
                                 phrase the sub-queries for each one.
  2. summarize(query, docs)  -> turns the gathered documents into the
                                 structured output the assessment asks for:
                                 key points, findings, sources, actionable
                                 insights.

Both call Claude with a strict "return JSON only" instruction and parse the
result defensively, since a model occasionally wraps JSON in prose or
markdown fences.
"""

import json
import logging
from typing import List, Dict

import anthropic

from config import ANTHROPIC_API_KEY, LLM_MODEL, LLM_MAX_TOKENS, AVAILABLE_SOURCES

logger = logging.getLogger("research_agent.llm")
client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)


def _clean_json(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    return text.strip()


def _call(system: str, user: str) -> str:
    resp = client.messages.create(
        model=LLM_MODEL,
        max_tokens=LLM_MAX_TOKENS,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return "".join(block.text for block in resp.content if block.type == "text")


# --------------------------------------------------------------- planner --
def plan_query(query: str) -> Dict:
    """
    Returns e.g.:
    {
      "sources": ["web", "arxiv"],
      "subqueries": {
        "web": "GPT-4 vs Claude 3 benchmark comparison 2025",
        "arxiv": "large language model benchmark evaluation"
      },
      "reasoning": "..."
    }
    """
    system = (
        "You are a research planning assistant. Given a user's research "
        f"topic, choose which of these sources are worth searching: "
        f"{AVAILABLE_SOURCES}. Pick only sources likely to have useful "
        "results (e.g. 'arxiv' only for technical/academic topics). "
        "For each chosen source, write an optimized search query. "
        "Respond ONLY with valid JSON, no prose, no markdown fences, "
        'in this exact shape: {"sources": [...], "subqueries": {...}, '
        '"reasoning": "one sentence"}'
    )
    try:
        raw = _call(system, query)
        return json.loads(_clean_json(raw))
    except Exception as e:
        logger.warning(f"planner failed, falling back to web-only: {e}")
        return {"sources": ["web"], "subqueries": {"web": query},
                "reasoning": "fallback: planner call failed"}


# ----------------------------------------------------------- summarizer --
def summarize(query: str, documents: List[Dict]) -> Dict:
    """
    Returns:
    {
      "key_points": [...],
      "important_findings": [...],
      "actionable_insights": [...],
      "sources": [{"title":..., "url":..., "source":...}, ...]
    }
    """
    corpus = []
    for i, d in enumerate(documents, 1):
        body = d.get("full_text") or d.get("snippet") or ""
        corpus.append(f"[Doc {i}] Title: {d.get('title')}\nURL: {d.get('url')}\n"
                       f"Source type: {d.get('source')}\nContent: {body[:1500]}")
    corpus_text = "\n\n".join(corpus) if corpus else "No documents were retrieved."

    system = (
        "You are a research analyst. You are given a user's topic and a set "
        "of retrieved documents. Produce a structured research summary. "
        "Only state things supported by the documents; do not invent facts. "
        "Respond ONLY with valid JSON (no prose, no markdown fences) in this "
        "exact shape:\n"
        '{"key_points": ["..."], "important_findings": ["..."], '
        '"actionable_insights": ["..."], "sources": [{"title":"...","url":"...","source":"..."}]}'
    )
    user = f"Research topic: {query}\n\nRetrieved documents:\n{corpus_text}"

    try:
        raw = _call(system, user)
        parsed = json.loads(_clean_json(raw))
    except Exception as e:
        logger.warning(f"summarizer JSON parse failed: {e}")
        parsed = {
            "key_points": ["Summary generation failed to parse; raw model output unavailable."],
            "important_findings": [],
            "actionable_insights": [],
            "sources": [],
        }

    # Always attach the real source list ourselves -- don't trust the LLM
    # to faithfully reproduce every URL.
    parsed["sources"] = [
        {"title": d.get("title"), "url": d.get("url"), "source": d.get("source")}
        for d in documents
    ]
    return parsed
