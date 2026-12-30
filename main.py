"""Grabadora de cinta: transcribe en vivo reuniones de Zoom y Google Meet."""
import ctypes
import logging
import os
import sys
import threading
from ctypes import wintypes

from grabadora import diseno as d


def ajustar_escala() -> None:
    """Aplica el tamaño elegido; si aun así no cabe en la pantalla, reduce la ventana entera."""
    u = ctypes.windll.user32
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
    zona = wintypes.RECT()
    u.SystemParametersInfoW(0x30, 0, ctypes.byref(zona), 0)
    dpi = u.GetDpiForSystem()
    titulo = u.GetSystemMetricsForDpi(4, dpi) + 2 * (u.GetSystemMetricsForDpi(33, dpi) + u.GetSystemMetricsForDpi(92, dpi))
    e = dpi / 96
    cabe = min((zona.right - zona.left) / (d.MAQUINA[2] * e), (zona.bottom - zona.top - titulo) / (d.MAQUINA[3] * e))
    os.environ["QT_SCALE_FACTOR"] = f"{max(min(cabe, d.TAMANO), .4):.4f}"


def main() -> int:
    logging.basicConfig(filename=d.RAIZ / "grabadora.log", filemode="w", encoding="utf-8", level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    for ruidoso in ("faster_whisper", "httpx", "httpcore", "huggingface_hub"):
        logging.getLogger(ruidoso).setLevel(logging.WARNING)
    sys.excepthook = lambda *e: logging.error("Error sin controlar", exc_info=e)
    threading.excepthook = lambda a: logging.error("Error en %s", a.thread,
                                                   exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
    ajustar_escala()
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("jeremy.grabadora")

    from PySide6.QtWidgets import QApplication
    from grabadora.dibujo import cargar_fuentes
    from grabadora.motor import Motor
    from grabadora.ventana import Ventana

    app = QApplication(sys.argv)
    cargar_fuentes()
    v = Ventana(Motor)
    v.show()
    codigo = app.exec()
    logging.shutdown()
    # Cierre inmediato: no espera a una transcripción ya abandonada ni deja al modelo
    # fallar mientras Windows descarga sus bibliotecas.
    k = ctypes.windll.kernel32
    k.GetCurrentProcess.restype = ctypes.c_void_p
    k.TerminateProcess(ctypes.c_void_p(k.GetCurrentProcess()), codigo)


if __name__ == "__main__":
    main()
