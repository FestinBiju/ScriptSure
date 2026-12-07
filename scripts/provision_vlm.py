"""Acquire public weights only; never accepts or processes document images."""

import argparse
import hashlib
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.vlm.runtime import NoRedirect, local_endpoint  # noqa: E402

VERSION = "0.40.21"
ARCHIVE_SHA = "fa72024c5efea1161a595d09838e045f2a100feb8ab0c01f4d5b3c9d92c64130"
ARCHIVE_URL = (
    f"https://github.com/ollama/ollama/releases/download/v{VERSION}/ollama-windows-amd64.zip"
)


def download_runtime():
    root = ROOT / ".runtime/vlm-phi/tooling"
    root.mkdir(parents=True, exist_ok=True)
    archive = root / f"ollama-windows-amd64-v{VERSION}.zip"
    if not archive.exists():
        pending = archive.with_suffix(".partial")
        with (
            urllib.request.urlopen(ARCHIVE_URL, timeout=60) as source,
            pending.open("wb") as output,
        ):
            while chunk := source.read(4 * 1024 * 1024):
                output.write(chunk)
        pending.replace(archive)
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != ARCHIVE_SHA:
        raise RuntimeError("Portable runtime archive failed hash verification")
    target = root / f"ollama-v{VERSION}"
    if not (target / "ollama.exe").exists():
        with zipfile.ZipFile(archive) as bundle:
            for item in bundle.infolist():
                if not (target / item.filename).resolve().is_relative_to(target.resolve()):
                    raise RuntimeError("Unsafe archive entry")
            bundle.extractall(target)
    print(f"Verified portable Ollama {VERSION}", flush=True)


def provision(url, model, destination):
    base = local_endpoint(url)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        return opener.open(
            urllib.request.Request(
                base + path, data=data, headers={"Content-Type": "application/json"}
            ),
            timeout=120,
        )

    with request("/api/status") as response:
        if json.load(response).get("cloud", {}).get("disabled") is not True:
            raise RuntimeError("Start the dedicated runtime with OLLAMA_NO_CLOUD=1")
    with request("/api/version") as response:
        version = json.load(response)["version"]
    if version != VERSION:
        raise RuntimeError("Unexpected runtime version")
    previous = ""
    with request("/api/pull", {"model": model, "stream": True}) as response:
        for line in response:
            event = json.loads(line)
            if event.get("error"):
                raise RuntimeError("Public model acquisition failed")
            status = event.get("status", "")
            if status != previous:
                print(status, flush=True)
                previous = status
    with request("/api/tags") as response:
        models = json.load(response)["models"]
    match = next(item for item in models if item["name"] == model)
    with request("/api/show", {"model": model}) as response:
        details = json.load(response)
    if details.get("remote_host") or details.get("remote_model"):
        raise RuntimeError("Cloud-backed model rejected")
    if "vision" not in details.get("capabilities", []):
        raise RuntimeError("The downloaded model does not support images")
    lock = {
        "model": model,
        "digest": match["digest"],
        "runtime_version": version,
        "details": details.get("details"),
        "runtime_archive_sha256": ARCHIVE_SHA,
        "source": "https://ollama.com/library/" + model,
        "cloud_disabled": True,
        "os_egress_tested": False,
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and json.loads(destination.read_text()) != lock:
        raise RuntimeError("Use a new lock path for a different model or revision")
    destination.write_text(json.dumps(lock, indent=2), encoding="utf-8")
    print(json.dumps(lock), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download-runtime", action="store_true")
    parser.add_argument(
        "--model", choices=["qwen3-vl:8b-instruct-q4_K_M", "qwen3-vl:4b-instruct-q4_K_M"]
    )
    parser.add_argument("--url", default="http://127.0.0.1:11435")
    parser.add_argument("--lock", type=Path, default=ROOT / ".runtime/vlm-phi/model-lock.json")
    args = parser.parse_args()
    if args.download_runtime:
        download_runtime()
    if args.model:
        provision(args.url, args.model, args.lock)
    if not args.download_runtime and not args.model:
        parser.error("Choose --download-runtime or --model")


if __name__ == "__main__":
    main()
