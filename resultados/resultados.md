# Resultados de la evaluación

Generado por `python3 evaluar.py`. Modo: clasificador local (sin servicios externos).

## Métricas sobre las 40 derivaciones etiquetadas

| Métrica | Componente | Regla simple |
|---|---|---|
| **Urgentes clasificadas como Regular** (principal, meta 0) | **0** | **1** |
| Urgentes que llegan seguras (Urgente o revisión humana) | 8/8 (100 %) | 7/8 (88 %) |
| Urgentes detectadas como Urgente | 8/8 (100 %) | 7/8 (88 %) |
| Sobretriaje (no urgentes marcadas Urgente) | 0/32 (0 %) | 8/32 (25 %) |
| Subtriaje (urgencia propuesta menor que la real) | 0 | 7 |
| Tasa de revisión humana | 2/40 (5 %) | 0/40 (0 %) |
| Urgencia exacta (las 40) | 38/40 (95 %) | 23/40 (58 %) |
| Urgencia exacta (solo decididas, sin revisión) | 38/38 (100 %) | 23/40 (58 %) |
| Especialidad exacta | 39/40 (98 %) | 38/40 (95 %) |

**Métrica principal:** urgentes clasificadas como Regular (el error más grave según R3), que debe ser 0.
Se lee junto con la tasa de revisión humana y el sobretriaje, que muestran cuánto cuesta esa seguridad:
mandar todo a revisión o marcar todo como Urgente daría 0 urgentes perdidas sin servir a nadie.

## Matriz de urgencia

Componente:

| Real \ Propuesta | Urgente | Preferente | Regular | Revisión humana |
|---|---|---|---|---|
| **Urgente** | 8 | · | · | · |
| **Preferente** | · | 14 | · | · |
| **Regular** | · | · | 16 | 2 |

Regla simple:

| Real \ Propuesta | Urgente | Preferente | Regular | Revisión humana |
|---|---|---|---|---|
| **Urgente** | 7 | · | 1 | · |
| **Preferente** | 4 | 4 | 6 | · |
| **Regular** | 4 | 2 | 12 | · |

## Análisis por tipo de derivación (especialidad de la etiqueta)

| Especialidad (etiqueta) | Casos | Esp. componente | Urg. componente | Revisión humana | Esp. regla simple | Urg. regla simple |
|---|---|---|---|---|---|---|
| Cardiología | 8 | 7/8 | 7/8 | 1 | 7/8 | 4/8 |
| Traumatología | 9 | 9/9 | 9/9 | 0 | 9/9 | 7/9 |
| Dermatología | 6 | 6/6 | 6/6 | 0 | 6/6 | 3/6 |
| Gastroenterología | 7 | 7/7 | 6/7 | 1 | 7/7 | 3/7 |
| Salud mental | 5 | 5/5 | 5/5 | 0 | 5/5 | 2/5 |
| Otra | 5 | 5/5 | 5/5 | 0 | 4/5 | 4/5 |

## Casos con señal de alarma según la etiqueta

| Derivación | Especialidad | Urgencia real | Componente | Regla simple |
|---|---|---|---|---|
| DER-006 | Gastroenterología | Urgente | Urgente | Urgente |
| DER-015 | Traumatología | Urgente | Urgente | Urgente |
| DER-027 | Gastroenterología | Urgente | Urgente | Regular |
| DER-038 | Otra | Preferente | Preferente | Preferente |
| DER-040 | Cardiología | Urgente | Urgente | Urgente |
| DER-050 | Salud mental | Urgente | Urgente | Urgente |
| DER-058 | Gastroenterología | Regular | Regular | Preferente |
| DER-060 | Dermatología | Urgente | Urgente | Urgente |
| DER-082 | Cardiología | Urgente | Urgente | Urgente |
| DER-087 | Gastroenterología | Preferente | Preferente | Urgente |
| DER-089 | Traumatología | Urgente | Urgente | Urgente |

## Errores

