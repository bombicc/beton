// Beton runs inside the page. Everything it asks its server for comes by here,
// and goes to the page instead of the internet.

const APP = new URL("app/", location).pathname;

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
  const pages = (await clients.matchAll({ includeUncontrolled: true })).filter(({ url }) => !new URL(url).pathname.startsWith(APP));
  const page = pages.find(({ visibilityState }) => visibilityState === "visible") ?? pages[0];
  if (!page) return fetch("404.html");  // somebody opened a page of the demo by itself

  const { port1, port2 } = new MessageChannel();
  const answered = new Promise((done) => { port1.onmessage = ({ data }) => done(data); });
  const body = request.method === "GET" ? null : await request.arrayBuffer();
  page.postMessage({ method: request.method, path, query, headers: [...request.headers], body }, [port2]);

  const { status, headers, content } = await answered;
  const target = new Headers(headers).get("location");
  if (target && status >= 300 && status < 400) return Response.redirect(new URL(target, location), status);
  return new Response([204, 304].includes(status) ? null : content, { status, headers });
}
