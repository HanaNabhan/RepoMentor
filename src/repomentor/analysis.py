"""Collect everything RepoMentor knows about a repository into one record, and save it as JSON.
"""

import json
from dataclasses import asdict, dataclass, field
from importlib.metadata import version
from pathlib import Path

from repomentor.detector import DetectionResult, Framework
from repomentor.scanner import FileInfo, ScanResult


@dataclass
class LanguageTotal:
    """File and line counts for one language."""

    language: str
    files: int
    lines: int


@dataclass
class FileSummary:
    """What the AI says one file does."""

    role: str
    summary: str


@dataclass
class KeyFile:
    """A file a newcomer should read first, and why."""

    path: str
    why: str


@dataclass
class RepoSummary:
    """What the AI says the whole repository does."""

    purpose: str
    how_it_works: str
    key_files: list[KeyFile]


@dataclass
class RoadmapStep:
    """One thing to learn, why it matters in this repository, and the files where it appears."""

    topic: str
    why: str
    files: list[str]


@dataclass
class Snippet:
    """A piece of real code from a file. The AI picks the line range; the text is cut from the file."""

    label: str
    start_line: int
    end_line: int
    text: str


@dataclass
class Finding:
    """One review finding. It points to a real line; the AI's claim about that line was checked."""

    line: int
    code: str
    kind: str  # "issue" or "improvement"
    severity: str  # "low", "medium" or "high"
    explanation: str


@dataclass
class RepoAnalysis:
    """All facts collected about a repository."""

    repomentor_version: str
    name: str
    source: str
    total_files: int
    total_lines: int
    skipped_files: int
    languages: list[LanguageTotal]
    frameworks: list[Framework]
    unparsed_files: list[str]
    files: list[FileInfo]
    file_summaries: dict[str, FileSummary] = field(default_factory=dict)
    repo_summary: RepoSummary | None = None
    roadmap: list[RoadmapStep] | None = None
    snippets: dict[str, list[Snippet]] = field(default_factory=dict)
    reviews: dict[str, list[Finding]] = field(default_factory=dict)


def build_analysis(repo: str, repo_path: Path, scan: ScanResult, detection: DetectionResult) -> RepoAnalysis:
    """Combine the scan and detection results into one record."""
    source = repo if repo.startswith("https://") else str(repo_path)
    return RepoAnalysis(
        repomentor_version=version("RepoMentor"),
        name=repo_path.name,
        source=source,
        total_files=len(scan.files),
        total_lines=sum(file.lines for file in scan.files),
        skipped_files=scan.skipped,
        languages=[LanguageTotal(*total) for total in scan.language_totals()],
        frameworks=detection.frameworks,
        unparsed_files=detection.unparsed_files,
        files=scan.files,
    )


def save_analysis(analysis: RepoAnalysis, path: Path) -> None:
    """Write the analysis as readable JSON. The same repository always gives the same file."""
    text = json.dumps(asdict(analysis), indent=2, ensure_ascii=False)
    path.write_text(text + "\n", encoding="utf-8")