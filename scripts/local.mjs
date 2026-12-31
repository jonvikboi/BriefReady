import { spawn } from "node:child_process";
import { existsSync } from "node:fs";

const python =
  process.platform === "win32"
    ? ".venv/Scripts/python.exe"
    : ".venv/bin/python";
if (!existsSync(python) || !existsSync("node_modules/next/dist/bin/next")) {
  console.error(
    "Install the dependencies in README.md before starting BriefReady.",
  );
  process.exit(1);
}

const host = "127.0.0.1";
const children = [];
let stopping = false;
function stop(code = 0) {
  if (stopping) return;
  stopping = true;
  process.exitCode = code;
  for (const child of children) {
    if (child.exitCode === null) child.kill();
  }
}
function start(command, args) {
  const child = spawn(command, args, { stdio: "inherit" });
  children.push(child);
  child.once("error", (err) => {
    console.error(err.message);
    stop(1);
  });
  child.once("exit", (code) => stop(code ?? 1));
}
process.once("SIGINT", () => stop());
process.once("SIGTERM", () => stop());
start(python, [
  "-m",
  "uvicorn",
  "apps.api.main:app",
  "--host",
  host,
  "--port",
  "8000",
  "--no-access-log",
]);
start(process.execPath, [
  "node_modules/next/dist/bin/next",
  "dev",
  "apps/web",
  "--webpack",
  "-H",
  host,
  "-p",
  "3000",
]);
