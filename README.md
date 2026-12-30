# Grabadora

Aplicación de escritorio para Windows que transcribe en vivo reuniones de Zoom y Google Meet, con forma
de grabadora de cinta. Separa lo que dices tú (micrófono) de lo que dicen los demás (audio del sistema) y
distingue a los participantes por su voz.

![La grabadora en marcha](captura-app.png)

Todo se procesa en tu equipo: el audio no se envía a ningún sitio ni se guarda.

## Instalar
Necesitas Windows 10 u 11 y Python 3.14 (es la versión con la que se ha probado).

    py -m venv .venv
    .venv\Scripts\python.exe -m pip install -r requirements.txt

Después abre `Grabadora.cmd` con doble clic. La primera vez descarga el modelo Whisper `small`
(unos 480 MB); a partir de ahí funciona sin internet.

## Usar
- **Grabar / Pausar / Seguir**, **Detener** y **Guardar**. Los textos quedan en `transcripciones/`.
- Haz clic en "Participante N" para escribir su nombre. Enter acepta, Esc cancela. Si alguien sale
  repartido en dos participantes, ponles el mismo nombre y se unen.
- Usa audífonos si puedes. Con parlantes la app quita el eco, pero no siempre será perfecto.
- Graba el micrófono y la salida predeterminados de Windows. Zoom debe sonar por esa misma salida.
- Si te silencias en Zoom o Meet, la grabadora te sigue oyendo: usa Pausar.
- Avisa a los demás de que estás transcribiendo.

## Ajustes
- `grabadora/diseno.py`: `TAMANO` (0.8 = 80 % del diseño original), `DURACION_CINTA_S` (60 min), `IDIOMA` ("es"), `YO` ("Jeremy").
- `grabadora/voces.py`: `MISMA` sube si junta a dos personas; baja si separa a una en varias.

## Si algo falla
Revisa `grabadora.log` (se reinicia cada vez que abres la app; no contiene lo que se dijo).

## Pruebas
    .venv\Scripts\python.exe pruebas\test_transcripcion.py

## Estado
Probada con reuniones simuladas y voces sintéticas. Falta comprobarla en llamadas reales de Zoom y Meet
y en una grabación de una hora seguida.

## Componentes de terceros
- Transcripción: [faster-whisper](https://github.com/SYSTRAN/faster-whisper).
- Voces: [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) con el modelo
  `wespeaker_en_voxceleb_resnet34_LM` de [WeSpeaker](https://github.com/wenet-e2e/wespeaker)
  (`modelos/voces.onnx`).
- Audio: [PyAudioWPatch](https://github.com/s0d3s/PyAudioWPatch). Interfaz: PySide6 (Qt).
- Fuentes Silkscreen y Share Tech Mono, con licencia SIL OFL (textos en `fuentes/`).
