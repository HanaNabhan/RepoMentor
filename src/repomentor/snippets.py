"""Ask the AI where the core code of each file is, then cut the real code out of the file.

The AI only returns line ranges and labels. The snippet text always comes from the file itself,
never from the AI, and it is cut from the same text the AI saw, so the line numbers always match.
"""

from dataclasses import dataclass, field
from pathlib import Path

from repomentor.ai_client import AIError, ask_json, number_lines
from repomentor.analysis import Snippet
from repomentor.scanner import FileInfo, is_code_language
from repomentor.summarizer import INSTRUCTIONS, make_batches

MAX_SNIPPETS_PER_FILE = 3
MAX_SNIPPET_LINES = 40  # what we ask the AI for
MAX_ACCEPTED_LINES = 80  # what we accept: the AI often returns whole methods that are longer than asked

SCHEMA = {
    "type": "object",
    "properties": {
        "files": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "The file path, exactly as written."},
                    "snippets": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "label": {"type": "string", "description": "2 to 5 words, for example: route definition."},
                                "start_line": {"type": "integer", "description": "First line of the snippet."},
                                "end_line": {"type": "integer", "description": "Last line of the snippet."},
                            },
                            "required": ["label", "start_line", "end_line"],
                        },
                    },
                },
                "required": ["path", "snippets"],
            },
        },
    },
    "required": ["files"],
}


@dataclass
class SnippetResult:
    """The snippets found so far, and whether every batch finished."""

    snippets: dict[str, list[Snippet]] = field(default_factory=dict)
    complete: bool = True


def find_snippets(repo_name: str, repo_path: Path, files: list[FileInfo]) -> SnippetResult:
    """Find core snippets for every non-empty code file. If the AI fails, return what was finished so far.

    Notebooks are skipped: the AI sees only their code cells, so its line numbers would not match the file.
    """
    code_files = [
        file
        for file in files
        if is_code_language(file.language) and file.lines > 0 and Path(file.path).suffix != ".ipynb"
    ]
    batches = make_batches(repo_path, code_files)
    result = SnippetResult()

    for number, batch in enumerate(batches, start=1):
        print(f"Finding core snippets: batch {number} of {len(batches)}")
        try:
            answer = ask_json(build_prompt(repo_name, batch), SCHEMA, INSTRUCTIONS)
        except AIError as error:
            print(f"AI step stopped: {error}")
            print("Finished batches are cached. Run the same command again to continue.")
            result.complete = False
            break
        result.snippets.update(check_answer(answer, batch))

    return result


def build_prompt(repo_name: str, batch: list[tuple[str, str]]) -> str:
    """Write the request: the task, then every file with numbered lines."""
    task = (
        f"For each of the {len(batch)} files below, pick the core code a new developer should read first, "
        "for example the framework setup, the main logic, a training loop or a route definition. "
        "Give each snippet a short label and its first and last line number, using the line numbers shown. "
        f"Give at most {MAX_SNIPPETS_PER_FILE} snippets per file and at most {MAX_SNIPPET_LINES} lines per snippet. "
        "Give no snippets for trivial files, such as an empty package file or a file that only holds constants."
    )
    parts = [f"Repository: {repo_name}", task]
    for path, text in batch:
        parts.append(f"=== File: {path} ===\n{number_lines(text)}")
    return "\n\n".join(parts)


def check_answer(answer: dict, batch: list[tuple[str, str]]) -> dict[str, list[Snippet]]:
    """Keep only valid ranges in files that were sent, and cut the real text from the file."""
    texts = dict(batch)
    snippets: dict[str, list[Snippet]] = {}

    for item in answer.get("files", []):
        path = item.get("path")
        if path not in texts:
            continue

        lines = texts[path].splitlines()
        kept: list[Snippet] = []
        for raw in item.get("snippets", []):
            label = str(raw.get("label", "")).strip()
            start, end = raw.get("start_line"), raw.get("end_line")
            if not label or not isinstance(start, int) or not isinstance(end, int):
                continue
            if not 1 <= start <= end <= len(lines) or end - start + 1 > MAX_ACCEPTED_LINES:
                continue

            text = "\n".join(lines[start - 1 : end])
            if text.strip():
                kept.append(Snippet(label, start, end, text))
            if len(kept) == MAX_SNIPPETS_PER_FILE:
                break

        if kept:
            snippets[path] = kept

    return snippets