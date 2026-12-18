"""HTML document layout, metadata, navigation, and other site-wide elements."""

from importlib.metadata import version

from htmlkit import (
    Element,
    Fragment,
    Raw,
    a,
    aside,
    body,
    button,
    dialog,
    div,
    footer,
    h4,
    h5,
    head,
    html,
    i,
    img,
    link,
    main,
    meta,
    nav,
    script,
    title,
)

SITE_URL = "https://gavinw.me/htmlkit/"

# Each page's navigation label, file name, and one-line summary for llms.txt.
PAGES = (
    ("Overview", "index.html", "Installation and a first page"),
    (
        "Elements and content",
        "elements.html",
        "Attribute names, children, escaping, updating an element, available tags, and errors",
    ),
    (
        "Lists and fragments",
        "lists-and-fragments.html",
        "`repeat()`, `each` placeholders, nested loops, and `Fragment`",
    ),
    (
        "Trusted HTML",
        "trusted-html.html",
        "`Raw`, the `__html__()` protocol, MarkupSafe, Jinja, and Django",
    ),
    (
        "Components and typing",
        "components.html",
        "Components as functions, type annotations, and import styles",
    ),
    (
        "Rendered objects",
        "objects.html",
        "Immutability, bytes, equality, hashing, copying, and pickling",
    ),
    (
        "Web frameworks",
        "frameworks.html",
        "Returning a page from FastAPI, Starlette, Flask, Quart, and Django",
    ),
    ("htmx syntax", "htmx.html", "Attributes for htmx, hyperscript, and Alpine.js"),
    (
        "Agent guidance",
        "agent-guidance.html",
        "Rules to give a coding agent, and differences from htpy, FastHTML, and dominate",
    ),
    ("Code examples", "examples.html", "The example projects in the repository"),
    ("Benchmarks", "benchmarks.html", "Rendering times compared with Jinja templates"),
)


def navigation(current_page: str) -> Element:
    """Build the sidebar navigation with its current page link marked."""
    page_links = [
        a(
            href=href,
            class_="nav-link justify-content-start text-wrap",
            aria_current="page" if href == current_page else None,
        )(label)
        for label, href, _ in PAGES
    ]
    return aside(class_="col-12 md:col-3 md:sticky-top align-self-start")(
        div(
            class_="d-flex align-items-center justify-content-between ps-4 pb-4 mb-2 border-bottom"
        )(
            h4(class_="d-flex align-items-center gap-3 mb-0")(
                img(
                    src="https://raw.githubusercontent.com/wigging/htmlkit/main/assets/icon.webp",
                    alt="htmlkit icon",
                    width=400,
                    height=400,
                    style="width: auto; height: 1.2em",
                ),
                "htmlkit",
            ),
            button(
                type="button",
                class_="btn-icon navbar-toggler md:d-none",
                data_bs_toggle="drawer",
                data_bs_target="#sidebar",
                aria_controls="sidebar",
                aria_label="Open navigation",
            )(i(class_="bi bi-list fs-xl", aria_hidden="true")),
        ),
        dialog(
            id="sidebar",
            class_="md:drawer drawer-end",
            tabindex="-1",
            aria_labelledby="sidebar-label",
        )(
            div(class_="drawer-header")(
                h5(class_="drawer-title", id="sidebar-label")("htmlkit"),
                button(
                    type="button",
                    class_="btn-close",
                    data_bs_dismiss="drawer",
                    aria_label="Close",
                ),
            ),
            div(class_="drawer-body")(
                nav(class_="nav flex-column w-100", aria_label="Navigation")(
                    *page_links,
                    a(
                        href="https://github.com/wigging/htmlkit",
                        class_="nav-link justify-content-start text-wrap",
                    )(i(class_="bi bi-github"), "GitHub"),
                ),
            ),
        ),
    )


def base_layout(content: Fragment, current_page: str) -> Element:
    """Build a documentation page around the sidebar navigation and content."""
    page_url = SITE_URL if current_page == "index.html" else SITE_URL + current_page
    page_title = "htmlkit: Write HTML in Python"
    description = (
        "Write HTML in Python instead of Jinja templates. Use htmlkit for everything "
        "from a static page to a full web app."
    )

    page = html(lang="en")(
        head(
            meta(charset="utf-8"),
            meta(name="viewport", content="width=device-width, initial-scale=1"),
            title(page_title),
            link(rel="icon", type="image/png", sizes="32x32", href="static/favicon.png"),
            link(rel="apple-touch-icon", sizes="180x180", href="static/apple-touch-icon.png"),
            link(
                rel="alternate",
                type="text/markdown",
                href=current_page.removesuffix(".html") + ".md",
            ),
            meta(name="description", content=description),
            meta(property="og:title", content=page_title),
            meta(property="og:description", content=description),
            meta(property="og:site_name", content="htmlkit"),
            meta(name="twitter:card", content="summary_large_image"),
            meta(property="og:type", content="website"),
            meta(property="og:url", content=page_url),
            meta(property="og:image", content=f"{SITE_URL}static/opengraph2400x1260.jpg"),
            meta(property="og:image:type", content="image/jpeg"),
            meta(property="og:image:width", content=2400),
            meta(property="og:image:height", content=1260),
            meta(
                property="og:image:alt",
                content="htmlkit: Write HTML in Python. Neon cyan and magenta angle brackets.",
            ),
            link(
                rel="stylesheet",
                href="https://cdn.jsdelivr.net/npm/bootstrap@6.0.0-alpha.2/dist/css/bootstrap.min.css",
                integrity="sha384-MKn5NWVBEuQXJE7TSKSgPUmMiSCmVTfCsR+VSSeQpHnoyJQZZFn/kBn+Ht5jZDPQ",
                crossorigin="anonymous",
            ),
            link(
                rel="stylesheet",
                href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.13.2/font/bootstrap-icons.min.css",
                integrity="sha384-nWN3KqaaVcbEsCjLSV+2jMjh62Iny/+mN3srM8TZeM8N6aj7eDl5wwYggjAJ4/sJ",
                crossorigin="anonymous",
            ),
            link(
                rel="stylesheet",
                href="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.12.0/styles/atom-one-light.min.css",
                media="(prefers-color-scheme: light)",
            ),
            link(
                rel="stylesheet",
                href="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.12.0/styles/atom-one-dark.min.css",
                media="(prefers-color-scheme: dark)",
            ),
            link(rel="stylesheet", href="static/styles.css"),
            script(
                src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.12.0/highlight.min.js"
            ),
        ),
        body(
            div(class_="container py-7")(
                div(class_="row gy-7 md:gx-12")(
                    navigation(current_page),
                    main(class_="col-12 md:col-9")(
                        content,
                        footer(class_="text-center my-12 fs-sm fg-secondary")(
                            f"htmlkit v{version('htmlkit')}"
                        ),
                    ),
                ),
            ),
            script(Raw("hljs.highlightAll();")),
            script(
                type="module",
                src="https://cdn.jsdelivr.net/npm/bootstrap@6.0.0-alpha.2/dist/js/bootstrap.bundle.min.js",
                integrity="sha384-+PW0IDVGGwmpaBQvcXY+W0BcpHpITFB3dSfSoGvDdHtLbrLpSbpGcvtQRM/BJpz+",
                crossorigin="anonymous",
            ),
        ),
    )

    return page
