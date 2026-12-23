#!/usr/bin/env bash
# Full browser journey on a fresh demo database. Usage: bash web/e2e/run.sh   (build the website first: npm run build)
set -e
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
pkill -f "uvicorn app.main:app --port 8000" 2>/dev/null || true
cd "$ROOT/api"; . ../.venv/bin/activate
export MEDIBRIDGE_DATA="${MEDIBRIDGE_DATA:-/tmp/mb-e2e}"; rm -rf "$MEDIBRIDGE_DATA"
python -m app.seed >/dev/null
nohup uvicorn app.main:app --port 8000 >/tmp/mb-e2e.log 2>&1 &
for _ in $(seq 1 30); do curl -sf -o /dev/null http://127.0.0.1:8000/ && break; sleep 0.5; done
status=0
node "$ROOT/web/e2e/journey.mjs" || status=$?
pkill -f "uvicorn app.main:app --port 8000" || true
# Keep docs/screens small: 256-colour PNGs look the same for flat interface screenshots. Skipped if Pillow is missing.
python3 - "$ROOT/docs/screens" <<'PY' 2>/dev/null || true
import glob, sys
from PIL import Image
for path in glob.glob(sys.argv[1] + "/*.png"):
    image = Image.open(path)
    if image.mode != "P":
        image.convert("RGB").quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(path, optimize=False)
PY
exit $status
