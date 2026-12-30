import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
from grabadora.motor import repetido
from grabadora.segmentos import CUADRO, HZ, Fuente
from grabadora.transcripcion import Frase, Transcripcion


class Texto(unittest.TestCase):
    def setUp(self):
        self.t = Transcripcion()
        for f in ((21, 3, 0, "Perfecto."), (12, 1, 1, "Sí, te escucho."), (15, 2, 1, "Terminé."), (30, 4, 2, "Yo ayudo.")):
            self.t.agregar(Frase(*f))

    def test_ordena_y_une_bloques(self):
        self.assertEqual(self.t.a_texto(), "[00:12] Participante 1: Sí, te escucho. Terminé.\n"
                                          "[00:21] Jeremy: Perfecto.\n[00:30] Participante 2: Yo ayudo.\n")

    def test_renombra_antes_y_despues(self):
        self.t.renombrar(1, "  Ana   Torres Rojas ")
        self.t.agregar(Frase(40, 5, 1, "Listo."))
        self.assertEqual([b.nombre for b in self.t.bloques()],
                         ["Ana Torres Rojas", "Jeremy", "Participante 2", "Ana Torres Rojas"])
        self.t.renombrar(1, "")
        self.assertEqual(self.t.bloques()[0].nombre, "Participante 1")

    def test_mismo_nombre_es_un_bloque_pero_nunca_con_jeremy(self):
        self.t.renombrar(1, "Ana"); self.t.renombrar(2, "Ana"); self.t.quitar(3)
        self.assertEqual(len(self.t.bloques()), 1)
        self.t.agregar(Frase(50, 9, 0, "Yo.")); self.t.renombrar(1, "Jeremy"); self.t.renombrar(2, "Jeremy")
        self.assertEqual(len(self.t.bloques()), 2)

    def test_unir_conserva_el_nombre(self):
        self.t.renombrar(2, "Luis Paredes Soto"); self.t.unir(2, 1)
        self.assertEqual({b.nombre for b in self.t.bloques()}, {"Luis Paredes Soto", "Jeremy"})

    def test_guardar(self):
        with tempfile.TemporaryDirectory() as c:
            self.assertTrue(self.t.sin_guardar)
            a = self.t.guardar(Path(c)); self.assertFalse(self.t.sin_guardar)
            self.t.agregar(Frase(60, 8, 0, "Más ñandú.")); self.assertTrue(self.t.sin_guardar)
            self.assertEqual(self.t.guardar(Path(c)), a)
            self.assertIn("[01:00] Jeremy: Más ñandú.", a.read_text(encoding="utf-8"))
            a.write_text("editado a mano", encoding="utf-8")
            b = self.t.guardar(Path(c))
            self.assertNotEqual(a, b); self.assertEqual(a.read_text(encoding="utf-8"), "editado a mano")

    def test_repetido(self):
        self.assertTrue(repetido("termine la pantalla de inicio", "Sí. Terminé la pantalla de inicio y falta más"))
        self.assertFalse(repetido("yo reviso el presupuesto", "Terminé la pantalla de inicio"))
        self.assertFalse(repetido("Sí, claro", "Sí, claro"))


class Linea(unittest.TestCase):
    def test_huecos_del_sistema_son_silencio(self):
        f = Fuente(1, lambda s: None)
        dato = np.full(1920 * 2, 1000, np.int16).tobytes()
        f.recibir(dato, 2, 48000, 100.04)
        f.recibir(dato, 2, 48000, 100.08)
        self.assertAlmostEqual(f.pos / HZ, 100.08, delta=.05)
        x = f.tramo(99, 100.05)
        self.assertEqual(len(x), int(100.05 * HZ) - 99 * HZ)
        self.assertEqual(float(np.abs(x[:HZ // 2]).max()), 0)
        self.assertGreater(float(x[int(1.03 * HZ)]), .02)

    def test_habla_sin_pausa_no_pierde_audio(self):
        cortes = []
        f = Fuente(0, cortes.append)
        f._vad = lambda x: np.full(len(x) // CUADRO, .9)
        x = (np.random.default_rng(0).standard_normal(60 * HZ) * 3000).astype(np.int16)
        for i in range(0, len(x), 640):
            f.recibir(x[i:i + 640].tobytes(), 1, HZ, (i + 640) / HZ)
        f.cerrar()
        junto = np.concatenate([c.audio for c in cortes])
        self.assertTrue(np.allclose(junto, x[:len(junto)] / 32768))
        self.assertLess(len(x) - len(junto), CUADRO)


if __name__ == "__main__":
    unittest.main()
