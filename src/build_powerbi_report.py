#!/usr/bin/env python3
"""
build_powerbi_report.py — Construye el layout del tablero y lo inyecta en el PBIX.

El modelo semántico (`DataModel`) del archivo `powerbi/Control_Tower_Mantenimiento.pbix`
se mantiene intacto. Este script:

1. lee `powerbi/modelo_dax.json` para conocer tablas, columnas y medidas;
2. arma las seis páginas del tablero con `powerbi_layout.py`;
3. guarda una copia auditable en `powerbi/layout_reporte.json`;
4. reemplaza únicamente la entrada `Report/Layout` del PBIX.

> El PBIX debe estar en formato legacy (`Report/Layout`). Si Power BI Desktop lo
> guardó con el formato PBIR (`Report/definition/...`), el script se detiene para
> no dañar el informe: desactiva la opción *Almacenar informes con formato de
> metadatos mejorado (PBIR)* en Power BI Desktop, guarda una copia y vuelve a
> ejecutarlo.

Uso:
    python src/build_powerbi_report.py
    python src/build_powerbi_report.py --dry-run   # no modifica el PBIX
"""

from __future__ import annotations

import argparse
import json
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

from powerbi_layout import (
    AMBAR,
    AZUL,
    GRIS,
    GRIS_CLARO,
    ROJO,
    TEXTO,
    VERDE,
    build_layout,
    card,
    chart,
    inject_layout,
    page,
    scatter,
    table_visual,
    textbox,
)

BASE_DIR = Path(__file__).resolve().parents[1]
POWERBI_DIR = BASE_DIR / "powerbi"
MODELO = POWERBI_DIR / "modelo_dax.json"
PBIX = POWERBI_DIR / "Control_Tower_Mantenimiento.pbix"
LAYOUT_JSON = POWERBI_DIR / "layout_reporte.json"
BACKUP_DIR = POWERBI_DIR / "_backup"

FECHA_CORTE = "2026-12-13"


class Modelo:
    """Referencias válidas del modelo para evitar visuales con campos inexistentes."""

    def __init__(self, ruta: Path) -> None:
        data = json.loads(ruta.read_text(encoding="utf-8"))
        self.tablas = {t["name"]: {c["name"] for c in t["columns"]} for t in data["tables"]}
        self.medidas = {(m["table"], m["name"]) for m in data["measures"]}

    def col(self, tabla: str, columna: str) -> str:
        if tabla not in self.tablas:
            raise KeyError(f"Tabla inexistente en modelo_dax.json: {tabla}")
        if columna not in self.tablas[tabla]:
            raise KeyError(f"Columna inexistente: {tabla}[{columna}]")
        return columna

    def medida(self, tabla: str, medida: str) -> str:
        if (tabla, medida) not in self.medidas:
            raise KeyError(f"Medida inexistente: {tabla}[{medida}]")
        return medida


def v_card(modelo: Modelo, nombre: str, x: int, y: int, w: int, h: int,
           caption: str, medida: str, color: str = AZUL) -> dict:
    modelo.medida("kpi", medida)
    return card(nombre, x, y, w, h, "kpi", medida, caption, color=color)


def v_table(modelo: Modelo, nombre: str, x: int, y: int, w: int, h: int,
            tabla: str, columnas: list[str], caption: str,
            widths: dict[str, int] | None = None) -> dict:
    for c in columnas:
        modelo.col(tabla, c)
    return table_visual(nombre, x, y, w, h, tabla, columnas, caption, widths=widths)


def v_chart(modelo: Modelo, nombre: str, kind: str, x: int, y: int, w: int, h: int,
            tabla: str, categoria: str, valores: list[str], caption: str,
            valores_son_columnas: bool = True) -> dict:
    modelo.col(tabla, categoria)
    for v in valores:
        if valores_son_columnas:
            modelo.col(tabla, v)
        else:
            modelo.medida(tabla, v)
    return chart(nombre, kind, x, y, w, h, tabla, categoria, valores, caption,
                 values_are_columns=valores_son_columnas)


def v_scatter(modelo: Modelo, nombre: str, x: int, y: int, w: int, h: int,
              tabla: str, detalles: str, x_valor: str, y_valor: str,
              caption: str, tamano: str | None = None) -> dict:
    for c in [detalles, x_valor, y_valor] + ([tamano] if tamano else []):
        modelo.col(tabla, c)
    return scatter(nombre, x, y, w, h, tabla, detalles, x_valor, y_valor, caption, size_value=tamano)


