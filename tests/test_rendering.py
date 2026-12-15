"""Check a complete document."""

from htmlkit import body, h1, head, html, li, link, meta, ol, ul


def test_document() -> None:
    """Render a page with a doctype, head metadata, and nested lists."""
    page = html(
        head(
            meta(charset="utf-8"),
            meta(name="description", content='A & "B"'),
            link(rel="stylesheet", href="/style.css?a=1&b=2"),
        ),
        body(
            h1("Hello"),
            ul([li("A & B"), li("Steps", ol(li("First"), li("Last", value=7), start=3))]),
        ),
        lang="en",
    )
    assert str(page) == (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="description" content="A &amp; &#34;B&#34;">'
        '<link rel="stylesheet" href="/style.css?a=1&amp;b=2"></head><body><h1>Hello</h1>'
        '<ul><li>A &amp; B</li><li>Steps<ol start="3"><li>First</li><li value="7">Last</li>'
        "</ol></li></ul></body></html>"
    )
