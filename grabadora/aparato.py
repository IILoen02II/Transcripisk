"""El aparato: carcasa, casete, luz, contador y las tres teclas."""
import math

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QAbstractButton, QWidget

from . import diseno as d
from .dibujo import base, fuente, marco, rect, trazo

CASETE = QRect(76, 125, 426, 300)
ESTADO = QRect(56, 52, 460, 50)
_E = 300 / 158  # escala del dibujo del casete


class Aparato(QWidget):
    def __init__(self, padre=None):
        super().__init__(padre)
        self.setFixedSize(d.ANCHO, d.ALTO)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.estado, self.tiempo = "listo", "00:00"
        self.paso_giro = self.paso_cinta = 0
        self.avance = 0.0

    def poner_estado(self, estado: str) -> None:
        self.estado = estado
        self.update()

    def poner_tiempo(self, grabado: float, giro: float) -> None:
        """grabado: segundos de esta grabación. giro: segundos que lleva girando la cinta."""
        texto = d.reloj(grabado)
        if texto != self.tiempo:
            self.tiempo = texto
            self.update(ESTADO)
        nuevo = (int(giro / d.VUELTA_S * d.PASOS_VUELTA) % d.PASOS_VUELTA,
                 int(giro / d.AVANCE_S * d.PASOS_AVANCE) % d.PASOS_AVANCE,
                 min(1.0, grabado / d.DURACION_CINTA_S))
        if nuevo != (self.paso_giro, self.paso_cinta, self.avance):
            self.paso_giro, self.paso_cinta, self.avance = nuevo
            self.update(CASETE)

    def radios(self) -> tuple[float, float]:
        r = (d.RADIO_LLENO - d.RADIO_VACIO) * self.avance
        return d.RADIO_LLENO - r, d.RADIO_VACIO + r

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        if not CASETE.contains(ev.rect()):
            self._carcasa(p)
            self._cabecera(p)
        self._casete(p)

    def _carcasa(self, p: QPainter) -> None:
        rect(p, 0, 0, d.ANCHO, d.ALTO, d.FONDO)
        rect(p, 24, 16, 912, 636, d.CONTORNO)
        rect(p, 28, 20, 904, 628, d.OSCURO)
        rect(p, 28, 20, 898, 622, d.CLARO)
        # Las sombras interiores de CSS: la clara va encima de la oscura.
        rect(p, 28, 20, 904, 6, d.CLARO)
        rect(p, 28, 20, 6, 628, d.CLARO)
        rect(p, 34, 26, 892, 616, d.CUERPO)
        for x in (38, 906):
            for y in (30, 622):
                p.save()
                p.translate(x, y)
                p.scale(2, 2)
                p.fillPath(trazo("M2 0h4v2h2v4H6v2H2V6H0V2h2z"), QColor(d.OSCURO))
                p.fillPath(trazo("M2 5h1V4h1V3h1V2h1v1H5v1H4v1H3v1H2z"), QColor("#8fb0ae"))
                p.restore()
        marco(p, 64, 113, 450, 324, 12)
        for x in range(64, 514, 15):
            rect(p, x, 450, 6, 26, d.FONDO)
        marco(p, 538, 52, 358, 424, 12)
        rect(p, 550, 64, 334, 400, d.PANTALLA)
        rect(p, 56, 516, 848, 4, d.OSCURO)
        rect(p, 56, 520, 848, 128, d.NEGRO)

    def _cabecera(self, p: QPainter) -> None:
        rect(p, 60, 64, 24, 24, d.FONDO)
        rect(p, 64, 68, 16, 16, d.CUERPO)
        p.fillRect(64, 68, 16, 16, QColor(d.LUZ[self.estado]))
        p.setPen(QColor(d.TEXTO_CUERPO))
        f = fuente("pixel", 20)
        p.setFont(f)
        p.drawText(94, base(f, 76), d.VISTA[self.estado][0])
        f = fuente("pixel", 24)
        m = QFontMetricsF(f)
        w = m.horizontalAdvance(self.tiempo) + 36
        x = 514 - w
        marco(p, x, 53, w, 47, 4)
        rect(p, x + 4, 57, w - 8, 39, d.NEGRO)
        p.setPen(QColor(d.TEXTO_CUERPO))
        p.setFont(f)
        p.drawText(round(x + 18), base(f, 76), self.tiempo)

    def _casete(self, p: QPainter) -> None:
        def cubrir(color, *trazos):
            for t in trazos:
                p.fillPath(trazo(t), QColor(color))

        p.save()
        p.setClipRect(CASETE)
        p.fillRect(CASETE, QColor(d.NEGRO))
        p.translate(CASETE.x() + (426 - 224 * _E) / 2, CASETE.y())
        p.scale(_E, _E)
        cubrir("#d9dcc8", "M16 6h192v4h4v124h-4v4H16v-4h-4V10h4z")
        cubrir("#f7f8ee", "M16 6h192v3H16z")
        cubrir("#e2703a", "M20 14h184v82H20z")
        cubrir("#16282b", "M20 84h184v4H20z", "M20 91h184v2H20z")
        cubrir("#f3f4e6", "M28 18h168v14H28z")
        cubrir("#8a917c", "M34 27h110v1H34z")
        cubrir("#2a4346", "M42 38h140v44H42z")
        p.save()
        p.setClipRect(QRectF(42, 38, 140, 44), Qt.ClipOperation.IntersectClip)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#5b3b28"))
        for x, r in zip((78, 146), self.radios()):
            p.drawEllipse(QRectF(x - r, 60 - r, 2 * r, 2 * r))
        p.setOpacity(.12)
        cubrir("#ffffff", "M42 38h20l-20 22z")
        p.restore()
        for x in (78, 146):
            p.save()
            p.translate(x, 60)
            p.rotate(-360 / d.PASOS_VUELTA * self.paso_giro)
            p.translate(-78, -60)
            cubrir("#f3f4e6", "M73 49h10v3h3v3h3v10h-3v3h-3v3H73v-3h-3v-3h-3V55h3v-3h3z")
            cubrir("#0c181a", "M76 53h4v5h5v4h-5v5h-4v-5h-5v-4h5z")
            p.restore()
        cubrir("#b4b8a2", "M50 104h124v4h6v30H44v-30h6z")
        cubrir("#0c181a", "M60 122h22v16H60z", "M96 118h32v20H96z", "M142 122h22v16h-22z",
               "M20 122h16v16H20z", "M188 122h16v16h-16z")
        cubrir("#f3f4e6", "M24 124h8v8h-8z", "M192 124h8v8h-8z")
        cubrir("#8a5a3c", "M20 132h184v3H20z")
        lapiz = QPen(QColor("#c79068"), 1)
        lapiz.setCapStyle(Qt.PenCapStyle.FlatCap)
        lapiz.setDashPattern([4, 12])
        lapiz.setDashOffset(-2 * self.paso_cinta)
        p.setPen(lapiz)
        p.drawLine(QRectF(20, 133.5, 184, 0).topLeft(), QRectF(20, 133.5, 184, 0).topRight())
        p.save()
        if self.estado != "grabando":
            p.translate(0, 12)
        cubrir("#aebcbc", "M100 136h24v4h4v18H96v-18h4z")
        cubrir("#5d6f70", "M108 136h8v8h-8z")
        cubrir("#3a3a3a", "M146 136h14v3h3v12h-20v-12h3z")
        cubrir("#7d8f90", "M64 136h14v15H64z")
        p.restore()
        cubrir("#264a4c", "M0 150h224v8H0z")
        cubrir("#8fb0ae", "M4 56h14v30H4z", "M206 56h14v30h-14z")
        cubrir("#4d7372", "M4 82h14v4H4z", "M206 82h14v4h-14z")
        p.restore()


