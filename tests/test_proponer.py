"""El comando proponer.py muestra la propuesta y nunca imprime datos personales."""

import contextlib
import io
import unittest

import proponer


class Comando(unittest.TestCase):
    def correr(self, *args):
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            codigo = proponer.main(list(args))
        return codigo, salida.getvalue()

    def test_texto_libre_sin_datos_personales_en_pantalla(self):
        codigo, out = self.correr("Paciente Juan Pérez, +56 9 1234 5678. Vómitos con sangre desde anoche.")
        self.assertEqual(codigo, 0)
        self.assertIn("Urgente", out)
        self.assertNotIn("Juan", out)
        self.assertNotIn("1234", out)
        self.assertIn("Datos personales ocultados", out)

    def test_por_id(self):
        codigo, out = self.correr("--id", "DER-113")
        self.assertEqual(codigo, 0)
        self.assertIn("Revisión humana", out)
        self.assertIn("contradicción", out)

    def test_por_id_no_muestra_datos_personales_del_texto_original(self):
        codigo, out = self.correr("--id", "DER-014")  # trae nombre y teléfono
        self.assertEqual(codigo, 0)
        self.assertNotIn("Catalina", out)
        self.assertNotIn("1506", out)
        self.assertIn("[NOMBRE]", out)
        self.assertIn("[TELEFONO]", out)

    def test_id_inexistente(self):
        self.assertEqual(self.correr("--id", "DER-999")[0], 1)


if __name__ == "__main__":
    unittest.main()
