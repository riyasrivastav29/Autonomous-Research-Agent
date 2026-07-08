"""
Turns a structured summary dict into shareable files.
"""

from typing import Dict
from fpdf import FPDF


def _summary_to_markdown(query: str, summary: Dict) -> str:
    lines = [f"# Research Summary: {query}\n"]

    lines.append("## Key Points")
    for kp in summary.get("key_points", []):
        lines.append(f"- {kp}")

    lines.append("\n## Important Findings")
    for f in summary.get("important_findings", []):
        lines.append(f"- {f}")

    if summary.get("actionable_insights"):
        lines.append("\n## Actionable Insights")
        for a in summary["actionable_insights"]:
            lines.append(f"- {a}")

    lines.append("\n## Sources")
    for s in summary.get("sources", []):
        title = s.get("title") or "Untitled"
        url = s.get("url") or ""
        src = s.get("source") or ""
        lines.append(f"- [{title}]({url}) _(via {src})_")

    return "\n".join(lines)


def export_markdown(query: str, summary: Dict, path: str) -> str:
    content = _summary_to_markdown(query, summary)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


def export_pdf(query: str, summary: Dict, path: str) -> str:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    def line(text, size, bold=False):
        """multi_cell wrapper that always resets X to the left margin first.
        (Works around an fpdf2 quirk where X can drift toward the right
        margin after certain multi_cell calls, which then raises
        'Not enough horizontal space to render a single character'.)"""
        pdf.set_x(pdf.l_margin)
        pdf.set_font("Helvetica", "B" if bold else "", size)
        pdf.multi_cell(0, 6 if size <= 11 else (8 if size <= 13 else 10), text)

    line(f"Research Summary: {query}", 16, bold=True)
    pdf.ln(2)

    def section(title, items, bullet="-"):
        if not items:
            return
        line(title, 13, bold=True)
        for item in items:
            safe = item.encode("latin-1", "replace").decode("latin-1")
            line(f"{bullet} {safe}", 11)
        pdf.ln(2)

    section("Key Points", summary.get("key_points", []))
    section("Important Findings", summary.get("important_findings", []))
    section("Actionable Insights", summary.get("actionable_insights", []))

    sources = summary.get("sources", [])
    if sources:
        line("Sources", 13, bold=True)
        for s in sources:
            text = f"- {s.get('title') or 'Untitled'} ({s.get('url') or ''}) via {s.get('source') or ''}"
            safe = text.encode("latin-1", "replace").decode("latin-1")
            line(safe, 10)

    pdf.output(path)
    return path
