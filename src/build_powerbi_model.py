#!/usr/bin/env python3
"""
build_powerbi_model.py — Genera las tablas agregadas del dashboard de Power BI.

El PBIX se construye con tablas calculadas DAX (DATATABLE) para que el archivo
sea autocontenido y no dependa de rutas locales ni de permisos de origen de datos
al abrirse. Este script lee los CSV de `data/`, calcula las tablas que consumen
las páginas del dashboard y escribe `powerbi/modelo_dax.json`:

    {
      "tables": [{"name", "columns": [{"name", "type"}], "rows": [[...]]}],
      "measures": [{"name", "table", "expression", "formatString"}],
      "relationships": [...]
    }

También guarda una copia legible de cada tabla en `powerbi/datos_dashboard/`
(CSV) para auditoría y para construir el layout del tablero con
`src/build_powerbi_report.py`.

Uso:
    python src/build_powerbi_model.py
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
POWERBI_DIR = BASE_DIR / "powerbi"
CSV_OUT = POWERBI_DIR / "datos_dashboard"

FECHA_CORTE = date(2026, 12, 13)
INICIO = date(2025, 1, 1)

CENTROS = {
    "4110-CHAN": "Chancado",
    "4110-MOLI": "Molienda",
    "4110-FLOT": "Flotación",
    "4110-MINA": "Mina",
    "4110-ESFI": "Espesamiento y Filtrado",
    "4110-SERV": "Servicios",
}

TABLES: list[dict] = []
MEASURES: list[dict] = []
RELATIONSHIPS: list[dict] = []


def add_table(name: str, df: pd.DataFrame, columns: list[tuple[str, str]]) -> None:
    """Registra una tabla. columns: [(nombre, 'String'|'Int64'|'Double')]."""
    df = df.copy()
    for col, _ in columns:
        if col not in df.columns:
            raise KeyError(f"{name}: falta la columna {col}")
    df = df[[c for c, _ in columns]]
    rows = []
    for _, r in df.iterrows():
        row = []
        for col, typ in columns:
            v = r[col]
            if typ == "String":
                row.append("" if pd.isna(v) else str(v))
            elif typ == "Int64":
                row.append(0 if pd.isna(v) else int(round(float(v))))
            elif typ == "Double":
                row.append(0.0 if pd.isna(v) else float(v))
            else:
                raise ValueError(typ)
        rows.append(row)
    TABLES.append({"name": name, "columns": [{"name": c, "type": t} for c, t in columns], "rows": rows})
    CSV_OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(CSV_OUT / f"{name}.csv", index=False, encoding="utf-8")


def add_measure(name: str, expression: str, fmt: str = "0.0%") -> None:
    MEASURES.append({"name": name, "table": "kpi", "expression": expression.strip(), "formatString": fmt})


def main() -> None:
    eq = pd.read_csv(DATA_DIR / "equipo.csv", dtype={"equnr": str})
    orden = pd.read_csv(DATA_DIR / "orden.csv", dtype={"aufnr": str, "equnr": str, "qmnum": str})
    reserva = pd.read_csv(DATA_DIR / "reserva.csv", dtype={"aufnr": str, "matnr": str, "rsnum": str})
    prog = pd.read_csv(DATA_DIR / "programa_semanal.csv", dtype={"aufnr": str, "equnr": str})
    pres = pd.read_csv(DATA_DIR / "presupuesto.csv")
    params = pd.read_csv(DATA_DIR / "parametros.csv").set_index("parametro")["valor"]
    parada = pd.read_csv(DATA_DIR / "parada_planta.csv")
    p_act = pd.read_csv(DATA_DIR / "parada_actividad.csv")
    p_mat = pd.read_csv(DATA_DIR / "parada_material.csv", dtype={"matnr": str})
    p_rec = pd.read_csv(DATA_DIR / "parada_recurso.csv")
    p_riesgo = pd.read_csv(DATA_DIR / "parada_riesgo.csv")

    for c in ["fecha_creacion", "fecha_inicio_plan", "fecha_fin_plan", "fecha_inicio_real", "fecha_fin_real"]:
        orden[c] = pd.to_datetime(orden[c])
    for c in ["fecha_requerida", "fecha_disponibilidad"]:
        reserva[c] = pd.to_datetime(reserva[c])
    for c in ["fecha_programada", "fecha_ejecucion"]:
        prog[c] = pd.to_datetime(prog[c])
    orden["anio"] = orden["fecha_creacion"].dt.year
    orden["mes"] = orden["fecha_creacion"].dt.month
    eq["nombre_centro"] = eq["centro_coste"].map(CENTROS).fillna(eq["centro_coste"])

    capacidad = float(params["capacidad_semanal_h"])
    meta_cumpl = float(params["meta_cumplimiento_programa"])
    meta_backlog = float(params["meta_backlog_semanas"])
    meta_disp = float(params["meta_disponibilidad"])
    meta_rep = float(params["meta_repuestos_criticos"])
    dias_periodo = (FECHA_CORTE - INICIO).days + 1
    anios = dias_periodo / 365.0
    frac_dic = FECHA_CORTE.day / 31.0

    # ------------------------------------------------------------------ Dimensiones
    dim_centro = pd.DataFrame({"centro_coste": list(CENTROS.keys()), "nombre_centro": list(CENTROS.values())})
    add_table("dim_centro", dim_centro, [("centro_coste", "String"), ("nombre_centro", "String")])

    # ------------------------------------------------------------------ KPI tabla
    abiertas = orden[orden["es_backlog"] == "S"].copy()
    corr_ab = abiertas[abiertas["tipo_mantenimiento"] == "Correctivo"]
    corr_eq = corr_ab.groupby("equnr")["horas_restantes"].sum().sort_values(ascending=False)
    n_eq = len(eq)
    k_top = max(1, int(round(0.15 * n_eq)))
    top_eq = corr_eq.head(k_top)
    share_top15 = float(top_eq.sum() / corr_eq.sum()) if corr_eq.sum() else 0.0

    cumpl_por_anio = prog.assign(cumplida=(prog["estado_programa"] == "Ejecutada").astype(int)).groupby("anio")["cumplida"].mean()
    backlog_sem = float(abiertas["horas_restantes"].sum() / capacidad)
    opex_ej = orden[(orden["clase_coste"] == "OPEX") & (orden["estado_sistema"].isin(["TECO", "CLSD"]))]
    horas_tipo = opex_ej.groupby("tipo_mantenimiento")["horas_reales"].sum()
    horas_prev = float(horas_tipo.get("Preventivo", 0) + horas_tipo.get("Predictivo", 0))
    horas_corr = float(horas_tipo.get("Correctivo", 0))
    pct_prev = horas_prev / (horas_prev + horas_corr)

    fallas = orden[(orden["tipo_mantenimiento"] == "Correctivo") & (orden["duracion_parada_h"] > 0)]
    agg_f = fallas.groupby("equnr").agg(n_fallas=("aufnr", "count"), horas_parada=("duracion_parada_h", "sum"))
    conf_eq = eq.merge(agg_f, on="equnr", how="left").fillna({"n_fallas": 0, "horas_parada": 0.0})
    conf_eq["horas_teoricas"] = conf_eq["horas_operacion_anual"] * anios
    conf_eq["horas_operacion"] = conf_eq["horas_teoricas"] - conf_eq["horas_parada"]
    conf_eq["disponibilidad_pct"] = conf_eq["horas_operacion"] / conf_eq["horas_teoricas"] * 100
    conf_eq["mtbf_h"] = np.where(conf_eq["n_fallas"] > 0, conf_eq["horas_operacion"] / conf_eq["n_fallas"].replace(0, np.nan), 0.0)
    conf_eq["mttr_h"] = np.where(conf_eq["n_fallas"] > 0, conf_eq["horas_parada"] / conf_eq["n_fallas"].replace(0, np.nan), 0.0)
    disp_flota = float(conf_eq["horas_operacion"].sum() / conf_eq["horas_teoricas"].sum())
    equipos_bajo_meta = int((conf_eq["disponibilidad_pct"] < meta_disp * 100).sum())

    rcrit = reserva[reserva["es_critico"] == "S"].copy()
    desde90 = pd.Timestamp(FECHA_CORTE - timedelta(days=90))
    r90 = rcrit[(rcrit["fecha_requerida"] >= desde90) & (rcrit["fecha_requerida"] <= pd.Timestamp(FECHA_CORTE))].copy()
    disp_rep90 = float((r90["cobertura"] == "Cubierta").mean())

    def ppto_de(anio: int, tipo: str, centro: str | None = None) -> float:
        b = pres[(pres["anio"] == anio) & (pres["tipo_coste"] == tipo)]
        if centro is not None:
            b = b[b["centro_coste"] == centro]
        if anio == 2026:
            factor = b["mes"].map(lambda m: 1.0 if m < 12 else frac_dic)
        else:
            factor = 1.0
        return float((b["monto_presupuestado_usd"] * factor).sum())

    def real_de(anio: int, tipo: str, centro: str | None = None) -> float:
        o = orden[(orden["anio"] == anio) & (orden["clase_coste"] == tipo)]
        if centro is not None:
            o = o[o["centro_coste"] == centro]
        return float(o["costo_total"].sum())

    opex26_real, opex26_ppto = real_de(2026, "OPEX"), ppto_de(2026, "OPEX")
    capex26_real, capex26_ppto = real_de(2026, "CAPEX"), ppto_de(2026, "CAPEX")

    p27 = parada[parada["parada_id"] == "PAR-2027-01"].iloc[0]
    a27 = p_act[p_act["parada_id"] == "PAR-2027-01"].copy()
    m27 = p_mat[p_mat["parada_id"] == "PAR-2027-01"].copy()
    r27 = p_riesgo[p_riesgo["parada_id"] == "PAR-2027-01"].copy()
    crit27 = a27[a27["es_critica"] == "S"]
    dur27 = (pd.Timestamp(p27["fecha_fin_plan"]) - pd.Timestamp(p27["fecha_inicio_plan"])).total_seconds() / 3600
    mat_riesgo = int((m27["disponible"] != "Sí").sum())
    riesgos_altos = int((r27["severidad"] >= 15).sum())

    kpi_rows = [
        (1, "Ejecutivo", "Cumplimiento programa 2026", cumpl_por_anio.get(2026, 0), "%", meta_cumpl, "Bajo meta",
         f"2025: {cumpl_por_anio.get(2025, 0):.1%} · meta {meta_cumpl:.0%}", 1),
        (2, "Ejecutivo", "Backlog total", backlog_sem, "semanas-hombre", meta_backlog, "Sobre meta",
         f"{abiertas['horas_restantes'].sum():,.0f} h restantes · capacidad {capacidad:.0f} h/semana", 2),
        (3, "Ejecutivo", "Concentración bad actors (top 9)", share_top15, "%", 0.0, "Alerta",
         f"9 de {n_eq} equipos (15 %) del backlog correctivo", 3),
        (4, "Ejecutivo", "Disponibilidad de flota", disp_flota, "%", meta_disp, "OK",
         f"{equipos_bajo_meta} equipos bajo la meta de {meta_disp:.0%}", 4),
        (5, "Ejecutivo", "Horas preventivas + predictivas", pct_prev, "%", float(params["meta_ratio_preventivo"]), "Bajo meta",
         f"Ratio PM+PdM/CM = {horas_prev / horas_corr:.2f}", 5),
        (6, "Ejecutivo", "Repuestos críticos a tiempo (90 días)", disp_rep90, "%", meta_rep, "Bajo meta",
         f"{int((r90['cobertura'] != 'Cubierta').sum())} reservas críticas no cubiertas", 6),
        (7, "Presupuesto", "OPEX 2026 YTD vs. presupuesto", opex26_real / opex26_ppto - 1, "%", 0.0, "Sobre presupuesto",
         f"Real USD {opex26_real / 1e6:.2f} M vs. ppto USD {opex26_ppto / 1e6:.2f} M", 7),
        (8, "Presupuesto", "CAPEX 2026 YTD vs. presupuesto", capex26_real / capex26_ppto - 1, "%", 0.0, "Sobre presupuesto",
         f"Real USD {capex26_real / 1e6:.2f} M vs. ppto USD {capex26_ppto / 1e6:.2f} M", 8),
        (9, "Parada", "Duración parada mayor 2027", dur27, "h", 0.0, "Planificada",
         f"{len(a27)} actividades · {len(crit27)} críticas", 9),
        (10, "Parada", "Materiales en riesgo parada 2027", mat_riesgo, "líneas", 0.0, "Alerta",
         f"de {len(m27)} líneas de material", 10),
        (11, "Parada", "Riesgos severidad ≥ 15", riesgos_altos, "riesgos", 0.0, "Alerta",
         f"severidad máxima {int(r27['severidad'].max())}", 11),
    ]
    kpi_df = pd.DataFrame(kpi_rows, columns=["id", "pagina", "indicador", "valor", "unidad", "meta", "estado", "detalle", "orden"])

    def fmt_valor(v: float, unidad: str) -> str:
        if unidad == "%":
            return f"{v:.1%}".replace(".", ",")
        if unidad == "semanas-hombre":
            return f"{v:.2f} sem".replace(".", ",")
        if unidad == "h":
            return f"{v:,.0f} h".replace(",", ".")
        return f"{v:,.0f}".replace(",", ".")

    kpi_df["valor_txt"] = [fmt_valor(v, u) for v, u in zip(kpi_df["valor"], kpi_df["unidad"])]
    kpi_df["meta_txt"] = [fmt_valor(v, u) if v else "—" for v, u in zip(kpi_df["meta"], kpi_df["unidad"])]
    add_table("kpi", kpi_df, [("id", "Int64"), ("pagina", "String"), ("indicador", "String"), ("valor", "Double"),
                              ("unidad", "String"), ("meta", "Double"), ("estado", "String"), ("detalle", "String"),
                              ("orden", "Int64")])

    add_table("kpi_texto", kpi_df, [("id", "Int64"), ("pagina", "String"), ("indicador", "String"),
                                    ("valor_txt", "String"), ("unidad", "String"), ("meta_txt", "String"),
                                    ("estado", "String"), ("detalle", "String"), ("orden", "Int64")])

    # ------------------------------------------------------------------ Cumplimiento
    prog["cumplida"] = (prog["estado_programa"] == "Ejecutada").astype(int)
    sem = (prog.groupby(["anio", "semana_iso", "fecha_inicio_semana"])
           .agg(ordenes=("aufnr", "count"), ejecutadas=("cumplida", "sum")).reset_index())
    sem["cumplimiento"] = sem["ejecutadas"] / sem["ordenes"]
    sem = sem[sem["ordenes"] >= 5].sort_values("fecha_inicio_semana").reset_index(drop=True)
    sem["media_movil_8"] = sem["cumplimiento"].rolling(8, min_periods=3).mean()
    sem["etiqueta"] = sem["anio"].astype(str) + "-W" + sem["semana_iso"].astype(int).astype(str).str.zfill(2)
    sem["fecha_inicio"] = sem["fecha_inicio_semana"].astype(str).str.slice(0, 10)
    sem["semana_orden"] = np.arange(1, len(sem) + 1)
    sem["cumplimiento_pct"] = sem["cumplimiento"] * 100
    sem["media_movil_pct"] = sem["media_movil_8"] * 100
    sem["meta_pct"] = meta_cumpl * 100
    add_table("cumplimiento_semanal", sem, [
        ("etiqueta", "String"), ("fecha_inicio", "String"), ("anio", "Int64"), ("semana_orden", "Int64"),
        ("ordenes", "Int64"), ("ejecutadas", "Int64"), ("cumplimiento", "Double"), ("media_movil_8", "Double"),
        ("cumplimiento_pct", "Double"), ("media_movil_pct", "Double"), ("meta_pct", "Double"),
    ])

    cum_centro = (prog.groupby(["anio", "centro_coste"])
                  .agg(programadas=("aufnr", "count"), ejecutadas=("cumplida", "sum")).reset_index())
    cum_centro["nombre_centro"] = cum_centro["centro_coste"].map(CENTROS).fillna(cum_centro["centro_coste"])
    cum_centro["cumplimiento"] = cum_centro["ejecutadas"] / cum_centro["programadas"]
    add_table("cumplimiento_centro", cum_centro, [
        ("anio", "Int64"), ("centro_coste", "String"), ("nombre_centro", "String"),
        ("programadas", "Int64"), ("ejecutadas", "Int64"), ("cumplimiento", "Double"),
    ])

    desv = prog[prog["cumplida"] == 0].copy()
    desv["anio_txt"] = desv["anio"].astype(str) + " · " + desv["tipo_mantenimiento"].fillna("Sin tipo")
    causas = desv["causa_desviacion"].fillna("Sin causa registrada").value_counts().rename_axis("causa").reset_index(name="ordenes")
    causas["participacion"] = causas["ordenes"] / causas["ordenes"].sum()
    add_table("causas_desviacion", causas, [("causa", "String"), ("ordenes", "Int64"), ("participacion", "Double")])

    # ------------------------------------------------------------------ Backlog y bad actors
    bl_tipo = (abiertas.groupby("tipo_mantenimiento")
               .agg(ordenes=("aufnr", "count"), horas=("horas_restantes", "sum")).reset_index())
    bl_tipo["semanas_hombre"] = bl_tipo["horas"] / capacidad
    add_table("backlog_tipo", bl_tipo, [("tipo_mantenimiento", "String"), ("ordenes", "Int64"), ("horas", "Double"),
                                        ("semanas_hombre", "Double")])

    bl_centro = (abiertas.groupby("centro_coste")
                 .agg(ordenes=("aufnr", "count"), horas=("horas_restantes", "sum")).reset_index())
    hc = abiertas[abiertas["tipo_mantenimiento"] == "Correctivo"].groupby("centro_coste")["horas_restantes"].sum().rename("horas_correctivo")
    hp = abiertas[abiertas["tipo_mantenimiento"] != "Correctivo"].groupby("centro_coste")["horas_restantes"].sum().rename("horas_planificadas")
    bl_centro = bl_centro.merge(hc, on="centro_coste", how="left").merge(hp, on="centro_coste", how="left").fillna(0.0)
    bl_centro["nombre_centro"] = bl_centro["centro_coste"].map(CENTROS).fillna(bl_centro["centro_coste"])
    bl_centro["semanas_hombre"] = bl_centro["horas"] / capacidad
    add_table("backlog_centro", bl_centro, [
        ("centro_coste", "String"), ("nombre_centro", "String"), ("ordenes", "Int64"), ("horas", "Double"),
        ("horas_correctivo", "Double"), ("horas_planificadas", "Double"), ("semanas_hombre", "Double"),
    ])

    ba = corr_ab.groupby("equnr").agg(ordenes_abiertas=("aufnr", "count"), horas_backlog=("horas_restantes", "sum")).reset_index()
    ba = ba.merge(eq[["equnr", "codigo", "tipo_equipo", "centro_coste", "nombre_centro", "criticidad"]], on="equnr", how="left")
    ba = ba.sort_values("horas_backlog", ascending=False).reset_index(drop=True)
    ba["ranking"] = ba.index + 1
    ba["participacion_pct"] = ba["horas_backlog"] / ba["horas_backlog"].sum() * 100
    ba["acumulado_pct"] = ba["participacion_pct"].cumsum()
    ba["es_top9"] = np.where(ba["ranking"] <= k_top, "Sí", "No")
    add_table("bad_actors", ba, [
        ("ranking", "Int64"), ("codigo", "String"), ("tipo_equipo", "String"), ("centro_coste", "String"),
        ("nombre_centro", "String"), ("criticidad", "String"), ("ordenes_abiertas", "Int64"),
        ("horas_backlog", "Double"), ("participacion_pct", "Double"), ("acumulado_pct", "Double"), ("es_top9", "String"),
    ])

    # ------------------------------------------------------------------ Confiabilidad
    cm = fallas.copy()
    cm["horas_hombre_cm"] = cm["horas_reales"].fillna(0.0)
    cm["costo_cm"] = cm["costo_total"].fillna(0.0)
    agg2 = cm.groupby("equnr").agg(n_fallas=("aufnr", "count"), horas_parada=("duracion_parada_h", "sum"),
                                   horas_hombre_cm=("horas_hombre_cm", "sum"), costo_cm=("costo_cm", "sum"))
    ce = eq.merge(agg2, on="equnr", how="left").fillna({"n_fallas": 0, "horas_parada": 0.0, "horas_hombre_cm": 0.0, "costo_cm": 0.0})
    ce["horas_teoricas"] = ce["horas_operacion_anual"] * anios
    ce["horas_operacion"] = ce["horas_teoricas"] - ce["horas_parada"]
    ce["disponibilidad_pct"] = ce["horas_operacion"] / ce["horas_teoricas"] * 100
    ce["mtbf_h"] = np.where(ce["n_fallas"] > 0, ce["horas_operacion"] / ce["n_fallas"].replace(0, np.nan), 0.0)
    ce["mttr_h"] = np.where(ce["n_fallas"] > 0, ce["horas_parada"] / ce["n_fallas"].replace(0, np.nan), 0.0)
    ce["es_bad_actor"] = np.where(ce["equnr"].isin(top_eq.index), "Sí", "No")
    ce["meta_disponibilidad_pct"] = meta_disp * 100
    add_table("confiabilidad_equipo", ce, [
        ("codigo", "String"), ("denominacion", "String"), ("tipo_equipo", "String"), ("centro_coste", "String"),
        ("nombre_centro", "String"), ("criticidad", "String"), ("n_fallas", "Int64"), ("horas_parada", "Double"),
        ("horas_teoricas", "Double"), ("disponibilidad_pct", "Double"), ("mtbf_h", "Double"), ("mttr_h", "Double"),
        ("es_bad_actor", "String"), ("horas_hombre_cm", "Double"), ("costo_cm", "Double"), ("meta_disponibilidad_pct", "Double"),
    ])

    ct = (ce.groupby("tipo_equipo")
          .agg(equipos=("equnr", "count"), fallas=("n_fallas", "sum"), horas_parada=("horas_parada", "sum"),
               horas_teoricas=("horas_teoricas", "sum"), horas_operacion=("horas_operacion", "sum")).reset_index())
    ct["disponibilidad_pct"] = ct["horas_operacion"] / ct["horas_teoricas"] * 100
    ct["mtbf_h"] = ct["horas_operacion"] / ct["fallas"].replace(0, np.nan)
    ct["mttr_h"] = ct["horas_parada"] / ct["fallas"].replace(0, np.nan)
    ct = ct.fillna(0.0)
    add_table("confiabilidad_tipo", ct, [
        ("tipo_equipo", "String"), ("equipos", "Int64"), ("fallas", "Int64"), ("horas_parada", "Double"),
        ("disponibilidad_pct", "Double"), ("mtbf_h", "Double"), ("mttr_h", "Double"),
    ])

    # ------------------------------------------------------------------ Presupuesto
    ord_m = (orden.groupby(["anio", "mes", "clase_coste", "centro_coste"])["costo_total"]
             .sum().rename("real_usd").reset_index())
    pm_rows = []
    for _, b in pres.iterrows():
        anio, mes = int(b["anio"]), int(b["mes"])
        if anio not in (2025, 2026):
            continue
        factor = (1.0 if mes < 12 else frac_dic) if anio == 2026 else 1.0
        r = ord_m[(ord_m["anio"] == anio) & (ord_m["mes"] == mes) &
                  (ord_m["clase_coste"] == b["tipo_coste"]) & (ord_m["centro_coste"] == b["centro_coste"])]["real_usd"]
        pm_rows.append({
            "anio": anio, "mes": mes, "anio_mes": f"{anio}-{mes:02d}", "tipo_coste": b["tipo_coste"],
            "centro_coste": b["centro_coste"], "presupuesto_usd": float(b["monto_presupuestado_usd"]),
            "vigente_usd": float(b["monto_presupuestado_usd"]) * factor,
            "real_usd": float(r.sum()) if len(r) else 0.0,
        })
    pm = pd.DataFrame(pm_rows)
    add_table("presupuesto_mensual", pm, [
        ("anio", "Int64"), ("mes", "Int64"), ("anio_mes", "String"), ("tipo_coste", "String"),
        ("presupuesto_usd", "Double"), ("vigente_usd", "Double"), ("real_usd", "Double"),
    ])

    pc_rows = []
    for anio in (2025, 2026):
        for tipo in ("OPEX", "CAPEX"):
            centros = sorted(set(pres[(pres["anio"] == anio) & (pres["tipo_coste"] == tipo)]["centro_coste"]) |
                             set(orden[(orden["anio"] == anio) & (orden["clase_coste"] == tipo)]["centro_coste"]))
            for c in centros:
                real = real_de(anio, tipo, c)
                ppto = ppto_de(anio, tipo, c)
                if real == 0 and ppto == 0:
                    continue
                pc_rows.append({"anio": anio, "tipo_coste": tipo, "centro_coste": c,
                                "nombre_centro": CENTROS.get(c, c), "real_usd": real, "presupuesto_usd": ppto,
                                "variacion_pct": (real / ppto - 1) * 100 if ppto else 0.0})
    pc = pd.DataFrame(pc_rows)
    add_table("presupuesto_centro", pc, [
        ("anio", "Int64"), ("tipo_coste", "String"), ("centro_coste", "String"), ("nombre_centro", "String"),
        ("real_usd", "Double"), ("presupuesto_usd", "Double"), ("variacion_pct", "Double"),
    ])

    cx = orden[orden["clase_coste"] == "CAPEX"].copy()
    cx["variacion_pct"] = np.where(cx["costo_plan"] > 0, (cx["costo_total"] / cx["costo_plan"] - 1) * 100, 0.0)
    cx["nombre_centro"] = cx["centro_coste"].map(CENTROS).fillna(cx["centro_coste"])
    cx["parada_id"] = cx["parada_id"].fillna("")
    cx["texto_corto"] = cx["texto_breve"].astype(str).str.slice(0, 52)
    add_table("capex_proyectos", cx.sort_values("variacion_pct", ascending=False), [
        ("aufnr", "String"), ("texto_corto", "String"), ("anio", "Int64"), ("centro_coste", "String"),
        ("nombre_centro", "String"), ("parada_id", "String"), ("tipo_mantenimiento", "String"),
        ("costo_plan", "Double"), ("costo_total", "Double"), ("variacion_pct", "Double"),
    ])

    # ------------------------------------------------------------------ Repuestos críticos
    rc = rcrit.copy()
    rc["anio_mes"] = rc["fecha_requerida"].dt.strftime("%Y-%m")
    rc["anio"] = rc["fecha_requerida"].dt.year
    rc["mes"] = rc["fecha_requerida"].dt.month
    rc["centro_coste"] = rc.merge(orden[["aufnr", "centro_coste"]], on="aufnr", how="left")["centro_coste"].values
    rc["nombre_centro"] = rc["centro_coste"].map(CENTROS).fillna(rc["centro_coste"])
    rm = (rc[rc["fecha_requerida"] >= pd.Timestamp("2026-01-01")]
          .groupby("anio_mes").agg(reservas=("cobertura", "count"), cubiertas=("cobertura", lambda s: int((s == "Cubierta").sum())))
          .reset_index())
    rm["disponibilidad_pct"] = rm["cubiertas"] / rm["reservas"] * 100
    rm["meta_pct"] = meta_rep * 100
    rm["mes_orden"] = np.arange(1, len(rm) + 1)
    add_table("repuestos_mensual", rm, [
        ("anio_mes", "String"), ("mes_orden", "Int64"), ("reservas", "Int64"), ("cubiertas", "Int64"),
        ("disponibilidad_pct", "Double"), ("meta_pct", "Double"),
    ])

    r90d = r90.merge(orden[["aufnr", "centro_coste", "es_backlog", "horas_restantes"]], on="aufnr", how="left")
    r90d["nombre_centro"] = r90d["centro_coste"].map(CENTROS).fillna(r90d["centro_coste"])
    r90d["es_backlog"] = r90d["es_backlog"].fillna("N")
    r90d["horas_restantes"] = r90d["horas_restantes"].fillna(0.0)
    add_table("repuestos_90d", r90d, [
        ("aufnr", "String"), ("centro_coste", "String"), ("nombre_centro", "String"), ("cobertura", "String"),
        ("demora_dias", "Int64"), ("es_backlog", "String"), ("horas_restantes", "Double"),
    ])

    # ------------------------------------------------------------------ Parada de planta
    pp = parada.copy()
    pp["duracion_plan_h"] = (pd.to_datetime(pp["fecha_fin_plan"]) - pd.to_datetime(pp["fecha_inicio_plan"])).dt.total_seconds() / 3600
    pp["duracion_real_h"] = (pd.to_datetime(pp["fecha_fin_real"]) - pd.to_datetime(pp["fecha_inicio_real"])).dt.total_seconds() / 3600
    pp["variacion_costo_pct"] = (pp["costo_real_usd"] / pp["presupuesto_usd"] - 1) * 100
    for c in ["fecha_inicio_plan", "fecha_fin_plan", "fecha_inicio_real", "fecha_fin_real"]:
        pp[c] = pp[c].fillna("").astype(str).str.replace(" ", "T", regex=False)
    pp = pp.fillna({"costo_real_usd": 0.0, "duracion_real_h": 0.0, "variacion_costo_pct": 0.0})
    add_table("parada_planta", pp, [
        ("parada_id", "String"), ("nombre", "String"), ("tipo", "String"), ("estado", "String"),
        ("fecha_inicio_plan", "String"), ("fecha_fin_plan", "String"), ("fecha_inicio_real", "String"),
        ("fecha_fin_real", "String"), ("duracion_plan_h", "Double"), ("duracion_real_h", "Double"),
        ("presupuesto_usd", "Double"), ("costo_real_usd", "Double"), ("variacion_costo_pct", "Double"),
        ("responsable", "String"), ("alcance", "String"),
    ])

    a27 = a27.copy()
    inicio27 = pd.Timestamp(p27["fecha_inicio_plan"])
    a27["inicio_plan"] = pd.to_datetime(a27["inicio_plan"])
    a27["fin_plan"] = pd.to_datetime(a27["fin_plan"])
    a27["offset_inicio_h"] = (a27["inicio_plan"] - inicio27).dt.total_seconds() / 3600
    a27["offset_fin_h"] = (a27["fin_plan"] - inicio27).dt.total_seconds() / 3600
    a27["inicio_txt"] = a27["inicio_plan"].dt.strftime("%d-%m %H:%M")
    a27["fin_txt"] = a27["fin_plan"].dt.strftime("%d-%m %H:%M")
    a27 = a27.sort_values(["inicio_plan", "fin_plan"]).reset_index(drop=True)
    a27["orden_gantt"] = np.arange(1, len(a27) + 1)
    a27["etiqueta_gantt"] = a27["actividad_id"] + " · " + a27["actividad"].astype(str).str.slice(0, 44)
    add_table("parada_2027_actividades", a27, [
        ("orden_gantt", "Int64"), ("etiqueta_gantt", "String"), ("actividad_id", "String"), ("actividad", "String"),
        ("fase", "String"), ("area", "String"), ("especialidad", "String"), ("duracion_h", "Double"),
        ("predecesoras", "String"), ("recurso", "String"), ("personal", "Int64"), ("es_critica", "String"),
        ("holgura_h", "Double"), ("offset_inicio_h", "Double"), ("offset_fin_h", "Double"),
        ("inicio_txt", "String"), ("fin_txt", "String"), ("costo_plan_usd", "Double"), ("riesgo", "String"),
        ("descripcion_riesgo", "String"),
    ])

    crit_ids = set(crit27["actividad_id"])
    m27 = m27.copy()
    m27["es_critica_actividad"] = np.where(m27["actividad_id"].isin(crit_ids), "Sí", "No")
    m27["desfase_dias"] = (pd.to_datetime(m27["fecha_disponibilidad"]) - pd.to_datetime(m27["fecha_requerida"])).dt.days
    m27["fecha_requerida"] = m27["fecha_requerida"].astype(str).str.slice(0, 10)
    m27["fecha_disponibilidad"] = m27["fecha_disponibilidad"].astype(str).str.slice(0, 10)
    add_table("parada_2027_materiales", m27, [
        ("actividad_id", "String"), ("es_critica_actividad", "String"), ("matnr", "String"),
        ("descripcion_material", "String"), ("cantidad", "Double"), ("stock_actual", "Double"),
        ("disponible", "String"), ("fecha_requerida", "String"), ("fecha_disponibilidad", "String"),
        ("desfase_dias", "Int64"), ("lead_time_dias", "Int64"), ("proveedor", "String"),
        ("estado_entrega", "String"), ("costo_total_usd", "Double"),
    ])

    add_table("parada_2027_riesgos", r27.sort_values(["severidad", "riesgo_id"], ascending=[False, True]), [
        ("riesgo_id", "String"), ("actividad_id", "String"), ("riesgo", "String"), ("categoria", "String"),
        ("probabilidad", "Int64"), ("impacto", "Int64"), ("severidad", "Int64"), ("mitigacion", "String"),
        ("responsable", "String"), ("estado", "String"),
    ])

    rec = p_rec[p_rec["parada_id"] == "PAR-2027-01"].copy()
    rec["utilizacion_pct"] = rec["horas_demandadas"] / rec["horas_disponibles"].replace(0, np.nan) * 100
    add_table("parada_2027_recursos", rec.fillna(0.0), [
        ("recurso", "String"), ("especialidad", "String"), ("tipo", "String"), ("personas", "Int64"),
        ("horas_disponibles", "Double"), ("horas_demandadas", "Double"), ("horas_extra_requeridas", "Double"),
        ("utilizacion_pct", "Double"), ("costo_total_usd", "Double"),
    ])

    # ------------------------------------------------------------------ Tablas derivadas para visuales (sin filtros de página)
    cc26 = cum_centro[cum_centro["anio"] == 2026].copy()
    cc26["cumplimiento_pct"] = cc26["cumplimiento"] * 100
    add_table("cumplimiento_centro_2026", cc26, [
        ("centro_coste", "String"), ("nombre_centro", "String"),
        ("programadas", "Int64"), ("ejecutadas", "Int64"), ("cumplimiento", "Double"), ("cumplimiento_pct", "Double"),
    ])

    add_table("bad_actors_top9", ba.head(k_top), [
        ("ranking", "Int64"), ("codigo", "String"), ("tipo_equipo", "String"), ("nombre_centro", "String"),
        ("criticidad", "String"), ("ordenes_abiertas", "Int64"), ("horas_backlog", "Double"),
        ("participacion_pct", "Double"), ("acumulado_pct", "Double"),
    ])

    peores = ce.sort_values("disponibilidad_pct").head(10).copy()
    add_table("confiabilidad_peores", peores, [
        ("codigo", "String"), ("tipo_equipo", "String"), ("nombre_centro", "String"), ("criticidad", "String"),
        ("es_bad_actor", "String"), ("n_fallas", "Int64"), ("horas_parada", "Double"),
        ("disponibilidad_pct", "Double"), ("mtbf_h", "Double"), ("mttr_h", "Double"),
    ])

    pm26 = (pm[(pm["anio"] == 2026) & (pm["tipo_coste"] == "OPEX")]
            .groupby(["anio_mes", "mes"]).agg(vigente_usd=("vigente_usd", "sum"), real_usd=("real_usd", "sum"))
            .reset_index().sort_values("mes"))
    add_table("opex_mensual_2026", pm26, [("anio_mes", "String"), ("mes", "Int64"), ("vigente_usd", "Double"), ("real_usd", "Double")])

    oc26 = pc[(pc["anio"] == 2026) & (pc["tipo_coste"] == "OPEX")].copy()
    add_table("opex_centro_2026", oc26.sort_values("variacion_pct", ascending=False), [
        ("centro_coste", "String"), ("nombre_centro", "String"), ("real_usd", "Double"),
        ("presupuesto_usd", "Double"), ("variacion_pct", "Double"),
    ])

    gantt_rows = []
    for _, r in a27.iterrows():
        etiqueta = f"{int(r['orden_gantt']):02d} · {r['actividad_id']} · {str(r['actividad'])[:34]}"
        gantt_rows.append({"etiqueta": etiqueta, "orden_cat": int(r["orden_gantt"]), "barra": "0 Offset", "valor": float(r["offset_inicio_h"])})
        barra = "1 Crítica" if r["es_critica"] == "S" else "2 No crítica"
        gantt_rows.append({"etiqueta": etiqueta, "orden_cat": int(r["orden_gantt"]), "barra": barra, "valor": float(r["duracion_h"])})
    gantt = pd.DataFrame(gantt_rows)
    add_table("gantt_2027", gantt, [("etiqueta", "String"), ("orden_cat", "Int64"), ("barra", "String"), ("valor", "Double")])

    # Gantt legible para el dashboard: ruta crítica completa + 6 actividades no críticas más largas
    crit_sel = a27[a27["es_critica"] == "S"].copy()
    no_crit = a27[a27["es_critica"] == "N"].sort_values("duracion_h", ascending=False).head(6)
    sel = pd.concat([crit_sel, no_crit]).sort_values(["inicio_plan", "fin_plan"]).reset_index(drop=True)
    sel["orden_cat"] = np.arange(1, len(sel) + 1)
    g_rows = []
    for _, r in sel.iterrows():
        etiqueta = f"{int(r['orden_cat']):02d} · {r['actividad_id']} · {str(r['actividad'])[:38]}"
        g_rows.append({"etiqueta": etiqueta, "orden_cat": int(r["orden_cat"]), "barra": "0 Offset", "valor": float(r["offset_inicio_h"])})
        barra = "1 Crítica" if r["es_critica"] == "S" else "2 No crítica"
        g_rows.append({"etiqueta": etiqueta, "orden_cat": int(r["orden_cat"]), "barra": barra, "valor": float(r["duracion_h"])})
    gantt_c = pd.DataFrame(g_rows)
    add_table("gantt_2027_critico", gantt_c, [("etiqueta", "String"), ("orden_cat", "Int64"), ("barra", "String"), ("valor", "Double")])

    add_table("parada_2027_materiales_riesgo", m27[m27["disponible"] != "Sí"], [
        ("actividad_id", "String"), ("descripcion_material", "String"), ("disponible", "String"),
        ("estado_entrega", "String"), ("desfase_dias", "Int64"), ("costo_total_usd", "Double"),
    ])

    # ------------------------------------------------------------------ Relaciones
    for t in ["cumplimiento_centro", "cumplimiento_centro_2026", "backlog_centro", "bad_actors", "confiabilidad_equipo",
              "presupuesto_centro", "opex_centro_2026", "capex_proyectos", "repuestos_90d"]:
        RELATIONSHIPS.append({
            "fromTable": t, "fromColumn": "centro_coste", "fromCardinality": "many",
            "toTable": "dim_centro", "toColumn": "centro_coste", "toCardinality": "one",
        })

    # ------------------------------------------------------------------ Medidas DAX
    add_measure("Cumplimiento Programa",
                'DIVIDE(CALCULATE(SUM(cumplimiento_centro[ejecutadas]), cumplimiento_centro[anio] = 2026), '
                'CALCULATE(SUM(cumplimiento_centro[programadas]), cumplimiento_centro[anio] = 2026))', "0.0%")
    add_measure("Cumplimiento 2025",
                'DIVIDE(CALCULATE(SUM(cumplimiento_centro[ejecutadas]), cumplimiento_centro[anio] = 2025), '
                'CALCULATE(SUM(cumplimiento_centro[programadas]), cumplimiento_centro[anio] = 2025))', "0.0%")
    add_measure("Cumplimiento Centro", "DIVIDE(SUM(cumplimiento_centro[ejecutadas]), SUM(cumplimiento_centro[programadas]))", "0.0%")
    add_measure("Backlog Semanas", "SUM(backlog_tipo[semanas_hombre])", "0.00")
    add_measure("Backlog Horas", "SUM(backlog_tipo[horas])", "#,##0")
    add_measure("Bad Actors Share",
                'DIVIDE(CALCULATE(SUM(bad_actors[horas_backlog]), bad_actors[es_top9] = "Sí"), SUM(bad_actors[horas_backlog]))', "0.0%")
    add_measure("Disponibilidad Flota",
                "DIVIDE(SUM(confiabilidad_equipo[horas_teoricas]) - SUM(confiabilidad_equipo[horas_parada]), "
                "SUM(confiabilidad_equipo[horas_teoricas]))", "0.0%")
    add_measure("MTBF Global",
                "DIVIDE(SUM(confiabilidad_equipo[horas_teoricas]) - SUM(confiabilidad_equipo[horas_parada]), "
                "SUM(confiabilidad_equipo[n_fallas]))", "#,##0")
    add_measure("MTTR Global", "DIVIDE(SUM(confiabilidad_equipo[horas_parada]), SUM(confiabilidad_equipo[n_fallas]))", "0.0")
    add_measure("Repuestos Criticos 90d",
                'DIVIDE(CALCULATE(COUNTROWS(repuestos_90d), repuestos_90d[cobertura] = "Cubierta"), COUNTROWS(repuestos_90d))', "0.0%")
    add_measure("Ordenes Bloqueadas",
                'CALCULATE(DISTINCTCOUNT(repuestos_90d[aufnr]), repuestos_90d[es_backlog] = "S", repuestos_90d[cobertura] <> "Cubierta")', "0")
    add_measure("OPEX 2026 Real",
                'CALCULATE(SUM(presupuesto_centro[real_usd]), presupuesto_centro[anio] = 2026, presupuesto_centro[tipo_coste] = "OPEX")', '"$"#,##0')
    add_measure("OPEX 2026 Ppto",
                'CALCULATE(SUM(presupuesto_centro[presupuesto_usd]), presupuesto_centro[anio] = 2026, presupuesto_centro[tipo_coste] = "OPEX")', '"$"#,##0')
    add_measure("OPEX Var %", "DIVIDE([OPEX 2026 Real], [OPEX 2026 Ppto]) - 1", "+0.0%;-0.0%")
    add_measure("CAPEX 2026 Real",
                'CALCULATE(SUM(presupuesto_centro[real_usd]), presupuesto_centro[anio] = 2026, presupuesto_centro[tipo_coste] = "CAPEX")', '"$"#,##0')
    add_measure("CAPEX 2026 Ppto",
                'CALCULATE(SUM(presupuesto_centro[presupuesto_usd]), presupuesto_centro[anio] = 2026, presupuesto_centro[tipo_coste] = "CAPEX")', '"$"#,##0')
    add_measure("CAPEX Var %", "DIVIDE([CAPEX 2026 Real], [CAPEX 2026 Ppto]) - 1", "+0.0%;-0.0%")
    add_measure("Duracion Parada 2027",
                'CALCULATE(MAX(parada_planta[duracion_plan_h]), parada_planta[parada_id] = "PAR-2027-01")', '0 "h"')
    add_measure("Criticas Parada 2027",
                'CALCULATE(COUNTROWS(parada_2027_actividades), parada_2027_actividades[es_critica] = "S")', "0")
    add_measure("Materiales en Riesgo",
                'CALCULATE(COUNTROWS(parada_2027_materiales), parada_2027_materiales[disponible] <> "Sí")', "0")
    add_measure("Riesgos Altos", "CALCULATE(COUNTROWS(parada_2027_riesgos), parada_2027_riesgos[severidad] >= 15)", "0")
    add_measure("Presupuesto Parada 2027",
                'CALCULATE(MAX(parada_planta[presupuesto_usd]), parada_planta[parada_id] = "PAR-2027-01")', '"$"#,##0')
    add_measure("Repuestos Disponibilidad Mes", "DIVIDE(SUM(repuestos_mensual[cubiertas]), SUM(repuestos_mensual[reservas]))", "0.0%")
    add_measure("Cumplimiento Semanal Prom", "AVERAGE(cumplimiento_semanal[cumplimiento_pct])", '0.0"%"')
    add_measure("Media Movil 8 Prom", "AVERAGE(cumplimiento_semanal[media_movil_pct])", '0.0"%"')
    add_measure("Meta Cumplimiento Pct", "AVERAGE(cumplimiento_semanal[meta_pct])", '0.0"%"')
    add_measure("Programadas 2026", "SUM(cumplimiento_centro_2026[programadas])", "#,##0")
    add_measure("No Ejecutadas 2026", "SUM(cumplimiento_centro_2026[programadas]) - SUM(cumplimiento_centro_2026[ejecutadas])", "#,##0")
    add_measure("Backlog Correctivo Semanas",
                'CALCULATE(SUM(backlog_tipo[semanas_hombre]), backlog_tipo[tipo_mantenimiento] = "Correctivo")', "0.00")
    add_measure("Equipos Bajo Meta",
                'COUNTROWS(FILTER(confiabilidad_equipo, confiabilidad_equipo[disponibilidad_pct] < 95))', "0")
    add_measure("Horas Parada", "SUM(confiabilidad_equipo[horas_parada])", "#,##0")
    add_measure("Materiales Totales", "COUNTROWS(parada_2027_materiales)", "0")
    add_measure("Riesgo Maximo", "MAX(parada_2027_riesgos[severidad])", "0")
    add_measure("Sobrecosto Parada 2026",
                'CALCULATE(MAX(parada_planta[variacion_costo_pct]), parada_planta[parada_id] = "PAR-2026-01")',
                '+0.0"%";-0.0"%"')

    payload = {
        "tables": TABLES,
        "measures": MEASURES,
        "relationships": RELATIONSHIPS,
        "meta": {
            "fecha_corte": str(FECHA_CORTE),
            "capacidad_semanal_h": capacidad,
            "generado_por": "src/build_powerbi_model.py",
            "nota": "Datos sintéticos. Tablas agregadas para el dashboard; el detalle está en data/ y SQLite.",
        },
    }
    out = POWERBI_DIR / "modelo_dax.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    total_rows = sum(len(t["rows"]) for t in TABLES)
    print(f"Tablas: {len(TABLES)} | filas totales: {total_rows} | medidas: {len(MEASURES)} | relaciones: {len(RELATIONSHIPS)}")
    for t in TABLES:
        print(f"  {t['name']:<28} {len(t['rows']):>5} filas")
    print(f"Escrito: {out}")


if __name__ == "__main__":
    main()
