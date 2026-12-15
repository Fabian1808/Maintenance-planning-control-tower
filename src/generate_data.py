#!/usr/bin/env python3
"""
Generador de datos sintéticos para el proyecto
"Maintenance Planning Control Tower".

IMPORTANTE
----------
Estos datos son 100 % sintéticos. Imitan la estructura y la semántica de SAP PM
(equipo, ubicación técnica, aviso, orden, operación, reserva, plan de
mantenimiento) para demostrar modelado de datos y analítica de planificación de
mantenimiento. No provienen de ninguna empresa ni de ningún sistema SAP real.

El script es determinista (semilla fija) y genera todos los CSV del directorio
`data/`, además de un resumen de generación y controles de integridad.

Uso:
    python src/generate_data.py
"""

from __future__ import annotations

import json
import math
import random
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Configuración general
# ---------------------------------------------------------------------------

SEED = 20261214
INICIO = date(2025, 1, 1)
CORTE = date(2026, 12, 13)            # domingo: cierre de la semana ISO 2026-W50
CORTE_DT = datetime.combine(CORTE, datetime.min.time()) + timedelta(hours=17)
SEMANA_CORTE = (2026, 50)
CAPACIDAD_SEMANAL_H = 480.0           # horas-hombre netas para órdenes (12 equivalentes)
META_CUMPLIMIENTO = 0.90
META_DISPONIBILIDAD = 0.95
META_BACKLOG_SEMANAS = 4.0
META_REPUESTOS_CRITICOS = 0.95

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"

rng = np.random.default_rng(SEED)
random.seed(SEED)

# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------


def fdate(d: date | None) -> str:
    return d.strftime("%Y-%m-%d") if d else ""


def fdt(dt: datetime | None) -> str:
    return dt.strftime("%Y-%m-%d %H:%M") if dt else ""


def iso_week(d: date) -> str:
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def week_start(iso_year: int, iso_week_num: int) -> date:
    return date.fromisocalendar(iso_year, iso_week_num, 1)


def r2(x: float) -> float:
    return float(round(float(x), 2))


def clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def lognorm(mean: float, sigma: float) -> float:
    """Muestreo lognormal con media aproximada `mean`."""
    mu = math.log(max(mean, 0.1)) - 0.5 * sigma**2
    return float(rng.lognormal(mu, sigma))


def poisson_times(rate_per_year: float, start: date, end: date, trend: float = 1.0) -> list[date]:
    """Proceso de Poisson no homogéneo simple por rechazo (tasa anual constante)."""
    out: list[date] = []
    days = (end - start).days
    lam = rate_per_year * trend / 365.0
    t = 0.0
    while True:
        t += rng.exponential(1.0 / lam)
        if t > days:
            break
        out.append(start + timedelta(days=int(t)))
    return out


def add_workdays(dt: datetime, days: float) -> datetime:
    """Suma días calendario (la planta opera 24/7; se documenta el supuesto)."""
    return dt + timedelta(days=days)


def pct(num: float, den: float) -> float:
    return float(num / den) if den else 0.0


# ---------------------------------------------------------------------------
# 1. Datos maestros: ubicaciones técnicas
# ---------------------------------------------------------------------------

UBICACIONES = [
    dict(tplnr="PL01", pltxt="Planta Concentradora", nivel=1, tplnr_superior="",
         proceso="Planta", centro_coste="", responsable="Gerencia de Planta"),
    dict(tplnr="PL01-CH", pltxt="Chancado", nivel=2, tplnr_superior="PL01",
         proceso="Chancado", centro_coste="4110-CHAN", responsable="J. Quispe"),
    dict(tplnr="PL01-MO", pltxt="Molienda", nivel=2, tplnr_superior="PL01",
         proceso="Molienda", centro_coste="4110-MOLI", responsable="M. Salazar"),
    dict(tplnr="PL01-FL", pltxt="Flotación", nivel=2, tplnr_superior="PL01",
         proceso="Flotación", centro_coste="4110-FLOT", responsable="R. Cárdenas"),
    dict(tplnr="PL01-EF", pltxt="Espesamiento y Filtrado", nivel=2, tplnr_superior="PL01",
         proceso="Espesamiento y Filtrado", centro_coste="4110-ESFI", responsable="L. Paredes"),
    dict(tplnr="PL01-SV", pltxt="Servicios e Infraestructura", nivel=2, tplnr_superior="PL01",
         proceso="Servicios", centro_coste="4110-SERV", responsable="C. Rojas"),
    dict(tplnr="PL01-MN", pltxt="Operaciones Mina", nivel=2, tplnr_superior="PL01",
         proceso="Mina", centro_coste="4110-MINA", responsable="P. Huamán"),
]

# ---------------------------------------------------------------------------
# 2. Datos maestros: equipos
# ---------------------------------------------------------------------------

# (codigo, tipo, ubicación, criticidad, fabricante, modelo, potencia_kw, horas_operacion_anual, año_puesta_marcha)
EQUIPOS_DEF = [
    # Chancado
    ("CH-PR-01", "Chancadora", "PL01-CH", "A", "Metso", "C160", 315, 7200, 2013),
    ("CH-SE-01", "Chancadora", "PL01-CH", "A", "Metso", "HP500", 315, 7200, 2014),
    ("CH-TE-01", "Chancadora", "PL01-CH", "B", "Sandvik", "CH660", 250, 6900, 2016),
    ("FA-01", "Faja transportadora", "PL01-CH", "B", "Continental", "ST-1600", 75, 6800, 2013),
    ("FA-02", "Faja transportadora", "PL01-CH", "C", "Continental", "ST-1200", 55, 6600, 2015),
    ("VE-01", "Ventilador", "PL01-CH", "C", "Howden", "VX-900", 90, 7000, 2014),
    # Molienda
    ("MI-SA-01", "Molino SAG", "PL01-MO", "A", "Metso", "8.5 x 5.4 m", 8500, 8000, 2012),
    ("MI-BO-01", "Molino de bolas", "PL01-MO", "A", "Metso", "6.1 x 8.2 m", 4200, 7900, 2012),
    ("MI-BO-02", "Molino de bolas", "PL01-MO", "A", "Metso", "6.1 x 8.2 m", 4200, 7900, 2013),
    ("BA-PU-01", "Bomba de pulpa", "PL01-MO", "A", "Warman", "450 MCR", 450, 7600, 2015),
    ("BA-PU-02", "Bomba de pulpa", "PL01-MO", "A", "Warman", "450 MCR", 450, 7600, 2015),
    ("BA-PU-03", "Bomba de pulpa", "PL01-MO", "B", "Warman", "350 MCR", 315, 7500, 2016),
    ("BA-PU-04", "Bomba de pulpa", "PL01-MO", "B", "Warman", "350 MCR", 315, 7500, 2016),
    ("BA-PU-05", "Bomba de pulpa", "PL01-MO", "A", "Warman", "450 MCR", 450, 7600, 2017),
    ("BA-PU-06", "Bomba de pulpa", "PL01-MO", "C", "Warman", "250 MCR", 200, 7200, 2018),
    ("VE-02", "Ventilador", "PL01-MO", "B", "Howden", "VX-1200", 160, 7400, 2013),
    ("VE-03", "Ventilador", "PL01-MO", "C", "Howden", "VX-800", 75, 7200, 2016),
    ("FA-03", "Faja transportadora", "PL01-MO", "C", "Continental", "ST-1000", 45, 6500, 2017),
    # Flotación
    ("CE-FL-01", "Celda de flotación", "PL01-FL", "B", "Outotec", "OK-160", 160, 7800, 2014),
    ("CE-FL-02", "Celda de flotación", "PL01-FL", "B", "Outotec", "OK-160", 160, 7800, 2014),
    ("CE-FL-03", "Celda de flotación", "PL01-FL", "B", "Outotec", "OK-160", 160, 7800, 2014),
    ("CE-FL-04", "Celda de flotación", "PL01-FL", "A", "Outotec", "OK-160", 160, 7800, 2014),
    ("CE-FL-05", "Celda de flotación", "PL01-FL", "B", "Outotec", "OK-160", 160, 7800, 2015),
    ("CE-FL-06", "Celda de flotación", "PL01-FL", "B", "Outotec", "OK-160", 160, 7800, 2015),
    ("CE-FL-07", "Celda de flotación", "PL01-FL", "B", "Outotec", "OK-300", 250, 7800, 2016),
    ("CE-FL-08", "Celda de flotación", "PL01-FL", "B", "Outotec", "OK-300", 250, 7800, 2016),
    ("CE-FL-09", "Celda de flotación", "PL01-FL", "C", "Outotec", "OK-300", 250, 7800, 2016),
    ("CE-FL-10", "Celda de flotación", "PL01-FL", "C", "Outotec", "OK-300", 250, 7800, 2017),
    ("CE-FL-11", "Celda de flotación", "PL01-FL", "C", "Outotec", "OK-100", 110, 7500, 2017),
    ("CE-FL-12", "Celda de flotación", "PL01-FL", "C", "Outotec", "OK-100", 110, 7500, 2018),
    ("BA-PU-07", "Bomba de pulpa", "PL01-FL", "B", "Warman", "300 MCR", 250, 7400, 2015),
    ("BA-PU-08", "Bomba de pulpa", "PL01-FL", "B", "Warman", "300 MCR", 250, 7400, 2016),
    ("BA-PU-09", "Bomba de pulpa", "PL01-FL", "A", "Warman", "300 MCR", 250, 7600, 2016),
    ("BA-PU-10", "Bomba de pulpa", "PL01-FL", "C", "Warman", "200 MCR", 160, 7200, 2018),
    ("BA-PU-11", "Bomba de pulpa", "PL01-FL", "C", "Warman", "200 MCR", 160, 7200, 2019),
    ("VE-04", "Ventilador", "PL01-FL", "C", "Howden", "VX-800", 75, 7300, 2015),
    ("VE-05", "Ventilador", "PL01-FL", "B", "Howden", "VX-900", 90, 7400, 2016),
    # Espesamiento y filtrado
    ("ES-01", "Espesador", "PL01-EF", "A", "FLSmidth", "38 m", 110, 7700, 2012),
    ("ES-02", "Espesador", "PL01-EF", "B", "FLSmidth", "30 m", 90, 7600, 2013),
    ("FI-01", "Filtro", "PL01-EF", "B", "FLSmidth", "AFP-48", 160, 7400, 2013),
    ("FI-02", "Filtro", "PL01-EF", "A", "FLSmidth", "AFP-48", 160, 7400, 2014),
    ("FI-03", "Filtro", "PL01-EF", "C", "FLSmidth", "AFP-36", 132, 7200, 2016),
    ("FA-04", "Faja transportadora", "PL01-EF", "C", "Continental", "ST-800", 37, 6400, 2017),
    ("VE-06", "Ventilador", "PL01-EF", "C", "Howden", "VX-600", 45, 7000, 2018),
    # Servicios
    ("BA-AG-01", "Bomba de agua", "PL01-SV", "B", "Grundfos", "NK 150", 110, 6200, 2014),
    ("BA-AG-02", "Bomba de agua", "PL01-SV", "B", "Grundfos", "NK 150", 110, 6200, 2015),
    ("BA-AG-03", "Bomba de agua", "PL01-SV", "C", "Grundfos", "NK 100", 75, 6000, 2016),
    ("BA-AG-04", "Bomba de agua", "PL01-SV", "C", "Grundfos", "NK 100", 75, 6000, 2018),
    ("CO-01", "Compresor", "PL01-SV", "B", "Atlas Copco", "GA-160", 160, 7200, 2014),
    ("CO-02", "Compresor", "PL01-SV", "B", "Atlas Copco", "GA-160", 160, 7200, 2015),
    ("CO-03", "Compresor", "PL01-SV", "C", "Atlas Copco", "GA-110", 110, 7000, 2016),
    ("CO-04", "Compresor", "PL01-SV", "C", "Atlas Copco", "GA-110", 110, 7000, 2018),
    ("FA-05", "Faja transportadora", "PL01-SV", "C", "Continental", "ST-800", 37, 6200, 2019),
    # Mina
    ("SC-01", "Scoop", "PL01-MN", "B", "Sandvik", "LH-514", 250, 5200, 2017),
    ("SC-02", "Scoop", "PL01-MN", "A", "Sandvik", "LH-514", 250, 5200, 2017),
    ("SC-03", "Scoop", "PL01-MN", "B", "Sandvik", "LH-517", 315, 5300, 2018),
    ("SC-04", "Scoop", "PL01-MN", "C", "Sandvik", "LH-410", 180, 5000, 2019),
    ("JU-01", "Jumbo", "PL01-MN", "A", "Epiroc", "Boomer E2", 90, 4800, 2016),
    ("JU-02", "Jumbo", "PL01-MN", "B", "Epiroc", "Boomer E2", 90, 4800, 2017),
    ("JU-03", "Jumbo", "PL01-MN", "C", "Epiroc", "Boomer S2", 75, 4600, 2019),
]

BAD_ACTORS = {"MI-SA-01", "CH-SE-01", "MI-BO-02", "BA-PU-02", "BA-PU-05",
              "BA-PU-09", "CE-FL-04", "SC-02", "JU-01"}

TIPO_META = {
    "Chancadora": dict(eqart="CHAN", tasa_fallas=6.0, down_h=12.0, down_sigma=0.55,
                       labor_h=26.0, labor_sigma=0.45, horas_anuales=7200),
    "Molino SAG": dict(eqart="MOLI", tasa_fallas=7.5, down_h=34.0, down_sigma=0.6,
                       labor_h=64.0, labor_sigma=0.5, horas_anuales=8000),
    "Molino de bolas": dict(eqart="MOLI", tasa_fallas=8.0, down_h=22.0, down_sigma=0.55,
                            labor_h=40.0, labor_sigma=0.45, horas_anuales=7900),
    "Bomba de pulpa": dict(eqart="BOMB", tasa_fallas=7.5, down_h=7.0, down_sigma=0.5,
                           labor_h=11.0, labor_sigma=0.4, horas_anuales=7600),
    "Celda de flotación": dict(eqart="FLOT", tasa_fallas=3.5, down_h=5.0, down_sigma=0.5,
                               labor_h=8.0, labor_sigma=0.4, horas_anuales=7800),
    "Scoop": dict(eqart="MOVI", tasa_fallas=10.0, down_h=11.0, down_sigma=0.6,
                  labor_h=18.0, labor_sigma=0.45, horas_anuales=5200),
    "Jumbo": dict(eqart="MOVI", tasa_fallas=8.5, down_h=12.0, down_sigma=0.6,
                  labor_h=20.0, labor_sigma=0.45, horas_anuales=4800),
    "Ventilador": dict(eqart="VENT", tasa_fallas=3.0, down_h=8.0, down_sigma=0.5,
                       labor_h=13.0, labor_sigma=0.4, horas_anuales=7300),
    "Faja transportadora": dict(eqart="FAJA", tasa_fallas=5.0, down_h=7.0, down_sigma=0.5,
                                labor_h=12.0, labor_sigma=0.4, horas_anuales=6600),
    "Espesador": dict(eqart="ESPE", tasa_fallas=3.0, down_h=10.0, down_sigma=0.55,
                      labor_h=16.0, labor_sigma=0.45, horas_anuales=7700),
    "Filtro": dict(eqart="FILT", tasa_fallas=5.5, down_h=7.0, down_sigma=0.5,
                   labor_h=10.0, labor_sigma=0.4, horas_anuales=7400),
    "Bomba de agua": dict(eqart="BOMB", tasa_fallas=4.0, down_h=5.0, down_sigma=0.45,
                          labor_h=8.0, labor_sigma=0.35, horas_anuales=6200),
    "Compresor": dict(eqart="SERV", tasa_fallas=5.0, down_h=8.0, down_sigma=0.5,
                      labor_h=12.0, labor_sigma=0.4, horas_anuales=7200),
}

