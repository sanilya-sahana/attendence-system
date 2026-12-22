// npm start (repo root): run the backend (uvicorn, port 8000) and the frontend (Vite, port 5173) together.
// Output is prefixed with [backend] or [frontend]. If either stops, the other is stopped too; Ctrl+C stops both.
// Uses only Node's built-ins.
import { spawn, spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const backendDir = join(root, "backend");
const frontendDir = join(root, "frontend");
const python = process.platform === "win32"
  ? join(backendDir, ".venv", "Scripts", "python.exe")
  : join(backendDir, ".venv", "bin", "python");
const vite = join(frontendDir, "node_modules", "vite", "bin", "vite.js");

const apps = [
  { name: "backend", command: python, args: ["-m", "uvicorn", "app.main:app", "--reload", "--port", "8000"], cwd: backendDir,
    needs: python, hint: "Set up the backend first: see README.md, Setup (python -m venv .venv, then pip install)." },
  { name: "frontend", command: process.execPath, args: [vite], cwd: frontendDir,
    needs: vite, hint: "Set up the frontend first: cd frontend && npm install." },
];

const missing = apps.filter((app) => !existsSync(app.needs));
if (missing.length) {
  for (const app of missing) console.error(`[${app.name}] not found: ${app.needs}\n[${app.name}] ${app.hint}`);
  process.exit(1);
}

const running = new Map();
let stopping = false;
let exitCode = 0;

function prefix(name, stream, out) {
  let rest = "";
  stream.setEncoding("utf8");
  stream.on("data", (chunk) => {
    const lines = (rest + chunk).split(/\r?\n/);
    rest = lines.pop();
    for (const line of lines) out.write(`[${name}] ${line}\n`);
  });
  stream.on("end", () => rest && out.write(`[${name}] ${rest}\n`));
}

function stopAll() {
  if (stopping) return;
  stopping = true;
  for (const [, child] of running) {
    if (process.platform === "win32") {
      // uvicorn --reload and Vite start child processes of their own: end the whole tree.
      spawnSync("taskkill", ["/pid", String(child.pid), "/T", "/F"], { stdio: "ignore" });
    } else {
      child.kill("SIGTERM");
    }
  }
}

for (const app of apps) {
  const child = spawn(app.command, app.args, { cwd: app.cwd, stdio: ["ignore", "pipe", "pipe"], env: { ...process.env, FORCE_COLOR: "1" } });
  running.set(app.name, child);
  prefix(app.name, child.stdout, process.stdout);
  prefix(app.name, child.stderr, process.stderr);
  child.on("exit", (code, signal) => {
    running.delete(app.name);
    if (!stopping) {
      console.error(`[${app.name}] stopped (${signal ?? `exit code ${code}`}); stopping the other app.`);
      exitCode = code || 1;
      stopAll();
    }
    if (running.size === 0) process.exit(exitCode);
  });
}

console.log("Starting the backend on http://localhost:8000 and the frontend on http://localhost:5173.");
console.log("Open http://localhost:5173 (or your tunnel address). Press Ctrl+C to stop both.");
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, stopAll);
