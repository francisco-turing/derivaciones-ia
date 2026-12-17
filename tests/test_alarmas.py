"""Pruebas de la capa de alarmas (R3, CA1).

CA1: ninguna derivación Urgente queda como Regular. Esta capa es la que lo
garantiza, sin depender de un modelo: si detecta una señal, el caso queda
Urgente y nada posterior puede bajarlo.
"""

import csv
import unittest
from pathlib import Path

from componente.alarmas import detectar_alarmas
from componente.privacidad import ocultar_datos_personales

DATOS = Path(__file__).resolve().parent.parent / "datos" / "06_derivaciones"


def _leer(nombre):
    with open(DATOS / nombre, encoding="utf-8") as f:
        return list(csv.DictReader(f))


class SobreLasEtiquetadas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        textos = {r["derivacion_id"]: r["texto"] for r in _leer("derivaciones.csv")}
        cls.etiquetas = _leer("etiquetas.csv")
        cls.alarmas = {
            e["derivacion_id"]: detectar_alarmas(ocultar_datos_personales(textos[e["derivacion_id"]]).texto)
            for e in cls.etiquetas
        }

    def test_las_8_urgentes_se_detectan(self):
        urgentes = [e["derivacion_id"] for e in self.etiquetas if e["urgencia"] == "Urgente"]
        self.assertEqual(len(urgentes), 8)
        for i in urgentes:
            self.assertTrue(self.alarmas[i].urgente, f"{i} es Urgente y no se detectó")

    def test_ninguna_no_urgente_se_marca_urgente(self):
        # Sobretriaje en las etiquetadas: debe ser cero.
        for e in self.etiquetas:
            if e["urgencia"] != "Urgente":
                self.assertFalse(self.alarmas[e["derivacion_id"]].urgente, e["derivacion_id"])

    def test_la_especialidad_de_la_alarma_coincide_con_la_etiqueta(self):
        for e in self.etiquetas:
            a = self.alarmas[e["derivacion_id"]]
            if a.urgente:
                self.assertEqual(a.principal.especialidad, e["especialidad"], e["derivacion_id"])

    def test_la_cita_es_literal_del_texto(self):
        textos = {r["derivacion_id"]: r["texto"] for r in _leer("derivaciones.csv")}
        for i, a in self.alarmas.items():
            if a.urgente:
                self.assertIn(a.principal.cita, textos[i])


class Negaciones(unittest.TestCase):
    """Un síntoma negado no cuenta como alarma (guía de urgencia)."""

    def test_sintomas_negados_no_son_alarma(self):
        for t in [
            "Sin dolor de pecho ni falta de aire; control de rutina por antecedente familiar.",
            "Control anual de hipertensión, sin dolor torácico ni palpitaciones.",
            "Estrés laboral leve; consulta por técnicas de manejo, sin ideas de hacerse daño.",
            "Dolor lumbar con irradiación a la pierna, sin pérdida de fuerza.",
            "Reflujo ocasional, sin vómitos ni baja de peso.",
            "Paciente niega ideas suicidas.",
            "No presenta deposiciones negras.",
        ]:
            a = detectar_alarmas(t)
            self.assertFalse(a.urgente, t)

    def test_acompanante_negado_anula_la_combinacion(self):
        # La guía pide «desmayo con palpitaciones»; aquí niega el desmayo.
        a = detectar_alarmas("Palpitaciones frecuentes desde hace cuatro semanas, sin desmayos.")
        self.assertFalse(a.urgente)
        self.assertIn("desmayo con palpitaciones", a.negadas)

    def test_la_negacion_no_se_extiende_a_la_frase_siguiente(self):
        a = detectar_alarmas("Sin fiebre. Vómitos con sangre desde anoche.")
        self.assertTrue(a.urgente)

    def test_la_negacion_termina_en_con(self):
        a = detectar_alarmas("Sin antecedentes, con dolor torácico opresivo y sudoración.")
        self.assertTrue(a.urgente)
        self.assertEqual(a.confianza, "alta")


class UrgentesRedactadasDeOtraForma(unittest.TestCase):
    """Urgentes sin la palabra típica o escritas con otras palabras."""

    def assertUrgente(self, texto, especialidad, confianza="alta"):
        a = detectar_alarmas(texto)
        self.assertTrue(a.urgente, texto)
        self.assertEqual(a.principal.especialidad, especialidad, texto)
        self.assertEqual(a.confianza, confianza, texto)

    def test_parafrasis(self):
        self.assertUrgente("Melena desde ayer con hemoglobina de 7.", "Gastroenterología")
        self.assertUrgente("Hematemesis abundante esta mañana.", "Gastroenterología")
        self.assertUrgente("Síncope en la calle precedido de taquicardia.", "Cardiología")
        self.assertUrgente("Ideación suicida, ya tiene un método pensado.", "Salud mental")
        self.assertUrgente("Debilidad en ambas piernas e incontinencia urinaria.", "Traumatología")
        self.assertUrgente("Caída con hueso expuesto en antebrazo.", "Traumatología")
        self.assertUrgente("Exantema generalizado febril con vesículas en mucosa oral.", "Dermatología")
        self.assertUrgente("Dolor precordial con disnea y náuseas.", "Cardiología")


class UrgentePorPrecaucion(unittest.TestCase):
    """Hay señal pero no se puede confirmar la combinación: Urgente, confianza media."""

    def test_senal_sin_acompanante_es_media(self):
        for t, nombre in [
            ("Dolor torácico opresivo desde la mañana.", "dolor de pecho opresivo con síntomas"),
            ("Desmayo súbito en el trabajo.", "desmayo con palpitaciones"),
            ("Refiere ideas de quitarse la vida.", "ideas de suicidio con plan"),
            ("Erupción extensa con fiebre alta.", "erupción extensa con fiebre y ampollas en mucosas"),
        ]:
            a = detectar_alarmas(t)
            self.assertTrue(a.urgente, t)
            self.assertEqual(a.confianza, "media", t)
            self.assertEqual(a.principal.nombre, nombre)
            self.assertFalse(a.principal.combinacion_completa)

    def test_alta_gana_sobre_media(self):
        a = detectar_alarmas("Desmayo súbito. Vómitos con sangre.")
        self.assertEqual(a.confianza, "alta")
        self.assertEqual(a.principal.nombre, "sangrado digestivo")


class NoSonAlarma(unittest.TestCase):
    def test_textos_sin_alarma(self):
        for t in [
            "",
            None,
            "   ",
            "Erupción leve en los brazos, sin otros síntomas.",
            "Ideas de cambiar de trabajo; estrés leve.",
            "Dolor de talón al caminar; evaluar plantillas.",
            "Fractura de muñeca antigua, consolidada.",
            "Control por palpitaciones frecuentes; electrocardiograma con extrasístoles.",
        ]:
            self.assertFalse(detectar_alarmas(t).urgente, repr(t))


if __name__ == "__main__":
    unittest.main()
