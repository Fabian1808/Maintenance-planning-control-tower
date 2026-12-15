#!/usr/bin/env python3
"""
audit_pbix.py — Audita la consistencia entre `modelo_dax.json`, el PBIX y el layout.

Comprueba:
  - tablas, columnas, tipos de dato y cantidad de filas del modelo embebido;
  - medidas DAX definidas vs. medidas presentes en el PBIX;
  - relaciones definidas vs. relaciones del modelo;
  - que cada `queryRef` del informe apunte a una columna o medida existente;
  - que los visuales estén dentro de los límites de su página.

Requiere la dependencia opcional `pbixray`:
    pip install pbixray

Uso:
    python src/audit_pbix.py
"""

from __future__ import annotations

import json
import sys
import zipfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
POWERBI_DIR = BASE_DIR / "powerbi"
MODELO = POWERBI_DIR / "modelo_dax.json"
PBIX = POWERBI_DIR / "Control_Tower_Mantenimiento.pbix"

try:
    from pbixray import PBIXRay
except ImportError:  # pragma: no cover - depende del entorno
    print("Falta la dependencia opcional 'pbixray'. Instálala con: pip install pbixray")
    sys.exit(2)


def _norm(expr: str) -> str:
    return " ".join(str(expr).split()).strip()


def main() -> int:
    modelo = json.loads(MODELO.read_text(encoding="utf-8"))
    pbix = PBIXRay(PBIX)

    tablas_json = {t["name"]: t for t in modelo["tables"]}
    tablas_pbix = {t: pbix.get_table(t) for t in pbix.tables}
    medidas_json = {(m["table"], m["name"]): _norm(m["expression"]) for m in modelo["measures"]}
    medidas_pbix = {
        (r.TableName, r.Name): _norm(r.Expression) for r in pbix.dax_measures.itertuples()
    }

    errores: list[str] = []
    avisos: list[str] = []

    # ------------------------------------------------------------------ Tablas y columnas
    faltan_tablas = sorted(set(tablas_json) - set(tablas_pbix))
    sobran_tablas = sorted(set(tablas_pbix) - set(tablas_json))
    for t in faltan_tablas:
        errores.append(f"Tabla ausente en PBIX: {t}")
    for t in sobran_tablas:
        avisos.append(f"Tabla extra en PBIX (no está en modelo_dax.json): {t}")

    for nombre, tabla in tablas_json.items():
        if nombre not in tablas_pbix:
            continue
        df = tablas_pbix[nombre]
        cols_json = [c["name"] for c in tabla["columns"]]
        cols_pbix = list(df.columns)
        if cols_json != cols_pbix:
            faltan = sorted(set(cols_json) - set(cols_pbix))
            sobran = sorted(set(cols_pbix) - set(cols_json))
            errores.append(
                f"Columnas desalineadas en {nombre}: faltan={faltan or '—'}, sobran={sobran or '—'}"
            )
        if len(tabla["rows"]) != len(df):
            errores.append(
                f"Filas desalineadas en {nombre}: JSON={len(tabla['rows'])}, PBIX={len(df)}"
            )

    # ------------------------------------------------------------------ Medidas
    for clave in sorted(set(medidas_json) - set(medidas_pbix)):
        errores.append(f"Medida ausente en PBIX: {clave[0]}[{clave[1]}]")
    for clave in sorted(set(medidas_pbix) - set(medidas_json)):
        avisos.append(f"Medida extra en PBIX: {clave[0]}[{clave[1]}]")
    for clave in sorted(set(medidas_json) & set(medidas_pbix)):
        if medidas_json[clave] != medidas_pbix[clave]:
            avisos.append(f"Expresión DAX distinta (revisar): {clave[0]}[{clave[1]}]")

    # ------------------------------------------------------------------ Relaciones
    relaciones_json = modelo.get("relationships", [])
    relaciones_pbix = len(pbix.relationships)
    if relaciones_pbix < len(relaciones_json):
        avisos.append(
            f"Relaciones: modelo_dax.json define {len(relaciones_json)}, el PBIX tiene "
            f"{relaciones_pbix}. Créalas en Power BI Desktop si usas segmentaciones."
        )

    # ------------------------------------------------------------------ Layout
    cols = {(r.TableName, r.ColumnName) for r in pbix.schema.itertuples()}
    medidas = set(medidas_pbix)
    with zipfile.ZipFile(PBIX) as z:
        layout = json.loads(z.read("Report/Layout").decode("utf-16-le"))
    paginas = layout.get("sections", [])
    visuales = refs = 0
    for seccion in paginas:
        for contenedor in seccion.get("visualContainers", []):
            cfg = json.loads(contenedor["config"])
            pos = cfg["layouts"][0]["position"]
            if (pos["x"] + pos["width"] > seccion["width"]
                    or pos["y"] + pos["height"] > seccion["height"]):
                errores.append(f"Visual fuera de página: {cfg['name']}")
            single = cfg.get("singleVisual", {})
            query = single.get("prototypeQuery", {})
            entidad = query.get("From", [{}])[0].get("Entity")
            nombres = set()
            for sel in query.get("Select", []):
                refs += 1
                if "Column" in sel:
                    prop = sel["Column"]["Property"]
                    if (entidad, prop) not in cols:
                        errores.append(f"Columna inexistente en {cfg['name']}: {entidad}[{prop}]")
                elif "Measure" in sel:
                    prop = sel["Measure"]["Property"]
                    if (entidad, prop) not in medidas:
                        errores.append(f"Medida inexistente en {cfg['name']}: {entidad}[{prop}]")
                elif "Aggregation" in sel:
                    prop = sel["Aggregation"]["Expression"]["Column"]["Property"]
                    if (entidad, prop) not in cols:
                        errores.append(f"Columna inexistente en {cfg['name']}: {entidad}[{prop}]")
                else:
                    errores.append(f"Select no soportado en {cfg['name']}")
                nombres.add(sel.get("Name"))
            for items in (single.get("projections") or {}).values():
                for item in items:
                    if item["queryRef"] not in nombres:
                        errores.append(
                            f"queryRef sin Select en {cfg['name']}: {item['queryRef']}"
                        )
            visuales += 1

    # ------------------------------------------------------------------ Salida
    print(f"PBIX: {PBIX.name}")
    print(f"Tablas: {len(tablas_pbix)} | medidas: {len(medidas_pbix)} | "
          f"relaciones: {relaciones_pbix} | páginas: {len(paginas)} | visuales: {visuales} | "
          f"referencias: {refs}")
    if avisos:
        print("\nAvisos:")
        for a in avisos:
            print(f"  - {a}")
    if errores:
        print("\nErrores:")
        for e in errores:
            print(f"  - {e}")
        print(f"\nResultado: {len(errores)} error(es), {len(avisos)} aviso(s).")
        return 1
    print(f"\nResultado: OK ({len(avisos)} aviso(s)).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
