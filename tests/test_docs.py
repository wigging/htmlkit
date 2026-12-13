"""Check the Markdown documentation build and the package docstring examples."""

import doctest
import re
import shutil
import subprocess
import sys
from pathlib import Path

import htmlkit


def test_build_docs(tmp_path: Path) -> None:
    """Build separate HTML pages with Markdown content and working link targets."""
    docs = Path(__file__).resolve().parents[1] / "docs"
    for name in ("build.py", "layout.py"):
        shutil.copy(docs / name, tmp_path / name)
    content = tmp_path / "content"
    content.mkdir()
    (content / "index.md").write_text("# Home\n\n[Elements](elements.html)\n", encoding="utf-8")
    (content / "elements.md").write_text(
        '# Elements\n\n```python\np("A < B & C")\n```\n', encoding="utf-8"
    )

    subprocess.run([sys.executable, str(tmp_path / "build.py")], check=True)

    home = (tmp_path / "index.html").read_text(encoding="utf-8")
    elements = (tmp_path / "elements.html").read_text(encoding="utf-8")
    assert home.startswith("<!doctype html>")
    metadata = set()
    for filename, page, url in (
        ("index.html", home, "https://gavinw.me/htmlkit/"),
        ("elements.html", elements, "https://gavinw.me/htmlkit/elements.html"),
    ):
        head = page.partition("</head>")[0]
        for rel, size in (("icon", "32x32"), ("apple-touch-icon", "180x180")):
            (icon,) = re.findall(rf'<link\b[^>]* rel="{rel}"[^>]*>', head)
            assert f'sizes="{size}"' in icon
            (href,) = re.findall(r' href="([^"]+)"', icon)
            assert (docs / href).is_file()

        tags = re.findall(r"<meta\b[^>]*>", head)
        (title,) = re.findall(r"<title>(.*?)</title>", head)
        (description,) = re.findall(r'<meta name="description" content="([^"]*)">', head)
        metadata.add((title, description))
        assert title
        assert description
        assert '<meta name="twitter:card" content="summary_large_image">' in tags
        for prop, value in {
            "og:title": title,
            "og:description": description,
            "og:site_name": "htmlkit",
            "og:type": "website",
            "og:url": url,
            "og:image": "https://gavinw.me/htmlkit/static/opengraph2400x1260.jpg",
        }.items():
            assert any(
                f'property="{prop}"' in tag and f'content="{value}"' in tag for tag in tags
            ), prop

        sidebar = page.split("<aside", 1)[1].split("</aside>", 1)[0]
        assert 'aria-label="Navigation"' in sidebar
        assert 'href="index.html"' in sidebar
        assert 'href="elements.html"' in sidebar
        current = re.findall(r'<a [^>]*aria-current="page"[^>]*>', sidebar)
        assert len(current) == 1
        assert f'href="{filename}"' in current[0]
    assert len(metadata) == 1
    assert "<h1>Home</h1>" in home
    assert '<a href="elements.html">Elements</a>' in home
    assert "<h1>Elements</h1>" in elements
    assert '<pre><code class="language-python">' in elements
    assert "A &lt; B &amp; C" in elements
    assert '<link rel="alternate" type="text/markdown" href="elements.md">' in elements


def test_build_llms(tmp_path: Path) -> None:
    """Write a Markdown index and a single file of the guides for coding agents."""
    docs = Path(__file__).resolve().parents[1] / "docs"
    for name in ("build.py", "layout.py"):
        shutil.copy(docs / name, tmp_path / name)
    content = tmp_path / "content"
    content.mkdir()
    for name in ("elements", "index", "benchmarks", "unlisted"):
        (content / f"{name}.md").write_text(f"# About {name}\n\nText & more.\n", encoding="utf-8")

    subprocess.run([sys.executable, str(tmp_path / "build.py")], check=True)

    index = (tmp_path / "llms.txt").read_text(encoding="utf-8")
    assert index.startswith("# htmlkit\n\n> Write HTML in Python.")
    guides, _, optional = index.partition("## Optional")
    overview = "- [Overview](https://gavinw.me/htmlkit/index.md): "
    elements = "- [Elements and content](https://gavinw.me/htmlkit/elements.md): "
    assert "## Guides" in guides
    assert guides.index(overview) < guides.index(elements)
    assert "- [Benchmarks](https://gavinw.me/htmlkit/benchmarks.md): " in optional
    assert "unlisted" not in index and "agent-guidance.md" not in index
    assert (tmp_path / "llms-full.txt").read_text(encoding="utf-8") == (
        "# About index\n\nText & more.\n\n# About elements\n\nText & more.\n"
    )
    assert (tmp_path / "unlisted.html").is_file()


def test_pages_listed() -> None:
    """List every guide in the navigation, which is also the source of llms.txt."""
    docs = Path(__file__).resolve().parents[1] / "docs"
    layout = (docs / "layout.py").read_text(encoding="utf-8")
    for source in (docs / "content").glob("*.md"):
        assert f'"{source.stem}.html"' in layout


def test_docstring_examples() -> None:
    """Run the examples in the package docstring."""
    results = doctest.testmod(htmlkit)
    assert results.attempted >= 6
    assert results.failed == 0
