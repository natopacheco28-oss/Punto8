# Punto8 — Sistema POS
Aplicación de escritorio Windows, Python + PySide6 + SQLite, orientada a operación local sin conexión.

## Módulos
- Resumen diario y alertas de stock mínimo.
- Punto de venta: búsqueda por nombre/SKU/código de barras, filtro por categorías, venta actual ampliada, descuentos, efectivo, tarjeta y transferencia, cálculo de cambio y validación de existencias.
- Productos: SKU, código, categoría, costo, precio, stock, mínimo y unidad; alta y edición.
- Inventario: entradas, salidas, ajustes e historial.
- Compras: recepción de productos, proveedores y actualización de costo/stock.
- Proveedores: directorio y gestión de proveedores.
- Caja: apertura, ingresos, salidas, gráficas visuales y corte con diferencia.
- Reportes de ventas y exportación CSV.
- Configuración por pestañas (negocio, ticket, impresora, impuestos y respaldos locales).

## Desarrollo
Windows 10/11, Python 3.12:
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python main.py
```
Pruebas: `python -m pytest -q`. Los datos se guardan en `%LOCALAPPDATA%\\Punto8\\punto8.db`.

## Antes de operación comercial
Esta entrega implementa los módulos descritos, pero no debe confundirse con certificación de hardware. Impresión térmica, devoluciones y cancelaciones, impuestos configurables, crédito/abonos, autenticación y permisos reales, multi-terminal y pruebas con periféricos deben validarse e incorporarse antes de dar por finalizada la puesta en producción.
