// Runs the real Beton: Python and its packages come from a public CDN, everything else from here.

import "./clock.js";

const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";
const PACKAGES = ["annotated-doc", "anyio", "jinja2", "pillow", "pillow-heif", "platformdirs", "pydantic", "sqlalchemy"];
const SIZE = 23e6;  // of everything that gets loaded, to show how far it is

const home = new URL("app/", location).pathname;
const { theme, view } = Object.fromEntries(new URL(location).searchParams);

let loaded = 0;
const get = fetch;
self.fetch = async (...request) => {
  const answer = await get(...request).catch(() => get(...request)).catch(isLost);
  if (!answer.ok || !answer.body) return answer;
  const count = new TransformStream({
    transform(part, out) {
      loaded += part.length;
      postMessage({ loaded: Math.min(.97, loaded / SIZE) });
      out.enqueue(part);
    },
  });
  answer.body.pipeTo(count.writable).catch(isLost).catch(() => {});
  return new Response(count.readable, answer);
};

// In Firefox, a file that breaks off looks complete until it is used.
const instantiate = WebAssembly.instantiateStreaming;
WebAssembly.instantiateStreaming = (...all) => instantiate(...all).catch(isLost);

// Pyodide waits forever for a file that breaks off, so the page hears it from here.
function isLost(error) {
  fail(`The network is gone: ${error}`);
  throw error;
}

async function start() {
  const files = fetch("beton.zip").then((answer) => answer.arrayBuffer());
  const { loadPyodide } = await import(`${PYODIDE}pyodide.mjs`);
  const python = await loadPyodide({ indexURL: PYODIDE, packages: PACKAGES });
  python.unpackArchive(await files, "zip", { extractDir: "/beton" });
  python.runPython("import sys; sys.path.insert(0, '/beton')");
  return python.pyimport("server").start(home, theme, view);
}

const fail = (error) => postMessage({ error: String(error) });
onunhandledrejection = ({ reason }) => fail(reason);  // Pyodide doesn't pass on every error
const answer = start();
answer.then(() => {
  onunhandledrejection = null;
  postMessage({ ready: true });
}, fail);

// One after the other, because Python has a single thread here
let last = answer;
onmessage = ({ data }) => { last = last.then(() => reply(data)); };

async function reply({ id, method, path, query, headers, body }) {
  try {
    const [status, sent, content] = await (await answer)(method, path, query, headers, new Uint8Array(body ?? 0));
    postMessage({ id, answer: { status, headers: sent, content } });
  } catch (error) {
    console.error(error);
    postMessage({ id, answer: { status: 500, headers: [], content: "Something went wrong in the demo." } });
  }
}
