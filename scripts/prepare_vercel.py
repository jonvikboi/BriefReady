"""Build a clean Vercel upload from application sources only."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
out = root / "vercel-ready"
archive = root / "BriefReady-Vercel.zip"
web = root / "apps/web"
api = root / "apps/api"


def source(path):
    if not path.resolve().is_relative_to(root):
        raise ValueError(path)
    return path.read_bytes()


with ZipFile(archive, "w", ZIP_DEFLATED) as bundle:
    for name in ("app", "features", "components", "styles", "lib"):
        for path in sorted((web / name).rglob("*")):
            if path.suffix not in {".ts", ".tsx", ".css"} or ".test." in path.name:
                continue
            bundle.writestr(path.relative_to(root).as_posix(), source(path))
    for name in ("public/mark.svg", "public/ridge.webp", "postcss.config.mjs",
                 "tsconfig.json", "next.config.mjs", "package.json"):
        bundle.writestr("apps/web/" + name, source(web / name))
    for name in ("vercel.json", "package.json", "package-lock.json", "packages/contracts/api.ts"):
        bundle.writestr(name, source(root / name))
    for name in ("__init__.py", "main.py", "hosted.py", ".python-version", "requirements.txt"):
        bundle.writestr("apps/api/" + name, source(api / name))
    for path in sorted((api / "app").glob("*.py")):
        bundle.writestr(path.relative_to(root).as_posix(), source(path))
    bundle.writestr(".vercelignore", "**/.next/\n**/__pycache__/\n**/node_modules/\n**/.env*\n**/*.db*\n")

print(f"Created {archive}")
if out.exists():
    print("Existing vercel-ready directory left untouched. Extract the new ZIP into a fresh folder.")
else:
    with ZipFile(archive) as bundle:
        bundle.extractall(out)
    print(f"Deployment directory: {out}")