class Tecla(QAbstractButton):
    """Tecla física: 268 x 116 más un borde de 4 px. Se hunde 8 px."""

    def __init__(self, padre, columna: int, texto: str, icono: str, colores):
        super().__init__(padre)
        # El hueco de las teclas recorta lo que baja de y = 648.
        self.setGeometry(64 + 278 * columna, 528, 276, 120)
        self.colores, self.icono, self.hundida = colores, icono, False
        self._foco_teclado = False
        self.setText(texto)
        self.setAccessibleName(texto)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)

    def poner(self, texto: str, icono: str | None = None) -> None:
        self.setText(texto)
        self.setAccessibleName(texto)
        self.icono = icono or self.icono
        self.update()

    def hundir(self, si: bool) -> None:
        self.hundida = si
        self.update()

    def activar(self, si: bool) -> None:
        self.setEnabled(si)
        self.setCursor(Qt.CursorShape.PointingHandCursor if si else Qt.CursorShape.ArrowCursor)

    def focusInEvent(self, ev) -> None:
        self._foco_teclado = ev.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason)
        super().focusInEvent(ev)

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        rect(p, 0, 0, 276, 120, d.NEGRO)
        if self.hundida or (self.isDown() and self.isEnabled()):
            p.translate(0, 8)
        cara, brillo, sombra, tinta = map(QColor, self.colores)
        if self.isEnabled() and self.underMouse():
            cara, brillo, sombra, tinta = (
                QColor(*(min(255, round(v * 1.08)) for v in (c.red(), c.green(), c.blue())))
                for c in (cara, brillo, sombra, tinta))
        rect(p, 0, 0, 276, 124, d.CONTORNO)
        p.translate(4, 4)
        rect(p, 0, 0, 268, 116, cara)
        rect(p, 0, 96, 268, 20, sombra)
        rect(p, 264, 0, 4, 116, sombra)
        rect(p, 0, 0, 268, 4, brillo)
        rect(p, 0, 0, 4, 116, brillo)
        f = fuente("pixel", 18)
        m = QFontMetricsF(f)
        alto = 48 + math.ceil(m.height())
        y = (98 - alto) / 2
        p.save()
        p.translate(116, round(y))
        p.scale(4.5, 4.5)
        p.fillPath(trazo(d.ICONO[self.icono]), tinta)
        p.restore()
        p.setPen(tinta)
        p.setFont(f)
        p.drawText(round((268 - m.horizontalAdvance(self.text())) / 2),
                   base(f, y + 48 + m.height() / 2), self.text())
        if self.hasFocus() and self._foco_teclado:
            for r in ((6, 6, 256, 4), (6, 106, 256, 4), (6, 6, 4, 104), (258, 6, 4, 104)):
                rect(p, *r, "#ffffff")
