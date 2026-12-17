# Punto8 — Sistema POS

Aplicación de escritorio Windows hecha con Electron + React + TypeScript + Tailwind CSS.
Funciona local, sin conexión, y guarda los datos en SQLite.

El código está en la carpeta `punto8-electron/`.

## Módulos

- Resumen diario, alertas de stock mínimo y alertas de caducidad.
- Punto de venta: búsqueda por nombre, SKU o código de barras, filtro por categorías, descuentos, efectivo, tarjeta y transferencia, cálculo de cambio y validación de existencias.
- Productos: SKU, código, categoría, costo, precio, stock, mínimo y unidad; alta y edición.
- Inventario: entradas por lote, salidas, ajustes e historial.
- Compras: recepción de productos, proveedores y actualización de costo y stock.
- Proveedores: directorio y gestión de proveedores.
- Caja: apertura, ingresos, salidas y corte con diferencia.
- Reportes de ventas y exportación CSV.
- Configuración por pestañas: negocio, ticket, impresora, impuestos, respaldos y notificaciones.

## Desarrollo

Windows 10/11 con Node.js 20 o mayor:

```powershell
cd punto8-electron
npm install
npm run start
```

Comprobar tipos y compilar:

```powershell
npm run typecheck
npm run build
```

Crear el instalador (deja el `.exe` en `punto8-electron/release/`):

```powershell
npm run dist
```

Los datos se guardan en `%LOCALAPPDATA%\Punto8\punto8.db` (instalador). En el portable (ejecutable `.exe` portable), todos los datos se guardan en la misma carpeta del ejecutable, sin dejar archivos residuales en el sistema.

## Antes de operación comercial

Esta entrega no es una certificación de hardware. La impresión térmica, el cajón, la pistola de códigos, las devoluciones, los impuestos y el multi-terminal se deben probar con los equipos reales antes de usarla en producción.
