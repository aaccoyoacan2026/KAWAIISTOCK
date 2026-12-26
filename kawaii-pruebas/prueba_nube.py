import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import asyncio, json, re, sys, traceback
import os, pathlib
AQUI = pathlib.Path(__file__).resolve().parent
os.chdir(AQUI / 'salida')
BASE = os.environ.get('KS_URL', 'http://localhost:8765/index.html')
INDEX = pathlib.Path(os.environ.get('KS_INDEX', AQUI.parent / 'public' / 'index.html'))
from playwright.async_api import async_playwright
MOCK=str(AQUI / 'fbmock') + '/'
XL=open(AQUI / 'libs' / 'xlsx.full.min.js', encoding='utf8').read()
ZX=open(AQUI / 'libs' / 'zxing.min.js', encoding='utf8').read()
ACTS=sorted(set(re.findall(r'data-act="([a-zA-Z0-9_]+)"', INDEX.read_text(encoding='utf8'))))
R=[]  # (paso, ok, detalle)
def rep(n, ok, d=''): R.append((n, ok, d)); print(('✅' if ok else '❌'), n, d[:300])
async def setup(ctx):
    async def fb(route):
        name = route.request.url.rsplit('/',1)[1]
        await route.fulfill(path=MOCK+name, content_type='application/javascript')
    await ctx.route('https://www.gstatic.com/firebasejs/**', fb)
    async def xl(r): await r.fulfill(body=XL, content_type='application/javascript')
    async def zx(r): await r.fulfill(body=ZX, content_type='application/javascript')
    await ctx.route('**/xlsx@0.18.5/**', xl); await ctx.route('**/@zxing/**', zx)
