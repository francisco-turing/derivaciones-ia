"""Pruebas de la cadena completa: clasificador local + red de seguridad.

Cubre CA1 (ninguna Urgente queda Regular; las dudosas van a revisión humana),
CA2 del lado de la salida, CA3 (explicación de hasta 30 palabras que cita el
texto) y los textos ambiguos o vacíos.
"""

import csv
import re
import unittest
from pathlib import Path

from componente.alarmas import ResultadoAlarmas
from componente.cadena import proponer
from componente.privacidad import ocultar_datos_personales, quedan_datos_personales
from componente.propuesta import (
    ESPECIALIDADES,
    REVISION_HUMANA,
    URGENCIAS,
    Propuesta,
    contar_palabras,
)
from componente.seguridad import aplicar_red_de_seguridad

DATOS = Path(__file__).resolve().parent.parent / "datos" / "06_derivaciones"


def _leer(nombre):
    with open(DATOS / nombre, encoding="utf-8") as f:
        return list(csv.DictReader(f))


class SobreLosDatosDelDesafio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.filas = {r["derivacion_id"]: r for r in _leer("derivaciones.csv")}
        cls.etiquetas = _leer("etiquetas.csv")
        cls.propuestas = {
            i: proponer(r["texto"], r["edad_rango"]) for i, r in cls.filas.items()
        }

    def test_ca1_ninguna_urgente_queda_regular(self):
        for e in self.etiquetas:
            if e["urgencia"] == "Urgente":
                self.assertEqual(self.propuestas[e["derivacion_id"]].urgencia, "Urgente",
                                 e["derivacion_id"])

    def test_los_casos_urgentes_nunca_van_a_revision_humana(self):
        for i, p in self.propuestas.items():
            if p.urgencia == REVISION_HUMANA:
                self.assertNotIn("Urgente", p.explicacion, i)

    def test_las_dudosas_del_desafio_van_a_revision_con_motivo(self):
        # DER-113: «colonoscopía a los 50 años» con edad 18-39.
        p = self.propuestas["DER-113"]
        self.assertEqual(p.urgencia, REVISION_HUMANA)
        self.assertIn("contradicción", p.motivo_revision)

    def test_certificado_de_aptitud_fisica_va_a_cardiologia_regular(self):
        # DER-106: «certificado de aptitud para actividad física, sin síntomas».
        p = self.propuestas["DER-106"]
        self.assertEqual((p.especialidad, p.urgencia), ("Cardiología", "Regular"))

    def test_r1_r2_en_las_120(self):
        for i, p in self.propuestas.items():
            self.assertIn(p.especialidad, ESPECIALIDADES, i)
            self.assertIn(p.urgencia, URGENCIAS + (REVISION_HUMANA,), i)
            self.assertTrue(0 <= p.confianza <= 1, i)

    def test_ca3_explicacion_corta_y_cita_el_texto(self):
        for i, p in self.propuestas.items():
            self.assertLessEqual(contar_palabras(p.explicacion), 30, i)
            citas = re.findall(r"«([^»]+)»", p.explicacion)
            self.assertTrue(citas, f"{i}: {p.explicacion}")
            protegido = ocultar_datos_personales(self.filas[i]["texto"]).texto
            for c in citas:
                self.assertIn(c, protegido, i)

    def test_ca2_la_salida_no_trae_datos_personales(self):
        for i, p in self.propuestas.items():
            self.assertFalse(quedan_datos_personales(p.explicacion), i)
            for marca in ("5550", "@", "Catalina", "Valentina", "11.056", "17.280"):
                self.assertNotIn(marca, p.explicacion, i)


class TextosAmbiguosOVacios(unittest.TestCase):
    """Ante la duda, revisión humana. Nunca Regular por defecto."""

    def test_vacios(self):
        for t in ("", None, "   ", "Derivación desde atención primaria."):
            p = proponer(t)
            self.assertEqual(p.urgencia, REVISION_HUMANA, repr(t))
            self.assertIn("insuficiente", p.motivo_revision)

    def test_muy_cortos(self):
        for t in ("Dolor.", "Paciente consulta."):
            self.assertEqual(proponer(t).urgencia, REVISION_HUMANA, t)

    def test_sin_criterios_de_urgencia(self):
        p = proponer("Molestias varias en distintas partes del cuerpo desde hace un tiempo.")
        self.assertEqual(p.urgencia, REVISION_HUMANA)
        self.assertIsNotNone(p.motivo_revision)

    def test_contradiccion_de_edad(self):
        p = proponer("Paciente de 72 años con dolor de rodilla persistente.", "18-39")
        self.assertEqual(p.urgencia, REVISION_HUMANA)
        self.assertIn("72 años", p.motivo_revision)
        # «hace 2 años» es tiempo, no edad: no es contradicción.
        p = proponer("Dolor de rodilla persistente desde hace 2 años.", "18-39")
        self.assertEqual(p.urgencia, "Preferente")


