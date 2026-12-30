"""Captura por separado del micrófono (Jeremy) y del audio del sistema (los demás).

El audio del sistema se toma con WASAPI loopback. Las dos fuentes nunca se mezclan.
"""
import ctypes
import logging
import threading
import time
from ctypes import POINTER, byref, c_uint32, c_void_p, c_wchar_p

import pyaudiowpatch as pa

MIC, SISTEMA = 0, 1
log = logging.getLogger(__name__)


class Reloj:
    """Segundos grabados. No avanza en pausa."""

    def __init__(self):
        self._total, self._desde = 0.0, None
        self._cerrojo = threading.Lock()

    def seguir(self):
        with self._cerrojo:
            if self._desde is None:
                self._desde = time.monotonic()

    def parar(self):
        with self._cerrojo:
            if self._desde is not None:
                self._total += time.monotonic() - self._desde
                self._desde = None

    @property
    def corriendo(self) -> bool:
        return self._desde is not None

    def segundos(self) -> float:
        with self._cerrojo:
            return self._total + (time.monotonic() - self._desde if self._desde is not None else 0)


class _GUID(ctypes.Structure):
    _fields_ = [("a", c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]

    def __init__(self, texto):
        super().__init__()
        ctypes.oledll.ole32.CLSIDFromString(c_wchar_p(texto), byref(self))


def _metodo(objeto, indice, *tipos):
    tabla = ctypes.cast(objeto, POINTER(POINTER(c_void_p))).contents
    return ctypes.WINFUNCTYPE(ctypes.HRESULT, c_void_p, *tipos)(tabla[indice])


def dispositivos_por_defecto() -> tuple[str, str]:
    """Identificadores de Windows del micrófono y la salida actuales ('' si no hay).
    PortAudio no se entera de los cambios (p. ej. al conectar audífonos); esto sí."""
    ole = ctypes.windll.ole32
    ole.CoInitializeEx(None, 0)
    enum, ids = c_void_p(), []
    ctypes.oledll.ole32.CoCreateInstance(
        byref(_GUID("{BCDE0395-E52F-467C-8E3D-C4579291692E}")), None, 1,
        byref(_GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")), byref(enum))
    try:
        for flujo in (1, 0):  # captura, salida
            disp, texto = c_void_p(), c_void_p()
            try:
                _metodo(enum, 4, ctypes.c_int, ctypes.c_int, POINTER(c_void_p))(enum, flujo, 0, byref(disp))
            except OSError:
                ids.append("")
                continue
            try:
                _metodo(disp, 5, POINTER(c_void_p))(disp, byref(texto))
                ids.append(ctypes.wstring_at(texto.value))
                ole.CoTaskMemFree(texto)
            finally:
                _metodo(disp, 2)(disp)
    finally:
        _metodo(enum, 2)(enum)
    return tuple(ids)


class Captura(threading.Thread):
    """Abre las dos fuentes y las vuelve a abrir si cambia o se cae un dispositivo.

    al_llegar(fuente, datos, canales, tasa, fin) recibe PCM de 16 bits; 'fin' es el segundo
    grabado en que terminó ese trozo. Corre en el hilo de audio: solo debe encolar.
    """

    def __init__(self, reloj: Reloj, al_llegar, al_avisar):
        super().__init__(name="captura", daemon=True)
        self.reloj, self.al_llegar, self.al_avisar = reloj, al_llegar, al_avisar
        self._parar = threading.Event()

    def terminar(self):
        self._parar.set()

    def _abrir(self, p, fuente):
        if fuente == MIC:
            info = p.get_default_wasapi_device(d_in=True)
        else:
            info = p.get_default_wasapi_loopback()
        canales, tasa = int(info["maxInputChannels"]), int(info["defaultSampleRate"])

        def llegada(datos, _n, _t, _estado):
            if self.reloj.corriendo:
                self.al_llegar(fuente, datos, canales, tasa, self.reloj.segundos())
            return None, pa.paContinue

        s = p.open(format=pa.paInt16, channels=canales, rate=tasa, input=True,
                   input_device_index=info["index"], frames_per_buffer=tasa // 25,
                   stream_callback=llegada)
        log.info("Fuente %s: %s, %s Hz, %s canales", fuente, info["name"], tasa, canales)
        return s

    def run(self):
        nombres = {MIC: "el micrófono", SISTEMA: "el sonido del sistema"}
        while not self._parar.is_set():
            p, abiertas, ids = pa.PyAudio(), {}, None
            try:
                try:
                    ids = dispositivos_por_defecto()
                except OSError:
                    log.exception("No se pudo consultar el dispositivo por defecto")
                for f in (MIC, SISTEMA):
                    try:
                        abiertas[f] = self._abrir(p, f)
                    except (OSError, LookupError, ValueError):
                        log.exception("No se pudo abrir la fuente %s", f)
                faltan = [nombres[f] for f in (MIC, SISTEMA) if f not in abiertas]
                self.al_avisar("captura", f"Aviso: no puedo captar {' ni '.join(faltan)}. Reviso cada "
                                          "pocos segundos." if faltan else "")
                abierto = time.monotonic()
                while not self._parar.wait(1.0):
                    if any(not s.is_active() for s in abiertas.values()):
                        log.warning("Se cayó una fuente de audio; se vuelve a abrir")
                        break
                    if faltan and time.monotonic() - abierto > 5:
                        break
                    try:
                        if ids is not None and dispositivos_por_defecto() != ids:
                            log.info("Cambió el dispositivo de audio")
                            break
                    except OSError:
                        pass
            except Exception:
                log.exception("Fallo en la captura")
                self._parar.wait(1.0)
            finally:
                for s in abiertas.values():
                    try:
                        s.close()
                    except OSError:
                        pass
                p.terminate()
