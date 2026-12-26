# Pruebas automáticas de B&P Kawaii Stock

Abren la app en un Chromium sin ventana y la usan como si fuera una persona. Corren contra un **Firebase simulado** (`fbmock/`), así que **no tocan tus datos reales** ni gastan cuota.

## Preparar (una sola vez)
```
pip install playwright openpyxl
python -m playwright install chromium
```

## Correr
1. En una terminal, sirve la carpeta `public` del proyecto:
   ```
   cd public
   python -m http.server 8765
   ```
2. En otra terminal, dentro de `kawaii-pruebas`, corre:
   ```
   python prueba_nube.py     # 28 pasos: login, productos, sets, ventas, compras, conteo, deshacer, etiquetas, catálogos, PDF, respaldo, diagnóstico
   python prueba_nube2.py    # apartados (anticipo, abono, entrega, cancelación), cancelar o abonar desde dos dispositivos a la vez, restaurar respaldo, pedido por WhatsApp desde el catálogo
   python prueba_local.py    # modo Local: sets con piezas repetidas, lector de códigos, conteo, compras, etiquetas y lectura del Code128
   ```

Cada paso imprime ✅ o ❌. Al final debe decir `RESUMEN: 28 ok / 28` y `ERRORES []` / `Errores JS ✅`. Las capturas, el Excel, el PDF y el respaldo generados quedan en `salida/`.

## Variables opcionales
- `KS_URL`: dirección de la app (por omisión `http://localhost:8765/index.html`).
- `KS_INDEX`: ruta al `index.html`, usada para revisar que cada botón `data-act` tenga su función (por omisión `../public/index.html`).

## Cómo funciona el simulador
- Las importaciones de `https://www.gstatic.com/firebasejs/10.12.2/*.js` se redirigen a `fbmock/`.
- Firestore vive en memoria y se guarda en `localStorage['__fbm']`, para que el catálogo público vea lo que publicó la app.
- Igual que el Firestore real, rechaza valores `undefined`, documentos de más de 1 MB y lotes de más de 500 escrituras.
- Si dos transacciones tocan el mismo documento a la vez, repite la segunda con los datos nuevos, como el Firestore real.
- Login de prueba: cualquier correo con la contraseña `test1234`.
- `window.__fb.fail = 'resource-exhausted'` simula que se agotó la cuota.
- `libs/` trae `xlsx 0.18.5` y `@zxing/library 0.21.3`. Son las mismas que la app descarga de jsDelivr; se incluyen para que las pruebas no dependan de internet.

## Lo que estas pruebas no cubren
- El Firebase real: reglas de seguridad, índices y cuota.
- La cámara de un celular real, un lector USB/Bluetooth real y la impresora Niimbot.
- Safari de iPhone.
