// npm test: every test in the project. Runs each step even if an earlier one fails, prints a summary,
// and exits with 1 if any step failed. Uses only Node's built-ins.
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const frontend = join(dirname(fileURLToPath(import.meta.url)), "..");
const backend = join(frontend, "..", "backend");
const python = process.platform === "win32"
  ? join(backend, ".venv", "Scripts", "python.exe")
  : join(backend, ".venv", "bin", "python");

const steps = [
  { name: "Backend unit and API tests (pytest)", cwd: backend, command: python, args: ["-m", "pytest"],
    needs: python, hint: "Create backend/.venv first: see README.md, Setup." },
  { name: "Type check (tsc)", cwd: frontend, command: "npx", args: ["tsc", "--noEmit"] },
  { name: "End-to-end tests (Playwright)", cwd: frontend, command: "npx", args: ["playwright", "test"] },
];

const results = [];
for (const step of steps) {
  console.log(`\n=== ${step.name} ===\n`);
  if (step.needs && !existsSync(step.needs)) {
    console.error(`Not found: ${step.needs}\n${step.hint}`);
    results.push({ name: step.name, ok: false });
    continue;
  }
  const run = spawnSync(step.command, step.args, {
    cwd: step.cwd, stdio: "inherit", shell: process.platform === "win32" && step.command === "npx",
  });
  results.push({ name: step.name, ok: run.status === 0 });
}

console.log("\n=== Summary ===");
for (const r of results) console.log(`${r.ok ? "PASS" : "FAIL"}  ${r.name}`);
const failed = results.filter((r) => !r.ok).length;
console.log(failed ? `\n${failed} of ${results.length} steps failed.` : `\nAll ${results.length} steps passed.`);
process.exit(failed ? 1 : 0);
