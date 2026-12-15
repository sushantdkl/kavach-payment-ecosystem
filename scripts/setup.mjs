// First-time setup on a new computer: npm install && npm run setup
import { spawnSync } from "node:child_process";
import { copyFileSync, existsSync, writeFileSync } from "node:fs";

const auth = "backend/auth";
const shell = process.platform === "win32";

function run(command, capture = false) {
  const stdio = capture ? ["ignore", "pipe", "inherit"] : "inherit";
  const [file, ...args] = command.split(" ");
  const done = spawnSync(file, args, { stdio, shell, encoding: "utf8" });
  if (done.status !== 0) {
    console.error(`\nStopped: "${command}" failed.`);
    process.exit(1);
  }
  return done.stdout;
}

if (!existsSync(`${auth}/.env`)) {
  copyFileSync(`${auth}/.env.example`, `${auth}/.env`);
  console.log(`Created ${auth}/.env. Put your PostgreSQL user and password in it, then run this again.`);
  process.exit(1);
}
const python = `uv run --directory ${auth} python -m kavach_auth`;
run(`uv sync --directory ${auth}`);
if (!existsSync(`${auth}/signing-key.pem`)) {
  writeFileSync(`${auth}/signing-key.pem`, run(`${python} generate-key`, true));
}
run(`${python} create-database`);
run(`${python} migrate`);
run("npm install --prefix frontend");
console.log("\nReady. Start everything with: npm run dev");
