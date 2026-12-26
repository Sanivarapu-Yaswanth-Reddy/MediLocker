/* Health Portfolio service worker (served at /sw.js).

   It lets the app be installed and shows a friendly page when there is no connection.
   Privacy rule: only the app's own files (CSS, JavaScript, icons) and the offline page are
   ever stored on the device. Pages with health data always come from the server and are
   never cached, the same as the "Cache-Control: no-store" header the server sends. */
"use strict";

var CACHE = "health-portfolio-v3";   // v3: static files are versioned, so they are served from the cache
var PRECACHE = ["/offline", "/static/css/style.css", "/static/js/app.js", "/static/favicon.svg", "/static/icons.svg",
                "/static/icons/icon-192.png"];

self.addEventListener("install", function (event) {
  event.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(PRECACHE); })
    .then(function () { return self.skipWaiting(); }));
});

self.addEventListener("activate", function (event) {
  event.waitUntil(caches.keys().then(function (keys) {
    return Promise.all(keys.filter(function (k) { return k !== CACHE; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});

self.addEventListener("fetch", function (event) {
  var req = event.request;
  if (req.method !== "GET") return;                       // forms always go to the server
  var url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  if (url.pathname.indexOf("/static/") === 0) {
    // the app's own files carry their version (?v=...): the stored copy first, the network only for a new one
    event.respondWith(caches.match(req).then(function (hit) {
      return hit || fetch(req).then(function (res) {
        if (res.ok) {
          var copy = res.clone();
          caches.open(CACHE).then(function (c) { c.put(req, copy); });
        }
        return res;
      }).catch(function () { return caches.match(req, {ignoreSearch: true}); });
    }));
    return;
  }
  if (req.mode === "navigate") {
    // pages: always from the server; the offline page only when there is no connection
    event.respondWith(fetch(req).catch(function () { return caches.match("/offline"); }));
  }
  // everything else (downloads): straight to the network, never stored
});