# ---------------------------------------------------------------------------
# 3. Modos de falla y planes de mantenimiento
# ---------------------------------------------------------------------------

# codigo: (descripción, peso, multiplicador de parada, multiplicador de horas de reparación)
MODOS_FALLA = {
    "Chancadora": {
        "FAT-DES": ("Desgaste de cóncavas / mantle", 30, 0.8, 0.9),
        "FAT-ROD": ("Falla de rodamiento de eje principal", 20, 1.5, 1.6),
        "FAT-HID": ("Fuga o falla del sistema hidráulico", 20, 0.7, 1.0),
        "FAT-ELE": ("Falla eléctrica de motor o protección", 15, 1.2, 0.9),
        "FAT-OBS": ("Atoro / obstrucción en cámara de chancado", 15, 0.5, 0.6),
    },
    "Molino SAG": {
        "FAT-DES": ("Desgaste crítico de revestimientos", 30, 1.2, 1.3),
        "FAT-ROD": ("Falla de rodamiento / chumacera", 18, 2.0, 2.0),
        "FAT-LUB": ("Falla del sistema de lubricación", 20, 1.0, 1.1),
        "FAT-ELE": ("Falla del motor anillo o protección", 12, 1.8, 1.4),
        "FAT-HID": ("Falla del sistema hidráulico de freno", 10, 0.8, 1.0),
        "FAT-OBS": ("Atoro de carga / trommel", 10, 0.6, 0.7),
    },
    "Molino de bolas": {
        "FAT-DES": ("Desgaste de revestimientos y pernos", 30, 1.0, 1.2),
        "FAT-ROD": ("Falla de rodamiento / chumacera", 16, 1.8, 1.8),
        "FAT-LUB": ("Falla del sistema de lubricación", 20, 0.9, 1.0),
        "FAT-ELE": ("Falla de motor o acoplamiento", 14, 1.5, 1.2),
        "FAT-OBS": ("Atoro de carga / descarga", 20, 0.5, 0.6),
    },
    "Bomba de pulpa": {
        "FAT-SEL": ("Falla de sello mecánico", 32, 0.7, 0.8),
        "FAT-ROD": ("Falla de rodamientos", 22, 1.2, 1.3),
        "FAT-DES": ("Desgaste de impulsor / carcasa", 20, 0.9, 1.1),
        "FAT-OBS": ("Obstrucción por sólidos", 16, 0.6, 0.7),
        "FAT-ELE": ("Falla eléctrica del motor", 10, 1.5, 1.0),
    },
    "Celda de flotación": {
        "FAT-ROD": ("Falla de rodamiento del agitador", 28, 1.2, 1.4),
        "FAT-ELE": ("Falla de motor / variador", 22, 1.2, 1.0),
        "FAT-INS": ("Falla de instrumentación de nivel", 20, 0.5, 0.6),
        "FAT-OBS": ("Obstrucción de tubería / válvula", 20, 0.6, 0.7),
        "FAT-DES": ("Desgaste de rotor / estator", 10, 0.8, 1.1),
    },
    "Scoop": {
        "FAT-HID": ("Falla hidráulica de brazo o dirección", 32, 1.0, 1.0),
        "FAT-MOT": ("Falla de motor diésel", 20, 1.4, 1.5),
        "FAT-TRA": ("Falla de transmisión / convertidor", 18, 1.6, 1.7),
        "FAT-ELE": ("Falla eléctrica / batería", 15, 0.6, 0.6),
        "FAT-EST": ("Daño estructural / balde", 15, 0.8, 1.0),
    },
    "Jumbo": {
        "FAT-HID": ("Falla hidráulica de avance o percusión", 35, 1.0, 1.0),
        "FAT-MOT": ("Falla de motor diésel", 18, 1.5, 1.5),
        "FAT-ELE": ("Falla eléctrica / control", 17, 0.7, 0.7),
        "FAT-EST": ("Daño estructural de brazo", 15, 1.2, 1.3),
        "FAT-TRA": ("Falla de transmisión", 15, 1.4, 1.5),
    },
    "Ventilador": {
        "FAT-ROD": ("Falla de rodamientos", 35, 1.2, 1.3),
        "FAT-VIB": ("Vibración excesiva / desbalance", 25, 0.8, 1.0),
        "FAT-ELE": ("Falla de motor", 20, 1.2, 1.0),
        "FAT-COR": ("Corrosión de álabes / carcasa", 20, 0.6, 0.9),
    },
    "Faja transportadora": {
        "FAT-ROD": ("Falla de rodillo / polín", 30, 0.6, 0.7),
        "FAT-DES": ("Desgaste o corte de cinta", 25, 1.0, 1.2),
        "FAT-EST": ("Desalineación / atoro", 25, 0.5, 0.6),
        "FAT-ELE": ("Falla de motor o reductor", 20, 1.4, 1.3),
    },
    "Espesador": {
        "FAT-EST": ("Sobrecarga del rastrillo", 30, 1.2, 1.3),
        "FAT-HID": ("Falla del sistema hidráulico", 25, 1.0, 1.1),
        "FAT-ELE": ("Falla de motor / reductor", 25, 1.4, 1.2),
        "FAT-COR": ("Corrosión de estructura", 20, 0.7, 1.0),
    },
    "Filtro": {
        "FAT-DES": ("Desgaste de telas / placas", 35, 0.8, 0.9),
        "FAT-HID": ("Falla hidráulica de cierre", 25, 1.2, 1.1),
        "FAT-INS": ("Falla de instrumentación", 20, 0.5, 0.6),
        "FAT-OBS": ("Obstrucción de canaletas", 20, 0.6, 0.7),
    },
    "Bomba de agua": {
        "FAT-SEL": ("Falla de sello mecánico", 35, 0.7, 0.7),
        "FAT-ROD": ("Falla de rodamientos", 25, 1.1, 1.2),
        "FAT-ELE": ("Falla eléctrica", 20, 1.2, 0.9),
        "FAT-OBS": ("Obstrucción / cavitación", 20, 0.6, 0.7),
    },
    "Compresor": {
        "FAT-ROD": ("Falla de rodamientos", 25, 1.1, 1.2),
        "FAT-LUB": ("Falla de lubricación / aceite", 25, 1.0, 1.1),
        "FAT-ELE": ("Falla de motor / control", 20, 1.2, 1.0),
        "FAT-VIB": ("Vibración excesiva", 15, 0.8, 0.9),
        "FAT-FUG": ("Fuga de aire en circuito", 15, 0.4, 0.5),
    },
}

# Plantillas de planes: (nombre, estrategia, tipo_orden, intervalo_dias, horas_estandar, duracion_h, material_clave)
PLANES_POR_TIPO = {
    "Chancadora": [
        ("Inspección de cóncavas y holguras", "Inspección", "PM01", 30, 6.0, 8.0, None),
        ("Lubricación de sistema hidráulico", "Lubricación", "PM01", 30, 3.0, 4.0, "ACEITE-HID"),
        ("Análisis de vibraciones y termografía", "Predictivo", "PM03", 30, 4.0, 6.0, "SENSOR-VIB"),
    ],
    "Molino SAG": [
        ("Inspección de revestimientos y trommel", "Inspección", "PM01", 30, 8.0, 10.0, None),
        ("Lubricación y análisis de aceite de chumaceras", "Lubricación", "PM01", 15, 5.0, 6.0, "ACEITE-SAG"),
        ("Cambio de revestimientos (reline)", "Cambio", "PM01", 180, 120.0, 132.0, "KIT-REV-SAG"),
        ("Análisis de vibraciones y termografía", "Predictivo", "PM03", 30, 6.0, 8.0, "SENSOR-VIB"),
    ],
    "Molino de bolas": [
        ("Inspección de revestimientos y pernos", "Inspección", "PM01", 30, 6.0, 8.0, None),
        ("Lubricación de piñón y corona", "Lubricación", "PM01", 15, 4.0, 5.0, "ACEITE-MOL"),
        ("Cambio de revestimientos", "Cambio", "PM01", 240, 72.0, 80.0, "KIT-REV-MB"),
        ("Análisis de vibraciones", "Predictivo", "PM03", 30, 4.0, 6.0, "SENSOR-VIB"),
    ],
    "Bomba de pulpa": [
        ("Inspección de sellos, vibración y temperatura", "Inspección", "PM01", 30, 4.0, 5.0, None),
        ("Lubricación de rodamientos", "Lubricación", "PM01", 30, 2.0, 2.5, "GRASA-EP2"),
        ("Análisis de vibraciones", "Predictivo", "PM03", 30, 3.0, 4.0, "SENSOR-VIB"),
    ],
    "Celda de flotación": [
        ("Inspección de rotor, estator y nivel", "Inspección", "PM01", 30, 3.0, 4.0, None),
        ("Lubricación de accionamiento", "Lubricación", "PM01", 30, 2.0, 2.5, "GRASA-EP2"),
        ("Medición de aislamiento y vibración", "Predictivo", "PM03", 90, 3.0, 4.0, "SENSOR-VIB"),
    ],
    "Scoop": [
        ("Inspección hidráulica y de neumáticos", "Inspección", "PM01", 15, 4.0, 5.0, None),
        ("Servicio de motor y cambio de aceite", "Cambio", "PM01", 30, 5.0, 6.0, "ACEITE-MOT"),
        ("Análisis de aceite y diagnóstico", "Predictivo", "PM03", 30, 2.0, 2.5, "KIT-ACEITE"),
    ],
    "Jumbo": [
        ("Inspección hidráulica y de avance", "Inspección", "PM01", 15, 5.0, 6.0, None),
        ("Servicio de motor y lubricación", "Cambio", "PM01", 30, 5.0, 6.0, "ACEITE-MOT"),
        ("Análisis de aceite y diagnóstico", "Predictivo", "PM03", 30, 2.0, 2.5, "KIT-ACEITE"),
    ],
    "Ventilador": [
        ("Inspección de rodamientos y correas", "Inspección", "PM01", 30, 3.0, 4.0, None),
        ("Análisis de vibraciones", "Predictivo", "PM03", 90, 3.0, 4.0, "SENSOR-VIB"),
    ],
    "Faja transportadora": [
        ("Inspección de polines, tensor y alineación", "Inspección", "PM01", 15, 3.0, 4.0, None),
        ("Revisión de empalmes y limpieza", "Inspección", "PM01", 30, 4.0, 5.0, None),
    ],
    "Espesador": [
        ("Inspección de rastrillo y transmisión", "Inspección", "PM01", 30, 4.0, 5.0, None),
        ("Lubricación general", "Lubricación", "PM01", 30, 2.0, 2.5, "GRASA-EP2"),
    ],
    "Filtro": [
        ("Inspección de telas, placas e hidráulica", "Inspección", "PM01", 15, 4.0, 5.0, None),
        ("Lavado y prueba de presión", "Inspección", "PM01", 30, 3.0, 4.0, None),
    ],
    "Bomba de agua": [
        ("Inspección de sellos y alineamiento", "Inspección", "PM01", 30, 3.0, 4.0, None),
        ("Lubricación de rodamientos", "Lubricación", "PM01", 30, 2.0, 2.5, "GRASA-EP2"),
    ],
    "Compresor": [
        ("Inspección de filtros, correas y temperatura", "Inspección", "PM01", 30, 4.0, 5.0, None),
        ("Análisis de aceite y vibración", "Predictivo", "PM03", 90, 3.0, 4.0, "SENSOR-VIB"),
    ],
}

# ---------------------------------------------------------------------------
# 4. Catálogo de repuestos y materiales
# ---------------------------------------------------------------------------

