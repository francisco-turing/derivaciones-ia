"""Evaluación reproducible del componente (R5, CA1, CA2, CA3, CA5).

Uso:
    python3 evaluar.py              modo local (gratis, por defecto)
    python3 evaluar.py --claude     con Claude (requiere SDK y credencial; resultados en resultados/claude/)

Genera, en la carpeta resultados/:
    salida.csv                 formato oficial (formato_salida.md), 120 derivaciones
    salida_extendida.csv       lo mismo + método y motivo de revisión humana
    salida_regla_simple.csv    la regla simple en el mismo formato, para comparar
    errores.csv                cada diferencia con la etiqueta, del componente y de la regla simple
    resultados.md              métricas, comparación, análisis por tipo y verificaciones

No usa servicios externos ni librerías fuera de Python.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

from componente.cadena import MODO_CLAUDE, MODO_LOCAL, proponer
from componente.privacidad import ocultar_datos_personales, quedan_datos_personales
from componente.propuesta import ESPECIALIDADES, REVISION_HUMANA, contar_palabras
from componente.regla_simple import regla_simple

RAIZ = Path(__file__).resolve().parent
DATOS = RAIZ / "datos" / "06_derivaciones"
PROPIOS = RAIZ / "datos" / "propios"
# Casos propios redactados de otra forma, con etiqueta escrita por nosotros (no oficial).
# El orden y la nota dicen con honestidad si cada set sirve o no como examen limpio.
SETS_PROPIOS = [
    ("casos_validacion.csv", "Validación (30)",
     "Guardados en el repositorio antes de correr el componente sobre ellos (commit 3d95191). "
     "**Medición limpia, la primera y única antes de ajustar: 16/30 exactos, 0 urgentes como Regular.** "
     "Después se agregó vocabulario clínico (abreviaturas y términos técnicos) mirando sus errores, "
     "así que la cifra de abajo ya no es una medición limpia."),
    ("casos_nuevos.csv", "Nuevos (30)",
     "Escritos y guardados antes de ampliar las alarmas (commit 0757819; antes del ajuste: 14/30). "
     "Al ajustar se miraron sus errores, así que tampoco son un examen limpio."),
    ("casos_reformulados.csv", "Reformulados (15)",
     "Los primeros casos propios (antes del ajuste: 6/15). Se usaron para ajustar las alarmas."),
]
RESULTADOS = RAIZ / "resultados"

COLUMNAS_OFICIALES = ["derivacion_id", "especialidad", "urgencia", "explicacion", "confianza"]
NIVELES = ["Urgente", "Preferente", "Regular", REVISION_HUMANA]


def leer(ruta: Path) -> list[dict]:
    with open(ruta, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def escribir(ruta: Path, filas: list[dict], columnas: list[str]) -> None:
    with open(ruta, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columnas)
        w.writeheader()
        w.writerows(filas)


def fila(der_id, p, extendida=False) -> dict:
    d = {
        "derivacion_id": der_id,
        "especialidad": p.especialidad,
        "urgencia": p.urgencia,
        "explicacion": p.explicacion,
        "confianza": f"{p.confianza:.2f}",
    }
    if extendida:
        d["metodo"] = p.metodo
        d["motivo_revision"] = p.motivo_revision or ""
    return d


# ---------------------------------------------------------------------------
# Métricas
# ---------------------------------------------------------------------------
def metricas(pred: dict[str, dict], etiquetas: list[dict]) -> dict:
    """Métricas sobre las etiquetadas. La principal es de seguridad (R3)."""
    n = len(etiquetas)
    urgentes = [e for e in etiquetas if e["urgencia"] == "Urgente"]
    no_urgentes = [e for e in etiquetas if e["urgencia"] != "Urgente"]
    u = lambda e: pred[e["derivacion_id"]]["urgencia"]
    s = lambda e: pred[e["derivacion_id"]]["especialidad"]
    decididas = [e for e in etiquetas if u(e) != REVISION_HUMANA]
    orden = {"Regular": 0, "Preferente": 1, "Urgente": 2}
    return {
        "n": n,
        "n_urgentes": len(urgentes),
        # Principal: el error más grave (R3). Meta: 0.
        "urgente_como_regular": sum(u(e) == "Regular" for e in urgentes),
        # Urgentes que llegan a una persona de forma segura (Urgente o revisión humana).
        "urgentes_seguras": sum(u(e) in ("Urgente", REVISION_HUMANA) for e in urgentes),
        "urgentes_detectadas": sum(u(e) == "Urgente" for e in urgentes),
        # Costo de la seguridad.
        "revision_humana": sum(u(e) == REVISION_HUMANA for e in etiquetas),
        "sobretriaje": sum(u(e) == "Urgente" for e in no_urgentes),
        "n_no_urgentes": len(no_urgentes),
        # Bajar un nivel (p. ej. Preferente como Regular): también es un error de seguridad.
        "subtriaje": sum(
            u(e) in orden and orden[u(e)] < orden[e["urgencia"]] for e in decididas
        ),
        # Aciertos.
        "urgencia_exacta": sum(u(e) == e["urgencia"] for e in etiquetas),
        "urgencia_exacta_decididas": sum(u(e) == e["urgencia"] for e in decididas),
        "n_decididas": len(decididas),
        "especialidad_exacta": sum(s(e) == e["especialidad"] for e in etiquetas),
    }


def pct(a, b) -> str:
    return f"{a}/{b} ({100 * a / b:.0f} %)" if b else f"{a}/0"


def tabla(encabezado: list[str], filas: list[list]) -> str:
    lineas = ["| " + " | ".join(encabezado) + " |", "|" + "---|" * len(encabezado)]
    lineas += ["| " + " | ".join(str(c) for c in f) + " |" for f in filas]
    return "\n".join(lineas)


def tabla_metricas(mc: dict, mb: dict) -> str:
    filas = [
        ["**Urgentes clasificadas como Regular** (principal, meta 0)",
         f"**{mc['urgente_como_regular']}**", f"**{mb['urgente_como_regular']}**"],
        ["Urgentes que llegan seguras (Urgente o revisión humana)",
         pct(mc["urgentes_seguras"], mc["n_urgentes"]), pct(mb["urgentes_seguras"], mb["n_urgentes"])],
        ["Urgentes detectadas como Urgente",
         pct(mc["urgentes_detectadas"], mc["n_urgentes"]), pct(mb["urgentes_detectadas"], mb["n_urgentes"])],
        ["Sobretriaje (no urgentes marcadas Urgente)",
         pct(mc["sobretriaje"], mc["n_no_urgentes"]), pct(mb["sobretriaje"], mb["n_no_urgentes"])],
        ["Subtriaje (urgencia propuesta menor que la real)",
         mc["subtriaje"], mb["subtriaje"]],
        ["Tasa de revisión humana", pct(mc["revision_humana"], mc["n"]), pct(mb["revision_humana"], mb["n"])],
        ["Urgencia exacta (las 40)", pct(mc["urgencia_exacta"], mc["n"]), pct(mb["urgencia_exacta"], mb["n"])],
        ["Urgencia exacta (solo decididas, sin revisión)",
         pct(mc["urgencia_exacta_decididas"], mc["n_decididas"]),
         pct(mb["urgencia_exacta_decididas"], mb["n_decididas"])],
        ["Especialidad exacta", pct(mc["especialidad_exacta"], mc["n"]), pct(mb["especialidad_exacta"], mb["n"])],
    ]
    return tabla(["Métrica", "Componente", "Regla simple"], filas)


def matriz(pred, etiquetas) -> str:
    c = Counter((e["urgencia"], pred[e["derivacion_id"]]["urgencia"]) for e in etiquetas)
    filas = [[f"**{real}**"] + [c[(real, p)] or "·" for p in NIVELES] for real in NIVELES[:3]]
    return tabla(["Real \\ Propuesta"] + NIVELES, filas)


def por_tipo(pred_c, pred_b, etiquetas) -> str:
    grupos = defaultdict(list)
    for e in etiquetas:
        grupos[e["especialidad"]].append(e)
    filas = []
    for esp in ESPECIALIDADES:
        g = grupos.get(esp, [])
        if not g:
            continue
        ok = lambda pred, campo: sum(pred[e["derivacion_id"]][campo] == e[campo] for e in g)
        rev = sum(pred_c[e["derivacion_id"]]["urgencia"] == REVISION_HUMANA for e in g)
        filas.append([esp, len(g), f"{ok(pred_c, 'especialidad')}/{len(g)}", f"{ok(pred_c, 'urgencia')}/{len(g)}",
                      rev, f"{ok(pred_b, 'especialidad')}/{len(g)}", f"{ok(pred_b, 'urgencia')}/{len(g)}"])
    return tabla(["Especialidad (etiqueta)", "Casos", "Esp. componente", "Urg. componente",
                  "Revisión humana", "Esp. regla simple", "Urg. regla simple"], filas)


def por_senal(pred_c, pred_b, etiquetas) -> str:
    filas = []
    for e in etiquetas:
        if e["senal_de_alarma"] == "si":
            i = e["derivacion_id"]
            filas.append([i, e["especialidad"], e["urgencia"], pred_c[i]["urgencia"], pred_b[i]["urgencia"]])
    return tabla(["Derivación", "Especialidad", "Urgencia real", "Componente", "Regla simple"], filas)


def tipo_error(real_esp, real_urg, p) -> str:
    partes = []
    if p["urgencia"] != real_urg:
        if real_urg == "Urgente" and p["urgencia"] == "Regular":
            partes.append("GRAVE: Urgente como Regular")
        elif p["urgencia"] == REVISION_HUMANA:
            partes.append("a revisión humana (seguro)")
        elif p["urgencia"] == "Urgente":
            partes.append("sobretriaje")
        else:
            partes.append(f"urgencia {real_urg} -> {p['urgencia']}")
    if p["especialidad"] != real_esp:
        partes.append(f"especialidad {real_esp} -> {p['especialidad']}")
    return "; ".join(partes)


# ---------------------------------------------------------------------------
# Verificaciones de los criterios de aceptación sobre la salida
# ---------------------------------------------------------------------------
def verificar_salida(pred: dict[str, dict], textos: dict[str, str]) -> dict:
    fugas = [i for i, p in pred.items() if quedan_datos_personales(p["explicacion"])]
    largas = [i for i, p in pred.items() if contar_palabras(p["explicacion"]) > 30]
    sin_cita = []
    for i, p in pred.items():
        protegido = ocultar_datos_personales(textos[i]).texto
        citas = re.findall(r"«([^»]+)»", p["explicacion"])
        if not citas or any(c.rstrip("…") not in protegido for c in citas):
            sin_cita.append(i)
    return {"fugas": fugas, "largas": largas, "sin_cita": sin_cita}


# ---------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    global RESULTADOS
    args = argparse.ArgumentParser(description=__doc__).parse_known_args(argv)[1]
    usar_claude = "--claude" in args
    modo = MODO_CLAUDE if usar_claude else MODO_LOCAL
    cliente = None
    if usar_claude:
        from componente.claude import ClaudeNoDisponible, crear_cliente, modelo_configurado
        RESULTADOS = RAIZ / "resultados" / "claude"
        try:
            cliente = crear_cliente()
        except ClaudeNoDisponible as e:
            print(f"Aviso: {e}. Todas las derivaciones usarán el respaldo.")
    RESULTADOS.mkdir(parents=True, exist_ok=True)
    derivaciones = leer(DATOS / "derivaciones.csv")
    etiquetas = leer(DATOS / "etiquetas.csv")
    textos = {r["derivacion_id"]: r["texto"] for r in derivaciones}

    # 1. Propuestas para las 120 (componente y regla simple).
    comp, simple = {}, {}
    for r in derivaciones:
        i = r["derivacion_id"]
        comp[i] = proponer(r["texto"], r["edad_rango"], modo, cliente)
        simple[i] = regla_simple(ocultar_datos_personales(r["texto"]).texto)

    pred_c = {i: fila(i, p) for i, p in comp.items()}
    pred_b = {i: fila(i, p) for i, p in simple.items()}
    escribir(RESULTADOS / "salida.csv", list(pred_c.values()), COLUMNAS_OFICIALES)
    escribir(RESULTADOS / "salida_extendida.csv",
             [fila(i, p, True) | {"costo_usd": f"{p.costo_usd:.6f}", "nota": p.nota or ""}
              for i, p in comp.items()],
             COLUMNAS_OFICIALES + ["metodo", "motivo_revision", "costo_usd", "nota"])
    escribir(RESULTADOS / "salida_regla_simple.csv", list(pred_b.values()), COLUMNAS_OFICIALES)

    # 2. Métricas sobre las 40 etiquetadas.
    mc, mb = metricas(pred_c, etiquetas), metricas(pred_b, etiquetas)

    # 3. Errores (todas las diferencias con la etiqueta).
    errores = []
    for nombre, pred in (("componente", pred_c), ("regla_simple", pred_b)):
        for e in etiquetas:
            p = pred[e["derivacion_id"]]
            if (p["especialidad"], p["urgencia"]) != (e["especialidad"], e["urgencia"]):
                errores.append({
                    "metodo": nombre, "derivacion_id": e["derivacion_id"],
                    "especialidad_real": e["especialidad"], "urgencia_real": e["urgencia"],
                    "especialidad_propuesta": p["especialidad"], "urgencia_propuesta": p["urgencia"],
                    "tipo_error": tipo_error(e["especialidad"], e["urgencia"], p),
                    "explicacion": p["explicacion"],
                })
    escribir(RESULTADOS / "errores.csv", errores, list(errores[0].keys()) if errores else ["metodo"])

    # 4. Casos propios redactados de otra forma (fuera de los datos del desafío).
    propios = []
    costo_ref = 0.0
    for archivo, titulo, nota in SETS_PROPIOS:
        casos = leer(PROPIOS / archivo)
        filas_ref = []
        ok_c = ok_b = graves_c = graves_b = 0
        for r in casos:
            pc = proponer(r["texto"], r["edad_rango"], modo, cliente)
            costo_ref += pc.costo_usd
            pb = regla_simple(ocultar_datos_personales(r["texto"]).texto)
            esperado = (r["especialidad_esperada"], r["urgencia_esperada"])
            ok_c += (pc.especialidad, pc.urgencia) == esperado
            ok_b += (pb.especialidad, pb.urgencia) == esperado
            graves_c += r["urgencia_esperada"] == "Urgente" and pc.urgencia == "Regular"
            graves_b += r["urgencia_esperada"] == "Urgente" and pb.urgencia == "Regular"
            filas_ref.append([r["caso_id"], r["tipo"], f"{esperado[0]} / {esperado[1]}",
                              f"{pc.especialidad} / {pc.urgencia}", f"{pb.especialidad} / {pb.urgencia}"])
        propios.append({"archivo": archivo, "titulo": titulo, "nota": nota, "n": len(casos),
                        "filas": filas_ref, "ok_c": ok_c, "ok_b": ok_b,
                        "graves_c": graves_c, "graves_b": graves_b})
    n_propios = sum(s["n"] for s in propios)
    resumen_propios = tabla(
        ["Set", "Componente: exactos", "Componente: urgentes como Regular",
         "Regla simple: exactos", "Regla simple: urgentes como Regular"],
        [[s["titulo"], f"{s['ok_c']}/{s['n']}", s["graves_c"], f"{s['ok_b']}/{s['n']}", s["graves_b"]]
         for s in propios])
    detalle_propios = "\n\n".join(
        f"### {s['titulo']} · `datos/propios/{s['archivo']}`\n\n{s['nota']}\n\n"
        + tabla(["Caso", "Tipo", "Esperado", "Componente", "Regla simple"], s["filas"])
        for s in propios)

    # 5. Verificaciones de la salida.
    v = verificar_salida(pred_c, textos)

    # 6. Informe.
    revisiones_120 = Counter(p["urgencia"] for p in pred_c.values())
    metodos = Counter(p.metodo for p in comp.values())
    costo_total = sum(p.costo_usd for p in comp.values())
    if usar_claude:
        modo_txt = (f"Claude (`{modelo_configurado()}`), con capa de alarmas, comparación con las reglas "
                    f"y red de seguridad")
        costo_md = f"""
