"""Whisper ajustado para frases cortas en CPU."""
from faster_whisper import WhisperModel

from .diseno import IDIOMA
from .segmentos import HZ

COMPLETO = 3000  # cuadros de 10 ms: la ventana de 30 s con la que trabaja Whisper


class Modelo(WhisperModel):
    """Whisper siempre procesa 30 s aunque la frase dure 5. Aquí se procesa solo lo que hay
    más un margen: es unas 4 veces más rápido y da el mismo texto. Si el resultado es
    dudoso, se repite con la ventana completa."""
    _cuadros = COMPLETO

    def encode(self, features):
        return super().encode(features[..., :self._cuadros])

    def _pasada(self, audio, cuadros, temperaturas):
        self._cuadros = cuadros
        trozos, _ = self.transcribe(audio, language=IDIOMA, beam_size=2, temperature=temperaturas,
                                    condition_on_previous_text=False, without_timestamps=True)
        return list(trozos)

    def texto(self, audio) -> str:
        n = max(1000, int(len(audio) / HZ * 100) + 300)
        n += n % 2
        trozos = []
        if n < COMPLETO:
            trozos = self._pasada(audio, n, 0)
        if not trozos or any(t.avg_logprob < -.7 or t.compression_ratio > 2.2 for t in trozos):
            trozos = self._pasada(audio, COMPLETO, [0, .4])
        return " ".join(t.text.strip() for t in trozos
                        if t.text.strip() and not (t.no_speech_prob > .6 and t.avg_logprob < -.7))
