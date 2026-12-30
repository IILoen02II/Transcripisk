"""Quita del micrófono lo que sale por los parlantes, para que los demás no salgan como Jeremy.

Se conoce exactamente qué sonó (audio del sistema). Por cada frase del micrófono se estima
el camino parlante-cuarto-micrófono, se resta, y se mira en qué momentos queda voz propia.
"""
import numpy as np

HZ = 16000
N, SALTO = 1024, 256
TOMAS = 12                 # cuadros de reverberación que se modelan (~190 ms)
ANTES, DESPUES = .7, .4    # segundos extra del sistema que necesita quitar_eco
_V = np.hanning(N + 1)[:N].astype(np.float32)


def _stft(x):
    x = np.pad(x, (N, N))
    c = np.lib.stride_tricks.sliding_window_view(x, N)[::SALTO]
    return np.fft.rfft(c * _V, axis=1)


def _istft(X, n):
    c = np.fft.irfft(X, N, axis=1) * _V
    y, w = np.zeros(n + 3 * N), np.zeros(n + 3 * N)
    for i, t in enumerate(c):
        y[i * SALTO:i * SALTO + N] += t
        w[i * SALTO:i * SALTO + N] += _V ** 2
    return (y / np.maximum(w, 1e-3))[N:N + n].astype(np.float32)


def _retardo(mic, sis):
    """Muestras que hay que avanzar en 'sis' para alinearlo con 'mic' (correlación de fase)."""
    n = 1 << int(np.ceil(np.log2(len(mic) + len(sis))))
    C = np.fft.rfft(mic, n) * np.conj(np.fft.rfft(sis, n))
    f = np.fft.rfftfreq(n, 1 / HZ)
    C[(f < 200) | (f > 5000)] = 0
    c = np.fft.irfft(C / (np.abs(C) + 1e-9), n)
    tope = int((ANTES + DESPUES) * HZ)
    # mic[i] corresponde a sis[i + ANTES*HZ - retardo]
    lags = np.arange(-tope, 1)
    return -int(lags[np.argmax(np.abs(c[lags]))])


def quitar_eco(mic: np.ndarray, sis: np.ndarray):
    """sis abarca [inicio - ANTES, fin + DESPUES] del tramo de mic.
    Devuelve (audio con solo la voz propia o None si no queda, hubo_eco)."""
    if np.sqrt(np.mean(sis ** 2)) < 1e-4:
        return mic, False
    r = _retardo(mic, sis)
    ref = sis[r:r + len(mic)]
    ref = np.pad(ref, (0, len(mic) - len(ref)))
    M, S = _stft(mic), _stft(ref)
    T = len(M)
    # Regresión por frecuencia: cada cuadro del micrófono según los del sistema.
    cols = []
    for k in range(-2, TOMAS):
        c = np.roll(S, k, axis=0)
        if k > 0:
            c[:k] = 0
        elif k < 0:
            c[k:] = 0
        cols.append(c)
    X = np.stack(cols, 2).transpose(1, 0, 2)               # frecuencia, tiempo, toma
    G = X.conj().transpose(0, 2, 1) @ X
    traza = np.trace(G, axis1=1, axis2=2).real / X.shape[2]
    G += (traza * 1e-2 + 1e-6)[:, None, None] * np.eye(X.shape[2])
    b = X.conj().transpose(0, 2, 1) @ M.T[:, :, None]
    eco = (X @ np.linalg.solve(G, b))[:, :, 0].T
    R = M - eco

    banda = slice(int(200 * N / HZ), int(5000 * N / HZ))
    suave = np.ones(9) / 9                                  # ~150 ms
    em = np.convolve((np.abs(M[:, banda]) ** 2).sum(1), suave, "same") + 1e-9
    er = np.convolve((np.abs(R[:, banda]) ** 2).sum(1), suave, "same") + 1e-9
    # Un ajuste al azar también explica algo: se descuenta según lo corto que sea el tramo.
    azar = min(.6, X.shape[2] / max(T - 8, 1))
    queda = np.minimum(1, er / em / (1 - azar))
    fuerte = em > np.percentile(em, 95) * 1e-2
    explicado = 1 - (er[fuerte].sum() / em[fuerte].sum()) / (1 - azar)
    if explicado < .12 and (queda[fuerte] < .4).mean() < .15:
        return mic, False                                   # audífonos: no hay eco que quitar
    propia = (queda > .5) & (er > np.percentile(em, 95) * 1e-2)
    # Se ignoran los destellos de menos de ~190 ms y se ensancha lo que queda.
    propia = np.convolve(propia, np.ones(12), "same") >= 11
    propia = np.convolve(propia, np.ones(25), "same") > 0
    if propia.sum() * SALTO / HZ < .5:
        return None, True
    return _istft(R * np.where(propia, 1, .02)[:, None], len(mic)), True