# matnr, descripción, tipo, UM, precio, stock, stock seguridad, punto pedido,
# lead time días, criticidad, almacén, proveedor, tipos de equipo, peso de uso
MATERIALES_DEF = [
    ("10000101", "Sello mecánico bomba de pulpa 6/4", "Repuesto crítico", "UN", 1850, 3, 6, 8, 45, "A",
     "ALM-01", "Flowserve", ["Bomba de pulpa"], 5.0),
    ("10000102", "Rodamiento de rodillos molino SAG", "Repuesto crítico", "UN", 9400, 1, 2, 2, 60, "A",
     "ALM-01", "SKF", ["Molino SAG"], 3.0),
    ("10000103", "Juego de revestimientos molino SAG", "Repuesto crítico", "JGO", 185000, 1, 1, 1, 90, "A",
     "ALM-02", "ME Elecmetal", ["Molino SAG"], 0.35),
    ("10000104", "Juego de revestimientos molino de bolas", "Repuesto crítico", "JGO", 96000, 2, 1, 1, 75, "A",
     "ALM-02", "ME Elecmetal", ["Molino de bolas"], 0.4),
    ("10000105", "Cóncavas chancadora primaria", "Repuesto crítico", "JGO", 42000, 2, 2, 3, 70, "A",
     "ALM-02", "Metso", ["Chancadora"], 0.8),
    ("10000106", "Manto y bowl liner chancadora secundaria", "Repuesto crítico", "JGO", 28500, 1, 2, 2, 60, "A",
     "ALM-02", "Metso", ["Chancadora"], 0.8),
    ("10000107", "Rotor y estator celda de flotación", "Repuesto crítico", "JGO", 7800, 4, 2, 3, 45, "A",
     "ALM-01", "Outotec", ["Celda de flotación"], 1.0),
    ("10000108", "Kit de sellos hidráulicos scoop", "Repuesto crítico", "KIT", 4200, 2, 2, 3, 40, "A",
     "ALM-01", "Sandvik", ["Scoop"], 1.2),
    ("10000109", "Kit de sellos hidráulicos jumbo", "Repuesto crítico", "KIT", 3900, 3, 2, 2, 40, "B",
     "ALM-01", "Epiroc", ["Jumbo"], 1.2),
    ("10000110", "Variador de frecuencia 250 kW", "Repuesto crítico", "UN", 22000, 0, 1, 1, 120, "A",
     "ALM-03", "ABB", ["Chancadora", "Molino de bolas", "Bomba de pulpa"], 0.3),
    ("10000111", "Rodamiento de bolas 22320", "Repuesto", "UN", 620, 8, 4, 6, 30, "B",
     "ALM-01", "SKF", ["Bomba de pulpa", "Ventilador", "Faja transportadora"], 4.0),
    ("10000112", "Sello mecánico bomba de agua", "Repuesto", "UN", 480, 6, 3, 4, 25, "B",
     "ALM-01", "Grundfos", ["Bomba de agua"], 3.0),
    ("10000113", "Impulsor bomba de pulpa 350 MCR", "Repuesto", "UN", 5400, 2, 1, 2, 55, "B",
     "ALM-02", "Warman", ["Bomba de pulpa"], 1.5),
    ("10000114", "Tela filtrante filtro prensa", "Repuesto", "UN", 1250, 12, 6, 8, 35, "B",
     "ALM-01", "FLSmidth", ["Filtro"], 3.0),
    ("10000115", "Placa filtrante 1200 mm", "Repuesto", "UN", 980, 10, 4, 6, 40, "B",
     "ALM-01", "FLSmidth", ["Filtro"], 2.0),
    ("10000116", "Sensor de vibración ATEX", "Repuesto", "UN", 1450, 5, 4, 5, 30, "B",
     "ALM-03", "SKF", ["Molino SAG", "Molino de bolas", "Bomba de pulpa", "Ventilador", "Celda de flotación"], 4.0),
    ("10000117", "Sensor de nivel radar", "Repuesto", "UN", 2100, 3, 2, 3, 35, "B",
     "ALM-03", "Endress+Hauser", ["Celda de flotación", "Espesador"], 2.0),
    ("10000118", "Polín de carga 35° x 800 mm", "Repuesto", "UN", 180, 40, 30, 35, 15, "C",
     "ALM-01", "Continental", ["Faja transportadora"], 5.0),
    ("10000119", "Empalme vulcanizado cinta ST", "Consumible", "UN", 720, 14, 8, 10, 20, "B",
     "ALM-01", "Continental", ["Faja transportadora"], 3.0),
    ("10000120", "Aceite sintético ISO VG 320", "Consumible", "LT", 18, 900, 600, 700, 20, "B",
     "ALM-04", "Shell", ["Molino SAG", "Molino de bolas"], 5.0),
    ("10000121", "Aceite hidráulico ISO HM 46", "Consumible", "LT", 12, 1200, 800, 900, 20, "B",
     "ALM-04", "Shell", ["Chancadora", "Scoop", "Jumbo", "Espesador", "Filtro"], 5.0),
    ("10000122", "Grasa EP-2", "Consumible", "KG", 14, 600, 400, 450, 20, "C",
     "ALM-04", "Mobil", ["Bomba de pulpa", "Celda de flotación", "Espesador", "Bomba de agua"], 6.0),
    ("10000123", "Aceite motor diésel 15W-40", "Consumible", "LT", 9, 1500, 900, 1000, 25, "C",
     "ALM-04", "Mobil", ["Scoop", "Jumbo"], 6.0),
    ("10000124", "Kit de análisis de aceite", "Consumible", "KIT", 90, 60, 30, 40, 10, "C",
     "ALM-03", "Bureau Veritas", ["Scoop", "Jumbo"], 4.0),
    ("10000125", "Filtro de aire compresor", "Consumible", "UN", 240, 18, 10, 12, 20, "C",
     "ALM-01", "Atlas Copco", ["Compresor"], 5.0),
    ("10000126", "Filtro de aceite compresor", "Consumible", "UN", 190, 16, 10, 12, 20, "C",
     "ALM-01", "Atlas Copco", ["Compresor"], 4.0),
    ("10000127", "Filtro de aire motor diésel", "Consumible", "UN", 210, 22, 12, 16, 25, "C",
     "ALM-01", "Sandvik", ["Scoop", "Jumbo"], 4.0),
    ("10000128", "Correa trapezoidal SPB", "Consumible", "UN", 95, 28, 15, 20, 15, "C",
     "ALM-01", "Gates", ["Ventilador", "Compresor"], 3.0),
    ("10000129", "Perno de revestimiento SAG", "Consumible", "UN", 85, 240, 150, 180, 30, "B",
     "ALM-02", "ME Elecmetal", ["Molino SAG"], 4.0),
    ("10000130", "Perno de revestimiento molino de bolas", "Consumible", "UN", 55, 300, 200, 220, 30, "C",
     "ALM-02", "ME Elecmetal", ["Molino de bolas"], 4.0),
    ("10000131", "Trommel SAG unidad", "Repuesto crítico", "UN", 48000, 0, 0, 1, 110, "A",
     "ALM-02", "Metso", ["Molino SAG"], 0.2),
    ("10000132", "Sello de chumacera molino SAG", "Repuesto", "UN", 3600, 2, 2, 2, 50, "A",
     "ALM-02", "Metso", ["Molino SAG"], 0.8),
    ("10000133", "Revestimiento cerámico celda flotación", "Consumible", "M2", 340, 40, 20, 25, 35, "C",
     "ALM-01", "Outotec", ["Celda de flotación"], 2.0),
    ("10000134", "Kit de frenos y neumáticos scoop", "Repuesto", "KIT", 6200, 1, 1, 2, 45, "B",
     "ALM-01", "Sandvik", ["Scoop"], 0.8),
    ("10000135", "Manguera hidráulica alta presión", "Consumible", "M", 85, 120, 60, 80, 15, "C",
     "ALM-01", "Epiroc", ["Scoop", "Jumbo"], 4.0),
]

PESO_USO_DEFAULT = 3.0

MATERIAL_CODES = {
    "SELLO-PU": "10000101", "ROD-SAG": "10000102", "KIT-REV-SAG": "10000103",
    "KIT-REV-MB": "10000104", "CONCAVA": "10000105", "MANTO-SE": "10000106",
    "ROTOR-CELDA": "10000107", "KIT-SCOOP": "10000108", "KIT-JUMBO": "10000109",
    "VFD": "10000110", "ROD-22320": "10000111", "SELLO-AGUA": "10000112",
    "IMPULSOR": "10000113", "TELA-FILTRO": "10000114", "PLACA-FILTRO": "10000115",
    "SENSOR-VIB": "10000116", "SENSOR-NIVEL": "10000117", "POLIN": "10000118",
    "EMPALME": "10000119", "ACEITE-SAG": "10000120", "ACEITE-HID": "10000121",
    "GRASA-EP2": "10000122", "ACEITE-MOT": "10000123", "KIT-ACEITE": "10000124",
    "FILTRO-AIRE-COM": "10000125", "FILTRO-ACEITE-COM": "10000126",
    "FILTRO-MOT": "10000127", "CORREA": "10000128", "PERNO-SAG": "10000129",
    "PERNO-MB": "10000130", "TROMMEL": "10000131", "SELLO-CHUM": "10000132",
    "REV-CERAMICO": "10000133", "KIT-FRENOS": "10000134", "MANGUERA": "10000135",
    "ACEITE-MOL": "10000120",
}

# ---------------------------------------------------------------------------
# 5. Construcción de datos maestros
# ---------------------------------------------------------------------------


def construir_ubicaciones() -> pd.DataFrame:
    cols = ["tplnr", "pltxt", "nivel", "tplnr_superior", "proceso", "centro_coste", "responsable"]
    return pd.DataFrame(UBICACIONES, columns=cols)


def construir_equipos() -> pd.DataFrame:
    rows = []
    for i, (codigo, tipo, tplnr, crit, fab, modelo, kw, horas, anio) in enumerate(EQUIPOS_DEF, start=1):
        meta = TIPO_META[tipo]
        bad = codigo in BAD_ACTORS
        cc = next(u["centro_coste"] for u in UBICACIONES if u["tplnr"] == tplnr)
        rows.append(dict(
            equnr=f"1{i:05d}",
            codigo=codigo,
            denominacion=f"{tipo} {codigo}",
            tipo_equipo=tipo,
            eqart=meta["eqart"],
            ubicacion_tecnica=tplnr,
            centro_coste=cc,
            criticidad=crit,
            fabricante=fab,
            modelo=modelo,
            fecha_puesta_marcha=date(anio, 6, 1),
            potencia_kw=kw,
            horas_operacion_anual=horas,
            estado="Activo",
            bad_actor="S" if bad else "N",
        ))
    eq = pd.DataFrame(rows)
    eq["equnr"] = eq["equnr"].astype(str)
    return eq


def construir_materiales() -> tuple[pd.DataFrame, dict[str, list[dict]]]:
    rows, usos = [], defaultdict(list)
    for (matnr, txt, tipo, um, precio, stock, seg, pp, lead, crit, alm, prov, aplica, peso) in MATERIALES_DEF:
        rows.append(dict(
            matnr=matnr, maktx=txt, tipo_material=tipo, meins=um,
            precio_unitario=r2(precio), stock_actual=stock, stock_seguridad=seg,
            punto_pedido=pp, lead_time_dias=lead, criticidad=crit,
            almacen=alm, proveedor=prov,
            bajo_punto_pedido="S" if stock < pp else "N",
        ))
        for t in aplica:
            usos[t].append(dict(matnr=matnr, precio=precio, criticidad=crit,
                               lead=lead, peso=peso, tipo_material=tipo))
    return pd.DataFrame(rows), usos


def construir_planes(equipos: pd.DataFrame) -> pd.DataFrame:
    rows = []
    seq = 0
    for _, eq in equipos.iterrows():
        meta = TIPO_META[eq["tipo_equipo"]]
        for (nombre, estrategia, tipo_orden, intervalo, horas, duracion, mat_clave) in PLANES_POR_TIPO[eq["tipo_equipo"]]:
            seq += 1
            # Primera ejecución dentro de los primeros `intervalo` días de 2025
            offset = int(rng.integers(2, max(3, intervalo)))
            primera = INICIO + timedelta(days=offset)
            activo = "N" if rng.random() < 0.03 else "S"
            rows.append(dict(
                warpl=f"2{seq:07d}",
                equnr=eq["equnr"],
                pmtxt=nombre,
                estrategia=estrategia,
                tipo_orden=tipo_orden,
                intervalo_dias=intervalo,
                horas_estandar=r2(horas),
                duracion_h=r2(duracion),
                ultima_ejecucion=primera - timedelta(days=intervalo),
                proxima_ejecucion=primera,
                material_clave=MATERIAL_CODES.get(mat_clave, ""),
                activo=activo,
            ))
    planes = pd.DataFrame(rows)
    return planes


# ---------------------------------------------------------------------------
# 6. Simulación de avisos, órdenes, operaciones y reservas
# ---------------------------------------------------------------------------

TARIFA_MO = 42.0
TARIFA_EXTERNA = 68.0
PLANNERS = {
    "4110-CHAN": ["J. Quispe", "A. Torres"],
    "4110-MOLI": ["M. Salazar", "D. Ferrer"],
    "4110-FLOT": ["R. Cárdenas", "S. Mendoza"],
    "4110-ESFI": ["L. Paredes", "V. Ríos"],
    "4110-SERV": ["C. Rojas", "E. Vega"],
    "4110-MINA": ["P. Huamán", "N. Cruz"],
}
OPERADORES = ["Turno A", "Turno B", "Turno C", "Sala de control", "Supervisor de área"]
PROVEEDORES_SERV = ["Taller externo", "Servicio técnico OEM", "Contratista mecánico", "Contratista eléctrico"]


def _elegir_modo(tipo: str) -> tuple[str, str, float, float]:
    modos = MODOS_FALLA[tipo]
    codigos = list(modos)
    pesos = np.array([modos[c][1] for c in codigos], dtype=float)
    pesos /= pesos.sum()
    cod = str(rng.choice(codigos, p=pesos))
    desc, _, mult_dt, mult_lab = modos[cod]
    return cod, desc, mult_dt, mult_lab


def _elegir_materiales(usos: dict, tipo: str, tipo_orden: str,
                       material_clave: str = "") -> list[dict]:
    """Devuelve 1-3 materiales para una orden, con cantidades."""
    candidatos = list(usos.get(tipo, []))
    if not candidatos:
        return []
    if material_clave and rng.random() < 0.85:
        for c in candidatos:
            if c["matnr"] == material_clave:
                return [dict(c, cantidad=1)]
    n = 1
    if tipo_orden == "PM02":
        n = int(rng.choice([1, 1, 2, 2, 3], p=[0.35, 0.25, 0.2, 0.12, 0.08]))
    elif tipo_orden in ("PM01", "PM03"):
        n = int(rng.choice([1, 1, 2], p=[0.55, 0.25, 0.2]))
    pesos = np.array([c["peso"] for c in candidatos], dtype=float)
    pesos /= pesos.sum()
    idx = rng.choice(len(candidatos), size=min(n, len(candidatos)), replace=False, p=pesos)
    out = []
    for i in idx:
        c = candidatos[int(i)]
        cant = 1
        if c["precio"] < 500 and c["tipo_material"] != "Repuesto crítico":
            cant = int(rng.choice([1, 2, 4, 6], p=[0.4, 0.3, 0.2, 0.1]))
        elif c["precio"] < 5000:
            cant = int(rng.choice([1, 1, 2], p=[0.6, 0.25, 0.15]))
        out.append(dict(c, cantidad=cant))
    return out


def _cobertura(mat: dict, requerida: date, on_time: bool | None = None,
               reciente: bool = True) -> tuple[str, str, float, float]:
    """Devuelve (cobertura, fecha_disponibilidad, % cubierto, demora_dias)."""
    if on_time:
        return "Cubierta", fdate(requerida - timedelta(days=int(rng.integers(0, 6)))), 100.0, 0
    p = {"A": 0.90, "B": 0.95, "C": 0.98}.get(mat["criticidad"], 0.95)
    if mat.get("bajo_punto_pedido") == "S" and reciente:
        p -= 0.13
    if reciente:
        p -= 0.03
    if rng.random() < p:
        return "Cubierta", fdate(requerida - timedelta(days=int(rng.integers(0, 5)))), 100.0, 0
    demora = int(rng.integers(5, mat["lead"] + 12))
    tipo = "Parcial" if rng.random() < 0.62 else "Sin stock"
    pct = 50.0 if tipo == "Parcial" else 0.0
    return tipo, fdate(requerida + timedelta(days=demora)), pct, demora


