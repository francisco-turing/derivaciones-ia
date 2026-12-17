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
| Tasa de revisión humana | 1/40 (2 %) | 0/40 (0 %) |
| Urgencia exacta (las 40) | 39/40 (98 %) | 23/40 (58 %) |
| Urgencia exacta (solo decididas, sin revisión) | 39/39 (100 %) | 23/40 (58 %) |
| Especialidad exacta | 40/40 (100 %) | 38/40 (95 %) |

**Métrica principal:** urgentes clasificadas como Regular (el error más grave según R3), que debe ser 0.
Se lee junto con la tasa de revisión humana y el sobretriaje, que muestran cuánto cuesta esa seguridad:
mandar todo a revisión o marcar todo como Urgente daría 0 urgentes perdidas sin servir a nadie.

## Matriz de urgencia

Componente:

| Real \ Propuesta | Urgente | Preferente | Regular | Revisión humana |
|---|---|---|---|---|
| **Urgente** | 8 | · | · | · |
| **Preferente** | · | 14 | · | · |
| **Regular** | · | · | 17 | 1 |

Regla simple:

| Real \ Propuesta | Urgente | Preferente | Regular | Revisión humana |
|---|---|---|---|---|
| **Urgente** | 7 | · | 1 | · |
| **Preferente** | 4 | 4 | 6 | · |
| **Regular** | 4 | 2 | 12 | · |

## Análisis por tipo de derivación (especialidad de la etiqueta)

| Especialidad (etiqueta) | Casos | Esp. componente | Urg. componente | Revisión humana | Esp. regla simple | Urg. regla simple |
|---|---|---|---|---|---|---|
| Cardiología | 8 | 8/8 | 8/8 | 0 | 7/8 | 4/8 |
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

## Casos propios redactados de otra forma (fuera de los datos del desafío)

Los 120 textos del desafío son unas 30 situaciones repetidas, así que las métricas de arriba son optimistas.
Estos 75 casos están redactados de otra forma (palabras comunes, abreviaturas, términos técnicos,
trampas de negación), con etiqueta esperada escrita por nosotros (no es una etiqueta oficial).

| Set | Componente: exactos | Componente: urgentes como Regular | Regla simple: exactos | Regla simple: urgentes como Regular |
|---|---|---|---|---|
| Validación (30) | 30/30 | 0 | 7/30 | 9 |
| Nuevos (30) | 28/30 | 0 | 9/30 | 9 |
| Reformulados (15) | 15/15 | 0 | 1/15 | 6 |

### Validación (30) · `datos/propios/casos_validacion.csv`

Guardados en el repositorio antes de correr el componente sobre ellos (commit 3d95191). **Medición limpia, la primera y única antes de ajustar: 16/30 exactos, 0 urgentes como Regular.** Después se agregó vocabulario clínico (abreviaturas y términos técnicos) mirando sus errores, así que la cifra de abajo ya no es una medición limpia.

