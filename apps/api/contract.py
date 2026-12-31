import json
import pathlib

from .main import app

path = pathlib.Path("packages/contracts")
path.mkdir(parents=True, exist_ok=True)
(path / "openapi.json").write_text(json.dumps(app.openapi(), indent=2), encoding="utf8")
