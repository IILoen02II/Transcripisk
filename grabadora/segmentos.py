"""Pasa cada fuente a 16 kHz en una línea de tiempo común y la corta en frases por silencios."""
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soxr

from .audio import MIC

HZ = 16000
CUADRO = 512  # 32 ms
MEMORIA_S = 90


@dataclass
class Segmento:
    fuente: int
    inicio: float
    audio: np.ndarray

    @property
    def fin(self) -> float:
        return self.inicio + len(self.audio) / HZ


class DetectorVoz:
    """Silero VAD (viene con faster-whisper), conservando su memoria entre llamadas."""

    def __init__(self):
        import faster_whisper
        import onnxruntime as ort
        op = ort.SessionOptions()
        op.inter_op_num_threads = op.intra_op_num_threads = 1
        ruta = Path(faster_whisper.__file__).parent / "assets" / "silero_vad_v6.onnx"
        self._red = ort.InferenceSession(str(ruta), op, providers=["CPUExecutionProvider"])
        self._h = self._c = np.zeros((1, 1, 128), np.float32)
        self._previo = np.zeros(64, np.float32)

    def __call__(self, x: np.ndarray) -> np.ndarray:
        todo = np.concatenate([self._previo, x])
        filas = np.lib.stride_tricks.sliding_window_view(todo, CUADRO + 64)[::CUADRO]
        self._previo = todo[-64:]
        p, self._h, self._c = self._red.run(None, {"input": filas, "h": self._h, "c": self._c})
        return np.asarray(p).reshape(-1)


class Fuente:
    SILENCIO = 19       # cuadros de silencio que cierran una frase (0,6 s)
    SILENCIO_LARGA = 8  # ...si ya lleva más de LARGA segundos
    LARGA_S, MAXIMO_S = 8, 18
    PREVIO = 7          # cuadros que se conservan antes de la voz

    def __init__(self, fuente: int, al_cortar):
        self.fuente, self.al_cortar = fuente, al_cortar
        self._vad = DetectorVoz()
        self._formato, self._remuestra = None, None
        self.pos = 0  # muestras escritas en la línea de tiempo
        self._resto = np.zeros(0, np.float32)
        self._memoria: deque[np.ndarray] = deque()
        self._memoria_fin = 0
        self._frase: list[np.ndarray] | None = None
        self._probs: list[float] = []
        self._inicio = 0
        self._previos: deque[np.ndarray] = deque(maxlen=self.PREVIO)

    # --- entrada
    def recibir(self, datos: bytes, canales: int, tasa: int, fin: float) -> None:
        x = np.frombuffer(datos, np.int16).astype(np.float32) / 32768
        if canales > 1:
            x = x.reshape(-1, canales)
            # Los micrófonos en arreglo se anulan entre sí al promediarlos: basta uno.
            x = x[:, 0] if self.fuente == MIC else x.mean(1)
        duracion = len(x) / tasa
        if (canales, tasa) != self._formato:
            self._vaciar_remuestra()
            self._formato = (canales, tasa)
            self._remuestra = soxr.ResampleStream(tasa, HZ, 1, dtype="float32") if tasa != HZ else None
        # Si el sistema no suena, loopback no entrega nada: el hueco es silencio.
        self.rellenar(fin - duracion, .25)
        if self._remuestra:
            x = self._remuestra.resample_chunk(x)
        self._escribir(x)

    def rellenar(self, hasta: float, margen: float) -> None:
        falta = int(hasta * HZ) - self.pos
        if falta > margen * HZ:
            self._vaciar_remuestra()
            falta = int(hasta * HZ) - self.pos
            while falta > 0:
                n = min(falta, HZ * 10)
                self._escribir(np.zeros(n, np.float32))
                falta -= n

    def _vaciar_remuestra(self) -> None:
        if self._remuestra:
            self._escribir(self._remuestra.resample_chunk(np.zeros(0, np.float32), last=True))
            self._remuestra.clear()

    def _escribir(self, x: np.ndarray) -> None:
        if not len(x):
            return
        self.pos += len(x)
        self._memoria.append(x)
        self._memoria_fin += len(x)
        while self._memoria and sum_len(self._memoria) - len(self._memoria[0]) > MEMORIA_S * HZ:
            self._memoria.popleft()
        self._resto = np.concatenate([self._resto, x])
        n = len(self._resto) // CUADRO * CUADRO
        if n:
            listo, self._resto = self._resto[:n], self._resto[n:]
            base = self.pos - len(self._resto) - n
            for i, p in enumerate(self._vad(listo)):
                self._cuadro(listo[i * CUADRO:(i + 1) * CUADRO], float(p), base + i * CUADRO)

    def tramo(self, desde: float, hasta: float) -> np.ndarray:
        """Audio ya recibido entre dos segundos; con ceros donde no hay."""
        a, b = int(desde * HZ), int(hasta * HZ)
        salida = np.zeros(b - a, np.float32)
        y = self._memoria_fin
        for x in reversed(self._memoria):
            y -= len(x)
            i, j = max(a, y), min(b, y + len(x))
            if i < j:
                salida[i - a:j - a] = x[i - y:j - y]
            if y <= a:
                break
        return salida

    # --- corte en frases
    def _cuadro(self, x: np.ndarray, p: float, pos: int) -> None:
        if self._frase is None:
            if p < .5:
                self._previos.append(x)
                return
            self._frase = [*self._previos, x]
            self._probs = [0.0] * len(self._previos) + [p]
            self._inicio = pos - len(self._previos) * CUADRO
            self._previos.clear()
            return
        self._frase.append(x)
        self._probs.append(p)
        callado = 0
        for q in reversed(self._probs):
            if q >= .35:
                break
            callado += 1
        dura = len(self._frase) * CUADRO / HZ
        if callado >= (self.SILENCIO_LARGA if dura > self.LARGA_S else self.SILENCIO):
            self.cerrar()
        elif dura >= self.MAXIMO_S:
            # Habla sin parar: se corta en el punto más callado de los últimos 5 s.
            n = int(5 * HZ / CUADRO)
            medias = np.convolve(self._probs[-n:], np.ones(3) / 3, "same")[1:-1]
            energia = np.array([np.sqrt(np.mean(c * c)) for c in self._frase[-n:]])[1:-1]
            k = len(self._frase) - n + 1 + int(np.argmin(medias + energia / (energia.max() + 1e-9)))
            cola, probs = self._frase[k:], self._probs[k:]
            self._entregar(self._frase[:k], self._probs[:k], self._inicio)
            self._inicio += k * CUADRO
            self._frase, self._probs = cola, probs

    def cerrar(self) -> None:
        """Entrega la frase abierta, si la hay."""
        if self._frase is not None:
            self._entregar(self._frase, self._probs, self._inicio)
            self._previos.extend(self._frase[-3:])
            self._frase, self._probs = None, []

    def _entregar(self, cuadros, probs, inicio) -> None:
        if sum(q >= .5 for q in probs) >= 5:
            self.al_cortar(Segmento(self.fuente, inicio / HZ, np.concatenate(cuadros)))

    @property
    def abierta_desde(self) -> float | None:
        return None if self._frase is None else self._inicio / HZ


def sum_len(trozos) -> int:
    return sum(map(len, trozos))
