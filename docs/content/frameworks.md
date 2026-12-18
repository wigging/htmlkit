# Web frameworks

htmlkit does not depend on a web framework. Any framework that can return a string or bytes can return an htmlkit page: build the element, then pass `str(page)` or `page.encode()` to the response. For dynamic page updates without a full page reload, see the [htmx syntax](htmx.html) discussion.

## FastAPI

In a FastAPI web application, use htmlkit instead of Jinja templates for HTML responses. An htmlkit element can be passed directly to the `HTMLResponse` as demonstrated below.

```python
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from htmlkit import html, body, h1, p

app = FastAPI()


@app.get("/", response_class=HTMLResponse)
def index():
    page = html(body(h1("Hello"), p("Built with htmlkit.")))
    return HTMLResponse(page)
```

## Starlette

Starlette's `HTMLResponse` is the same class that FastAPI uses, so it also accepts an element directly:

```python
from starlette.applications import Starlette
from starlette.responses import HTMLResponse
from starlette.routing import Route

from htmlkit import body, h1, html, p


async def index(request):
    page = html(body(h1("Hello"), p("Built with htmlkit.")))
    return HTMLResponse(page)


app = Starlette(routes=[Route("/", index)])
```

## Flask

Return the rendered string from a view:

```python
from flask import Flask

from htmlkit import body, h1, html, p

app = Flask(__name__)


@app.get("/")
def index():
    page = html(body(h1("Hello"), p("Built with htmlkit.")))
    return str(page)
```

## Quart

Quart views return the rendered string in the same way:

```python
from quart import Quart

from htmlkit import body, h1, html, p

app = Quart(__name__)


@app.get("/")
async def index():
    page = html(body(h1("Hello"), p("Built with htmlkit.")))
    return str(page)
```

## Django

Pass the rendered string to `HttpResponse`:

```python
from django.http import HttpResponse

from htmlkit import body, h1, html, p


def index(request):
    page = html(body(h1("Hello"), p("Built with htmlkit.")))
    return HttpResponse(str(page))
```

To use an element in a Django template, pass it in the context and apply the `safe` filter, as described in [trusted HTML](trusted-html.html).
