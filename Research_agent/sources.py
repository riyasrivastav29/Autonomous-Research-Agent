"""
Source connectors.

Each search_* function returns a list of dicts:
    {"title": str, "url": str, "snippet": str, "source": str}

extract_full_text(url) pulls the actual article body out of a page so the
summarizer has more to work with than a two-line snippet.
"""

import logging
from typing import List, Dict

import requests
import trafilatura
from ddgs import DDGS      # pip install ddgs   (formerly duckduckgo-search)
import wikipedia
import arxiv

from config import MAX_RESULTS_PER_SOURCE, REQUEST_TIMEOUT

logger = logging.getLogger("research_agent.sources")


# ---------------------------------------------------------------- web ----
def search_web(query: str, max_results: int = MAX_RESULTS_PER_SOURCE) -> List[Dict]:
    """General web search via DuckDuckGo (no API key required)."""
    results = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append({
                    "title": r.get("title", ""),
                    "url": r.get("href", ""),
                    "snippet": r.get("body", ""),
                    "source": "web",
                })
    except Exception as e:
        logger.warning(f"web search failed: {e}")
    return results


# ----------------------------------------------------------- wikipedia ----
def search_wikipedia(query: str, max_results: int = 3) -> List[Dict]:
    results = []
    try:
        titles = wikipedia.search(query, results=max_results)
        for title in titles:
            try:
                page = wikipedia.page(title, auto_suggest=False)
                results.append({
                    "title": page.title,
                    "url": page.url,
                    "snippet": page.summary[:500],
                    "source": "wikipedia",
                })
            except (wikipedia.DisambiguationError, wikipedia.PageError):
                continue
    except Exception as e:
        logger.warning(f"wikipedia search failed: {e}")
    return results


# --------------------------------------------------------------- arxiv ----
def search_arxiv(query: str, max_results: int = 3) -> List[Dict]:
    results = []
    try:
        client = arxiv.Client()
        search = arxiv.Search(query=query, max_results=max_results,
                               sort_by=arxiv.SortCriterion.Relevance)
        for r in client.results(search):
            results.append({
                "title": r.title,
                "url": r.entry_id,
                "snippet": r.summary[:500].replace("\n", " "),
                "source": "arxiv",
            })
    except Exception as e:
        logger.warning(f"arxiv search failed: {e}")
    return results


SOURCE_FUNCTIONS = {
    "web": search_web,
    "wikipedia": search_wikipedia,
    "arxiv": search_arxiv,
}


# --------------------------------------------------------- full text ------
def extract_full_text(url: str) -> str:
    """
    Download a page and pull out the main article text (strips nav,
    ads, footers, etc). Falls back to raw requests text if trafilatura
    can't parse it. Returns "" on failure -- callers should treat that
    as 'use the snippet instead'.
    """
    try:
        downloaded = trafilatura.fetch_url(url, no_ssl=True)
        if downloaded:
            text = trafilatura.extract(downloaded)
            if text:
                return text[:6000]  # cap length to keep LLM context sane
    except Exception as e:
        logger.debug(f"trafilatura failed on {url}: {e}")

    try:
        resp = requests.get(url, timeout=REQUEST_TIMEOUT,
                             headers={"User-Agent": "Mozilla/5.0"})
        if resp.ok:
            return resp.text[:6000]
    except Exception as e:
        logger.debug(f"requests fallback failed on {url}: {e}")

    return ""
