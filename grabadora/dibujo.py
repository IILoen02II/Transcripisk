"""Ayudas de dibujo: trazos SVG sencillos, marcos biselados y texto centrado."""
import re
from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QFontMetricsF, QPainter,
                           QPainterPath, QPolygonF)

from . import diseno as d

_familias: dict[str, str] = {}


def cargar_fuentes() -> None:
    for clave, archivo in (("pixel", "Silkscreen-Regular.ttf"), ("mono", "ShareTechMono-Regular.ttf")):
        n = QFontDatabase.addApplicationFont(str(d.RAIZ / "fuentes" / archivo))
        familias = QFontDatabase.applicationFontFamilies(n) if n >= 0 else []
        _familias[clave] = familias[0] if familias else "Consolas"


def fuente(clave: str, px: int) -> QFont:
    f = QFont(_familias[clave])
    f.setPixelSize(px)
    f.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    return f


@lru_cache(maxsize=None)
def trazo(texto: str) -> QPainterPath:
    """Convierte un trazo SVG (solo M, h, v, l, H, V y z) en QPainterPath."""
    p = QPainterPath()
    p.setFillRule(Qt.FillRule.OddEvenFill)
    x = y = x0 = y0 = 0.0
    for orden, args in re.findall(r"([MhvlHVz])([^MhvlHVz]*)", texto):
        n = [float(v) for v in re.findall(r"-?\d*\.?\d+", args)]
        if orden == "M":
            x, y = x0, y0 = n
            p.moveTo(x, y)
            continue
        if orden == "z":
            p.closeSubpath()
            x, y = x0, y0
            continue
        if orden == "h":
            x += n[0]
        elif orden == "H":
            x = n[0]
        elif orden == "v":
            y += n[0]
        elif orden == "V":
            y = n[0]
        else:
            x, y = x + n[0], y + n[1]
        p.lineTo(x, y)
    return p


def rect(p: QPainter, x, y, w, h, color) -> None:
    p.fillRect(QRectF(x, y, w, h), QColor(color))


def marco(p: QPainter, x, y, w, h, g) -> None:
    """Borde biselado hundido, con esquinas a inglete como los bordes de CSS."""
    a, b = x + w, y + h
    p.setPen(Qt.PenStyle.NoPen)
    for color, puntos in (
        (d.HUNDIDO, ((x, y), (a, y), (a - g, y + g), (x + g, y + g))),
        (d.OSCURO, ((a, y), (a, b), (a - g, b - g), (a - g, y + g))),
        (d.CLARO, ((x, b), (a, b), (a - g, b - g), (x + g, b - g))),
        (d.OSCURO, ((x, y), (x, b), (x + g, b - g), (x + g, y + g))),
    ):
        p.setBrush(QColor(color))
        p.drawPolygon(QPolygonF([QPointF(*q) for q in puntos]))


def base(f: QFont, centro_y: float) -> float:
    """Línea base para que el texto quede centrado en centro_y."""
    m = QFontMetricsF(f)
    return round(centro_y + (m.ascent() - m.descent()) / 2)
