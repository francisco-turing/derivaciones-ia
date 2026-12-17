"""Pruebas de privacidad (R4, CA2).

CA2: dadas las 10 derivaciones con teléfono, correo, RUT o nombre inventados,
cuando se procesan, ninguno de esos datos aparece en la salida ni en lo
enviado al modelo. Aquí se prueba la primera estación (el enmascarado);
la prueba de punta a punta sobre la salida y el envío al modelo se agrega
cuando existan esas etapas.

Correr con:  python3 -m unittest discover -s tests -v
"""

import csv
import unittest
from pathlib import Path

from componente.privacidad import ocultar_datos_personales, quedan_datos_personales

DATOS = Path(__file__).resolve().parent.parent / "datos" / "06_derivaciones"

# Los 10 casos con datos personales inventados (100 % ficticios, ver LEEME.txt)
# y el valor exacto que no debe sobrevivir.
DATOS_PERSONALES_ESPERADOS = {
    "DER-014": ["Catalina Muñoz Ortiz", "+56 9 5550 1506"],
    "DER-015": ["11.056.776-7"],
    "DER-018": ["17.280.963-7"],
    "DER-036": ["isidora.93@correo-ficticio.cl"],
    "DER-042": ["Valentina Soto Rivas", "+56 9 5550 2478"],
    "DER-096": ["tomas.92@correo-ficticio.cl"],
    "DER-100": ["+56 9 5550 3612"],
    "DER-103": ["+56 9 5550 1847"],
    "DER-114": ["+56 9 5550 3295"],
    "DER-119": ["benjamin.65@correo-ficticio.cl"],
}


def _derivaciones():
    with open(DATOS / "derivaciones.csv", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class CA2SobreLosDatosDelDesafio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.filas = _derivaciones()
        cls.protegidas = {
            r["derivacion_id"]: ocultar_datos_personales(r["texto"]) for r in cls.filas
        }

    def test_hay_120_derivaciones(self):
        self.assertEqual(len(self.filas), 120)

    def test_los_valores_conocidos_existen_en_el_original(self):
        # Asegura que la prueba siguiente no pase por un error de transcripción.
        originales = {r["derivacion_id"]: r["texto"] for r in self.filas}
        for der_id, valores in DATOS_PERSONALES_ESPERADOS.items():
            for v in valores:
                self.assertIn(v, originales[der_id], f"{der_id}: {v}")

    def test_ningun_dato_personal_sobrevive(self):
        for der_id, valores in DATOS_PERSONALES_ESPERADOS.items():
            texto = self.protegidas[der_id].texto
            for v in valores:
                self.assertNotIn(v, texto, f"{der_id} todavía contiene un dato personal")
                # También fragmentos: ni los dígitos del teléfono ni el usuario del correo.
                self.assertNotIn(v.split("@")[0], texto)
                self.assertNotIn(v.replace(" ", "")[-8:], texto.replace(" ", ""))

    def test_control_de_salida_no_encuentra_nada_en_las_120(self):
        for der_id, p in self.protegidas.items():
            self.assertFalse(quedan_datos_personales(p.texto), der_id)

    def test_solo_se_marcan_las_10_esperadas(self):
        # Sin falsos positivos: ninguna cifra clínica se confunde con un dato personal.
        marcadas = {i for i, p in self.protegidas.items() if p.tenia_datos_personales}
        self.assertEqual(marcadas, set(DATOS_PERSONALES_ESPERADOS))

    def test_el_contenido_clinico_se_conserva(self):
        p = self.protegidas["DER-015"].texto
        self.assertIn("Fractura expuesta de tibia", p)
        self.assertIn("[RUT]", p)
        p = self.protegidas["DER-014"].texto
        self.assertIn("Paciente [NOMBRE]", p)
        self.assertIn("[TELEFONO]", p)


class CasosBorde(unittest.TestCase):
    def assertOculta(self, texto, valor, marca):
        r = ocultar_datos_personales(texto).texto
        self.assertNotIn(valor, r)
        self.assertIn(marca, r)
        self.assertFalse(quedan_datos_personales(r))

    def test_texto_vacio_o_nulo(self):
        self.assertEqual(ocultar_datos_personales("").texto, "")
        self.assertEqual(ocultar_datos_personales(None).texto, "")

    def test_rut_variantes(self):
        for rut in ("11.056.776-7", "11056776-7", "9.876.543-K", "9876543-k"):
            self.assertOculta(f"RUT {rut}.", rut, "[RUT]")

    def test_telefono_variantes(self):
        for tel in ("+56 9 5550 1506", "+56955501506", "56 9 5550-1506",
                    "9 5550 1506", "955501506", "+56 2 2345 6789", "+56 41 234 5678"):
            self.assertOculta(f"Llamar al {tel} en la tarde.", tel, "[TELEFONO]")

    def test_correo_variantes(self):
        for c in ("Ana.Perez@correo-ficticio.cl", "x_y+1@sub.dominio.com"):
            self.assertOculta(f"Escribir a {c}.", c, "[CORREO]")

    def test_nombres_con_distintos_anuncios(self):
        for t, n in [("Paciente José Ñúñez, 40 años.", "José Ñúñez"),
                     ("Sra. María de la Fuente consulta.", "María de la Fuente"),
                     ("Nombre: Pedro Pablo Rojas-Vidal.", "Pedro Pablo Rojas-Vidal"),
                     ("Derivado por Dra. Ana Gómez.", "Ana Gómez")]:
            self.assertOculta(t, n, "[NOMBRE]")

    def test_no_toca_cifras_ni_texto_clinico(self):
        textos = [
            "Hipertensión que no baja con dos fármacos, con cifras de 170/100.",
            "Baja de peso de 4 kg en dos meses.",
            "Dolor torácico desde hace 2 horas.",
            "Solicita colonoscopía de tamizaje a los 50 años.",
            "Paciente con dolor torácico opresivo en reposo.",
            "Paciente en control en el centro de salud familiar.",
            "Hemoglobina de 8,5 g/dL y plaquetas 250000.",
        ]
        for t in textos:
            p = ocultar_datos_personales(t)
            self.assertEqual(p.texto, t, t)
            self.assertFalse(p.tenia_datos_personales, t)

    def test_no_devuelve_los_valores_ocultados(self):
        p = ocultar_datos_personales("Paciente Ana Ruiz, RUT 11.056.776-7, +56 9 5550 1506.")
        self.assertEqual(p.ocultados, {"rut": 1, "telefono": 1, "nombre": 1})
        self.assertNotIn("Ana", repr(p.ocultados))


if __name__ == "__main__":
    unittest.main()