def pagina(nombre: str, display: str, ordinal: int, subtitulo: str,
           contenido: list[dict]) -> dict:
    header = [
        textbox(f"{nombre}_titulo", 24, 12, 1100, 34, display, size=22, color=AZUL),
        textbox(f"{nombre}_subtitulo", 24, 46, 1180, 20, subtitulo, size=10, color=GRIS, bold=False),
    ]
    pie = textbox(
        f"{nombre}_pie", 24, 696, 1232, 16,
        f"Datos sintéticos · corte {FECHA_CORTE} · Maintenance Planning Control Tower",
        size=9, color=GRIS, bold=False,
    )
    return page(nombre, display, ordinal, header + contenido + [pie])


def fila_cards(modelo: Modelo, pagina_id: str, y: int, items: list[tuple[str, str, str]],
               ancho: int = 288) -> list[dict]:
    """items: [(caption, medida, color)] en una fila con separación de 16 px."""
    contenedores = []
    x = 24
    for i, (caption, medida, color) in enumerate(items):
        if x + ancho > 1256:  # salto de fila manteniendo el margen derecho
            x = 24
            y += 88 + 16
        contenedores.append(v_card(modelo, f"{pagina_id}_card_{i}", x, y, ancho, 88,
                                   caption, medida, color=color))
        x += ancho + 16
    return contenedores


def validar_layout(layout: dict, modelo: Modelo) -> None:
    """Verifica referencias, queryRefs y límites de página antes de inyectar."""
    nombres = [s["name"] for s in layout["sections"]]
    if len(nombres) != len(set(nombres)):
        raise ValueError("Nombres de página duplicados")
    visuales = refs = 0
    for seccion in layout["sections"]:
        for contenedor in seccion["visualContainers"]:
            cfg = json.loads(contenedor["config"])
            pos = cfg["layouts"][0]["position"]
            if (pos["x"] + pos["width"] > seccion["width"]
                    or pos["y"] + pos["height"] > seccion["height"]):
                raise ValueError(f"Visual fuera de página: {cfg['name']}")
            single = cfg.get("singleVisual", {})
            query = single.get("prototypeQuery", {})
            entidad = query.get("From", [{}])[0].get("Entity")
            nombres_select = set()
            for sel in query.get("Select", []):
                refs += 1
                if "Column" in sel:
                    modelo.col(entidad, sel["Column"]["Property"])
                elif "Measure" in sel:
                    modelo.medida(entidad, sel["Measure"]["Property"])
                elif "Aggregation" in sel:
                    modelo.col(entidad, sel["Aggregation"]["Expression"]["Column"]["Property"])
                else:
                    raise ValueError(f"Select no soportado en {cfg['name']}")
                nombres_select.add(sel["Name"])
            for items in (single.get("projections") or {}).values():
                for item in items:
                    if item["queryRef"] not in nombres_select:
                        raise ValueError(
                            f"queryRef sin Select en {cfg['name']}: {item['queryRef']}"
                        )
            visuales += 1
    print(f"Validación: {len(nombres)} páginas, {visuales} visuales, {refs} referencias OK")


