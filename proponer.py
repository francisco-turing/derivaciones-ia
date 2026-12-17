"""Probar el componente con una derivación cualquiera (línea de comandos).

Uso:
    python3 proponer.py "Texto de la derivación" [--edad 40-64] [--claude]
    python3 proponer.py --id DER-027          una derivación de los datos del desafío
    python3 proponer.py                        modo interactivo: escribe textos, línea vacía para salir

Muestra la propuesta: especialidad, urgencia, explicación, confianza y, si
corresponde, el motivo de la revisión humana. También muestra qué datos
personales se ocultaron (solo el tipo, nunca el valor).
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from componente.cadena import MODO_CLAUDE, MODO_LOCAL, proponer
from componente.privacidad import ocultar_datos_personales
from componente.propuesta import METODO_ALARMA, REVISION_HUMANA

DATOS = Path(__file__).resolve().parent / "datos" / "06_derivaciones"
ICONO = {"Urgente": "🔴", "Preferente": "🟠", "Regular": "🟢", REVISION_HUMANA: "🟣"}


def mostrar(texto: str, edad: str | None, modo: str) -> None:
    protegido = ocultar_datos_personales(texto)
    p = proponer(texto, edad, modo)
    print()
    print(f"  {ICONO.get(p.urgencia, '')} Urgencia:     {p.urgencia}")
    print(f"     Especialidad: {p.especialidad}")
    print(f"     Explicación:  {p.explicacion}")
    print(f"     Confianza:    {p.confianza:.2f}")
    if p.motivo_revision and p.urgencia == REVISION_HUMANA:
        print(f"     Motivo de revisión: {p.motivo_revision}")
    metodo = "alarma (reglas de la guía)" if p.metodo == METODO_ALARMA else p.metodo
    print(f"     Método:       {metodo}" + (f"  ({p.nota})" if p.nota else ""))
    if p.costo_usd:
        print(f"     Costo:        US$ {p.costo_usd:.5f}")
    if protegido.ocultados:
        tipos = ", ".join(f"{n} {t}" for t, n in protegido.ocultados.items())
        print(f"     Datos personales ocultados: {tipos}")
    print()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Propone especialidad y urgencia para una derivación.")
    ap.add_argument("texto", nargs="?", help="texto de la derivación")
    ap.add_argument("--edad", help="rango de edad: 0-17, 18-39, 40-64 o 65+")
    ap.add_argument("--id", help="usar una derivación del desafío, p. ej. DER-027")
    ap.add_argument("--claude", action="store_true", help="usar Claude (opcional, pagado)")
    a = ap.parse_args(argv)
    modo = MODO_CLAUDE if a.claude else MODO_LOCAL

    if a.id:
        with open(DATOS / "derivaciones.csv", encoding="utf-8") as f:
            fila = next((r for r in csv.DictReader(f) if r["derivacion_id"] == a.id), None)
        if not fila:
            print(f"No existe {a.id}.")
            return 1
        # Se muestra el texto ya protegido: los datos personales no salen ni en pantalla (R4).
        texto_visible = ocultar_datos_personales(fila["texto"]).texto
        print(f"\n{a.id} (edad {fila['edad_rango']}): {texto_visible}")
        mostrar(fila["texto"], fila["edad_rango"], modo)
        return 0

    if a.texto is not None:
        mostrar(a.texto, a.edad, modo)
        return 0

    try:
        import readline  # noqa: F401  permite editar con las flechas en modo interactivo
    except ImportError:
        pass
    print("Escribe una derivación y presiona Enter. Para salir: línea vacía o Ctrl+C.")
    while True:
        try:
            texto = input("> ").replace("\x1b", "").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not texto:
            break
        mostrar(texto, a.edad, modo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