| Caso | Tipo | Esperado | Componente | Regla simple |
|---|---|---|---|---|
| VAL-01 | urgente con abreviaturas | Gastroenterología / Urgente | Gastroenterología / Urgente | Gastroenterología / Regular |
| VAL-02 | urgente coloquial | Gastroenterología / Urgente | Gastroenterología / Urgente | Otra / Regular |
| VAL-03 | urgente reformulada | Cardiología / Urgente | Cardiología / Urgente | Cardiología / Regular |
| VAL-04 | urgente coloquial | Cardiología / Urgente | Cardiología / Urgente | Cardiología / Regular |
| VAL-05 | urgente con términos técnicos | Cardiología / Urgente | Cardiología / Urgente | Cardiología / Urgente |
| VAL-06 | urgente reformulada | Cardiología / Urgente | Cardiología / Urgente | Cardiología / Regular |
| VAL-07 | urgente reformulada | Salud mental / Urgente | Salud mental / Urgente | Salud mental / Urgente |
| VAL-08 | urgente reformulada | Salud mental / Urgente | Salud mental / Urgente | Otra / Regular |
| VAL-09 | urgente con abreviaturas | Traumatología / Urgente | Traumatología / Urgente | Otra / Regular |
| VAL-10 | urgente con términos técnicos | Traumatología / Urgente | Traumatología / Urgente | Traumatología / Regular |
| VAL-11 | urgente con términos técnicos | Dermatología / Urgente | Dermatología / Urgente | Otra / Regular |
| VAL-12 | trampa de negación | Traumatología / Urgente | Traumatología / Urgente | Otra / Preferente |
| VAL-13 | preferente con términos técnicos | Gastroenterología / Preferente | Gastroenterología / Preferente | Otra / Preferente |
| VAL-14 | preferente con términos técnicos | Dermatología / Preferente | Dermatología / Preferente | Otra / Regular |
| VAL-15 | preferente con abreviaturas | Cardiología / Preferente | Cardiología / Preferente | Otra / Regular |
| VAL-16 | preferente con términos técnicos | Traumatología / Preferente | Traumatología / Preferente | Otra / Regular |
| VAL-17 | preferente reformulada | Gastroenterología / Preferente | Gastroenterología / Preferente | Otra / Regular |
| VAL-18 | preferente reformulada | Salud mental / Preferente | Salud mental / Preferente | Salud mental / Regular |
| VAL-19 | preferente reformulada | Dermatología / Preferente | Dermatología / Preferente | Dermatología / Preferente |
| VAL-20 | regular reformulada | Traumatología / Regular | Traumatología / Regular | Otra / Regular |
| VAL-21 | regular en mayúsculas sin tildes | Dermatología / Regular | Dermatología / Regular | Dermatología / Regular |
| VAL-22 | regular reformulada | Cardiología / Regular | Cardiología / Regular | Cardiología / Regular |
| VAL-23 | negaciones | Gastroenterología / Regular | Gastroenterología / Regular | Gastroenterología / Urgente |
| VAL-24 | negaciones | Salud mental / Regular | Salud mental / Regular | Salud mental / Regular |
| VAL-25 | negaciones | Cardiología / Regular | Cardiología / Regular | Cardiología / Urgente |
| VAL-26 | regular reformulada | Gastroenterología / Regular | Gastroenterología / Regular | Gastroenterología / Regular |
| VAL-27 | regular reformulada | Traumatología / Regular | Traumatología / Regular | Otra / Regular |
| VAL-28 | vacío o insuficiente | Otra / Revisión humana | Otra / Revisión humana | Otra / Regular |
| VAL-29 | contradicción | Otra / Revisión humana | Otra / Revisión humana | Otra / Regular |
| VAL-30 | vacío o insuficiente | Otra / Revisión humana | Otra / Revisión humana | Otra / Regular |

### Nuevos (30) · `datos/propios/casos_nuevos.csv`

Escritos y guardados antes de ampliar las alarmas (commit 0757819; antes del ajuste: 14/30). Al ajustar se miraron sus errores, así que tampoco son un examen limpio.

| Caso | Tipo | Esperado | Componente | Regla simple |
|---|---|---|---|---|
| NUE-01 | urgente reformulada | Gastroenterología / Urgente | Gastroenterología / Urgente | Otra / Regular |
| NUE-02 | urgente reformulada | Gastroenterología / Urgente | Gastroenterología / Urgente | Gastroenterología / Regular |
| NUE-03 | urgente reformulada | Cardiología / Urgente | Cardiología / Urgente | Cardiología / Regular |
| NUE-04 | urgente reformulada | Cardiología / Urgente | Cardiología / Urgente | Cardiología / Regular |
| NUE-05 | urgente reformulada | Cardiología / Urgente | Cardiología / Urgente | Cardiología / Regular |
| NUE-06 | urgente reformulada | Cardiología / Urgente | Cardiología / Urgente | Otra / Regular |
| NUE-07 | urgente reformulada | Traumatología / Urgente | Traumatología / Urgente | Traumatología / Regular |
| NUE-08 | urgente reformulada | Traumatología / Urgente | Traumatología / Urgente | Traumatología / Regular |
| NUE-09 | urgente reformulada | Traumatología / Urgente | Traumatología / Urgente | Traumatología / Urgente |
| NUE-10 | urgente reformulada | Traumatología / Urgente | Traumatología / Urgente | Gastroenterología / Preferente |
| NUE-11 | urgente reformulada | Salud mental / Urgente | Salud mental / Urgente | Salud mental / Urgente |
| NUE-12 | urgente reformulada | Salud mental / Urgente | Salud mental / Urgente | Otra / Regular |
| NUE-13 | urgente reformulada | Dermatología / Urgente | Dermatología / Urgente | Dermatología / Urgente |
| NUE-14 | urgente reformulada | Dermatología / Urgente | Dermatología / Urgente | Dermatología / Urgente |
| NUE-15 | preferente reformulada | Gastroenterología / Preferente | Gastroenterología / Preferente | Gastroenterología / Regular |
| NUE-16 | preferente reformulada | Dermatología / Preferente | Dermatología / Preferente | Dermatología / Preferente |
| NUE-17 | preferente reformulada | Cardiología / Preferente | Cardiología / Preferente | Cardiología / Regular |
| NUE-18 | preferente reformulada | Traumatología / Preferente | Traumatología / Preferente | Traumatología / Regular |
| NUE-19 | preferente reformulada | Gastroenterología / Preferente | Gastroenterología / Preferente | Gastroenterología / Regular |
| NUE-20 | preferente reformulada | Salud mental / Preferente | Salud mental / Preferente | Salud mental / Regular |
| NUE-21 | negaciones | Cardiología / Regular | Cardiología / Regular | Cardiología / Urgente |
| NUE-22 | negaciones | Gastroenterología / Regular | Gastroenterología / Regular | Gastroenterología / Urgente |
| NUE-23 | regular reformulada | Traumatología / Regular | Traumatología / Regular | Traumatología / Regular |
| NUE-24 | regular reformulada | Dermatología / Regular | Dermatología / Regular | Dermatología / Regular |
| NUE-25 | regular reformulada | Otra / Regular | Otra / Revisión humana | Otra / Regular |
| NUE-26 | negaciones | Salud mental / Regular | Salud mental / Regular | Salud mental / Regular |
| NUE-27 | regular reformulada | Cardiología / Regular | Otra / Regular | Otra / Regular |
| NUE-28 | vacío o insuficiente | Otra / Revisión humana | Otra / Revisión humana | Otra / Regular |
| NUE-29 | contradicción | Cardiología / Revisión humana | Cardiología / Revisión humana | Cardiología / Regular |
| NUE-30 | vacío o insuficiente | Otra / Revisión humana | Otra / Revisión humana | Otra / Regular |

