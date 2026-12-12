"""Build docs/content/*.md into docs/*.html with `uv run docs/build.py`.

The build also writes llms.txt, an index of the Markdown pages for coding agents,
and llms-full.txt, which holds the guides in one file.
"""

from pathlib import Path

from layout import PAGES, SITE_URL, base_layout
from markdown_it import MarkdownIt

from htmlkit import Fragment, Raw

# Listed last in llms.txt and left out of llms-full.txt: an agent writing htmlkit code
# does not need them, and the benchmark tables are as long as every guide combined.
_OPTIONAL = {"examples.html", "benchmarks.html"}


def build_docs() -> None:
    """Render each Markdown file inside the shared HTML layout."""
    docs_dir = Path(__file__).parent
    markdown = MarkdownIt("commonmark", {"html": False}).enable("table")
    sources: dict[str, str] = {}

    for source in sorted((docs_dir / "content").glob("*.md")):
        text = source.read_text(encoding="utf-8")
        content = Fragment(Raw(markdown.render(text)))
        destination = docs_dir / source.with_suffix(".html").name
        page = base_layout(content, destination.name)
        destination.write_text(str(page), encoding="utf-8")
        sources[destination.name] = text

    guides: list[str] = []
    optional: list[str] = []
    full: list[str] = []
    for label, name, summary in PAGES:
        if name not in sources:
            continue
        entry = f"- [{label}]({SITE_URL}{name.removesuffix('.html')}.md): {summary}"
        if name in _OPTIONAL:
            optional.append(entry)
        else:
            guides.append(entry)
            full.append(sources[name].strip())

    index = (
        "# htmlkit\n\n"
        "> Write HTML in Python. htmlkit builds HTML from Python objects instead of a "
        "template language such as Jinja. It requires Python 3.14 or newer.\n\n"
        f"Each guide is a Markdown page, and [llms-full.txt]({SITE_URL}llms-full.txt) "
        "holds all of them in one file.\n\n"
        "## Guides\n\n" + "\n".join(guides) + "\n"
    )
    if optional:
        index += "\n## Optional\n\n" + "\n".join(optional) + "\n"
    (docs_dir / "llms.txt").write_text(index, encoding="utf-8")
    (docs_dir / "llms-full.txt").write_text("\n\n".join(full) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build_docs()
