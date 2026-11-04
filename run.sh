#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
cd frontend
flutter pub get
flutter build web --release --no-web-resources-cdn
cd ../backend
uv sync --frozen --no-dev --python 3.11
exec uv run --no-sync uvicorn app.main:app --host 127.0.0.1 --port "${PORT:-8000}" --no-access-log
