"""Token handling and error mapping, with httpx answering from a mock transport."""

import base64
import json
import time

import httpx
import pytest

import vinted.api as api

pytestmark = pytest.mark.anyio


def _jwt(exp: float) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).decode().rstrip("=")
    return f"h.{body}.s"


@pytest.fixture
async def transport(monkeypatch):
    state = {"tokens": 0, "routes": {}}

    def handler(request: httpx.Request):
        if request.url.host == "www.vinted.at" and request.url.path == "/":
            state["tokens"] += 1
            return httpx.Response(200, text="<html>", headers={
                "set-cookie": f"access_token_web={_jwt(time.time() + 86400)}-{state['tokens']}; "
                              f"Domain=.vinted.at; Path=/"})
        answer = state["routes"].get(request.url.path)
        if answer is None:
            return httpx.Response(404, json={"code": "NOT_FOUND"})
        return answer(request) if callable(answer) else answer

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(api, "client", client)
    monkeypatch.setattr(api, "_tokens", {})
    monkeypatch.setattr(api.asyncio, "sleep", _no_sleep)
    yield state
    await client.aclose()


async def _no_sleep(_):
    return None


def test_expiry_reads_the_jwt():
    assert api._expiry(_jwt(1234)) == 1234
    assert api._expiry("garbage") > time.time()


async def test_token_is_sent_with_locale(transport):
    seen = {}

    def items(request):
        seen.update(request.headers)
        return httpx.Response(200, json={"items": []})
    transport["routes"]["/svc-catalogue/items"] = items
    await api.get_json("/svc-catalogue/items", {"search_text": "x"})
    assert seen["authorization"].startswith("Bearer h.") and seen["locale"] == "en-AT"
    await api.get_json("/svc-catalogue/items")
    assert transport["tokens"] == 1  # reused, not fetched per request


async def test_forbidden_json_renews_the_token_once(transport):
    answers = iter([httpx.Response(403, json={"code": "FORBIDDEN"}), httpx.Response(200, json={"ok": 1})])
    transport["routes"]["/x"] = lambda r: next(answers)
    assert await api.get_json("/x") == {"ok": 1}
    assert transport["tokens"] == 2


async def test_bot_block_is_reported_not_retried(transport):
    transport["routes"]["/x"] = httpx.Response(403, text="<html>blocked</html>",
                                              headers={"content-type": "text/html"})
    with pytest.raises(api.UpstreamError, match="bot protection"):
        await api.get_json("/x")


async def test_server_errors_are_retried_then_reported(transport):
    calls = []
    transport["routes"]["/x"] = lambda r: calls.append(1) or httpx.Response(503)
    with pytest.raises(api.UpstreamError, match="their side"):
        await api.get_json("/x")
    assert len(calls) == api.MAX_RETRIES + 1


async def test_bad_request_names_the_reason(transport):
    transport["routes"]["/x"] = httpx.Response(400, json={"message": "Invalid request parameters."})
    with pytest.raises(api.UpstreamError, match="Invalid request parameters"):
        await api.get_json("/x")