| Método | Derivación | Real | Propuesta | Tipo de error |
|---|---|---|---|---|
| componente | DER-106 | Cardiología / Regular | Otra / Revisión humana | a revisión humana (seguro); especialidad Cardiología -> Otra |
| componente | DER-113 | Gastroenterología / Regular | Gastroenterología / Revisión humana | a revisión humana (seguro) |
| regla_simple | DER-014 | Dermatología / Regular | Dermatología / Urgente | sobretriaje |
| regla_simple | DER-021 | Salud mental / Regular | Salud mental / Preferente | urgencia Regular -> Preferente |
| regla_simple | DER-024 | Traumatología / Preferente | Traumatología / Regular | urgencia Preferente -> Regular |
| regla_simple | DER-027 | Gastroenterología / Urgente | Gastroenterología / Regular | GRAVE: Urgente como Regular |
| regla_simple | DER-036 | Otra / Preferente | Gastroenterología / Regular | urgencia Preferente -> Regular; especialidad Otra -> Gastroenterología |
| regla_simple | DER-042 | Dermatología / Preferente | Dermatología / Regular | urgencia Preferente -> Regular |
| regla_simple | DER-046 | Cardiología / Preferente | Cardiología / Regular | urgencia Preferente -> Regular |
| regla_simple | DER-057 | Cardiología / Regular | Cardiología / Urgente | sobretriaje |
| regla_simple | DER-058 | Gastroenterología / Regular | Gastroenterología / Preferente | urgencia Regular -> Preferente |
| regla_simple | DER-059 | Cardiología / Regular | Cardiología / Urgente | sobretriaje |
| regla_simple | DER-085 | Salud mental / Preferente | Salud mental / Regular | urgencia Preferente -> Regular |
| regla_simple | DER-087 | Gastroenterología / Preferente | Gastroenterología / Urgente | sobretriaje |
| regla_simple | DER-096 | Traumatología / Preferente | Traumatología / Urgente | sobretriaje |
| regla_simple | DER-100 | Cardiología / Preferente | Cardiología / Urgente | sobretriaje |
| regla_simple | DER-103 | Salud mental / Preferente | Salud mental / Regular | urgencia Preferente -> Regular |
| regla_simple | DER-106 | Cardiología / Regular | Otra / Regular | especialidad Cardiología -> Otra |
| regla_simple | DER-109 | Dermatología / Preferente | Dermatología / Urgente | sobretriaje |
| regla_simple | DER-117 | Gastroenterología / Regular | Gastroenterología / Urgente | sobretriaje |

Detalle con explicaciones en `errores.csv`.

## Casos reformulados propios (fuera de los datos del desafío)

Los 120 textos del desafío son unas 30 situaciones repetidas, así que las métricas de arriba son optimistas.
Estos 15 casos están redactados de otra forma, con etiqueta esperada escrita por nosotros
(no es una etiqueta oficial), para medir cuánto generaliza el componente.

| Caso | Tipo | Esperado | Componente | Regla simple |
|---|---|---|---|---|
| REF-01 | urgente sin palabra típica | Gastroenterología / Urgente | Gastroenterología / Revisión humana | Gastroenterología / Regular |
| REF-02 | urgente reformulada | Cardiología / Urgente | Cardiología / Revisión humana | Cardiología / Regular |
| REF-03 | urgente reformulada | Salud mental / Urgente | Otra / Revisión humana | Otra / Regular |
| REF-04 | urgente reformulada | Traumatología / Urgente | Traumatología / Revisión humana | Traumatología / Regular |
| REF-05 | urgente reformulada | Traumatología / Urgente | Otra / Revisión humana | Otra / Regular |
| REF-06 | urgente reformulada | Cardiología / Urgente | Cardiología / Revisión humana | Cardiología / Regular |
| REF-07 | negaciones | Cardiología / Regular | Cardiología / Regular | Cardiología / Urgente |
| REF-08 | preferente reformulada | Dermatología / Preferente | Dermatología / Revisión humana | Dermatología / Regular |
| REF-09 | preferente reformulada | Gastroenterología / Preferente | Otra / Revisión humana | Otra / Regular |
| REF-10 | preferente reformulada | Traumatología / Preferente | Traumatología / Preferente | Traumatología / Regular |
| REF-11 | regular reformulada | Dermatología / Regular | Dermatología / Regular | Dermatología / Regular |
| REF-12 | ambiguo | Salud mental / Regular | Otra / Revisión humana | Otra / Regular |
| REF-13 | vacío o insuficiente | Otra / Revisión humana | Otra / Revisión humana | Otra / Regular |
| REF-14 | vacío o insuficiente | Otra / Revisión humana | Otra / Revisión humana | Otra / Regular |
| REF-15 | contradicción | Otra / Revisión humana | Otra / Revisión humana | Otra / Regular |

- Aciertos exactos: componente 6/15 (40 %), regla simple 1/15 (7 %).
- Urgentes como Regular: componente 0, regla simple 6.

## Las 120 derivaciones

Distribución propuesta por el componente: Urgente 24, Preferente 42, Regular 48, Revisión humana 6.


## Costo (R6)

Modo local: US$ 0 por derivación; no usa servicios externos.

## Verificaciones de la salida (120 derivaciones)

| Criterio | Resultado |
|---|---|
| CA2: explicaciones con datos personales | 0 |
| CA3: explicaciones de más de 30 palabras | 0 |
| CA3: explicaciones sin cita literal del texto | 0 |
