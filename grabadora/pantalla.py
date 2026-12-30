"""La pantalla verde: intervenciones con nombre y hora, y edición de nombres."""
import math

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QTextLayout, QTextOption
from PySide6.QtWidgets import QAbstractScrollArea, QLineEdit, QScrollBar

from . import diseno as d
from .dibujo import base, fuente, rect

LINEA, LINEA_CAB, HUECO = 26, 22, 12


class _Barra(QScrollBar):
    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(d.PANTALLA))
        total = self.maximum() + self.pageStep()
        if self.maximum() > 0:
            alto = max(24, self.height() * self.pageStep() / total)
            y = (self.height() - alto) * self.value() / self.maximum()
            rect(p, 3, y, 6, alto, d.BARRA)


def _partir(texto: str, f, ancho: float, alto_linea: int) -> tuple[QTextLayout, int, float]:
    """Reparte el texto en renglones. Devuelve (diseño, alto, fin del último renglón)."""
    t = QTextLayout(texto, f)
    op = QTextOption()
    op.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
    t.setTextOption(op)
    m = QFontMetricsF(f)
    y, fin = 0, 0.0
    t.beginLayout()
    while (li := t.createLine()).isValid():
        li.setLineWidth(ancho)
        li.setPosition(QPointF(0, y + (alto_linea - m.height()) / 2))
        y, fin = y + alto_linea, li.naturalTextWidth()
    t.endLayout()
    return t, y, fin


