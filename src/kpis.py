#!/usr/bin/env python3
"""
kpis.py — Cálculo reproducible de los KPIs de planificación de mantenimiento.

Lee los CSV sintéticos de `data/` y escribe:
  - data/kpi_snapshot.json   (todos los KPIs en formato máquina)
  - docs/kpi_resultados.md   (tabla legible para el README)

Uso:
    python src/kpis.py
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
DOCS_DIR = BASE_DIR / "docs"

FECHA_CORTE = date(2026, 12, 13)
INICIO = date(2025, 1, 1)


def _d(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, errors="coerce")


def compute_all(base_dir: Path = BASE_DIR) -> dict:
    d = base_dir / "data"
    equipo = pd.read_csv(d / "equipo.csv", dtype={"equnr": str})
    orden = pd.read_csv(d / "orden.csv", dtype={"aufnr": str, "equnr": str, "qmnum": str})
    reserva = pd.read_csv(d / "reserva.csv", dtype={"aufnr": str, "matnr": str, "rsnum": str})
    programa = pd.read_csv(d / "programa_semanal.csv", dtype={"aufnr": str, "equnr": str})
    presupuesto = pd.read_csv(d / "presupuesto.csv")
    parametros = pd.read_csv(d / "parametros.csv").set_index("parametro")["valor"]
    material = pd.read_csv(d / "material.csv", dtype={"matnr": str})
    parada = pd.read_csv(d / "parada_planta.csv")
    parada_act = pd.read_csv(d / "parada_actividad.csv")
    parada_mat = pd.read_csv(d / "parada_material.csv", dtype={"matnr": str})
    parada_rec = pd.read_csv(d / "parada_recurso.csv")
    parada_riesgo = pd.read_csv(d / "parada_riesgo.csv")

    for col in ["fecha_creacion", "fecha_inicio_plan", "fecha_fin_plan", "fecha_inicio_real", "fecha_fin_real"]:
        orden[col] = _d(orden[col])
    for col in ["fecha_requerida", "fecha_disponibilidad"]:
        reserva[col] = _d(reserva[col])
    for col in ["fecha_programada", "fecha_ejecucion"]:
        programa[col] = _d(programa[col])
    orden["anio"] = orden["fecha_creacion"].dt.year
    orden["mes"] = orden["fecha_creacion"].dt.month
    dias_periodo = (FECHA_CORTE - INICIO).days + 1
    anios = dias_periodo / 365.0
    capacidad = float(parametros["capacidad_semanal_h"])
    kpi: dict = {"fecha_corte": str(FECHA_CORTE), "dias_periodo": dias_periodo,
                 "n_equipos": int(len(equipo))}

    # ------------------------------------------------------------------ 1. Cumplimiento del programa semanal
    prog = programa.copy()
    prog["cumplida"] = (prog["estado_programa"] == "Ejecutada").astype(int)
    kpi["cumplimiento"] = {
        "total_programadas": int(len(prog)),
        "ejecutadas": int(prog["cumplida"].sum()),
        "ejecutadas_fuera_plazo": int((prog["estado_programa"] == "Ejecutada fuera de plazo").sum()),
        "no_ejecutadas": int((prog["estado_programa"] == "No ejecutada").sum()),
        "pct": round(float(prog["cumplida"].mean()), 4),
        "meta": float(parametros["meta_cumplimiento_programa"]),
        "por_anio": {int(y): round(float(g["cumplida"].mean()), 4) for y, g in prog.groupby("anio")},
        "por_tipo": {t: round(float(g["cumplida"].mean()), 4) for t, g in prog.groupby("tipo_mantenimiento")},
        "por_centro": {c: round(float(g["cumplida"].mean()), 4) for c, g in prog.groupby("centro_coste")},
        "por_semana": [
            {"semana": s, "cumplimiento": round(float(g["cumplida"].mean()), 4), "n": int(len(g))}
            for s, g in prog.groupby("semana")
        ],
    }
    desv = prog[prog["cumplida"] == 0]
    kpi["cumplimiento"]["causas_desviacion"] = {
        str(k): int(v) for k, v in desv["causa_desviacion"].value_counts().items()
    }

    # ------------------------------------------------------------------ 2. Backlog en semanas-hombre
    abiertas = orden[orden["es_backlog"] == "S"].copy()
    backlog_h = float(abiertas["horas_restantes"].sum())
    corr = abiertas[abiertas["tipo_mantenimiento"] == "Correctivo"].copy()
    corr_eq = corr.groupby("equnr")["horas_restantes"].sum().sort_values(ascending=False)
    n_eq = len(equipo)
    k_top = max(1, int(round(0.15 * n_eq)))
    corr_eq_named = corr_eq.rename("horas").to_frame().join(
        equipo.set_index("equnr")[["codigo", "tipo_equipo", "centro_coste", "criticidad"]])
    corr_eq_named["participacion"] = corr_eq_named["horas"] / corr_eq.sum()
    corr_eq_named["acumulado"] = corr_eq_named["participacion"].cumsum()
    kpi["backlog"] = {
        "horas_totales": round(backlog_h, 1),
        "semanas_hombre": round(backlog_h / capacidad, 2),
        "meta_semanas": float(parametros["meta_backlog_semanas"]),
        "capacidad_semanal_h": capacidad,
        "ordenes_abiertas": int(len(abiertas)),
        "por_tipo_horas": {t: round(float(v), 1) for t, v in abiertas.groupby("tipo_mantenimiento")["horas_restantes"].sum().items()},
        "por_tipo_ordenes": {t: int(v) for t, v in abiertas.groupby("tipo_mantenimiento").size().items()},
        "correctivo_horas": round(float(corr["horas_restantes"].sum()), 1),
        "correctivo_semanas_hombre": round(float(corr["horas_restantes"].sum()) / capacidad, 2),
        "correctivo_pct_del_backlog": round(float(corr["horas_restantes"].sum()) / backlog_h, 4),
        "top15_equipos": int(k_top),
        "top15_share_correctivo": round(float(corr_eq.head(k_top).sum() / corr_eq.sum()), 4),
        "top15_share_correctivo_por_equipo": {r["codigo"]: round(float(r["participacion"]), 4)
                                              for _, r in corr_eq_named.head(k_top).iterrows()},
        "top_equipos_correctivo": [
            {"codigo": r["codigo"], "tipo": r["tipo_equipo"], "centro": r["centro_coste"],
             "horas": round(float(r["horas"]), 1), "participacion": round(float(r["participacion"]), 4),
             "acumulado": round(float(r["acumulado"]), 4)}
            for _, r in corr_eq_named.head(12).iterrows()
        ],
        "antiguedad_promedio_dias": round(float((pd.Timestamp(FECHA_CORTE) - abiertas["fecha_inicio_plan"]).dt.days.mean()), 1),
        "antiguedad_max_dias": int((pd.Timestamp(FECHA_CORTE) - abiertas["fecha_inicio_plan"]).dt.days.max()),
    }

    # ------------------------------------------------------------------ 3. Ratio preventivo / correctivo
    opex = orden[orden["clase_coste"] == "OPEX"]
    ejecutadas = opex[opex["estado_sistema"].isin(["TECO", "CLSD"])]
    horas_tipo = ejecutadas.groupby("tipo_mantenimiento")["horas_reales"].sum()
    horas_prev = float(horas_tipo.get("Preventivo", 0) + horas_tipo.get("Predictivo", 0))
    horas_corr = float(horas_tipo.get("Correctivo", 0))
    cnt_tipo = ejecutadas.groupby("tipo_mantenimiento").size()
    kpi["ratio_pm_cm"] = {
        "horas_preventivo": round(float(horas_tipo.get("Preventivo", 0)), 1),
        "horas_predictivo": round(float(horas_tipo.get("Predictivo", 0)), 1),
        "horas_correctivo": round(horas_corr, 1),
        "pct_horas_prev_predictivas": round(horas_prev / (horas_prev + horas_corr), 4),
        "ratio_horas_prev_corr": round(horas_prev / horas_corr, 2),
        "pct_ordenes_prev_predictivas": round(float((cnt_tipo.get("Preventivo", 0) + cnt_tipo.get("Predictivo", 0)) /
                                                    cnt_tipo.sum()), 4),
        "ordenes_por_tipo": {str(k): int(v) for k, v in cnt_tipo.items()},
        "meta_pct_horas": float(parametros["meta_ratio_preventivo"]),
    }

    # ------------------------------------------------------------------ 4. MTBF, MTTR y disponibilidad
    fallas = orden[(orden["tipo_mantenimiento"] == "Correctivo") & (orden["duracion_parada_h"] > 0)]
    agg = fallas.groupby("equnr").agg(n_fallas=("aufnr", "count"), downtime_h=("duracion_parada_h", "sum"))
    eqm = equipo.merge(agg, on="equnr", how="left").fillna({"n_fallas": 0, "downtime_h": 0.0})
    eqm["horas_teoricas"] = eqm["horas_operacion_anual"] * anios
    eqm["disponibilidad"] = 1 - eqm["downtime_h"] / eqm["horas_teoricas"]
    eqm["mtbf_h"] = (eqm["horas_teoricas"] - eqm["downtime_h"]) / eqm["n_fallas"].replace(0, pd.NA)
    eqm["mttr_h"] = eqm["downtime_h"] / eqm["n_fallas"].replace(0, pd.NA)
    eqm["horas_operacion"] = eqm["horas_teoricas"] - eqm["downtime_h"]
    kpi["confiabilidad"] = {
        "disponibilidad_flota_ponderada": round(float(eqm["horas_operacion"].sum() / eqm["horas_teoricas"].sum()), 4),
        "disponibilidad_promedio_simple": round(float(eqm["disponibilidad"].mean()), 4),
        "meta_disponibilidad": float(parametros["meta_disponibilidad"]),
        "mtbf_promedio_h": round(float(eqm["horas_operacion"].sum() / eqm["n_fallas"].sum()), 1),
        "mttr_promedio_h": round(float(eqm["downtime_h"].sum() / eqm["n_fallas"].sum()), 2),
        "fallas_totales": int(eqm["n_fallas"].sum()),
        "horas_parada_totales": round(float(eqm["downtime_h"].sum()), 1),
        "equipos_bajo_meta_disponibilidad": int((eqm["disponibilidad"] < float(parametros["meta_disponibilidad"])).sum()),
        "peores_disponibilidad": [
            {"codigo": r["codigo"], "tipo": r["tipo_equipo"], "disponibilidad": round(float(r["disponibilidad"]), 4),
             "mtbf_h": round(float(r["mtbf_h"]), 1), "mttr_h": round(float(r["mttr_h"]), 1),
             "n_fallas": int(r["n_fallas"]), "downtime_h": round(float(r["downtime_h"]), 1)}
            for _, r in eqm.sort_values("disponibilidad").head(10).iterrows()
        ],
        "por_tipo_equipo": [
            {"tipo": t, "disponibilidad": round(float(g["horas_operacion"].sum() / g["horas_teoricas"].sum()), 4),
             "mtbf_h": round(float(g["horas_operacion"].sum() / g["n_fallas"].sum()), 1),
             "mttr_h": round(float(g["downtime_h"].sum() / g["n_fallas"].sum()), 2),
             "n_fallas": int(g["n_fallas"].sum())}
            for t, g in eqm.groupby("tipo_equipo")
        ],
    }

    # ------------------------------------------------------------------ 5. Disponibilidad de repuestos críticos
    rcrit = reserva[reserva["es_critico"] == "S"].copy()
    desde90 = pd.Timestamp(FECHA_CORTE - timedelta(days=90))
    r90 = rcrit[(rcrit["fecha_requerida"] >= desde90) & (rcrit["fecha_requerida"] <= pd.Timestamp(FECHA_CORTE))]
    abiertas_set = set(abiertas["aufnr"])
    rcrit_abiertas = rcrit[rcrit["aufnr"].isin(abiertas_set)]
    bloqueadas = rcrit_abiertas[rcrit_abiertas["cobertura"] != "Cubierta"].merge(
        orden[["aufnr", "equnr", "texto_breve", "fecha_inicio_plan", "horas_restantes"]], on="aufnr")
    sin_cubrir_90 = r90[r90["cobertura"] != "Cubierta"]
    kpi["repuestos_criticos"] = {
        "reservas_criticas_90d": int(len(r90)),
        "cubiertas_90d": int((r90["cobertura"] == "Cubierta").sum()),
        "disponibilidad_90d": round(float((r90["cobertura"] == "Cubierta").mean()), 4),
        "meta": float(parametros["meta_repuestos_criticos"]),
        "reservas_criticas_historicas": int(len(rcrit)),
        "disponibilidad_historica": round(float((rcrit["cobertura"] == "Cubierta").mean()), 4),
        "reservas_90d_sin_cubrir": int(len(sin_cubrir_90)),
        "demora_promedio_dias_sin_cubrir": round(float(sin_cubrir_90["demora_dias"].mean()), 1) if len(sin_cubrir_90) else 0.0,
        "ordenes_backlog_bloqueadas": int(bloqueadas["aufnr"].nunique()),
        "horas_backlog_bloqueadas": round(float(
            abiertas[abiertas["aufnr"].isin(bloqueadas["aufnr"])]["horas_restantes"].sum()), 1),
        "detalle_bloqueadas": [
            {"aufnr": r["aufnr"], "equnr": r["equnr"], "texto": r["texto_breve"], "horas_restantes": r["horas_restantes"]}
            for _, r in bloqueadas.drop_duplicates("aufnr").iterrows()
        ],
        "materiales_bajo_punto_pedido": material.loc[material["bajo_punto_pedido"] == "S",
                                                      ["matnr", "maktx", "stock_actual", "punto_pedido", "criticidad"]].to_dict("records"),
        "cobertura_por_criticidad_material": {
            str(kk): round(float((g["cobertura"] == "Cubierta").mean()), 4)
            for kk, g in rcrit.merge(material[["matnr", "criticidad"]], on="matnr").groupby("criticidad")
        },
    }

    # ------------------------------------------------------------------ 6. Costo real vs presupuesto OPEX / CAPEX
    ini_2026 = date(2026, 1, 1)
    dias_2026 = (FECHA_CORTE - ini_2026).days + 1
    frac_mes_corte = FECHA_CORTE.day / 31.0  # diciembre 2026

    def ejecutado_presupuesto(anio: int, prorratear: bool) -> dict:
        b = presupuesto[presupuesto["anio"] == anio].copy()
        if prorratear and anio == 2026:
            b["factor"] = b["mes"].map(lambda m: 1.0 if m < 12 else frac_mes_corte)
            b["vigente"] = b["monto_presupuestado_usd"] * b["factor"]
        else:
            b["vigente"] = b["monto_presupuestado_usd"]
        o = orden[(orden["anio"] == anio) & (orden["clase_coste"] == "OPEX")]
        c = orden[(orden["anio"] == anio) & (orden["clase_coste"] == "CAPEX")]
        out = {}
        for tipo, real in (("OPEX", float(o["costo_total"].sum())), ("CAPEX", float(c["costo_total"].sum()))):
            ppto = float(b.loc[b["tipo_coste"] == tipo, "vigente"].sum())
            out[tipo] = {"real": round(real, 2), "presupuesto": round(ppto, 2),
                         "variacion_usd": round(real - ppto, 2),
                         "variacion_pct": round((real - ppto) / ppto, 4) if ppto else None}
        return out

    ytd_2026 = ejecutado_presupuesto(2026, True)
    cierre_2025 = ejecutado_presupuesto(2025, False)
    kpi["presupuesto"] = {
        "ytd_2026": ytd_2026,
        "cierre_2025": cierre_2025,
        "opex_2026_por_centro": [
            {"centro": c, "real": round(float(g["costo_total"].sum()), 2),
             "presupuesto": round(float(presupuesto[(presupuesto["anio"] == 2026) & (presupuesto["tipo_coste"] == "OPEX") &
                                                    (presupuesto["centro_coste"] == c)]["monto_presupuestado_usd"].sum() *
                                          (11 + frac_mes_corte) / 12.0), 2)}
            for c, g in orden[(orden["anio"] == 2026) & (orden["clase_coste"] == "OPEX")].groupby("centro_coste")
        ],
        "capex_2027_presupuesto_parada": round(float(presupuesto[(presupuesto["anio"] == 2027) &
                                                                  (presupuesto["tipo_coste"] == "CAPEX")]["monto_presupuestado_usd"].sum()), 2),
    }

    # ------------------------------------------------------------------ 7. Parada de planta
    p27 = parada[parada["parada_id"] == "PAR-2027-01"].iloc[0]
    a27 = parada_act[parada_act["parada_id"] == "PAR-2027-01"].copy()
    m27 = parada_mat[parada_mat["parada_id"] == "PAR-2027-01"].copy()
    r27 = parada_rec[parada_rec["parada_id"] == "PAR-2027-01"].copy()
    g27 = parada_riesgo[parada_riesgo["parada_id"] == "PAR-2027-01"].copy()
    p26 = parada[parada["parada_id"] == "PAR-2026-01"].iloc[0]
    a26 = parada_act[parada_act["parada_id"] == "PAR-2026-01"].copy()
    # Cadena de la ruta crítica ordenada por inicio plan
    crit = a27[a27["es_critica"] == "S"].sort_values("inicio_plan")
    kpi["parada"] = {
        "planificada": {
            "parada_id": str(p27["parada_id"]), "nombre": str(p27["nombre"]),
            "inicio_plan": str(p27["fecha_inicio_plan"]), "fin_plan": str(p27["fecha_fin_plan"]),
            "duracion_h": round((pd.to_datetime(p27["fecha_fin_plan"]) -
                                  pd.to_datetime(p27["fecha_inicio_plan"])).total_seconds() / 3600, 1),
            "actividades": int(len(a27)), "actividades_criticas": int(len(crit)),
            "ruta_critica": crit["actividad_id"].tolist(),
            "ruta_critica_nombres": crit["actividad"].tolist(),
            "presupuesto_usd": round(float(p27["presupuesto_usd"]), 2),
            "costo_plan_actividades_usd": round(float(a27["costo_plan_usd"].sum()), 2),
            "materiales_requeridos": int(len(m27)),
            "materiales_no_disponibles": int((m27["disponible"] != "Sí").sum()),
            "materiales_en_riesgo": m27[m27["disponible"] != "Sí"][
                ["actividad_id", "descripcion_material", "disponible", "estado_entrega", "fecha_requerida", "fecha_disponibilidad"]].astype(str).to_dict("records"),
            "riesgos": int(len(g27)), "riesgos_altos": int((g27["severidad"] >= 15).sum()),
            "riesgo_max": int(g27["severidad"].max()),
            "recursos_con_sobretiempo": r27[r27["horas_extra_requeridas"] > 0][
                ["recurso", "horas_disponibles", "horas_demandadas", "horas_extra_requeridas"]].to_dict("records"),
            "avance_pct": round(float(a27["avance_pct"].mean()), 1),
        },
        "ejecutada_2026": {
            "parada_id": str(p26["parada_id"]), "nombre": str(p26["nombre"]),
            "inicio_plan": str(p26["fecha_inicio_plan"]), "fin_plan": str(p26["fecha_fin_plan"]),
            "inicio_real": str(p26["fecha_inicio_real"]), "fin_real": str(p26["fecha_fin_real"]),
            "duracion_plan_h": round((pd.to_datetime(p26["fecha_fin_plan"]) - pd.to_datetime(p26["fecha_inicio_plan"])).total_seconds() / 3600, 1),
            "duracion_real_h": round((pd.to_datetime(p26["fecha_fin_real"]) - pd.to_datetime(p26["fecha_inicio_real"])).total_seconds() / 3600, 1),
            "presupuesto_usd": round(float(p26["presupuesto_usd"]), 2),
            "costo_real_usd": round(float(p26["costo_real_usd"]), 2),
            "variacion_pct": round(float(p26["costo_real_usd"]) / float(p26["presupuesto_usd"]) - 1, 4),
            "actividades": int(len(a26)),
            "actividades_criticas": int((a26["es_critica"] == "S").sum()),
            "hallazgos": a26.loc[a26["actividad_id"] == "A065", ["actividad", "duracion_h", "costo_real_usd"]].to_dict("records"),
        },
    }
    return kpi


def _pct(x: float) -> str:
    return f"{x * 100:.1f} %"


def to_markdown(k: dict) -> str:
    c, b, r, cf, rc, pr, pd_ = (k["cumplimiento"], k["backlog"], k["ratio_pm_cm"], k["confiabilidad"],
                                k["repuestos_criticos"], k["presupuesto"], k["parada"])
    y26 = pr["ytd_2026"]
    y25 = pr["cierre_2025"]
    lines = [
        "# Resultados de KPIs (snapshot sintético)",
        "",
        f"Generado automáticamente por `src/kpis.py` a partir de los CSV de `data/`. Fecha de corte: **{k['fecha_corte']}**.",
        "Todos los datos son sintéticos (ver README).",
        "",
        "## Resumen ejecutivo",
        "",
        "| KPI | Resultado | Meta | Lectura |",
        "|---|---:|---:|---|",
        f"| Cumplimiento del programa semanal (2026) | {_pct(c['por_anio'][2026])} | {_pct(c['meta'])} | {c['no_ejecutadas']} órdenes no ejecutadas en su semana |",
        f"| Backlog total | {b['semanas_hombre']:.2f} semanas-hombre ({b['horas_totales']:.0f} h) | ≤ {b['meta_semanas']:.0f} | Capacidad neta: {b['capacidad_semanal_h']:.0f} h/semana |",
        f"| Backlog correctivo | {b['correctivo_semanas_hombre']:.2f} semanas-hombre | — | {_pct(b['correctivo_pct_del_backlog'])} del backlog total |",
        f"| Concentración del backlog correctivo | Top {b['top15_equipos']} equipos ({b['top15_equipos']}/{k['n_equipos']} = 15 %) → {_pct(b['top15_share_correctivo'])} | — | Pareto de bad actors |",
        f"| Horas preventivas + predictivas | {_pct(r['pct_horas_prev_predictivas'])} | {_pct(r['meta_pct_horas'])} | Ratio horas PM+PdM / CM = {r['ratio_horas_prev_corr']:.2f} |",
        f"| Disponibilidad ponderada de flota | {_pct(cf['disponibilidad_flota_ponderada'])} | {_pct(cf['meta_disponibilidad'])} | {cf['equipos_bajo_meta_disponibilidad']} equipos bajo la meta |",
        f"| MTBF / MTTR globales | {cf['mtbf_promedio_h']:.0f} h / {cf['mttr_promedio_h']:.1f} h | — | {cf['fallas_totales']} fallas, {cf['horas_parada_totales']:.0f} h de parada |",
        f"| Repuestos críticos disponibles antes de ejecutar (90 días) | {_pct(rc['disponibilidad_90d'])} | {_pct(rc['meta'])} | {rc['ordenes_backlog_bloqueadas']} órdenes del backlog bloqueadas ({rc['horas_backlog_bloqueadas']:.0f} h) |",
        f"| OPEX 2026 YTD vs. presupuesto prorrateado | {_pct(y26['OPEX']['variacion_pct'])} | — | Real USD {y26['OPEX']['real']:,.0f} vs. ppto. USD {y26['OPEX']['presupuesto']:,.0f} |",
        f"| CAPEX 2026 YTD vs. presupuesto | {_pct(y26['CAPEX']['variacion_pct'])} | — | Real USD {y26['CAPEX']['real']:,.0f} vs. ppto. USD {y26['CAPEX']['presupuesto']:,.0f} |",
        f"| OPEX 2025 vs. presupuesto | {_pct(y25['OPEX']['variacion_pct'])} | — | Cierre completo |",
        f"| CAPEX 2025 vs. presupuesto | {_pct(y25['CAPEX']['variacion_pct'])} | — | Cierre completo |",
        "",
        "## 1. Cumplimiento del programa semanal",
        "",
        f"- Órdenes programadas: **{c['total_programadas']}**; ejecutadas en su semana: **{c['ejecutadas']}**; "
        f"ejecutadas fuera de plazo: **{c['ejecutadas_fuera_plazo']}**; no ejecutadas: **{c['no_ejecutadas']}**.",
        f"- Cumplimiento global: **{_pct(c['pct'])}**; 2025: {_pct(c['por_anio'][2025])}; 2026: {_pct(c['por_anio'][2026])}.",
        "- Por tipo de orden: " + "; ".join(f"{t}: {_pct(v)}" for t, v in c["por_tipo"].items()) + ".",
        "",
        "### Causas de desviación",
        "",
        "| Causa | Órdenes |",
        "|---|---:|",
        *[f"| {k_} | {v} |" for k_, v in c["causas_desviacion"].items()],
        "",
        "## 2. Backlog y Pareto de bad actors",
        "",
        f"- Backlog total: **{b['horas_totales']:.0f} h** = **{b['semanas_hombre']:.2f} semanas-hombre** "
        f"({b['ordenes_abiertas']} órdenes abiertas; capacidad {b['capacidad_semanal_h']:.0f} h/semana).",
        "- Por tipo (horas restantes): " + "; ".join(f"{t}: {v:.0f} h" for t, v in b["por_tipo_horas"].items()) + ".",
        f"- El backlog correctivo ({b['correctivo_horas']:.0f} h) representa **{_pct(b['correctivo_pct_del_backlog'])}** del total.",
        f"- **Top {b['top15_equipos']} equipos (15 % de 60) = {_pct(b['top15_share_correctivo'])} del backlog correctivo.**",
        "",
        "| # | Equipo | Tipo | Horas backlog correctivo | % del total | % acumulado |",
        "|---:|---|---|---:|---:|---:|",
        *[f"| {i} | {e['codigo']} | {e['tipo']} | {e['horas']:.0f} | {_pct(e['participacion'])} | {_pct(e['acumulado'])} |"
          for i, e in enumerate(b["top_equipos_correctivo"], start=1)],
        "",
        "## 3. Ratio preventivo / correctivo",
        "",
        f"- Horas ejecutadas (órdenes OPEX cerradas): Preventivo {r['horas_preventivo']:,.0f} h; Predictivo {r['horas_predictivo']:,.0f} h; "
        f"Correctivo {r['horas_correctivo']:,.0f} h.",
        f"- Participación de horas preventivas + predictivas: **{_pct(r['pct_horas_prev_predictivas'])}** (meta {_pct(r['meta_pct_horas'])}); "
        f"ratio PM+PdM/CM = **{r['ratio_horas_prev_corr']:.2f}**.",
        f"- Por cantidad de órdenes, las preventivas + predictivas son **{_pct(r['pct_ordenes_prev_predictivas'])}** del total: "
        "el correctivo pesa mucho más en horas que en número de órdenes.",
        "",
        "## 4. MTBF, MTTR y disponibilidad",
        "",
        f"- Disponibilidad ponderada de la flota: **{_pct(cf['disponibilidad_flota_ponderada'])}** (meta {_pct(cf['meta_disponibilidad'])}); "
        f"promedio simple: {_pct(cf['disponibilidad_promedio_simple'])}.",
        f"- MTBF global: **{cf['mtbf_promedio_h']:.0f} h**; MTTR global: **{cf['mttr_promedio_h']:.1f} h**; "
        f"{cf['fallas_totales']} fallas con {cf['horas_parada_totales']:,.0f} h de parada no programada.",
        f"- **{cf['equipos_bajo_meta_disponibilidad']} equipos** están bajo la meta de {_pct(cf['meta_disponibilidad'])}.",
        "",
        "| Equipo | Tipo | Disponibilidad | MTBF (h) | MTTR (h) | Fallas | Parada (h) |",
        "|---|---|---:|---:|---:|---:|---:|",
        *[f"| {e['codigo']} | {e['tipo']} | {_pct(e['disponibilidad'])} | {e['mtbf_h']:.0f} | {e['mttr_h']:.1f} | {e['n_fallas']} | {e['downtime_h']:.0f} |"
          for e in cf["peores_disponibilidad"]],
        "",
        "## 5. Disponibilidad de repuestos críticos antes de ejecutar",
        "",
        f"- Últimos 90 días: **{rc['cubiertas_90d']} de {rc['reservas_criticas_90d']} reservas críticas cubiertas a tiempo "
        f"= {_pct(rc['disponibilidad_90d'])}** (meta {_pct(rc['meta'])}).",
        f"- Histórico completo: {_pct(rc['disponibilidad_historica'])} de {rc['reservas_criticas_historicas']} reservas críticas.",
        f"- Órdenes del backlog bloqueadas por repuesto crítico: **{rc['ordenes_backlog_bloqueadas']}** "
        f"({rc['horas_backlog_bloqueadas']:.0f} h restantes).",
        f"- Demora promedio de las reservas no cubiertas: {rc['demora_promedio_dias_sin_cubrir']:.0f} días.",
        "- Materiales bajo punto de pedido: " + "; ".join(
            f"{m['maktx']} (stock {m['stock_actual']} / punto {m['punto_pedido']})" for m in rc["materiales_bajo_punto_pedido"]) + ".",
        "",
        "## 6. Costo real vs. presupuesto OPEX / CAPEX",
        "",
        "| Periodo | Tipo | Real (USD) | Presupuesto (USD) | Variación |",
        "|---|---|---:|---:|---:|",
        f"| 2026 YTD (a la fecha de corte) | OPEX | {y26['OPEX']['real']:,.0f} | {y26['OPEX']['presupuesto']:,.0f} | {_pct(y26['OPEX']['variacion_pct'])} |",
        f"| 2026 YTD (a la fecha de corte) | CAPEX | {y26['CAPEX']['real']:,.0f} | {y26['CAPEX']['presupuesto']:,.0f} | {_pct(y26['CAPEX']['variacion_pct'])} |",
        f"| 2025 cierre | OPEX | {y25['OPEX']['real']:,.0f} | {y25['OPEX']['presupuesto']:,.0f} | {_pct(y25['OPEX']['variacion_pct'])} |",
        f"| 2025 cierre | CAPEX | {y25['CAPEX']['real']:,.0f} | {y25['CAPEX']['presupuesto']:,.0f} | {_pct(y25['CAPEX']['variacion_pct'])} |",
        "",
        "Nota metodológica: el presupuesto OPEX 2026 se prorratea a la fecha de corte (meses completos enero–noviembre y 13/31 de diciembre). "
        "El presupuesto CAPEX se reconoce en el mes planificado de ejecución del proyecto.",
        "",
        "## 7. Parada de planta",
        "",
        f"### Parada mayor planificada {pd_['planificada']['parada_id']}",
        "",
        f"- Ventana: {pd_['planificada']['inicio_plan']} → {pd_['planificada']['fin_plan']} ({pd_['planificada']['duracion_h']:.0f} h).",
        f"- Actividades: {pd_['planificada']['actividades']}; críticas: {pd_['planificada']['actividades_criticas']}.",
        "- Ruta crítica: " + " → ".join(pd_["planificada"]["ruta_critica"]) + ".",
        f"- Presupuesto: USD {pd_['planificada']['presupuesto_usd']:,.0f}; costo planificado de actividades: USD {pd_['planificada']['costo_plan_actividades_usd']:,.0f}.",
        f"- Materiales: {pd_['planificada']['materiales_requeridos']} líneas, {pd_['planificada']['materiales_no_disponibles']} con disponibilidad parcial/no disponible.",
        f"- Riesgos: {pd_['planificada']['riesgos']} registrados, {pd_['planificada']['riesgos_altos']} con severidad ≥ 15 (máx. {pd_['planificada']['riesgo_max']}).",
        "",
        "Materiales en riesgo:",
        "",
        "| Actividad | Material | Disponibilidad | Entrega | Requerido | Disponible desde |",
        "|---|---|---|---|---|---|",
        *[f"| {m['actividad_id']} | {m['descripcion_material']} | {m['disponible']} | {m['estado_entrega']} | {m['fecha_requerida'][:10]} | {m['fecha_disponibilidad'][:10]} |"
          for m in pd_["planificada"]["materiales_en_riesgo"]],
        "",
        "### Parada mayor ejecutada PAR-2026-01",
        "",
        f"- Plan: {pd_['ejecutada_2026']['duracion_plan_h']:.0f} h; real: {pd_['ejecutada_2026']['duracion_real_h']:.0f} h "
        f"({pd_['ejecutada_2026']['fin_real']} vs. plan {pd_['ejecutada_2026']['fin_plan']}).",
        f"- Presupuesto USD {pd_['ejecutada_2026']['presupuesto_usd']:,.0f} vs. costo real USD {pd_['ejecutada_2026']['costo_real_usd']:,.0f} "
        f"(**{_pct(pd_['ejecutada_2026']['variacion_pct'])}**).",
    ]
    if pd_["ejecutada_2026"]["hallazgos"]:
        h = pd_["ejecutada_2026"]["hallazgos"][0]
        lines.append(f"- Hallazgo no previsto: {h['actividad']} ({h['duracion_h']:.0f} h, USD {h['costo_real_usd']:,.0f}), incorporado a la ruta crítica real.")
    return "\n".join(lines) + "\n"


def main() -> None:
    k = compute_all()
    (DATA_DIR / "kpi_snapshot.json").write_text(json.dumps(k, ensure_ascii=False, indent=2), encoding="utf-8")
    DOCS_DIR.mkdir(exist_ok=True)
    (DOCS_DIR / "kpi_resultados.md").write_text(to_markdown(k), encoding="utf-8")
    c, b, r, cf, rc, pr = k["cumplimiento"], k["backlog"], k["ratio_pm_cm"], k["confiabilidad"], k["repuestos_criticos"], k["presupuesto"]
    print("Cumplimiento:", c["pct"], "| 2026:", c["por_anio"][2026], "| 2025:", c["por_anio"][2025])
    print("Backlog:", b["semanas_hombre"], "sem | top15 share:", b["top15_share_correctivo"], "| correctivo:", b["correctivo_semanas_hombre"])
    print("PM+PdM%:", r["pct_horas_prev_predictivas"], "ratio:", r["ratio_horas_prev_corr"])
    print("Disponibilidad flota:", cf["disponibilidad_flota_ponderada"], "| equipos bajo meta:", cf["equipos_bajo_meta_disponibilidad"],
          "| MTBF:", cf["mtbf_promedio_h"], "| MTTR:", cf["mttr_promedio_h"])
    print("Repuestos 90d:", rc["disponibilidad_90d"], "n=", rc["reservas_criticas_90d"], "| bloqueadas:", rc["ordenes_backlog_bloqueadas"], rc["horas_backlog_bloqueadas"])
    print("OPEX 2026:", pr["ytd_2026"]["OPEX"]["variacion_pct"], "| CAPEX 2026:", pr["ytd_2026"]["CAPEX"]["variacion_pct"],
          "| OPEX 2025:", pr["cierre_2025"]["OPEX"]["variacion_pct"], "| CAPEX 2025:", pr["cierre_2025"]["CAPEX"]["variacion_pct"])
    print("Parada 2027:", k["parada"]["planificada"]["duracion_h"], "h | criticas:", k["parada"]["planificada"]["actividades_criticas"],
          "| ruta:", "->".join(k["parada"]["planificada"]["ruta_critica"]))


if __name__ == "__main__":
    main()