def generar_mantenimiento(equipos: pd.DataFrame, planes: pd.DataFrame,
                          materiales: pd.DataFrame, usos: dict):
    eq = equipos.set_index("equnr", drop=False)
    mat = materiales.set_index("matnr")
    orders: list[dict] = []
    avisos: list[dict] = []
    operaciones: list[dict] = []
    reservas: list[dict] = []
    programa: list[dict] = []

    seq = dict(aufnr=40000000, qmnum=10000000, rsnum=50000000, aufpl=3000000000)
    corte_dt = CORTE_DT
    progs_semana = [w for w in range(1, 53) if not (w == 51 or w == 52)]
    semanas_2026_hist = list(range(1, SEMANA_CORTE[1] + 1))

    def nuevo_aufnr() -> str:
        seq["aufnr"] += 1
        return str(seq["aufnr"])

    def nuevo_qmnum() -> str:
        seq["qmnum"] += 1
        return str(seq["qmnum"])

    def nuevo_rsnum() -> str:
        seq["rsnum"] += 1
        return str(seq["rsnum"])

    def registro_aviso(qmart, eqrow, dt_aviso, texto, modo, desc, down_h,
                       estado, orden, prioridad="3", reportado="Sala de control") -> str:
        qmnum = nuevo_qmnum()
        avisos.append(dict(
            qmnum=qmnum, qmart=qmart, equnr=eqrow["equnr"],
            ubicacion_tecnica=eqrow["ubicacion_tecnica"], fecha_aviso=dt_aviso,
            prioridad=prioridad, texto_breve=texto, modo_falla=modo,
            descripcion_falla=desc, tiempo_parada_h=r2(down_h),
            sistema_estado=estado, reportado_por=reportado, orden_generada=orden,
        ))
        return qmnum

    def crear_reservas(aufnr: str, eqrow: pd.Series, tipo_orden: str,
                       requerida: date, material_clave: str = "",
                       on_time: bool | None = None) -> tuple[list[dict], float, bool, bool]:
        """Crea reservas y devuelve (filas, costo_total, hay_critico_sin_cubrir, costo_planificado)."""
        if tipo_orden in ("PM04", "PM05"):
            return [], 0.0, False, 0.0
        prob = {"PM01": 0.72, "PM03": 0.50, "PM02": 0.84}.get(tipo_orden, 0.6)
        if rng.random() > prob:
            return [], 0.0, False, 0.0
        mats = _elegir_materiales(usos, eqrow["tipo_equipo"], tipo_orden, material_clave)
        if not mats:
            return [], 0.0, False, 0.0
        rs = nuevo_rsnum()
        filas, costo, plan_costo, sin_cubrir = [], 0.0, 0.0, False
        reciente = requerida >= date(2026, 8, 1)
        for pos, m in enumerate(mats, start=1):
            mrow = mat.loc[m["matnr"]]
            cant = m["cantidad"]
            cobertura, disp, pct, demora = _cobertura(m, requerida, on_time, reciente)
            es_critico = "S" if mrow["criticidad"] == "A" else "N"
            if cobertura != "Cubierta" and es_critico == "S":
                sin_cubrir = True
            costo_lin = r2(cant * float(mrow["precio_unitario"]))
            costo += costo_lin
            plan_costo += costo_lin
            filas.append(dict(
                rsnum=rs, rspos=f"{pos:04d}", aufnr=aufnr, matnr=m["matnr"],
                werks="PL01", lgort=mrow["almacen"], cantidad=cant,
                meins=mrow["meins"], fecha_requerida=requerida,
                fecha_disponibilidad=disp, cobertura=cobertura,
                porcentaje_cubierto=pct, costo_unitario=r2(float(mrow["precio_unitario"])),
                costo_total=costo_lin, es_critico=es_critico,
                bloquea_ejecucion="S" if (cobertura != "Cubierta" and es_critico == "S") else "N",
                estado_reserva=("Entregada" if cobertura == "Cubierta" else
                                ("Parcial" if cobertura == "Parcial" else "Pendiente")),
                demora_dias=demora,
            ))
        return filas, r2(costo), sin_cubrir, r2(plan_costo)

    def crear_operaciones(aufnr: str, eqrow: pd.Series, tipo_orden: str,
                          texto: str, horas_plan: float, horas_reales: float,
                          estado: str, centro: str) -> None:
        seq["aufpl"] += 1
        aufpl = str(seq["aufpl"])
        if tipo_orden == "PM02":
            tareas = ["Aislamiento, bloqueo y permisos", "Diagnóstico y desmontaje",
                      "Reparación / cambio de componente", "Pruebas y liberación"]
        elif tipo_orden == "PM03":
            tareas = ["Toma de datos en campo", "Análisis y recomendación técnica"]
        elif tipo_orden == "PM04":
            tareas = ["Preparación y logística de parada", "Ejecución de trabajos de parada",
                      "Pruebas, limpieza y entrega"]
        elif tipo_orden == "PM05":
            tareas = ["Ingeniería y procura", "Ejecución e instalación", "Puesta en marcha"]
        else:
            tareas = ["Preparación y permisos", "Ejecución según plan de mantenimiento",
                      "Inspección final y cierre"]
        w = np.array([0.15, 0.45, 0.25, 0.15])[: len(tareas)]
        w = w / w.sum()
        hplan = [r2(horas_plan * x) for x in w]
        hplan[-1] = r2(horas_plan - sum(hplan[:-1]))
        hreal = [r2(horas_reales * x) for x in w] if horas_reales else [0.0] * len(tareas)
        hreal[-1] = r2(horas_reales - sum(hreal[:-1])) if horas_reales else 0.0
        for i, tarea in enumerate(tareas, start=1):
            externo = (tipo_orden in ("PM04", "PM05") and i == 2) or (rng.random() < 0.08)
            operaciones.append(dict(
                aufnr=aufnr, aufpl=aufpl, aplzl=f"{i:04d}", vornr=f"{i*10:04d}",
                ltxa1=f"{tarea} - {texto[:40]}", steus="PM02" if externo else "PM01",
                arbeit_h=hplan[i - 1], arbeit_ist_h=hreal[i - 1],
                werks="PL01", kostl=centro,
                precio_hora=TARIFA_EXTERNA if externo else TARIFA_MO,
            ))

    # ---------------- Órdenes preventivas y predictivas ----------------
    for _, plan in planes[planes["activo"] == "S"].iterrows():
        eqrow = eq.loc[plan["equnr"]]
        due = plan["proxima_ejecucion"]
        if isinstance(due, str):
            due = datetime.strptime(due, "%Y-%m-%d").date()
        while due <= CORTE:
            tipo_orden = plan["tipo_orden"]
            horas_plan = float(plan["horas_estandar"])
            dur_h = float(plan["duracion_h"])
            creacion = datetime.combine(due - timedelta(days=14), datetime.min.time()) + timedelta(hours=9)
            inicio_plan = datetime.combine(due, datetime.min.time()) + timedelta(hours=8)
            fin_plan = inicio_plan + timedelta(days=max(0.25, math.ceil(dur_h / 10)))
            aufnr = nuevo_aufnr()
            req = due - timedelta(days=int(rng.integers(1, 6)))
            filas_res, costo_mat, sin_cubrir, costo_mat_plan = crear_reservas(
                aufnr, eqrow, tipo_orden, req, plan["material_clave"])
            anio = due.year
            p = 0.88
            p += 0.02 if tipo_orden == "PM03" else 0
            p -= 0.07 if eqrow["bad_actor"] == "S" else 0
            p -= 0.045 if anio == 2026 else 0
            if due.month == 12 and due.day >= 20 or due.month == 1 and due.day <= 10:
                p -= 0.05
            if (anio == 2026 and due >= date(2026, 5, 1) and due <= date(2026, 5, 20)) or \
               (anio == 2026 and due >= date(2026, 9, 14) and due <= date(2026, 9, 25)):
                p -= 0.09
            if anio == 2026 and due.isocalendar().week >= 36:
                p -= 0.03
            if sin_cubrir:
                p -= 0.20
            p = clip(p, 0.35, 0.96)
            dado = rng.random()

            if dado < p:
                estado_prog = "Ejecutada"
                inicio_real = inicio_plan + timedelta(days=int(rng.integers(-1, 2)))
                horas_reales = max(0.5, horas_plan * float(rng.normal(1.0, 0.10)))
                fin_real = inicio_real + timedelta(days=max(0.25, math.ceil(horas_reales / 10)))
                if inicio_real.date() > CORTE:
                    inicio_real = inicio_plan
                if fin_real > corte_dt:
                    fin_real = max(inicio_real + timedelta(hours=2), corte_dt)
                estado = "TECO"
                abierta = False
            else:
                semanas_atras = (CORTE - due).days / 7
                late_p = 0.75 if semanas_atras >= 6 else 0.30
                if eqrow["bad_actor"] == "S":
                    late_p -= 0.12
                if rng.random() < late_p:
                    inicio_real = inicio_plan + timedelta(days=int(rng.integers(7, 30)))
                    horas_reales = max(0.5, horas_plan * float(rng.normal(1.06, 0.12)))
                    fin_real = inicio_real + timedelta(days=max(0.25, math.ceil(horas_reales / 10)))
                    if fin_real.date() <= CORTE:
                        estado_prog = "Ejecutada fuera de plazo"
                        estado = "TECO"
                        abierta = False
                    else:
                        estado_prog = "No ejecutada"
                        estado = "PCNF" if rng.random() < 0.5 else "REL"
                        abierta = True
                else:
                    estado_prog = "No ejecutada"
                    if semanas_atras > 3 and rng.random() < 0.62:
                        estado = "PCNF"
                        inicio_real = inicio_plan + timedelta(days=int(rng.integers(2, 20)))
                        horas_reales = max(0.5, horas_plan * float(rng.uniform(0.30, 0.65)))
                    else:
                        estado = "REL"
                        inicio_real = None
                        horas_reales = 0.0
                    fin_real = None
                    abierta = True

            if abierta:
                restantes = max(0.5, r2(horas_plan - horas_reales))
                semana_ejec = ""
            else:
                restantes = 0.0
                semana_ejec = iso_week(fin_real.date())

            if estado_prog == "Ejecutada":
                # una orden ejecutada en su semana tuvo los materiales disponibles a tiempo
                for f in filas_res:
                    if f["cobertura"] != "Cubierta":
                        req_d = f["fecha_requerida"]
                        if isinstance(req_d, str):
                            req_d = datetime.strptime(req_d, "%Y-%m-%d").date()
                        f["cobertura"] = "Cubierta"
                        f["porcentaje_cubierto"] = 100.0
                        f["fecha_disponibilidad"] = fdate(req_d - timedelta(days=int(rng.integers(0, 4))))
                        f["bloquea_ejecucion"] = "N"
                        f["demora_dias"] = 0
                        f["estado_reserva"] = "Entregada"

            costo_mo = r2(horas_reales * TARIFA_MO)
            costo_serv = 0.0
            if rng.random() < 0.12:
                costo_serv = r2(rng.uniform(800, 9000))
            costo_total = r2(costo_mo + costo_mat + costo_serv)
            factor_est = {"PM01": 1.02, "PM03": 0.98}.get(tipo_orden, 1.0)
            costo_plan = r2((horas_plan * TARIFA_MO + costo_mat_plan + costo_serv)
                            * factor_est * float(rng.normal(1.0, 0.04)))
            prioridad = "2" if eqrow["criticidad"] == "A" else "3"
            if plan["pmtxt"].startswith("Cambio de revestimientos"):
                prioridad = "2"
            centro = eqrow["centro_coste"]
            orders.append(dict(
                aufnr=aufnr, auart=tipo_orden,
                tipo_mantenimiento="Predictivo" if tipo_orden == "PM03" else "Preventivo",
                equnr=eqrow["equnr"], ubicacion_tecnica=eqrow["ubicacion_tecnica"],
                centro_coste=centro, qmnum="", aufnr_origen="",
                texto_breve=f"{dic_tipo(tipo_orden, plan['pmtxt'])}",
                prioridad=prioridad, estado_sistema=estado, clase_coste="OPEX",
                fecha_creacion=creacion, fecha_inicio_plan=inicio_plan,
                fecha_fin_plan=fin_plan, fecha_inicio_real=inicio_real,
                fecha_fin_real=fin_real, horas_plan=r2(horas_plan),
                horas_reales=r2(horas_reales), duracion_parada_h=0.0,
                costo_mano_obra=costo_mo, costo_materiales=costo_mat,
                costo_servicios=costo_serv, costo_total=costo_total,
                costo_plan=costo_plan, moneda="USD",
                responsable=PLANNERS.get(centro, ["Planificación"])[0],
                semana_programa=iso_week(due),
                semana_ejecucion=semana_ejec,
                programada="S", es_backlog="S" if abierta else "N",
                horas_restantes=restantes, parada_id="",
                _plan=plan["warpl"], _fecha_due=due, _programa_estado=estado_prog,
            ))
            if tipo_orden == "PM03":
                qm = registro_aviso(
                    "M3", eqrow, datetime.combine(due, datetime.min.time()) + timedelta(hours=10),
                    f"Hallazgo predictivo: {plan['pmtxt']}", "PRD-VIB" if "vibra" in plan["pmtxt"].lower() else "PRD-ACE",
                    f"Resultado de análisis: se recomienda intervención según plan {plan['warpl']}",
                    0.0, "NOCO" if not abierta else ("IPRC" if estado == "PCNF" else "OSNO"),
                    aufnr, prioridad="3", reportado="Especialista de confiabilidad")
                orders[-1]["qmnum"] = qm

            programa.append(dict(
                semana=iso_week(due), fecha_inicio_semana=week_start(due.isocalendar().year, due.isocalendar().week),
                anio=due.isocalendar().year, semana_iso=due.isocalendar().week,
                aufnr=aufnr, equnr=eqrow["equnr"], centro_coste=centro,
                tipo_mantenimiento=orders[-1]["tipo_mantenimiento"],
                prioridad=prioridad,
                dia_programado=due.isoweekday(),
                fecha_programada=due, horas_plan=r2(horas_plan),
                estado_programa=estado_prog,
                fecha_ejecucion=(fin_real.date() if not abierta else None),
                causa_desviacion="" if estado_prog == "Ejecutada" else causa_desvio(sin_cubrir, rng),
                responsable=orders[-1]["responsable"],
            ))
            reservas.extend(filas_res)
            crear_operaciones(aufnr, eqrow, tipo_orden, plan["pmtxt"], horas_plan,
                              horas_reales, estado, centro)
            # avanzar el plan
            due = due + timedelta(days=int(plan["intervalo_dias"]))
            if due > CORTE + timedelta(days=400):
                break

    # ---------------- Órdenes correctivas (fallas) ----------------
    aviso_idx = {a["qmnum"]: a for a in avisos}

    def falla_a_orden(eqrow: pd.Series, f: date, modo: str, desc: str,
                      mult_dt: float, mult_lab: float) -> None:
        meta = TIPO_META[eqrow["tipo_equipo"]]
        bad = eqrow["bad_actor"] == "S"
        down_h = clip(lognorm(meta["down_h"] * mult_dt * (1.35 if bad else 1.0), meta["down_sigma"]), 1.5, 180.0)
        rep_h = clip(lognorm(meta["labor_h"] * mult_lab * (1.18 if bad else 1.0), meta["labor_sigma"]), 2.0, 220.0)
        h0 = int(rng.integers(0, 24))
        dt_falla = datetime.combine(f, datetime.min.time()) + timedelta(hours=h0, minutes=int(rng.integers(0, 60)))
        days_since = (CORTE - f).days
        if days_since <= 21:
            p_open = 0.60
        elif days_since <= 60:
            p_open = 0.28
        elif days_since <= 120:
            p_open = 0.14
        else:
            p_open = 0.05
        if bad:
            p_open *= 1.45
        abierta = rng.random() < p_open

        aufnr = nuevo_aufnr()
        eqcrit = eqrow["criticidad"]
        if down_h >= 24 or (eqcrit == "A" and down_h >= 8):
            prioridad = "1"
        elif down_h >= 6 or eqcrit == "A":
            prioridad = "2"
        else:
            prioridad = "3"
        inicio_plan = datetime.combine(f + timedelta(days=int(rng.integers(1, 4))), datetime.min.time()) + timedelta(hours=8)
        fin_plan = inicio_plan + timedelta(days=max(0.25, math.ceil(rep_h / 10)))
        req = min(inicio_plan.date() - timedelta(days=int(rng.integers(1, 4))), CORTE)

        estado = "REL"
        inicio_real = None
        fin_real = None
        horas_reales = 0.0
        if not abierta:
            espera_h = float(rng.exponential(24.0)) + (36.0 if bad else 0.0) + 2.0
            inicio_real = dt_falla + timedelta(hours=espera_h)
            horas_reales = r2(max(1.0, rep_h * float(rng.normal(1.15, 0.12)) * (1.08 if bad else 1.0)))
            fin_real = inicio_real + timedelta(days=max(0.25, math.ceil(horas_reales / 10)))
            if fin_real.date() > CORTE:
                abierta = True
                fin_real = None
        if abierta:
            if days_since > 10 and rng.random() < 0.60:
                estado = "PCNF"
                inicio_real = dt_falla + timedelta(hours=float(rng.exponential(36.0)) + 4)
                horas_reales = r2(max(0.5, rep_h * float(rng.uniform(0.25, 0.60))))
            else:
                estado = "REL"
                inicio_real = None
                horas_reales = 0.0
            fin_real = None
            restantes = max(0.5, r2(rep_h - horas_reales))
            semana_ejec = ""
        else:
            estado = "TECO"
            restantes = 0.0
            semana_ejec = iso_week(fin_real.date())

        filas_res, costo_mat, sin_cubrir, costo_mat_plan = crear_reservas(aufnr, eqrow, "PM02", req)
        qm = registro_aviso(
            "M1" if down_h >= 8 else "M2", eqrow, dt_falla,
            ("Parada no programada: " if down_h >= 8 else "Degradación detectada: ") + desc,
            modo, desc, down_h,
            "NOCO" if not abierta else ("IPRC" if estado == "PCNF" else "OSNO"),
            aufnr, prioridad=prioridad,
            reportado=str(rng.choice(OPERADORES)))
        costo_mo = r2(horas_reales * TARIFA_MO)
        costo_serv = 0.0
        if not abierta and rng.random() < 0.18:
            costo_serv = r2(rng.uniform(1200, 15000))
        elif abierta and horas_reales > 0 and rng.random() < 0.10:
            costo_serv = r2(rng.uniform(600, 4000))
        costo_total = r2(costo_mo + costo_mat + costo_serv)
        costo_plan = r2((rep_h * TARIFA_MO + costo_mat_plan) * float(rng.normal(0.90, 0.05)))
        centro = eqrow["centro_coste"]
        orders.append(dict(
            aufnr=aufnr, auart="PM02", tipo_mantenimiento="Correctivo",
            equnr=eqrow["equnr"], ubicacion_tecnica=eqrow["ubicacion_tecnica"],
            centro_coste=centro, qmnum=qm, aufnr_origen="",
            texto_breve=f"CM: {desc}", prioridad=prioridad, estado_sistema=estado,
            clase_coste="OPEX", fecha_creacion=dt_falla, fecha_inicio_plan=inicio_plan,
            fecha_fin_plan=fin_plan, fecha_inicio_real=inicio_real, fecha_fin_real=fin_real,
            horas_plan=r2(rep_h), horas_reales=r2(horas_reales), duracion_parada_h=r2(down_h),
            costo_mano_obra=costo_mo, costo_materiales=costo_mat, costo_servicios=costo_serv,
            costo_total=costo_total, costo_plan=costo_plan, moneda="USD",
            responsable=PLANNERS.get(centro, ["Planificación"])[0],
            semana_programa="", semana_ejecucion=semana_ejec,
            programada="N", es_backlog="S" if abierta else "N",
            horas_restantes=restantes, parada_id="",
            _plan="", _fecha_due=f, _programa_estado="",
        ))
        reservas.extend(filas_res)
        crear_operaciones(aufnr, eqrow, "PM02", desc, rep_h, horas_reales, estado, centro)

    for _, eqrow in equipos.iterrows():
        tipo_eq = eqrow["tipo_equipo"]
        meta = TIPO_META[tipo_eq]
        bad = eqrow["bad_actor"] == "S"
        for anio, factor_anio in ((2025, 1.0), (2026, 1.13 if not bad else 1.32)):
            tasa = meta["tasa_fallas"] * (1.75 if bad else 1.0) * factor_anio
            desde = max(INICIO, date(anio, 1, 1))
            hasta = min(CORTE, date(anio, 12, 31))
            for f in poisson_times(tasa, desde, hasta):
                modo, desc, mult_dt, mult_lab = _elegir_modo(tipo_eq)
                falla_a_orden(eqrow, f, modo, desc, mult_dt, mult_lab)

    # ---------------- Asegurar backlog correctivo en bad actors ----------------
    ordenes_idx = {o["aufnr"]: o for o in orders}

    def abrir_orden(o: dict) -> None:
        o["estado_sistema"] = "PCNF"
        o["fecha_fin_real"] = None
        o["semana_ejecucion"] = ""
        o["es_backlog"] = "S"
        o["horas_reales"] = r2(max(0.5, o["horas_plan"] * float(rng.uniform(0.30, 0.60))))
        o["horas_restantes"] = r2(max(0.5, o["horas_plan"] - o["horas_reales"]))
        o["costo_mano_obra"] = r2(o["horas_reales"] * TARIFA_MO)
        o["costo_servicios"] = 0.0
        o["costo_total"] = r2(o["costo_mano_obra"] + o["costo_materiales"] + o["costo_servicios"])
        av = aviso_idx.get(o["qmnum"])
        if av:
            av["sistema_estado"] = "IPRC"

    bad_equnrs = set(equipos.loc[equipos["bad_actor"] == "S", "equnr"])
    for equnr in bad_equnrs:
        abiertas = [o for o in orders if o["equnr"] == equnr and o["auart"] == "PM02"
                    and o["es_backlog"] == "S"]
        faltan = 2 - len(abiertas)
        if faltan <= 0:
            continue
        candidatas = [o for o in orders if o["equnr"] == equnr and o["auart"] == "PM02"
                      and o["es_backlog"] == "N"
                      and o["fecha_fin_real"] is not None
                      and (CORTE - o["fecha_fin_real"].date()).days <= 150]
        candidatas.sort(key=lambda x: x["fecha_fin_real"], reverse=True)
        for o in candidatas[:faltan]:
            abrir_orden(o)

    return orders, avisos, operaciones, reservas, programa, seq


