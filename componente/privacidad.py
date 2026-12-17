"""Ocultar datos personales antes de cualquier procesamiento (R4, CA2).

Es la primera estación del componente: todo lo que viene después
(reglas, clasificador, lo que se envía a un modelo externo y la salida)
solo recibe el texto ya enmascarado. La derivación se identifica por su
`derivacion_id`, que es el vínculo con la ficha original; este módulo
nunca guarda ni devuelve los valores ocultados.

Qué se oculta y con qué marca:
    RUT       -> [RUT]
    correo    -> [CORREO]
    teléfono  -> [TELEFONO]
    nombre    -> [NOMBRE]   (cuando viene después de «Paciente», «Sr.», «Sra.», etc.)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# El orden importa: el RUT va antes que el teléfono para que sus dígitos
# no se confundan con un número de contacto.

# RUT chileno: 11.056.776-7, 11056776-7, 9.876.543-K (con o sin puntos).
_RUT = re.compile(r"\b\d{1,2}(?:\.\d{3}){2}-[\dkK]\b|\b\d{7,8}-[\dkK]\b")

_CORREO = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")

# Teléfono chileno: +56 9 5550 1506, 56 9 55501506, 9 5550 1506, +56 2 2345 6789,
# 955501506. Exige 8 o 9 dígitos agrupados como número telefónico, para no
# confundirse con cifras clínicas («170/100», «4 kg», «hace 2 horas»).
_TELEFONO = re.compile(
    r"(?<![\w/])"  # que no venga pegado a otra palabra o a una cifra tipo 170/100
    r"(?:\+?56[\s-]?)?"  # código de país opcional
    r"(?:9[\s-]?\d{4}[\s-]?\d{4}"  # celular: 9 XXXX XXXX
    r"|2[\s-]?\d{4}[\s-]?\d{4}"  # fijo Santiago: 2 XXXX XXXX
    r"|[3-7]\d[\s-]?\d{3}[\s-]?\d{4})"  # fijo regiones: XX XXX XXXX
    r"(?![\w/])"
)

# Nombre propio después de una palabra que lo anuncia. Toma de 1 a 4 palabras
# que empiezan con mayúscula («Catalina Muñoz Ortiz»). Si el texto dice
# «Paciente con dolor…», no hay mayúscula y no se toca nada.
_MAYUS = "A-ZÁÉÍÓÚÑÜ"
_MINUS = "a-záéíóúñü"
_PALABRA_NOMBRE = rf"[{_MAYUS}][{_MINUS}]+(?:-[{_MAYUS}][{_MINUS}]+)?"
_NOMBRE = re.compile(
    r"\b(?P<anuncio>"
    r"[Pp]aciente|[Nn]ombre:?|[Ss]r\.|[Ss]ra\.|[Ss]rta\.|[Dd]on|[Dd]oña"
    r"|[Dd]r\.|[Dd]ra\.|[Ll]lamad[oa]|[Hh]ij[oa] de|[Mm]adre|[Pp]adre"
    r")\s+"
    rf"(?P<nombre>{_PALABRA_NOMBRE}(?:\s+(?:de\s+(?:la\s+|los\s+)?)?{_PALABRA_NOMBRE}){{0,3}})"
)

MARCAS = ("[RUT]", "[CORREO]", "[TELEFONO]", "[NOMBRE]")


@dataclass
class TextoProtegido:
    """Resultado del enmascarado. Solo informa *qué tipo* de dato se ocultó, nunca el valor."""

    texto: str
    ocultados: dict[str, int] = field(default_factory=dict)

    @property
    def tenia_datos_personales(self) -> bool:
        return bool(self.ocultados)


def ocultar_datos_personales(texto: str | None) -> TextoProtegido:
    """Devuelve el texto con RUT, correos, teléfonos y nombres reemplazados por marcas."""
    if not texto:
        return TextoProtegido(texto="")

    ocultados: dict[str, int] = {}

    def _reemplazar(patron: re.Pattern, marca: str, tipo: str, s: str) -> str:
        nuevo, n = patron.subn(marca, s)
        if n:
            ocultados[tipo] = ocultados.get(tipo, 0) + n
        return nuevo

    s = texto
    s = _reemplazar(_CORREO, "[CORREO]", "correo", s)
    s = _reemplazar(_RUT, "[RUT]", "rut", s)
    s = _reemplazar(_TELEFONO, "[TELEFONO]", "telefono", s)

    n_nombres = 0

    def _nombre(m: re.Match) -> str:
        nonlocal n_nombres
        n_nombres += 1
        return f"{m.group('anuncio')} [NOMBRE]"

    s = _NOMBRE.sub(_nombre, s)
    if n_nombres:
        ocultados["nombre"] = n_nombres

    return TextoProtegido(texto=s, ocultados=ocultados)


def quedan_datos_personales(texto: str) -> bool:
    """Control de salida: ¿queda algo con forma de RUT, correo, teléfono o nombre anunciado?

    Se usa como verificación independiente sobre todo lo que sale del componente
    o se enviaría a un modelo externo.
    """
    if not texto:
        return False
    return any(p.search(texto) for p in (_RUT, _CORREO, _TELEFONO, _NOMBRE))
