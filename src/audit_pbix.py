#!/usr/bin/env python3
"""
audit_pbix.py — Audita la consistencia entre `modelo_dax.json`, el PBIX y el informe.

Soporta los dos formatos de informe de Power BI:

  - **PBIR** (`Report/definition/...`), el formato que usa Power BI Desktop
    desde 2024 al guardar con metadatos mejorados;
  - **legacy** (`Report/Layout`), el formato clásico.

Comprueba:

  - que cada campo del informe exista en `modelo_dax.json` (tablas, columnas y medidas);
  - que los visuales estén dentro de los límites de su página;
  - que las páginas no tengan nombres duplicados;
  - si `pbixray` está disponible y puede leer el `DataModel`: tablas, columnas, filas,
    medidas y relaciones del modelo embebido.

`pbixray` es opcional: si no está instalado o no puede leer el `DataModel`,
la auditoría del informe continúa y solo se omite la comparación del modelo.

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


def _norm(expr: str) -> str:
    return " ".join(str(expr).split()).strip()


def _campo_pbir(field: dict) -> tuple[str, str, str] | None:
    """Devuelve (tipo, entidad, propiedad) de un campo PBIR."""
    for tipo in ("Column", "Measure"):
        if tipo in field:
            ref = field[tipo]
            entidad = ref.get("Expression", {}).get("SourceRef", {}).get("Entity")
            return tipo, entidad, ref.get("Property")
    if "Aggregation" in field:
        col = field["Aggregation"].get("Expression", {}).get("Column", {})
        entidad = col.get("Expression", {}).get("SourceRef", {}).get("Entity")
        return "Column", entidad, col.get("Property")
    return None


def _leer_pbir(z: zipfile.ZipFile) -> list[dict]:
    """Devuelve páginas normalizadas desde el formato PBIR."""
    base = "Report/definition/pages/"
    meta = json.loads(z.read(base + "pages.json"))
    orden = meta.get("pageOrder") or sorted(
        n.split("/")[3] for n in z.namelist()
        if n.startswith(base) and n.endswith("/page.json")
    )
    paginas = []
    for nombre in orden:
        page = json.loads(z.read(f"{base}{nombre}/page.json"))
        prefijo = f"{base}{nombre}/visuals/"
        visuales = [
            json.loads(z.read(n)) for n in z.namelist()
            if n.startswith(prefijo) and n.endswith("/visual.json")
        ]
        paginas.append({
            "name": nombre,
            "displayName": page.get("displayName", nombre),
            "width": page.get("width", 1280),
            "height": page.get("height", 720),
            "visuals": visuales,
        })
    return paginas


def _leer_legacy(z: zipfile.ZipFile) -> list[dict]:
    """Devuelve páginas normalizadas desde `Report/Layout`."""
    layout = json.loads(z.read("Report/Layout").decode("utf-16-le"))
    paginas = []
    for seccion in layout.get("sections", []):
        visuales = []
        for contenedor in seccion.get("visualContainers", []):
            cfg = json.loads(contenedor["config"])
            visuales.append(cfg)
        paginas.append({
            "name": seccion.get("name"),
            "displayName": seccion.get("displayName", seccion.get("name")),
            "width": seccion.get("width", 1280),
            "height": seccion.get("height", 720),
            "visuals": visuales,
        })
    return paginas


def _auditar_informe(paginas: list[dict], tablas: dict[str, set[str]],
                     medidas: set[tuple[str, str]]) -> tuple[list[str], int, int]:
    """Valida páginas, posiciones y campos del informe."""
    errores: list[str] = []
    visuales = refs = 0

    nombres = [p["name"] for p in paginas]
    if len(nombres) != len(set(nombres)):
        errores.append("Nombres de página duplicados")

    for pagina in paginas:
        for visual in pagina["visuals"]:
            visuales += 1
            nombre = visual.get("name", "?")
            pos = visual.get("position", {})
            if (pos.get("x", 0) + pos.get("width", 0) > pagina["width"]
                    or pos.get("y", 0) + pos.get("height", 0) > pagina["height"]):
                errores.append(f"Visual fuera de página: {nombre}")

            # --- PBIR
            if "visual" in visual:
                query_state = (
                    visual.get("visual", {})
                    .get("query", {})
                    .get("queryState", {})
                )
                for rol, contenido in query_state.items():
                    for proyeccion in contenido.get("projections", []):
                        refs += 1
                        campo = _campo_pbir(proyeccion.get("field", {}))
                        if not campo:
                            errores.append(f"Campo no soportado en {nombre} ({rol})")
                            continue
                        tipo, entidad, prop = campo
                        if tipo == "Measure":
                            if (entidad, prop) not in medidas:
                                errores.append(
                                    f"Medida inexistente en {nombre}: {entidad}[{prop}]"
                                )
                        else:
                            if entidad not in tablas:
                                errores.append(f"Tabla inexistente en {nombre}: {entidad}")
                            elif prop not in tablas[entidad]:
                                errores.append(
                                    f"Columna inexistente en {nombre}: {entidad}[{prop}]"
                                )
                continue

            # --- legacy
            single = visual.get("singleVisual", {})
            query = single.get("prototypeQuery", {})
            entidad = query.get("From", [{}])[0].get("Entity")
            nombres_select = set()
            for sel in query.get("Select", []):
                refs += 1
                if "Column" in sel:
                    prop = sel["Column"]["Property"]
                    if entidad not in tablas or prop not in tablas[entidad]:
                        errores.append(f"Columna inexistente en {nombre}: {entidad}[{prop}]")
                elif "Measure" in sel:
                    prop = sel["Measure"]["Property"]
                    if (entidad, prop) not in medidas:
                        errores.append(f"Medida inexistente en {nombre}: {entidad}[{prop}]")
                elif "Aggregation" in sel:
                    prop = sel["Aggregation"]["Expression"]["Column"]["Property"]
                    if entidad not in tablas or prop not in tablas[entidad]:
                        errores.append(f"Columna inexistente en {nombre}: {entidad}[{prop}]")
                else:
                    errores.append(f"Select no soportado en {nombre}")
                nombres_select.add(sel.get("Name"))
            for items in (single.get("projections") or {}).values():
                for item in items:
                    if item["queryRef"] not in nombres_select:
                        errores.append(
                            f"queryRef sin Select en {nombre}: {item['queryRef']}"
                        )
    return errores, visuales, refs


def _auditar_modelo(modelo: dict, avisos: list[str]) -> list[str]:
    """Compara modelo_dax.json contra el DataModel embebido (requiere pbixray)."""
    errores: list[str] = []
    try:
        from pbixray import PBIXRay
    except ImportError:
        avisos.append("pbixray no está instalado: se omite la comparación del DataModel.")
        return errores

    try:
        pbix = PBIXRay(PBIX)
        tablas_pbix = {t: pbix.get_table(t) for t in pbix.tables}
        medidas_pbix = {
            (r.TableName, r.Name): _norm(r.Expression)
            for r in pbix.dax_measures.itertuples()
        }
    except Exception as exc:  # formato de compresión no soportado por pbixray
        avisos.append(
            f"pbixray no pudo leer el DataModel ({type(exc).__name__}): "
            "se omite la comparación de tablas, medidas y relaciones."
        )
        return errores

    tablas_json = {t["name"]: t for t in modelo["tables"]}
    medidas_json = {
        (m["table"], m["name"]): _norm(m["expression"]) for m in modelo["measures"]
    }

    for t in sorted(set(tablas_json) - set(tablas_pbix)):
        errores.append(f"Tabla ausente en PBIX: {t}")
    for t in sorted(set(tablas_pbix) - set(tablas_json)):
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
                f"Columnas desalineadas en {nombre}: faltan={faltan or '—'}, "
                f"sobran={sobran or '—'}"
            )
        if len(tabla["rows"]) != len(df):
            errores.append(
                f"Filas desalineadas en {nombre}: "
                f"JSON={len(tabla['rows'])}, PBIX={len(df)}"
            )

    for clave in sorted(set(medidas_json) - set(medidas_pbix)):
        errores.append(f"Medida ausente en PBIX: {clave[0]}[{clave[1]}]")
    for clave in sorted(set(medidas_pbix) - set(medidas_json)):
        avisos.append(f"Medida extra en PBIX: {clave[0]}[{clave[1]}]")
    for clave in sorted(set(medidas_json) & set(medidas_pbix)):
        if medidas_json[clave] != medidas_pbix[clave]:
            avisos.append(f"Expresión DAX distinta (revisar): {clave[0]}[{clave[1]}]")

    relaciones_json = modelo.get("relationships", [])
    relaciones_pbix = len(pbix.relationships)
    if relaciones_pbix < len(relaciones_json):
        avisos.append(
            f"Relaciones: modelo_dax.json define {len(relaciones_json)}, "
            f"el PBIX tiene {relaciones_pbix}. Créalas en Power BI Desktop si usas "
            "segmentaciones."
        )
    return errores


def main() -> int:
    modelo = json.loads(MODELO.read_text(encoding="utf-8"))
    tablas = {
        t["name"]: {c["name"] for c in t["columns"]} for t in modelo["tables"]
    }
    medidas = {(m["table"], m["name"]) for m in modelo["measures"]}

    avisos: list[str] = []
    with zipfile.ZipFile(PBIX) as z:
        nombres = set(z.namelist())
        if "Report/definition/pages/pages.json" in nombres:
            formato = "PBIR"
            paginas = _leer_pbir(z)
        elif "Report/Layout" in nombres:
            formato = "legacy"
            paginas = _leer_legacy(z)
        else:
            print("No se encontró un informe reconocible dentro del PBIX.")
            return 1

    errores, visuales, refs = _auditar_informe(paginas, tablas, medidas)
    errores += _auditar_modelo(modelo, avisos)

    print(f"PBIX: {PBIX.name}")
    print(
        f"Formato: {formato} | páginas: {len(paginas)} | visuales: {visuales} | "
        f"referencias: {refs}"
    )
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
