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
  features:
    - navigation.sections
    - content.code.copy
markdown_extensions:
  - tables
  - pymdownx.highlight
  - pymdownx.superfences:
      custom_fences:
        - name: mermaid
          class: mermaid
          format: !!python/name:pymdownx.superfences.fence_code_format
"""


def write_site_config(analysis: RepoAnalysis, output_dir: Path) -> Path:
    """Write mkdocs.yml into the output folder and return its path."""
    config_path = output_dir / "mkdocs.yml"
    config_path.write_text(render_site_config(analysis), encoding="utf-8")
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