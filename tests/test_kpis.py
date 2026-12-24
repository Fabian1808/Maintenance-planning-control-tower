"""Tests de los KPIs de planificación de mantenimiento.

Verifican que el snapshot versionado coincida con el cálculo reproducible y que
los indicadores clave publicados en el README sean los que produce el pipeline.
"""
from __future__ import annotations

import json
from pathlib import Path

from src.kpis import compute_all

RAIZ = Path(__file__).resolve().parents[1]
SNAPSHOT = RAIZ / "data" / "kpi_snapshot.json"


def _snapshot() -> dict:
    return json.loads(SNAPSHOT.read_text(encoding="utf-8"))


def test_snapshot_sincronizado_con_el_calculo():
    calculado = json.loads(json.dumps(compute_all(), ensure_ascii=False))
    assert calculado == _snapshot()


def test_kpis_clave_publicados():
    k = _snapshot()

    # Cumplimiento del programa: 2026 = 80.2 %, global = 83.6 %
    assert round(k["cumplimiento"]["por_anio"]["2026"], 3) == 0.802
    assert k["cumplimiento"]["no_ejecutadas"] == 210
    assert round(k["cumplimiento"]["pct"], 3) == 0.836

    # Backlog: 4.47 semanas-hombre, correctivo 3.20 y Top 9 = 75.2 %
    assert k["backlog"]["semanas_hombre"] == 4.47
    assert k["backlog"]["correctivo_semanas_hombre"] == 3.2
    assert k["backlog"]["top15_share_correctivo"] == 0.7517
    assert k["backlog"]["horas_totales"] == 2145.6

    # Mantenimiento preventivo/predictivo y confiabilidad
    assert k["ratio_pm_cm"]["pct_horas_prev_predictivas"] == 0.4258
    assert k["confiabilidad"]["disponibilidad_flota_ponderada"] == 0.989
    assert k["confiabilidad"]["equipos_bajo_meta_disponibilidad"] == 3
    assert k["confiabilidad"]["mtbf_promedio_h"] == 1022.2
    assert k["confiabilidad"]["mttr_promedio_h"] == 11.34

    # Presupuesto YTD 2026 y parada mayor 2027
    assert round(k["presupuesto"]["ytd_2026"]["OPEX"]["variacion_pct"], 4) == 0.0267
    assert round(k["presupuesto"]["ytd_2026"]["CAPEX"]["variacion_pct"], 4) == 0.091
    parada = k["parada"]["planificada"]
    assert parada["duracion_h"] == 224.0
    assert parada["actividades"] == 44
    assert parada["actividades_criticas"] == 12
    assert parada["riesgos_altos"] == 4