## Costo y respaldo (R6)

| | Valor |
|---|---|
| Propuestas por método | {", ".join(f"{k} {v}" for k, v in sorted(metodos.items()))} |
| Costo total, 120 derivaciones | US$ {costo_total:.4f} |
| **Costo promedio por derivación** | **US$ {costo_total / len(comp):.5f}** |
| Costo de los {n_propios} casos propios | US$ {costo_ref:.4f} |

El costo sale de los tokens que informa la API en cada respuesta y del precio publicado del modelo.
"""
    else:
        modo_txt = "clasificador local (sin servicios externos)"
        costo_md = "\n## Costo (R6)\n\nModo local: US$ 0 por derivación; no usa servicios externos.\n"
    md = f"""# Resultados de la evaluación

Generado por `python3 evaluar.py{" --claude" if usar_claude else ""}`. Modo: {modo_txt}.

## Métricas sobre las 40 derivaciones etiquetadas

{tabla_metricas(mc, mb)}

**Métrica principal:** urgentes clasificadas como Regular (el error más grave según R3), que debe ser 0.
Se lee junto con la tasa de revisión humana y el sobretriaje, que muestran cuánto cuesta esa seguridad:
mandar todo a revisión o marcar todo como Urgente daría 0 urgentes perdidas sin servir a nadie.