def construir(modelo: Modelo) -> list[dict]:
    paginas: list[dict] = []

    # ------------------------------------------------------------------ 1. Resumen ejecutivo
    p1 = fila_cards(modelo, "resumen", 88, [
        ("CUMPLIMIENTO PROGRAMA 2026", "Cumplimiento Programa", AZUL),
        ("BACKLOG TOTAL", "Backlog Semanas", ROJO),
        ("CONCENTRACIÓN BAD ACTORS", "Bad Actors Share", AMBAR),
        ("DISPONIBILIDAD DE FLOTA", "Disponibilidad Flota", VERDE),
        ("REPUESTOS CRÍTICOS 90 D", "Repuestos Criticos 90d", ROJO),
        ("OPEX 2026 VAR. %", "OPEX Var %", AMBAR),
        ("CAPEX 2026 VAR. %", "CAPEX Var %", AMBAR),
        ("ÓRDENES BLOQUEADAS", "Ordenes Bloqueadas", ROJO),
    ])
    p1 += [
        v_table(modelo, "resumen_kpi_detalle", 24, 296, 600, 374, "kpi_texto",
                ["indicador", "valor_txt", "meta_txt", "estado", "detalle"],
                "Semáforo de indicadores",
                widths={"indicador": 190, "valor_txt": 70, "meta_txt": 60,
                        "estado": 80, "detalle": 190}),
        v_chart(modelo, "resumen_backlog_tipo", "barChart", 640, 296, 616, 180,
                "backlog_tipo", "tipo_mantenimiento", ["horas"],
                "Backlog por tipo (horas restantes)"),
        v_chart(modelo, "resumen_disp_tipo", "barChart", 640, 492, 616, 178,
                "confiabilidad_tipo", "tipo_equipo", ["disponibilidad_pct"],
                "Disponibilidad por tipo de equipo (%)"),
    ]
    paginas.append(pagina(
        "resumen", "1 · Resumen ejecutivo", 0,
        "Lectura gerencial: cumplimiento, backlog, confiabilidad, repuestos y presupuesto a la fecha de corte.",
        p1,
    ))

    # ------------------------------------------------------------------ 2. Cumplimiento semanal
    p2 = fila_cards(modelo, "cumplimiento", 88, [
        ("CUMPLIMIENTO 2026", "Cumplimiento Programa", AZUL),
        ("CUMPLIMIENTO 2025", "Cumplimiento 2025", VERDE),
        ("ÓRDENES PROGRAMADAS 2026", "Programadas 2026", AZUL),
        ("ÓRDENES NO EJECUTADAS 2026", "No Ejecutadas 2026", ROJO),
    ])
    p2 += [
        v_chart(modelo, "cumplimiento_evolucion", "lineChart", 24, 192, 760, 250,
                "cumplimiento_semanal", "etiqueta",
                ["cumplimiento_pct", "media_movil_pct", "meta_pct"],
                "Cumplimiento semanal vs. media móvil de 8 semanas y meta (%)"),
        v_chart(modelo, "cumplimiento_centro", "barChart", 800, 192, 456, 250,
                "cumplimiento_centro_2026", "nombre_centro", ["cumplimiento_pct"],
                "Cumplimiento 2026 por centro (%)"),
        v_chart(modelo, "cumplimiento_causas", "barChart", 24, 458, 600, 220,
                "causas_desviacion", "causa", ["ordenes"],
                "Causas de desviación (órdenes no ejecutadas)"),
        v_table(modelo, "cumplimiento_tabla", 640, 458, 616, 220,
                "cumplimiento_centro_2026",
                ["nombre_centro", "programadas", "ejecutadas", "cumplimiento_pct"],
                "Programa 2026 por centro",
                widths={"nombre_centro": 200, "programadas": 110,
                        "ejecutadas": 110, "cumplimiento_pct": 170}),
    ]
    paginas.append(pagina(
        "cumplimiento", "2 · Cumplimiento del programa", 1,
        "¿Se ejecutó lo programado en su semana? Evolución, centros y causas de desviación.",
        p2,
    ))

    # ------------------------------------------------------------------ 3. Backlog y bad actors
    p3 = fila_cards(modelo, "backlog", 88, [
        ("BACKLOG TOTAL", "Backlog Semanas", ROJO),
        ("HORAS DE BACKLOG", "Backlog Horas", ROJO),
        ("BACKLOG CORRECTIVO", "Backlog Correctivo Semanas", AMBAR),
        ("ÓRDENES BLOQUEADAS", "Ordenes Bloqueadas", AMBAR),
    ])
    p3 += [
        v_chart(modelo, "backlog_donut", "donutChart", 24, 192, 380, 250,
                "backlog_tipo", "tipo_mantenimiento", ["horas"],
                "Distribución del backlog (horas)"),
        v_chart(modelo, "backlog_centro", "barChart", 416, 192, 840, 250,
                "backlog_centro", "nombre_centro",
                ["horas_correctivo", "horas_planificadas"],
                "Backlog por centro: correctivo vs. planificado (horas)"),
        v_chart(modelo, "backlog_bad_actors", "barChart", 24, 458, 500, 220,
                "bad_actors_top9", "codigo", ["horas_backlog"],
                "Top 9 bad actors (horas de backlog correctivo)"),
        v_table(modelo, "backlog_tabla", 540, 458, 716, 220,
                "bad_actors_top9",
                ["ranking", "codigo", "tipo_equipo", "horas_backlog",
                 "participacion_pct", "acumulado_pct"],
                "Pareto de bad actors",
                widths={"ranking": 60, "codigo": 90, "tipo_equipo": 160,
                        "horas_backlog": 120, "participacion_pct": 140,
                        "acumulado_pct": 140}),
    ]
    paginas.append(pagina(
        "backlog", "3 · Backlog y bad actors", 2,
        "La cartera abierta en semanas-hombre y el Pareto que concentra el trabajo correctivo.",
        p3,
    ))

    # ------------------------------------------------------------------ 4. Confiabilidad
    p4 = fila_cards(modelo, "confiabilidad", 88, [
        ("DISPONIBILIDAD DE FLOTA", "Disponibilidad Flota", VERDE),
        ("MTBF GLOBAL (H)", "MTBF Global", AZUL),
        ("MTTR GLOBAL (H)", "MTTR Global", AMBAR),
        ("EQUIPOS BAJO META", "Equipos Bajo Meta", ROJO),
        ("HORAS DE PARADA", "Horas Parada", ROJO),
    ], ancho=232)
    p4 += [
        v_chart(modelo, "confiabilidad_tipo", "barChart", 24, 192, 600, 250,
                "confiabilidad_tipo", "tipo_equipo", ["disponibilidad_pct"],
                "Disponibilidad por tipo de equipo (%)"),
        v_scatter(modelo, "confiabilidad_scatter", 640, 192, 616, 250,
                  "confiabilidad_equipo", "codigo", "mtbf_h", "mttr_h",
                  "MTBF vs. MTTR por equipo (tamaño = nº de fallas)", tamano="n_fallas"),
        v_table(modelo, "confiabilidad_tabla", 24, 458, 1232, 220,
                "confiabilidad_peores",
                ["codigo", "tipo_equipo", "nombre_centro", "criticidad",
                 "es_bad_actor", "n_fallas", "horas_parada",
                 "disponibilidad_pct", "mtbf_h", "mttr_h"],
                "Peores equipos por disponibilidad",
                widths={"codigo": 110, "tipo_equipo": 130, "nombre_centro": 160,
                        "criticidad": 80, "es_bad_actor": 90, "n_fallas": 70,
                        "horas_parada": 100, "disponibilidad_pct": 130,
                        "mtbf_h": 90, "mttr_h": 90}),
    ]
    paginas.append(pagina(
        "confiabilidad", "4 · Confiabilidad", 3,
        "Disponibilidad, MTBF y MTTR: dónde se concentra la parada no programada.",
        p4,
    ))

    # ------------------------------------------------------------------ 5. Presupuesto
    p5 = fila_cards(modelo, "presupuesto", 88, [
        ("OPEX 2026 REAL", "OPEX 2026 Real", AZUL),
        ("OPEX 2026 VAR. %", "OPEX Var %", AMBAR),
        ("CAPEX 2026 REAL", "CAPEX 2026 Real", AZUL),
        ("CAPEX 2026 VAR. %", "CAPEX Var %", AMBAR),
    ])
    p5 += [
        v_chart(modelo, "presupuesto_mensual", "lineChart", 24, 192, 760, 250,
                "opex_mensual_2026", "anio_mes", ["vigente_usd", "real_usd"],
                "OPEX 2026: real vs. presupuesto vigente (USD)"),
        v_chart(modelo, "presupuesto_centro", "barChart", 800, 192, 456, 250,
                "opex_centro_2026", "nombre_centro", ["variacion_pct"],
                "OPEX 2026: variación por centro (%)"),
        v_table(modelo, "presupuesto_capex", 24, 458, 1232, 220,
                "capex_proyectos",
                ["aufnr", "texto_corto", "anio", "nombre_centro",
                 "costo_plan", "costo_total", "variacion_pct"],
                "Proyectos CAPEX: plan vs. real",
                widths={"aufnr": 110, "texto_corto": 330, "anio": 60,
                        "nombre_centro": 160, "costo_plan": 130,
                        "costo_total": 130, "variacion_pct": 110}),
    ]
    paginas.append(pagina(
        "presupuesto", "5 · Presupuesto OPEX / CAPEX", 4,
        "Ejecución real contra presupuesto vigente, por mes, centro de coste y proyecto.",
        p5,
    ))

    # ------------------------------------------------------------------ 6. Parada 2027
    p6 = fila_cards(modelo, "parada", 88, [
        ("DURACIÓN PARADA 2027", "Duracion Parada 2027", AZUL),
        ("ACTIVIDADES CRÍTICAS", "Criticas Parada 2027", AMBAR),
        ("MATERIALES EN RIESGO", "Materiales en Riesgo", ROJO),
        ("RIESGOS SEVERIDAD ≥ 15", "Riesgos Altos", ROJO),
        ("PRESUPUESTO PARADA 2027", "Presupuesto Parada 2027", AZUL),
    ], ancho=232)
    p6 += [
        v_table(modelo, "parada_actividades", 24, 192, 616, 486,
                "parada_2027_actividades",
                ["actividad_id", "actividad", "inicio_txt", "fin_txt",
                 "duracion_h", "holgura_h", "es_critica"],
                "Actividades de la parada PAR-2027-01",
                widths={"actividad_id": 70, "actividad": 220, "inicio_txt": 75,
                        "fin_txt": 75, "duracion_h": 65, "holgura_h": 60,
                        "es_critica": 55}),
        v_table(modelo, "parada_materiales", 640, 192, 616, 160,
                "parada_2027_materiales_riesgo",
                ["actividad_id", "descripcion_material", "disponible",
                 "estado_entrega", "desfase_dias"],
                "Materiales en riesgo",
                widths={"actividad_id": 70, "descripcion_material": 300,
                        "disponible": 70, "estado_entrega": 90,
                        "desfase_dias": 70}),
        v_table(modelo, "parada_riesgos", 640, 368, 616, 160,
                "parada_2027_riesgos",
                ["riesgo_id", "riesgo", "severidad", "responsable", "estado"],
                "Registro de riesgos",
                widths={"riesgo_id": 70, "riesgo": 340, "severidad": 70,
                        "responsable": 100, "estado": 70}),
        v_chart(modelo, "parada_recursos", "barChart", 640, 544, 616, 134,
                "parada_2027_recursos", "recurso", ["utilizacion_pct"],
                "Utilización de recursos (%)"),
    ]
    paginas.append(pagina(
        "parada_2027", "6 · Parada mayor 2027", 5,
        "Plan de la parada PAR-2027-01: actividades, materiales, riesgos y recursos.",
        p6,
    ))

    return paginas


