"""La ventana: une el aparato, las teclas y el motor. Aquí viven los cuatro estados."""
import time
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtWidgets import QMainWindow, QMessageBox, QWidget

from . import diseno as d
from .aparato import CASETE, Aparato, Tecla
from .pantalla import Pantalla
from .transcripcion import Frase, Transcripcion


class Puente(QObject):
    """Los hilos del motor emiten aquí; Qt entrega cada aviso en el hilo de la interfaz."""
    evento = Signal(int, str, object)


class Ventana(QMainWindow):
    def __init__(self, crear_motor, carpeta: Path = d.RAIZ / "transcripciones"):
        super().__init__()
        self.carpeta = carpeta
        self.estado = "listo"
        self.texto = Transcripcion()
        self.sesion = 0
        self.pendientes = False  # tras Detener, aún falta texto por transcribir
        self.aviso = ""
        self._giro, self._desde = 0.0, None
        self._guardar_al_final = False

        self.setWindowTitle("Grabadora")
        x, y, ancho, alto = d.MAQUINA
        self.setFixedSize(ancho, alto)
        marco = QWidget(self)
        self.setCentralWidget(marco)
        self.aparato = Aparato(marco)
        self.aparato.move(-x, -y)
        self.pantalla = Pantalla(self.aparato)
        self.principal = Tecla(self.aparato, 0, "Grabar", "grabar", d.NARANJA)
        self.detener = Tecla(self.aparato, 1, "Detener", "detener", d.CREMA)
        self.guardar = Tecla(self.aparato, 2, "Guardar", "guardar", d.CREMA)
        for a, b in ((self.principal, self.detener), (self.detener, self.guardar), (self.guardar, self.pantalla)):
            self.setTabOrder(a, b)
        self.principal.clicked.connect(self._pulsar_principal)
        self.detener.clicked.connect(self._pulsar_detener)
        self.guardar.clicked.connect(self._pulsar_guardar)
        self.pantalla.renombrado.connect(self._renombrar)

        icono = QPixmap(CASETE.size())
        self.aparato.render(icono, sourceRegion=CASETE)
        cuadro = QPixmap(426, 426)
        cuadro.fill(Qt.GlobalColor.transparent)
        p = QPainter(cuadro)
        p.drawPixmap(0, 63, icono)
        p.end()
        self.setWindowIcon(QIcon(cuadro))

        self._tic = QTimer(self, interval=int(d.AVANCE_S / d.PASOS_AVANCE * 1000))
        self._tic.setTimerType(Qt.TimerType.PreciseTimer)
        self._tic.timeout.connect(self._mover)
        self._guardado = QTimer(self, interval=2000, singleShot=True)
        self._guardado.timeout.connect(lambda: self.guardar.poner("Guardar"))
        self._repintar = QTimer(self, interval=60, singleShot=True)
        self._repintar.timeout.connect(self._pintar_texto)

        self.puente = Puente()
        self.puente.evento.connect(self._evento, Qt.ConnectionType.QueuedConnection)
        self.motor = crear_motor(self.puente.evento.emit)
        self._poner("listo")
        self.pantalla.setFocus()  # que una tecla suelta al abrir no empiece a grabar

    # --- estados
    def _poner(self, estado: str) -> None:
        self.estado = estado
        ahora = time.monotonic()
        if self._desde is not None:
            self._giro += ahora - self._desde
        self._desde = ahora if estado == "grabando" else None
        self._tic.start() if estado == "grabando" else self._tic.stop()
        _, texto, icono = d.VISTA[estado]
        self.aparato.poner_estado(estado)
        self.principal.poner(texto, icono)
        self.principal.hundir(estado == "pausa")
        self.detener.hundir(estado == "detenido")
        self.detener.activar(estado in ("grabando", "pausa"))
        self.guardar.activar(estado != "listo")
        self._guardado.stop()
        self.guardar.poner("Guardar")
        self._mover()
        self._pintar_texto()

    def _mover(self) -> None:
        extra = time.monotonic() - self._desde if self._desde is not None else 0
        self.aparato.poner_tiempo(self.motor.segundos(), self._giro + extra)

    def _pulsar_principal(self) -> None:
        if self.estado == "grabando":
            self.motor.pausar()
            self._poner("pausa")
        elif self.estado == "pausa":
            self.motor.seguir()
            self._poner("grabando")
        elif self._puedo_borrar():
            self.texto, self.aviso, self.pendientes = Transcripcion(), "", False
            self._guardar_al_final = False
            self.sesion = self.motor.grabar()
            self._poner("grabando")

    def _pulsar_detener(self) -> None:
        self.motor.detener()
        self.pendientes = True
        self._poner("detenido")

    def _pulsar_guardar(self) -> None:
        if self._guardar():
            # Si aún falta texto por transcribir, el archivo se completa solo al terminar.
            self._guardar_al_final = self.estado == "detenido" and self.pendientes
            self.guardar.poner("Guardado")
            self._guardado.start()

    def _guardar(self) -> bool:
        try:
            ruta = self.texto.guardar(self.carpeta)
        except OSError as e:
            QMessageBox.warning(self, "No se pudo guardar", f"No se pudo escribir el archivo:\n{e}")
            return False
        self.guardar.setToolTip(f"Guardado en {ruta}")
        return True

    def _puedo_borrar(self) -> bool:
        """Pregunta antes de perder texto. True si se puede seguir."""
        activa = self.estado in ("grabando", "pausa")
        if not (self.texto.sin_guardar or self.pendientes or activa):
            return True
        q = QMessageBox(self)
        q.setIcon(QMessageBox.Icon.Question)
        q.setWindowTitle("Transcripción sin guardar")
        q.setText("Hay una transcripción sin guardar. ¿Qué quieres hacer con ella?")
        if activa or self.pendientes:
            q.setInformativeText("Todavía falta texto por transcribir. Si guardas ahora, "
                                 "el archivo tendrá solo lo que ya se ve en la pantalla.")
        si = q.addButton("Guardar", QMessageBox.ButtonRole.AcceptRole)
        no = q.addButton("Borrar", QMessageBox.ButtonRole.DestructiveRole)
        cancelar = q.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        q.setDefaultButton(si)
        q.setEscapeButton(cancelar)
        q.exec()
        if q.clickedButton() is si:
            return self._guardar()
        return q.clickedButton() is no

    def closeEvent(self, ev) -> None:
        if not self._puedo_borrar():
            ev.ignore()
            return
        self._tic.stop()
        self.motor.cerrar()
        ev.accept()

    # --- lo que llega del motor
    def _evento(self, sesion: int, tipo: str, dato) -> None:
        if sesion != self.sesion:
            return
        if tipo == "frase":
            self.texto.agregar(Frase(*dato))
        elif tipo == "quitar":
            self.texto.quitar(dato)
        elif tipo == "unir":
            self.texto.unir(*dato)
        elif tipo == "aviso":
            self.aviso = dato
        elif tipo == "fin":
            self.pendientes = False
            if self._guardar_al_final:
                self._guardar_al_final = False
                self._guardar()
            return
        if not self._repintar.isActive():
            self._repintar.start()

    def _pintar_texto(self) -> None:
        mensaje = d.BIENVENIDA if self.estado == "listo" else self.aviso
        self.pantalla.mostrar(self.texto.bloques(), mensaje, self.estado == "grabando")

    def _renombrar(self, quien: int, nombre: str) -> None:
        self.texto.renombrar(quien, nombre)
        self.motor.nombrar(quien, quien in self.texto.nombres)
        self._pintar_texto()
