"""Write mkdocs.yml: the website settings and the sidebar, built from the analysis. No AI.

MkDocs does not allow its config file inside the folder with the pages, so the pages live in
<output>/docs and mkdocs.yml sits next to that folder.
"""

import json
from pathlib import Path, PurePosixPath

from repomentor.analysis import RepoAnalysis
from repomentor.pages import has_page, page_file

DOCS_DIR = "docs"

SETTINGS = """\
docs_dir: docs
theme:
  name: material
  palette:
    scheme: default
    primary: white
    accent: indigo
  features:
    - navigation.sections
    - navigation.top
    - content.code.copy
extra_css:
  - stylesheets/extra.css
markdown_extensions:
  - admonition
  - pymdownx.details
  - tables
  - pymdownx.highlight
  - pymdownx.superfences:
      custom_fences:
        - name: mermaid
          class: mermaid
          format: !!python/name:pymdownx.superfences.fence_code_format
"""

STYLESHEET = """\
/* Written by RepoMentor. Plain flat colors from the Material theme: no gradients, no emojis. */

.md-grid { max-width: 66rem; }

.md-typeset { font-size: 0.8rem; line-height: 1.6; }
.md-typeset h1 { font-size: 1.6em; font-weight: 600; margin-bottom: 0.6em; }
.md-typeset h2 { font-size: 1.25em; font-weight: 600; margin: 1.8em 0 0.6em; }
.md-typeset h3 { font-size: 1.05em; margin: 1.4em 0 0.5em; }

/* Small facts (language, lines, role) at the top of a file page. */
.rm-chip {
  display: inline-block;
  margin: 0 0.4rem 0.4rem 0;
  padding: 0.1rem 0.65rem;
  border-radius: 1rem;
  background: var(--md-code-bg-color);
  font-size: 0.75rem;
}

/* Key numbers on the overview page. */
.rm-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr));
  gap: 0.75rem;
  margin: 1rem 0;
}
.rm-stat {
  padding: 0.7rem 0.9rem;
  border: 1px solid var(--md-default-fg-color--lightest);
  border-radius: 0.5rem;
}
.rm-stat strong {
  display: block;
  font-size: 1.4rem;
  line-height: 1.3;
  color: var(--md-default-fg-color);
}
.rm-stat span { font-size: 0.75rem; color: var(--md-default-fg-color--light); }

/* Collapsible groups, snippets and findings. */
.md-typeset details,
.md-typeset .admonition { margin: 0.8em 0; font-size: 0.78rem; border-radius: 0.4rem; }
.md-typeset details > summary,
.md-typeset .admonition-title { font-weight: 600; }

/* Code and tables. */
.md-typeset pre > code { font-size: 0.75em; line-height: 1.5; }
.md-typeset table:not([class]) { font-size: 0.75rem; width: 100%; }
.md-typeset table:not([class]) tbody tr:nth-child(even) { background: var(--md-code-bg-color); }
.md-typeset table:not([class]) th { font-weight: 600; }
"""


def write_site_config(analysis: RepoAnalysis, output_dir: Path) -> Path:
    """Write mkdocs.yml and the stylesheet into the output folder. Returns the path of mkdocs.yml."""
    config_path = output_dir / "mkdocs.yml"
    config_path.write_text(render_site_config(analysis), encoding="utf-8")

    stylesheet_path = output_dir / DOCS_DIR / "stylesheets" / "extra.css"
    stylesheet_path.parent.mkdir(parents=True, exist_ok=True)
    stylesheet_path.write_text(STYLESHEET, encoding="utf-8")
    return config_path


def render_site_config(analysis: RepoAnalysis) -> str:
    """Return the text of mkdocs.yml: site name, theme and the sidebar."""
    return f"site_name: {quote(analysis.name)}\n{SETTINGS}{render_nav(analysis)}"


def render_nav(analysis: RepoAnalysis) -> str:
    """Return the nav section: Overview, Learning roadmap (if any), Files, and the file tree."""
    lines = ["nav:", f"  - {quote('Overview')}: {quote('index.md')}"]
    if analysis.roadmap:
        lines.append(f"  - {quote('Learning roadmap')}: {quote('roadmap.md')}")
    lines.append(f"  - {quote('Files')}: {quote('files.md')}")

    tree: dict = {}
    for file in analysis.files:
        if has_page(analysis, file.path):
            node = tree
            *folders, name = PurePosixPath(file.path).parts
            for folder in folders:
                node = node.setdefault(folder, {})
            node[name] = page_file(file.path)

    if tree:
        lines.append(f"  - {quote('File pages')}:")
        lines += render_tree(tree, depth=3)
    return "\n".join(lines) + "\n"


def render_tree(tree: dict, depth: int) -> list[str]:
    """Return nav lines for a folder tree: folders first, then files, each in alphabetical order."""
    indent = " " * (depth * 2)
    lines: list[str] = []
    for name in sorted(tree, key=lambda key: (not isinstance(tree[key], dict), key)):
        if isinstance(tree[name], dict):
            lines.append(f"{indent}- {quote(name)}:")
            lines += render_tree(tree[name], depth + 2)
        else:
            lines.append(f"{indent}- {quote(name)}: {quote(tree[name])}")
    return lines


def quote(text: str) -> str:
    """Write a text as a double-quoted YAML value. JSON strings are valid YAML, so odd names are safe."""
    return json.dumps(text, ensure_ascii=False)