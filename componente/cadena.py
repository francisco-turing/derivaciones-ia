"""La cadena completa: de una derivación en texto libre a una propuesta segura.

    texto original
      -> 1. ocultar datos personales      (privacidad.py)
      -> 2. detectar alarmas               (alarmas.py)
      -> 3. clasificar                     (clasificador_local.py; Claude en la etapa 6)
      -> 4. red de seguridad               (seguridad.py)
      -> propuesta (la decide una persona)

Pase lo que pase en el paso 3, los pasos 1, 2 y 4 se aplican siempre.
"""

from __future__ import annotations

from componente.alarmas import detectar_alarmas
from componente.clasificador_local import clasificar_local
from componente.privacidad import ocultar_datos_personales, quedan_datos_personales
from componente.propuesta import Propuesta
from componente.seguridad import aplicar_red_de_seguridad


def proponer(texto: str | None, edad_rango: str | None = None) -> Propuesta:
    protegido = ocultar_datos_personales(texto)
    t = protegido.texto
    alarmas = detectar_alarmas(t)
    propuesta = clasificar_local(t)
    final = aplicar_red_de_seguridad(propuesta, alarmas, t, edad_rango)
    # Control de salida independiente (R4): la explicación no puede traer datos personales.
    if quedan_datos_personales(final.explicacion):
        raise RuntimeError("La explicación contiene un dato personal; no se entrega.")
    return final