def dic_tipo(tipo_orden: str, plan_txt: str) -> str:
    pref = {"PM01": "PM:", "PM03": "PdM:", "PM02": "CM:", "PM04": "Parada:", "PM05": "Mejora:"}[tipo_orden]
    return f"{pref} {plan_txt}"


# ---------------------------------------------------------------------------
# 7. Módulo de parada de planta: actividades, CPM, recursos, materiales y riesgos
# ---------------------------------------------------------------------------

# id, nombre, fase, área, especialidad, duración plan (h), predecesoras, recurso, personal,
# riesgo, descripción del riesgo
ACTIVIDADES_BASE = [
    ("A010", "Permisos, LOTO y charla de seguridad Molienda", "Preparación", "Molienda", "Seguridad", 4, "", "Cuadrilla Servicios", 4, "Medio", "Demora en permisos de alto riesgo"),
    ("A020", "Aislamiento, drenaje y lavado molino SAG", "Preparación", "Molienda", "Mecánica", 14, "A010", "Cuadrilla Mecánica Molienda", 8, "Medio", "Exposición a pulpa residual y gases"),
    ("A030", "Desarme de tapas y retiro de pernos SAG", "Ejecución", "Molienda", "Mecánica", 16, "A020", "Contratista Revestimientos SAG", 12, "Alto", "Atrapamiento en tapa de molino"),
    ("A040", "Retiro de revestimientos desgastados SAG", "Ejecución", "Molienda", "Mecánica", 34, "A030", "Contratista Revestimientos SAG", 16, "Alto", "Caída de placas y exposición a polvo"),
    ("A050", "Inspección dimensional y grietas de carcasa SAG", "Ejecución", "Molienda", "Mecánica", 8, "A040", "Cuadrilla Mecánica Molienda", 4, "Alto", "Hallazgo de grietas no previsto"),
    ("A055", "Reemplazo de trommel y criba interna SAG", "Ejecución", "Molienda", "Mecánica", 22, "A050", "Contratista Revestimientos SAG", 8, "Medio", "Trommel no disponible o fuera de tolerancia"),
    ("A060", "Cambio de sellos y limpieza de chumaceras SAG", "Ejecución", "Molienda", "Mecánica", 16, "A055", "Cuadrilla Mecánica Molienda", 6, "Medio", "Daño de sello durante montaje"),
    ("A070", "Montaje de revestimientos nuevos SAG", "Ejecución", "Molienda", "Mecánica", 68, "A060", "Contratista Revestimientos SAG", 16, "Alto", "Retraso de materiales y fatiga de cuadrilla"),
    ("A080", "Ajuste de tornillería y torque SAG", "Ejecución", "Molienda", "Mecánica", 12, "A070", "Contratista Revestimientos SAG", 8, "Medio", "Torque fuera de especificación"),
    ("A090", "Prueba de giro en vacío y alineamiento SAG", "Pruebas", "Molienda", "Mecánica", 10, "A080", "Cuadrilla Mecánica Molienda", 6, "Alto", "Vibración o temperatura fuera de rango"),
    ("A100", "Prueba de molienda y liberación SAG", "Pruebas", "Molienda", "Operación", 12, "A090", "Cuadrilla Mecánica Molienda", 8, "Alto", "No se alcanza régimen estable"),
    ("B010", "LOTO y aislamiento molino de bolas 1", "Preparación", "Molienda", "Seguridad", 4, "", "Cuadrilla Servicios", 4, "Bajo", "Coordinación con operaciones"),
    ("B020", "Drenaje y lavado molino de bolas 1", "Preparación", "Molienda", "Mecánica", 8, "B010", "Cuadrilla Mecánica Molienda", 6, "Medio", "Derrame de pulpa"),
    ("B030", "Retiro de revestimientos molino de bolas 1", "Ejecución", "Molienda", "Mecánica", 28, "B020", "Contratista Revestimientos SAG", 10, "Alto", "Caída de placas"),
    ("B040", "Inspección de carcasa y cambio de trunnion liners MB1", "Ejecución", "Molienda", "Mecánica", 12, "B030", "Cuadrilla Mecánica Molienda", 6, "Medio", "Desgaste no previsto"),
    ("B050", "Montaje de revestimientos nuevos molino de bolas 1", "Ejecución", "Molienda", "Mecánica", 52, "B040", "Contratista Revestimientos SAG", 10, "Alto", "Retraso de materiales"),
    ("B060", "Torque, prueba de giro y liberación molino de bolas 1", "Pruebas", "Molienda", "Mecánica", 16, "B050", "Cuadrilla Mecánica Molienda", 6, "Alto", "Vibración excesiva"),
    ("C010", "LOTO y aislamiento bombas de pulpa y ciclones", "Preparación", "Molienda", "Seguridad", 4, "", "Cuadrilla Servicios", 4, "Bajo", "Coordinación con operaciones"),
    ("C020", "Cambio de sellos mecánicos y rodamientos BA-PU-01/02", "Ejecución", "Molienda", "Mecánica", 20, "C010", "Cuadrilla Mecánica Molienda", 4, "Medio", "Falta de sellos críticos"),
    ("C030", "Revestimiento de ciclones y cambio de ápex", "Ejecución", "Molienda", "Mecánica", 16, "C020", "Cuadrilla Mecánica Molienda", 4, "Bajo", "Desgaste irregular"),
    ("C040", "Cambio de impulsor y liner bomba BA-PU-03", "Ejecución", "Molienda", "Mecánica", 12, "C010", "Contratista Cóncavas", 4, "Bajo", "Repuesto no conforme"),
    ("C050", "Prueba de bombas de pulpa y liberación", "Pruebas", "Molienda", "Mecánica", 6, "C030,C040", "Cuadrilla Mecánica Molienda", 4, "Medio", "Fuga en sello"),
    ("D010", "LOTO línea chancado y limpieza", "Preparación", "Chancado", "Seguridad", 4, "", "Cuadrilla Servicios", 4, "Bajo", "Coordinación con operaciones"),
    ("D020", "Cambio de cóncavas chancadora primaria CH-PR-01", "Ejecución", "Chancado", "Mecánica", 40, "D010", "Contratista Cóncavas", 10, "Alto", "Atrapamiento y soldadura en altura"),
    ("D030", "Cambio de mantle y bowl liner chancadora secundaria CH-SE-01", "Ejecución", "Chancado", "Mecánica", 32, "D010", "Contratista Cóncavas", 8, "Alto", "Desgaste no previsto"),
    ("D040", "Cambio de bujes y sello de eje excéntrico CH-TE-01", "Ejecución", "Chancado", "Mecánica", 24, "D010", "Cuadrilla Mecánica Chancado", 6, "Medio", "Holguras fuera de tolerancia"),
    ("D050", "Inspección de faja FA-01 y cambio de polines", "Ejecución", "Chancado", "Mecánica", 12, "D030", "Cuadrilla Mecánica Chancado", 4, "Bajo", "Cinta dañada"),
    ("D060", "Pruebas y liberación chancado", "Pruebas", "Chancado", "Mecánica", 8, "D020,D050,D040", "Cuadrilla Mecánica Chancado", 6, "Medio", "Arranque con carga"),
    ("E010", "LOTO y drenaje celdas de flotación", "Preparación", "Flotación", "Seguridad", 4, "", "Cuadrilla Servicios", 4, "Medio", "Exposición a reactivos"),
    ("E020", "Cambio de rotores y estatores celdas CE-FL-01 a 06", "Ejecución", "Flotación", "Mecánica", 48, "E010", "Contratista Flotación", 12, "Medio", "Izaje en espacio confinado"),
    ("E030", "Cambio de rotores y estatores celdas CE-FL-07 a 12", "Ejecución", "Flotación", "Mecánica", 44, "E010", "Contratista Flotación", 10, "Medio", "Izaje en espacio confinado"),
    ("E040", "Mantenimiento de sopladores y válvulas de aire", "Ejecución", "Flotación", "Instrumentación", 20, "E010", "Cuadrilla Instrumentación", 4, "Bajo", "Instrumentación descalibrada"),
    ("E050", "Revestimiento epóxico de celda CE-FL-04", "Ejecución", "Flotación", "Mecánica", 48, "E020", "Contratista Flotación", 6, "Medio", "Curado incompleto por humedad"),
    ("E060", "Pruebas hidráulicas y liberación flotación", "Pruebas", "Flotación", "Mecánica", 8, "E030,E040,E050", "Cuadrilla Mecánica Molienda", 6, "Medio", "Fugas en canaletas"),
    ("F010", "LOTO y aislamiento espesadores y filtros", "Preparación", "Espesamiento y Filtrado", "Seguridad", 4, "", "Cuadrilla Servicios", 4, "Bajo", "Coordinación con operaciones"),
    ("F020", "Cambio de telas y placas filtro prensa FI-01/02", "Ejecución", "Espesamiento y Filtrado", "Mecánica", 36, "F010", "Contratista Filtrado", 8, "Medio", "Telas con medidas incorrectas"),
    ("F030", "Mantenimiento de rastrillo y transmisión espesador ES-01", "Ejecución", "Espesamiento y Filtrado", "Mecánica", 28, "F010", "Contratista Filtrado", 6, "Medio", "Sobrecarga de rastrillo"),
    ("F040", "Reemplazo de bomba de agua de sello BA-AG-02", "Ejecución", "Espesamiento y Filtrado", "Mecánica", 10, "F010", "Cuadrilla Mecánica Chancado", 4, "Bajo", "Falta de repuesto"),
    ("F050", "Pruebas y liberación espesamiento y filtrado", "Pruebas", "Espesamiento y Filtrado", "Mecánica", 6, "F020,F030,F040", "Cuadrilla Mecánica Molienda", 4, "Medio", "Humedad fuera de especificación"),
    ("G010", "Mantenimiento de subestación y pruebas de protecciones", "Ejecución", "Servicios", "Eléctrica", 24, "", "Cuadrilla Eléctrica", 5, "Alto", "Arco eléctrico"),
    ("G020", "Cambio de variador de frecuencia chancadora secundaria", "Ejecución", "Chancado", "Eléctrica", 32, "", "Cuadrilla Eléctrica", 5, "Alto", "Variador no disponible"),
    ("G030", "Calibración de instrumentación crítica de proceso", "Ejecución", "Servicios", "Instrumentación", 24, "", "Cuadrilla Instrumentación", 4, "Medio", "Instrumento sin trazabilidad"),
    ("G040", "Inspección de compresores y cambio de filtros", "Ejecución", "Servicios", "Mecánica", 14, "", "Cuadrilla Servicios", 3, "Bajo", "Parada de aire de instrumentos"),
    ("Z010", "Prueba integral, limpieza y liberación de planta", "Pruebas", "Todas", "Operación", 8,
     "A100,B060,C050,D060,E060,F050,G010,G020,G030,G040", "Cuadrilla Servicios", 10, "Alto", "Falla durante arranque integrado"),
]

