"""Correlation and security headers must be present on error responses too.

The logging middleware previously re-raised before applying headers, so
exactly the responses most in need of tracing and hardening -- unhandled
server errors -- were emitted without any of them.

These exercise the handler directly rather than through `TestClient`, which
would require an HTTP test dependency the project does not install.
"""

import asyncio
import json

from starlette.requests import Request

from app.main import _apply_response_headers, _from_another_site, app, unhandled_exception_handler

SECURITY_HEADERS = (
    "X-Content-Type-Options",
    "X-Frame-Options",
    "Referrer-Policy",
)


def _request(path: str, request_id: str | None = None) -> Request:
    request = Request(
        {
            "type": "http",
            "method": "GET",
            "path": path,
            "headers": [],
            "query_string": b"",
            "state": {},
        }
    )
    if request_id is not None:
        request.state.request_id = request_id
    return request


def test_unhandled_error_response_carries_security_headers():
    request = _request("/api/v1/dashboard/snapshot", request_id="known-id")

    response = asyncio.run(
        unhandled_exception_handler(request, RuntimeError("probe failure"))
    )

    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == "known-id"
    assert response.headers["Cache-Control"] == "no-store"
    for header in SECURITY_HEADERS:
        assert header in response.headers


def test_unhandled_error_response_does_not_leak_exception_text():
    request = _request("/api/v1/dashboard/snapshot")

    response = asyncio.run(
        unhandled_exception_handler(request, RuntimeError("secret internal detail"))
    )
    payload = json.loads(response.body)

    assert payload["detail"] == "Internal server error"
    assert "secret internal detail" not in response.body.decode()
    # A correlation id is still issued when the middleware never ran.
    assert payload["request_id"]


def test_non_api_paths_are_not_marked_no_store():
    request = _request("/")
    response = asyncio.run(unhandled_exception_handler(request, RuntimeError("boom")))

    assert "Cache-Control" not in response.headers
    for header in SECURITY_HEADERS:
        assert header in response.headers


def test_apply_response_headers_sets_cache_control_only_for_api_paths():
    from starlette.responses import JSONResponse

    api_response = JSONResponse(content={})
    _apply_response_headers(api_response, _request("/api/v1/health"), "id-1")
    root_response = JSONResponse(content={})
    _apply_response_headers(root_response, _request("/"), "id-2")

    assert api_response.headers["Cache-Control"] == "no-store"
    assert api_response.headers["X-Request-ID"] == "id-1"
    assert "Cache-Control" not in root_response.headers
    assert root_response.headers["X-Request-ID"] == "id-2"


def _drive_asgi(path: str) -> tuple[int, dict[str, str], bytes]:
    """Send one request through the real middleware stack.

    Proves handler registration and request-state propagation, which calling
    the handler directly cannot. `TestClient` would need an HTTP test
    dependency this project does not install.
    """
    messages: list[dict] = []

    async def receive() -> dict:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict) -> None:
        messages.append(message)

    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.1"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "root_path": "",
        "query_string": b"",
        "headers": [],
        "client": ("test", 1),
        "server": ("test", 80),
    }

    async def run() -> None:
        try:
            await app(scope, receive, send)
        except RuntimeError:
            # ServerErrorMiddleware always re-raises after sending its response.
            pass

    asyncio.run(run())

    start = next(m for m in messages if m["type"] == "http.response.start")
    headers = {
        key.decode().lower(): value.decode() for key, value in start["headers"]
    }
    body = b"".join(
        m.get("body", b"") for m in messages if m["type"] == "http.response.body"
    )
    return start["status"], headers, body


def test_asgi_error_response_carries_headers_end_to_end(monkeypatch):
    def _explode() -> None:
        raise RuntimeError("probe failure")

    monkeypatch.setattr("app.api.health._database", _explode)

    status, headers, body = _drive_asgi("/api/v1/health")

    assert status == 500
    assert headers["x-request-id"]
    assert headers["cache-control"] == "no-store"
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "no-referrer"
    assert b"probe failure" not in body


def test_asgi_successful_response_carries_headers_end_to_end():
    status, headers, _ = _drive_asgi("/")

    assert status == 200
    assert headers["x-request-id"]
    assert headers["x-content-type-options"] == "nosniff"
    assert "cache-control" not in headers


def _write(headers: dict[str, str], method: str = "POST") -> bool:
    raw = [(key.lower().encode(), value.encode()) for key, value in headers.items()]
    scope = {"type": "http", "method": method, "path": "/", "headers": raw, "query_string": b""}
    return _from_another_site(Request(scope))


def test_other_sites_cannot_make_a_browser_change_anything():
    host = {"Host": "wgdss:8443"}
    assert not _write({**host, "Origin": "https://wgdss:8443"})
    assert not _write({"Host": "localhost:5173", "Origin": "http://localhost:5173"})
    assert not _write(host)  # a tool, not a browser
    assert _write({**host, "Origin": "https://evil.example"})
    assert _write({**host, "Origin": "null"})
    assert _write({**host, "Sec-Fetch-Site": "cross-site"})
    assert not _write({**host, "Sec-Fetch-Site": "cross-site"}, "GET")
