"""Token handling and error mapping, with a local server standing in for Vinted."""

import base64
import json
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest

import vinted.api as api

pytestmark = pytest.mark.anyio


def _jwt(exp: float) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).decode().rstrip("=")
    return f"h.{body}.s"


@pytest.fixture
async def transport(monkeypatch):
    """The real client against a local server. A route is (status, body) or a
    callable taking the request headers; a dict body goes out as JSON."""
    state = {"tokens": 0, "routes": {}}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = self.path.split("?")[0]
            cookie = None
            if path == "/":
                state["tokens"] += 1
                cookie = f"access_token_web={_jwt(time.time() + 86400)}-{state['tokens']}; Path=/"
                status, body = 200, "<html>"
            else:
                answer = state["routes"].get(path, (404, {"code": "NOT_FOUND"}))
                status, body = answer(self.headers) if callable(answer) else answer
            is_json = isinstance(body, dict)
            data = (json.dumps(body) if is_json else body).encode()
            self.send_response(status)
            self.send_header("content-type", "application/json" if is_json else "text/html")
            self.send_header("content-length", str(len(data)))
            if cookie:
                self.send_header("set-cookie", cookie)
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    client = api.new_client()
    monkeypatch.setattr(api, "client", client)
    monkeypatch.setattr(api, "_tokens", {})
    monkeypatch.setitem(api.SITES, "at", {**api.SITES["at"], "web": base, "api": base})
    # only api's own sleep: curl_cffi needs the real one
    monkeypatch.setattr(api, "asyncio", SimpleNamespace(sleep=_no_sleep))
    yield state
    await client.close()
    server.shutdown()
    server.server_close()


async def _no_sleep(_):
    return None


def test_expiry_reads_the_jwt():
    assert api._expiry(_jwt(1234)) == 1234
    assert api._expiry("garbage") > time.time()


async def test_token_is_sent_with_locale(transport):
    seen = {}

    def items(headers):
        seen.update({name.lower(): value for name, value in headers.items()})
        return 200, {"items": []}
    transport["routes"]["/svc-catalogue/items"] = items
    await api.get_json("/svc-catalogue/items", {"search_text": "x"})
    assert seen["authorization"].startswith("Bearer h.") and seen["locale"] == "en-AT"
    await api.get_json("/svc-catalogue/items")
    assert transport["tokens"] == 1  # reused, not fetched per request


async def test_forbidden_json_renews_the_token_once(transport):
    answers = iter([(403, {"code": "FORBIDDEN"}), (200, {"ok": 1})])
    transport["routes"]["/x"] = lambda r: next(answers)
    assert await api.get_json("/x") == {"ok": 1}
    assert transport["tokens"] == 2


async def test_bot_block_is_reported_not_retried(transport):
    transport["routes"]["/x"] = (403, "<html>blocked</html>")
    with pytest.raises(api.UpstreamError, match="bot protection"):
        await api.get_json("/x")


async def test_server_errors_are_retried_then_reported(transport):
    calls = []
    transport["routes"]["/x"] = lambda r: calls.append(1) or (503, "")
    with pytest.raises(api.UpstreamError, match="their side"):
        await api.get_json("/x")
    assert len(calls) == api.MAX_RETRIES + 1


async def test_bad_request_names_the_reason(transport):
    transport["routes"]["/x"] = (400, {"message": "Invalid request parameters."})
    with pytest.raises(api.UpstreamError, match="Invalid request parameters"):
        await api.get_json("/x")


async def test_unreachable_host_is_reported(transport, monkeypatch):
    await api.token("at")
    with socket.socket() as unused:  # bound but not listening, so it refuses
        unused.bind(("127.0.0.1", 0))
        dead = f"http://127.0.0.1:{unused.getsockname()[1]}"
        monkeypatch.setitem(api.SITES, "at", {**api.SITES["at"], "api": dead})
        with pytest.raises(api.UpstreamError, match="Could not reach Vinted"):
            await api.get_json("/x")
