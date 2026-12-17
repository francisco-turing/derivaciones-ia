"""Pruebas de la regla simple de palabras clave (R5, R6).

Además de verificar el formato (R1, R2, CA3), documentan a propósito las
trampas en que cae, que son las que el componente completo debe resolver.
"""

import csv
import unittest
from pathlib import Path

from componente.privacidad import ocultar_datos_personales
from componente.propuesta import ESPECIALIDADES, URGENCIAS, contar_palabras, normalizar
from componente.regla_simple import regla_simple

DATOS = Path(__file__).resolve().parent.parent / "datos" / "06_derivaciones"


class FormatoDeSalida(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(DATOS / "derivaciones.csv", encoding="utf-8") as f:
            cls.textos = [ocultar_datos_personales(r["texto"]).texto for r in csv.DictReader(f)]

    def test_las_120_cumplen_r1_y_r2(self):
        for t in self.textos:
            p = regla_simple(t)
            self.assertIn(p.especialidad, ESPECIALIDADES)
            self.assertIn(p.urgencia, URGENCIAS)
            self.assertLessEqual(contar_palabras(p.explicacion), 30)
            self.assertTrue(0 <= p.confianza <= 1)
            self.assertEqual(p.metodo, "regla_simple")

    def test_la_explicacion_cita_una_palabra_del_texto(self):
        # CA3: cada cita entre «» es una palabra o frase literal del texto.
        import re
        for t in self.textos:
            p = regla_simple(t)
            citas = re.findall(r"«([^»]+)»", p.explicacion)
            if not t.strip():
                continue  # texto vacío: no hay dato que citar
            self.assertTrue(citas, p.explicacion)
            for c in citas:
                self.assertIn(normalizar(c), normalizar(t))

    def test_texto_vacio(self):
        for t in ("", None, "   "):
            p = regla_simple(t)
            self.assertEqual((p.especialidad, p.urgencia), ("Otra", "Regular"))
            self.assertEqual(p.confianza, 0.2)


class TrampasConocidas(unittest.TestCase):
    """La regla simple no entiende negaciones ni sinónimos. Esto es lo esperado."""

    def test_cae_en_la_negacion(self):
        p = regla_simple("Control de colon irritable estable, sin sangrado.")
        self.assertEqual(p.urgencia, "Urgente")  # debería ser Regular

    def test_no_reconoce_urgencia_sin_la_palabra_tipica(self):
        p = regla_simple("Deposiciones negras y mareos; hemoglobina baja.")
        self.assertEqual(p.urgencia, "Regular")  # debería ser Urgente: el error más grave

    def test_casos_que_si_resuelve(self):
        p = regla_simple("Fractura expuesta de tibia tras una caída.")
        self.assertEqual((p.especialidad, p.urgencia), ("Traumatología", "Urgente"))
        p = regla_simple("Lunar que cambia de color.")
        self.assertEqual((p.especialidad, p.urgencia), ("Dermatología", "Preferente"))
        p = regla_simple("Solicita certificado, sin síntomas.")
        self.assertEqual((p.especialidad, p.urgencia), ("Otra", "Regular"))


if __name__ == "__main__":
    unittest.main()