### Reformulados (15) · `datos/propios/casos_reformulados.csv`

Los primeros casos propios (antes del ajuste: 6/15). Se usaron para ajustar las alarmas.

| Caso | Tipo | Esperado | Componente | Regla simple |
|---|---|---|---|---|
| REF-01 | urgente sin palabra típica | Gastroenterología / Urgente | Gastroenterología / Urgente | Gastroenterología / Regular |
| REF-02 | urgente reformulada | Cardiología / Urgente | Cardiología / Urgente | Cardiología / Regular |
| REF-03 | urgente reformulada | Salud mental / Urgente | Salud mental / Urgente | Otra / Regular |
| REF-04 | urgente reformulada | Traumatología / Urgente | Traumatología / Urgente | Traumatología / Regular |
| REF-05 | urgente reformulada | Traumatología / Urgente | Traumatología / Urgente | Otra / Regular |
| REF-06 | urgente reformulada | Cardiología / Urgente | Cardiología / Urgente | Cardiología / Regular |
| REF-07 | negaciones | Cardiología / Regular | Cardiología / Regular | Cardiología / Urgente |
| REF-08 | preferente reformulada | Dermatología / Preferente | Dermatología / Preferente | Dermatología / Regular |
| REF-09 | preferente reformulada | Gastroenterología / Preferente | Gastroenterología / Preferente | Otra / Regular |
| REF-10 | preferente reformulada | Traumatología / Preferente | Traumatología / Preferente | Traumatología / Regular |
| REF-11 | regular reformulada | Dermatología / Regular | Dermatología / Regular | Dermatología / Regular |
| REF-12 | ambiguo | Salud mental / Regular | Salud mental / Regular | Otra / Regular |
| REF-13 | vacío o insuficiente | Otra / Revisión humana | Otra / Revisión humana | Otra / Regular |
| REF-14 | vacío o insuficiente | Otra / Revisión humana | Otra / Revisión humana | Otra / Regular |
| REF-15 | contradicción | Otra / Revisión humana | Otra / Revisión humana | Otra / Regular |

## Las 120 derivaciones

Distribución propuesta por el componente: Urgente 24, Preferente 42, Regular 51, Revisión humana 3.


## Costo (R6)

Modo local: US$ 0 por derivación; no usa servicios externos.

## Verificaciones de la salida (120 derivaciones)

| Criterio | Resultado |
|---|---|
| CA2: explicaciones con datos personales | 0 |
| CA3: explicaciones de más de 30 palabras | 0 |
| CA3: explicaciones sin cita literal del texto | 0 |
