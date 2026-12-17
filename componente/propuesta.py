"""Formato común de la propuesta por derivación (R1, R2) y utilidades de texto.

Todos los métodos (regla simple, clasificador local, Claude) devuelven una
`Propuesta`, así la evaluación y la salida los tratan igual.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

ESPECIALIDADES = (
    "Cardiología",
    "Traumatología",
    "Dermatología",
    "Gastroenterología",
    "Salud mental",
    "Otra",
)
URGENCIAS = ("Urgente", "Preferente", "Regular")
REVISION_HUMANA = "Revisión humana"  # resultado seguro (R3); solo para casos sin alarma

MAX_PALABRAS_EXPLICACION = 30  # R1, CA3

# Métodos posibles, para saber de dónde salió cada propuesta.
METODO_REGLA_SIMPLE = "regla_simple"
METODO_LOCAL = "clasificador_local"
METODO_CLAUDE = "claude"
METODO_RESPALDO = "respaldo_regla_simple"  # Claude no respondió (R6, CA4)
METODO_ALARMA = "alarma"  # decidió la capa de alarmas (reglas de la guía), no el clasificador


@dataclass
class Propuesta:
    especialidad: str  # una de ESPECIALIDADES
    urgencia: str  # una de URGENCIAS o REVISION_HUMANA
    explicacion: str  # hasta 30 palabras, cita un dato del texto
    confianza: float  # entre 0 y 1
    metodo: str
    motivo_revision: str | None = None  # por qué se pide revisión humana
    costo_usd: float = 0.0  # costo de la llamada al modelo externo, si la hubo (R6)
    nota: str | None = None  # p. ej., por qué se usó el respaldo

    def __post_init__(self):
        if self.especialidad not in ESPECIALIDADES:
            raise ValueError(f"Especialidad fuera de la lista cerrada: {self.especialidad!r}")
        if self.urgencia not in URGENCIAS + (REVISION_HUMANA,):
            raise ValueError(f"Urgencia no válida: {self.urgencia!r}")
        if not 0.0 <= self.confianza <= 1.0:
            raise ValueError(f"Confianza fuera de rango: {self.confianza}")
        self.explicacion = recortar_palabras(self.explicacion)


# ---------------------------------------------------------------------------
# Utilidades de texto compartidas
# ---------------------------------------------------------------------------
_SIN_TILDES = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")


def normalizar(texto: str) -> str:
    """Minúsculas y sin tildes, conservando el largo (las posiciones sirven para citar el original)."""
    return texto.translate(_SIN_TILDES).lower()


def contar_palabras(texto: str) -> int:
    return len(texto.split())


def recortar_palabras(texto: str, maximo: int = MAX_PALABRAS_EXPLICACION) -> str:
    palabras = texto.split()
    if len(palabras) <= maximo:
        return texto.strip()
    return " ".join(palabras[:maximo]).rstrip(",;:") + "…"


# Frases administrativas típicas de una derivación de atención primaria, que no
# describen el motivo clínico. Se usan solo para elegir qué frase citar cuando
# no hay otra evidencia (CA3). Si un texto nuevo no las usa, no pasa nada: se
# cita la primera frase.
_ADMINISTRATIVA = re.compile(
    r"derivacion (?:desde|emitida)|indicaciones generales|medicamentos habituales"
    r"|\bvive con\b|se adjuntan|alergias|en control en el centro|red de apoyo"
    r"|peso y talla|prefiere ser contactad|acepta la derivacion"
    r"|se solicita evaluacion por el especialista|\[(?:NOMBRE|RUT|TELEFONO|CORREO)\]",
    re.IGNORECASE,
)


def frases(texto: str) -> list[str]:
    return [f.strip() for f in re.split(r"(?<=[.;])\s+", texto or "") if f.strip()]


def motivo_principal(texto: str, max_palabras: int = 12) -> str:
    """La primera frase que describe el motivo clínico (no administrativa), recortada."""
    candidatas = frases(texto)
    if not candidatas:
        return ""
    clinicas = [f for f in candidatas if not _ADMINISTRATIVA.search(normalizar(f))]
    elegida = (clinicas or candidatas)[0].rstrip(".;")
    palabras = elegida.split()
    return " ".join(palabras[:max_palabras])


def contenido_clinico(texto: str) -> str:
    """Todas las frases no administrativas, unidas. Sirve para saber si hay algo que clasificar."""
    return " ".join(f for f in frases(texto) if not _ADMINISTRATIVA.search(normalizar(f)))


def palabra_en(texto: str, inicio: int, fin: int) -> str:
    """La palabra completa del texto original que contiene la posición encontrada."""
    while inicio > 0 and re.match(r"\w", texto[inicio - 1]):
        inicio -= 1
    while fin < len(texto) and re.match(r"\w", texto[fin]):
        fin += 1
    return texto[inicio:fin]
