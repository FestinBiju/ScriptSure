"""Run the isolated local VLM research stack. Ctrl+C stops only owned processes."""

import argparse
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".runtime/vlm-phi"
OLLAMA = RUNTIME / "tooling/ollama-v0.40.21/ollama.exe"


def occupied(port):
    with socket.socket() as connection:
        return connection.connect_ex(("127.0.0.1", port)) == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["vlm-direct", "vlm-grounded"], default="vlm-direct")
    parser.add_argument("--runtime-only", action="store_true")
    parser.add_argument("--ocr-model-dir", type=Path)
    args = parser.parse_args()
    if not OLLAMA.is_file():
        parser.error("Provision the pinned portable runtime with scripts/provision_vlm.py first")
    if not args.runtime_only and occupied(8001):
        parser.error("Port 8001 is already in use; no existing process was changed")
    if not args.runtime_only and not (ROOT / "frontend/build/web/index.html").is_file():
        parser.error("Build the frontend with flutter build web --no-web-resources-cdn first")
    env = os.environ.copy()
    tmp = RUNTIME / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    env.update(
        PHI_PIPELINE=args.mode,
        VLM_URL="http://127.0.0.1:11435",
        VLM_MODEL_LOCK=str(RUNTIME / "model-lock.json"),
        OLLAMA_HOST="127.0.0.1:11435",
        OLLAMA_MODELS=str(RUNTIME / "ollama-models"),
        OLLAMA_NO_CLOUD="1",
        OLLAMA_NOHISTORY="1",
        OLLAMA_NOPRUNE="1",
        OLLAMA_NUM_PARALLEL="1",
        OLLAMA_MAX_LOADED_MODELS="1",
        OLLAMA_CONTEXT_LENGTH="8192",
        OLLAMA_FLASH_ATTENTION="1",
        OLLAMA_DEBUG="0",
        OLLAMA_DEBUG_LOG_REQUESTS="0",
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        TEMP=str(tmp),
        TMP=str(tmp),
    )
    if args.ocr_model_dir:
        env["OCR_MODEL_DIR"] = str(args.ocr_model_dir.resolve())
    processes = []
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    opener = build_opener(ProxyHandler({}))
    try:
        if not occupied(11435):
            processes.append(subprocess.Popen([str(OLLAMA), "serve"], env=env, creationflags=flags))
        for _ in range(30):
            try:
                with opener.open("http://127.0.0.1:11435/api/status", timeout=1) as response:
                    if json.load(response).get("cloud", {}).get("disabled") is not True:
                        raise RuntimeError("Existing runtime has cloud features enabled")
                break
            except OSError:
                time.sleep(0.5)
        else:
            raise RuntimeError("Local runtime did not start")
        if args.runtime_only:
            print(
                "Local runtime: 127.0.0.1:11435. Provision public model weights separately.",
                flush=True,
            )
        else:
            env["PYTHONPATH"] = str(ROOT / "backend")
            sys.path.insert(0, str(ROOT / "backend"))
            from app.config import Settings
            from app.vlm.runtime import OllamaClient

            OllamaClient(Settings(vlm_url=env["VLM_URL"], vlm_lock=RUNTIME / "model-lock.json"))
            processes.append(
                subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "app.main:app",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        "8001",
                        "--no-access-log",
                    ],
                    cwd=ROOT / "backend",
                    env=env,
                    creationflags=flags,
                )
            )
            print(f"ScriptSure {args.mode}: http://127.0.0.1:8001", flush=True)
        while all(process.poll() is None for process in processes):
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()


if __name__ == "__main__":
    main()
