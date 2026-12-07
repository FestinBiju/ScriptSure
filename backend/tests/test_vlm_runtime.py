import base64
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from PIL import Image

from app.config import Settings
from app.vlm.contracts import Scan
from app.vlm.runtime import (
    BudgetExhausted,
    InvalidResponse,
    OllamaClient,
    VLMError,
    WorkBudget,
    local_endpoint,
)

MODEL = "qwen3-vl:8b-instruct-q4_K_M"
LOCK = {"model": MODEL, "digest": "a" * 64, "runtime_version": "0.40.21"}


@pytest.fixture
def service():
    state = {
        "cloud": True,
        "digest": "a" * 64,
        "done": "stop",
        "calls": [],
        "content": json.dumps({"complete": True, "regions": []}),
        "redirect": False,
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.respond()

        def do_POST(self):
            self.respond()

        def respond(self):
            data = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            payload = json.loads(data) if data else None
            state["calls"].append((self.path, payload))
            result = {
                "/api/status": {"cloud": {"disabled": state["cloud"]}},
                "/api/version": {"version": "0.40.21"},
                "/api/tags": {"models": [{"name": MODEL, "digest": state["digest"]}]},
                "/api/show": {"capabilities": ["vision", "completion"]},
                "/api/chat": {
                    "model": MODEL,
                    "done": True,
                    "done_reason": state["done"],
                    "message": {"content": state["content"]},
                },
            }[self.path]
            if state["redirect"]:
                self.send_response(307)
                self.send_header("Location", "https://example.invalid/private")
                self.end_headers()
                return
            encoded = json.dumps(result).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield state, Settings(vlm_url=f"http://127.0.0.1:{server.server_port}")
    server.shutdown()
    server.server_close()
    thread.join()


@pytest.mark.parametrize(
    "url",
    [
        "https://ollama.com",
        "http://localhost:11435",
        "http://127.0.0.1.evil.test:80",
        "http://0.0.0.0:11435",
        "http://127.0.0.1:80/api",
        "http://user:secret@127.0.0.1:80",
        "http://127.0.0.1:80?target=cloud",
    ],
)
def test_remote_ambiguous_and_credentialed_endpoints_are_rejected(url):
    with pytest.raises(ValueError):
        local_endpoint(url)


def test_client_uses_local_image_bytes_and_ignores_proxy_environment(service, monkeypatch):
    state, settings = service
    monkeypatch.setenv("HTTP_PROXY", "http://example.invalid:80")
    monkeypatch.setenv("HTTPS_PROXY", "http://example.invalid:80")
    client = OllamaClient(settings, lock=LOCK)
    result = client.infer([Image.new("RGB", (20, 20))], "Inspect image", Scan, WorkBudget(settings))
    assert result.complete
    request = next(body for path, body in state["calls"] if path == "/api/chat")
    assert "tools" not in request and request["format"] == Scan.model_json_schema()
    assert base64.b64decode(request["messages"][1]["images"][0]).startswith(b"\x89PNG")


@pytest.mark.parametrize("changed", ["cloud", "digest"])
def test_cloud_or_identity_change_blocks_images_before_transmission(service, changed):
    state, settings = service
    client = OllamaClient(settings, lock=LOCK)
    state[changed] = False if changed == "cloud" else "b" * 64
    with pytest.raises(VLMError):
        client.infer([Image.new("RGB", (20, 20))], "private", Scan, WorkBudget(settings))
    assert not any(path == "/api/chat" for path, _ in state["calls"])


def test_redirect_cannot_forward_document_to_another_endpoint(service):
    state, settings = service
    client = OllamaClient(settings, lock=LOCK)
    state["redirect"] = True
    with pytest.raises(VLMError, match="redirect"):
        client.infer([Image.new("RGB", (20, 20))], "private", Scan, WorkBudget(settings))
    assert not any(path == "/api/chat" for path, _ in state["calls"])


@pytest.mark.parametrize(
    "content,stop",
    [
        ("{}", "stop"),
        ("not JSON", "stop"),
        (json.dumps({"complete": True, "regions": []}), "length"),
    ],
)
def test_malformed_or_truncated_response_is_not_success(service, content, stop):
    state, settings = service
    state.update(content=content, done=stop)
    client = OllamaClient(settings, lock=LOCK)
    with pytest.raises(InvalidResponse):
        client.infer([Image.new("RGB", (20, 20))], "inspect", Scan, WorkBudget(settings))


def test_work_budget_accounts_for_calls_and_pixels_before_inference():
    budget = WorkBudget(Settings(vlm_max_calls=1, vlm_max_work_pixels=400))
    budget.reserve([Image.new("RGB", (20, 20))])
    with pytest.raises(BudgetExhausted):
        budget.reserve([Image.new("RGB", (1, 1))])
    assert budget.exhausted and budget.calls == 1 and budget.pixels == 400
