from __future__ import annotations
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QIcon, QPixmap, QPainter, QPen, QColor, QPainterPath, QPolygonF


def make_icon(name: str, color: str = '#FFFFFF', size: int = 20) -> QIcon:
    """Genera un icono vectorial nítido con QPainter (sin depender de fuentes emoji)."""
    scale = 2  # HiDPI crispness
    s = size * scale
    pm = QPixmap(s, s)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    c = QColor(color)
    pen = QPen(c, 2.2 * scale, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    u = s / 24.0  # normalized 24x24 grid

    if name == 'dashboard':
        for x, y, w, h in [(3, 3, 8, 8), (13, 3, 8, 5), (13, 10, 8, 11), (3, 13, 8, 8)]:
            p.drawRoundedRect(QRectF(x * u, y * u, w * u, h * u), 2 * u, 2 * u)
    elif name == 'pos':
        p.drawRoundedRect(QRectF(3 * u, 4 * u, 18 * u, 14 * u), 2 * u, 2 * u)
        p.drawLine(QPointF(3 * u, 9 * u), QPointF(21 * u, 9 * u))
        p.drawLine(QPointF(8 * u, 21 * u), QPointF(16 * u, 21 * u))
        p.drawLine(QPointF(12 * u, 18 * u), QPointF(12 * u, 21 * u))
    elif name == 'products':
        p.drawRoundedRect(QRectF(3 * u, 6 * u, 18 * u, 14 * u), 2 * u, 2 * u)
        p.drawLine(QPointF(3 * u, 10 * u), QPointF(21 * u, 10 * u))
        p.drawLine(QPointF(9 * u, 6 * u), QPointF(9 * u, 3 * u))
        p.drawLine(QPointF(15 * u, 6 * u), QPointF(15 * u, 3 * u))
        p.drawLine(QPointF(9 * u, 3 * u), QPointF(15 * u, 3 * u))
    elif name == 'inventory':
        for y in (5, 12, 19):
            p.drawLine(QPointF(8 * u, y * u), QPointF(20 * u, y * u))
            p.setBrush(c)
            p.drawEllipse(QPointF(4.5 * u, y * u), 1.3 * u, 1.3 * u)
            p.setBrush(Qt.NoBrush)
    elif name == 'purchases':
        p.drawPolyline(QPolygonF([
            QPointF(3 * u, 4 * u), QPointF(6 * u, 4 * u),
            QPointF(9 * u, 15 * u), QPointF(19 * u, 15 * u),
            QPointF(21 * u, 7 * u), QPointF(7 * u, 7 * u),
        ]))
        p.setBrush(c)
        p.drawEllipse(QPointF(10 * u, 19 * u), 1.6 * u, 1.6 * u)
        p.drawEllipse(QPointF(18 * u, 19 * u), 1.6 * u, 1.6 * u)
    elif name == 'suppliers':
        p.drawRoundedRect(QRectF(3 * u, 6 * u, 12 * u, 10 * u), 1.5 * u, 1.5 * u)
        p.drawPolyline(QPolygonF([
            QPointF(15 * u, 9 * u), QPointF(19 * u, 9 * u),
            QPointF(21 * u, 12 * u), QPointF(21 * u, 16 * u), QPointF(15 * u, 16 * u),
        ]))
        p.setBrush(c)
        p.drawEllipse(QPointF(7 * u, 18.5 * u), 1.8 * u, 1.8 * u)
        p.drawEllipse(QPointF(17.5 * u, 18.5 * u), 1.8 * u, 1.8 * u)
    elif name == 'cash':
        p.drawRoundedRect(QRectF(3 * u, 6 * u, 18 * u, 12 * u), 2 * u, 2 * u)
        p.drawEllipse(QPointF(12 * u, 12 * u), 3 * u, 3 * u)
        p.drawLine(QPointF(6 * u, 12 * u), QPointF(6.5 * u, 12 * u))
        p.drawLine(QPointF(17.5 * u, 12 * u), QPointF(18 * u, 12 * u))
    elif name == 'reports':
        p.drawLine(QPointF(4 * u, 20 * u), QPointF(20 * u, 20 * u))
        for x, top in [(6, 13), (11, 8), (16, 4)]:
            p.drawRoundedRect(QRectF(x * u, top * u, 3.2 * u, (20 - top) * u), 1 * u, 1 * u)
    elif name == 'settings':
        p.drawEllipse(QPointF(12 * u, 12 * u), 3.5 * u, 3.5 * u)
        p.drawEllipse(QPointF(12 * u, 12 * u), 7.5 * u, 7.5 * u)
        for dx, dy in [(0, -9.5), (0, 9.5), (-9.5, 0), (9.5, 0)]:
            p.drawLine(QPointF((12 + dx * 0.78) * u, (12 + dy * 0.78) * u),
                       QPointF((12 + dx) * u, (12 + dy) * u))
    elif name == 'logout':
        p.drawPolyline(QPolygonF([
            QPointF(10 * u, 4 * u), QPointF(4 * u, 4 * u),
            QPointF(4 * u, 20 * u), QPointF(10 * u, 20 * u),
        ]))
        p.drawLine(QPointF(9 * u, 12 * u), QPointF(20 * u, 12 * u))
        p.drawPolyline(QPolygonF([QPointF(16 * u, 8 * u), QPointF(20 * u, 12 * u), QPointF(16 * u, 16 * u)]))
    elif name == 'plus':
        p.drawLine(QPointF(12 * u, 5 * u), QPointF(12 * u, 19 * u))
        p.drawLine(QPointF(5 * u, 12 * u), QPointF(19 * u, 12 * u))
    elif name == 'minus':
        p.drawLine(QPointF(5 * u, 12 * u), QPointF(19 * u, 12 * u))
    elif name == 'edit':
        p.drawPolygon(QPolygonF([
            QPointF(4 * u, 20 * u), QPointF(5 * u, 15 * u),
            QPointF(16 * u, 4 * u), QPointF(20 * u, 8 * u), QPointF(9 * u, 19 * u),
        ]))
    elif name == 'trash':
        p.drawLine(QPointF(4 * u, 7 * u), QPointF(20 * u, 7 * u))
        p.drawLine(QPointF(9 * u, 4 * u), QPointF(15 * u, 4 * u))
        p.drawRoundedRect(QRectF(6 * u, 7 * u, 12 * u, 13 * u), 1.5 * u, 1.5 * u)
        p.drawLine(QPointF(10 * u, 11 * u), QPointF(10 * u, 16 * u))
        p.drawLine(QPointF(14 * u, 11 * u), QPointF(14 * u, 16 * u))
    elif name == 'save':
        p.drawRoundedRect(QRectF(4 * u, 4 * u, 16 * u, 16 * u), 2 * u, 2 * u)
        p.drawRect(QRectF(8 * u, 4 * u, 8 * u, 5 * u))
        p.drawRect(QRectF(7 * u, 13 * u, 10 * u, 7 * u))
    elif name == 'check':
        p.drawPolyline(QPolygonF([QPointF(5 * u, 12.5 * u), QPointF(10 * u, 17.5 * u), QPointF(19 * u, 6.5 * u)]))
    elif name == 'close':
        p.drawLine(QPointF(6 * u, 6 * u), QPointF(18 * u, 18 * u))
        p.drawLine(QPointF(18 * u, 6 * u), QPointF(6 * u, 18 * u))
    elif name == 'arrow_down':
        p.drawLine(QPointF(12 * u, 4 * u), QPointF(12 * u, 18 * u))
        p.drawPolyline(QPolygonF([QPointF(6 * u, 13 * u), QPointF(12 * u, 19 * u), QPointF(18 * u, 13 * u)]))
    elif name == 'arrow_up':
        p.drawLine(QPointF(12 * u, 19 * u), QPointF(12 * u, 5 * u))
        p.drawPolyline(QPolygonF([QPointF(6 * u, 10 * u), QPointF(12 * u, 4 * u), QPointF(18 * u, 10 * u)]))
    elif name == 'lock':
        p.drawRoundedRect(QRectF(5 * u, 10 * u, 14 * u, 10 * u), 2 * u, 2 * u)
        p.drawArc(QRectF(8 * u, 4 * u, 8 * u, 10 * u), 0, 180 * 16)
    elif name == 'unlock':
        p.drawRoundedRect(QRectF(5 * u, 10 * u, 14 * u, 10 * u), 2 * u, 2 * u)
        p.drawArc(QRectF(8 * u, 4 * u, 8 * u, 10 * u), 20 * 16, 160 * 16)
    elif name == 'search':
        p.drawEllipse(QPointF(10.5 * u, 10.5 * u), 6 * u, 6 * u)
        p.drawLine(QPointF(15 * u, 15 * u), QPointF(20 * u, 20 * u))
    elif name == 'printer':
        p.drawRect(QRectF(7 * u, 4 * u, 10 * u, 5 * u))
        p.drawRoundedRect(QRectF(4 * u, 9 * u, 16 * u, 8 * u), 2 * u, 2 * u)
        p.drawRect(QRectF(7 * u, 14 * u, 10 * u, 6 * u))
    elif name == 'download':
        p.drawLine(QPointF(12 * u, 4 * u), QPointF(12 * u, 15 * u))
        p.drawPolyline(QPolygonF([QPointF(7 * u, 11 * u), QPointF(12 * u, 16 * u), QPointF(17 * u, 11 * u)]))
        p.drawLine(QPointF(4 * u, 20 * u), QPointF(20 * u, 20 * u))

    p.end()
    return QIcon(pm)
