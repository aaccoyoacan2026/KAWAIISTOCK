/* Kawaii Stock · service worker
   - La página se pide siempre a internet primero (así ves la versión publicada más reciente)
     y, si no hay conexión o tarda más de 6 s, se abre la última copia guardada.
   - Íconos y stickers de mascotas se guardan para cargar al instante.
   - Firebase y demás servicios externos no pasan por aquí. */
const CACHE = 'kawaii-v2';
self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(['./index.html', './manifest.webmanifest', './icons/icon-192.png'])).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const r = e.request, u = new URL(r.url);
  if (r.method !== 'GET' || u.origin !== location.origin || u.pathname.startsWith('/__/')) return;   // /__/ = servicios de Firebase (inicio de sesión)
  if (r.mode === 'navigate' && /\/(index\.html)?$/.test(u.pathname) && !u.search.includes('catalogo')) {
    const copia = () => caches.match('./index.html');
    const red = fetch(r).then(res => { if (res.ok) { const cp = res.clone(); caches.open(CACHE).then(c => c.put('./index.html', cp)); } return res; });
    e.respondWith(Promise.race([red, new Promise(ok => setTimeout(ok, 6000)).then(copia).then(c => c || red)]).catch(copia));
  } else if (/\/(mascotas|icons)\//.test(u.pathname)) {
    e.respondWith(caches.match(r).then(hit => hit || fetch(r).then(res => { if (res.ok) { const cp = res.clone(); caches.open(CACHE).then(c => c.put(r, cp)); } return res; })));
  }
});
