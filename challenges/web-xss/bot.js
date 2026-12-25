// The simulated admin: opens one page with the flag in a cookie, runs its scripts, exits.
import { CookieJar, JSDOM, VirtualConsole } from "jsdom";

const url = process.argv[2];
const cookieJar = new CookieJar();
cookieJar.setCookieSync(`flag=${process.env.FLAG}`, url);

await JSDOM.fromURL(url, {
  cookieJar,
  runScripts: "dangerously",
  virtualConsole: new VirtualConsole(), // discards page output
  beforeParse(window) {
    // jsdom has no fetch.
    window.fetch = (target, options) => fetch(new URL(target, window.location.href), options);
  },
});
setTimeout(() => process.exit(0), 2000);