# A065 solo se usa en la ejecución real 2026 (hallazgo no previsto)
ACTIVIDAD_EXTRA_2026 = ("A065", "Reparación de grieta en carcasa SAG (hallazgo)", "Ejecución", "Molienda",
                        "Soldadura", 24, "A050", "Contratista Revestimientos SAG", 8, "Alto",
                        "Grieta estructural detectada durante inspección")

MATERIALES_PARADA = [
    # actividad, matnr, cantidad
    ("A055", "10000131", 1), ("A060", "10000132", 2), ("A070", "10000103", 1),
    ("A070", "10000129", 120), ("B050", "10000104", 1), ("B050", "10000130", 160),
    ("C020", "10000101", 2), ("C040", "10000113", 1), ("D020", "10000105", 1),
    ("D030", "10000106", 1), ("E020", "10000107", 4), ("E030", "10000107", 3),
    ("E050", "10000133", 12), ("F020", "10000114", 8), ("F020", "10000115", 10),
    ("G020", "10000110", 1), ("G030", "10000117", 2), ("Z010", "10000116", 2),
]

RECURSOS_PARADA = [
    ("Cuadrilla Servicios", "Servicios", "Interno", 6, 36, 6),
    ("Cuadrilla Mecánica Molienda", "Mecánica", "Interno", 10, 38, 10),
    ("Cuadrilla Mecánica Chancado", "Mecánica", "Interno", 6, 38, 10),
    ("Cuadrilla Eléctrica", "Eléctrica", "Interno", 5, 42, 10),
    ("Cuadrilla Instrumentación", "Instrumentación", "Interno", 4, 42, 10),
    ("Contratista Revestimientos SAG", "Mecánica", "Contratista", 8, 72, 8),
    ("Contratista Cóncavas", "Mecánica", "Contratista", 8, 68, 8),
    ("Contratista Flotación", "Mecánica", "Contratista", 10, 60, 8),
    ("Contratista Filtrado", "Mecánica", "Contratista", 6, 58, 8),
]

RIESGOS_2027 = [
    ("R-01", "A070", "Entrega tardía de revestimientos SAG", "Suministro", 4, 5,
     "Acelerar embarque, inspección en fábrica y stock de seguridad de pernos", "Logística / ME Elecmetal", "Abierto"),
    ("R-02", "A065", "Hallazgo de grietas en carcasa del SAG", "Técnico", 3, 5,
     "Inspección ultrasónica previa y procedimiento de soldadura calificado", "Ingeniería de Mantenimiento", "Abierto"),
    ("R-03", "A070", "Fatiga de la cuadrilla en turnos de 12 horas", "Personas", 4, 3,
     "Plan de rotación, cobertura de contratista y control de horas acumuladas", "Seguridad Industrial", "Abierto"),
    ("R-04", "C020", "Sellos de bomba de pulpa sin stock", "Suministro", 4, 4,
     "Compra urgente y alternativa de reparación en taller", "Almacén / Procura", "Abierto"),
    ("R-05", "G020", "Variador de frecuencia no disponible", "Suministro", 3, 5,
     "Confirmar fecha de entrega y plan de bypass temporal", "Eléctrica", "Abierto"),
    ("R-06", "D020", "Retraso por izaje de cóncavas", "Operacional", 3, 4,
     "Grúa de 250 t reservada y prueba de izaje previa", "Planificación de Parada", "Abierto"),
    ("R-07", "E050", "Curado epóxico incompleto por humedad", "Calidad", 3, 3,
     "Control de humedad y curado acelerado", "Calidad", "Abierto"),
    ("R-08", "A020", "Derrame de pulpa durante drenaje", "Ambiental", 3, 3,
     "Diques de contención y neutralización", "Medio Ambiente", "Abierto"),
    ("R-09", "Todas", "Lluvias intensas afectan trabajos en chancado", "Clima", 2, 3,
     "Coberturas y reprogramación de actividades exteriores", "Planificación de Parada", "Abierto"),
    ("R-10", "Z010", "Falla en arranque integrado", "Técnico", 3, 4,
     "Pruebas por subsistema y mesa de arranque", "Operaciones", "Abierto"),
    ("R-11", "A030", "Atrapamiento durante desarme de tapas", "Seguridad", 2, 5,
     "Procedimiento de izaje, bloqueo y vigía", "Seguridad Industrial", "Abierto"),
    ("R-12", "G030", "Instrumentación sin calibración trazable", "Calidad", 2, 3,
     "Verificar certificados antes del montaje", "Instrumentación", "Abierto"),
]

RIESGOS_2026 = [
    ("R-01", "A050", "Grieta en carcasa del SAG detectada en inspección", "Técnico", 4, 5,
     "Soldadura calificada y extensión de parada", "Ingeniería de Mantenimiento", "Materializado"),
    ("R-02", "A070", "Retraso en llegada de revestimientos SAG", "Suministro", 3, 5,
     "Embarque aéreo parcial y reprogramación", "Logística", "Cerrado"),
    ("R-03", "D020", "Baja productividad en cambio de cóncavas", "Operacional", 3, 3,
     "Refuerzo de cuadrilla", "Planificación de Parada", "Materializado"),
    ("R-04", "G020", "Variador de frecuencia con entrega tardía", "Suministro", 2, 4,
     "Bypass temporal", "Eléctrica", "Cerrado"),
    ("R-05", "Todas", "Condiciones climáticas adversas", "Clima", 2, 2,
     "Coberturas", "Planificación de Parada", "Cerrado"),
    ("R-06", "Z010", "Arranque integrado fuera de parámetros", "Técnico", 3, 3,
     "Pruebas por sub-sistema", "Operaciones", "Cerrado"),
]


def calcular_cpm(actividades: list[dict], inicio: datetime) -> tuple[dict, float]:
    """CPM determinista. Devuelve por id: ES, EF, LS, LF, holgura, crítica y fechas."""
    by_id = {a["actividad_id"]: a for a in actividades}
    preds = {a["actividad_id"]: [p for p in a["predecesoras"].split(",") if p] for a in actividades}
    succs = defaultdict(list)
    for a in actividades:
        for p in preds[a["actividad_id"]]:
            succs[p].append(a["actividad_id"])
    # Orden topológico
    orden, visitados = [], set()

    def visit(aid):
        if aid in visitados:
            return
        visitados.add(aid)
        for p in preds[aid]:
            visit(p)
        orden.append(aid)

    for a in actividades:
        visit(a["actividad_id"])
    # Forward
    ES, EF = {}, {}
    for aid in orden:
        a = by_id[aid]
        ES[aid] = max([EF[p] for p in preds[aid]], default=0.0)
        EF[aid] = ES[aid] + a["duracion_h"]
    dur_total = max(EF.values())
    # Backward
    LS, LF = {}, {}
    for aid in reversed(orden):
        a = by_id[aid]
        if succs[aid]:
            LF[aid] = min(LS[s] for s in succs[aid])
        else:
            LF[aid] = dur_total
        LS[aid] = LF[aid] - a["duracion_h"]
    out = {}
    for aid in orden:
        holgura = r2(LS[aid] - ES[aid])
        out[aid] = dict(
            es=r2(ES[aid]), ef=r2(EF[aid]), ls=r2(LS[aid]), lf=r2(LF[aid]),
            holgura_h=max(0.0, holgura), es_critica="S" if holgura <= 0.01 else "N",
            inicio_plan=inicio + timedelta(hours=ES[aid]),
            fin_plan=inicio + timedelta(hours=EF[aid]),
        )
    return out, dur_total


def _preparar_actividades(extra_2026: bool = False) -> list[dict]:
    acts = []
    for (aid, nombre, fase, area, esp, dur, pred, recurso, personal, riesgo, desc_r) in ACTIVIDADES_BASE:
        acts.append(dict(actividad_id=aid, actividad=nombre, fase=fase, area=area,
                         especialidad=esp, duracion_h=float(dur), predecesoras=pred,
                         recurso=recurso, personal=int(personal), riesgo=riesgo,
                         descripcion_riesgo=desc_r))
    if extra_2026:
        for a in acts:
            if a["actividad_id"] == "A055":
                a["predecesoras"] = "A050,A065"
        (aid, nombre, fase, area, esp, dur, pred, recurso, personal, riesgo, desc_r) = ACTIVIDAD_EXTRA_2026
        acts.append(dict(actividad_id=aid, actividad=nombre, fase=fase, area=area,
                         especialidad=esp, duracion_h=float(dur), predecesoras=pred,
                         recurso=recurso, personal=int(personal), riesgo=riesgo,
                         descripcion_riesgo=desc_r))
    return acts


