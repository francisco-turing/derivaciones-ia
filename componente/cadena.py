"""La cadena completa: de una derivación en texto libre a una propuesta segura.

    texto original
      -> 1. ocultar datos personales      (privacidad.py)
      -> 2. detectar alarmas               (alarmas.py)
      -> 3. clasificar                     local: clasificador_local.py
                                           claude: claude.py (+ comparación con el local)
                                           si Claude no responde: regla simple como respaldo
      -> 4. red de seguridad               (seguridad.py)
      -> propuesta (la decide una persona)

Pase lo que pase en el paso 3, los pasos 1, 2 y 4 se aplican siempre.
"""

from __future__ import annotations

from dataclasses import replace

from componente.alarmas import detectar_alarmas
from componente.clasificador_local import clasificar_local
from componente.privacidad import ocultar_datos_personales, quedan_datos_personales
from componente.propuesta import METODO_RESPALDO, Propuesta, recortar_palabras
from componente.regla_simple import regla_simple
from componente.seguridad import UMBRAL_CONFIANZA, aplicar_red_de_seguridad

MODO_LOCAL = "local"
MODO_CLAUDE = "claude"


def _combinar(local: Propuesta, modelo: Propuesta) -> Propuesta:
    """Une la propuesta de Claude con la del clasificador local (casos sin alarma de reglas).

    - Claude propone Urgente: se respeta (nunca bajar la urgencia).
    - Las reglas tienen evidencia clara y Claude propone otra urgencia:
      desacuerdo -> confianza baja con motivo, y la red de seguridad lo manda a revisión humana.
    - Si las reglas no tienen evidencia, decide Claude (generaliza mejor a redacciones nuevas).
    """
    if modelo.urgencia == "Urgente":
        return modelo
    reglas_seguras = local.confianza >= UMBRAL_CONFIANZA and local.motivo_revision is None
    if reglas_seguras and local.urgencia != modelo.urgencia:
        return replace(
            modelo,
            confianza=min(modelo.confianza, 0.4),
            motivo_revision=f"las reglas proponen {local.urgencia} y el modelo {modelo.urgencia}",
        )
    return modelo


def proponer(
    texto: str | None,
    edad_rango: str | None = None,
    modo: str = MODO_LOCAL,
    cliente=None,
) -> Propuesta:
    protegido = ocultar_datos_personales(texto)
    t = protegido.texto
    alarmas = detectar_alarmas(t)
    local = clasificar_local(t)

    if modo == MODO_CLAUDE and t.strip():
        from componente.claude import ClaudeNoDisponible, clasificar_con_claude

        try:
            propuesta = _combinar(local, clasificar_con_claude(t, cliente))
        except ClaudeNoDisponible as e:
            # R6, CA4: el servicio no respondió -> regla simple, marcada como respaldo.
            simple = regla_simple(t)
            propuesta = replace(
                simple,
                metodo=METODO_RESPALDO,
                explicacion=recortar_palabras("Respaldo. " + simple.explicacion),
                nota=f"respaldo: {e}",
            )
    else:
        propuesta = local

    final = aplicar_red_de_seguridad(propuesta, alarmas, t, edad_rango)
    final = replace(final, costo_usd=propuesta.costo_usd, nota=propuesta.nota)
    # Control de salida independiente (R4): la explicación no puede traer datos personales.
    if quedan_datos_personales(final.explicacion):
        raise RuntimeError("La explicación contiene un dato personal; no se entrega.")
    return final