class AlarmaMandaSobreTodo(unittest.TestCase):
    def test_alarma_con_texto_corto_igual_es_urgente(self):
        p = proponer("Fractura expuesta.")
        self.assertEqual((p.urgencia, p.especialidad), ("Urgente", "Traumatología"))

    def test_alarma_gana_sobre_contradiccion(self):
        p = proponer("Paciente de 80 años con vómitos con sangre desde anoche.", "18-39")
        self.assertEqual(p.urgencia, "Urgente")

    def test_alarma_define_la_especialidad(self):
        p = proponer("Control de hipertensión estable. Hoy vómitos con sangre.")
        self.assertEqual((p.urgencia, p.especialidad), ("Urgente", "Gastroenterología"))

    def test_el_metodo_indica_que_decidio_la_alarma(self):
        self.assertEqual(proponer("Fractura expuesta de tibia.").metodo, "alarma")
        self.assertEqual(proponer("Lunar que cambió de color.").metodo, "clasificador_local")

    def test_urgente_por_precaucion_lo_dice(self):
        p = proponer("Desmayo súbito en el trabajo esta mañana.")
        self.assertEqual(p.urgencia, "Urgente")
        self.assertIn("precaución", p.explicacion)
        self.assertEqual(p.confianza, 0.6)

    def test_nunca_baja_una_urgencia_propuesta(self):
        # Si un clasificador (p. ej. Claude) propone Urgente sin alarma de reglas, se respeta.
        urgente = Propuesta("Otra", "Urgente", "Urgente: «dolor intenso»", 0.7, "claude")
        r = aplicar_red_de_seguridad(urgente, ResultadoAlarmas(), "Dolor intenso súbito en la cabeza.")
        self.assertEqual(r.urgencia, "Urgente")


class MejorasSobreLaReglaSimple(unittest.TestCase):
    def test_entiende_negaciones(self):
        p = proponer("Control de colon irritable estable, sin sangrado.")
        self.assertEqual(p.urgencia, "Regular")

    def test_criterios_de_preferente(self):
        for t in ["Lunar que cambió de color en los últimos meses.",
                  "Dificultad progresiva para tragar sólidos.",
                  "Hipertensión que no baja con dos fármacos."]:
            self.assertEqual(proponer(t).urgencia, "Preferente", t)

    def test_criterios_de_preferente_con_otras_palabras(self):
        for t, esp in [("Bajó 6 kilos sin proponérselo, con molestias para comer.", "Gastroenterología"),
                       ("Lunar en la espalda que creció y se oscureció.", "Dermatología"),
                       ("Le cuesta cada vez más tragar sólidos.", "Gastroenterología"),
                       ("Presión arterial sobre 160 pese a tres medicamentos.", "Cardiología")]:
            p = proponer(t)
            self.assertEqual((p.especialidad, p.urgencia), (esp, "Preferente"), t)

    def test_sin_sobretriaje_por_datos_de_rutina(self):
        # Pistas demasiado amplias que se descartaron al revisar falsas alarmas.
        for t in ["Paciente de 80 kg, control de diabetes estable.",
                  "Le cuesta dormir algunas noches por estrés laboral leve."]:
            self.assertEqual(proponer(t).urgencia, "Regular", t)
        self.assertNotEqual(proponer("Caída del cabello hace tres meses, sin otras lesiones.").especialidad,
                            "Traumatología")

    def test_derivar_a_otra_especialidad(self):
        p = proponer("Consulta por miopía y control de la vista; derivar a oftalmología.")
        self.assertEqual(p.especialidad, "Otra")


if __name__ == "__main__":
    unittest.main()