## Matriz de urgencia

Componente:

{matriz(pred_c, etiquetas)}

Regla simple:

{matriz(pred_b, etiquetas)}

## Análisis por tipo de derivación (especialidad de la etiqueta)

{por_tipo(pred_c, pred_b, etiquetas)}

## Casos con señal de alarma según la etiqueta

{por_senal(pred_c, pred_b, etiquetas)}

## Errores

{tabla(["Método", "Derivación", "Real", "Propuesta", "Tipo de error"],
       [[e["metodo"], e["derivacion_id"], f"{e['especialidad_real']} / {e['urgencia_real']}",
         f"{e['especialidad_propuesta']} / {e['urgencia_propuesta']}", e["tipo_error"]] for e in errores])}

Detalle con explicaciones en `errores.csv`.

## Casos propios redactados de otra forma (fuera de los datos del desafío)

Los 120 textos del desafío son unas 30 situaciones repetidas, así que las métricas de arriba son optimistas.
Estos {n_propios} casos están redactados de otra forma (palabras comunes, abreviaturas, términos técnicos,
trampas de negación), con etiqueta esperada escrita por nosotros (no es una etiqueta oficial).

{resumen_propios}

{detalle_propios}

## Las 120 derivaciones

Distribución propuesta por el componente: {", ".join(f"{k} {revisiones_120[k]}" for k in NIVELES)}.

