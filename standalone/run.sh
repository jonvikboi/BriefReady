#!/bin/sh
set -e
(cd web && NEXT_TELEMETRY_DISABLED=1 npm run build) && exec python -m uvicorn server:app --host 0.0.0.0 --port ${PORT:-8000}
