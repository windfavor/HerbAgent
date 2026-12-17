const cacheName = "herbagent-onnx-pilot-v12";
const root = "/demo/onnx/";

self.addEventListener("install", event => {
  event.waitUntil(caches.open(cacheName)
    .then(cache => cache.addAll(["/", root, root + "pilot.js?v=12", root + "mint-plate.jpg"]))
    .then(() => self.skipWaiting()));
});

self.addEventListener("activate", event => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== self.location.origin ||
      !(url.pathname === "/" || url.pathname.startsWith(root))) return;
  event.respondWith(fetch(event.request).catch(async () => {
    const cache = await caches.open(cacheName);
    const request = url.pathname === "/" && event.request.mode === "navigate" ? "/" : event.request;
    return (await cache.match(request)) || Response.error();
  }));
});
