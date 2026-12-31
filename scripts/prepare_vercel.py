"""Build a clean Vercel upload from application sources only."""
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
out = root / "vercel-ready"
archive = root / "BriefReady-Vercel.zip"
web = root / "apps/web"
api = root / "apps/api"
templates = root / "deploy/vercel"


def source(path):
    if not path.resolve().is_relative_to(root):
        raise ValueError(path)
    return path.read_bytes()


with ZipFile(archive, "w", ZIP_DEFLATED) as bundle:
    for name in ("app", "features", "components", "styles", "lib"):
        for path in sorted((web / name).rglob("*")):
            if path.suffix not in {".ts", ".tsx", ".css"} or ".test." in path.name:
                continue
            data = source(path).replace(b"../../../packages/contracts/api", b"./contracts")
            bundle.writestr("frontend/" + path.relative_to(web).as_posix(), data)
    for name in ("public/mark.svg", "public/ridge.webp", "postcss.config.mjs", "tsconfig.json"):
        bundle.writestr("frontend/" + name, source(web / name))
    bundle.writestr("frontend/lib/contracts.ts", source(root / "packages/contracts/api.ts"))
    bundle.writestr("frontend/base.config.mjs", source(web / "next.config.mjs"))
    bundle.writestr("frontend/next.config.mjs", (
        'import config from "./base.config.mjs";\n'
        'export default { ...config, rewrites: async () => [] };\n'
    ))
    package = json.loads(source(root / "package.json"))
    package["scripts"] = {"build": "next build --webpack", "start": "next start", "dev": "next dev --webpack"}
    bundle.writestr("frontend/package.json", json.dumps(package, indent=2))
    bundle.writestr("frontend/package-lock.json", source(root / "package-lock.json"))
    for path in [api / "__init__.py", api / "main.py", *sorted((api / "app").glob("*.py"))]:
        bundle.writestr("backend/" + path.relative_to(root).as_posix(), source(path))
    bundle.writestr("backend/apps/__init__.py", "")
    bundle.writestr("backend/.python-version", "3.13\n")
    bundle.writestr("backend/requirements.txt", source(api / "requirements.txt"))
    bundle.writestr("backend/main.py", source(templates / "main.py"))
    bundle.writestr("vercel.json", source(templates / "vercel.json"))
    bundle.writestr(".vercelignore", "**/.next/\n**/__pycache__/\n**/node_modules/\n**/.env*\n**/*.db*\n")

print(f"Created {archive}")
if out.exists():
    print("Existing vercel-ready directory left untouched. Extract the new ZIP into a fresh folder.")
else:
    with ZipFile(archive) as bundle:
        bundle.extractall(out)
    print(f"Deployment directory: {out}")
