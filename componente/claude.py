"""Clasificador opcional con Claude (R4, R6, CA2, CA4).

Se activa solo si se pide (`--claude`) y hay credenciales. Lo que hace:

1. **Solo envía texto ya enmascarado.** Antes de enviar, un control
   independiente revisa la solicitud completa; si encuentra algo con forma de
   dato personal, no envía nada y se usa el respaldo (CA2).
2. **Respuesta con formato obligatorio** (structured outputs): la especialidad
   y la urgencia solo pueden ser valores de la lista cerrada (R1, R2).
3. **Valida la cita**: la explicación debe citar un fragmento literal del
   texto (CA3). Si el modelo inventa la cita, se reemplaza por una del texto.
4. **Si el servicio no responde** (sin conexión, tiempo agotado, error,
   rechazo), lanza `ClaudeNoDisponible` y la cadena usa la regla simple
   marcada como respaldo (CA4).
5. **Informa el costo** de cada llamada con los tokens que devuelve la API (R6).

Lo que devuelve pasa igual por la capa de alarmas y la red de seguridad.
"""

from __future__ import annotations

import json
import os

from componente.privacidad import quedan_datos_personales
from componente.propuesta import (
    ESPECIALIDADES,
    METODO_CLAUDE,
    URGENCIAS,
    Propuesta,
    motivo_principal,
    normalizar,
)

MODELO_POR_DEFECTO = "claude-opus-5-5"
TIEMPO_MAXIMO_S = 30.0

# Precio por millón de tokens (USD), API de Anthropic, noviembre de 2026.
PRECIOS = {
    "claude-opus-5-5": (4.00, 20.00),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-haiku-5-5": (0.10, 0.50),
}

INSTRUCCIONES = """Eres un asistente que clasifica derivaciones médicas escritas por atención primaria \
en una red de salud ficticia. Propones; una persona decide.

Guía de urgencia (regla del ejercicio, no norma clínica):
- Urgente: signo de riesgo vital o de daño grave en pocas horas o días: dolor de pecho opresivo con \
síntomas, desmayo con palpitaciones, sangrado digestivo, pérdida de fuerza con compromiso de esfínteres, \
fractura expuesta, ideas de suicidio con plan, erupción extensa con fiebre y ampollas en mucosas.
- Preferente: síntomas que limitan la vida diaria o cambian con rapidez, sin riesgo inmediato: dolor \
persistente que no mejora con tratamiento, lunar que cambia, baja de peso sin causa, dificultad \
progresiva para tragar, hipertensión sin control.
- Regular: control de una condición estable, tamizaje o certificado, molestias leves o consulta sin \
síntomas de alarma.
- Un síntoma negado («sin dolor de pecho») no cuenta como alarma.
- Ante la duda sobre si algo es urgente, elige Urgente. Clasificar una Urgente como Regular es el error más grave.

Especialidades: Cardiología, Traumatología, Dermatología, Gastroenterología, Salud mental y Otra \
(cualquier otra especialidad, o si el médico deriva a otra, como oftalmología).

El texto viene con los datos personales reemplazados por marcas como [NOMBRE] o [TELEFONO]; ignóralas.

Responde con:
- especialidad y urgencia de las listas;
- cita: un fragmento copiado TEXTUALMENTE del texto (entre 3 y 15 palabras) que justifique la urgencia;
- razon: por qué, en 12 palabras o menos, en español;
- confianza: entre 0 y 1;
- duda: true si el texto es ambiguo, contradictorio o insuficiente para decidir."""

ESQUEMA = {
    "type": "object",
    "properties": {
        "especialidad": {"type": "string", "enum": list(ESPECIALIDADES)},
        "urgencia": {"type": "string", "enum": list(URGENCIAS)},
        "cita": {"type": "string"},
        "razon": {"type": "string"},
        "confianza": {"type": "number"},
        "duda": {"type": "boolean"},
    },
    "required": ["especialidad", "urgencia", "cita", "razon", "confianza", "duda"],
    "additionalProperties": False,
}


class ClaudeNoDisponible(Exception):
    """El servicio no respondió o su respuesta no sirve: usar el respaldo."""


def modelo_configurado() -> str:
    return os.environ.get("CLAUDE_MODELO", MODELO_POR_DEFECTO)


def construir_solicitud(texto_enmascarado: str, modelo: str | None = None) -> dict:
    """Exactamente lo que se envía al servicio externo. Se audita antes de enviar (CA2)."""
    return {
        "model": modelo or modelo_configurado(),
        "max_tokens": 4000,
        "system": INSTRUCCIONES,
        "messages": [{"role": "user", "content": f"Derivación:\n{texto_enmascarado}"}],
        "output_config": {"effort": "low", "format": {"type": "json_schema", "schema": ESQUEMA}},
    }


