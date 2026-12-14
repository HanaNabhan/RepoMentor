"""Build one Markdown page per file from the analysis. Facts and checked AI results only, no AI calls.

Each page shows what the file does, its core snippets with real line numbers, and its code review.
"""

import re
import shutil
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from repomentor.analysis import Finding, RepoAnalysis, Snippet
from repomentor.scanner import FileInfo
from repomentor.summarizer import ROLE_TITLES

PAGES_DIR = "file-pages"


def has_page(analysis: RepoAnalysis, path: str) -> bool:
    """A file gets a page when it has an AI summary."""
    return path in analysis.file_summaries


def page_file(path: str) -> str:
    """Return where a file's page lives inside the docs folder, for example file-pages/src/app.py.md.

    A name that starts with a dot gets the prefix "dot-" instead. MkDocs skips hidden files, and
    GitHub Pages uploads no hidden files, so a page under .github or .devcontainer would be lost.
    """
    parts = [f"dot-{part[1:]}" if part.startswith(".") else part for part in PurePosixPath(path).parts]
    return f"{PAGES_DIR}/{'/'.join(parts)}.md"


def page_link(path: str) -> str:
    """Return the link to a file's page, relative to the docs folder (for index.md, files.md, roadmap.md)."""
    return quote(page_file(path))


def write_file_pages(analysis: RepoAnalysis, output_dir: Path) -> int:
    """Write one page per summarized file into the file-pages folder of the docs folder. Old pages are removed first."""
    shutil.rmtree(output_dir / PAGES_DIR, ignore_errors=True)

    count = 0
    for file in analysis.files:
        if not has_page(analysis, file.path):
            continue
        page_path = output_dir / page_file(file.path)
        page_path.parent.mkdir(parents=True, exist_ok=True)
        page_path.write_text(render_file_page(analysis, file), encoding="utf-8")
        count += 1
    return count


def render_file_page(analysis: RepoAnalysis, file: FileInfo) -> str:
    """Return the Markdown text of one file page."""
    summary = analysis.file_summaries[file.path]
    back_link = "../" * len(PurePosixPath(file.path).parts) + "files.md"

    lines = [
        f"# `{file.path}`",
        "",
        f"[Back to all files]({back_link})",
        "",
        f"- **Language:** {file.language}",
        f"- **Lines:** {file.lines:,}",
        f"- **Role:** {ROLE_TITLES.get(summary.role, summary.role)}",
        "",
        "## What this file does",
        "",
        summary.summary.strip(),
    ]
    if file.path in analysis.unparsed_files:
        lines += ["", f"> {unparsed_note(file.path)}"]

    lines += ["", "## Core code", ""]
    lines += render_snippets(file, analysis.snippets.get(file.path, []))

    lines += ["", "## Code review", ""]
    lines += render_review(analysis.reviews.get(file.path), file)

    return "\n".join(lines) + "\n"


def unparsed_note(path: str) -> str:
    """Explain honestly why framework detection skipped this file."""
    if path.endswith((".py", ".ipynb")):
        return "Python could not parse this file. It may be a syntax error, or syntax that is newer than the Python RepoMentor runs on."
    return "This file could not be parsed for framework detection."


def render_snippets(file: FileInfo, snippets: list[Snippet]) -> list[str]:
    """Return the Markdown lines for the core snippets of one file."""
    if not snippets:
        return ["No core snippets were selected for this file."]

    language = PurePosixPath(file.path).suffix.lstrip(".")
    lines: list[str] = []
    for snippet in snippets:
        lines += [
            f"### {snippet.label} (lines {snippet.start_line} to {snippet.end_line})",
            "",
            code_block(snippet.text.splitlines(), snippet.start_line, language),
            "",
        ]
    return lines[:-1]


def render_review(findings: list[Finding] | None, file: FileInfo) -> list[str]:
    """Return the Markdown lines for the review of one file.

    None means the file was not reviewed. An empty list means it was reviewed and nothing was found.
    """
    if findings is None:
        return ["Not reviewed. Notebooks are not reviewed yet, or the review step did not finish."]
    if not findings:
        return ["No changes suggested. The automatic review found nothing to report."]

    language = PurePosixPath(file.path).suffix.lstrip(".")
    lines: list[str] = []
    for finding in findings:
        lines += [
            f"**Line {finding.line}: {finding.kind}, {finding.severity} severity**",
            "",
            code_block([finding.code.rstrip()], finding.line, language),
            "",
            finding.explanation,
            "",
        ]
    return lines[:-1]


def code_block(lines: list[str], first_line: int, language: str) -> str:
    """Return a fenced code block with real line numbers in front of each line.

    The fence is longer than any run of backticks inside the code, so the code cannot break the page.
    """
    width = len(str(first_line + len(lines) - 1))
    numbered = "\n".join(
        f"{number:>{width}}  {line}".rstrip() for number, line in enumerate(lines, start=first_line)
    )
    longest = max((len(run) for run in re.findall(r"`+", numbered)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}{language}\n{numbered}\n{fence}"