def generar_paradas(equipos: pd.DataFrame, materiales: pd.DataFrame, usos: dict):
    eq = equipos.set_index("equnr", drop=False)
    mat = materiales.set_index("matnr")
    paradas, actividades, materiales_parada, recursos, riesgos = [], [], [], [], []
    capex = []

    planes = {
        "PAR-2026-01": (datetime(2026, 5, 4, 6, 0), _preparar_actividades(False)),
        "PAR-2027-01": (datetime(2027, 1, 18, 6, 0), _preparar_actividades(False)),
    }
    reales = {
        "PAR-2026-01": (datetime(2026, 5, 4, 6, 0), _preparar_actividades(True)),
    }
    # Duraciones reales 2026
    extra_dur = {"A040": 4, "A070": 8, "D020": 8, "E020": 6, "G020": 4}
    for a in reales["PAR-2026-01"][1]:
        a["duracion_h"] += extra_dur.get(a["actividad_id"], 0)

    cpm_plan = {}
    for pid, (ini, acts) in planes.items():
        res, dur = calcular_cpm(acts, ini)
        cpm_plan[pid] = (res, dur, ini, acts)
    cpm_real = {}
    for pid, (ini, acts) in reales.items():
        res, dur = calcular_cpm(acts, ini)
        cpm_real[pid] = (res, dur)

    # ---- Encabezados de parada ----
    def costo_actividad(a: dict, dur: float, extra_material: float = 0.0) -> float:
        r = next(x for x in RECURSOS_PARADA if x[0] == a["recurso"])
        return r2(dur * a["personal"] * r[4] + extra_material)

    def materiales_de(aid: str) -> list[tuple[str, int]]:
        return [(m, c) for (act, m, c) in MATERIALES_PARADA if act == aid]

    def costo_materiales_de(aid: str) -> float:
        return r2(sum(mat.loc[m]["precio_unitario"] * c for m, c in materiales_de(aid)))

    headers = [
        dict(parada_id="PAR-2025-01", nombre="Parada menor 2025: cambio de cóncavas chancadora primaria",
             tipo="Menor", estado="CLSD", fecha_inicio_plan=datetime(2025, 7, 12, 6, 0),
             fecha_fin_plan=datetime(2025, 7, 15, 6, 0), fecha_inicio_real=datetime(2025, 7, 12, 6, 0),
             fecha_fin_real=datetime(2025, 7, 15, 2, 0), presupuesto_usd=310000.0,
             costo_real_usd=298000.0, responsable="M. Salazar", alcance="Chancado primario"),
        dict(parada_id="PAR-2026-02", nombre="Parada menor 2026: filtros y espesadores",
             tipo="Menor", estado="CLSD", fecha_inicio_plan=datetime(2026, 9, 19, 6, 0),
             fecha_fin_plan=datetime(2026, 9, 21, 18, 0), fecha_inicio_real=datetime(2026, 9, 19, 6, 0),
             fecha_fin_real=datetime(2026, 9, 22, 0, 0), presupuesto_usd=145000.0,
             costo_real_usd=151000.0, responsable="L. Paredes", alcance="Espesamiento y filtrado"),
    ]

    # PAR-2026-01 (ejecutada): plan vs real
    res_plan, dur_plan, ini_plan, acts_plan = cpm_plan["PAR-2026-01"]
    res_real, dur_real = cpm_real["PAR-2026-01"]
    costo_plan_total = 0.0
    costo_real_total = 0.0
    plan_costs = {}
    for a in acts_plan:
        c = costo_actividad(a, a["duracion_h"], costo_materiales_de(a["actividad_id"]))
        plan_costs[a["actividad_id"]] = c
        costo_plan_total += c
    presupuesto_2026 = r2(costo_plan_total * 1.08)
    acts_real = reales["PAR-2026-01"][1]
    act_extra = next(a for a in acts_real if a["actividad_id"] == "A065")
    costo_plan_a065 = costo_actividad(act_extra, act_extra["duracion_h"], 0.0)
    # Real: +11.5% vs presupuesto, incorporando el costo del hallazgo A065
    costo_extra = 95000.0
    factor_real = (presupuesto_2026 * 1.115 - costo_extra - costo_plan_a065) / max(1.0, costo_plan_total)
    for a in acts_plan:
        costo_real_total += plan_costs[a["actividad_id"]] * factor_real
    costo_real_total += costo_plan_a065 * factor_real + costo_extra
    headers.append(dict(
        parada_id="PAR-2026-01", nombre="Parada mayor 2026: reline SAG y mantenimiento integral",
        tipo="Mayor", estado="CLSD",
        fecha_inicio_plan=ini_plan,
        fecha_fin_plan=ini_plan + timedelta(hours=dur_plan),
        fecha_inicio_real=ini_plan,
        fecha_fin_real=ini_plan + timedelta(hours=dur_real),
        presupuesto_usd=presupuesto_2026, costo_real_usd=r2(costo_real_total),
        responsable="M. Salazar", alcance="Molienda, chancado, flotación y servicios",
    ))

    # PAR-2027-01 (planificada)
    res_2027, dur_2027, ini_2027, acts_2027 = cpm_plan["PAR-2027-01"]
    costo_2027 = sum(costo_actividad(a, a["duracion_h"], costo_materiales_de(a["actividad_id"]))
                     for a in acts_2027)
    headers.append(dict(
        parada_id="PAR-2027-01", nombre="Parada mayor 2027: reline SAG, cóncavas y flotación",
        tipo="Mayor", estado="PLANIFICADA", fecha_inicio_plan=ini_2027,
        fecha_fin_plan=ini_2027 + timedelta(hours=dur_2027),
        fecha_inicio_real=None, fecha_fin_real=None,
        presupuesto_usd=r2(costo_2027 * 1.10), costo_real_usd=None,
        responsable="M. Salazar", alcance="Molienda, chancado, flotación, espesamiento y servicios",
    ))

    paradas.extend(headers)
    parada_idx = {p["parada_id"]: p for p in paradas}

    # ---- Actividades de ambas paradas mayores ----
    def filas_actividades(pid: str, acts: list[dict], cpm_base: dict, es_real: bool,
                          cpm_real: dict | None = None) -> list[dict]:
        """Genera las filas de actividades. En paradas ejecutadas, las columnas plan
        provienen de la línea base (CPM plan) y las reales del CPM real. La actividad
        hallazgo A065 no existe en la línea base: se usa su fecha real como referencia."""
        out = []
        for a in acts:
            aid = a["actividad_id"]
            c_base = cpm_base.get(aid)
            c_ejec = cpm_real[aid] if (es_real and cpm_real is not None) else c_base
            referencia = c_base or c_ejec
            costo_plan = plan_costs.get(aid)
            if costo_plan is None:
                costo_plan = costo_actividad(a, a["duracion_h"], costo_materiales_de(aid))
            costo_real = None
            inicio_real = fin_real = None
            avance = 0
            if es_real and c_ejec is not None:
                costo_real = r2(costo_plan * factor_real + (costo_extra if aid == "A065" else 0))
                inicio_real = c_ejec["inicio_plan"]
                fin_real = c_ejec["fin_plan"]
                avance = 100
            out.append(dict(
                parada_id=pid, actividad_id=aid, actividad=a["actividad"], fase=a["fase"],
                area=a["area"], especialidad=a["especialidad"], duracion_h=r2(a["duracion_h"]),
                predecesoras=a["predecesoras"], recurso=a["recurso"], personal=a["personal"],
                costo_plan_usd=r2(costo_plan), costo_real_usd=costo_real,
                riesgo=a["riesgo"], descripcion_riesgo=a["descripcion_riesgo"],
                avance_pct=avance, es_critica=referencia["es_critica"], holgura_h=referencia["holgura_h"],
                inicio_plan=referencia["inicio_plan"], fin_plan=referencia["fin_plan"],
                inicio_real=inicio_real, fin_real=fin_real,
            ))
        return out

    actividades.extend(filas_actividades("PAR-2026-01", acts_real, res_plan, True, res_real))
    actividades.extend(filas_actividades("PAR-2027-01", acts_2027, res_2027, False))

    # ---- Materiales requeridos ----
    for pid, cpm, es_real in (("PAR-2026-01", res_plan, True), ("PAR-2027-01", res_2027, False)):
        acts = {a["actividad_id"]: a for a in (acts_plan if pid == "PAR-2026-01" else acts_2027)}
        for (aid, matnr, cant) in MATERIALES_PARADA:
            if aid not in cpm:
                continue
            mrow = mat.loc[matnr]
            fecha_req = cpm[aid]["inicio_plan"].date() - timedelta(days=2)
            if es_real:
                disponible, entrega, obs = "Sí", "En almacén", "Consumido durante la parada"
                fecha_disp = fecha_req
            else:
                if matnr in ("10000103", "10000131"):
                    disponible, entrega = "Parcial", "En tránsito"
                    fecha_disp = fecha_req + timedelta(days=3)
                    obs = "ETA posterior a la necesidad; riesgo sobre ruta crítica"
                elif matnr in ("10000101", "10000105"):
                    disponible, entrega = "No", "Pedido retrasado"
                    fecha_disp = fecha_req + timedelta(days=12)
                    obs = "Sin stock; evaluar canibalización o compra urgente"
                elif matnr in ("10000107", "10000133"):
                    disponible, entrega = "Parcial", "Por recibir"
                    fecha_disp = fecha_req + timedelta(days=2)
                    obs = "Cobertura parcial; priorizar celdas CE-FL-01 a 06"
                else:
                    disponible, entrega = "Sí", "En almacén"
                    fecha_disp = fecha_req
                    obs = ""
            materiales_parada.append(dict(
                parada_id=pid, actividad_id=aid, matnr=matnr,
                descripcion_material=mrow["maktx"], cantidad=cant, meins=mrow["meins"],
                stock_actual=int(mrow["stock_actual"]), disponible=disponible,
                fecha_requerida=fecha_req, fecha_disponibilidad=fecha_disp,
                lead_time_dias=int(mrow["lead_time_dias"]), proveedor=mrow["proveedor"],
                estado_entrega=entrega, observacion=obs,
                precio_unitario_usd=r2(float(mrow["precio_unitario"])),
                costo_total_usd=r2(cant * float(mrow["precio_unitario"])),
            ))

    # ---- Recursos y sobrecarga ----
    dias_proyecto = math.ceil(dur_2027 / 24)
    for pid, acts, dur in (("PAR-2026-01", acts_plan, dur_plan), ("PAR-2027-01", acts_2027, dur_2027)):
        demanda = defaultdict(float)
        for a in acts:
            demanda[a["recurso"]] += a["duracion_h"] * a["personal"]
        for (nombre, esp, tipo, personas, costo_hora, dias) in RECURSOS_PARADA:
            horas_disp = personas * 12 * max(dias_proyecto, dias)
            dem = r2(demanda.get(nombre, 0.0))
            recursos.append(dict(
                parada_id=pid, recurso=nombre, especialidad=esp, tipo=tipo,
                personas=personas, costo_hora_usd=costo_hora,
                horas_disponibles_turno=personas * 12,
                dias_disponibles=dias_proyecto,
                horas_disponibles=horas_disp,
                horas_demandadas=dem,
                horas_extra_requeridas=r2(max(0.0, dem - horas_disp)),
                costo_total_usd=r2(dem * costo_hora),
            ))

    # ---- Riesgos ----
    for (rid, aid, riesgo, cat, prob, imp, mit, resp, estado) in RIESGOS_2026:
        riesgos.append(dict(riesgo_id=f"2026-{rid}", parada_id="PAR-2026-01", actividad_id=aid,
                            riesgo=riesgo, categoria=cat, probabilidad=prob, impacto=imp,
                            severidad=prob * imp, mitigacion=mit, responsable=resp, estado=estado))
    for (rid, aid, riesgo, cat, prob, imp, mit, resp, estado) in RIESGOS_2027:
        riesgos.append(dict(riesgo_id=f"2027-{rid}", parada_id="PAR-2027-01", actividad_id=aid,
                            riesgo=riesgo, categoria=cat, probabilidad=prob, impacto=imp,
                            severidad=prob * imp, mitigacion=mit, responsable=resp, estado=estado))

    # ---- Órdenes CAPEX asociadas a paradas y proyectos ----
    def capex_order(aufnr, texto, equnr, centro, fi, ff, plan, real, horas_plan, pid="",
                    mol=0.55, serv=0.30, mat_pct=0.15, estado="TECO", creacion=None):
        eqrow = eq[eq["codigo"] == equnr].iloc[0]
        costo_mat = r2(real * mat_pct)
        costo_mo = r2(real * mol)
        costo_serv = r2(real - costo_mat - costo_mo)
        return dict(
            aufnr=aufnr, auart="PM04" if pid else "PM05",
            tipo_mantenimiento="Parada mayor" if pid else "Mejora",
            equnr=eqrow["equnr"], ubicacion_tecnica=eqrow["ubicacion_tecnica"], centro_coste=centro,
            qmnum="", aufnr_origen="", texto_breve=texto, prioridad="1",
            estado_sistema=estado, clase_coste="CAPEX",
            fecha_creacion=creacion or (fi - timedelta(days=60)),
            fecha_inicio_plan=fi, fecha_fin_plan=ff,
            fecha_inicio_real=fi if estado != "REL" else None,
            fecha_fin_real=ff if estado != "REL" else None,
            horas_plan=r2(horas_plan), horas_reales=r2(horas_plan),
            duracion_parada_h=r2((ff - fi).total_seconds() / 3600),
            costo_mano_obra=costo_mo, costo_materiales=costo_mat, costo_servicios=costo_serv,
            costo_total=r2(real), costo_plan=r2(plan), moneda="USD",
            responsable="M. Salazar", semana_programa="", semana_ejecucion=iso_week(ff.date()),
            programada="N", es_backlog="N", horas_restantes=0.0, parada_id=pid,
            _plan="", _fecha_due=ff.date(), _programa_estado="",
        )

    h2026 = parada_idx["PAR-2026-01"]
    h2025 = parada_idx["PAR-2025-01"]
    h202602 = parada_idx["PAR-2026-02"]
    capex.append(capex_order(
        "40009001", "Parada mayor PAR-2026-01: reline SAG y mantenimiento integral",
        "MI-SA-01", "4110-MOLI", h2026["fecha_inicio_plan"], h2026["fecha_fin_real"],
        h2026["presupuesto_usd"], h2026["costo_real_usd"],
        horas_plan=sum(a["duracion_h"] * a["personal"] for a in acts_plan),
        pid="PAR-2026-01", mol=0.35, serv=0.45, mat_pct=0.20,
        creacion=datetime(2026, 3, 2, 9, 0)))
    capex.append(capex_order(
        "40009002", "Parada menor PAR-2025-01: cambio de cóncavas chancadora primaria",
        "CH-PR-01", "4110-CHAN", h2025["fecha_inicio_plan"], h2025["fecha_fin_real"],
        h2025["presupuesto_usd"], h2025["costo_real_usd"], horas_plan=320, pid="PAR-2025-01",
        mol=0.40, serv=0.35, mat_pct=0.25, creacion=datetime(2025, 5, 20, 9, 0)))
    capex.append(capex_order(
        "40009003", "Parada menor PAR-2026-02: filtros y espesadores",
        "FI-02", "4110-ESFI", h202602["fecha_inicio_plan"], h202602["fecha_fin_real"],
        h202602["presupuesto_usd"], h202602["costo_real_usd"], horas_plan=180, pid="PAR-2026-02",
        mol=0.40, serv=0.40, mat_pct=0.20, creacion=datetime(2026, 7, 15, 9, 0)))
    capex.append(capex_order(
        "40009501", "Instalación de variador de frecuencia en bomba de pulpa BA-PU-04",
        "BA-PU-04", "4110-MOLI", datetime(2025, 10, 6, 8, 0), datetime(2025, 11, 14, 18, 0),
        385000, 402000, horas_plan=480, creacion=datetime(2025, 7, 1, 9, 0)))
    capex.append(capex_order(
        "40009502", "Telemetría y automatización de bombas de pulpa",
        "BA-PU-05", "4110-MOLI", datetime(2026, 8, 3, 8, 0), datetime(2026, 8, 28, 18, 0),
        520000, 548000, horas_plan=620, creacion=datetime(2026, 5, 15, 9, 0)))

    return paradas, actividades, materiales_parada, recursos, riesgos, capex, parada_idx


def causa_desvio(sin_repuesto: bool, rng_local) -> str:
    if sin_repuesto and rng_local.random() < 0.8:
        return "Falta de repuesto crítico"
    return str(rng_local.choice(
        ["Falta de recurso / ventana operativa", "Prioridad a correctivo emergente",
         "Falta de repuesto crítico", "Equipo no disponible por operación",
         "Reprogramación por producción", "Otros"],
        p=[0.32, 0.24, 0.16, 0.12, 0.10, 0.06]))


# ---------------------------------------------------------------------------
# 8. Presupuesto OPEX / CAPEX
# ---------------------------------------------------------------------------

VARIANZA_OPEX_2025 = {"4110-CHAN": -0.035, "4110-MOLI": -0.010, "4110-FLOT": 0.015,
                      "4110-ESFI": -0.020, "4110-SERV": 0.025, "4110-MINA": -0.015}
VARIANZA_OPEX_2026 = {"4110-CHAN": 0.028, "4110-MOLI": 0.065, "4110-FLOT": -0.012,
                      "4110-ESFI": -0.028, "4110-SERV": -0.035, "4110-MINA": 0.042}
NOMBRES_CENTROS = {"4110-CHAN": "Chancado", "4110-MOLI": "Molienda", "4110-FLOT": "Flotación",
                   "4110-ESFI": "Espesamiento y Filtrado", "4110-SERV": "Servicios",
                   "4110-MINA": "Operaciones Mina"}


