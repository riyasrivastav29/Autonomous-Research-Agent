# Autonomous Research Agent

An agent that takes a topic, autonomously decides which sources to search,
gathers information in parallel, removes duplicate/irrelevant content, and
produces a structured summary (key points, findings, sources, actionable
insights) — exportable as Markdown or PDF, with past searches cached in
SQLite.

## Architecture

```
                        ┌─────────────────┐
   user query  ───────► │  llm.plan_query  │   Claude decides WHICH sources
                        └────────┬─────────┘   (web / wikipedia / arxiv) and
                                 │              writes an optimized sub-query
                                 ▼              for each one
                        ┌─────────────────┐
                        │ agent._gather    │   ThreadPoolExecutor runs all
                        │ (parallel)       │   chosen searches concurrently,
                        └────────┬─────────┘   then fetches full article text
                                 │              for every result URL (also
                                 ▼              parallel)
                        ┌─────────────────┐
                        │ dedup.dedupe_    │   1. exact URL dedup
                        │ and_filter       │   2. TF-IDF relevance filter
                        └────────┬─────────┘   3. cosine-similarity near-dup
                                 │                 removal
                                 ▼
                        ┌─────────────────┐
                        │ llm.summarize    │   Claude turns the surviving
                        └────────┬─────────┘   docs into structured JSON
                                 │
                    ┌────────────┼─────────────┐
                    ▼            ▼             ▼
              memory.save   exporter.md   exporter.pdf
              (SQLite)
```
## Setup

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY="sk-ant-..."
```

## Usage

```bash
# Run a fresh research query
python cli.py "impact of interest rate hikes on tech startup funding"

# Force a fresh run even if this exact query was cached before
python cli.py "transformer architecture improvements 2025" --no-cache

# Export to Markdown or PDF
python cli.py "quantum computing error correction breakthroughs" --export markdown --out report.md
python cli.py "quantum computing error correction breakthroughs" --export pdf --out report.pdf

# View past searches
python cli.py --history
```




