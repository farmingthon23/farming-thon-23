/*
 * 최소 런타임 캐싱 서비스 워커
 * - 사전 캐싱(precache) 없음: 파일 변경 시 충돌/구버전 고착 방지
 * - 동일 출처 GET 요청만 처리 (API 등 외부 요청은 건드리지 않음)
 * - network-first, 실패(오프라인) 시에만 캐시 사용
 * - 배포 시 구캐시를 비우려면 CACHE_VERSION 값을 올린다
 */
const CACHE_VERSION = "v1";
const CACHE_NAME = "edu-bridge-runtime-" + CACHE_VERSION;

self.addEventListener("install", function () {
  self.skipWaiting();
});

self.addEventListener("activate", function (event) {
  event.waitUntil(
    caches
      .keys()
      .then(function (keys) {
        return Promise.all(
          keys
            .filter(function (key) {
              return key.indexOf("edu-bridge-runtime-") === 0 && key !== CACHE_NAME;
            })
            .map(function (key) {
              return caches.delete(key);
            })
        );
      })
      .then(function () {
        return self.clients.claim();
      })
  );
});

self.addEventListener("fetch", function (event) {
  const req = event.request;
  if (req.method !== "GET") return;

  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  event.respondWith(
    fetch(req)
      .then(function (res) {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(CACHE_NAME).then(function (cache) {
            cache.put(req, copy);
          });
        }
        return res;
      })
      .catch(function () {
        return caches.match(req);
      })
  );
});
