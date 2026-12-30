"""Pinta los cuatro estados con el texto de ejemplo y los compara con capturas de la referencia.
Uso: comparar.py <carpeta con listo.png, grabando.png, pausa.png y detenido.png>"""
import os, sys
os.environ["QT_SCALE_FACTOR"] = "1"
os.environ["QT_ENABLE_HIGHDPI_SCALING"] = "0"
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication
from grabadora import diseno as d
from grabadora.dibujo import cargar_fuentes
from grabadora.ventana import Ventana

EJ = [(4, 0, "Hola a todos, ¿me escuchan bien? Empezamos con el avance de la semana."),
      (12, 1, "Sí, te escucho. Terminé la pantalla de inicio y falta revisar los textos."),
      (21, 0, "Perfecto. ¿Cuándo crees que puedas mandarla para probarla?"),
      (30, 2, "Yo puedo ayudar con las pruebas mañana por la mañana.")]

class MotorFalso:
    t = 0
    def __init__(self, emitir): pass
    def segundos(self): return self.t
    def grabar(self): return 1
    def nombrar(self, *_): pass
    pausar = seguir = detener = cerrar = lambda self: None

app = QApplication([])
cargar_fuentes()
d.DURACION_CINTA_S = 150
ref = Path(sys.argv[1])
def matriz(img):
    img = img.convertToFormat(QImage.Format.Format_RGB888)
    return np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())[:, :img.width() * 3].reshape(img.height(), img.width(), 3).astype(int)
for e in ("listo", "grabando", "pausa", "detenido"):
    v = Ventana(MotorFalso)
    if e != "listo":
        v.motor.t = 34
        v._pulsar_principal()
        v.sesion = 1
        for i, (t, q, x) in enumerate(EJ): v._evento(1, "frase", (t, i, q, x))
        v.texto.nombres = {1: "Ana Torres Rojas", 2: "Luis Paredes Soto"}
        v._poner(e)
        v.aparato.paso_giro = v.aparato.paso_cinta = 0
    v._tic.stop()
    img = v.aparato.grab().toImage()
    img.save(str(ref / f"app_{e}.png"))
    a, b = matriz(img), matriz(QImage(str(ref / f"{e}.png")))
    dif = np.abs(a - b).max(2) > 40
    zonas = {"cabecera": (slice(50, 102), slice(56, 516)), "casete": (slice(110, 440), slice(60, 516)),
             "texto": (slice(52, 477), slice(538, 897)), "teclas": (slice(515, 650), slice(56, 905))}
    print(e, a.shape, f"distinto {dif.mean():.2%}", {k: f"{dif[z].mean():.2%}" for k, z in zonas.items()})
    QImage(np.where(dif, 255, 0).astype(np.uint8).copy().data, 960, 680, 960, QImage.Format.Format_Grayscale8).save(str(ref / f"dif_{e}.png"))
