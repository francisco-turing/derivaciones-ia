"""Clasificador local: propone especialidad y urgencia sin servicios externos (R1, R2).

Es el modo por defecto del componente: gratis y reproducible. Mejora la regla
simple en tres cosas:

1. **Entiende negaciones para la urgencia.** «Colon irritable estable, sin
   sangrado» ya no es Urgente. (Para la *especialidad* sí cuenta lo negado:
   «sin dolor de pecho» igual habla de un tema cardiológico.)
2. **Usa los criterios de Preferente de la guía**, como frases y no palabras
   sueltas: «no mejora», «cambió de color», «baja de peso», «progresiva»,
   «no responde al tratamiento», «no baja con dos fármacos»…
3. **Reconoce «derivar a otra especialidad»** (inmunología, oftalmología,
   endocrinología…) como señal fuerte de «Otra».

No decide lo urgente: eso lo hace la capa de alarmas, que manda sobre este
clasificador. Tampoco decide la revisión humana: devuelve una confianza y un
motivo, y la red de seguridad (seguridad.py) decide con eso.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from componente.alarmas import _alcances_negados, _esta_negado
from componente.propuesta import (
    _ADMINISTRATIVA,
    METODO_LOCAL,
    Propuesta,
    frases,
    motivo_principal,
    normalizar,
)

# ---------------------------------------------------------------------------
# Especialidad
# ---------------------------------------------------------------------------
_ESPECIALIDAD: dict[str, str] = {
    "Cardiología": r"pecho|torac\w*|corazon|cardi\w*|palpitacion\w*|hipertension|presion arterial"
                   r"|soplo|infarto|desmay\w*|sincope|arritmi\w*|extrasistol\w*|electrocardiograma"
                   r"|ecocardiograma|aptitud\w*|actividad fisica|hta|precordi\w*|angina|taquicardi\w*"
                   r"|lipotimi\w*|coronari\w*",
    "Traumatología": r"fractura\w*|hueso\w*|rodilla\w*|hombro\w*|tobillo\w*|esguince\w*|lumbar"
                     r"|columna|codo\w*|talon\w*|menisco\w*|cadera\w*|muneca\w*|kinesiologia|tibia"
                     r"|plantillas?|ciatic\w*|lumbago|antebrazo|lumbalgia|omalgia|gonalgia|cervicalgia"
                     r"|femur|pie plano|eeii|paraparesia\w*|cauda equina|silla de montar",
    "Dermatología": r"piel|lunar\w*|acne|verrugas?|psoriasis|dermatitis|erupcion\w*|ampollas?|nevus|nevos?"
                    r"|rash|exantema\w*|seborreic\w*|eritema\w*"
                    r"|manchas?|picazon|eczema|urticaria",
    "Gastroenterología": r"abdom\w*|estomago|vomit\w*|deposicion\w*|diarrea\w*|reflujo|colon\w*"
                         r"|tragar|higado|colonoscopia|digestiv\w*|acidez|estrenimiento|heces|comer"
                         r"|apetito|hemorroid\w*|ulcera\w*|gastric\w*|disfagia|epigastr\w*|hd[ab]"
                         r"|hemorragia digestiva|caca|melena|omeprazol",
    "Salud mental": r"animo|depresi\w*|ansiedad|angustia|estres|suicid\w*|quitarse la vida|panico"
                    r"|insomnio|hacerse dano|temor\w*|psicolog\w*|tristeza|duelo|deseos? de morir|matarse",
    # Temas que la red atiende en otras especialidades (van como «Otra»).
    "Otra": r"rinitis|alergi\w* estacional|miopia|vista|oido|audicion|bocio|tiroid\w*|colesterol"
            r"|diabetes|renal|orina frecuente|prostata|urolog\w*",
}
_PATRONES_ESP = {e: re.compile(rf"\b(?:{p})\b") for e, p in _ESPECIALIDAD.items()}

# «Derivar a inmunología / oftalmología…»: el propio médico dice el destino.
_DERIVAR_A = re.compile(r"\bderiv\w* a (?:la |el )?(\w+)")
_DESTINO_PROPIO = {
    "cardiologia": "Cardiología", "traumatologia": "Traumatología", "ortopedia": "Traumatología",
    "dermatologia": "Dermatología", "gastroenterologia": "Gastroenterología",
    "psiquiatria": "Salud mental", "psicologia": "Salud mental", "salud": "Salud mental",
}
PESO_DERIVAR_A = 3


def _especialidad(t: str) -> tuple[str, int, re.Match | None]:
    """Devuelve (especialidad, puntaje, primera mención que la sustenta)."""
    puntajes: dict[str, int] = {}
    primeras: dict[str, re.Match] = {}
    for esp, patron in _PATRONES_ESP.items():
        ms = list(patron.finditer(t))
        if ms:
            puntajes[esp] = len(ms)
            primeras[esp] = ms[0]
    for m in _DERIVAR_A.finditer(t):
        destino = m.group(1)
        if destino in ("atencion", "especialista"):
            continue
        esp = _DESTINO_PROPIO.get(destino, "Otra")
        puntajes[esp] = puntajes.get(esp, 0) + PESO_DERIVAR_A
        primeras.setdefault(esp, m)
    if not puntajes:
        return "Otra", 0, None
    # Mayor puntaje; empate, la que aparece primero en el texto.
    esp = max(puntajes, key=lambda e: (puntajes[e], -primeras[e].start()))
    return esp, puntajes[esp], primeras[esp]


# ---------------------------------------------------------------------------
# Urgencia (casos sin alarma: Preferente o Regular)
# ---------------------------------------------------------------------------
# Criterios de Preferente que contienen su propia negación («no mejora»):
# no se les aplica la detección de negaciones.
_PREFERENTE_FRASES = re.compile(
    r"\b(?:no mejora\w*|sin mejoria|no responde\w*|no baja\w*|sin control|mal controlad\w*"
    r"|no cede|pese a|a pesar de|sin proponerselo|sin hacer dieta|sin buscarlo"
    r"|ya no puede|no puede (?:trabajar|dormir|subir)|casi no duerme|dejo de (?:ir|trabajar|salir)"
    r"|no controlad\w*|sin respuesta|ya no sale)\b"
)
# Criterios de Preferente afirmados: cuentan solo si no están negados.
_PREFERENTE = re.compile(
    r"\b(?:persistente\w*|progresiv\w*|baja de peso|perdida de peso|cambi\w* de (?:color|forma|tamano)"
    r"|bordes|crecio|creciendo|crecimiento|limita\w*|bloqueo|dificultad para (?:trabajar|caminar|tragar)"
    r"|cada semana|frecuentes|nuevo|nueva|lesion de menisco|irradiacion|\d{3}/\d{2,3}"
    r"|cada vez mas|crecid\w*|oscurecid\w*|(?:baj|perdi)\w* \d+ (?:kilos|kg)|involuntari\w*"
    r"|aumento de tamano|atipic\w*|extendiendose|se extiende\w*|varias veces (?:por|a la) semana"
    r"|presion\w*(?: arterial)? (?:sobre|de|en) 1[4-9]\d)\b"
)
_REGULAR = re.compile(
    r"\b(?:control\w*|estable\w*|tamizaje|certificado|leve\w*|ocasional\w*|rutina|sin sintomas"
    r"|mejora|bien controlad\w*|sin cambios|quiere evaluar|evaluar plantillas"
    r"|evaluacion de)\b"
)


@dataclass
class Evidencia:
    nivel: str | None  # "Preferente" | "Regular" | None
    confianza: float
    cita: str
    motivo_duda: str | None = None


def _frases_clinicas(texto: str) -> list[str]:
    """Frases que describen el caso. Las administrativas («asiste a sus controles»,
    «Paciente en control en el centro…») no aportan pistas de urgencia."""
    return [f for f in frases(texto) if not _ADMINISTRATIVA.search(normalizar(f))]


def _citar(frase: str, max_palabras: int = 16) -> str:
    return " ".join(frase.rstrip(".;").split()[:max_palabras])


def _urgencia(texto: str) -> Evidencia:
    pref, reg, con_negaciones = [], [], []
    for f in _frases_clinicas(texto):
        t = normalizar(f)
        alcances = _alcances_negados(t)
        if _PREFERENTE_FRASES.search(t) or any(
            not _esta_negado(m.start(), alcances) for m in _PREFERENTE.finditer(t)
        ):
            pref.append(f)
        if _REGULAR.search(t):
            reg.append(f)
        if alcances:
            con_negaciones.append(f)

    if pref and not reg:
        return Evidencia("Preferente", 0.8, _citar(pref[0]))
    if pref and reg:
        # Señales mixtas («soplo nuevo… sin síntomas»): gana la más urgente,
        # con confianza menor. Nunca se resuelve hacia abajo.
        return Evidencia("Preferente", 0.6, _citar(pref[0]))
    if reg:
        return Evidencia("Regular", 0.8, _citar(reg[0]))
    if con_negaciones:
        # Guía: «consulta sin síntomas de alarma» es Regular. El texto solo
        # menciona síntomas para negarlos («verrugas, sin dolor ni sangrado»).
        return Evidencia("Regular", 0.6, _citar(con_negaciones[0]))
    return Evidencia(None, 0.3, motivo_principal(texto),
                     motivo_duda="el texto no trae criterios de urgencia de la guía")


# ---------------------------------------------------------------------------
# Clasificador
# ---------------------------------------------------------------------------
def clasificar_local(texto: str) -> Propuesta:
    """Propone especialidad y urgencia (Preferente/Regular) para un texto ya enmascarado.

    Si no puede decidir la urgencia, devuelve confianza baja y `motivo_revision`;
    la red de seguridad lo convierte en revisión humana.
    """
    texto = texto or ""
    t = normalizar(texto)
    esp, puntaje, _ = _especialidad(t)
    ev = _urgencia(texto)

    confianza = ev.confianza
    motivo = ev.motivo_duda
    if puntaje == 0:
        confianza = min(confianza, 0.4)
        motivo = motivo or "el texto no trae pistas de especialidad"

    urgencia = ev.nivel or "Regular"  # provisoria: la red de seguridad decide si va a revisión
    if ev.nivel:
        explicacion = f"{urgencia} para {esp}: «{ev.cita}»."
    else:
        explicacion = f"Sin criterios de urgencia claros en «{ev.cita}»."

    return Propuesta(
        especialidad=esp,
        urgencia=urgencia,
        explicacion=explicacion,
        confianza=confianza,
        metodo=METODO_LOCAL,
        motivo_revision=motivo,
    )
