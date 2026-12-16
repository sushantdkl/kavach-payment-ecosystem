// First-time setup on a new computer: npm install && npm run setup. Needs Docker, uv and Node.js.
// Safe to run again: it keeps existing data, keys and passwords.
import { spawnSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { copyFileSync, existsSync, readFileSync, writeFileSync } from "node:fs";

const shell = process.platform === "win32";

function run(command, { capture = false, env = {} } = {}) {
  const stdio = capture ? ["ignore", "pipe", "inherit"] : "inherit";
  const [file, ...args] = command.split(" ");
  const done = spawnSync(file, args, { stdio, shell, encoding: "utf8", env: { ...process.env, ...env } });
  if (done.status !== 0) {
    console.error(`\nStopped: "${command}" failed.`);
    process.exit(1);
  }
  return done.stdout;
}

const read = (file) => readFileSync(file, "utf8").replaceAll("\r\n", "\n");
const value = (file, name) => read(file).match(new RegExp(`^${name}=(.*)$`, "m"))?.[1].trim() ?? "";
function keep(file, name, make) {
  if (value(file, name)) return;
  const line = `${name}=${make()}`;
  const text = read(file);
  const found = new RegExp(`^${name}=.*$`, "m");
  writeFileSync(file, found.test(text) ? text.replace(found, () => line) : `${text.trimEnd()}\n${line}\n`);
}

const env = "backend/.env";
if (!existsSync(env)) {
  // PostgreSQL runs in Docker, with a password made here. An existing backend/.env is never
  // changed, so a PostgreSQL of your own also works: write its address there.
  if (!existsSync(".env")) copyFileSync(".env.example", ".env");
  keep(".env", "POSTGRES_PASSWORD", () => randomBytes(24).toString("hex"));
  const text = read("backend/.env.example").replace("PASSWORD@", `${value(".env", "POSTGRES_PASSWORD")}@`);
  writeFileSync(env, text);
}
if (value(env, "ADMIN_DATABASE_URL").includes(":5433/")) run("docker compose up -d --wait postgres");
const owner = { env: { ADMIN_DATABASE_URL: value(env, "ADMIN_DATABASE_URL") } };
const backend = "uv run --directory backend python -m kavach_pay";

run("uv sync --directory backend");
if (!existsSync("backend/signing-key.pem")) {
  writeFileSync("backend/signing-key.pem", run(`${backend} generate-key`, { capture: true }));
}
for (const name of ["WEBHOOK_KEY", "PIN_KEY"]) keep(env, name, () => randomBytes(32).toString("hex"));
run(`${backend} create-database`, owner);
run(`${backend} migrate`, owner);
keep(env, "DATABASE_URL", () => run(`${backend} allow-sign-in`, { ...owner, capture: true }).trim().split("\n").at(-1).trim());
run("npm install --prefix frontend");
console.log("\nReady. Start everything with: npm run dev");
