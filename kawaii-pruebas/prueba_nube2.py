import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import asyncio, json
from playwright.async_api import async_playwright
import prueba_nube as T
async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(); ctx = await b.new_context(viewport={'width':400,'height':860}, accept_downloads=True); await T.setup(ctx)
        page = await ctx.new_page(); errs=[]
        page.on('pageerror', lambda e: errs.append(str(e))); page.on('console', lambda m: m.type=='error' and errs.append(m.text[:200]))
        page.on('dialog', lambda d: asyncio.ensure_future(d.accept()))
        ev=page.evaluate; W=page.wait_for_timeout; T.PG[0]=page
        await page.goto(T.BASE); await W(1200)
        await page.fill('#lgE','prueba@example.com'); await page.fill('#lgP','test1234'); await page.click('#loginForm button'); await W(1500)
        now = "Date.now()"
        await ev("""DB.commit([['productos', { id:'i1', tipo:'individual', nombre:'Peluche', categoria:'Peluches', codigo:'P1', costo:50, precioSugerido:0, precioVenta:200, stock:3, stockMin:1, piezas:[], foto:'', ar:1, ms:9, notas:'', creado:Date.now(), actualizado:Date.now() }],
          ['productos', { id:'s9', tipo:'set', nombre:'Set gatos', categoria:'Figuras', codigo:'S9', costo:60, precioSugerido:0, precioVenta:120, stock:3, stockMin:1, foto:'', ar:1, ms:9, notas:'', creado:Date.now(), actualizado:Date.now(),
            piezas:[{id:'g1',x:10,y:10,nombre:'Negro',precio:'',vendida:false,cant:2},{id:'g2',x:40,y:10,nombre:'Blanco',precio:'',vendida:false}] }]])"""); await W(600)
        async def ap_flow():
            await ev("go('vender'); agregarCarrito(S.productos.get('i1')); agregarCarrito(S.productos.get('s9'), ['g1','g1']); render()"); await W(300)
            await ev("ACT.nuevoApartado()"); await W(300); await page.fill('[data-ap="cliente"]','Luz'); await page.fill('[data-ap="anticipo"]','100')
            await page.click('#sheet [data-act="apGuardar"]'); await W(1000)
            ap = await ev("S.apartados[0]"); assert ap and ap['total']==320 and ap['pagado']==100, ap
            st = await ev("[stockDe(S.productos.get('i1')), S.productos.get('s9').piezas.map(dispPz)]"); print('  reservado', st)
            await ev(f"abrirApartado('{ap['id']}')"); await W(300); await page.fill('#abM','220'); await page.click('[data-act="abonar"]'); await W(800)
            assert await ev("S.apartados[0].saldo")==0
            await page.click('[data-act="liquidar"]'); await W(1200)
            v = await ev("S.ventas[0]"); assert v['origen']=='apartado' and v['total']==320, v
            st2 = await ev("[stockDe(S.productos.get('i1')), S.productos.get('s9').piezas.map(dispPz), S.apartados[0].estado]"); print('  entregado', st2)
            assert st2[0]==2 and st2[1]==[0,1], st2
        await T.step('Apartado: anticipo, abono, entrega', ap_flow())
        async def ap_cancel():
            await ev("S.carrito=[]; agregarCarrito(S.productos.get('i1')); render()"); await W(200)
            await ev("ACT.nuevoApartado()"); await W(300); await page.fill('[data-ap="cliente"]','Mar'); await page.fill('[data-ap="anticipo"]','50')
            await page.click('#sheet [data-act="apGuardar"]'); await W(1000)
            ap = await ev("S.apartados.find(a => a.cliente === 'Mar')")
            await ev(f"abrirApartado('{ap['id']}')"); await W(300); await page.click('[data-act="cancelarApartado"]'); await W(1200)
            st = await ev("stockDe(S.productos.get('i1'))"); ap2 = await ev("S.apartados.find(a => a.cliente === 'Mar')")
            print('  cancelado', st, ap2['estado']); assert st==2 and ap2['estado']=='cancelado'
        await T.step('Apartado: cancelar con reembolso', ap_cancel())
        # ---------- dos dispositivos a la vez (el segundo trae una copia vieja del documento)
        async def cancel_doble():
            r = await ev("""async () => {
              const v = { id:'vd', fecha:Date.now(), items:[{ pid:'i1', nombre:'Peluche', tipo:'individual', cant:1, costo:50, precio:200, importe:200 }], subtotal:200, descuento:0, total:200, pagos:[{metodo:'Efectivo',monto:200}], metodo:'Efectivo', estado:'ok' };
              const st = () => stockDe(S.productos.get('i1')), espera = () => new Promise(r => setTimeout(r, 200)), s0 = st();
              await Ops.vender(v); await espera(); const s1 = st(), vieja = structuredClone(S.ventas.find(x => x.id === 'vd'));
              const dos = await Promise.allSettled([Ops.cancelar(vieja), Ops.cancelar(vieja)]);
              const tarde = await Promise.allSettled([Ops.cancelar(vieja)]); await espera();
              return { s0, s1, s2: st(), ok: [...dos, ...tarde].filter(x => x.status === 'fulfilled').length, movs: (await DB.todos('movimientos')).filter(m => m.ref === 'vd' && m.tipo === 'cancelacion').length };
            }"""); print('  ', r)
            assert r['s1']==r['s0']-1 and r['s2']==r['s0'] and r['ok']==1 and r['movs']==1, r
        await T.step('Cancelar la misma venta dos veces no cambia el stock', cancel_doble())
        async def abono_doble():
            r = await ev("""async () => {
              const espera = () => new Promise(r => setTimeout(r, 200)), st = () => stockDe(S.productos.get('i1')), s0 = st(), ve = () => S.apartados.find(x => x.id === 'ad');
              await Ops.apartar({ id:'ad', fecha:Date.now(), cliente:'Sol', items:[{ pid:'i1', nombre:'Peluche', tipo:'individual', cant:1, costo:50, precio:200, importe:200 }], subtotal:200, descuento:0, total:200, pagos:[], pagado:0, saldo:200, estado:'activo' }); await espera();
              const vieja = structuredClone(ve()), abono = monto => Ops.abonar(vieja, { fecha:Date.now(), metodo:'Efectivo', monto }), falla = p => p.then(() => false, () => true);
              await Promise.all([abono(100), abono(50)]); await espera(); const a = ve();
              const pasado = await falla(abono(100)), entregaVieja = await falla(Ops.liquidar(vieja, { id:'vx', fecha:Date.now(), items:vieja.items, total:200, pagos:[], estado:'ok' })), cancelaVieja = await falla(Ops.cancelarApartado(vieja, null)); await espera();
              const igual = JSON.stringify(ve()) === JSON.stringify(a), buena = structuredClone(ve());
              await Ops.cancelarApartado(buena, null); const otra = await falla(Ops.cancelarApartado(buena, null)), tarde = await falla(abono(10)); await espera();
              return { montos: a.pagos.map(x => x.monto).sort(), pagado: a.pagado, saldo: a.saldo, pasado, entregaVieja, cancelaVieja, igual, otra, tarde, s0, s1: st() };
            }"""); print('  ', r)
            assert sorted(r['montos'])==[50,100] and r['pagado']==150 and r['saldo']==50, r
            assert all(r[k] for k in ['pasado','entregaVieja','cancelaVieja','igual','otra','tarde']) and r['s1']==r['s0'], r
        await T.step('Dos abonos simultáneos se conservan', abono_doble())
        async def restore():
            async with page.expect_download() as d: await ev("ACT.backup()")
            f = await d.value; await f.save_as('bk2.json')
            await ev("Ops.eliminar('i1')"); await W(500); assert not await ev("S.productos.has('i1')")
            await ev("go('ajustes')"); await W(300); await page.set_input_files('#restore','bk2.json'); await W(2000)
            assert await ev("S.productos.has('i1')"), 'no restauró'
        await T.step('Respaldo y restaurar', restore())
        async def pedido():
            await ev("Ops.guardarTienda({ nombre: 'B&P', whatsapp: '5512345678' })"); await W(400)
            await ev("Ops.publicarCatalogo(true, 'catalogo')"); await W(1000)
            p2 = await ctx.new_page(); p2.on('pageerror', lambda e: errs.append('cat: '+str(e)))
            await p2.add_init_script("window.open = (u) => { window.__abierto = u; return null; }")
            await p2.goto(T.BASE+'?catalogo'); await p2.wait_for_timeout(1800)
            print('  cwAdd visibles', await p2.locator('[data-act="cwAdd"]:visible').count(), 'fab', await p2.locator('#cwFab').count())
            await p2.locator('[data-act="cwAdd"]:visible').first.click(); await p2.wait_for_timeout(400)
            await p2.click('#cwFab', force=True); await p2.wait_for_timeout(400)
            u = await p2.get_attribute('#cwPedir', 'href'); print('  pedido →', u[:160]); assert 'wa.me' in u and '5512345678' in u
        await T.step('Catálogo: carrito y pedido por WhatsApp', pedido())
        T.rep('Errores JS', not errs, ' | '.join(errs[:6]))
        await b.close()
asyncio.run(main())
