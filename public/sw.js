const version = "sim-1";
self.addEventListener("install", (e) =>
  e.waitUntil(
    (async () => {
      const cache = await caches.open(version);
      const html = await (await fetch("/")).text();
      await cache.addAll([
        "/",
        "/icon.png",
        "/manifest.webmanifest",
        ...Array.from(html.matchAll(/"(\/assets\/[^"]+)"/g), (m) => m[1]),
      ]);
      await self.skipWaiting();
    })(),
  ),
);
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  const path = new URL(e.request.url).pathname;
  if (
    path == "/" ||
    path.startsWith("/assets/") ||
    ["/icon.png", "/manifest.webmanifest"].includes(path)
  )
    e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
});
