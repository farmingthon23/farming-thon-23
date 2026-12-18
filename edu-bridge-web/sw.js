// Never cache authenticated pages or API responses. Outbox handles offline records.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", event => event.waitUntil((async () => {
  for (const key of await caches.keys()) {
    if (key.startsWith("edu-bridge-runtime-")) await caches.delete(key);
  }
  await self.clients.claim();
})()));
