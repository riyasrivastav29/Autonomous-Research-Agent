"""
Command-line interface.

Examples:
    python cli.py "impact of interest rate hikes on tech startups"
    python cli.py "transformer architecture improvements 2025" --export pdf
    python cli.py --history
"""

import argparse
import json
import sys

from agent import ResearchAgent
import memory


def main():
    parser = argparse.ArgumentParser(description="Autonomous Research Agent")
    parser.add_argument("query", nargs="?", help="Research topic / question")
    parser.add_argument("--export", choices=["markdown", "pdf"], default=None,
                         help="Export the summary to a file")
    parser.add_argument("--out", default=None, help="Output file path for export")
    parser.add_argument("--no-cache", action="store_true",
                         help="Force a fresh run even if this exact query was run before")
    parser.add_argument("--history", action="store_true",
                         help="Show past searches instead of running a new one")
    args = parser.parse_args()

    if args.history:
        for h in memory.get_history():
            print(f"[{h['id']}] {h['created_at']}  {h['query']}")
        return

    if not args.query:
        parser.error("Provide a query, or use --history")

    agent = ResearchAgent(use_cache=not args.no_cache)
    result = agent.run(args.query, force_refresh=args.no_cache)

    print(f"\n=== Research Summary: {args.query} ===")
    if result["from_cache"]:
        print("(served from memory cache)")
    print(json.dumps(result["summary"], indent=2))

    if args.export:
        ext = "md" if args.export == "markdown" else "pdf"
        out_path = args.out or f"summary.{ext}"
        agent.export(args.query, result["summary"], args.export, out_path)
        print(f"\nExported to {out_path}")


if __name__ == "__main__":
    sys.exit(main())