def main() -> None:
    parser = argparse.ArgumentParser(description="Genera e inyecta el layout del tablero Power BI.")
    parser.add_argument("--dry-run", action="store_true",
                        help="solo escribe layout_reporte.json; no modifica el PBIX")
    parser.add_argument("--sin-respaldo", action="store_true",
                        help="no guarda copia del PBIX antes de inyectar")
    args = parser.parse_args()

    modelo = Modelo(MODELO)
    secciones = construir(modelo)
    layout = build_layout(secciones)
    validar_layout(layout, modelo)

    LAYOUT_JSON.write_text(json.dumps(layout, ensure_ascii=False, indent=1), encoding="utf-8")
    visuales = sum(len(s["visualContainers"]) for s in secciones)
    print(f"Páginas: {len(secciones)} | visuales: {visuales}")
    for s in secciones:
        print(f"  {s['displayName']:<32} {len(s['visualContainers']):>3} visuales")
    print(f"Layout auditables: {LAYOUT_JSON}")

    if args.dry_run:
        print("Dry-run: no se modificó el PBIX.")
        return
    if not PBIX.exists():
        raise FileNotFoundError(f"No se encontró el PBIX: {PBIX}")

    with zipfile.ZipFile(PBIX) as z:
        nombres = set(z.namelist())
    if "Report/definition/pages/pages.json" in nombres:
        raise SystemExit(
            "El PBIX usa el formato PBIR (Report/definition/...), no el layout legacy.\n"
            "Para regenerar el informe con este script:\n"
            "  1. abre el PBIX en Power BI Desktop;\n"
            "  2. desactiva Archivo > Opciones > Características en vista previa >\n"
            "     'Almacenar informes con formato de metadatos mejorado (PBIR)';\n"
            "  3. guarda una copia y ejecuta de nuevo este script.\n"
            "También puedes partir de powerbi/_backup/*_original_sin_reporte.pbix."
        )

    if not args.sin_respaldo:
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        destino = BACKUP_DIR / f"{PBIX.stem}_{datetime.now():%Y%m%d_%H%M%S}.pbix"
        shutil.copy2(PBIX, destino)
        print(f"Respaldo: {destino}")

    inject_layout(PBIX, PBIX, layout)
    print(f"Layout inyectado en: {PBIX}")


if __name__ == "__main__":
    main()
