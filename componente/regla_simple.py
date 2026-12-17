"""Regla simple de palabras clave (R5, R6, CA4).

Cumple dos papeles:
1. Punto de comparación en la evaluación: «¿cuánto mejora el componente
   frente a algo que cualquiera podría escribir en una tarde?».
2. Respaldo cuando el servicio de IA no responde (marcada como respaldo).

Es deliberadamente simple y honesta: las palabras salen de la guía de urgencia
y del vocabulario habitual de cada especialidad, sin ajustarlas a los 40 casos
etiquetados. No entiende negaciones («sin sangrado» cuenta como «sangrado») ni
sinónimos («deposiciones negras» no dice «sangre»). Esas son justamente las
trampas que el componente completo debe resolver.

Cuando se usa como respaldo, su resultado pasa igual por la capa de alarmas y
la red de seguridad del componente; aquí está solo la regla.
"""

from __future__ import annotations

import re

from componente.propuesta import (
    METODO_REGLA_SIMPLE,
    motivo_principal,
    Propuesta,
    normalizar,
    palabra_en,
)

# Palabras clave por especialidad (sin tildes, se buscan como comienzo de palabra).
PALABRAS_ESPECIALIDAD: dict[str, tuple[str, ...]] = {
    "Cardiología": ("pecho", "torac", "corazon", "cardi", "palpitacion", "hipertension",
                    "presion arterial", "soplo", "infarto", "desmayo", "arritmia"),
    "Traumatología": ("fractura", "hueso", "rodilla", "hombro", "tobillo", "esguince",
                      "lumbar", "columna", "codo", "talon", "menisco", "cadera", "muneca"),
    "Dermatología": ("piel", "lunar", "acne", "verruga", "psoriasis", "dermatitis",
                     "erupcion", "ampolla", "mancha", "picazon"),
    "Gastroenterología": ("abdomen", "abdominal", "estomago", "vomito", "deposicion",
                          "diarrea", "reflujo", "colon", "tragar", "higado", "colonoscopia"),
    "Salud mental": ("animo", "depresion", "ansiedad", "angustia", "estres", "suicid",
                     "quitarse la vida", "panico", "insomnio"),
}

# Palabras clave de urgencia, tomadas de la guía. Se revisan en orden:
# la primera categoría con alguna coincidencia gana.
PALABRAS_URGENCIA: dict[str, tuple[str, ...]] = {
    "Urgente": ("dolor de pecho", "dolor toracico", "desmayo", "sangre", "sangrado",
                "perdida de fuerza", "fractura expuesta", "suicid", "quitarse la vida",
                "ampolla"),
    "Preferente": ("persistente", "no mejora", "sin mejoria", "cambio", "cambia",
                   "baja de peso", "progresiv", "dificultad para tragar", "sin control",
                   "no baja", "limita"),
}

CONFIANZA = {2: 0.5, 1: 0.35, 0: 0.2}  # según cuántas palabras clave encontró (especialidad, urgencia)


def _patron(palabra: str) -> re.Pattern:
    return re.compile(r"\b" + re.escape(palabra))


_PATRONES_ESP = {e: [_patron(p) for p in ps] for e, ps in PALABRAS_ESPECIALIDAD.items()}
_PATRONES_URG = {u: [_patron(p) for p in ps] for u, ps in PALABRAS_URGENCIA.items()}


def _primera(patrones, t):
    encontrados = [m for p in patrones if (m := p.search(t))]
    return min(encontrados, key=lambda m: m.start()) if encontrados else None


def regla_simple(texto: str | None) -> Propuesta:
    texto = texto or ""
    t = normalizar(texto)

    # Especialidad: la que suma más palabras clave; empate, la que aparece primero.
    mejor, mejor_n, mejor_m = "Otra", 0, None
    for esp, patrones in _PATRONES_ESP.items():
        coincidencias = [m for p in patrones for m in p.finditer(t)]
        if len(coincidencias) > mejor_n or (
            coincidencias and len(coincidencias) == mejor_n
            and min(m.start() for m in coincidencias) < mejor_m.start()
        ):
            mejor, mejor_n = esp, len(coincidencias)
            mejor_m = min(coincidencias, key=lambda m: m.start())

    urgencia, m_urg = "Regular", None
    for urg, patrones in _PATRONES_URG.items():
        m_urg = _primera(patrones, t)
        if m_urg:
            urgencia = urg
            break

    if not texto.strip():
        explicacion = "Regla simple: texto vacío, sin datos para clasificar."
    elif not mejor_m and not m_urg:
        # CA3: aunque no haya palabras clave, la explicación cita el texto.
        explicacion = f"Regla simple: sin palabras clave en «{motivo_principal(texto)}»; queda Otra y Regular."
    else:
        partes = []
        if mejor_m:
            partes.append(f"«{palabra_en(texto, mejor_m.start(), mejor_m.end())}» sugiere {mejor}")
        else:
            partes.append("sin palabra clave de especialidad")
        if m_urg:
            partes.append(f"«{texto[m_urg.start():m_urg.end()]}» indica {urgencia}")
        else:
            partes.append("sin palabra clave de urgencia, queda Regular")
        explicacion = "Regla simple: " + "; ".join(partes) + "."

    return Propuesta(
        especialidad=mejor,
        urgencia=urgencia,
        explicacion=explicacion,
        confianza=CONFIANZA[bool(mejor_m) + bool(m_urg)],
        metodo=METODO_REGLA_SIMPLE,
    )
