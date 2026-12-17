"""Capa de alarmas: reconoce lo urgente de inmediato, sin depender de la IA (R3, CA1).

Se basa en `guia_urgencia.md`. La guía no define urgencia con palabras sueltas
sino con combinaciones («desmayo *con* palpitaciones», «ideas de suicidio
*con* plan»). Por eso cada señal tiene un síntoma principal y, cuando la guía
lo pide, un acompañante:

- Principal + acompañante presentes            -> Urgente, confianza alta.
- Principal presente, acompañante sin mencionar -> Urgente, confianza media
  (urgente por precaución: hay señal pero la regla no puede confirmar la
  combinación; la explicación cita qué la activó para que la gestora decida).
- Principal negado («sin dolor de pecho»), o acompañante negado
  («palpitaciones…, sin desmayos»)               -> no es alarma.

Un caso con alarma nunca va a revisión humana: queda Urgente y primero en la
fila. Ninguna etapa posterior puede bajarle la urgencia.

Este módulo recibe el texto ya enmascarado (ver privacidad.py).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from componente.propuesta import normalizar as _normalizar


# ---------------------------------------------------------------------------
# Negación (al estilo NegEx): una palabra de negación abre un «alcance» que
# llega hasta el próximo signo de puntuación o hasta una palabra que cambia de
# tema («con», «pero»…). Lo que cae dentro del alcance está negado.
#   «sin dolor de pecho ni falta de aire; control…»  -> ambos negados
#   «sin ideas de hacerse daño, con dificultad…»      -> solo las ideas
# ---------------------------------------------------------------------------
_NEGACION = re.compile(
    r"\b(?:sin|niega|no (?:presenta|refiere|tiene|hay|reporta|describe)|descarta|ausencia de)\b"
)
_FIN_ALCANCE = re.compile(r"[.;:,()]|\b(?:con|pero|aunque|que|salvo|excepto)\b")


def _alcances_negados(t: str) -> list[tuple[int, int]]:
    alcances = []
    for m in _NEGACION.finditer(t):
        fin = _FIN_ALCANCE.search(t, m.end())
        alcances.append((m.start(), fin.start() if fin else len(t)))
    return alcances


def _esta_negado(pos: int, alcances: list[tuple[int, int]]) -> bool:
    return any(ini <= pos < fin for ini, fin in alcances)


def _buscar(patron: re.Pattern, t: str, alcances) -> tuple[re.Match | None, bool]:
    """Devuelve (primera mención afirmada, hubo alguna mención negada)."""
    negada = False
    for m in patron.finditer(t):
        # Se revisa el inicio y el final de la mención: en «deposiciones de color
        # normal, sin sangre» lo negado es la última palabra.
        afirma = m.group(0).startswith("sin control")  # «sin control de esfínteres» es compromiso
        if not afirma and (_esta_negado(m.start(), alcances) or _esta_negado(m.end() - 1, alcances)):
            negada = True
        else:
            return m, negada
    return None, negada


# ---------------------------------------------------------------------------
# Señales de la guía. Los patrones se escriben sin tildes (texto normalizado).
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class DefinicionSenal:
    nombre: str
    especialidad: str
    principal: re.Pattern
    acompanante: re.Pattern | None = None  # None: la señal basta por sí sola


def _p(expr: str) -> re.Pattern:
    return re.compile(expr)


SENALES: tuple[DefinicionSenal, ...] = (
    DefinicionSenal(
        "dolor de pecho opresivo con síntomas",
        "Cardiología",
        # Dolor, presión o peso «en/sobre el (centro del) pecho», con hasta cuatro
        # palabras entre medio: «dolor opresivo en el centro del pecho».
        _p(r"\b(?:dolor|opresi\w*|presion|peso|apret\w*|apriet\w*|puntada|molestia)\b(?:\s+\w+){0,4}?\s+"
           r"(?:pecho|torax|toraci\w+|precordi\w*|retroesternal\w*)\b"
           r"|\bdolor precordial|\bprecordialgia|\bangina inestable|\bdolor retroesternal"
           r"|\bsindrome coronario agudo"),
        # Los síntomas acompañantes. «Opresivo» o «en reposo» describen el dolor,
        # no cuentan como síntoma: sin acompañante queda Urgente por precaución.
        _p(r"\bsudoracion|\bsudor\b|\bsudoros\w*|\bdiafore\w*|\bnauseas?|\bfalta de (?:aire|aliento)|\bdisnea"
           r"|\bahogo|\birradi\w*|\bbrazo izquierdo|\bmandibula|\bvomit\w*|\bmareo\w*|\bpalidez|\bhipotens\w*"),
    ),
    DefinicionSenal(
        "desmayo con palpitaciones",
        "Cardiología",
        _p(r"\bdesmay\w*|\bsincope\w*|\blipotimi\w*|\bdesvanec\w*|\binconscient\w*|\bse desplom\w*"
           r"|\b(?:perdida|pierde|perdio|perder) (?:de |del |el |la )?(?:conciencia|conocimiento)"),
        # Palpitaciones, también contadas con palabras comunes: «el corazón le
        # latía muy rápido», «golpeteo en el pecho», «corazón muy acelerado».
        _p(r"\bpalpitacion\w*|\btaquicardi\w*|\barritmi\w*|\bgolpete\w*|\bcorazon a mil\b"
           r"|\bfc (?:de )?1[3-9]\d|\bfrecuencia cardiaca (?:de )?1[3-9]\d"
           r"|\bcorazon\b(?:\s+\w+){0,4}?\s+(?:acelerad\w*|rapid\w*|fuerte|desordenad\w*|irregular\w*)"
           r"|\blatid\w*(?:\s+\w+){0,2}?\s+(?:rapid\w*|fuerte\w*|irregular\w*|desordenad\w*)"),
    ),
    DefinicionSenal(
        "sangrado digestivo",
        "Gastroenterología",
        # Deposiciones o heces negras, oscuras, como alquitrán o con sangre, con
        # hasta cuatro palabras entre medio («heces salen de color negro»).
        _p(r"\b(?:deposicion\w*|heces|evacuacion\w*)\b(?:\s+\w+){0,4}?\s+"
           r"(?:negr\w*|oscur\w*|alquitran|sangre|sanguinolent\w*)\b"
           r"|\bvomit\w*(?:\s+\w+){0,4}?\s+(?:sangre|borra de cafe)"
           r"|\bborra de cafe|\bhematemesis|\bmelena\b|\bsangrado (?:digestivo|rectal)|\brectorragia"
           r"|\bhemorragia digestiva|\bhd[ab]\b|\bhematoquecia|\bvomitos? hematicos?"
           r"|\b(?:caca|popo|deposicion|deposiciones) (?:negra|negras|con sangre)"
           r"|\bsangre en (?:las )?(?:deposiciones?|heces|vomitos?)"),
    ),
    DefinicionSenal(
        "pérdida de fuerza con compromiso de esfínteres",
        "Traumatología",
        _p(r"\bperdida de (?:la )?fuerza|\bdebilidad\b(?:\s+\w+){0,3}?\s+(?:piernas|extremidades)"
           r"|\bpiernas\b(?:\s+\w+){0,1}?\s+debil\w*|\bno (?:puede|logra) (?:mover|caminar)"
           r"|\bparesia (?:de |en )?(?:las |ambas )?(?:eeii|piernas|extremidades inferiores)"
           r"|\bparaparesia\w*|\bparaplejia\w*|\bcauda equina"),
        _p(r"\b(?:controlar|control de|retener) (?:la |las )?(?:orina|deposiciones|esfinter\w*)"
           r"|\bno (?:logra|puede) (?:orinar|retener|controlar)|\bse orina\b|\borina sin darse cuenta"
           r"|\besfinter\w*|\bincontinencia|\bretencion (?:urinaria|de orina)"
           r"|\badormecimiento (?:en|de) (?:la )?(?:zona genital|entrepierna|silla de montar)"
           r"|\b(?:anestesia|hipoestesia) en silla de montar|\bglobo vesical|\bcauda equina"
           r"|\bsin control de(?:l)? (?:la |los )?(?:esfinter\w*|orina|deposiciones)"),
    ),
    DefinicionSenal(
        "fractura expuesta",
        "Traumatología",
        # También dicho con palabras: «se ve el hueso a través de la piel»,
        # «herida por donde asoma el hueso», «fractura con herida abierta».
        _p(r"\bfractura\w* expuesta\w*|\bhueso expuesto|\bexposicion osea|\bfragmento oseo"
           r"|\bhueso\b(?:\s+\w+){0,3}?\s+(?:a traves de la piel|expuest\w*|visible|asoma\w*|sobresal\w*)"
           r"|\b(?:asoma|sobresale|sale|se ve|se observa|se aprecia)\w*(?:\s+\w+){0,2}?\s+hueso\b"
           r"|\bfractura\w*(?:\s+\w+){0,4}?\s+herida abierta"),
    ),
    DefinicionSenal(
        "ideas de suicidio con plan",
        "Salud mental",
        _p(r"\bideas? suicidas?|\bideas? de (?:quitarse la vida|suicid\w*|morir|hacerse dano|matarse|muerte)"
           r"|\bideacion suicida|\bquitarse la vida|\bintento suicida|\bsuicid\w*"
           r"|\bdeseos? de (?:morir|morirse|matarse|no vivir|desaparecer)|\bquiere (?:morir\w*|matarse)"
           r"|\bno quiere (?:seguir )?viviendo|\bno quiere (?:seguir )?vivir|\bacabar con su vida"
           r"|\bmatarse\b|\bpensamientos? de (?:muerte|morir)"),
        # El plan también se cuenta sin la palabra «plan»: ya decidió cómo y
        # cuándo, consiguió el medio, dejó cartas o se despidió.
        _p(r"\bplan\b|\bplanea\w*|\bplanific\w*|\bintento\b|\bmetodo\b|\bdespedid\w*|\bdespedirse"
           r"|\bdecidio\b|\bcomo y cuando|\bcomo hacerlo|\bcompro\b|\bconsiguio\b"
           r"|\b(?:junt|guard|acumul)\w* (?:\w+ )?(?:pastillas|remedios|medicamentos)"
           r"|\bcartas?\b|\bregal\w* sus"),
    ),
    DefinicionSenal(
        "erupción extensa con fiebre y ampollas en mucosas",
        "Dermatología",
        _p(r"\berupcion\w*|\bexantema\w*|\brash\b|\beritema generalizad\w*|\bronchas? extens\w*"
           r"|\blesiones (?:extensas )?en la piel|\bstevens|\bnecrolisis"
           r"|\b(?:manchas|lesiones|ronchas)\b(?:\s+\w+){0,2}?\s+(?:en todo el cuerpo|extens\w*|generalizad\w*)"
           r"|\bbrote\b(?:\s+\w+){0,3}?\s+(?:piel|cuerpo)"),
        # Mucosas: boca, labios, ojos (conjuntivas) o genitales.
        _p(r"\bampollas?\b|\bvesicul\w*|\bdesprendimiento de (?:la )?piel|\bmucosas?"
           r"|\blesiones (?:en|de) (?:la |los )?(?:boca|labios|conjuntivas?|ojos|genitales)"),
    ),
)

# La erupción solo es alarma si además hay fiebre o ampollas; «erupción» sola
# o «lesiones en la piel» solas son Regular/Preferente según la guía.
_FIEBRE = re.compile(r"\bfiebre\w*|\bfebril\b")


@dataclass
class SenalDetectada:
    nombre: str
    especialidad: str
    confianza: str  # "alta" | "media"
    cita: str  # fragmento literal del texto (enmascarado)
    combinacion_completa: bool


@dataclass
class ResultadoAlarmas:
    senales: list[SenalDetectada] = field(default_factory=list)
    negadas: list[str] = field(default_factory=list)  # señales mencionadas pero negadas

    @property
    def urgente(self) -> bool:
        return bool(self.senales)

    @property
    def principal(self) -> SenalDetectada | None:
        """La señal más fuerte (alta antes que media)."""
        if not self.senales:
            return None
        return sorted(self.senales, key=lambda s: s.confianza != "alta")[0]

    @property
    def confianza(self) -> str | None:
        return self.principal.confianza if self.principal else None


def _cita(texto: str, inicio: int, fin: int, max_palabras: int = 18) -> str:
    """Frase del texto original que contiene la mención, recortada a pocas palabras."""
    izq = max(texto.rfind(".", 0, inicio), texto.rfind(";", 0, inicio)) + 1
    der_candidatos = [p for p in (texto.find(".", fin), texto.find(";", fin)) if p != -1]
    der = min(der_candidatos) if der_candidatos else len(texto)
    frase = texto[izq:der].strip()
    palabras = frase.split()
    if len(palabras) <= max_palabras:
        return frase
    # Centrar la ventana en la mención.
    antes = len(texto[izq:inicio].split())
    ini = 0 if antes < max_palabras // 2 else max(0, min(antes - 2, len(palabras) - max_palabras))
    return " ".join(palabras[ini : ini + max_palabras])


def detectar_alarmas(texto: str | None) -> ResultadoAlarmas:
    """Busca las señales de alarma de la guía en un texto ya enmascarado."""
    resultado = ResultadoAlarmas()
    if not texto or not texto.strip():
        return resultado

    t = _normalizar(texto)
    alcances = _alcances_negados(t)

    for senal in SENALES:
        m, principal_negado = _buscar(senal.principal, t, alcances)
        if m is None:
            if principal_negado:
                resultado.negadas.append(senal.nombre)
            continue

        if senal.acompanante is None:
            confianza, completa = "alta", True
        else:
            a, acompanante_negado = _buscar(senal.acompanante, t, alcances)
            if senal.nombre.startswith("erupción"):
                f, fiebre_negada = _buscar(_FIEBRE, t, alcances)
                if a and f:
                    confianza, completa = "alta", True
                elif a or f:
                    confianza, completa = "media", False
                else:
                    # Erupción sin fiebre ni ampollas: no es alarma.
                    if acompanante_negado or fiebre_negada:
                        resultado.negadas.append(senal.nombre)
                    continue
            elif a:
                confianza, completa = "alta", True
            elif acompanante_negado:
                # La guía pide la combinación y el texto niega el acompañante
                # («palpitaciones…, sin desmayos»): no es alarma.
                resultado.negadas.append(senal.nombre)
                continue
            else:
                confianza, completa = "media", False

        resultado.senales.append(
            SenalDetectada(
                nombre=senal.nombre,
                especialidad=senal.especialidad,
                confianza=confianza,
                cita=_cita(texto, m.start(), m.end()),
                combinacion_completa=completa,
            )
        )
    return resultado