def generar_presupuesto(orders: list[dict], capex: list[dict], paradas: list[dict]) -> pd.DataFrame:
    rows = []
    opex = [o for o in orders if o["clase_coste"] == "OPEX"]
    actual = defaultdict(float)
    for o in opex:
        actual[(o["fecha_creacion"].year, o["fecha_creacion"].month, o["centro_coste"])] += o["costo_total"]

    dias_2026 = (CORTE - date(2026, 1, 1)).days + 1
    presupuesto_anual_2026 = {}
    for centro in VARIANZA_OPEX_2025:
        for anio, var in ((2025, VARIANZA_OPEX_2025[centro]), (2026, VARIANZA_OPEX_2026[centro])):
            act = sum(v for (y, m, c), v in actual.items() if y == anio and c == centro)
            proy = act if anio == 2025 else act * 365.0 / dias_2026
            anual = proy / (1.0 + var)
            if anio == 2026:
                presupuesto_anual_2026[centro] = anual
            mensual = anual / 12.0
            for mes in range(1, 13):
                rows.append(dict(anio=anio, mes=mes, centro_coste=centro, tipo_coste="OPEX",
                                 concepto=f"Presupuesto operativo {NOMBRES_CENTROS[centro]}",
                                 monto_presupuestado_usd=r2(mensual)))
        # 2027: continuidad con 3 % de inflación
        anual_2027 = presupuesto_anual_2026[centro] * 1.03
        for mes in range(1, 13):
            rows.append(dict(anio=2027, mes=mes, centro_coste=centro, tipo_coste="OPEX",
                             concepto=f"Presupuesto operativo {NOMBRES_CENTROS[centro]}",
                             monto_presupuestado_usd=r2(anual_2027 / 12.0)))

    # CAPEX: presupuesto = costo planificado de cada proyecto, en el mes de ejecución
    for o in capex:
        rows.append(dict(anio=o["fecha_inicio_plan"].year, mes=o["fecha_inicio_plan"].month,
                         centro_coste=o["centro_coste"], tipo_coste="CAPEX",
                         concepto=o["texto_breve"], monto_presupuestado_usd=r2(o["costo_plan"])))
    p2027 = next(p for p in paradas if p["parada_id"] == "PAR-2027-01")
    rows.append(dict(anio=2027, mes=1, centro_coste="4110-MOLI", tipo_coste="CAPEX",
                     concepto=p2027["nombre"], monto_presupuestado_usd=r2(p2027["presupuesto_usd"])))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 9. Calendario y parámetros
# ---------------------------------------------------------------------------

MESES_ES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio",
            "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
DIAS_ES = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]


def generar_calendario(desde: date = date(2024, 12, 30), hasta: date = date(2027, 3, 31)) -> pd.DataFrame:
    rows = []
    d = desde
    while d <= hasta:
        iy, iw, idw = d.isocalendar()
        rows.append(dict(
            fecha=d, anio=d.year, mes=d.month, nombre_mes=MESES_ES[d.month - 1],
            anio_mes=f"{d.year}-{d.month:02d}", trimestre=(d.month - 1) // 3 + 1,
            semana_iso=iw, anio_semana=iy, dia_semana=d.isoweekday(),
            nombre_dia=DIAS_ES[d.weekday()], es_fin_semana="S" if d.weekday() >= 5 else "N",
            es_dia_corte="S" if d == CORTE else "N",
        ))
        d += timedelta(days=1)
    return pd.DataFrame(rows)


def generar_parametros() -> pd.DataFrame:
    rows = [
        ("fecha_corte", fdate(CORTE), "fecha", "Fecha de corte del snapshot (cierre semana ISO 2026-W50)"),
        ("inicio_historico", fdate(INICIO), "fecha", "Inicio del histórico simulado"),
        ("semana_corte", iso_week(CORTE), "texto", "Semana ISO de corte"),
        ("capacidad_semanal_h", CAPACIDAD_SEMANAL_H, "horas-hombre/semana", "Capacidad neta semanal para órdenes de mantenimiento"),
        ("tarifa_mano_obra_interna", TARIFA_MO, "USD/hora", "Costo cargado por hora-hombre interna"),
        ("meta_cumplimiento_programa", META_CUMPLIMIENTO, "fracción", "Meta de cumplimiento del programa semanal"),
        ("meta_disponibilidad", META_DISPONIBILIDAD, "fracción", "Meta de disponibilidad operativa"),
        ("meta_backlog_semanas", META_BACKLOG_SEMANAS, "semanas-hombre", "Backlog máximo objetivo"),
        ("meta_repuestos_criticos", META_REPUESTOS_CRITICOS, "fracción", "Meta de disponibilidad de repuestos críticos antes de ejecutar"),
        ("meta_ratio_preventivo", 0.75, "fracción", "Meta de participación de horas preventivas + predictivas"),
    ]
    return pd.DataFrame(rows, columns=["parametro", "valor", "unidad", "descripcion"])


# ---------------------------------------------------------------------------
# 10. Exportación
# ---------------------------------------------------------------------------

COLS_ORDEN = ["aufnr", "auart", "tipo_mantenimiento", "equnr", "ubicacion_tecnica", "centro_coste",
              "qmnum", "aufnr_origen", "texto_breve", "prioridad", "estado_sistema", "clase_coste",
              "fecha_creacion", "fecha_inicio_plan", "fecha_fin_plan", "fecha_inicio_real",
              "fecha_fin_real", "horas_plan", "horas_reales", "duracion_parada_h", "costo_mano_obra",
              "costo_materiales", "costo_servicios", "costo_total", "costo_plan", "moneda",
              "responsable", "semana_programa", "semana_ejecucion", "programada", "es_backlog",
              "horas_restantes", "parada_id"]
COLS_AVISO = ["qmnum", "qmart", "equnr", "ubicacion_tecnica", "fecha_aviso", "prioridad",
              "texto_breve", "modo_falla", "descripcion_falla", "tiempo_parada_h",
              "sistema_estado", "reportado_por", "orden_generada"]
COLS_OPER = ["aufnr", "aufpl", "aplzl", "vornr", "ltxa1", "steus", "arbeit_h", "arbeit_ist_h",
             "werks", "kostl", "precio_hora"]
COLS_RES = ["rsnum", "rspos", "aufnr", "matnr", "werks", "lgort", "cantidad", "meins",
            "fecha_requerida", "fecha_disponibilidad", "cobertura", "porcentaje_cubierto",
            "costo_unitario", "costo_total", "es_critico", "bloquea_ejecucion", "estado_reserva",
            "demora_dias"]
COLS_PROG = ["semana", "fecha_inicio_semana", "anio", "semana_iso", "aufnr", "equnr", "centro_coste",
             "tipo_mantenimiento", "prioridad", "dia_programado", "fecha_programada", "horas_plan",
             "estado_programa", "fecha_ejecucion", "causa_desviacion", "responsable"]
COLS_PARADA = ["parada_id", "nombre", "tipo", "estado", "fecha_inicio_plan", "fecha_fin_plan",
               "fecha_inicio_real", "fecha_fin_real", "presupuesto_usd", "costo_real_usd",
               "responsable", "alcance"]
COLS_PARADA_ACT = ["parada_id", "actividad_id", "actividad", "fase", "area", "especialidad",
                   "duracion_h", "predecesoras", "recurso", "personal", "costo_plan_usd",
                   "costo_real_usd", "riesgo", "descripcion_riesgo", "avance_pct", "es_critica",
                   "holgura_h", "inicio_plan", "fin_plan", "inicio_real", "fin_real"]
COLS_PARADA_MAT = ["parada_id", "actividad_id", "matnr", "descripcion_material", "cantidad",
                   "meins", "stock_actual", "disponible", "fecha_requerida",
                   "fecha_disponibilidad", "lead_time_dias", "proveedor", "estado_entrega",
                   "observacion", "precio_unitario_usd", "costo_total_usd"]
COLS_PARADA_REC = ["parada_id", "recurso", "especialidad", "tipo", "personas", "costo_hora_usd",
                   "horas_disponibles_turno", "dias_disponibles", "horas_disponibles",
                   "horas_demandadas", "horas_extra_requeridas", "costo_total_usd"]
COLS_PARADA_RIESGO = ["riesgo_id", "parada_id", "actividad_id", "riesgo", "categoria",
                      "probabilidad", "impacto", "severidad", "mitigacion", "responsable", "estado"]


def _fmt(v, tipo: str):
    if v is None:
        return ""
    if isinstance(v, float) and math.isnan(v):
        return ""
    if v is pd.NaT:
        return ""
    if tipo == "date":
        return v.strftime("%Y-%m-%d") if isinstance(v, (date, datetime)) else str(v)
    if tipo == "dt":
        return v.strftime("%Y-%m-%d %H:%M") if isinstance(v, (date, datetime)) else str(v)
    return v


def exportar(df: pd.DataFrame, nombre: str, date_cols=(), dt_cols=()) -> None:
    out = df.copy()
    for c in date_cols:
        if c in out.columns:
            out[c] = out[c].map(lambda v: _fmt(v, "date"))
    for c in dt_cols:
        if c in out.columns:
            out[c] = out[c].map(lambda v: _fmt(v, "dt"))
    ruta = DATA_DIR / nombre
    out.to_csv(ruta, index=False, encoding="utf-8-sig")
    print(f"  -> {nombre:<32} {len(out):>6} filas")


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print("Generando datos sintéticos (semilla =", SEED, ") ...")

    ubicaciones = construir_ubicaciones()
    equipos = construir_equipos()
    materiales, usos = construir_materiales()
    planes = construir_planes(equipos)

    orders, avisos, operaciones, reservas, programa, _seq = generar_mantenimiento(
        equipos, planes, materiales, usos)
    paradas, parada_act, parada_mat, parada_rec, parada_riesgo, capex, _pidx = generar_paradas(
        equipos, materiales, usos)
    # ---- Normalización de coherencia: una orden abierta no tiene fecha de fin real
    # y ninguna fecha real puede quedar después de la fecha de corte.
    estados_abiertos = {"CRTD", "REL", "PCNF", "CNF"}
    for o in orders:
        if o["estado_sistema"] in estados_abiertos:
            o["fecha_fin_real"] = None
            if o["fecha_inicio_real"] is not None and o["fecha_inicio_real"].date() > CORTE:
                o["fecha_inicio_real"] = None
        elif o["fecha_inicio_real"] is not None and o["fecha_fin_real"] is not None \
                and o["fecha_fin_real"] < o["fecha_inicio_real"]:
            o["fecha_fin_real"] = min(o["fecha_inicio_real"] + timedelta(hours=4), CORTE_DT)
        if o["estado_sistema"] in estados_abiertos and o["horas_reales"] > 0 and o["fecha_inicio_real"] is None:
            # trabajo en curso sin inicio registrado: se mantiene solo el costo ya incurrido
            o["horas_reales"] = 0.0
            o["costo_mano_obra"] = 0.0
            o["costo_servicios"] = 0.0
            o["costo_total"] = r2(o["costo_materiales"])
            o["horas_restantes"] = r2(max(0.5, o["horas_plan"]))

    orders_all = orders + capex
    presupuesto = generar_presupuesto(orders, capex, paradas)
    calendario = generar_calendario()
    parametros = generar_parametros()

    # ---- DataFrames finales ----
    df_orden = pd.DataFrame(orders_all)[COLS_ORDEN]
    df_aviso = pd.DataFrame(avisos)[COLS_AVISO]
    df_oper = pd.DataFrame(operaciones)[COLS_OPER]
    df_res = pd.DataFrame(reservas)[COLS_RES]
    df_prog = pd.DataFrame(programa)[COLS_PROG]
    df_equipo = equipos.drop(columns=[c for c in ["bad_actor"] if c in equipos.columns]).copy()
    df_planes = planes.copy()
    df_materiales = materiales.copy()
    df_paradas = pd.DataFrame(paradas)[COLS_PARADA]
    df_parada_act = pd.DataFrame(parada_act)[COLS_PARADA_ACT]
    df_parada_mat = pd.DataFrame(parada_mat)[COLS_PARADA_MAT]
    df_parada_rec = pd.DataFrame(parada_rec)[COLS_PARADA_REC]
    df_parada_riesgo = pd.DataFrame(parada_riesgo)[COLS_PARADA_RIESGO]

    print("Exportando CSV a", DATA_DIR)
    exportar(ubicaciones, "ubicacion_tecnica.csv")
    exportar(df_equipo, "equipo.csv", date_cols=["fecha_puesta_marcha"])
    exportar(df_planes, "plan_mantenimiento.csv", date_cols=["ultima_ejecucion", "proxima_ejecucion"])
    exportar(df_materiales, "material.csv")
    exportar(df_aviso, "aviso.csv", dt_cols=["fecha_aviso"])
    exportar(df_orden, "orden.csv",
             dt_cols=["fecha_creacion", "fecha_inicio_plan", "fecha_fin_plan",
                      "fecha_inicio_real", "fecha_fin_real"])
    exportar(df_oper, "operaciones.csv")
    exportar(df_res, "reserva.csv", date_cols=["fecha_requerida", "fecha_disponibilidad"])
    exportar(df_prog, "programa_semanal.csv", date_cols=["fecha_inicio_semana", "fecha_programada", "fecha_ejecucion"])
    exportar(presupuesto, "presupuesto.csv")
    exportar(df_paradas, "parada_planta.csv", dt_cols=["fecha_inicio_plan", "fecha_fin_plan", "fecha_inicio_real", "fecha_fin_real"])
    exportar(df_parada_act, "parada_actividad.csv", dt_cols=["inicio_plan", "fin_plan", "inicio_real", "fin_real"])
    exportar(df_parada_mat, "parada_material.csv", date_cols=["fecha_requerida", "fecha_disponibilidad"])
    exportar(df_parada_rec, "parada_recurso.csv")
    exportar(df_parada_riesgo, "parada_riesgo.csv")
    exportar(calendario, "calendario.csv", date_cols=["fecha"])
    exportar(parametros, "parametros.csv")

    # ---- Resumen de generación ----
    df_o = df_orden.copy()
    abiertas = df_o[df_o["es_backlog"] == "S"]
    backlog_h = float(abiertas["horas_restantes"].sum())
    corr_abiertas = abiertas[abiertas["tipo_mantenimiento"] == "Correctivo"]
    por_eq = corr_abiertas.groupby("equnr")["horas_restantes"].sum().sort_values(ascending=False)
    k = max(1, int(round(0.15 * len(df_equipo))))
    pareto_share = float(por_eq.head(k).sum() / por_eq.sum()) if por_eq.sum() else 0.0
    prog_2026 = df_prog[df_prog["anio"] == 2026]
    resumen = dict(
        semilla=SEED, fecha_corte=fdate(CORTE), capacidad_semanal_h=CAPACIDAD_SEMANAL_H,
        equipos=int(len(df_equipo)), ordenes=int(len(df_o)), avisos=int(len(df_aviso)),
        operaciones=int(len(df_oper)), reservas=int(len(df_res)),
        filas_programa=int(len(df_prog)),
        backlog_horas=r2(backlog_h), backlog_semanas=r2(backlog_h / CAPACIDAD_SEMANAL_H),
        backlog_correctivo_horas=r2(float(corr_abiertas["horas_restantes"].sum())),
        backlog_correctivo_semanas=r2(float(corr_abiertas["horas_restantes"].sum()) / CAPACIDAD_SEMANAL_H),
        ordenes_backlog=int(len(abiertas)),
        top15_equipos=int(k), pareto_top15_share_backlog_correctivo=r2(pareto_share),
        cumplimiento_2025=r2(float((df_prog[df_prog["anio"] == 2025]["estado_programa"] == "Ejecutada").mean())),
        cumplimiento_2026=r2(float((prog_2026["estado_programa"] == "Ejecutada").mean())),
    )
    with open(DATA_DIR / "_resumen_generacion.json", "w", encoding="utf-8") as fh:
        json.dump(resumen, fh, ensure_ascii=False, indent=2)
    print("\nResumen:")
    for kk, vv in resumen.items():
        print(f"  {kk}: {vv}")


if __name__ == "__main__":
    main()


