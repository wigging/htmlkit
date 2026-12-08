"""Web app that uses htmx to trigger a GET response for random quotes.

Run with the following command:
uv run fastapi dev examples/fastapi-htmx/app.py
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from index import index_page
from quotes import random_quote

app = FastAPI()

app.mount(
    "/static",
    StaticFiles(directory=Path(__file__).with_name("static")),
    name="static",
)


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    """Return the index page."""
    return HTMLResponse(index_page())


@app.get("/quotes", response_class=HTMLResponse)
async def quotes() -> HTMLResponse:
    """Return a random quote as an HTML fragment."""
    return HTMLResponse(random_quote())
