"""Ask the AI for a learning roadmap: what to learn, in order, to understand the repository.

One request, built from the collected facts and the AI summaries, not from the code again.
Every file path the AI returns is checked against the real scan before it is kept.
"""

from repomentor.ai_client import AIError, ask_json
from repomentor.analysis import RepoAnalysis, RoadmapStep
from repomentor.summarizer import INSTRUCTIONS

MIN_STEPS = 5
MAX_STEPS = 8
MAX_FILES_PER_STEP = 5

SCHEMA = {
    "type": "object",
    "properties": {
        "steps": {
            "type": "array",
            "description": f"{MIN_STEPS} to {MAX_STEPS} things to learn, in the order to learn them.",
            "items": {
                "type": "object",
                "properties": {
                    "topic": {"type": "string", "description": "A concept, library or technique to learn. Not a file name."},
                    "why": {"type": "string", "description": "1 to 2 sentences: why it matters for this repository."},
                    "files": {
                        "type": "array",
                        "description": f"1 to {MAX_FILES_PER_STEP} file paths where this topic appears, exactly as listed.",
                        "items": {"type": "string"},
                    },
                },
                "required": ["topic", "why", "files"],
            },
        },
    },
    "required": ["steps"],
}


def build_roadmap(analysis: RepoAnalysis) -> list[RoadmapStep] | None:
    """Ask the AI for the roadmap and keep only the verified steps. Returns None if the AI fails."""
    try:
        answer = ask_json(build_prompt(analysis), SCHEMA, INSTRUCTIONS)
    except AIError as error:
        print(f"AI step stopped: {error}")
        print("Finished steps are cached. Run the same command again to continue.")
        return None

    steps = check_steps(answer, analysis)
    if not steps:
        print("AI step stopped: Gemini returned no usable roadmap steps.")
        return None
    return steps


def build_prompt(analysis: RepoAnalysis) -> str:
    """Write the request from verified facts: purpose, languages, frameworks and file summaries."""
    languages = ", ".join(f"{total.language} ({total.lines:,} lines)" for total in analysis.languages[:6])
    frameworks = ", ".join(
        f"{framework.name} ({framework.category}"
        + (", imported but not declared in any dependency file" if framework.source == "import" else "")
        + ")"
        for framework in analysis.frameworks
    )
    summaries = "\n".join(
        f"- {path} [{summary.role}]: {' '.join(summary.summary.split())}"
        for path, summary in analysis.file_summaries.items()
    )

    task = (
        f"Write a learning roadmap for a developer who is new to this repository: {MIN_STEPS} to {MAX_STEPS} "
        "things to learn, in the order to learn them, from foundations to the most specific parts. "
        "Each topic must be something to learn, such as a concept, library or technique, not a file name. "
        "For each topic, explain why it matters for this repository and list the files where it appears. "
        "Choose files only from the file summaries below, using their paths exactly as written."
    )

    parts = [f"Repository: {analysis.name}", task]
    if analysis.repo_summary is not None:
        parts.append(f"What it does: {analysis.repo_summary.purpose}")
        parts.append(f"How it works: {analysis.repo_summary.how_it_works}")
    parts += [
        f"Languages: {languages or 'none'}",
        f"Frameworks and tools: {frameworks or 'none detected'}",
        f"File summaries:\n{summaries}",
    ]
    return "\n\n".join(parts)


def check_steps(answer: dict, analysis: RepoAnalysis) -> list[RoadmapStep]:
    """Keep steps with a topic, a reason and at least one real file. Drop duplicates and extras."""
    existing_paths = {file.path for file in analysis.files}
    steps: list[RoadmapStep] = []
    seen_topics: set[str] = set()

    for item in answer.get("steps", []):
        topic = str(item.get("topic", "")).strip()
        why = str(item.get("why", "")).strip()

        files: list[str] = []
        for path in item.get("files", []):
            if path in existing_paths and path not in files:
                files.append(path)

        if topic and why and files and topic.lower() not in seen_topics:
            seen_topics.add(topic.lower())
            steps.append(RoadmapStep(topic, why, files[:MAX_FILES_PER_STEP]))

    return steps[:MAX_STEPS]
