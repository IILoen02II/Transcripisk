"""Motor: recibe el audio, lo corta en frases, decide quién habla y transcribe.

Hilos: captura (audio.py), uno por grabación que corta en frases, y uno que transcribe.
La interfaz solo recibe avisos emitir(sesion, tipo, dato):
  "frase" (inicio, id, quien, texto) | "quitar" id | "unir" (de, a) | "aviso" texto | "fin" None
"""
import difflib
import itertools
import logging
import os
import queue
import re
import threading
import unicodedata
from dataclasses import dataclass

import numpy as np

from .audio import MIC, SISTEMA, Captura, Reloj
from .diseno import IDIOMA
from .segmentos import HZ, Fuente, Segmento

MODELO = "small"
HILOS = max(2, (os.cpu_count() or 4) * 3 // 4)  # deja sitio para Zoom o Meet
AVISO_ECO = "Aviso: tu micrófono capta los parlantes. Usa audífonos para que cada voz salga con su nombre."
AVISO_MUDO = "Aviso: el micrófono no da señal. Revisa que no esté silenciado en Windows."
# Frases que Whisper inventa cuando solo hay ruido.
INVENTADAS = ("amara org", "gracias por ver el video", "suscribete al canal",
              "suscribete a nuestro canal", "subtitulos realizados por")
log = logging.getLogger(__name__)


def palabras(texto: str) -> list[str]:
    t = unicodedata.normalize("NFD", texto.lower())
    return re.findall(r"\w+", "".join(c for c in t if unicodedata.category(c) != "Mn"))


def repetido(mic: str, sistema: str) -> bool:
    """¿Lo del micrófono es una copia de lo que sonó en el sistema?"""
    a, b = palabras(mic), palabras(sistema)
    if len(a) < 3:
        return False
    iguales = sum(m.size for m in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks())
    return iguales / len(a) >= .7


@dataclass
class Turno:
    sesion: "Sesion"
    fuente: int
    inicio: float
    audio: np.ndarray
    quien: int = 0

    @property
    def fin(self) -> float:
        return self.inicio + len(self.audio) / HZ


class Sesion(threading.Thread):
    """Una grabación: su reloj, sus dos fuentes y el hilo que las corta en frases."""

    def __init__(self, numero: int, trabajos: queue.Queue, avisar, captura=Captura):
        super().__init__(name=f"sesion-{numero}", daemon=True)
        self.numero, self.trabajos, self.avisar = numero, trabajos, avisar
        self.reloj = Reloj()
        self.entrada: queue.Queue = queue.Queue()
        self.captura = captura(self.reloj, lambda *a: self.entrada.put(a), avisar)
        self.publicadas: list[tuple[int, float, float, str, int]] = []
        self.uniones: list[tuple[int, int]] = []
        self.descartada = False
        self._llegada = {MIC: 0.0, SISTEMA: 0.0}
        self._espera: list[Segmento] = []
        self._mudo = 0.0

    def run(self) -> None:
        try:
            self.fuentes = {f: Fuente(f, self._cortado) for f in (MIC, SISTEMA)}
            while (dato := self._siguiente()) != "fin":
                if self.descartada:
                    continue
                if dato == "corte":
                    self._cerrar_frases()
                elif dato is not None:
                    f, datos, canales, tasa, fin = dato
                    self._llegada[f] = fin
                    if f == MIC:
                        self._vigilar_mudo(datos, canales, tasa)
                    self.fuentes[f].recibir(datos, canales, tasa, fin)
                    self._rellenar_calladas(fin)
                elif self.reloj.corriendo:
                    self._rellenar_calladas(self.reloj.segundos())
                self._soltar()
            if not self.descartada:
                self._cerrar_frases()
        except Exception:
            log.exception("Fallo al procesar el audio")
            self.avisar("audio", "Aviso: hubo un error con el audio. Detén y vuelve a grabar.")
        finally:
            self.trabajos.put(("fin", self))

    def _rellenar_calladas(self, ahora: float) -> None:
        """Una fuente que no entrega nada está en silencio: su línea de tiempo también avanza."""
        for f, fuente in self.fuentes.items():
            if ahora - self._llegada[f] > .5:
                fuente.rellenar(ahora - .3, .2)

    def _siguiente(self):
        try:
            return self.entrada.get(timeout=.1)
        except queue.Empty:
            return None

    def _vigilar_mudo(self, datos, canales, tasa) -> None:
        if any(datos):
            if self._mudo >= 10:
                self.avisar("mudo", "")
            self._mudo = 0.0
            return
        antes, self._mudo = self._mudo, self._mudo + len(datos) / 2 / canales / tasa
        if antes < 10 <= self._mudo:
            self.avisar("mudo", AVISO_MUDO)

    def _cerrar_frases(self) -> None:
        t = self.reloj.segundos()
        for f in self.fuentes.values():
            f.rellenar(t, .2)
            f.cerrar()
        self._soltar(todo=True)

    def _cortado(self, s: Segmento) -> None:
        if s.fuente == SISTEMA:
            self.trabajos.put(("sistema", self, s, None))
        else:
            self._espera.append(s)

    def _soltar(self, todo=False) -> None:
        """Una frase del micrófono espera a tener lo que sonó en el sistema a la vez."""
        from .eco import ANTES, DESPUES
        sis = self.fuentes[SISTEMA]
        while self._espera and (todo or sis.pos / HZ >= self._espera[0].fin + DESPUES):
            s = self._espera.pop(0)
            self.trabajos.put(("mic", self, s, sis.tramo(s.inicio - ANTES, s.fin + DESPUES)))


class Motor:
    def __init__(self, emitir, captura=Captura):
        self._emitir, self._captura = emitir, captura
        self._trabajos: queue.Queue = queue.Queue()
        self._ids = itertools.count(1)
        self._avisos: dict[str, str] = {}
        self._con_nombre: set[int] = set()
        self.sesion: Sesion | None = None
        self.listo = threading.Event()
        self.retraso = 0.0  # segundos entre que termina una frase y aparece su texto
        self._hilo = threading.Thread(target=self._transcribir, name="transcriptor", daemon=True)
        self._hilo.start()

    # --- lo que usa la interfaz
    def segundos(self) -> float:
        return self.sesion.reloj.segundos() if self.sesion else 0.0

    def grabar(self) -> int:
        self.cerrar()
        n = self.sesion.numero + 1 if self.sesion else 1
        self._avisos, self._con_nombre = {k: v for k, v in self._avisos.items() if k == "modelo"}, set()
        self.sesion = Sesion(n, self._trabajos, lambda clave, texto: self._avisar(n, clave, texto), self._captura)
        self.sesion.reloj.seguir()
        self.sesion.captura.start()
        self.sesion.start()
        if self._avisos:
            self._avisar(n, "modelo", self._avisos["modelo"])
        return n

    def pausar(self) -> None:
        self.sesion.reloj.parar()
        self.sesion.entrada.put("corte")

    def seguir(self) -> None:
        self.sesion.reloj.seguir()

    def detener(self) -> None:
        self.sesion.reloj.parar()
        self.sesion.captura.terminar()
        self.sesion.entrada.put("fin")

    def nombrar(self, quien: int, tiene_nombre: bool) -> None:
        (self._con_nombre.add if tiene_nombre else self._con_nombre.discard)(quien)

    def cerrar(self) -> None:
        """Abandona lo que quede de la grabación actual."""
        if self.sesion:
            self.sesion.descartada = True
            self.detener()

    # --- avisos
    def _avisar(self, sesion: int, clave: str, texto: str) -> None:
        if self.sesion and sesion != self.sesion.numero:
            return
        self._avisos[clave] = texto
        self._emitir(sesion, "aviso", "\n".join(t for t in self._avisos.values() if t))

    # --- hilo que transcribe
    def _cargar(self):
        from .modelo import Modelo
        from .voces import Voces
        op = dict(device="cpu", compute_type="int8", cpu_threads=HILOS)
        try:
            modelo = Modelo(MODELO, local_files_only=True, **op)
        except Exception:
            log.warning("El modelo no está en el equipo; se descarga una vez")
            modelo = Modelo(MODELO, **op)
        return modelo, Voces()

    def _transcribir(self) -> None:
        try:
            self._modelo, self._voces = self._cargar()
        except Exception:
            log.exception("No se pudo cargar el modelo")
            self._avisos["modelo"] = ("Aviso: no se pudo cargar el modelo de transcripción. "
                                      "Conéctate a internet y vuelve a abrir la app.")
            if self.sesion:
                self._avisar(self.sesion.numero, "modelo", self._avisos["modelo"])
            return
        self.listo.set()
        cola: list = []
        actual = None
        while True:
            if not cola:
                cola += self._preparar(self._trabajos.get())
            # Mira solo unas pocas por delante: si preparara todas las que llegan, con mucha
            # carga nunca le tocaría transcribir.
            while len(cola) < 4:
                try:
                    cola += self._preparar(self._trabajos.get_nowait())
                except queue.Empty:
                    break
            cola = [t for t in cola if not t[1].descartada]
            if not cola:
                continue
            tipo, sesion, turno = cola.pop(0)
            if tipo == "fin":
                self._emitir(sesion.numero, "fin", None)
                continue
            # Con retraso, las frases seguidas de una misma persona se transcriben juntas.
            while (cola and cola[0][0] == "turno" and cola[0][1] is sesion
                   and (s := cola[0][2]).fuente == turno.fuente and s.quien == turno.quien
                   and 0 <= s.inicio - turno.fin < 1.5 and s.fin - turno.inicio < 25):
                hueco = np.zeros(int((s.inicio - turno.fin) * HZ), np.float32)
                turno.audio = np.concatenate([turno.audio, hueco, s.audio])
                cola.pop(0)
            try:
                self._publicar(turno, self._a_texto(turno.audio))
            except Exception:
                log.exception("Fallo al transcribir una frase")
                self._publicar(turno, "[no se pudo transcribir esta parte]")

    def _preparar(self, trabajo) -> list:
        """Decide quién habla en cada frase recibida."""
        tipo, sesion, *resto = trabajo
        if tipo == "fin" or sesion.descartada:
            return [("fin", sesion, None)]
        s, sis = resto
        if getattr(self, "_sesion_voces", None) is not sesion:
            self._sesion_voces = sesion
            self._voces.reiniciar()
        try:
            if tipo == "mic":
                from .eco import quitar_eco
                audio, eco = quitar_eco(s.audio, sis)
                if eco and "eco" not in self._avisos:
                    self._avisar(sesion.numero, "eco", AVISO_ECO)
                    quitar = threading.Timer(20, self._avisar, (sesion.numero, "eco", ""))
                    quitar.daemon = True
                    quitar.start()
                return [] if audio is None else [("turno", sesion, Turno(sesion, MIC, s.inicio, audio))]
            self._voces.con_nombre = set(self._con_nombre)
            turnos = []
            for a, b in self._voces.cortar(s.audio):
                q = self._voces.quien(s.audio[a:b])
                if turnos and turnos[-1][2] == q:
                    turnos[-1] = (turnos[-1][0], b, q)
                else:
                    turnos.append((a, b, q))
            salida = [("turno", sesion, Turno(sesion, SISTEMA, s.inicio + a / HZ, s.audio[a:b], q))
                      for a, b, q in turnos]
            for de, a in self._voces.uniones():
                sesion.uniones.append((de, a))
                self._emitir(sesion.numero, "unir", (de, a))
                for _, _, t in salida:
                    t.quien = a if t.quien == de else t.quien
            return salida
        except Exception:
            log.exception("Fallo al separar las voces")
            return [("turno", sesion, Turno(sesion, s.fuente, s.inicio, s.audio, 0 if s.fuente == MIC else 1))]

    def _a_texto(self, audio: np.ndarray) -> str:
        pico = float(np.abs(audio).max())
        if 0 < pico < .3:  # voz baja: se sube el volumen
            audio = audio * min(.5 / pico, 20)
        texto = self._modelo.texto(audio)
        limpio = " ".join(palabras(texto))
        if not limpio or (len(limpio) < 90 and any(i in limpio for i in INVENTADAS)):
            return ""
        return texto

    def _publicar(self, t: Turno, texto: str) -> None:
        s = t.sesion
        if not texto or s.descartada:
            return
        quien = t.quien
        for de, a in s.uniones:  # pudo unirse mientras esperaba su turno
            quien = a if quien == de and t.fuente == SISTEMA else quien
        n = next(self._ids)
        nueva = (t.fuente, t.inicio, t.fin, texto, n)
        s.publicadas = [p for p in s.publicadas if p[2] > t.inicio - 60]
        # Segunda red contra el eco: el mismo texto a la vez en ambas fuentes es de los demás.
        for mic in ([nueva] if t.fuente == MIC else [p for p in s.publicadas if p[0] == MIC]):
            otros = [p for p in (*s.publicadas, nueva) if p[0] == SISTEMA
                     and min(p[2], mic[2]) - max(p[1], mic[1]) > 0]
            cubre = sum(min(p[2], mic[2]) - max(p[1], mic[1]) for p in otros)
            if cubre > .5 * (mic[2] - mic[1]) and repetido(mic[3], " ".join(p[3] for p in sorted(otros, key=lambda p: p[1]))):
                if mic is nueva:
                    return
                s.publicadas.remove(mic)
                self._emitir(s.numero, "quitar", mic[4])
        s.publicadas.append(nueva)
        self.retraso = s.reloj.segundos() - t.fin
        self._emitir(s.numero, "frase", (t.inicio, n, quien, texto))
