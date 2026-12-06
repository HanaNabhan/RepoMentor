"""Ask the AI to review each file, then keep only the findings that code can prove.

The AI never decides that a file is good. It lists findings. A finding is kept only if its line exists
and the code the AI quoted really is on that line. A reviewed file with no kept findings is shown as
"No changes suggested". A file the AI left out of its answer is not reviewed at all.
"""

from dataclasses import dataclass, field
from pathlib import Path

from repomentor.ai_client import AIError, ask_json, number_lines
from repomentor.analysis import Finding
from repomentor.scanner import FileInfo
from repomentor.snippets import select_files
from repomentor.summarizer import INSTRUCTIONS, make_batches

MAX_FINDINGS_PER_FILE = 5
MIN_QUOTE_LENGTH = 4
KINDS = ("issue", "improvement")
SEVERITIES = ("low", "medium", "high")

SCHEMA = {
    "type": "object",
    "properties": {
        "files": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "The file path, exactly as written."},
                    "findings": {
                        "type": "array",
                        "description": "Real problems only. An empty list is a valid answer.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "line": {"type": "integer", "description": "The line number the finding is about."},
                                "quote": {"type": "string", "description": "The exact code of that line."},
                                "kind": {"type": "string", "enum": list(KINDS)},
                                "severity": {"type": "string", "enum": list(SEVERITIES)},
                                "explanation": {"type": "string", "description": "1 to 2 plain sentences."},
                            },
                            "required": ["line", "quote", "kind", "severity", "explanation"],
                        },
                    },
                },
                "required": ["path", "findings"],
            },
        },
    },
    "required": ["files"],
}


@dataclass
class ReviewResult:
    """The reviews finished so far, and whether every batch finished.

    A path in reviews with an empty list was reviewed and nothing was found.
    A path that is missing was not reviewed.
    """

    reviews: dict[str, list[Finding]] = field(default_factory=dict)
    complete: bool = True


def review_files(repo_name: str, repo_path: Path, files: list[FileInfo]) -> ReviewResult:
    """Review every selected file. If the AI fails, return what was finished so far."""
    batches = make_batches(repo_path, select_files(files))
    result = ReviewResult()

    for number, batch in enumerate(batches, start=1):
        print(f"Reviewing code: batch {number} of {len(batches)}")
        try:
            answer = ask_json(build_prompt(repo_name, batch), SCHEMA, INSTRUCTIONS)
        except AIError as error:
            print(f"AI step stopped: {error}")
            print("Finished batches are cached. Run the same command again to continue.")
            result.complete = False
            break
        result.reviews.update(check_answer(answer, batch))

    return result


def build_prompt(repo_name: str, batch: list[tuple[str, str]]) -> str:
    """Write the request: the rules, then every file with numbered lines."""
    task = (
        f"Review each of the {len(batch)} files below and list the findings. "
        "Report only problems you are confident are real: bugs, risky code, or a clearly better way to do it. "
        "An empty list is a valid and common answer. Do not praise, summarize or comment on style. "
        "Use kind 'issue' for a probable bug or risk and kind 'improvement' for something that could be done better. "
        "For each finding give the line number shown and copy the exact code of that line as the quote. "
        f"Give at most {MAX_FINDINGS_PER_FILE} findings per file, and explain each in 1 to 2 plain sentences. "
        "Include every file in the answer, even when it has no findings."
    )
    parts = [f"Repository: {repo_name}", task]
    for path, text in batch:
        parts.append(f"=== File: {path} ===\n{number_lines(text)}")
    return "\n\n".join(parts)


def check_answer(answer: dict, batch: list[tuple[str, str]]) -> dict[str, list[Finding]]:
    """Keep only findings whose line exists and holds the quoted code. Skip files the AI did not answer for."""
    texts = dict(batch)
    reviews: dict[str, list[Finding]] = {}

    for item in answer.get("files", []):
        path = item.get("path")
        if path not in texts or path in reviews:
            continue

        lines = texts[path].splitlines()
        findings = [finding for raw in item.get("findings", []) if (finding := check_finding(raw, lines))]
        findings.sort(key=lambda finding: (finding.kind != "issue", finding.line))
        reviews[path] = findings[:MAX_FINDINGS_PER_FILE]

    return reviews


def check_finding(raw: dict, lines: list[str]) -> Finding | None:
    """Return the finding with the real line text, or None if the claim cannot be proven."""
    line, kind, severity = raw.get("line"), raw.get("kind"), raw.get("severity")
    quote = " ".join(str(raw.get("quote", "")).split())
    explanation = str(raw.get("explanation", "")).strip()

    if not isinstance(line, int) or not 1 <= line <= len(lines):
        return None
    if kind not in KINDS or severity not in SEVERITIES or not explanation:
        return None
    if len(quote) < MIN_QUOTE_LENGTH or quote not in " ".join(lines[line - 1].split()):
        return None
    return Finding(line, lines[line - 1], kind, severity, explanation)