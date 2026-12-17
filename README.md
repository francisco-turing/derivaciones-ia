# Derivaciones IA · clasificar y priorizar derivaciones

AI Build Day UC Christus · Problema 6: IA y datos.

Componente que lee derivaciones escritas por médicos de atención primaria y **propone** especialidad,
urgencia, una explicación breve y una confianza. Está diseñado para que **nunca deje pasar como normal
algo que podría ser urgente**. La decisión final siempre es de una persona (R7).

> Los datos son 100 % ficticios (ver `datos/06_derivaciones/LEEME.txt`).

---

## Resumen

| | Componente | Regla simple de palabras clave |
|---|---|---|
| **Urgentes clasificadas como Regular** (métrica principal, meta 0) | **0 de 8** | **1 de 8** |
| No urgentes marcadas como Urgente (sobretriaje) | 0 de 32 | 8 de 32 |
| Enviadas a revisión humana | 1 de 40 (2 %) | — |
| Urgencia exacta | 39 de 40 (98 %) | 23 de 40 (58 %) |
| Especialidad exacta | 40 de 40 (100 %) | 38 de 40 (95 %) |
| Costo por derivación | US$ 0 (modo local) | US$ 0 |

Medido sobre las 40 derivaciones etiquetadas. Además se verificó que ninguna de las 120 salidas trae
datos personales y que todas las explicaciones tienen 30 palabras o menos y citan el texto.

**Cómo generaliza, dicho de frente:** los 120 textos del desafío son unas 30 situaciones clínicas que se
repiten, así que estas cifras son optimistas. Por eso se midieron además 75 casos propios redactados de
otra forma (palabras comunes, abreviaturas, términos técnicos, trampas de negación):

| Casos propios | Componente | Regla simple |
|---|---|---|
| **Medición limpia:** 30 casos guardados en el repositorio antes de medirlos | 16/30 exactos, **0 urgentes como Regular** | 7/30, 9 urgentes como Regular |
| Los 75 casos, después de ampliar el vocabulario | 73/75 exactos, **0 urgentes como Regular** | 17/75, 24 urgentes como Regular |

