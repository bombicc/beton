// Beton runs inside the page. Everything it asks its server for comes by here,
// and goes to the page instead of the internet.

const APP = new URL("app/", location).pathname;

oninstall = () => skipWaiting();
onactivate = (event) => event.waitUntil(clients.claim());
onmessage = (event) => event.waitUntil(clients.claim());  // a page that was loaded without it asks for it

onfetch = (event) => {
  const { origin, pathname, search } = new URL(event.request.url);
  if (origin !== location.origin || !pathname.startsWith(APP) || pathname.startsWith(`${APP}static/`)) return;
  event.respondWith(ask(event.request, `/${pathname.slice(APP.length)}`, search.slice(1)));
};

async function ask(request, path, query) {
  const home = new URL(".", location).href;
  const pages = (await clients.matchAll({ includeUncontrolled: true })).filter(({ url }) => [home, `${home}index.html`].includes(url.split(/[?#]/)[0]));
  const page = pages.find(({ visibilityState }) => visibilityState === "visible") ?? pages[0];
  if (!page) return Response.redirect(home);  // somebody opened a page of the demo by itself

  const { port1, port2 } = new MessageChannel();
  const answered = new Promise((done) => { port1.onmessage = ({ data }) => done(data); });
  const body = request.method === "GET" ? null : await request.arrayBuffer();
  page.postMessage({ method: request.method, path, query, headers: [...request.headers], body }, [port2]);

  const { status, headers, content } = await answered;
  const target = new Headers(headers).get("location");
  if (target && status >= 300 && status < 400) return Response.redirect(new URL(target, location), status);
  return new Response([204, 304].includes(status) ? null : content, { status, headers });
}
