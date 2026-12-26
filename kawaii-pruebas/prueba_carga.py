import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
# Carga de la app: ningún fallo debe dejarla en "Cargando tu tienda…" ni en la pantalla del logo.
import asyncio, http.server, json, os, threading, time
from playwright.async_api import async_playwright
import prueba_nube as T

SET = {'id': 's0', 'tipo': 'set', 'nombre': 'Set sin piezas', 'categoria': 'Figuras', 'costo': 10, 'precioVenta': 100, 'stock': 1, 'foto': '', 'creado': 1, 'actualizado': 1}
# Falla una sola colección; el resto responde normal.
FALLA = """(([col, code, data]) => {
  localStorage.setItem('__fbu', JSON.stringify({ email: 'prueba@example.com', uid: 'u' })); localStorage.setItem('__fbm', JSON.stringify(data));
  const store = data; if (col) Object.defineProperty(store, col, { enumerable: false, get() { throw Object.assign(new Error('mock failure'), { code }); } });
  window.__fb = { store, subs: new Set(), writes: 0, reads: 0, fail: null };
})(%s)"""

async def abrir(b, col=None, code=None, data=None):
    ctx = await b.new_context(viewport={'width': 400, 'height': 860}, service_workers='block'); await T.setup(ctx)
    page = await ctx.new_page(); await page.add_init_script(FALLA % json.dumps([col, code, data or {}]))
    await page.goto(T.BASE); await page.wait_for_timeout(1500); return page

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        async def error_fijo(col, code):
            p = await abrir(b, col, code)
            await p.wait_for_timeout(4000)                       # el aviso flotante ya desapareció
            await p.evaluate("dispatchEvent(new Event('online')); render()")   # un repintado no debe borrar el error
            txt = await p.inner_text('#main'); print('  ', txt[:200].replace('\n', ' | '))
            assert code in txt and 'Reintentar' in txt and 'Cargando' not in txt, txt[:300]
            await p.context.close()
        await T.step('Ventas sin cuota: error claro y fijo', error_fijo('ventas', 'resource-exhausted'))
        await T.step('Productos sin permiso: error claro y fijo', error_fijo('productos', 'permission-denied'))
        async def set_sin_piezas():
            p = await abrir(b, data={'productos': {'s0': SET}})
            for v in ['inicio', 'inventario', 'vender', 'ventas', 'ajustes']:
                await p.evaluate(f"go('{v}')"); await p.wait_for_timeout(200)
                txt = await p.inner_text('#main'); assert 'Algo salió mal' not in txt and 'Cargando tu tienda' not in txt, f'{v}: {txt[:300]}'
            await p.evaluate("abrirDetalle('s0')"); await p.wait_for_timeout(300); assert 'Set sin piezas' in await p.inner_text('#sheet')
            await p.context.close()
        await T.step('Set sin piezas: la app abre', set_sin_piezas())
        await T.step('Internet que no responde: abre la copia guardada', sin_respuesta(b))
        async def fuentes():
            ctx = await b.new_context(service_workers='block'); await T.setup(ctx)
            await ctx.route('https://fonts.googleapis.com/**', lambda r: None)   # nunca contesta
            await ctx.add_init_script("localStorage.setItem('ks_cfg', JSON.stringify({modo:'local',modoManual:true}))")
            p = await ctx.new_page(); await p.goto(T.BASE, wait_until='commit')
            await p.wait_for_function("typeof S !== 'undefined' && S.listo", timeout=6000); await ctx.close()
        await T.step('Google Fonts que no responde: la app abre', fuentes())
        print('\nRESUMEN:', sum(1 for r in T.R if r[1]), 'ok /', len(T.R))
        await b.close()

async def sin_respuesta(b):
    colgado = threading.Event()
    class H(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a): super().__init__(*a, directory=str(T.INDEX.parent))
        def do_GET(self):
            if colgado.is_set() and self.path.split('?')[0] in ('/', '/index.html'): time.sleep(40); return
            super().do_GET()
        def log_message(self, *a): pass
    s = http.server.ThreadingHTTPServer(('localhost', 0), H); s.daemon_threads = True; threading.Thread(target=s.serve_forever, daemon=True).start()
    url = f'http://localhost:{s.server_port}/index.html'
    ctx = await b.new_context(); await ctx.route('https://fonts.googleapis.com/**', lambda r: r.abort())
    try:
        await ctx.add_init_script("localStorage.setItem('ks_cfg', JSON.stringify({modo:'local',modoManual:true}))")
        p = await ctx.new_page(); await p.goto(url); await p.wait_for_function("navigator.serviceWorker.ready.then(() => true)", timeout=8000); await p.wait_for_timeout(1000)
        await p.reload(); assert await p.evaluate("!!navigator.serviceWorker.controller"), 'el service worker no controla la página'
        colgado.set(); t = time.time(); await p.goto(url, timeout=20000, wait_until='commit'); await p.wait_for_function('S.listo', timeout=5000)
        print(f'   abrió en {time.time() - t:.1f} s')
    finally: await ctx.close(); s.shutdown()
asyncio.run(main())