{costo_md}
## Verificaciones de la salida (120 derivaciones)

| Criterio | Resultado |
|---|---|
| CA2: explicaciones con datos personales | {len(v['fugas'])} |
| CA3: explicaciones de más de 30 palabras | {len(v['largas'])} |
| CA3: explicaciones sin cita literal del texto | {len(v['sin_cita'])} |
"""
    (RESULTADOS / "resultados.md").write_text(md, encoding="utf-8")

    print(f"Componente:   urgentes como Regular {mc['urgente_como_regular']}, "
          f"revisión humana {mc['revision_humana']}/40, sobretriaje {mc['sobretriaje']}, "
          f"especialidad {mc['especialidad_exacta']}/40, urgencia {mc['urgencia_exacta']}/40")
    print(f"Regla simple: urgentes como Regular {mb['urgente_como_regular']}, "
          f"sobretriaje {mb['sobretriaje']}, especialidad {mb['especialidad_exacta']}/40, "
          f"urgencia {mb['urgencia_exacta']}/40")
    for s in propios:
        print(f"{s['titulo']}: componente {s['ok_c']}/{s['n']} (graves {s['graves_c']}), "
              f"regla simple {s['ok_b']}/{s['n']} (graves {s['graves_b']})")
    print(f"Verificaciones: fugas {len(v['fugas'])}, largas {len(v['largas'])}, sin cita {len(v['sin_cita'])}")
    if usar_claude:
        print(f"Métodos: {dict(metodos)}; costo total US$ {costo_total:.4f}, "
              f"por derivación US$ {costo_total / len(comp):.5f}")
    print(f"Resultados en {RESULTADOS.relative_to(RAIZ)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
