"""Pinned local Ollama transport. No credentials, proxies, redirects or cloud routes."""

import base64
import json
import re
import time
from io import BytesIO
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from pydantic import ValidationError

from .prompts import SYSTEM


class VLMError(RuntimeError):
    pass


class InvalidResponse(VLMError):
    pass


class BudgetExhausted(VLMError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise VLMError("The local model attempted an HTTP redirect")


def local_endpoint(value):
    try:
        url = urlsplit(value)
        valid = (
            url.scheme == "http"
            and url.hostname in {"127.0.0.1", "::1"}
            and url.port is not None
            and not url.username
            and not url.password
            and not url.query
            and not url.fragment
            and url.path in {"", "/"}
        )
    except ValueError:
        valid = False
    if not valid:
        raise ValueError("VLM_URL must be an explicit HTTP loopback IP and port")
    return value.rstrip("/")


class WorkBudget:
    def __init__(self, settings):
        self.settings = settings
        self.started = time.monotonic()
        self.calls = self.pixels = 0
        self.exhausted = False

    def reserve(self, images):
        pixels = sum(image.width * image.height for image in images)
        remaining = self.settings.vlm_max_seconds - (time.monotonic() - self.started)
        if (
            remaining <= 0
            or self.calls >= self.settings.vlm_max_calls
            or self.pixels + pixels > self.settings.vlm_max_work_pixels
        ):
            self.exhausted = True
            raise BudgetExhausted("The page inference budget was reached")
        self.calls += 1
        self.pixels += pixels
        return min(remaining, self.settings.vlm_request_seconds)


class OllamaClient:
    def __init__(self, settings, *, lock=None, opener=None):
        self.settings = settings
        self.url = local_endpoint(settings.vlm_url)
        try:
            self.lock = lock if lock is not None else json.loads(settings.vlm_lock.read_text())
            self.model = self.lock["model"]
            self.digest = self.lock["digest"].removeprefix("sha256:")
            self.version = self.lock["runtime_version"]
            if not re.fullmatch(r"qwen3-vl:(?:4|8)b-instruct-q4_K_M", self.model):
                raise ValueError("Unsupported local model")
            if not re.fullmatch(r"[a-f0-9]{64}", self.digest):
                raise ValueError("Unpinned model")
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise VLMError(
                "A valid local VLM model lock is required; run model provisioning"
            ) from exc
        self.opener = opener or build_opener(ProxyHandler({}), NoRedirect())
        self.verify()

    def request(self, path, payload=None, timeout=10):
        if path not in {
            "/api/status",
            "/api/version",
            "/api/tags",
            "/api/show",
            "/api/ps",
            "/api/chat",
        }:
            raise VLMError("Unsupported local runtime endpoint")
        data = json.dumps(payload).encode() if payload is not None else None
        request = Request(self.url + path, data=data, headers={"Content-Type": "application/json"})
        try:
            with self.opener.open(request, timeout=timeout) as response:
                if response.status != 200 or response.geturl() != self.url + path:
                    raise VLMError("Unexpected local runtime response")
                raw = response.read(2_000_001)
                if len(raw) > 2_000_000:
                    raise InvalidResponse("Local runtime response exceeded its size limit")
                result = json.loads(raw)
                if not isinstance(result, dict) or result.get("error"):
                    raise InvalidResponse("Local runtime returned an error response")
                return result
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            # Do not expose response bodies, document text, prompts or model errors.
            raise VLMError(
                "The local model service is unavailable or exceeded its timeout"
            ) from exc
        except (ValueError, UnicodeError) as exc:
            raise InvalidResponse("The local runtime returned invalid JSON") from exc

    def verify(self, deadline=None):
        def request(path, payload=None):
            remaining = deadline - time.monotonic() if deadline is not None else 10
            if remaining <= 0:
                raise BudgetExhausted("The page inference budget was reached")
            return self.request(path, payload, timeout=min(10, remaining))

        if request("/api/status").get("cloud", {}).get("disabled") is not True:
            raise VLMError("The local runtime must report cloud features disabled")
        if request("/api/version").get("version") != self.version:
            raise VLMError("The local runtime version differs from the pinned version")
        models = request("/api/tags").get("models", [])
        match = next((m for m in models if m.get("name") == self.model), None)
        if not match or match.get("digest", "").removeprefix("sha256:") != self.digest:
            raise VLMError("The local model is missing or its digest has changed")
        details = request("/api/show", {"model": self.model})
        if (
            details.get("remote_host")
            or details.get("remote_model")
            or "vision" not in details.get("capabilities", [])
        ):
            raise VLMError("Only a local vision model is allowed")

    def infer(self, images, prompt, schema, budget):
        budget.reserve(images)
        # Check cloud disablement and exact model identity before transmitting image bytes.
        deadline = budget.started + self.settings.vlm_max_seconds
        try:
            self.verify(deadline)
        except BudgetExhausted:
            budget.exhausted = True
            raise
        encoded = []
        for image in images:
            buffer = BytesIO()
            image.convert("RGB").save(buffer, "PNG")
            encoded.append(base64.b64encode(buffer.getvalue()).decode("ascii"))
        timeout = min(self.settings.vlm_request_seconds, deadline - time.monotonic())
        if timeout <= 0:
            budget.exhausted = True
            raise BudgetExhausted("The page inference budget was reached")
        result = self.request(
            "/api/chat",
            {
                "model": self.model,
                "stream": False,
                "think": False,
                "messages": [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": prompt, "images": encoded},
                ],
                "format": schema.model_json_schema(),
                "keep_alive": "10m",
                "options": {
                    "temperature": 0,
                    "seed": 7,
                    "num_ctx": self.settings.vlm_context,
                    "num_predict": self.settings.vlm_output_tokens,
                },
            },
            timeout=timeout,
        )
        if (
            result.get("done") is not True
            or result.get("done_reason") != "stop"
            or result.get("model") != self.model
            or result.get("message", {}).get("tool_calls")
        ):
            raise InvalidResponse("The local model response was incomplete or unexpected")
        try:
            return schema.model_validate_json(result["message"]["content"])
        except (KeyError, TypeError, ValidationError) as exc:
            raise InvalidResponse("The model response did not match the required schema") from exc
