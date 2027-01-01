# RepoMentor
> **Next version:** an agentic rebuild is being planned in [RepoMentor-agents](https://github.com/HanaNabhan/RepoMentor-agents).
RepoMentor analyzes any GitHub repository and explains it the way a senior engineer would on a new developer's first day: what the project does, how it is organized, which frameworks it uses, and what each file is for.

It collects facts with plain code first, then asks an AI model to explain them, and checks every answer against the real files before writing anything.

**Live demo:** [RepoMentor documenting its own repository](https://hananabhan.github.io/RepoMentor/)

**Status:** early development, version 0.1.0. The command-line tool, the learning roadmap, core snippets, code review and the website all work end to end. The website is rebuilt and published automatically on every push. See [Release plan](#release-plan).

---

## Contents

- [What it produces](#what-it-produces)
- [How it works](#how-it-works)
- [Installation](#installation)
- [Usage](#usage)
- [Output files](#output-files)
- [Website and automation](#website-and-automation)
- [Design principles](#design-principles)
- [Project structure](#project-structure)
- [Release plan](#release-plan)

---

## What it produces

| Feature | What you get | Uses AI | Status |
|---|---|---|---|
| Repository scan | Every useful file with its language and line count; junk folders, lock files and binaries skipped | No | Available |
| Framework detection | Frameworks and tools found in dependency files, imports and config files, each with the file and line that proves it | No | Available |
| Problems found without AI | Libraries imported but never declared, files that could not be parsed | No | Available |
| File summaries | What each code file does, grouped by role (core, tests, utilities, and so on) | Yes | Available |
| Repository summary | What the project is, how it works, and which files to read first | Yes | Available |
| Learning roadmap | What to learn, in order, to understand the repository, with the files where each topic appears | Yes | Available |
| Core snippets | Up to three key pieces of code per file, cut from the real file with line numbers, never generated | Yes | Available |
| Code review and probable issues | Findings that each point to a real line and quote the code on it | Yes | Available |
| One page per file | Explanation, core snippets and review for every summarized file | No | Available |
| Website | All pages built with MkDocs (Material theme, plain white styling), with a sidebar that mirrors the repository tree, summary cards, and collapsible groups, snippets and findings | No | Available |
| Automatic publishing | A GitHub Action rebuilds the site and publishes it to GitHub Pages on every push | Yes, cached | Available |

### How the code review is checked

The AI lists findings; it never decides that a file is good. A finding is kept only if its line exists and the code the AI quoted is really on that line. A file with no kept findings is shown as "No changes suggested". RepoMentor can check what the AI reports, but it cannot find problems the AI misses. Snippets and review do not cover notebooks yet.

---

## How it works

```mermaid
flowchart TD
    A["RepoMentor command<br/>cli.py reads arguments"] --> B["fetcher.py<br/>clone the repository or use a local folder"]
    B --> C["scanner.py<br/>files, languages, line counts"]
    C --> D["detector.py<br/>frameworks with evidence"]
    D --> E{"--no-ai?"}
    E -- "no" --> F["summarizer.py<br/>file summaries, then a repository summary"]
    F --> R["roadmap.py<br/>learning roadmap"]
    R --> S["snippets.py<br/>core snippets cut from real lines"]
    S --> V["review.py<br/>findings checked against real lines"]
    E -- "yes" --> P
    V --> P["pages.py and site.py<br/>one page per file, sidebar, mkdocs.yml"]
    P --> G["Output folder<br/>analysis.json, docs, mkdocs.yml"]
    G --> W["mkdocs build<br/>static website"]

    classDef facts fill:#E1F5EE,stroke:#0F6E56,color:#085041
    classDef ai fill:#EEEDFE,stroke:#534AB7,color:#3C3489
    class B,C,D,P facts
    class F,R,S,V ai
```

Green steps use ordinary code and always run. Purple steps call the AI, one after the other, and each needs the one before it. If the AI fails, for example because the daily quota is used up, the facts and the pages built from them are still written, and a rerun continues from the cache.

### One AI request, step by step

Every AI call goes through a single function, `ask_json`, which checks a disk cache before contacting Gemini:

```mermaid
flowchart TD
    A["Batch of files<br/>each line numbered"] --> B["ask_json<br/>SHA-256 key of the whole request"]
    B --> C{"Same request<br/>answered before?"}
    C -- "yes" --> D["Saved answer<br/>no request sent"]
    C -- "no" --> E["request_json<br/>send, retry on rate limits"]
    E --> F["Gemini API<br/>JSON shaped by a schema"]
    F --> G["Save answer to the cache"]
    D --> H["check_answer<br/>keep only files that were sent"]
    G --> H
```

Because the cache key includes the file contents, the prompt and the model name, an unchanged repository costs no requests on the second run, and a change to one file only re-sends the batch that contains it.

---

## Installation

### Requirements

- Python 3.10 or newer
- Git
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey) (the free tier is enough to start)

### Steps

Windows (Command Prompt):

```cmd
git clone https://github.com/HanaNabhan/RepoMentor.git
cd RepoMentor
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -e ".[docs]"
```

macOS and Linux:

```bash
git clone https://github.com/HanaNabhan/RepoMentor.git
cd RepoMentor
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[docs]"
```

The `docs` extra installs MkDocs and the Material theme, which are only needed to build the website. For the command-line tool alone, use `python -m pip install -e .`.

### Set the API key

The key is read from an environment variable and never stored in the project.

Windows (then restart your terminal or editor):

```cmd
setx GEMINI_API_KEY "your-key"
```

macOS and Linux (add the line to your shell profile to keep it):

```bash
export GEMINI_API_KEY="your-key"
```

Check the installation:

```cmd
RepoMentor --version
```

---

## Usage

```cmd
RepoMentor https://github.com/pallets/flask
```

Example output:

```
Cloning https://github.com/pallets/flask
Repository ready: C:\Users\you\.repomentor\repos\pallets\flask
Scanned 230 files, skipped 6
Language              Files    Lines
Python                   83    18392
reStructuredText         79    14648
...

Category          Framework       Found in
CLI               Click           pyproject.toml
Library           Jinja           pyproject.toml
Library           Werkzeug        pyproject.toml
Testing           pytest          pyproject.toml
Tooling           GitHub Actions  .github/workflows/lock.yaml

Summarizing files: batch 1 of 9
...
Summarizing the repository
Building the learning roadmap
Finding core snippets: batch 1 of 9
...
Reviewing code: batch 1 of 9
...
AI: 29 requests, 0 from cache

Wrote repomentor-output\analysis.json
Wrote repomentor-output\docs\index.md
Wrote repomentor-output\docs\files.md
Wrote 107 file pages in repomentor-output\docs\file-pages
Wrote repomentor-output\docs\roadmap.md
Wrote repomentor-output\mkdocs.yml
Build the website: mkdocs build --strict -f repomentor-output\mkdocs.yml
```

### View the website

```cmd
mkdocs serve -f repomentor-output\mkdocs.yml
```

Open http://127.0.0.1:8000. To build the static files instead, run `mkdocs build --strict -f repomentor-output\mkdocs.yml`; the site is written to `repomentor-output\site`.

### Options

| Option | Description | Default |
|---|---|---|
| `repo` | A GitHub URL such as `https://github.com/owner/name`, or a path to a local folder | required |
| `--output FOLDER` | Where to write the results | `repomentor-output` |
| `--no-ai` | Skip all AI steps and write only the facts (the website is still built from them) | off |
| `--version` | Print the version and exit | |

### Environment variables

| Variable | Purpose | Default |
|---|---|---|
| `GEMINI_API_KEY` | Your Gemini API key | required for AI steps |
| `REPOMENTOR_MODEL` | The Gemini model to use | `gemini-3.5-flash-lite` |

### Exit codes

| Code | Meaning |
|---|---|
| `0` | Everything finished |
| `1` | An error, or the AI step stopped before finishing (the facts are still written; run the same command again to continue from the cache) |

### Examples

```cmd
:: Analyze a local project without using AI
RepoMentor C:\path\to\project --no-ai

:: Write the results somewhere else
RepoMentor https://github.com/pallets/flask --output flask-docs

:: Use a different Gemini model for this terminal session
set REPOMENTOR_MODEL=gemini-3.5-flash
RepoMentor https://github.com/pallets/flask
```

---

## Output files

```
repomentor-output/
  analysis.json     all collected facts and AI results, in one file
  mkdocs.yml        website settings and sidebar
  docs/
    index.md        overview page: summary, languages, frameworks, things to check, structure
    files.md        every file grouped by role, with what it does
    roadmap.md      the learning roadmap
    file-pages/     one page per summarized file, in the same folder tree as the repository
    stylesheets/    the site's stylesheet, written by RepoMentor
  site/             the built website (created by mkdocs build)
```

A path part that starts with a dot, such as `.github`, is written as `dot-github` in the page address. MkDocs skips hidden names, and GitHub Pages does not publish them. The sidebar still shows the real name.

`analysis.json` is the single source of truth: every page is built from it, and the AI steps read from it. It contains no timestamp, so the same repository always produces the same file.

| Field | Content |
|---|---|
| `name`, `source` | Repository name and where it came from |
| `total_files`, `total_lines`, `skipped_files` | Size of the repository |
| `languages` | Files and lines per language |
| `frameworks` | Each framework with its category, how it was found, and the file and line |
| `unparsed_files` | Files that could not be read for imports |
| `files` | Every scanned file with its language and line count |
| `file_summaries` | AI summary and role for each code file |
| `repo_summary` | AI purpose, how it works, and key files |
| `roadmap` | Ordered learning steps, each with a topic, a reason and verified file paths |
| `snippets` | Per file: label, start line, end line and the real code text |
| `reviews` | Per file: findings with line, real code, kind, severity and explanation. An empty list means reviewed with nothing found; a missing file was not reviewed |

Cloned repositories and AI answers are cached in your user folder, under `.repomentor`, outside the project.

---

## Website and automation

The website is static: RepoMentor writes Markdown, MkDocs turns it into HTML, and GitHub Pages hosts the files. No server runs when someone visits it, and the API key is never exposed to visitors.

The workflow in [`.github/workflows/docs.yml`](.github/workflows/docs.yml) runs on every push to `main` and from the Actions tab. It installs RepoMentor, runs it on the repository itself, builds the site with `mkdocs build --strict` and publishes it.

```mermaid
flowchart LR
    A["Push to main"] --> B["Restore the AI cache"]
    B --> C["RepoMentor analyzes<br/>the repository"]
    C --> D["Save the AI cache<br/>even if the step failed"]
    D --> E["mkdocs build --strict"]
    E --> F["Publish to<br/>GitHub Pages"]
```

- **Cache:** the AI cache is kept between runs, so only changed files cost requests.
- **Incomplete AI step:** the run fails and nothing is published, so the last good site stays online. The progress is saved, and re-running the workflow continues from it.

One-time setup on GitHub:

1. Open Settings, then Pages, and set Source to **GitHub Actions**.
2. Open Settings, then Secrets and variables, then Actions, and add a repository secret named `GEMINI_API_KEY`.

---

## Design principles

```mermaid
flowchart LR
    A["Code collects facts<br/>files, lines, frameworks, imports"] --> B["AI explains the facts<br/>summaries, roadmap, review"]
    B --> C["Code checks the AI<br/>paths and lines must be real"]
    C --> D["Pages<br/>built from verified data only"]
```

1. **Facts before AI.** Everything that can be measured is measured with ordinary code, and the AI is given those facts instead of guessing them.
2. **Never trust, always check.** Every file path or line number the AI returns is checked against the scan. Anything invented is dropped.
3. **Real code only.** Snippets are cut from the actual files by RepoMentor; the AI only chooses which lines.
4. **Pay once.** Answers are cached by the exact request, so repeated runs and automated runs only pay for what changed.
5. **Fail safely.** An AI failure never loses the facts, and a rerun continues where it stopped.

---

## Project structure

```
RepoMentor/
  pyproject.toml          package settings, dependencies and the RepoMentor command
  .github/workflows/
    docs.yml              builds and publishes the website on every push
  src/repomentor/
    cli.py                command-line entry point; runs the steps in order
    fetcher.py            clones a GitHub URL or uses a local folder
    scanner.py            lists files, languages and line counts; skips junk
    detector.py           detects frameworks from dependency files, imports and config files
    analysis.py           the data records and analysis.json
    overview.py           builds index.md, files.md and roadmap.md
    summarizer.py         AI file and repository summaries
    roadmap.py            AI learning roadmap, with file paths checked
    snippets.py           AI picks line ranges; the code is cut from the real file
    review.py             AI findings, kept only when the line and quoted code are real
    pages.py              builds one page per file
    site.py               writes mkdocs.yml, the sidebar and the stylesheet
    ai_client.py          the only place that talks to Gemini
    ai_cache.py           saves AI answers on disk
```

How the modules depend on each other (an arrow means "imports"):

```mermaid
flowchart LR
    cli --> fetcher
    cli --> scanner
    cli --> detector
    cli --> analysis
    cli --> summarizer
    cli --> roadmap
    cli --> snippets
    cli --> review
    cli --> overview
    cli --> pages
    cli --> site
    cli --> ai_client
    detector --> scanner
    analysis --> scanner
    analysis --> detector
    summarizer --> analysis
    summarizer --> ai_client
    summarizer --> scanner
    roadmap --> analysis
    roadmap --> ai_client
    roadmap --> summarizer
    snippets --> analysis
    snippets --> ai_client
    snippets --> scanner
    snippets --> summarizer
    review --> analysis
    review --> ai_client
    review --> scanner
    review --> snippets
    review --> summarizer
    pages --> analysis
    pages --> scanner
    pages --> summarizer
    overview --> analysis
    overview --> detector
    overview --> scanner
    overview --> summarizer
    overview --> pages
    site --> analysis
    site --> pages
    ai_client --> ai_cache
```

Every arrow points one way, with no cycles. Switching to another AI provider would mean changing `ai_client.py` only.

### Dependencies

| Package | Why |
|---|---|
| `tomli` | Reads `pyproject.toml` files on Python 3.10 |
| `google-genai` | Google's official SDK for the Gemini API |
| `httpx` | Used directly to report network errors clearly |
| `mkdocs`, `mkdocs-material` | Optional `docs` extra: build the website |

Everything else comes from the Python standard library.

---

## Release plan

```mermaid
timeline
    title RepoMentor releases
    section Available
        v0.1 Foundation : Repository scanner : Framework detection with evidence : analysis.json and overview page
        v0.2 AI explanations : Gemini client with structured output : Disk cache : File and repository summaries
        v0.3 Learning : Learning roadmap : Core snippets from real lines
        v0.4 Review : Code review : Findings on real lines : One page per file
        v0.5 Website : MkDocs site : GitHub Action that publishes on every push
    section In progress
        v0.6 Visuals : Compact layout and plain styling (done) : Facts dashboard with charts : Module dependency graph
    section Planned
        v0.7 Online app : Paste a GitHub URL and get the site : Background jobs
```

| Version | Content | Status |
|---|---|---|
| v0.1 | Scanner, framework detection, `analysis.json`, overview page | Done |
| v0.2 | Gemini client, cache, file and repository summaries | Done |
| v0.3 | Learning roadmap, core snippets | Done |
| v0.4 | Code review, findings on real lines, one page per file | Done |
| v0.5 | MkDocs website, GitHub Action that regenerates and publishes it on every push | Done |
| v0.6 | Compact layout and plain styling (done), facts dashboard with charts, module dependency graph (no AI) | In progress |
| v0.7 | Online app: paste a GitHub URL and get the site (FastAPI, background jobs) | Planned |
