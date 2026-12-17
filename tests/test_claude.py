"""Pruebas del modo Claude con un cliente simulado (sin red ni costo).

CA2: lo que se envía al modelo no contiene datos personales.
CA4: si el servicio no responde, se devuelve la regla simple marcada como respaldo.
R6:  se informa el costo de cada llamada.
"""

import csv
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

from componente.cadena import MODO_CLAUDE, proponer
from componente.claude import (
    ClaudeNoDisponible,
    clasificar_con_claude,
    construir_solicitud,
    costo,
)
from componente.propuesta import METODO_ALARMA, METODO_CLAUDE, METODO_RESPALDO, REVISION_HUMANA

from tests.test_privacidad import DATOS_PERSONALES_ESPERADOS

DATOS = Path(__file__).resolve().parent.parent / "datos" / "06_derivaciones"


class ClienteSimulado:
    """Imita client.beta.messages.create y guarda lo que se le envió."""

    def __init__(self, respuesta=None, error=None, stop_reason="end_turn"):
        self.enviado = []
        self._respuesta = respuesta
        self._error = error
        self._stop = stop_reason
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.enviado.append(kwargs)
        if self._error:
            raise self._error
        texto = self._respuesta if isinstance(self._respuesta, str) else json.dumps(self._respuesta)
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=texto)],
            usage=SimpleNamespace(input_tokens=1000, output_tokens=100),
            stop_reason=self._stop,
            model=kwargs["model"],
        )


def respuesta(especialidad="Otra", urgencia="Regular", cita="", razon="control estable",
              confianza=0.9, duda=False):
    return dict(especialidad=especialidad, urgencia=urgencia, cita=cita, razon=razon,
                confianza=confianza, duda=duda)


class CA2LoEnviadoAlModelo(unittest.TestCase):
    def test_las_10_con_datos_personales_se_envian_limpias(self):
        with open(DATOS / "derivaciones.csv", encoding="utf-8") as f:
            textos = {r["derivacion_id"]: r for r in csv.DictReader(f)}
        for der_id, valores in DATOS_PERSONALES_ESPERADOS.items():
            cliente = ClienteSimulado(respuesta())
            proponer(textos[der_id]["texto"], textos[der_id]["edad_rango"], MODO_CLAUDE, cliente)
            self.assertEqual(len(cliente.enviado), 1, der_id)
            enviado = json.dumps(cliente.enviado[0], ensure_ascii=False)
            for v in valores:
                self.assertNotIn(v, enviado, f"{der_id}: dato personal enviado al modelo")

    def test_si_la_solicitud_trae_un_dato_personal_no_se_envia(self):
        cliente = ClienteSimulado(respuesta())
        with self.assertRaises(ClaudeNoDisponible):
            # Texto sin enmascarar pasado directo (no debería ocurrir en la cadena).
            clasificar_con_claude("Paciente Ana Ruiz, RUT 11.056.776-7, control.", cliente)
        self.assertEqual(cliente.enviado, [])

    def test_la_solicitud_usa_lista_cerrada(self):
        s = construir_solicitud("texto")
        esquema = s["output_config"]["format"]["schema"]
        self.assertIn("Cardiología", esquema["properties"]["especialidad"]["enum"])
        self.assertNotIn("Revisión humana", esquema["properties"]["urgencia"]["enum"])


class CA4Respaldo(unittest.TestCase):
    def test_si_el_servicio_falla_se_usa_la_regla_simple_marcada(self):
        for error in (TimeoutError("sin respuesta"), ConnectionError("sin red"), RuntimeError("500")):
            cliente = ClienteSimulado(error=error)
            p = proponer("Lunar que cambió de color en los últimos meses.", None, MODO_CLAUDE, cliente)
            self.assertEqual(p.metodo, METODO_RESPALDO)
            self.assertIn("respaldo", p.nota)
            self.assertTrue(p.explicacion.startswith("Respaldo"))

    def test_respuestas_inservibles_tambien_activan_el_respaldo(self):
        for cliente in (ClienteSimulado("esto no es JSON"),
                        ClienteSimulado(respuesta(especialidad="Neurología")),
                        ClienteSimulado(respuesta(), stop_reason="refusal")):
            p = proponer("Lunar que cambió de color.", None, MODO_CLAUDE, cliente)
            self.assertEqual(p.metodo, METODO_RESPALDO)

    def test_en_respaldo_la_alarma_sigue_mandando(self):
        p = proponer("Deposiciones negras y mareos; hemoglobina baja.", None, MODO_CLAUDE,
                     ClienteSimulado(error=TimeoutError()))
        # La regla simple sola lo dejaría Regular; la capa de alarmas lo marca Urgente.
        self.assertEqual(p.urgencia, "Urgente")
        self.assertEqual(p.metodo, METODO_ALARMA)
        self.assertIn("respaldo", p.nota)  # sigue marcado: Claude no respondió

    def test_en_respaldo_nada_queda_regular_por_defecto(self):
        p = proponer("Molestias varias desde hace un tiempo.", None, MODO_CLAUDE,
                     ClienteSimulado(error=TimeoutError()))
        self.assertEqual(p.urgencia, REVISION_HUMANA)