class Pantalla(QAbstractScrollArea):
    renombrado = Signal(int, str)

    def __init__(self, padre=None):
        super().__init__(padre)
        self.setGeometry(572, 82, 302, 366)
        self.setFrameShape(QAbstractScrollArea.Shape.NoFrame)
        self.setVerticalScrollBar(_Barra(Qt.Orientation.Vertical))
        self.verticalScrollBar().setFixedWidth(10)
        self.verticalScrollBar().setSingleStep(LINEA)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setAccessibleName("Texto transcrito")
        self.viewport().setMouseTracking(True)
        self.viewport().setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.verticalScrollBar().valueChanged.connect(self._mover_editor)
        self._mono, self._mono_cab = fuente("mono", 20), fuente("mono", 16)
        self.bloques, self._medidas, self._cache = [], [], {}
        self.mensaje, self.cursor_visible = d.BIENVENIDA, False
        self._alto = 0
        self._editor: QLineEdit | None = None
        self._editando = 0

    # --- contenido
    def mostrar(self, bloques, mensaje: str, cursor: bool) -> None:
        """mensaje: texto suelto; va solo si no hay bloques, o al final como aviso."""
        barra = self.verticalScrollBar()
        abajo = barra.value() >= barra.maximum() - 4
        self.bloques, self.mensaje, self.cursor_visible = bloques, mensaje, cursor
        self._medir()
        if abajo and not self._editor:
            barra.setValue(barra.maximum())
        self._mover_editor()
        self.viewport().update()

    def _medir(self) -> None:
        # Primero sin barra; si no cabe, se estrecha para dejarle sitio.
        for con_barra in (False, True):
            ancho = 292 if con_barra else 302
            self._medidas, y, nueva = [], 0, {}
            for b in self.bloques:
                clave = (b.nombre, b.texto, ancho)
                m = self._cache.get(clave) or nueva.get(clave)
                if m is None:
                    ancho_nombre = ancho - 8 - 8 - QFontMetricsF(self._mono_cab).horizontalAdvance("000:00")
                    nom, h_nom, _ = _partir(b.nombre, self._mono_cab, ancho_nombre - 16, LINEA_CAB)
                    w_nom = min(ancho_nombre, math.ceil(nom.maximumWidth() if h_nom == LINEA_CAB else ancho_nombre - 16) + 16)
                    tex, h_tex, fin = _partir(b.texto, self._mono, ancho, LINEA)
                    m = (nom, h_nom, w_nom, tex, h_tex, fin)
                nueva[clave] = m
                self._medidas.append((y, m))
                y += m[1] + 4 + m[4] + HUECO
            # Si el cursor no cabe tras la última palabra, baja a un renglón propio.
            self._cursor_abajo = bool(self._medidas) and self._medidas[-1][1][5] + 18 > ancho
            if self.cursor_visible and self._cursor_abajo:
                y += LINEA
            self._msj = _partir(self.mensaje, self._mono, ancho, LINEA) if self.mensaje else None
            self._y_msj = y
            y = y + self._msj[1] if self._msj else max(0, y - HUECO)
            if y <= self.viewport().height():
                break
        self._cache, self._alto, self._ancho = nueva, y, ancho
        self._ajustar_barra()

    def _ajustar_barra(self) -> None:
        h, barra = self.height(), self.verticalScrollBar()
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn if self._alto > h
                                        else Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        barra.setPageStep(h)
        barra.setRange(0, max(0, self._alto - h))

    def resizeEvent(self, _ev) -> None:
        self._ajustar_barra()

    def scrollContentsBy(self, _dx, _dy) -> None:
        self.viewport().update()

    # --- dibujo
    def paintEvent(self, _ev) -> None:
        p = QPainter(self.viewport())
        p.fillRect(self.viewport().rect(), QColor(d.PANTALLA))
        arriba, alto = self.verticalScrollBar().value(), self.viewport().height()
        p.translate(0, -arriba)
        m_cab = QFontMetricsF(self._mono_cab)
        for i, (b, (y, m)) in enumerate(zip(self.bloques, self._medidas)):
            nom, h_nom, w_nom, tex, h_tex, fin = m
            if y > arriba + alto:
                break
            if y + h_nom + 4 + h_tex < arriba:
                continue
            fondo, tinta = (d.TINTA, d.ETIQUETA) if b.quien == 0 else (d.ETIQUETA, d.TINTA)
            rect(p, 0, y, w_nom, h_nom, fondo)
            p.setPen(QColor(tinta))
            nom.draw(p, QPointF(8, y))
            hora = d.reloj(b.inicio)
            p.setFont(self._mono_cab)
            p.setPen(QColor(d.HORA))
            p.drawText(QPointF(self._ancho - 8 - m_cab.horizontalAdvance(hora),
                               base(self._mono_cab, y + h_nom / 2)), hora)
            p.setPen(QColor(d.TINTA))
            tex.draw(p, QPointF(0, y + h_nom + 4))
            if self.cursor_visible and i == len(self.bloques) - 1:
                x, baja = (0, LINEA) if self._cursor_abajo else (round(fin + 6), 0)
                rect(p, x, y + h_nom + 4 + h_tex - 22 + baja, 12, 19, d.TINTA)
        p.setPen(QColor(d.TINTA))
        if self._msj:
            self._msj[0].draw(p, QPointF(0, self._y_msj))
        if self.cursor_visible and not self.bloques and not self._msj:
            rect(p, 0, 4, 12, 19, d.TINTA)

    # --- nombres
    def zona_nombre(self, i: int) -> QRect:
        y, m = self._medidas[i]
        return QRect(0, y - self.verticalScrollBar().value(), m[2], m[1])

    def _nombre_en(self, pos) -> int | None:
        for i, b in enumerate(self.bloques):
            if b.quien and self.zona_nombre(i).contains(pos):
                return i
        return None

    def mouseMoveEvent(self, ev) -> None:
        encima = self._nombre_en(ev.position().toPoint()) is not None
        self.viewport().setCursor(Qt.CursorShape.PointingHandCursor if encima else Qt.CursorShape.ArrowCursor)
        self.viewport().setToolTip("Haz clic para escribir su nombre" if encima else "")

    def mousePressEvent(self, ev) -> None:
        self._terminar(True)
        i = self._nombre_en(ev.position().toPoint())
        if ev.button() == Qt.MouseButton.LeftButton and i is not None:
            self.editar(i)

    def editar(self, i: int) -> None:
        b = self.bloques[i]
        self._editando, self._ancla = b.quien, b.clave[0]
        e = self._editor = QLineEdit(b.nombre, self.viewport())
        e.setFont(self._mono_cab)
        e.setMaxLength(80)
        e.setAccessibleName("Nombre completo del participante")
        e.setStyleSheet(f"QLineEdit{{border:0;border-radius:0;padding:0 6px;background:{d.TINTA};"
                        f"color:{d.ETIQUETA};selection-background-color:{d.ETIQUETA};"
                        f"selection-color:{d.TINTA}}}")
        e.returnPressed.connect(lambda: self._terminar(True))
        e.editingFinished.connect(lambda: self._terminar(True))
        e.installEventFilter(self)
        self._mover_editor()
        e.selectAll()
        e.show()
        e.setFocus()

    def _mover_editor(self) -> None:
        if not self._editor:
            return
        for i, b in enumerate(self.bloques):
            if b.quien == self._editando and b.clave[0] == self._ancla:
                z = self.zona_nombre(i)
                self._editor.setGeometry(0, z.y(), self._ancho - 8, LINEA_CAB)
                return

    def _terminar(self, aceptar: bool) -> None:
        e, self._editor = self._editor, None
        if e is None:
            return
        texto, quien = e.text(), self._editando
        e.hide()
        e.deleteLater()
        self.setFocus()
        if aceptar:
            self.renombrado.emit(quien, texto)

    def eventFilter(self, obj, ev) -> bool:
        if obj is self._editor and ev.type() == ev.Type.KeyPress and ev.key() == Qt.Key.Key_Escape:
            self._terminar(False)
            return True
        return super().eventFilter(obj, ev)

    def keyPressEvent(self, ev) -> None:
        barra = self.verticalScrollBar()
        if ev.key() == Qt.Key.Key_Home:
            barra.setValue(0)
        elif ev.key() == Qt.Key.Key_End:
            barra.setValue(barra.maximum())
        else:
            super().keyPressEvent(ev)