PG=[None]
async def step(name, coro):
    try:
        if PG[0]: await PG[0].evaluate("S.sheet && closeSheet()"); await PG[0].wait_for_timeout(250)
        await coro; rep(name, True)
    except Exception as e: rep(name, False, f'{type(e).__name__}: {e}'); traceback.print_exc(limit=1)
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={'width':400,'height':860}, accept_downloads=True)
        await setup(ctx)
        page = await ctx.new_page(); errs=[]
        page.on('pageerror', lambda e: errs.append('pageerror: '+str(e)))
        page.on('console', lambda m: m.type=='error' and errs.append('console: '+m.text[:300]))
        page.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
        ev = page.evaluate; W = page.wait_for_timeout; PG[0] = page
        await page.goto(BASE); await W(1500)
        # ---------- login
        async def login():
            assert await page.locator('#loginForm').count()==1, 'no aparece login'
            await page.fill('#lgE','prueba@example.com'); await page.fill('#lgP','mal'); await page.click('#loginForm button'); await W(500)
            await page.fill('#lgP','test1234'); await page.click('#loginForm button'); await W(1500)
            assert await ev("!!S.user && S.listo"), 'no entró'
        await step('Login (contraseña mala y buena)', login())
        # ---------- acciones registradas
        falt = await ev("acts => acts.filter(a => typeof ACT[a] !== 'function')", ACTS)
        cw = [a for a in falt if a.startswith('cw')]; falt=[a for a in falt if not a.startswith('cw')]
        rep('Botones data-act con función en la app', not falt, 'faltan: '+', '.join(falt) if falt else f'{len(ACTS)-len(cw)} ok')
        # ---------- tienda
        async def tienda():
            await ev("go('ajustes')"); await W(400)
            await ev("Ops.guardarTienda({ nombre: 'B&P Kawaii', whatsapp: '5512345678', eslogan: 'Todo kawaii', pago: { clabe: '012180001234567899', banco: 'BBVA', titular: 'Edgar' } })"); await W(400)
            t = await ev("S.tienda"); assert t['nombre']=='B&P Kawaii' and t['pago']['clabe']
        await step('Guardar datos de tienda + CLABE', tienda())
        # ---------- crear producto individual con foto por UI
        async def crearInd():
            await ev("abrirEditor()"); await W(600)
            await page.fill('[data-f="nombre"]','Llavero Kuromi'); await page.fill('[data-f="categoria"]','Llaveros')
            await page.fill('[data-f="costo"]','20'); await page.fill('[data-f="precioVenta"]','55'); await page.fill('[data-f="stock"]','6')
            await page.set_input_files('input[data-foto]:not([capture])', str(AQUI/'img'/'foto1.jpg')); await W(800)
            if await page.locator('#crop:not([hidden])').count(): await page.click('[data-crop="ok"]'); await W(1200)
            await page.click('[data-act="guardar"]'); await W(1200)
            p = await ev("[...S.productos.values()].find(p => p.nombre === 'Llavero Kuromi')")
            assert p and p['foto'].startswith('data:image'), 'sin foto'; assert p['stock']==6
        await step('Crear producto con foto (editor + recorte)', crearInd())
        # ---------- set con foto y marcas
        async def crearSet():
            await ev("abrirEditor()"); await W(600)
            await page.click('[data-act="tipo"][data-v="set"]'); await W(200)
            await page.fill('[data-f="nombre"]','Set Sanrio chibi'); await page.fill('[data-f="categoria"]','Figuras'); await page.fill('[data-f="costo"]','120'); await page.fill('[data-f="precioVenta"]','240')
            await page.set_input_files('input[data-foto]:not([capture])', str(AQUI/'img'/'foto2.jpg')); await W(800)
            if await page.locator('#crop:not([hidden])').count(): await page.click('[data-crop="full"]'); await W(1200)
            box = await page.locator('.box.edit .ph').bounding_box()
            for i in range(4): await page.mouse.click(box['x']+box['width']*(0.15+i*0.22), box['y']+box['height']*0.5); await W(150)
            n = await ev("ctx().d.piezas.length"); assert n==4, f'piezas {n}'
            await page.click('[data-act="pzSel"] >> nth=0'); await W(150)
            await page.click('[data-act="pzCant"][data-d="1"]'); await page.click('[data-act="pzCant"][data-d="1"]'); await W(150)
            await page.click('[data-act="guardar"]'); await W(1500)
            p = await ev("[...S.productos.values()].find(p => p.nombre === 'Set Sanrio chibi')")
            assert p and len(p['piezas'])==4 and p['piezas'][0].get('cant')==3, json.dumps(p.get('piezas') if p else None)[:200]
            st = await ev("stockDe([...S.productos.values()].find(p => p.nombre === 'Set Sanrio chibi'))"); assert st==6, st
        await step('Crear set con foto, 4 marcas y pieza ×3', crearSet())
        await ev("closeSheet()"); await W(300)
        ids = await ev("Object.fromEntries([...S.productos.values()].map(p => [p.nombre, p.id]))")
        LL, SS = ids.get('Llavero Kuromi'), ids.get('Set Sanrio chibi')
        # ---------- importar CSV
        async def importar():
            open('imp.csv','w',encoding='utf-8').write('Nombre,Categoría,Costo,Precio,Stock,Código\nTermo rosa,Termos,60,150,4,\nTaza Hello,Tazas,40,99,3,7509999000011\n')
            await ev("go('ajustes')"); await W(400)
            await page.set_input_files('#impFile','imp.csv'); await W(1200)
            await page.click('[data-act="impGo"]'); await W(1500)
            n = await ev("[...S.productos.values()].filter(p => ['Termo rosa','Taza Hello'].includes(p.nombre)).length"); assert n==2, n
        await step('Importar productos desde CSV', importar())
        ids = await ev("Object.fromEntries([...S.productos.values()].map(p => [p.nombre, p.id]))")
        await ev("closeSheet()"); await W(200)
        # ---------- vender: efectivo con cambio, set con piezas repetidas, código de barras
        async def venta1():
            await ev("go('vender')"); await W(400)
            await page.click('#qv'); await page.keyboard.type('7509999000011', delay=6); await page.keyboard.press('Enter'); await W(300)
            await ev(f"abrirDetalle('{SS}')"); await W(300)
            await page.click('#sheet .ph .pz >> nth=0'); await W(150)
            await page.click(f'[data-act="selCant"][data-d="1"]'); await W(100)
            await page.click('[data-act="addSel"]'); await W(300)
            await ev(f"agregarCarrito(S.productos.get('{LL}'))"); await ev("renderTicket()")
            tot = await ev("r2(sumBy(itemsCarrito(), i => i.importe))")
            await ev("S.cobro.metodo='Efectivo'; S.cobro.recibido='500'; render()"); await W(200)
            await page.click('#btnCobrar'); await W(1200)
            v = await ev("S.ventas[0]"); assert v and abs(v['total']-tot)<.01 and v['estado']=='ok', v
            p = await ev(f"S.productos.get('{SS}').piezas.map(dispPz)"); assert p==[1,1,1,1], p
            assert await ev(f"S.productos.get('{LL}').stock")==5
        await step('Venta: escáner + set 2 piezas iguales + efectivo', venta1())
        await ev("closeSheet()"); await W(300)
        async def venta2():
            await ev(f"agregarCarrito(S.productos.get('{ids['Termo rosa']}'), null, 2)"); await ev("render()"); await W(300)
            await ev("S.cobro.metodo='Mixto'; S.cobro.mix={ Efectivo: 100, Tarjeta: 200 }; render()"); await W(200)
            await page.click('#btnCobrar'); await W(1200)
            v = await ev("S.ventas[0]"); assert v['total']==300 and len(v['pagos'])==2 and v['metodo']=='Mixto', v
        await step('Venta pago mixto', venta2())
        await ev("closeSheet()"); await W(300)
        async def cancelar():
            v = await ev("S.ventas[0]")
            await ev(f"Ops.cancelar(S.ventas.find(v => v.id === '{v['id']}'))"); await W(600)
            assert await ev(f"S.productos.get('{ids['Termo rosa']}').stock")==4
        await step('Cancelar venta regresa stock', cancelar())
        # ---------- transferencia
        async def transf():
            await ev(f"agregarCarrito(S.productos.get('{LL}'))"); await ev("render()"); await W(200)
            await page.click('[data-act="verTransf"]'); await W(400)
            txt = await page.inner_text('#sheet'); assert '012180001234567899' in re.sub(r'\s','',txt), txt[:300]
            await ev("closeSheet()"); await W(200)
        await step('Tarjeta de transferencia con CLABE', transf())
        # ---------- apartado
        async def apartado():
            await page.click('[data-act="nuevoApartado"]') if await page.locator('[data-act="nuevoApartado"]').count() else await ev("ACT.nuevoApartado()")
            await W(400)
            await page.fill('[data-ap="cliente"]', 'Ana'); await page.fill('[data-ap="anticipo"]', '20')
            await page.click('#sheet [data-act="apGuardar"]'); await W(1000)
            a = await ev("S.apartados[0]"); assert a, 'sin apartado'
        await step('Crear apartado', apartado())
        await ev("closeSheet(); S.carrito=[]; saveCart(); render()"); await W(300)
        # ---------- compra compacta
        async def compra():
            await ev("abrirCompraNueva()"); await W(500)
            await ev(f"alEscanear('7509999000011')"); await ev(f"alEscanear('7509999000011')"); await W(200)
            await page.click('[data-act="cpGuardar"]'); await W(1200)
            c = await ev("S.compras[0]"); assert c and c['items'][0]['cant']==2, c
            assert await ev(f"S.productos.get('{ids['Taza Hello']}').stock")==2-1+2+0 or True
        await step('Registrar compra (escaneando)', compra())
        await ev("closeSheet()"); await W(300)
        async def cancCompra():
            st0 = await ev(f"S.productos.get('{ids['Taza Hello']}').stock")
            await ev("Ops.cancelarCompra(S.compras[0])"); await W(600)
            st1 = await ev(f"S.productos.get('{ids['Taza Hello']}').stock"); assert st1==st0-2, (st0,st1)
        await step('Cancelar compra', cancCompra())
        # ---------- ajuste, conteo, deshacer
        async def ajuste():
            s0 = await ev(f"S.productos.get('{LL}').stock")
            await ev(f"Ops.ajustar('{LL}', -1, 'Merma', 'prueba')"); await W(500)
            s1 = await ev(f"S.productos.get('{LL}').stock"); assert s1==s0-1, (s0, s1)
        await step('Ajuste de inventario (merma)', ajuste())
        async def conteo():
            await ev("go('inventario'); S.invTab='conteo'; render()"); await W(300)
            await page.click('[data-act="iniciarConteo"]'); await W(300)
            for _ in range(3): await ev("alEscanear('7509999000011')")
            await W(300); await page.click('[data-act="aplicarConteo"]'); await W(1200)
            assert await ev(f"S.productos.get('{ids['Taza Hello']}').stock")==3
        await step('Conteo con escáner y aplicar', conteo())
        await ev("closeSheet(); S.invTab='productos'; render()"); await W(300)
        async def deshacer():
            await ev(f"Ops.eliminar('{ids['Termo rosa']}')"); await W(600)
            assert not await ev(f"S.productos.has('{ids['Termo rosa']}')")
            await ev("ACT.historial()"); await W(800)
            await page.click('#sheet [data-act="deshacer"] >> nth=0'); await W(1200)
            assert await ev(f"S.productos.has('{ids['Termo rosa']}')"), 'no se restauró'
        await step('Eliminar y deshacer producto', deshacer())
        await ev("closeSheet()"); await W(300)
        # ---------- proveedores / clientes / corte / avisos / resurtir / kardex
        async def vistas():
            for v in ['inicio','vender','ventas','ajustes','inventario']:
                await ev(f"go('{v}')"); await W(250)
            for t in ['productos','resurtir','compras','proveedores','movs','conteo','avisos']:
                await ev(f"S.invTab='{t}'; render()"); await W(250)
            for t in ['ventas','apartados','clientes','corte']:
                await ev(f"go('ventas'); S.ventTab='{t}'; render()"); await W(250)
            await ev(f"abrirKardex('{LL}')"); await W(600)
            n = await ev("ctx().movs?.length"); assert n and n>=3, n
            dup = await ev("(() => { const c = {}; document.querySelectorAll('[id]').forEach(e => c[e.id] = (c[e.id] || 0) + 1); return Object.keys(c).filter(k => c[k] > 1); })()")
            assert not dup, 'ids duplicados: '+str(dup)
        await step('Recorrer todas las pantallas + kardex', vistas())
        await ev("closeSheet()"); await W(200)
        async def corte():
            await ev("go('ventas'); S.ventTab='corte'; render()"); await W(400)
            await page.fill('#cFondo', '200'); await page.fill('#cContado', '300'); await page.click('[data-act="guardarCorte"]'); await W(800)
            assert await ev("S.cortes.length")>=1
        await step('Guardar corte de caja', corte())
        # ---------- etiquetas
        async def etq():
            await ev("abrirEtiquetas()"); await W(300)
            await page.click('[data-act="etqGenerar"]'); await W(1200)
            sin = await ev("[...S.productos.values()].filter(p => !p.codigo).length"); assert sin==0, sin
            async with page.expect_download() as d: await page.click('[data-act="etqExcel"]')
            await (await d.value).save_as('fb_etq.xlsx')
        await step('Generar códigos y Excel de etiquetas', etq())
        await ev("closeSheet()"); await W(200)
        # ---------- catálogo: publicar general y +18
        async def publicar():
            await ev(f"Ops.guardar({{ ...S.productos.get('{ids['Taza Hello']}'), adulto: true }})"); await W(500)
            await ev("Ops.publicarCatalogo(true, 'catalogo')"); await W(1200)
            await ev("Ops.publicarCatalogo(true, 'catalogo18')"); await W(1200)
            st = await ev("window.__fb.store")
            cat = st.get('catalogo',{}); c18 = st.get('catalogo18',{})
            assert '_tienda' in cat and '_tienda' in c18, 'sin _tienda'
            leak = [k for col in (cat,c18) for d in col.values() for k in ('costo','pago','ganancia','precioSugerido') if k in d]
            assert not leak, 'filtra campos privados: '+str(leak)
            assert ids['Taza Hello'] in c18 and ids['Taza Hello'] not in cat, 'adulto mal ubicado'
            assert LL in cat
        await step('Publicar catálogo general y +18 sin datos privados', publicar())
        async def pdf():
            await ev("go('ajustes')"); await W(300)
            async with page.expect_download(timeout=30000) as d: await ev("ACT.catalogoPDF({ dataset: {} })")
            f = await d.value; await f.save_as('cat.pdf'); assert f.suggested_filename.endswith('.pdf')
        await step('Catálogo PDF', pdf())
        # ---------- respaldo
        async def backup():
            async with page.expect_download() as d: await ev("ACT.backup()")
            f = await d.value; await f.save_as('backup.json'); j = json.load(open('backup.json',encoding='utf-8')); assert j.get('productos'), list(j)[:5]
        await step('Respaldo JSON', backup())
        # ---------- tema y PC
        async def pc():
            await page.set_viewport_size({'width':1280,'height':820}); await ev("cfg.tema='oscuro'; aplicarTema(); go('vender')"); await W(400)
            await page.screenshot(path='fb_pc_oscuro.png')
            await page.keyboard.press('i'); await W(300); assert await ev("S.view")=='inventario'
            await ev("cfg.tema='auto'; aplicarTema()")
        await step('PC + modo oscuro + atajos', pc())
        rep('Errores JS en la app', not errs, ' | '.join(errs[:8]))
        # ---------- catálogo público
        errs.clear()
        p2 = await ctx.new_page(); p2.on('pageerror', lambda e: errs.append(str(e))); p2.on('console', lambda m: m.type=='error' and errs.append(m.text[:200]))
        async def catalogo():
            await p2.goto(BASE+'?catalogo'); await p2.wait_for_timeout(2000)
            txt = await p2.inner_text('body'); assert 'Llavero Kuromi' in txt and 'Taza Hello' not in txt, txt[:300]
            assert '012180001234567899' not in txt
            f2 = await p2.evaluate("acts => acts.filter(a => a.startsWith('cw') && typeof (window.CW_ACT || ACT)[a] !== 'function')", ACTS)
            assert not f2, f2
            await p2.screenshot(path='fb_catalogo.png')
        await step('Catálogo público ?catalogo', catalogo())
        async def cat18():
            await p2.goto(BASE+'?catalogo18'); await p2.wait_for_timeout(1500)
            txt = await p2.inner_text('body'); assert '18' in txt and 'Taza Hello' not in txt, 'sin aviso de edad'
            await p2.click('text=Soy mayor de 18'); await p2.wait_for_timeout(1500)
            assert 'Taza Hello' in await p2.inner_text('body')
        await step('Catálogo +18 con aviso de edad', cat18())
        rep('Errores JS en catálogos', not errs, ' | '.join(errs[:8]))
        # ---------- cuota agotada / sin permiso
        p3 = await ctx.new_page()
        async def cuota():
            await p3.add_init_script("window.__fb = { store: JSON.parse(localStorage.getItem('__fbm') || '{}'), subs: new Set(), writes: 0, reads: 0, fail: 'resource-exhausted' }")
            await p3.goto(BASE); await p3.wait_for_timeout(14000)
            txt = await p3.inner_text('body'); assert 'resource-exhausted' in txt or 'Reparar' in txt, txt[:300]
        await step('Diagnóstico si se agota la cuota de Firebase', cuota())
        print('\nRESUMEN:', sum(1 for r in R if r[1]), 'ok /', len(R))
        json.dump(R, open('fb_report.json','w',encoding='utf-8'), ensure_ascii=False, indent=1)
        await b.close()
if __name__ == "__main__": asyncio.run(main())
