"""Command-line entry point for RepoMentor."""

import argparse
import sys
from importlib.metadata import version
from pathlib import Path

from repomentor.ai_client import usage
from repomentor.analysis import RepoAnalysis, build_analysis, save_analysis
from repomentor.detector import DetectionResult, detect_frameworks
from repomentor.fetcher import FetchError, get_repository
from repomentor.overview import render_files_page, render_overview, render_roadmap_page
from repomentor.pages import PAGES_DIR, write_file_pages
from repomentor.roadmap import build_roadmap
from repomentor.review import review_files
from repomentor.scanner import ScanResult, scan_repository
from repomentor.site import DOCS_DIR, write_site_config
from repomentor.snippets import find_snippets
from repomentor.summarizer import summarize_files, summarize_repository

PROGRAM_NAME = "RepoMentor"
DEFAULT_OUTPUT_DIR = "repomentor-output"


def build_parser() -> argparse.ArgumentParser:
    """Create the parser that reads the command-line arguments."""
    parser = argparse.ArgumentParser(
        prog=PROGRAM_NAME,
        description="Explain a GitHub repository like a senior engineer would on your first day.",
    )
    parser.add_argument(
        "repo",
        help="GitHub repository URL or path to a local folder",
    )
    parser.add_argument(
        "--output",
        default=DEFAULT_OUTPUT_DIR,
        help=f"folder to write the results to (default: {DEFAULT_OUTPUT_DIR})",
    )
    parser.add_argument(
        "--no-ai",
        action="store_true",
        help="skip all AI steps and write only the facts",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"{PROGRAM_NAME} {version(PROGRAM_NAME)}",
    )
    return parser


def print_summary(scan: ScanResult) -> None:
    """Print the file count and a table of languages."""
    print(f"Scanned {len(scan.files)} files, skipped {scan.skipped}")
    print(f"{'Language':<20}{'Files':>7}{'Lines':>9}")
    for language, file_count, line_count in scan.language_totals():
        print(f"{language:<20}{file_count:>7}{line_count:>9}")


def print_frameworks(detection: DetectionResult) -> None:
    """Print the detected frameworks, where each was found, and any warnings."""
    print()
    if not detection.frameworks:
        print("No known frameworks detected")
    else:
        print(f"{'Category':<18}{'Framework':<16}{'Found in'}")
        for framework in detection.frameworks:
            location = framework.file if framework.line is None else f"{framework.file} line {framework.line}"
            print(f"{framework.category:<18}{framework.name:<16}{location}")

    undeclared = detection.undeclared()
    if undeclared:
        names = ", ".join(framework.name for framework in undeclared)
        print(f"Imported but not declared in any dependency file: {names}")

    if detection.unparsed_files:
        names = ", ".join(detection.unparsed_files)
        print(f"Could not parse {len(detection.unparsed_files)} file(s), skipped for detection: {names}")


STEP_NAMES = ["Repository summary", "Learning roadmap", "Core snippets", "Code review"]


def skip_steps(reason: str, first_skipped: int) -> bool:
    """Print which AI steps are skipped and why. Always returns False (the AI part did not finish)."""
    for name in STEP_NAMES[first_skipped:]:
        print(f"{name} skipped: {reason}")
    return False


def run_ai_steps(analysis: RepoAnalysis, repo_path: Path) -> bool:
    """Run the AI steps in order: file summaries, repository summary, roadmap, snippets, code review.

    Each step needs the one before it. Returns True only if every step finished.
    """
    result = summarize_files(analysis.name, repo_path, analysis.files)
    analysis.file_summaries = result.summaries
    if not result.complete:
        return skip_steps("file summaries are incomplete", 0)

    print("Summarizing the repository")
    analysis.repo_summary = summarize_repository(analysis)
    if analysis.repo_summary is None:
        return skip_steps("the repository summary is missing", 1)

    print("Building the learning roadmap")
    analysis.roadmap = build_roadmap(analysis)
    if analysis.roadmap is None:
        return skip_steps("the learning roadmap is missing", 2)

    snippet_result = find_snippets(analysis.name, repo_path, analysis.files)
    analysis.snippets = snippet_result.snippets
    if not snippet_result.complete:
        return skip_steps("core snippets are incomplete", 3)

    review_result = review_files(analysis.name, repo_path, analysis.files)
    analysis.reviews = review_result.reviews
    return review_result.complete


def write_output(analysis: RepoAnalysis, output_dir: Path) -> None:
    """Write analysis.json, mkdocs.yml and the website pages (in the docs folder) into the output folder."""
    docs_dir = output_dir / DOCS_DIR
    docs_dir.mkdir(parents=True, exist_ok=True)

    analysis_path = output_dir / "analysis.json"
    save_analysis(analysis, analysis_path)
    print(f"Wrote {analysis_path}")

    index_path = docs_dir / "index.md"
    index_path.write_text(render_overview(analysis), encoding="utf-8")
    print(f"Wrote {index_path}")

    files_path = docs_dir / "files.md"
    files_path.write_text(render_files_page(analysis), encoding="utf-8")
    print(f"Wrote {files_path}")

    page_count = write_file_pages(analysis, docs_dir)
    if page_count:
        print(f"Wrote {page_count} file pages in {docs_dir / PAGES_DIR}")

    # An old roadmap must not stay behind when this run has none.
    roadmap_path = docs_dir / "roadmap.md"
    if analysis.roadmap:
        roadmap_path.write_text(render_roadmap_page(analysis), encoding="utf-8")
        print(f"Wrote {roadmap_path}")
    else:
        roadmap_path.unlink(missing_ok=True)

    config_path = write_site_config(analysis, output_dir)
    print(f"Wrote {config_path}")
    print(f"Build the website: mkdocs build --strict -f {config_path}")


def main() -> None:
    """Run the RepoMentor command."""
    args = build_parser().parse_args()

    try:
        repo_path = get_repository(args.repo)
    except FetchError as error:
        sys.exit(f"{PROGRAM_NAME}: error: {error}")

    print(f"Repository ready: {repo_path}")
    scan = scan_repository(repo_path)
    print_summary(scan)
    detection = detect_frameworks(repo_path, scan)
    print_frameworks(detection)

    analysis = build_analysis(args.repo, repo_path, scan, detection)

    ai_complete = True
    if not args.no_ai:
        print()
        ai_complete = run_ai_steps(analysis, repo_path)
        print(f"AI: {usage.requests} requests, {usage.cache_hits} from cache")

    print()
    try:
        write_output(analysis, Path(args.output))
    except OSError as error:
        sys.exit(f"{PROGRAM_NAME}: error: could not write output: {error}")

    if not ai_complete:
        sys.exit(1)