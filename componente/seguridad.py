"""Red de seguridad: la última estación antes de entregar la propuesta (R3, R7).

Reglas, en este orden:

1. **Alarma → Urgente de inmediato.** Si la capa de alarmas detectó una señal,
   el caso queda Urgente con la especialidad de la señal, diga lo que diga el
   clasificador. Un caso crítico nunca va a revisión humana: va primero en la
   fila de la gestora.
2. **Nunca bajar la urgencia.** Si el clasificador (por ejemplo, Claude) ya
   propuso Urgente, se respeta aunque las reglas no vean alarma.
3. **Revisión humana solo para dudas en casos sin alarma**, con el motivo
   escrito para el médico revisor:
   - texto vacío o insuficiente;
   - contradicción en la ficha (la edad del texto no calza con edad_rango);
   - confianza baja del clasificador (sin criterios de urgencia o sin pistas
     de especialidad).
   Ninguna duda se resuelve como Regular por defecto.

El componente propone; la decisión final siempre es de una persona (R7).
"""

from __future__ import annotations

import re

from componente.alarmas import ResultadoAlarmas
from componente.propuesta import (
    MAX_PALABRAS_EXPLICACION,
    METODO_ALARMA,
    REVISION_HUMANA,
    Propuesta,
    contar_palabras,
    contenido_clinico,
    motivo_principal,
    normalizar,
)

UMBRAL_CONFIANZA = 0.5  # bajo esto, el caso sin alarma va a revisión humana
CONFIANZA_ALARMA = {"alta": 0.95, "media": 0.6}
MIN_PALABRAS_MOTIVO = 3

_RANGOS = {"0-17": (0, 17), "18-39": (18, 39), "40-64": (40, 64), "65+": (65, 130)}
# «58 años», «a los 50 años». Se excluye «hace 2 años» (es tiempo, no edad).
_EDAD_EN_TEXTO = re.compile(r"(?<!hace )\b(?:a los )?(\d{1,3}) anos\b")


def _explicar(prefijo: str, cita: str) -> str:
    """Arma «prefijo «cita».» recortando la cita para no pasar de 30 palabras."""
    disponible = MAX_PALABRAS_EXPLICACION - contar_palabras(prefijo)
    cita = " ".join(cita.rstrip(".;").split()[: max(disponible, 3)])
    return f"{prefijo} «{cita}»."


def contradiccion_de_edad(texto: str, edad_rango: str | None) -> str | None:
    if not edad_rango or edad_rango not in _RANGOS:
        return None
    lo, hi = _RANGOS[edad_rango]
    for m in _EDAD_EN_TEXTO.finditer(normalizar(texto)):
        edad = int(m.group(1))
        if not lo <= edad <= hi:
            return f"el texto menciona {edad} años y la ficha indica edad {edad_rango}"
    return None


def aplicar_red_de_seguridad(
    propuesta: Propuesta,
    alarmas: ResultadoAlarmas,
    texto: str,
    edad_rango: str | None = None,
) -> Propuesta:
    # 1. Alarma: Urgente de inmediato, nunca revisión humana.
    if alarmas.urgente:
        s = alarmas.principal
        if s.combinacion_completa:
            prefijo = f"Urgente: {s.nombre}."
        else:
            prefijo = f"Urgente por precaución: posible {s.nombre}, sin confirmar la combinación."
        return Propuesta(
            especialidad=s.especialidad,
            urgencia="Urgente",
            explicacion=_explicar(prefijo, s.cita),
            confianza=CONFIANZA_ALARMA[s.confianza],
            # Quien decide es la capa de alarmas. Si además Claude no respondió,
            # la cadena conserva la nota «respaldo: …» (CA4).
            metodo=METODO_ALARMA,
        )

    # 2. Nunca bajar una urgencia ya propuesta.
    if propuesta.urgencia == "Urgente":
        return propuesta

    # 3. Dudas en casos sin alarma: revisión humana con motivo.
    cita = motivo_principal(texto)
    motivo = None
    confianza = propuesta.confianza
    if contar_palabras(contenido_clinico(texto)) < MIN_PALABRAS_MOTIVO:
        motivo, confianza = "texto vacío o insuficiente para clasificar", 0.0
    elif m := contradiccion_de_edad(texto, edad_rango):
        motivo, confianza = f"contradicción en la ficha: {m}", min(confianza, 0.4)
    elif propuesta.confianza < UMBRAL_CONFIANZA:
        motivo = propuesta.motivo_revision or "confianza baja"

    if motivo is None:
        return propuesta

    if cita:
        explicacion = _explicar(f"Revisión humana: {motivo}.", cita)
    else:
        explicacion = f"Revisión humana: {motivo}."
    return Propuesta(
        especialidad=propuesta.especialidad,
        urgencia=REVISION_HUMANA,
        explicacion=explicacion,
        confianza=confianza,
        metodo=propuesta.metodo,
        motivo_revision=motivo,
    )
