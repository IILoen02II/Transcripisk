"""Separa por voz a quienes hablan en el audio del sistema: Participante 1, 2, 3..."""
import numpy as np
import sherpa_onnx

from .diseno import RAIZ

HZ = 16000
MISMA = .55        # parecido mínimo para decir que es alguien ya conocido
MISMA_CORTA = .45  # ...en frases de menos de 2,5 s, cuya huella es menos fiable
UNIR = .68         # dos participantes tan parecidos son la misma persona
CAMBIO = .45       # por debajo de esto, a ambos lados hablan personas distintas
MINIMO_S = 1.2     # con menos voz que esto no se crea un participante nuevo


class Voces:
    def __init__(self, modelo=RAIZ / "modelos" / "voces.onnx"):
        self._red = sherpa_onnx.SpeakerEmbeddingExtractor(
            sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(modelo), num_threads=4))
        self.reiniciar()

    def reiniciar(self) -> None:
        self._sumas: dict[int, np.ndarray] = {}
        self._pesos: dict[int, float] = {}
        self._siguiente = 1
        self.con_nombre: set[int] = set()

    def huella(self, x: np.ndarray) -> np.ndarray:
        s = self._red.create_stream()
        s.accept_waveform(HZ, x)
        s.input_finished()
        v = np.asarray(self._red.compute(s), np.float32)
        return v / (np.linalg.norm(v) + 1e-9)

    def centro(self, q: int) -> np.ndarray:
        return self._sumas[q] / (np.linalg.norm(self._sumas[q]) + 1e-9)

    def cortar(self, x: np.ndarray) -> list[tuple[int, int]]:
        """Divide una frase donde cambia la voz aunque no haya pausa."""
        v, paso = int(1.5 * HZ), int(.75 * HZ)
        if len(x) < 2 * v:
            return [(0, len(x))]
        ini = list(range(0, len(x) - v + 1, paso))
        h = np.stack([self.huella(x[i:i + v]) for i in ini])
        d = v // paso
        parecido = np.array([h[i] @ h[i + d] for i in range(len(h) - d)])  # frontera en ini[i] + v
        cortes = []
        for i in np.argsort(parecido):
            f = ini[i] + v
            if parecido[i] >= CAMBIO:
                break
            if all(abs(f - c) > v for c in cortes):
                cortes.append(f)
        # Cada corte se lleva al punto más callado de alrededor.
        finos = []
        for c in cortes:
            a, b = max(0, c - HZ * 6 // 10), min(len(x), c + HZ * 6 // 10)
            e = np.convolve(x[a:b] ** 2, np.ones(800) / 800, "same")
            finos.append(a + int(np.argmin(e)))
        bordes = [0, *sorted(finos), len(x)]
        return [(a, b) for a, b in zip(bordes, bordes[1:]) if b - a > HZ // 5]

    def quien(self, x: np.ndarray) -> int:
        h, dura = self.huella(x), len(x) / HZ
        minimo = MISMA if dura >= 2.5 else MISMA_CORTA
        mejor, s = None, -1.0
        for q in self._sumas:
            p = float(h @ self.centro(q))
            if p > s:
                mejor, s = q, p
        if mejor is None or (s < minimo and dura >= MINIMO_S):
            mejor, self._siguiente = self._siguiente, self._siguiente + 1
            self._sumas[mejor], self._pesos[mejor] = np.zeros_like(h), 0.0
        elif s < minimo:
            return mejor  # muy corto para estar seguro: no ensucia la voz conocida
        peso = min(dura, 10.0)
        self._sumas[mejor] = self._sumas[mejor] + h * peso
        self._pesos[mejor] += peso
        return mejor

    def uniones(self) -> list[tuple[int, int]]:
        """Participantes que resultaron ser la misma persona: [(de, a)].
        Nunca une a dos a los que ya les pusiste nombre."""
        salida = []
        while True:
            qs = sorted(self._sumas)
            pares = [(float(self.centro(a) @ self.centro(b)), a, b) for i, a in enumerate(qs) for b in qs[i + 1:]
                     if not {a, b} <= self.con_nombre]
            if not pares or max(pares)[0] < UNIR:
                return salida
            _, a, b = max(pares)
            self._sumas[a] = self._sumas[a] + self._sumas.pop(b)
            self._pesos[a] += self._pesos.pop(b)
            if b in self.con_nombre:
                self.con_nombre.discard(b)
                self.con_nombre.add(a)
            salida.append((b, a))
