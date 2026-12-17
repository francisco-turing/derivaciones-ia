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

# ---------------------------------------------------------------------------
# Normalización: minúsculas y sin tildes, conservando el largo del texto para
# que las posiciones encontradas sirvan para citar el texto original.
# ---------------------------------------------------------------------------
_SIN_TILDES = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")


def _normalizar(texto: str) -> str:
    return texto.translate(_SIN_TILDES).lower()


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
        if _esta_negado(m.start(), alcances):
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
        _p(r"\b(?:dolor|opresion|puntada)\w* (?:de |en el )?(?:pecho|toraci\w+|precordial\w*)"
           r"|\bdolor precordial"),
        # Los síntomas acompañantes. «Opresivo» o «en reposo» describen el dolor,
        # no cuentan como síntoma: sin acompañante queda Urgente por precaución.
        _p(r"\bsudoracion|\bsudor\b|\bnauseas?|\bfalta de aire|\bdisnea"
           r"|\bahogo|\birradiad\w*|\bvomit\w*|\bmareo\w*|\bpalidez"),
    ),
    DefinicionSenal(
        "desmayo con palpitaciones",
        "Cardiología",
        _p(r"\bdesmay\w*|\bsincope\w*|\bperdida (?:de |del )?(?:la )?conciencia|\bse desvanec\w*"),
        _p(r"\bpalpitacion\w*|\btaquicardi\w*|\barritmi\w*|\bcorazon acelerado"),
    ),
    DefinicionSenal(
        "sangrado digestivo",
        "Gastroenterología",
        _p(r"\bvomit\w* (?:con|de) sangre|\bhematemesis|\bdeposiciones? (?:negras?|con sangre|sanguinolent\w*)"
           r"|\bheces (?:negras?|con sangre)|\bmelena\b|\bsangrado (?:digestivo|rectal)|\brectorragia"
           r"|\bsangre en (?:las )?(?:deposiciones?|heces|vomitos?)"),
    ),
    DefinicionSenal(
        "pérdida de fuerza con compromiso de esfínteres",
        "Traumatología",
        _p(r"\bperdida de (?:la )?fuerza|\bdebilidad (?:en|de) (?:las |ambas )?(?:piernas|extremidades)"
           r"|\bno puede (?:mover|caminar)"),
        _p(r"\b(?:controlar|control de|retener) (?:la |las )?(?:orina|deposiciones|esfinter\w*)"
           r"|\besfinter\w*|\bincontinencia|\bretencion (?:urinaria|de orina)"
           r"|\badormecimiento (?:en|de) (?:la )?(?:zona genital|entrepierna|silla de montar)"),
    ),
    DefinicionSenal(
        "fractura expuesta",
        "Traumatología",
        _p(r"\bfractura\w* expuesta\w*|\bhueso expuesto|\bexposicion osea"),
    ),
    DefinicionSenal(
        "ideas de suicidio con plan",
        "Salud mental",
        _p(r"\bideas? suicidas?|\bideas? de (?:quitarse la vida|suicid\w*|morir|hacerse dano|matarse|muerte)"
           r"|\bideacion suicida|\bquitarse la vida|\bintento suicida|\bsuicid\w*"),
        _p(r"\bplan\b|\bplanea\w*|\bplanific\w*|\bintento\b|\bmetodo\b|\bdespedid\w*"),
    ),
    DefinicionSenal(
        "erupción extensa con fiebre y ampollas en mucosas",
        "Dermatología",
        _p(r"\berupcion\w*|\bexantema\w*|\bronchas? extens\w*|\blesiones (?:extensas )?en la piel"),
        _p(r"\bampollas?\b|\bvesicul\w*|\bdesprendimiento de (?:la )?piel|\bmucosas?"),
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