class CombinacionConLasReglas(unittest.TestCase):
    def test_claude_reconoce_una_urgencia_que_las_reglas_no_ven(self):
        # Ninguna alarma de las reglas cubre este texto; Claude sí lo marca Urgente.
        texto = "La hemoglobina bajó de 13 a 7 en una semana, con mareos al ponerse de pie."
        cliente = ClienteSimulado(respuesta("Gastroenterología", "Urgente",
                                            cita="La hemoglobina bajó de 13 a 7 en una semana",
                                            razon="posible sangrado oculto"))
        p = proponer(texto, None, MODO_CLAUDE, cliente)
        self.assertEqual((p.especialidad, p.urgencia, p.metodo),
                         ("Gastroenterología", "Urgente", METODO_CLAUDE))
        self.assertIn("«La hemoglobina bajó de 13 a 7 en una semana»", p.explicacion)

    def test_claude_no_puede_bajar_una_alarma(self):
        cliente = ClienteSimulado(respuesta("Gastroenterología", "Regular", cita="Vómitos con sangre"))
        p = proponer("Vómitos con sangre desde anoche.", None, MODO_CLAUDE, cliente)
        self.assertEqual(p.urgencia, "Urgente")

    def test_desacuerdo_con_reglas_claras_va_a_revision(self):
        cliente = ClienteSimulado(respuesta("Gastroenterología", "Preferente", cita="colon irritable"))
        p = proponer("Control de colon irritable estable, sin sangrado.", None, MODO_CLAUDE, cliente)
        self.assertEqual(p.urgencia, REVISION_HUMANA)
        self.assertIn("las reglas proponen Regular", p.motivo_revision)

    def test_sin_evidencia_de_reglas_decide_claude(self):
        cliente = ClienteSimulado(respuesta("Dermatología", "Preferente",
                                            cita="ha crecido y se ha oscurecido", razon="lunar que cambia"))
        p = proponer("Lunar en la espalda que ha crecido y se ha oscurecido en tres meses.",
                     None, MODO_CLAUDE, cliente)
        self.assertEqual((p.especialidad, p.urgencia), ("Dermatología", "Preferente"))

    def test_duda_del_modelo_va_a_revision(self):
        cliente = ClienteSimulado(respuesta("Salud mental", "Regular", cita="tristeza", duda=True))
        p = proponer("Tristeza desde la muerte de su madre hace un mes.", None, MODO_CLAUDE, cliente)
        self.assertEqual(p.urgencia, REVISION_HUMANA)


class CA3YCosto(unittest.TestCase):
    def test_cita_inventada_se_reemplaza_por_una_del_texto(self):
        texto = "Lunar en la espalda que ha crecido y se ha oscurecido."
        cliente = ClienteSimulado(respuesta("Dermatología", "Preferente", cita="melanoma avanzado"))
        p = clasificar_con_claude(texto, cliente)
        self.assertNotIn("melanoma", p.explicacion)
        self.assertIn("«Lunar en la espalda", p.explicacion)

    def test_explicacion_de_hasta_30_palabras(self):
        largo = " ".join(["palabra"] * 40)
        cliente = ClienteSimulado(respuesta("Otra", "Regular", cita=largo, razon=" ".join(["r"] * 20)))
        p = clasificar_con_claude(largo + ".", cliente)
        self.assertLessEqual(len(p.explicacion.split()), 30)
        self.assertTrue(p.explicacion.endswith("»."))

    def test_costo_por_llamada(self):
        self.assertAlmostEqual(costo("claude-opus-5-5", 1000, 100), 0.006)
        self.assertAlmostEqual(costo("claude-haiku-5-5", 1000, 100), 0.00015)
        p = proponer("Lunar que cambió de color.", None, MODO_CLAUDE,
                     ClienteSimulado(respuesta("Dermatología", "Preferente", cita="Lunar que cambió de color")))
        self.assertGreater(p.costo_usd, 0)


if __name__ == "__main__":
    unittest.main()
