// Serves the deployed website over HTTPS on the local network, for demonstrations on a phone.
//
//   npm run demo:https        then open https://<this computer's address>:8443 on the phone
//
// A phone opens the camera for paying by code, and keeps the secure sign-in cookies, only on HTTPS.
// The cluster publishes the website on 127.0.0.1:8080, which a phone cannot reach. This proxy
// listens on every network address, ends TLS with a self-signed certificate for this computer's
// addresses and forwards each request to the website, saying that it came over HTTPS. The cluster
// is not changed. The certificate and its key stay in data/tls (ignored by git) and are made again
// when the addresses change. The phone warns about the certificate once.
import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import http from "node:http";
import https from "node:https";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const FOLDER = path.join(ROOT, "data", "tls");
const KEY = path.join(FOLDER, "demo.key");
const CERT = path.join(FOLDER, "demo.pem");
const NAMES = path.join(FOLDER, "demo-names.txt");
const PORT = Number(process.env.HTTPS_PORT ?? 8443);
const WEBSITE = { host: "127.0.0.1", port: Number(process.env.WEBSITE_PORT ?? 8080) };
// Headers that belong to one connection are never passed on (RFC 9110, section 7.6.1).
const HOP = new Set(["connection", "keep-alive", "proxy-connection", "transfer-encoding", "upgrade", "te", "trailer"]);

/** IPv4 addresses of this computer's network adapters, Wi-Fi and Ethernet first. */
function addresses() {
  const found = [];
  for (const [name, list] of Object.entries(os.networkInterfaces())) {
    for (const a of list ?? []) if (a.family === "IPv4" && !a.internal) found.push({ name, address: a.address });
  }
  const rank = (name) => (/wi-?fi|wlan|wireless/i.test(name) ? 0 : /^ethernet/i.test(name) ? 1 : 2);
  return found.sort((x, y) => rank(x.name) - rank(y.name));
}

function openssl() {
  const candidates = [
    "openssl",
    "C:\\Program Files\\Git\\mingw64\\bin\\openssl.exe",
    "C:\\Program Files\\Git\\usr\\bin\\openssl.exe",
  ];
  const found = candidates.find((c) => spawnSync(c, ["version"], { stdio: "ignore" }).status === 0);
  if (!found) {
    console.error("Needs openssl, which comes with Git for Windows.");
    process.exit(1);
  }
  return found;
}

/** A certificate for localhost and every address, made again only when the addresses change. */
function certificate(found) {
  const names = ["DNS:localhost", "IP:127.0.0.1", ...found.map((a) => `IP:${a.address}`)].join(",");
  if ([KEY, CERT, NAMES].every((f) => existsSync(f)) && readFileSync(NAMES, "utf8") === names) return;
  mkdirSync(FOLDER, { recursive: true });
  // prettier-ignore
  const made = spawnSync(openssl(), [
    "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-sha256", "-days", "30",
    "-keyout", KEY, "-out", CERT, "-subj", "/CN=Kavach Pay demonstration",
    "-addext", `subjectAltName=${names}`,
    "-addext", "basicConstraints=critical,CA:FALSE",
    "-addext", "extendedKeyUsage=serverAuth",
  ], { stdio: ["ignore", "ignore", "pipe"], encoding: "utf8" });
  if (made.status !== 0) {
    console.error(made.stderr);
    process.exit(1);
  }
  writeFileSync(NAMES, names);
}

function passOn(headers, overrides = {}) {
  const kept = {};
  for (const [name, value] of Object.entries(headers)) if (!HOP.has(name) && value !== undefined) kept[name] = value;
  return { ...kept, ...overrides };
}

function forward(request, response) {
  // What the phone asked for, as the website would see it without the proxy. Values a client
  // sends in these headers itself are replaced.
  const headers = passOn(request.headers, {
    "x-forwarded-proto": "https",
    "x-forwarded-host": request.headers.host ?? "",
    "x-forwarded-for": request.socket.remoteAddress ?? "",
  });
  const upstream = http.request({ ...WEBSITE, method: request.method, path: request.url, headers }, (answer) => {
    response.writeHead(answer.statusCode ?? 502, passOn(answer.headers));
    answer.pipe(response);
  });
  upstream.on("error", () => {
    if (!response.headersSent) response.writeHead(502, { "content-type": "text/plain; charset=utf-8" });
    response.end(`The website does not answer on ${WEBSITE.host}:${WEBSITE.port}. Is the cluster running?\n`);
  });
  request.pipe(upstream);
}

const found = addresses();
certificate(found);
const server = https.createServer({ key: readFileSync(KEY), cert: readFileSync(CERT) }, forward);
server.on("error", (error) => {
  console.error(error.code === "EADDRINUSE" ? `Port ${PORT} is already in use.` : error.message);
  process.exit(1);
});
server.listen(PORT, "0.0.0.0", () => {
  console.log("Kavach Pay over HTTPS, for a phone on the same network:");
  for (const a of found) console.log(`  https://${a.address}:${PORT}   (${a.name})`);
  console.log(`  https://localhost:${PORT}   (this computer)`);
  console.log("The phone warns once that the certificate is self-signed: continue to the site.");
  console.log("If Windows asks whether Node.js may use private networks, allow it. Stop with Ctrl+C.");
});
