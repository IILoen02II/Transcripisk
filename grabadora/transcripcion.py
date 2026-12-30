"""El texto de una grabación: quién dijo qué y cuándo. No depende de Qt."""
import bisect
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .diseno import YO, reloj


@dataclass(order=True)
class Frase:
    inicio: float
    id: int
    quien: int = field(compare=False)  # 0 es Jeremy; 1, 2, 3... son los participantes
    texto: str = field(compare=False)


@dataclass
class Bloque:
    clave: tuple[int, int]  # estable mientras no cambie su contenido
    quien: int
    nombre: str
    inicio: float
    texto: str


class Transcripcion:
    def __init__(self):
        self.empezo = datetime.now()
        self.frases: list[Frase] = []
        self.nombres: dict[int, str] = {}
        self.version = 0
        self.version_guardada = 0
        self._ultimo: tuple[Path, str] | None = None

    @property
    def sin_guardar(self) -> bool:
        return bool(self.frases) and self.version != self.version_guardada

    def nombre(self, quien: int) -> str:
        return YO if quien == 0 else self.nombres.get(quien, f"Participante {quien}")

    def agregar(self, f: Frase) -> None:
        bisect.insort(self.frases, f)
        self.version += 1

    def quitar(self, id_frase: int) -> None:
        self.frases = [f for f in self.frases if f.id != id_frase]
        self.version += 1

    def renombrar(self, quien: int, nombre: str) -> None:
        nombre = " ".join(nombre.split())
        if quien == 0 or nombre == self.nombre(quien):
            return
        if nombre:
            self.nombres[quien] = nombre
        else:
            self.nombres.pop(quien, None)
        self.version += 1

    def unir(self, de: int, a: int) -> None:
        for f in self.frases:
            if f.quien == de:
                f.quien = a
        if de in self.nombres:
            self.nombres.setdefault(a, self.nombres[de])
            del self.nombres[de]
        self.version += 1

    def bloques(self) -> list[Bloque]:
        """Une las frases seguidas de una misma persona. Compara nombres, no números:
        si pones el mismo nombre a dos participantes, pasan a ser uno solo."""
        salida: list[Bloque] = []
        for f in self.frases:
            nombre, u = self.nombre(f.quien), salida[-1] if salida else None
            if u and u.nombre == nombre and (u.quien == 0) == (f.quien == 0):
                u.texto += " " + f.texto
                u.clave = (u.clave[0], f.id)
            else:
                salida.append(Bloque((f.id, f.id), f.quien, nombre, f.inicio, f.texto))
        return salida

    def a_texto(self) -> str:
        return "".join(f"[{reloj(b.inicio)}] {b.nombre}: {b.texto}\n" for b in self.bloques())

    def guardar(self, carpeta: Path) -> Path:
        """Un archivo por grabación. Si lo editaste a mano, no lo pisa: crea otro."""
        carpeta.mkdir(parents=True, exist_ok=True)
        texto, ruta = self.a_texto(), None
        if self._ultimo:
            anterior, contenido = self._ultimo
            if anterior.exists() and anterior.read_text(encoding="utf-8") == contenido:
                ruta = anterior
        if ruta is None:
            base = f"Transcripción {self.empezo:%Y-%m-%d %H-%M-%S}"
            ruta, n = carpeta / f"{base}.txt", 2
            while ruta.exists():
                ruta, n = carpeta / f"{base} ({n}).txt", n + 1
        temporal = ruta.with_suffix(".tmp")
        temporal.write_text(texto, encoding="utf-8")
        temporal.replace(ruta)
        self._ultimo = (ruta, texto)
        self.version_guardada = self.version
        return ruta
