"""Render application-packet Markdown as self-contained reading pages."""

from __future__ import annotations

import html
import re
from pathlib import Path

DOCUMENT_DESCRIPTIONS = {
    "future_validation_summary.md": (
        "The locked procedure for the first genuinely unopened evaluation."
    ),
    "github_and_dashboard_links.md": (
        "Repository, evidence, dashboard, and local setup links."
    ),
    "judge_q_and_a.md": (
        "Direct answers to common questions about the method, results, and limits."
    ),
    "limitations_and_no_medical_advice.md": (
        "The scientific and medical boundaries of the project."
    ),
    "mentor_summary.md": "A concise project summary for potential reviewers.",
    "one_page_abstract.md": (
        "The research question, method, results, and validation status in one page."
    ),
    "project_timeline.md": (
        "How the research design and model versions developed over time."
    ),
    "ten_minute_judge_explanation.md": (
        "A structured presentation for a longer project discussion."
    ),
    "thirty_second_explanation.md": "The central question and current result in brief.",
    "three_minute_explanation.md": (
        "A short spoken overview of the study and its limits."
    ),
    "v8_vs_v9_1_tradeoff.md": (
        "A direct comparison of the two strongest reported results."
    ),
    "voice_check.md": "A record of the packet's wording and claim checks.",
    "what_i_need_feedback_on.md": (
        "Specific questions for scientific and presentation review."
    ),
}

_TOKEN_PATTERN = re.compile(
    r"(`[^`]+`|\*\*[^*]+\*\*|"
    r"\[[^\]]+\]\((?:[^()]|\([^()]*\))+\)|<https?://[^>]+>)"
)
_ORDERED_ITEM = re.compile(r"^(\d+)\.\s+(.+)$")
_QA_QUESTION = re.compile(r"^(\d+)\.\s+\*\*(.+)\*\*$")


def _safe_href(value: str) -> str:
    value = value.strip()
    if value.startswith("//") or "\\" in value:
        return "#"
    if value.startswith(("https://", "http://", "/", "#", "../", "./")):
        return html.escape(value, quote=True)
    if re.fullmatch(r"[A-Za-z0-9_.\-/]+", value):
        return html.escape(value, quote=True)
    return "#"


def _inline(value: str) -> str:
    parts: list[str] = []
    position = 0
    for match in _TOKEN_PATTERN.finditer(value):
        parts.append(html.escape(value[position : match.start()]))
        token = match.group(0)
        if token.startswith("`"):
            parts.append(f"<code>{html.escape(token[1:-1])}</code>")
        elif token.startswith("**"):
            parts.append(f"<strong>{_inline(token[2:-2])}</strong>")
        elif token.startswith("["):
            label, href = token[1:].split("](", 1)
            parts.append(f'<a href="{_safe_href(href[:-1])}">{_inline(label)}</a>')
        else:
            href = token[1:-1]
            parts.append(f'<a href="{_safe_href(href)}">{html.escape(href)}</a>')
        position = match.end()
    parts.append(html.escape(value[position:]))
    return "".join(parts)


def _table_cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _is_table_separator(line: str) -> bool:
    cells = _table_cells(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells)


def _starts_block(lines: list[str], index: int) -> bool:
    stripped = lines[index].strip()
    if not stripped:
        return True
    if stripped.startswith(("#", "- ", "```", "|")):
        return True
    return _ORDERED_ITEM.match(stripped) is not None


def _render_table(lines: list[str], index: int) -> tuple[str, int]:
    headers = _table_cells(lines[index])
    index += 2
    rows: list[list[str]] = []
    while index < len(lines) and lines[index].strip().startswith("|"):
        rows.append(_table_cells(lines[index]))
        index += 1
    head = "".join(f"<th>{_inline(cell)}</th>" for cell in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{_inline(cell)}</td>" for cell in row) + "</tr>"
        for row in rows
    )
    return (
        '<div class="packet-table-wrap"><table><thead><tr>'
        f"{head}</tr></thead><tbody>{body}</tbody></table></div>",
        index,
    )


def _render_qa(lines: list[str], index: int) -> tuple[str, int] | None:
    match = _QA_QUESTION.match(lines[index].strip())
    if match is None:
        return None
    number, question = match.groups()
    index += 1
    while index < len(lines) and not lines[index].strip():
        index += 1
    answer_lines: list[str] = []
    while index < len(lines):
        if _ORDERED_ITEM.match(lines[index].strip()):
            break
        if not lines[index].strip():
            lookahead = index + 1
            while lookahead < len(lines) and not lines[lookahead].strip():
                lookahead += 1
            if lookahead >= len(lines) or _ORDERED_ITEM.match(lines[lookahead].strip()):
                index = lookahead
                break
            answer_lines.append("")
            index += 1
            continue
        answer_lines.append(lines[index].strip())
        index += 1
    answer = " ".join(line for line in answer_lines if line)
    return (
        '<section class="packet-qa-item">'
        f"<h2><span>{number}</span>{_inline(question)}</h2>"
        f"<p>{_inline(answer)}</p></section>",
        index,
    )


