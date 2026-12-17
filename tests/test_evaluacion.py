"""La evaluación corre de punta a punta y salida.csv cumple formato_salida.md."""

import contextlib
import csv
import io
import unittest

import evaluar
from componente.propuesta import ESPECIALIDADES, REVISION_HUMANA, URGENCIAS


class SalidaOficial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with contextlib.redirect_stdout(io.StringIO()):
            evaluar.main([])
        with open(evaluar.RESULTADOS / "salida.csv", encoding="utf-8") as f:
            cls.lector = csv.DictReader(f)
            cls.filas = list(cls.lector)

    def test_columnas_y_filas(self):
        self.assertEqual(self.lector.fieldnames, evaluar.COLUMNAS_OFICIALES)
        self.assertEqual(len(self.filas), 120)
        self.assertEqual(len({f["derivacion_id"] for f in self.filas}), 120)

    def test_valores_validos(self):
        for f in self.filas:
            self.assertIn(f["especialidad"], ESPECIALIDADES)
            self.assertIn(f["urgencia"], URGENCIAS + (REVISION_HUMANA,))
            self.assertTrue(0 <= float(f["confianza"]) <= 1)
            self.assertLessEqual(len(f["explicacion"].split()), 30)

    def test_informe_generado(self):
        self.assertTrue((evaluar.RESULTADOS / "resultados.md").exists())


if __name__ == "__main__":
    unittest.main()
