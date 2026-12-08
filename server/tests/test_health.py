"""/api/health answers both GET and HEAD.

Uptime monitors (UptimeRobot by default) probe with HEAD; a GET-only route
answers 405 and the monitor reports the site down. Drives app.main.app as an
ASGI callable, like test_security_headers, so routing is actually exercised.
"""

import asyncio


def _request(method, path):
    import app.main

    messages = []

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        messages.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    }
    asyncio.run(app.main.app(scope, receive, send))
    start = next(m for m in messages if m["type"] == "http.response.start")
    body = b"".join(
        m.get("body", b"") for m in messages if m["type"] == "http.response.body"
    )
    return start["status"], body


def test_health_get_returns_ok():
    status, body = _request("GET", "/api/health")
    assert status == 200
    assert body == b'{"status":"ok"}'


def test_health_head_returns_200():
    # Status only: the HEAD body is stripped by uvicorn at the protocol
    # layer, which an in-process ASGI call never reaches.
    status, _ = _request("HEAD", "/api/health")
    assert status == 200


def test_schema_operation_ids_are_unique():
    # A multi-method route (api_route with GET and HEAD) gives every method the
    # same operation id; FastAPI only warns, so assert it here.
    import app.main

    ids = [
        op["operationId"]
        for item in app.main.app.openapi()["paths"].values()
        for op in item.values()
    ]
    assert len(ids) == len(set(ids))