def solicitud_sin_datos_personales(solicitud: dict) -> bool:
    return not quedan_datos_personales(json.dumps(solicitud["messages"], ensure_ascii=False))


def costo(modelo: str, tokens_entrada: int, tokens_salida: int) -> float:
    entrada, salida = PRECIOS.get(modelo, PRECIOS[MODELO_POR_DEFECTO])
    return (tokens_entrada * entrada + tokens_salida * salida) / 1_000_000


def crear_cliente():
    """Cliente oficial de Anthropic. Toma la credencial del entorno (ANTHROPIC_API_KEY o `ant auth login`)."""
    try:
        import anthropic
    except ImportError as e:
        raise ClaudeNoDisponible("el SDK de Anthropic no está instalado") from e
    _cargar_env()
    return anthropic.Anthropic(timeout=TIEMPO_MAXIMO_S, max_retries=1)


def _cargar_env(ruta: str = ".env") -> None:
    """Lee ANTHROPIC_API_KEY y CLAUDE_MODELO de un .env local (fuera de git), sin dependencias."""
    if not os.path.exists(ruta):
        return
    with open(ruta, encoding="utf-8") as f:
        for linea in f:
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                clave, valor = linea.split("=", 1)
                if clave.strip() in ("ANTHROPIC_API_KEY", "CLAUDE_MODELO"):
                    os.environ.setdefault(clave.strip(), valor.strip().strip('"').strip("'"))


def _llamar(cliente, solicitud: dict):
    """Llama a la API con fallbacks del servidor ante rechazos. Traduce cualquier falla a ClaudeNoDisponible."""
    try:
        import anthropic
    except ImportError:  # cliente simulado en pruebas
        anthropic = None

    errores = ()
    if anthropic is not None:
        errores = (anthropic.APITimeoutError, anthropic.APIConnectionError,
                   anthropic.RateLimitError, anthropic.AuthenticationError, anthropic.APIStatusError)
    try:
        return cliente.beta.messages.create(
            **solicitud,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except errores as e:  # sin conexión, tiempo agotado, límite, credenciales, error del servicio
        raise ClaudeNoDisponible(f"el servicio no respondió ({type(e).__name__})") from e
    except Exception as e:  # cualquier otra falla: el componente no puede quedarse sin respuesta
        raise ClaudeNoDisponible(f"falla inesperada al llamar al servicio ({type(e).__name__})") from e


def clasificar_con_claude(texto_enmascarado: str, cliente=None) -> Propuesta:
    solicitud = construir_solicitud(texto_enmascarado)
    if not solicitud_sin_datos_personales(solicitud):
        # Nunca debería pasar (el texto ya viene enmascarado), pero si pasa, no se envía.
        raise ClaudeNoDisponible("la solicitud contenía un posible dato personal; no se envió")

    cliente = cliente or crear_cliente()
    respuesta = _llamar(cliente, solicitud)

    if getattr(respuesta, "stop_reason", None) == "refusal":
        raise ClaudeNoDisponible("el modelo rechazó la solicitud")
    texto = next((b.text for b in respuesta.content if getattr(b, "type", None) == "text"), None)
    try:
        datos = json.loads(texto)
    except (TypeError, json.JSONDecodeError) as e:
        raise ClaudeNoDisponible("respuesta sin JSON válido") from e
    if datos.get("especialidad") not in ESPECIALIDADES or datos.get("urgencia") not in URGENCIAS:
        raise ClaudeNoDisponible("respuesta fuera de la lista cerrada")

    # CA3: la cita debe ser literal. Si no lo es, se cita el motivo clínico del texto.
    cita = str(datos.get("cita", "")).strip().strip("«»\"' .")
    if not cita or normalizar(cita) not in normalizar(texto_enmascarado):
        cita = motivo_principal(texto_enmascarado)
    razon = " ".join(str(datos.get("razon", "")).split()[:12]).rstrip(".")
    # Cabe en 30 palabras (CA3): «Urgencia:» + razón + cita.
    cita = " ".join(cita.split()[: max(3, 29 - len(razon.split()))])

    uso = getattr(respuesta, "usage", None)
    modelo = getattr(respuesta, "model", solicitud["model"])
    gasto = costo(modelo, getattr(uso, "input_tokens", 0) or 0, getattr(uso, "output_tokens", 0) or 0)

    confianza = max(0.0, min(1.0, float(datos.get("confianza", 0.5))))
    if datos.get("duda"):
        confianza = min(confianza, 0.4)

    return Propuesta(
        especialidad=datos["especialidad"],
        urgencia=datos["urgencia"],
        explicacion=f"{datos['urgencia']}: {razon}. «{cita}».",
        confianza=confianza,
        metodo=METODO_CLAUDE,
        motivo_revision="el modelo indicó que el texto es dudoso" if datos.get("duda") else None,
        costo_usd=gasto,
    )
