// Beton runs inside the page. Everything it asks its server for comes by here,
// and goes to the page instead of the internet.

const HOME = new URL(".", location).pathname;
const APP = `${HOME}app/`;

oninstall = () => skipWaiting();
onactivate = (event) => event.waitUntil(clients.claim());
onmessage = (event) => event.waitUntil(clients.claim());  // a page that was loaded without it asks for it

onfetch = (event) => {
  const { origin, pathname, search } = new URL(event.request.url);
  const isClock = pathname.endsWith("/clock.js");
  if (origin !== location.origin || !(pathname.startsWith(APP) || isClock)) return;
  if (pathname.startsWith(`${APP}static/`) || isClock) return event.respondWith(look(event.request));
  event.respondWith(ask(event.request, `/${pathname.slice(APP.length)}`, search.slice(1)));
};

// Styles and scripts come from the internet, or are the ones from before if there is no connection.
async function look(request) {
  const kept = await caches.open("look");
  try {
    const answer = await fetch(request);
    if (answer.status === 200) kept.put(request, answer.clone());
    return answer;
  } catch {
    return await kept.match(request) ?? Response.error();
  }
}

async function ask(request, path, query) {
  const pages = (await clients.matchAll({ includeUncontrolled: true })).filter(({ url }) => [HOME, `${HOME}index.html`].includes(new URL(url).pathname));
  pages.sort((a, b) => (b.visibilityState === "visible") - (a.visibilityState === "visible"));
  const body = request.method === "GET" ? null : await request.arrayBuffer();
  const question = { method: request.method, path, query, headers: [...request.headers], body };
  let answer;
  for (const page of pages) answer ??= await answerFrom(page, question);
  if (!answer) return fetch("404.html");  // somebody opened a page of the demo by itself

  const { status, headers, content } = answer;
  const target = new Headers(headers).get("location");
  if (target && status >= 300 && status < 400) return Response.redirect(new URL(target, location), status);
  return new Response([204, 304].includes(status) ? null : content, { status, headers });
}

// A page that is still loading its own Beton answers with nothing.
function answerFrom(page, question) {
  const { port1, port2 } = new MessageChannel();
  const answered = new Promise((done) => { port1.onmessage = ({ data }) => done(data); });
  page.postMessage(question, [port2]);
  return answered;
}