En la medición limpia, los casos que el componente no reconoció fueron a revisión humana, nunca a Regular.
Después se amplió el vocabulario clínico mirando esos errores, así que 73/75 ya no es una medición limpia
(ver [Límites](#límites)).

---

## Cómo correrlo

Requiere Python 3.10 o superior. **El modo local no necesita instalar nada ni conectarse a internet.**

```bash
python3 evaluar.py                              # genera resultados/ (salida.csv y métricas)
python3 -m unittest discover -s tests -t . -v   # 78 pruebas
```

**Probar con un texto propio** (la gestora vería esto por cada derivación):

```bash
python3 proponer.py "Dolor torácico opresivo hace una hora con sudoración." --edad 40-64
python3 proponer.py --id DER-027        # una derivación del desafío
python3 proponer.py                     # modo interactivo
```

```
  🔴 Urgencia:     Urgente
     Especialidad: Cardiología
     Explicación:  Urgente: dolor de pecho opresivo con síntomas. «Dolor torácico opresivo hace una hora con sudoración».
     Confianza:    0.95
```

`evaluar.py` genera, en `resultados/`:

| Archivo | Contenido |
|---|---|
| `salida.csv` | Las 120 derivaciones en el formato de `formato_salida.md` |
| `salida_extendida.csv` | Lo mismo, más el método que decidió (`alarma`, `clasificador_local`, `claude` o `respaldo_regla_simple`), el motivo de la revisión humana, el costo y las notas |
| `salida_regla_simple.csv` | La regla simple en el mismo formato, para comparar |
| `errores.csv` | Cada diferencia con la etiqueta, del componente y de la regla simple |
| `resultados.md` | Todas las métricas, la matriz de urgencia, el análisis por tipo y las verificaciones |

**Modo opcional con Claude** (servicio pagado; ver [Costo](#costo-r6)):

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python evaluar.py --claude            # resultados en resultados/claude/
```

La credencial va en la variable de entorno `ANTHROPIC_API_KEY` o en un archivo `.env` local, que está
excluido de git. Nunca se escribe en el código. Si no hay credencial, créditos o conexión, el componente
usa el respaldo y lo indica (CA4).

---

## Cómo funciona

Cada derivación pasa por cuatro estaciones, siempre en el mismo orden:

```
texto original
  1. Ocultar datos personales   RUT, teléfono, correo y nombre -> [RUT] [TELEFONO] [CORREO] [NOMBRE]
  2. Capa de alarmas            criterios de la guía, sin IA: si hay alarma -> Urgente de inmediato
  3. Clasificar                 modo local (por defecto) | Claude (opcional) | respaldo: regla simple
  4. Red de seguridad           nunca baja la urgencia; las dudas sin alarma van a revisión humana
propuesta  ->  la decide una persona
```

| Archivo | Rol |
|---|---|
| `componente/privacidad.py` | Paso 1, más un control de salida independiente |
| `componente/alarmas.py` | Paso 2: señales de la guía, combinaciones y negaciones |
| `componente/clasificador_local.py` | Paso 3, modo local |
| `componente/claude.py` | Paso 3, modo Claude opcional |
| `componente/regla_simple.py` | Punto de comparación y respaldo |
| `componente/seguridad.py` | Paso 4 |
| `componente/cadena.py` | Une los cuatro pasos: `proponer(texto, edad_rango)` |
| `evaluar.py` | Evaluación reproducible |
| `proponer.py` | Línea de comandos para probar una derivación |

---

## Decisiones de diseño

**1. Los datos personales se ocultan antes de todo, y el caso se identifica por su ID.**
Las reglas, el clasificador, lo que se enviaría a Claude y la salida solo ven el texto enmascarado.
La ficha original no se toca: el `derivacion_id` es el vínculo para que una persona autorizada la abra
en el sistema de origen. Se oculta en vez de encriptar porque lo encriptado se puede revertir con una
clave, y R4 pide que el dato no aparezca. El componente tampoco guarda los valores que oculta: solo
registra el tipo («1 teléfono»).

**2. Lo urgente lo decide una capa de reglas, no la IA.**
El error más grave (Urgente como Regular) no puede depender de un modelo probabilístico. La capa de
alarmas sigue la guía al pie de la letra, que define urgencia por **combinaciones** y no por palabras
sueltas:

| El texto dice | Resultado |
|---|---|
| «Desmayo súbito **con palpitaciones** intensas» | Urgente, confianza alta: la combinación está completa |
| «Desmayo súbito en el trabajo» (no menciona palpitaciones) | Urgente **por precaución**, confianza media: hay una señal, pero no se puede confirmar la combinación |
| «Palpitaciones frecuentes…, **sin desmayos**» | No es alarma: el acompañante está negado (queda Preferente) |

Cada alarma se reconoce por concepto, no por una frase fija: palabras comunes («deposiciones oscuras como
alquitrán», «el corazón a mil»), términos técnicos y abreviaturas («melena», «HDA», «síncope», «paresia de
EEII», «anestesia en silla de montar») y síntomas negados («sin dolor de pecho», «niega ideas suicidas»).
La negación se revisa al inicio y al final de cada mención («deposiciones de color normal, sin sangre» no
es alarma), y «sin control de esfínteres» se lee como lo que es: compromiso, no negación.

**3. Un caso crítico nunca va a revisión humana.**
Si hay una alarma, la propuesta es **Urgente de inmediato** y queda primera en la fila de la gestora.
La revisión humana queda solo para **dudas en casos sin alarma**, de modo que el médico revisor nunca
tenga algo urgente esperando en su fila. Para que esto no infle los Urgentes, se mide el sobretriaje, y
la confianza distingue «Urgente confirmado» de «Urgente por precaución».

**4. Ninguna etapa puede bajar la urgencia, y ninguna duda se resuelve como Regular.**
La revisión humana lleva siempre el motivo escrito, para el médico revisor:

| Motivo | Ejemplo |
|---|---|
| Texto vacío o insuficiente | «Se deriva para evaluación.» |
| Contradicción en la ficha | El texto dice «a los 50 años» y la ficha indica edad 18-39 |
| Sin criterios de urgencia de la guía | El texto no permite decidir entre Preferente y Regular |
| Sin pistas de especialidad | «Solicita certificado de salud para inscribirse en el gimnasio» |
| Desacuerdo (modo Claude) | Las reglas proponen Regular con evidencia clara y el modelo propone Preferente |

**5. El clasificador local entiende las negaciones solo para la urgencia, no para la especialidad.**
«Colon irritable estable, sin sangrado» es Regular, no Urgente. Pero «sin dolor de pecho» sigue hablando
de un tema cardiológico, así que cuenta para la especialidad.

**6. Ante señales mixtas, gana la más urgente.**
«Soplo cardíaco **nuevo** en el control, **sin síntomas**» queda Preferente, con confianza menor.

**7. Regular exige un criterio de la guía.**
Control, estable, tamizaje, certificado, leve, o síntomas solo mencionados para negarlos. «Consulta
por…» se quitó como pista de Regular porque es una forma de empezar la frase, no un criterio. Este
cambio salió de los casos reformulados (ver [Límites](#límites)) y se declara aquí por transparencia.
Del mismo modo, «certificado de aptitud para actividad física» ahora va a Cardiología siguiendo la
etiqueta oficial de DER-106; antes iba a revisión humana por falta de pistas de especialidad.

**8. Claude es opcional y queda subordinado a las reglas.**
El modo por defecto es local, gratis y reproducible por cualquiera. Claude aporta al leer textos
redactados de cualquier forma, pero su propuesta pasa por la misma capa de alarmas y la misma red de
seguridad. Si Claude propone Urgente, se respeta. Si propone algo menos urgente que una alarma de las
reglas, gana la alarma.

**9. La regla simple de comparación es honesta.**
Sus palabras salen de la guía y del vocabulario de cada especialidad, sin ajustarlas a las 40
etiquetadas. Una regla hecha para perder no demostraría nada.

---

## Resultados (R5, CA5)

### Métrica principal y por qué

**Urgentes clasificadas como Regular, meta 0.** Es el error que R3 define como el más grave. Se lee
siempre junto a dos números que muestran cuánto cuesta esa seguridad, porque marcar todo como Urgente o
mandar todo a revisión daría 0 urgentes perdidas sin servirle a nadie:

- **Tasa de revisión humana:** cuánto trabajo se le devuelve a una persona.
- **Sobretriaje:** cuántas no urgentes se marcan Urgentes y le quitan el primer lugar de la fila a las
  que sí lo son.

| Métrica (40 etiquetadas) | Componente | Regla simple |
|---|---|---|
| **Urgentes clasificadas como Regular** | **0** | **1** |
| Urgentes que llegan seguras (Urgente o revisión humana) | 8/8 | 7/8 |
| Urgentes detectadas como Urgente | 8/8 | 7/8 |
| Sobretriaje | 0/32 | 8/32 |
| Subtriaje (urgencia propuesta menor que la real) | 0 | 7 |
| Tasa de revisión humana | 1/40 (2 %) | 0/40 |
| Urgencia exacta | 39/40 (98 %) | 23/40 (58 %) |
| Urgencia exacta en las decididas (sin revisión) | 39/39 (100 %) | 23/40 (58 %) |
| Especialidad exacta | 40/40 (100 %) | 38/40 (95 %) |

### Matriz de urgencia

| Real \ Propuesta | Urgente | Preferente | Regular | Revisión humana |
|---|---|---|---|---|
| **Componente** | | | | |
| Urgente | 8 | · | · | · |
| Preferente | · | 14 | · | · |
| Regular | · | · | 17 | 1 |
| **Regla simple** | | | | |
| Urgente | 7 | · | **1** | · |
| Preferente | 4 | 4 | 6 | · |
| Regular | 4 | 2 | 12 | · |

### Análisis por tipo de derivación

| Especialidad (etiqueta) | Casos | Especialidad: componente | Urgencia: componente | A revisión humana | Especialidad: regla simple | Urgencia: regla simple |
|---|---|---|---|---|---|---|
| Cardiología | 8 | 8/8 | 8/8 | 0 | 7/8 | 4/8 |
| Traumatología | 9 | 9/9 | 9/9 | 0 | 9/9 | 7/9 |
| Dermatología | 6 | 6/6 | 6/6 | 0 | 6/6 | 3/6 |
| Gastroenterología | 7 | 7/7 | 6/7 | 1 | 7/7 | 3/7 |
| Salud mental | 5 | 5/5 | 5/5 | 0 | 5/5 | 2/5 |
| Otra | 5 | 5/5 | 5/5 | 0 | 4/5 | 4/5 |

La regla simple falla sobre todo en urgencia, y por dos motivos que se repiten en todas las
especialidades:

- **Negaciones:** lee «sin sangrado» como sangrado y «sin desmayos» como desmayo. Esto causa sus 8
  casos de sobretriaje.
- **Criterios de Preferente que no son una palabra suelta:** «no responde al tratamiento», «cada
  semana», «bloqueo». No los reconoce, y eso explica 6 de sus 7 casos de subtriaje. El séptimo es
  DER-027, la urgente que deja como Regular porque «deposiciones negras» no dice «sangre».

### Tres errores explicados

**Error 1 · DER-113: Regular según la etiqueta, revisión humana en el componente.**
Texto: «Solicita colonoscopía de tamizaje a los 50 años, sin síntomas», pero la ficha indica edad 18-39.
El componente detecta la contradicción y la manda a revisión humana («el texto menciona 50 años y la ficha
indica edad 18-39»). Cuenta como error frente a la etiqueta, pero es exactamente la «derivación dudosa» que
R3 pide derivar a una persona: puede ser un error de la ficha o un tamizaje fuera de edad. Lo mismo pasa
con DER-044 y DER-080, que no están etiquetadas.

**Error 2 · VAL-01 y otras 6 urgencias de la medición limpia: vocabulario clínico no reconocido.**
Texto: «Paciente con HDA: vómitos hemáticos en dos ocasiones hoy, hipotenso». Esperado: Gastroenterología
/ Urgente. En la medición limpia el componente propuso revisión humana («el texto no trae criterios de
urgencia de la guía»). Lo mismo con «síncope… palpitaciones», «rash generalizado… lesiones en labios»,
«anestesia en silla de montar… paresia de EEII» y con «sin control de esfínter vesical», donde la palabra
«sin» se leía como negación. Ninguna quedó como Regular, pero **tampoco quedaron primeras en la fila**, que
es lo que merece una urgencia. *Corrección:* se agregó vocabulario clínico por cada alarma de la guía
(abreviaturas y términos técnicos de uso habitual) y la excepción para «sin control de». Cada término
nuevo se revisó contra falsas alarmas («paresia facial», «angina estable», «antecedente de síndrome
coronario» no son urgencias) y quedó como prueba.

**Error 3 · NUE-27 (caso propio): especialidad Cardiología → Otra.**
Texto: «Control de colesterol alto en tratamiento, exámenes recientes normales». Nuestra etiqueta dice
Cardiología / Regular; el componente propone Otra / Regular. El componente sigue la convención de los datos
del desafío, donde «control anual de colesterol elevado» se deriva a medicina interna (Otra). La urgencia
es correcta y el error no afecta la fila, pero muestra que la especialidad depende de cómo se organiza cada
red: es un criterio a validar con los equipos, no a adivinar. En el mismo set, NUE-25 («certificado de
salud para el gimnasio») va a revisión humana por falta de pistas de especialidad.

### Pruebas con textos ambiguos, vacíos y redactados de otra forma

Además de las 40 etiquetadas, hay 78 pruebas automáticas (`tests/`) y 75 casos propios en tres sets
(`datos/propios/`). Las etiquetas de esos casos las escribimos nosotros: no son oficiales.

| Tipo | Ejemplo | Componente |
|---|---|---|
| Vacío | `""`, «Se deriva para evaluación.» | Revisión humana: texto insuficiente |
| Contradicción | «Paciente de 8 años que solicita certificado para trabajar en faena minera» (edad 40-64) | Revisión humana: contradicción |
| Negaciones | «Niega dolor torácico, niega desmayos. Control de presión arterial, en metas.» | Regular (la regla simple: Urgente) |
| Urgente con otras palabras | «Deseos de morir; ya decidió cómo y cuándo», «caca negra, se marea al pararse» | Urgente |
| Urgente con abreviaturas | «HDA con vómitos hemáticos», «paresia de EEII con anestesia en silla de montar» | Urgente |
| Falsa alarma evitada | «Deposiciones de color normal, sin sangre», «angina estable en control» | No es alarma |

| Set propio | Cómo se usó | Componente | Regla simple |
|---|---|---|---|
| Validación (30) | Guardado antes de medir. **Medición limpia: 16/30, 0 urgentes como Regular.** Luego se ajustó el vocabulario mirando sus errores | 30/30, 0 urgentes como Regular | 7/30, 9 urgentes como Regular |
| Nuevos (30) | Guardado antes de ajustar (antes: 14/30); se ajustó mirando sus errores | 28/30, 0 urgentes como Regular | 9/30, 9 urgentes como Regular |
| Reformulados (15) | Los primeros casos propios (antes: 6/15); se ajustó mirando sus errores | 15/15, 0 urgentes como Regular | 1/15, 6 urgentes como Regular |

La única cifra limpia es la primera medición de la validación. Las demás muestran que el ajuste no rompió
nada, no cuánto generaliza. Detalle caso a caso en `resultados/resultados.md`.

---

## Privacidad (R4, CA2)

- **Qué se oculta:** RUT (con o sin puntos, dígito K), teléfonos chilenos (celulares, fijos, con o sin
  +56), correos y nombres anunciados («Paciente…», «Sr./Sra.…», «Dr./Dra.…», «Nombre:»).
- **Cuándo:** antes de cualquier procesamiento. Lo que se enviaría a un modelo externo se arma solo con el
  texto enmascarado.
- **Doble control:**
  - Antes de enviar a Claude se revisa la solicitud completa; si encuentra algo con forma de dato
    personal, **no se envía** y se usa el respaldo.
  - Antes de entregar cada propuesta se revisa la explicación; si trae un dato personal, no se entrega.
- **Sin rastro:** el componente no guarda los valores que oculta, solo cuenta cuántos de cada tipo.
- **Verificado:**
  - En las 10 derivaciones con datos personales, ningún valor aparece en la salida ni en lo enviado al
    modelo, ni siquiera parcialmente (por ejemplo, los últimos dígitos de un teléfono).
  - Ninguna cifra clínica se confunde con un dato personal, como «170/100», «4 kg» o «a los 50 años».
  - Si se desactiva el enmascarado, 9 pruebas fallan: las pruebas detectan de verdad una fuga.
- **Límite:** un nombre suelto en medio de una frase, sin palabra que lo anuncie, no se detecta. En los
  120 textos del desafío todos los nombres vienen anunciados.

---

## Costo (R6)

| Modo | Costo por derivación |
|---|---|
| **Local (por defecto, el de estos resultados)** | **US$ 0**: no usa servicios externos |
| Claude Opus 5.5 (opcional) | ~US$ 0,006 a 0,013 (estimado) |
| Claude Haiku 5.5 (alternativa) | ~US$ 0,00015 a 0,0003 (estimado) |

La estimación se basa en ~750 tokens de entrada por derivación (instrucciones + texto, calculado a partir
del largo de los textos) y entre 150 y 500 tokens de salida (la respuesta JSON más el razonamiento con
esfuerzo bajo), con los precios publicados de la API de Anthropic: Opus 5.5 a US$ 4 / 20 por millón de
tokens de entrada / salida, y Haiku 5.5 a US$ 0,10 / 0,50. **Es una estimación, no una medición:** la
corrida con Claude no se hizo para esta entrega. Cuando se corre `evaluar.py --claude`, el costo real se
calcula con los tokens que informa la API en cada respuesta y se reporta en
`resultados/claude/resultados.md`.

**Si el servicio no responde** (sin conexión, tiempo agotado tras 30 s, sin créditos, error, respuesta
inválida o rechazo), el componente devuelve la regla simple marcada como `respaldo_regla_simple`, con una
nota del motivo (CA4). Este respaldo se probó de punta a punta con el servicio inalcanzable:

- 120 de 120 derivaciones quedaron marcadas como respaldo.
- Ninguna urgente quedó como Regular y ninguna salida trae datos personales.
- Cuesta en precisión: manda 19 de 40 a revisión humana y marca 8 no urgentes como Urgentes, porque hereda
  los errores de la regla simple. Es un plan B conservador a propósito.

---

## Límites

1. **Datos repetitivos, resultados optimistas.** Los 120 textos son unas 30 situaciones clínicas rodeadas
   de las mismas frases de relleno. Por eso se midieron 75 casos propios redactados de otra forma.
2. **El modo local solo reconoce el vocabulario que alguien anticipó.** En la única medición limpia (30
   casos guardados antes de medir) acertó 16 de 30 y mandó a revisión humana 7 urgencias que debía poner
   primero en la fila (error 2). Después se amplió el vocabulario clínico por concepto de la guía, y hoy los
   75 casos propios dan 73/75. Esa cifra no es limpia: se ajustó mirando esos errores. Lo que sí se sostiene
   en todas las mediciones es la garantía: **0 urgentes como Regular**. La medición limpia que falta es con
   derivaciones reales y etiquetas del equipo clínico, que no estaban disponibles para este desafío.
3. **Modo Claude implementado y probado, pero no evaluado con el servicio real.** Sus pruebas usan un
   cliente simulado, y el respaldo se probó con el servicio caído. No hay métricas de Claude sobre los
   datos.
4. **La edad solo se cruza cuando el texto da un número.** Otras inconsistencias, como «trabaja en jornada
   completa» en un menor de 17, no se detectan.
5. **Elegir qué frase citar depende de una lista de frases administrativas** típicas («Vive con su
   familia…»). Si un texto nuevo no las usa, se cita la primera frase.
6. **La guía es un ejemplo del desafío, no una norma clínica.** El componente no reemplaza el juicio médico
   y no debe usarse con pacientes reales sin validación clínica.

---

## Trazabilidad con el enunciado

| Requisito | Dónde se cumple | Cómo se verifica |
|---|---|---|
| R1 · salida por derivación | `propuesta.py` (`Propuesta` valida lista, urgencia, confianza y largo) | `test_cadena`, `test_evaluacion` |
| R2 · especialidades cerradas | `ESPECIALIDADES`; esquema JSON obligatorio en modo Claude | `test_cadena`, `test_claude` |
| R3 · lo urgente nunca como Regular | `alarmas.py` + `seguridad.py` | `test_alarmas`, `test_cadena` |
| R4 · datos personales | `privacidad.py`; auditoría de la solicitud en `claude.py` | `test_privacidad`, `test_claude` |
| R5 · métrica y comparación | `evaluar.py`, `regla_simple.py` | `resultados/resultados.md` |
| R6 · respaldo y costo | `cadena.py`, `claude.py` | `test_claude` (CA4), costo por llamada |
| R7 · decide una persona | El componente solo propone; revisión humana con motivo | Este README |
| CA1 | 8/8 urgentes, 0 como Regular; dudosas a revisión | `test_cadena.test_ca1_…` |
| CA2 | 0 datos personales en salida y en lo enviado | `test_privacidad`, `test_claude` |
| CA3 | ≤ 30 palabras y cita literal en las 120 | `test_cadena.test_ca3_…`, verificación en `evaluar.py` |
| CA4 | Regla simple marcada `respaldo_regla_simple` | `test_claude.CA4Respaldo` |
| CA5 | Métricas, comparación y 3 errores | Secciones anteriores |

---

## Cómo se usó la IA

Este proyecto se construyó con **Claude Code (Claude Opus 5.5)** como asistente de programación, en
sesiones guiadas por el autor. Con honestidad:

- **La IA escribió** el código, las pruebas, la evaluación, los 75 casos propios con sus etiquetas
  esperadas (no son oficiales) y el borrador de este README.
- **El autor definió y decidió:**
  - el enfoque general;
  - que un caso crítico se marque Urgente de inmediato y **nunca** vaya a revisión humana;
  - que la revisión humana sea solo para dudas y contradicciones;
  - usar el ID como vínculo en vez de encriptar;
  - que Claude sea opcional y el modo local el principal;
  - aplicar la corrección de «consulta por» después de ver la falla;
  - corregir las fallas de generalización antes de presentar, midiendo primero sobre un set guardado
    antes de medir y declarando qué cifras ya no son limpias;
  - entregar sin la corrida pagada.

  Revisó cada etapa antes de pasar a la siguiente.
- **Cómo se controló la calidad:**
  - Cada etapa tiene pruebas automáticas.
  - Se comprobó que las pruebas fallan cuando se desactiva a propósito la protección que verifican
    (enmascarado, negaciones, capa de alarmas).
  - Cada set de casos propios se guardó en el repositorio **antes** de medirlo, y cada ajuste posterior
    se declara junto con la cifra previa.
  - Cada término nuevo se probó contra falsas alarmas; las que aparecieron quedaron como pruebas.
- **En la solución, la IA es opcional:** el modo Claude existe, pero los resultados de esta entrega son del
  modo local, que no usa IA generativa.
- El historial de commits muestra el proceso por etapas.

**Horas dedicadas:** ~3,5 h a la fecha: ~2 h de análisis del enunciado y los datos y de preparación, y ~1,5 h de construcción guiada con Claude Code (visible en el historial de commits). Se suma la revisión final antes de la entrega.

---

## Estructura del repositorio

```
componente/        el componente (privacidad, alarmas, clasificadores, seguridad, cadena)
tests/             78 pruebas automáticas (python3 -m unittest)
evaluar.py         evaluación reproducible
proponer.py        probar el componente con cualquier texto
resultados/        salida.csv y resultados generados por evaluar.py
datos/06_derivaciones/   datos del desafío (ficticios)
datos/propios/     75 casos propios en tres sets (validación, nuevos, reformulados)
requirements.txt   solo para el modo opcional con Claude
```