def render_markdown(markdown: str, *, q_and_a: bool = False) -> tuple[str, str]:
    """Return the first-level title and safe HTML for the Markdown body."""
    lines = markdown.splitlines()
    title = "Application Packet"
    output: list[str] = []
    index = 0
    if lines and lines[0].startswith("# "):
        title = lines[0][2:].strip()
        index = 1

    while index < len(lines):
        stripped = lines[index].strip()
        if not stripped:
            index += 1
            continue

        if stripped.startswith("```"):
            language = stripped[3:].strip()
            index += 1
            code: list[str] = []
            while index < len(lines) and not lines[index].strip().startswith("```"):
                code.append(lines[index])
                index += 1
            index += 1
            class_name = (
                f' class="language-{html.escape(language)}"' if language else ""
            )
            output.append(
                f"<pre><code{class_name}>{html.escape(chr(10).join(code))}</code></pre>"
            )
            continue

        if stripped.startswith("## "):
            output.append(f"<h2>{_inline(stripped[3:])}</h2>")
            index += 1
            continue
        if stripped.startswith("### "):
            output.append(f"<h3>{_inline(stripped[4:])}</h3>")
            index += 1
            continue

        if (
            stripped.startswith("|")
            and index + 1 < len(lines)
            and _is_table_separator(lines[index + 1])
        ):
            table, index = _render_table(lines, index)
            output.append(table)
            continue

        if q_and_a:
            rendered = _render_qa(lines, index)
            if rendered is not None:
                item, index = rendered
                output.append(item)
                continue

        if stripped.startswith("- "):
            items: list[str] = []
            while index < len(lines) and lines[index].strip().startswith("- "):
                items.append(lines[index].strip()[2:])
                index += 1
            output.append(
                "<ul>"
                + "".join(f"<li>{_inline(item)}</li>" for item in items)
                + "</ul>"
            )
            continue

        ordered = _ORDERED_ITEM.match(stripped)
        if ordered is not None:
            start = ordered.group(1)
            items: list[str] = []
            while index < len(lines):
                item_match = _ORDERED_ITEM.match(lines[index].strip())
                if item_match is None:
                    break
                items.append(item_match.group(2))
                index += 1
            output.append(
                f'<ol start="{start}">'
                + "".join(f"<li>{_inline(item)}</li>" for item in items)
                + "</ol>"
            )
            continue

        paragraph = [stripped]
        index += 1
        while index < len(lines) and not _starts_block(lines, index):
            paragraph.append(lines[index].strip())
            index += 1
        output.append(f"<p>{_inline(' '.join(paragraph))}</p>")

    return title, "\n".join(output)


def render_packet_page(
    source_path: Path,
    *,
    stylesheet_href: str,
    home_href: str,
    raw_href: str,
) -> str:
    """Render one packet source file as a complete HTML page."""
    markdown = source_path.read_text(encoding="utf-8")
    title, document_html = render_markdown(
        markdown, q_and_a=source_path.name == "judge_q_and_a.md"
    )
    description = DOCUMENT_DESCRIPTIONS.get(
        source_path.name, "A supporting document for Variant Time Machine."
    )
    escaped_title = html.escape(title)
    escaped_home = html.escape(home_href, quote=True)
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="description" content="{html.escape(description, quote=True)}">
    <title>{escaped_title} | Variant Time Machine</title>
    <link rel="stylesheet" href="{html.escape(stylesheet_href, quote=True)}">
  </head>
  <body class="packet-site">
    <a class="packet-skip-link" href="#document">Skip to document</a>
    <header class="packet-header">
      <nav class="packet-nav" aria-label="Document navigation">
        <a class="packet-wordmark" href="{escaped_home}">Variant Time Machine</a>
        <a class="packet-back" href="{escaped_home}">Back to packet</a>
      </nav>
      <div class="packet-heading">
        <p>Application packet</p>
        <h1>{escaped_title}</h1>
        <span>{html.escape(description)}</span>
      </div>
    </header>
    <main id="document" class="packet-shell">
      <article class="packet-document">
        {document_html}
      </article>
      <aside class="packet-actions" aria-label="Document actions">
        <strong>Original source</strong>
        <p>Download the plain Markdown version of this document.</p>
        <a href="{html.escape(raw_href, quote=True)}">Download Markdown</a>
      </aside>
    </main>
    <footer class="packet-footer">
      <p>Variant Time Machine</p>
      <p>Historical ClinVar research. Not medical advice.</p>
    </footer>
  </body>
</html>
"""
