// CTF challenge: reflected XSS. VULNERABLE ON PURPOSE.
import { fork } from "node:child_process";
import { createServer } from "node:http";

const ORIGIN = "http://127.0.0.1:8080";
const messages = [];
let botBusy = false;

const escape = (text) => text.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

const page = (content) => `<!doctype html>
<title>Reflections</title>
<style>body{font-family:sans-serif;max-width:40rem;margin:3rem auto}</style>
<p><a href="/">Search</a> | <a href="/guestbook">Guestbook</a> | <a href="/report">Report a page</a></p>
${content}`;

const search = (q) =>
  page(`<h1>Search</h1>
<form><input name="q"><button>Search</button></form>
${q === null ? "" : `<p>No result for ${q}</p>`}`); // The vulnerability: q is not escaped.

const guestbook = () =>
  page(`<h1>Guestbook</h1>
<form method="post"><input name="message" maxlength="500"><button>Sign</button></form>
<ul>${messages.map((m) => `<li>${escape(m)}</li>`).join("")}</ul>`);

const report = (result = "") =>
  page(`<h1>Report a page</h1>
<p>The admin will open it. Their cookie holds the flag, and their browser runs scripts
but does not load images.</p>
<form method="post"><input name="path" placeholder="/?q=hello" size="50"><button>Send</button></form>
<p>${escape(result)}</p>`);

function visit(path) {
  let url;
  try {
    url = new URL(path, ORIGIN);
  } catch {
    return "Invalid address.";
  }
  if (url.origin !== ORIGIN) return "The admin only opens pages of this site.";
  if (botBusy) return "The admin is busy, try again in a few seconds.";
  botBusy = true;
  // A separate process, killed after 8 seconds: an endless script cannot block the site.
  const bot = fork(new URL("./bot.js", import.meta.url), [url.href], {
    execArgv: ["--max-old-space-size=64"],
    timeout: 8000,
    killSignal: "SIGKILL",
    stdio: "ignore",
    serialization: "json",
  });
  bot.on("error", () => {});
  bot.on("close", () => (botBusy = false));
  return "The admin is opening your page.";
}

async function readForm(request) {
  let body = "";
  for await (const chunk of request) {
    body += chunk;
    if (body.length > 10_000) throw new Error("body too large");
  }
  return new URLSearchParams(body);
}

async function route(request) {
  const url = new URL(request.url, ORIGIN);
  switch (`${request.method} ${url.pathname}`) {
    case "GET /healthz":
      return "ok";
    case "GET /":
      return search(url.searchParams.get("q"));
    case "GET /guestbook":
      return guestbook();
    case "POST /guestbook": {
      const message = (await readForm(request)).get("message");
      if (message) messages.unshift(message.slice(0, 500));
      messages.length = Math.min(messages.length, 50);
      return guestbook();
    }
    case "GET /report":
      return report();
    case "POST /report":
      return report(visit((await readForm(request)).get("path") ?? ""));
  }
  return null;
}

createServer(async (request, response) => {
  try {
    const body = await route(request);
    response.writeHead(body === null ? 404 : 200, { "Content-Type": "text/html; charset=utf-8" });
    response.end(body ?? "Not found");
  } catch {
    response.writeHead(400).end("Bad request");
  }
}).listen(8080, "0.0.0.0");
