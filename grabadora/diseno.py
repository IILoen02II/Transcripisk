"""Medidas, colores y constantes. La fuente de verdad es grabadora-referencia.html."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
YO = "Jeremy"
IDIOMA = "es"

# Tiempo que tarda la cinta en pasar de un carrete al otro (la referencia usa 150).
DURACION_CINTA_S = 60 * 60
RADIO_LLENO, RADIO_VACIO = 31, 16
VUELTA_S, PASOS_VUELTA = 3.0, 16
AVANCE_S, PASOS_AVANCE = 0.6, 8

ANCHO, ALTO = 960, 680  # lienzo de la referencia, con su fondo alrededor
# La ventana muestra solo la máquina, sin ese fondo: x, y, ancho, alto dentro del lienzo.
MAQUINA = (24, 16, 912, 636)
TAMANO = 0.8  # 1 es el tamaño de la referencia

FONDO = "#16282b"
CUERPO, CLARO, OSCURO = "#3b6a6a", "#649990", "#264a4c"
NEGRO, CONTORNO, HUNDIDO = "#0c181a", "#0b1618", "#1d3b3d"
TEXTO_CUERPO = "#e8efe0"
PANTALLA, TINTA, ETIQUETA, HORA = "#b7c79b", "#1c2a17", "#d3dfbb", "#3a4c2c"
BARRA = "#5d7048"
NARANJA = ("#e2703a", "#f3a57c", "#a94a1d", "#1b0d05")  # cara, brillo, sombra, tinta
CREMA = ("#d9dcc8", "#f7f8ee", "#9ca189", FONDO)

LUZ = {"listo": "#73000000", "grabando": "#ff5a2a", "pausa": "#ffc477", "detenido": "#73000000"}
VISTA = {  # estado: texto, tecla 1, icono
    "listo": ("Listo", "Grabar", "grabar"),
    "grabando": ("Grabando", "Pausar", "pausar"),
    "pausa": ("En pausa", "Seguir", "seguir"),
    "detenido": ("Detenido", "Grabar", "grabar"),
}
ICONO = {
    "grabar": "M2 1h4v1h1v4H6v1H2V6H1V2h1z",
    "pausar": "M1 1h2v6H1zM5 1h2v6H5z",
    "seguir": "M1 0h2v1h2v1h1v1h1v2H6v1H5v1H3v1H1z",
    "detener": "M1 1h6v6H1z",
    "guardar": "M0 0h7v1h1v7H0zM2 1v2h3V1zM2 5v2h4V5z",
}
BIENVENIDA = "Pulsa Grabar para empezar a transcribir."


def reloj(segundos: float) -> str:
    s = int(segundos)
    return f"{s // 60:02d}:{s % 60:02d}"
