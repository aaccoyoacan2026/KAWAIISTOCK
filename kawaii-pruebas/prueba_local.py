import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import asyncio, json, sys, os
import os, pathlib
AQUI = pathlib.Path(__file__).resolve().parent
os.chdir(AQUI / 'salida')
BASE = os.environ.get('KS_URL', 'http://localhost:8765/index.html')
INDEX = pathlib.Path(os.environ.get('KS_INDEX', AQUI.parent / 'public' / 'index.html'))
from playwright.async_api import async_playwright
APP=BASE
ZX=open(AQUI / 'libs' / 'zxing.min.js', encoding='utf8').read()
XL=open(AQUI / 'libs' / 'xlsx.full.min.js', encoding='utf8').read()
SEED = r"""
async () => {
  const now = Date.now();
  const ps = [
   { id:'p1', tipo:'individual', nombre:'Llavero Kuromi', categoria:'Llaveros', codigo:'7501234567890', costo:20, precioSugerido:0, precioVenta:50, stock:5, stockMin:1, piezas:[], foto:'', ar:1, ms:9, notas:'', creado:now, actualizado:now },
   { id:'p2', tipo:'individual', nombre:'Termo rosa', categoria:'Termos', codigo:'', costo:60, precioSugerido:0, precioVenta:150, stock:3, stockMin:1, piezas:[], foto:'', ar:1, ms:9, notas:'', creado:now, actualizado:now },
   { id:'p3', tipo:'individual', nombre:'Peluche Cinnamoroll grande edición especial', categoria:'Peluches', codigo:'', costo:100, precioSugerido:0, precioVenta:299.5, stock:2, stockMin:1, piezas:[], foto:'', ar:1, ms:9, notas:'', creado:now, actualizado:now },
   { id:'s1', tipo:'set', nombre:'Set chibi', categoria:'Figuras', codigo:'', costo:40, precioSugerido:0, precioVenta:100, stock:4, stockMin:1, foto:'', ar:1, ms:9, notas:'', creado:now, actualizado:now,
     piezas:[{id:'a',x:10,y:10,nombre:'Rojo',precio:'',vendida:false,cant:3},{id:'b',x:30,y:10,nombre:'Azul',precio:'',vendida:false}] } ];
  await DB.commit(ps.map(p => ['productos', p]));
}
"""
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(args=['--use-fake-ui-for-media-stream'])
        ctx = await b.new_context(viewport={'width':420,'height':900}, accept_downloads=True)
        await ctx.add_init_script("localStorage.setItem('ks_cfg', JSON.stringify({modo:'local',modoManual:true,tienda:'B&P'}))")
        errs=[]
        page = await ctx.new_page()
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.on('console', lambda m: m.type=='error' and errs.append(m.text))
        page.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
        async def r_zx(route): await route.fulfill(body=ZX, content_type='application/javascript')
        async def r_xl(route): await route.fulfill(body=XL, content_type='application/javascript')
        await page.route('**/@zxing/library@0.21.3/**', r_zx)
        await page.route('**/xlsx@0.18.5/**', r_xl)
        await page.goto(APP); await page.wait_for_timeout(1500)
        await page.evaluate(SEED); await page.wait_for_timeout(500)
        ev = page.evaluate
        # ---- T1 set con varias piezas iguales
        await ev("go('inventario')"); await page.wait_for_timeout(300)
        await ev("abrirDetalle('s1')"); await page.wait_for_timeout(300)
        await page.click('[data-act="selPz"][data-id="a"]'); await page.wait_for_timeout(150)
        assert await page.locator('.pz-cuantas').count()==1, 'stepper'
        await page.click('[data-act="selCant"][data-id="a"][data-d="1"]'); await page.click('[data-act="selCant"][data-id="a"][data-d="1"]')
        await page.wait_for_timeout(150)
        txt = await page.inner_text('[data-act="addSel"]'); print('addSel:', txt)
        assert 'Vender 3' in txt
        assert await page.locator('[data-act="selCant"][data-id="a"][data-d="1"]').is_disabled()
        await page.click('[data-act="selPz"][data-id="b"]'); await page.wait_for_timeout(100)
        print('btns', await page.inner_text('[data-act="addSel"]'), '|', await page.inner_text('[data-act="marcarPz"][data-v="1"]'))
        await page.screenshot(path='set_cantidades.png')
        await page.click('[data-act="selCant"][data-id="a"][data-d="-1"]'); await page.wait_for_timeout(100)
        assert 'Vender 3' in await page.inner_text('[data-act="addSel"]')  # 2 de a + 1 de b
        await page.click('[data-act="addSel"]'); await page.wait_for_timeout(300)
        cart = await ev("S.carrito"); print('cart', cart); assert cart[0]['piezas']==['a','a','b'] and cart[0]['cant']==3
        # salida con motivo: 2 de a
        await ev("Ops.marcar('s1', ['a','a','a','a'], true, 'Merma', '')"); await page.wait_for_timeout(300)
        p = await ev("S.productos.get('s1').piezas"); print('tras salida', p); assert p[0].get('vendida') and not p[0].get('cant')
        await ev("Ops.marcar('s1', ['a','a'], false, 'Devolución', '')"); await page.wait_for_timeout(300)
        p = await ev("S.productos.get('s1').piezas"); print('tras entrada', p); assert p[0].get('cant')==2
        await ev("S.carrito=[]; saveCart()")
        # ---- T2 lector físico (teclado rápido) en Vender sin foco
        await ev("closeSheet(); go('vender')"); await page.wait_for_timeout(400)
        await page.evaluate("document.activeElement.blur()")
        await page.keyboard.type('7501234567890', delay=8); await page.keyboard.press('Enter'); await page.wait_for_timeout(300)
        cart = await ev("S.carrito"); print('cart lector', cart); assert cart and cart[0]['pid']=='p1' and cart[0]['cant']==1
        # en el buscador
        await page.click('#qv'); await page.keyboard.type('7501234567890', delay=8); await page.keyboard.press('Enter'); await page.wait_for_timeout(300)
        cart = await ev("S.carrito"); assert cart[0]['cant']==2, cart
        assert await page.input_value('#qv') == ''
        # código desconocido → asignar a Termo
        await page.evaluate("document.activeElement.blur()")
        await page.keyboard.type('vt-01', delay=8); await page.keyboard.press('Enter'); await page.wait_for_timeout(400)
        assert await ev("S.view") == 'vender', 'atajo v se disparó'
        h = await page.inner_text('.sh-head h2'); print('sheet', h); assert 'sin registrar' in h
        await page.screenshot(path='sin_codigo.png')
        await page.click('[data-act="codAsignar"][data-id="p2"]'); await page.wait_for_timeout(500)
        print('p2 codigo', await ev("S.productos.get('p2').codigo"), 'cart', await ev("S.carrito.map(l=>l.pid+':'+l.cant)"))
        assert await ev("S.productos.get('p2').codigo") == 'vt-01'
        # set escaneado abre detalle
        await ev("Ops.guardar({...S.productos.get('s1'), codigo:'SETCHIBI'})"); await page.wait_for_timeout(300)
        await page.evaluate("document.activeElement.blur()")
        await page.keyboard.type('SETCHIBI', delay=8); await page.keyboard.press('Enter'); await page.wait_for_timeout(300)
        assert 'Set chibi' in await page.inner_text('.sh-head h2')
        await ev("closeSheet()"); await page.wait_for_timeout(200)
        # atajo lento sigue funcionando
        await page.keyboard.press('i'); await page.wait_for_timeout(300); assert await ev("S.view")=='inventario'
        # ---- T5 conteo
        await ev("S.invTab='conteo'; render()"); await page.wait_for_timeout(200)
        await page.click('[data-act="iniciarConteo"]'); await page.wait_for_timeout(300)
        for _ in range(2):
            await page.evaluate("document.activeElement.blur()")
            await page.keyboard.type('7501234567890', delay=8); await page.keyboard.press('Enter'); await page.wait_for_timeout(250)
        print('conteo', await ev("S.conteo.vals")); assert await ev("S.conteo.vals.p1")==2
        await page.screenshot(path='conteo_scan.png')
        await ev("S.conteo=null; guardarConteo(); S.invTab='productos'; render()")
        # ---- T6 compra
        await ev("abrirCompraNueva()"); await page.wait_for_timeout(300)
        await ev("alEscanear('7501234567890')"); await ev("alEscanear('7501234567890')"); await page.wait_for_timeout(200)
        its = await ev("ctx().items"); print('compra', its); assert its[0]['cant']==2
        await ev("alEscanear('999000111')"); await page.wait_for_timeout(200)
        assert await ev("ctx().np.codigo")=='999000111'
        await ev("cpBorrarBorrador(); closeSheet()"); await page.wait_for_timeout(300)
        # ---- T7 editor
        await ev("abrirEditor('p3')"); await page.wait_for_timeout(500)
        await page.click('[data-act="genCod"]'); v = await page.input_value('[data-f="codigo"]'); print('gen', v); assert v=='20000001'
        await page.fill('[data-f="codigo"]', '7501234567890'); await page.click('[data-act="guardar"]'); await page.wait_for_timeout(300)
        assert await ev("S.productos.get('p3').codigo")=='' , 'dup guardado'
        await page.fill('[data-f="codigo"]', ''); await ev("ACT.genCod()"); await page.click('[data-act="guardar"]'); await page.wait_for_timeout(500)
        assert await ev("S.productos.get('p3').codigo")=='20000001'
        # ---- T8 etiquetas
        await ev("Ops.guardar({ ...S.productos.get('p2'), id:'p4', nombre:'Taza Hello', codigo:'' })"); await page.wait_for_timeout(300)
        await ev("abrirEtiquetas()"); await page.wait_for_timeout(300)
        await page.click('[data-act="etqGenerar"]'); await page.wait_for_timeout(600)
        print('codigos', await ev("[...S.productos.values()].map(p=>p.nombre+':'+p.codigo)"))
        await page.click('[data-act="etqVer"][data-v="todos"]'); await page.wait_for_timeout(200)
        await page.click('[data-act="etqN"][data-id="p1"][data-d="1"]'); await page.click('[data-act="etqN"][data-id="p3"][data-d="1"]'); await page.wait_for_timeout(200)
        await page.screenshot(path='etiquetas_d110.png', full_page=False)
        async with page.expect_download() as dl:
            await page.click('[data-act="etqExcel"]')
        d = await dl.value; await d.save_as('etq.xlsx'); print('xlsx', d.suggested_filename)
        await page.click('[data-act="etqFmt"][data-v="b1"]'); await page.wait_for_timeout(200)
        await page.locator('#etPrev').screenshot(path='prev_b1.png')
        await page.click('[data-act="etqFmt"][data-v="d110"]'); await page.wait_for_timeout(200)
        await page.locator('#etPrev').screenshot(path='prev_d110.png')
        # decodificar las etiquetas con ZXing (verifica el Code128)
        res = await ev("""async () => { await cargarZXing(); const out = {};
          for (const [code, fmt] of [['20000001','d110'],['vt-01','d110'],['7501234567890','d110'],['SETCHIBI','b1'],['20000004','carta'],['12345','d110']]) {
            const p = { ...S.productos.get('p1'), codigo: code }, cv = etqCanvas(p, fmt, { nom: true, pre: true }, fmt === 'carta' ? 12 : 8);
            const big = document.createElement('canvas'); big.width = cv.width * 3 + 60; big.height = cv.height * 3 + 60; const g = big.getContext('2d'); g.fillStyle='#fff'; g.fillRect(0,0,big.width,big.height); g.imageSmoothingEnabled=false; g.drawImage(cv, 30, 30, cv.width*3, cv.height*3);
            try { const r = await new ZXing.BrowserMultiFormatReader().decodeFromImageUrl(big.toDataURL()); out[code] = [r.getText(), r.getBarcodeFormat()]; } catch (e) { out[code] = 'ERR ' + e; } }
          return out; }""")
        print('decode', res)
        for k,v in res.items(): assert isinstance(v, list) and v[0]==k, (k,v)
        # PNG
        n0 = 0
        downs=[]
        page.on('download', lambda d: downs.append(d.suggested_filename))
        await page.click('[data-act="etqPNG"]'); await page.wait_for_timeout(1200); print('png', downs)
        # carta
        await page.click('[data-act="etqFmt"][data-v="carta"]'); await page.wait_for_timeout(200)
        await page.click('[data-act="etqCarta"]'); await page.wait_for_timeout(800)
        print('iframe imgs', await ev("document.querySelector('iframe')?.contentDocument.images.length"))
        # guarda la imagen de etiqueta para la prueba de cámara
        url = await ev("etqCanvas({ ...S.productos.get('p1') }, 'd110', { nom: true, pre: true }).toDataURL()")
        import base64; open('lbl.png','wb').write(base64.b64decode(url.split(',')[1]))
        print('ERRORES', errs)
        await b.close()
asyncio.run(main())
