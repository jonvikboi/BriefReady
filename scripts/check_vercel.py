"""Exercise service roots and routing locally without real credentials."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
config = json.loads((root / "vercel.json").read_text())
services = config["services"]
for path, expected in {
    "/api/v1/me": "backend", "/api/v1/analyze": "backend", "/health": "backend",
    "/": "web", "/swipe": "web", "/_next/static/example.js": "web",
}.items():
    route = next(r for r in config["rewrites"] if re.fullmatch(r["source"], path))
    assert route["destination"]["service"] == expected, path

env = {key: os.environ[key] for key in ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME")
       if key in os.environ}
env.update(VERCEL="1", VERCEL_ENV="preview", VERCEL_URL="demo.vercel.app",
           PYTHON_DOTENV_DISABLED="1")
subprocess.run(["node", "--input-type=module", "-e", """
import config from './next.config.mjs';
import assert from 'node:assert/strict';
assert.deepEqual(await config.rewrites(), []);
delete process.env.VERCEL;
assert.equal((await config.rewrites())[0].destination, 'http://127.0.0.1:8000/api/v1/:path*');
"""], cwd=root / services["web"]["root"], env=env, check=True)

assert services["backend"]["entrypoint"] == "hosted:app"
subprocess.run([sys.executable, "-c", """
from hosted import app
from fastapi.testclient import TestClient
with TestClient(app) as client:
    assert client.get('/health').json()['auth'] == 'guest'
    assert client.get('/api/v1/me').json()['email'] == ''
    assert client.get('/api/v1/projects').status_code == 503
    for origin, status in [('demo.vercel.app', 200), ('other.vercel.app', 403)]:
        response = client.post('/api/v1/analyze', headers={'Origin': 'https://' + origin},
                               json={'text': 'Build a website with user login.'})
        assert response.status_code == status, response.text
"""], cwd=root / services["backend"]["root"], env=env, check=True)
print("Vercel routing, local proxy and guest API checks passed.")
