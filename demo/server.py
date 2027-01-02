"""Answers the browser's requests with the real Beton. Runs inside the visitor's browser."""

import asyncio
import os
import re
from pathlib import Path
from urllib.parse import unquote

import anyio.to_thread
import js
from journal import fill
from pyodide.ffi import to_js

HERE = Path(__file__).parent
LINK = re.compile(rb'((?:href|src|action|data-day|data-move|hx-[a-z]+)="|--own-hand: url\()/(?!/)')


async def run_here(function, *args, **_options):
    return function(*args)


def start(home: str, theme: str, view: str):
    """Fill the journal and open Beton. Its pages get addresses that start with home."""
    os.environ["BETON_DATA_DIR"] = str(HERE / "data")
    fill(HERE / "data", HERE / "photos", theme, view)
    anyio.to_thread.run_sync = run_here  # browsers have no threads
    from beton.app import app

    # every page gets the same clock as Python
    clock = f"<script>daysBack = {js.daysBack}</script><script src='{home}../clock.js'></script>"

    async def answer(method, path, query, headers, body):
        known = [(name, value.replace(home, "/")) for name, value in headers.to_py()]
        status, sent, content = await ask(app, method, path, query, known, body.to_bytes())
        if any(name == "content-type" and "text/html" in value for name, value in sent):
            content = LINK.sub(rb"\1" + home.encode(), content)
            content = content.replace(b"<head>", b"<head>" + clock.encode(), 1)
        sent = [
            [name, home + value[1:] if value.startswith("/") else value] for name, value in sent
        ]
        return to_js([status, sent, content])

    return answer


async def ask(app, method: str, path: str, query: str, headers: list, body: bytes):
    """Send one request to the app, the way a server would."""
    known = {name.lower(): value for name, value in headers}
    known |= {"host": "localhost", "origin": "http://localhost", "content-length": str(len(body))}
    scope = {
        "type": "http",
        "http_version": "1.1",
        "scheme": "http",
        "method": method,
        "path": unquote(path),
        "query_string": query.encode(),
        "headers": [(name.encode(), value.encode()) for name, value in known.items()],
        "server": ("localhost", 80),
    }
    asked, started, parts = False, {}, []

    async def receive():
        nonlocal asked
        if asked:
            await asyncio.Event().wait()  # nobody hangs up
        asked = True
        return {"type": "http.request", "body": body}

    async def send(message):
        if message["type"] == "http.response.start":
            started.update(message)
        else:
            parts.append(message.get("body", b""))

    await app(scope, receive, send)
    sent = [[name.decode(), value.decode()] for name, value in started["headers"]]
    return started["status"], sent, b"".join(parts)
