#!/usr/bin/env python3
"""
build_notebooks.py — Construye y ejecuta los notebooks del proyecto.

Los notebooks se generan desde este script para mantener el contenido
versionado y reproducible, se ejecutan con nbclient y se guardan con sus
salidas (tablas, texto y gráficos) incrustadas.

Requisitos: nbformat, nbclient e ipykernel (ver requirements.txt).

Uso:
    python src/build_notebooks.py
"""

from __future__ import annotations

from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

BASE_DIR = Path(__file__).resolve().parents[1]
NB_DIR = BASE_DIR / "notebooks"
IMG_DIR = BASE_DIR / "docs" / "img"


# =============================================================================
# Notebook 1 — Análisis de fallas y bad actors
# =============================================================================
NB1 = [
    ("md", """# 01 · Análisis de fallas y bad actors

**Proyecto:** Maintenance Planning Control Tower — Backlog, Programa Semanal, Parada de Planta y Presupuesto OPEX/CAPEX.

> **Aviso:** todos los datos de este notebook son **sintéticos**, generados con `src/generate_data.py` con semilla reproducible. No provienen de SAP ni de ninguna empresa real.

**Objetivo:** identificar qué equipos y modos de falla concentran el trabajo correctivo y el backlog, usando herramientas de Pareto y análisis de causas.
"""),
    ("md", """## 0. Preparación del entorno"""),
    ("code", """from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 30)

DATA = Path("..") / "data"
IMG = Path("..") / "docs" / "img"
IMG.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 150, "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.alpha": 0.25,
    "figure.facecolor": "white", "axes.facecolor": "white",
})

COLORES = {"navy": "#16324F", "teal": "#1F7A8C", "amber": "#E0A526",
           "red": "#C0392B", "gray": "#8D99AE", "green": "#2A9D8F"}

FECHA_CORTE = pd.Timestamp("2026-12-13")
INICIO = pd.Timestamp("2025-01-01")

eq = pd.read_csv(DATA / "equipo.csv", dtype={"equnr": str})
orden = pd.read_csv(DATA / "orden.csv", dtype={"aufnr": str, "equnr": str, "qmnum": str})
aviso = pd.read_csv(DATA / "aviso.csv", dtype={"qmnum": str, "equnr": str})
for col in ["fecha_creacion", "fecha_inicio_plan", "fecha_fin_real"]:
    orden[col] = pd.to_datetime(orden[col])
aviso["fecha_aviso"] = pd.to_datetime(aviso["fecha_aviso"])

print(f"Equipos: {len(eq)} | Órdenes: {len(orden):,} | Avisos: {len(aviso):,}")
"""),
    ("md", """## 1. Parque de equipos

La planta concentradora modela 60 equipos en 5 áreas: chancado, molienda (SAG y molinos de bolas), flotación, espesamiento/filtrado y servicios de mina (scoops, jumbos, ventiladores).
"""),
    ("code", """resumen_parque = (eq.groupby("tipo_equipo")
                   .agg(equipos=("equnr", "count"),
                        criticos_A=("criticidad", lambda s: int((s == "A").sum())),
                        horas_op_anual=("horas_operacion_anual", "sum"))
                   .sort_values("equipos", ascending=False))
resumen_parque.loc["TOTAL"] = resumen_parque.sum()
resumen_parque
"""),
    ("md", """## 2. Pareto de fallas correctivas por equipo

Se consideran las órdenes correctivas (PM02) con parada registrada. La métrica principal es el **tiempo de parada no programada** y, como contraste, las **horas-hombre de reparación**.
"""),
    ("code", """corr = orden[orden["tipo_mantenimiento"] == "Correctivo"].copy()
por_eq = (corr.groupby("equnr")
          .agg(fallas=("aufnr", "count"),
               horas_parada=("duracion_parada_h", "sum"),
               horas_hombre=("horas_reales", "sum"))
          .reset_index()
          .merge(eq[["equnr", "codigo", "tipo_equipo", "centro_coste", "criticidad"]], on="equnr"))

por_eq["pct_parada"] = por_eq["horas_parada"] / por_eq["horas_parada"].sum()
por_eq = por_eq.sort_values("horas_parada", ascending=False).reset_index(drop=True)
por_eq["pct_acum_parada"] = por_eq["pct_parada"].cumsum()
por_eq["pct_acum_fallas"] = por_eq["fallas"].cumsum() / por_eq["fallas"].sum()
por_eq["ranking_parada"] = por_eq.index + 1

print(f"Fallas correctivas: {len(corr):,} | Horas de parada: {por_eq['horas_parada'].sum():,.0f} h | "
      f"Horas-hombre: {por_eq['horas_hombre'].sum():,.0f} h")
print(f"El 20 % de los equipos (12 de 60) concentra el {por_eq.loc[11, 'pct_acum_parada']:.1%} de las horas de parada.")
por_eq.head(15)[["ranking_parada", "codigo", "tipo_equipo", "centro_coste", "criticidad",
                 "fallas", "horas_parada", "horas_hombre", "pct_parada", "pct_acum_parada"]].round(3)
"""),
    ("code", """fig, ax1 = plt.subplots(figsize=(11, 5))
top = por_eq.head(15)
x = np.arange(len(top))
colores = [COLORES["red"] if c == "A" else COLORES["gray"] for c in top["criticidad"]]
ax1.bar(x, top["horas_parada"], color=colores, label="Horas de parada (barras)")
ax1.set_ylabel("Horas de parada no programada")
ax1.set_xticks(x)
ax1.set_xticklabels(top["codigo"], rotation=45, ha="right")
ax2 = ax1.twinx()
ax2.plot(x, top["pct_acum_parada"] * 100, color=COLORES["navy"], marker="o", lw=2, label="% acumulado")
ax2.axhline(80, color=COLORES["amber"], ls="--", lw=1.2)
ax2.text(len(top) - 0.5, 81, "80 %", color=COLORES["amber"], ha="right", fontsize=9)
ax2.set_ylabel("% acumulado de horas de parada")
ax2.set_ylim(0, 105)
ax2.grid(False)
ax1.set_title("Pareto de fallas correctivas por equipo (horas de parada no programada)")
h1, l1 = ax1.get_legend_handles_labels()
h2, l2 = ax2.get_legend_handles_labels()
ax1.legend(h1 + h2, l1 + l2, loc="center right", frameon=False)
fig.tight_layout()
fig.savefig(IMG / "01_pareto_fallas_equipo.png", bbox_inches="tight")
plt.show()
"""),
    ("md", """## 3. Bad actors: concentración del backlog correctivo

El backlog se mide en **horas-hombre restantes** de órdenes abiertas (`es_backlog = 'S'`). Interesa responder: ¿qué porcentaje del backlog correctivo explica el 15 % de los equipos (9 de 60)?
"""),
    ("code", """abiertas = orden[orden["es_backlog"] == "S"].copy()
corr_ab = abiertas[abiertas["tipo_mantenimiento"] == "Correctivo"]

backlog_eq = (corr_ab.groupby("equnr")
              .agg(ordenes_abiertas=("aufnr", "count"),
                   horas_backlog=("horas_restantes", "sum"),
                   antiguedad_promedio_dias=("fecha_inicio_plan", lambda s: (FECHA_CORTE - s).dt.days.mean()))
              .reset_index()
              .merge(eq[["equnr", "codigo", "tipo_equipo", "centro_coste", "criticidad"]], on="equnr"))

backlog_eq = backlog_eq.sort_values("horas_backlog", ascending=False).reset_index(drop=True)
backlog_eq["participacion"] = backlog_eq["horas_backlog"] / backlog_eq["horas_backlog"].sum()
backlog_eq["acumulado"] = backlog_eq["participacion"].cumsum()
backlog_eq["ranking"] = backlog_eq.index + 1
k = int(round(0.15 * len(eq)))  # 9 equipos

share_top15 = backlog_eq.head(k)["participacion"].sum()
print(f"Backlog total: {abiertas['horas_restantes'].sum():,.0f} h | correctivo: {corr_ab['horas_restantes'].sum():,.0f} h "
      f"({corr_ab['horas_restantes'].sum() / abiertas['horas_restantes'].sum():.1%})")
print(f"Top {k} equipos (15 % de {len(eq)}): {share_top15:.1%} del backlog correctivo en horas-hombre.")
backlog_eq.head(15)[["ranking", "codigo", "tipo_equipo", "centro_coste", "criticidad",
                     "ordenes_abiertas", "horas_backlog", "antiguedad_promedio_dias",
                     "participacion", "acumulado"]].round(3)
"""),
    ("code", """fig, ax = plt.subplots(figsize=(10.5, 5))
top = backlog_eq.head(12).iloc[::-1]
barras = ax.barh(top["codigo"], top["horas_backlog"], color=COLORES["teal"], height=0.68)
for i, (h, p) in enumerate(zip(top["horas_backlog"], top["participacion"])):
    ax.text(h + 4, i, f"{h:.0f} h · {p:.1%}", va="center", fontsize=9, color=COLORES["navy"])
ax.set_xlabel("Horas-hombre restantes de órdenes correctivas abiertas")
ax.set_title(f"Bad actors del backlog correctivo: {k} equipos (15 %) concentran {share_top15:.0%} de las horas")
ax.set_xlim(0, top["horas_backlog"].max() * 1.28)
ax.grid(axis="y", visible=False)
fig.tight_layout()
fig.savefig(IMG / "02_pareto_backlog_correctivo.png", bbox_inches="tight")
plt.show()
"""),
    ("md", """## 4. Modos de falla: ¿qué falla y cuánto tiempo detiene la planta?

Se cruzan los avisos de falla (M1/M2) con la orden correctiva generada para analizar los modos de falla por frecuencia y por tiempo de parada.
"""),
    ("code", """fallas = (corr.merge(aviso[["qmnum", "modo_falla", "descripcion_falla", "fecha_aviso"]],
                       on="qmnum", how="left")
          .merge(eq[["equnr", "codigo", "tipo_equipo"]], on="equnr"))

modos = (fallas.groupby(["modo_falla", "descripcion_falla"])
         .agg(fallas=("aufnr", "count"),
              horas_parada=("duracion_parada_h", "sum"),
              horas_hombre=("horas_reales", "sum"))
         .reset_index()
         .sort_values("horas_parada", ascending=False))
modos["pct_parada"] = modos["horas_parada"] / modos["horas_parada"].sum()
modos["pct_acum"] = modos["pct_parada"].cumsum()
modos["parada_promedio_h"] = modos["horas_parada"] / modos["fallas"]
modos.head(12).round(2)
"""),
    ("code", """fig, ax = plt.subplots(figsize=(10.5, 5.2))
top = modos.head(10).iloc[::-1]
ax.barh(top["descripcion_falla"], top["horas_parada"], color=COLORES["navy"], height=0.68)
for i, (h, n) in enumerate(zip(top["horas_parada"], top["fallas"])):
    ax.text(h + 40, i, f"{h:,.0f} h · {n} fallas", va="center", fontsize=8.5, color=COLORES["navy"])
ax.set_xlabel("Horas de parada no programada")
ax.set_title("Top 10 modos de falla por horas de parada (2025–2026)")
ax.set_xlim(0, top["horas_parada"].max() * 1.25)
ax.grid(axis="y", visible=False)
fig.tight_layout()
fig.savefig(IMG / "03_modos_falla.png", bbox_inches="tight")
plt.show()
"""),
    ("code", """# Modos de falla: bad actors vs. resto de equipos
fallas["es_bad_actor"] = fallas["codigo"].isin(backlog_eq.head(k)["codigo"])
comp = (fallas.groupby("es_bad_actor")
        .agg(equipos=("codigo", "nunique"), fallas=("aufnr", "count"),
             horas_parada=("duracion_parada_h", "sum"), horas_hombre=("horas_reales", "sum")))
comp.index = ["Resto (51 equipos)", "Bad actors (9 equipos)"]
comp["parada_por_equipo"] = comp["horas_parada"] / comp["equipos"]
comp["fallas_por_equipo"] = comp["fallas"] / comp["equipos"]
comp.round(0)
"""),
    ("md", """## 5. Hallazgos del análisis de fallas

- **Concentración extrema:** los 9 equipos bad actors (15 % del parque) explican cerca de **tres cuartas partes del backlog correctivo** en horas-hombre y una fracción mayoritaria de las horas de parada no programada.
- **Modos de falla dominantes:** desgaste de revestimientos y fallas de rodamiento/chumacera en molienda; sellos mecánicos en bombas de pulpa; hidráulica y transmisión en equipos móviles de mina.
- **Implicancia para planificación:** un plan de acción focalizado (reline programado, monitoreo de vibraciones, kits de sellos) sobre 9 equipos ataca la mayor palanca del backlog y libera capacidad semanal.
- **Siguiente paso:** cruzar estos equipos con confiabilidad (MTBF/MTTR y disponibilidad) en el notebook `02_mtbf_mttr_disponibilidad.ipynb`.
"""),
]


# =============================================================================
# Notebook 2 — MTBF, MTTR y disponibilidad
# =============================================================================
NB2 = [
    ("md", """# 02 · MTBF, MTTR y disponibilidad

**Proyecto:** Maintenance Planning Control Tower — Backlog, Programa Semanal, Parada de Planta y Presupuesto OPEX/CAPEX.

> **Aviso:** todos los datos son **sintéticos** (semilla reproducible, `src/generate_data.py`). No representan experiencia real en SAP ni en una operación minera real.

**Objetivo:** medir confiabilidad de la flota a partir de las fallas correctivas con parada registrada, y comprobar si los bad actors explican también la pérdida de disponibilidad.
"""),
    ("md", """## 0. Metodología

| Indicador | Fórmula | Fuente |
|---|---|---|
| Horas teóricas del período | `horas_operacion_anual` × años del período (2025-01-01 a 2026-12-13) | `equipo.csv` |
| Tiempo de parada no programada | Σ `duracion_parada_h` de órdenes correctivas (PM02) con parada > 0 | `orden.csv` |
| Disponibilidad | 1 − parada / horas teóricas | — |
| MTBF | (horas teóricas − parada) / número de fallas | — |
| MTTR | parada / número de fallas | — |

*Simplificación:* la parada se imputa íntegramente al período analizado y se calcula sobre horas teóricas de operación; no se modela disponibilidad de equipo durante la parada mayor.
"""),
    ("code", """from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

pd.set_option("display.width", 170)
pd.set_option("display.max_columns", 30)

DATA = Path("..") / "data"
IMG = Path("..") / "docs" / "img"
IMG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 150, "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.alpha": 0.25,
    "figure.facecolor": "white", "axes.facecolor": "white",
})
COLORES = {"navy": "#16324F", "teal": "#1F7A8C", "amber": "#E0A526",
           "red": "#C0392B", "gray": "#8D99AE", "green": "#2A9D8F"}

FECHA_CORTE = pd.Timestamp("2026-12-13")
INICIO = pd.Timestamp("2025-01-01")
DIAS = (FECHA_CORTE - INICIO).days + 1
ANIOS = DIAS / 365.0

eq = pd.read_csv(DATA / "equipo.csv", dtype={"equnr": str})
orden = pd.read_csv(DATA / "orden.csv", dtype={"aufnr": str, "equnr": str})
orden["fecha_creacion"] = pd.to_datetime(orden["fecha_creacion"])

# Bad actors identificados en el notebook 01 (por backlog correctivo)
abiertas_corr = orden[(orden["es_backlog"] == "S") & (orden["tipo_mantenimiento"] == "Correctivo")]
bad_actors = (abiertas_corr.groupby("equnr")["horas_restantes"].sum()
              .sort_values(ascending=False).head(int(round(0.15 * len(eq)))).index.tolist())

print(f"Período analizado: {INICIO.date()} → {FECHA_CORTE.date()} ({DIAS} días = {ANIOS:.2f} años)")
print(f"Bad actors: {len(bad_actors)} equipos")
"""),
    ("md", """## 1. Cálculo de indicadores por equipo"""),
    ("code", """fallas = orden[(orden["tipo_mantenimiento"] == "Correctivo") & (orden["duracion_parada_h"] > 0)]
agg = (fallas.groupby("equnr")
       .agg(n_fallas=("aufnr", "count"), horas_parada=("duracion_parada_h", "sum"),
            horas_hombre_cm=("horas_reales", "sum"), costo_cm=("costo_total", "sum")))

conf = (eq.merge(agg, on="equnr", how="left").fillna({"n_fallas": 0, "horas_parada": 0.0,
                                                      "horas_hombre_cm": 0.0, "costo_cm": 0.0}))
conf["horas_teoricas"] = conf["horas_operacion_anual"] * ANIOS
conf["horas_operacion"] = conf["horas_teoricas"] - conf["horas_parada"]
conf["disponibilidad"] = conf["horas_operacion"] / conf["horas_teoricas"]
conf["mtbf_h"] = conf["horas_operacion"] / conf["n_fallas"].replace(0, np.nan)
conf["mttr_h"] = conf["horas_parada"] / conf["n_fallas"].replace(0, np.nan)
conf["es_bad_actor"] = conf["equnr"].isin(bad_actors)

resumen = pd.Series({
    "Disponibilidad ponderada por horas": conf["horas_operacion"].sum() / conf["horas_teoricas"].sum(),
    "Disponibilidad promedio simple": conf["disponibilidad"].mean(),
    "MTBF global (h)": conf["horas_operacion"].sum() / conf["n_fallas"].sum(),
    "MTTR global (h)": conf["horas_parada"].sum() / conf["n_fallas"].sum(),
    "Fallas registradas": int(conf["n_fallas"].sum()),
    "Horas de parada no programada": conf["horas_parada"].sum(),
    "Equipos bajo meta 95 %": int((conf["disponibilidad"] < 0.95).sum()),
})
resumen.round(3)
"""),
    ("md", """## 2. Disponibilidad por tipo de equipo

La disponibilidad ponderada de la flota es alta porque muchos equipos pequeños y redundantes (bombas, celdas, ventiladores) tienen pocas horas de parada. El promedio simple y la cola inferior muestran otra realidad: los equipos críticos de molienda y mina son los que se llevan la peor parte.
"""),
    ("code", """por_tipo = (conf.groupby("tipo_equipo")
            .agg(equipos=("equnr", "count"), fallas=("n_fallas", "sum"),
                 horas_parada=("horas_parada", "sum"), horas_teoricas=("horas_teoricas", "sum"),
                 horas_operacion=("horas_operacion", "sum"))
            .reset_index())
por_tipo["disponibilidad"] = por_tipo["horas_operacion"] / por_tipo["horas_teoricas"]
por_tipo["mtbf_h"] = por_tipo["horas_operacion"] / por_tipo["fallas"]
por_tipo["mttr_h"] = por_tipo["horas_parada"] / por_tipo["fallas"]
por_tipo = por_tipo.sort_values("disponibilidad")
por_tipo[["tipo_equipo", "equipos", "fallas", "horas_parada", "disponibilidad", "mtbf_h", "mttr_h"]].round(3)
"""),
    ("code", """fig, ax = plt.subplots(figsize=(10.5, 4.8))
d = por_tipo.iloc[::-1]
colores = [COLORES["red"] if v < 0.95 else COLORES["teal"] for v in d["disponibilidad"]]
ax.barh(d["tipo_equipo"], d["disponibilidad"] * 100, color=colores, height=0.68)
ax.axvline(95, color=COLORES["navy"], ls="--", lw=1.2)
ax.text(95.2, len(d) - 0.3, "Meta 95 %", color=COLORES["navy"], fontsize=9)
for i, v in enumerate(d["disponibilidad"] * 100):
    ax.text(v + 0.15, i, f"{v:.1f} %", va="center", fontsize=9)
ax.set_xlim(80, 101)
ax.set_xlabel("Disponibilidad (%)")
ax.set_title("Disponibilidad por tipo de equipo (ponderada por horas teóricas)")
ax.grid(axis="y", visible=False)
fig.tight_layout()
fig.savefig(IMG / "04_disponibilidad_tipo_equipo.png", bbox_inches="tight")
plt.show()
"""),
    ("md", """## 3. Peores equipos: disponibilidad individual

Se listan los 12 equipos con menor disponibilidad. La meta de referencia es 95 % (`parametros.csv`).
"""),
    ("code", """peores = conf.sort_values("disponibilidad").head(12).copy()
peores["disponibilidad_pct"] = (peores["disponibilidad"] * 100).round(1)
peores["brecha_vs_meta_pp"] = (peores["disponibilidad"] - 0.95) * 100
peores[["codigo", "tipo_equipo", "centro_coste", "criticidad", "es_bad_actor", "n_fallas",
        "horas_parada", "horas_teoricas", "disponibilidad_pct", "brecha_vs_meta_pp", "mtbf_h", "mttr_h"]].round(1)
"""),
    ("code", """fig, ax = plt.subplots(figsize=(10.5, 4.8))
d = peores.iloc[::-1]
colores = [COLORES["red"] if b else COLORES["gray"] for b in d["es_bad_actor"]]
ax.barh(d["codigo"], d["disponibilidad"] * 100, color=colores, height=0.68)
ax.axvline(95, color=COLORES["navy"], ls="--", lw=1.2)
ax.text(95.2, len(d) - 0.4, "Meta 95 %", color=COLORES["navy"], fontsize=9)
for i, v in enumerate(d["disponibilidad"] * 100):
    ax.text(v + 0.4, i, f"{v:.1f} %", va="center", fontsize=9)
ax.set_xlim(80, 102)
ax.set_xlabel("Disponibilidad (%)")
ax.set_title("Peores 12 equipos por disponibilidad (rojo = bad actor del backlog)")
ax.grid(axis="y", visible=False)
fig.tight_layout()
fig.savefig(IMG / "05_peores_equipos_disponibilidad.png", bbox_inches="tight")
plt.show()
"""),
    ("md", """## 4. MTBF vs. MTTR: frecuencia vs. tiempo de reparación

Un equipo puede perder disponibilidad por **fallar mucho** (MTBF bajo) o por **tardar mucho en repararse** (MTTR alto). El cuadrante superior izquierdo (MTBF bajo y MTTR alto) es la prioridad máxima de intervención.
"""),
    ("code", """fig, ax = plt.subplots(figsize=(9, 5.6))
col = np.where(conf["es_bad_actor"], COLORES["red"], COLORES["teal"])
ax.scatter(conf["mtbf_h"], conf["mttr_h"], s=conf["horas_parada"] / 6 + 25, c=col, alpha=0.75,
           edgecolor="white", linewidth=0.8)
for _, r in conf.iterrows():
    if r["es_bad_actor"] or r["codigo"] in ("MI-SA-01", "MI-BO-02", "CH-SE-01", "JU-01"):
        ax.annotate(r["codigo"], (r["mtbf_h"], r["mttr_h"]), xytext=(5, 4),
                    textcoords="offset points", fontsize=8, color=COLORES["navy"])
ax.axvline(conf["mtbf_h"].median(), color=COLORES["gray"], ls=":", lw=1)
ax.axhline(conf["mttr_h"].median(), color=COLORES["gray"], ls=":", lw=1)
ax.set_xlabel("MTBF (h) — mayor es mejor")
ax.set_ylabel("MTTR (h) — menor es mejor")
ax.set_title("MTBF vs. MTTR por equipo (tamaño = horas de parada; rojo = bad actor)")
fig.tight_layout()
fig.savefig(IMG / "06_mtbf_vs_mttr.png", bbox_inches="tight")
plt.show()
"""),
    ("md", """## 5. Bad actors vs. resto de la flota"""),
    ("code", """comp = (conf.groupby("es_bad_actor")
        .agg(equipos=("equnr", "count"), fallas=("n_fallas", "sum"),
             horas_parada=("horas_parada", "sum"), horas_teoricas=("horas_teoricas", "sum"),
             horas_operacion=("horas_operacion", "sum"), costo_cm=("costo_cm", "sum")))
comp.index = ["Resto de la flota", "Bad actors (15 %)"]
comp["disponibilidad"] = comp["horas_operacion"] / comp["horas_teoricas"]
comp["mtbf_h"] = comp["horas_operacion"] / comp["fallas"]
comp["mttr_h"] = comp["horas_parada"] / comp["fallas"]
comp["pct_horas_parada"] = comp["horas_parada"] / comp["horas_parada"].sum()
comp["pct_costo_cm"] = comp["costo_cm"] / comp["costo_cm"].sum()
comp.round(3)
"""),
    ("md", """## 6. Hallazgos de confiabilidad

- La **disponibilidad ponderada** de la flota supera la meta de 95 %, pero el resultado está traccionado por equipos redundantes de bajo impacto: **3 equipos críticos** (SAG, molino de bolas 2 y jumbo 1) están bajo la meta, con disponibilidad en torno al 91–94 %.
- El **MTTR** de molienda y chancado es varias veces mayor que el de bombas y celdas, y el **MTBF** de los bad actors es sustancialmente menor que el del resto de la flota.
- Los 9 bad actors concentran una porción desproporcionada de las horas de parada y del costo correctivo: priorizar su confiabilidad es la acción con mejor retorno para el plan semanal.
- **Uso en la torre de control:** estos indicadores alimentan la página de confiabilidad del dashboard y el comité semanal de mantenimiento.
"""),
]


# =============================================================================
# Notebook 3 — Backlog, cumplimiento del programa, presupuesto y parada
# =============================================================================
NB3 = [
    ("md", """# 03 · Backlog, cumplimiento del programa, presupuesto y parada de planta

**Proyecto:** Maintenance Planning Control Tower — Backlog, Programa Semanal, Parada de Planta y Presupuesto OPEX/CAPEX.

> **Aviso:** todos los datos son **sintéticos** (semilla reproducible, `src/generate_data.py`). No representan experiencia real en SAP ni en una empresa real.

**Objetivo:** analizar la planificación y el control: cumplimiento del programa semanal, backlog en semanas-hombre, disponibilidad de repuestos críticos, costo real vs. presupuesto OPEX/CAPEX y el módulo de parada de planta (Gantt, ruta crítica, materiales y riesgos).
"""),
    ("md", """## 0. Preparación del entorno y carga"""),
    ("code", """from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

pd.set_option("display.width", 170)
pd.set_option("display.max_columns", 30)

DATA = Path("..") / "data"
IMG = Path("..") / "docs" / "img"
IMG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 150, "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.alpha": 0.25,
    "figure.facecolor": "white", "axes.facecolor": "white",
})
COLORES = {"navy": "#16324F", "teal": "#1F7A8C", "amber": "#E0A526",
           "red": "#C0392B", "gray": "#8D99AE", "green": "#2A9D8F", "light": "#DCE6F0"}

FECHA_CORTE = pd.Timestamp("2026-12-13")
par = pd.read_csv(DATA / "parametros.csv").set_index("parametro")["valor"]
CAPACIDAD = float(par["capacidad_semanal_h"])
META_CUMPL = float(par["meta_cumplimiento_programa"])
META_BACKLOG = float(par["meta_backlog_semanas"])
META_DISP = float(par["meta_disponibilidad"])
META_REPUESTOS = float(par["meta_repuestos_criticos"])

eq = pd.read_csv(DATA / "equipo.csv", dtype={"equnr": str})
orden = pd.read_csv(DATA / "orden.csv", dtype={"aufnr": str, "equnr": str})
prog = pd.read_csv(DATA / "programa_semanal.csv", dtype={"aufnr": str})
pres = pd.read_csv(DATA / "presupuesto.csv")
reserva = pd.read_csv(DATA / "reserva.csv", dtype={"aufnr": str, "matnr": str})
parada = pd.read_csv(DATA / "parada_planta.csv")
p_act = pd.read_csv(DATA / "parada_actividad.csv")
p_mat = pd.read_csv(DATA / "parada_material.csv", dtype={"matnr": str})
p_rec = pd.read_csv(DATA / "parada_recurso.csv")
p_riesgo = pd.read_csv(DATA / "parada_riesgo.csv")

for c in ["fecha_creacion", "fecha_inicio_plan", "fecha_fin_plan", "fecha_fin_real"]:
    orden[c] = pd.to_datetime(orden[c])
for c in ["fecha_programada", "fecha_ejecucion"]:
    prog[c] = pd.to_datetime(prog[c])
for c in ["inicio_plan", "fin_plan", "inicio_real", "fin_real"]:
    p_act[c] = pd.to_datetime(p_act[c])
orden["anio"] = orden["fecha_creacion"].dt.year
print(f"Programa: {len(prog):,} filas | Órdenes: {len(orden):,} | Presupuesto: {len(pres)} filas")
"""),
    ("md", """## 1. Cumplimiento del programa semanal

La métrica principal es la proporción de órdenes programadas que se ejecutan **en su semana** (`estado_programa = 'Ejecutada'`). Las ejecutadas fuera de plazo y las no ejecutadas cuentan como incumplimiento.
"""),
    ("code", """prog["cumplida"] = (prog["estado_programa"] == "Ejecutada").astype(int)

por_anio = (prog.groupby("anio")
            .agg(programadas=("aufnr", "count"), ejecutadas=("cumplida", "sum"),
                 fuera_plazo=("estado_programa", lambda s: int((s == "Ejecutada fuera de plazo").sum())),
                 no_ejecutadas=("estado_programa", lambda s: int((s == "No ejecutada").sum()))))
por_anio["cumplimiento"] = por_anio["ejecutadas"] / por_anio["programadas"]

por_centro = (prog[prog["anio"] == 2026].groupby("centro_coste")
              .agg(programadas=("aufnr", "count"), cumplimiento=("cumplida", "mean"))
              .sort_values("cumplimiento"))

print(f"Cumplimiento global: {prog['cumplida'].mean():.1%} | 2025: {por_anio.loc[2025, 'cumplimiento']:.1%} | "
      f"2026: {por_anio.loc[2026, 'cumplimiento']:.1%} | Meta: {META_CUMPL:.0%}")
display(por_anio.round(3))
display(por_centro.round(3))
"""),
    ("code", """# Serie semanal del cumplimiento (solo semanas con al menos 5 órdenes)
sem = (prog.groupby(["semana", "anio", "fecha_inicio_semana"])
       .agg(ordenes=("aufnr", "count"), ejecutadas=("cumplida", "sum"))
       .reset_index())
sem["cumplimiento"] = sem["ejecutadas"] / sem["ordenes"]
sem = sem[sem["ordenes"] >= 5].sort_values("fecha_inicio_semana")
sem["media_movil_8"] = sem["cumplimiento"].rolling(8, min_periods=3).mean()

fig, ax = plt.subplots(figsize=(11, 4.6))
ax.bar(sem["fecha_inicio_semana"], sem["cumplimiento"] * 100, width=6, color=COLORES["light"],
       edgecolor="white", linewidth=0.3, label="Cumplimiento semanal")
ax.plot(sem["fecha_inicio_semana"], sem["media_movil_8"] * 100, color=COLORES["navy"], lw=2,
        label="Media móvil 8 semanas")
ax.axhline(META_CUMPL * 100, color=COLORES["red"], ls="--", lw=1.3, label=f"Meta {META_CUMPL:.0%}")
ax.set_ylim(0, 105)
ax.set_ylabel("Cumplimiento (%)")
ax.set_title("Cumplimiento del programa semanal (semanas con ≥ 5 órdenes programadas)")
ax.xaxis.set_major_formatter(mdates.DateFormatter("%b-%y"))
ax.legend(loc="lower left", frameon=False, ncol=3)
fig.tight_layout()
fig.savefig(IMG / "07_cumplimiento_semanal.png", bbox_inches="tight")
plt.show()
"""),
    ("md", """### Causas de desviación del programa

Cada orden programada que no se ejecutó en su semana tiene una causa registrada. Es la evidencia para atacar la causa raíz en el comité semanal.
"""),
    ("code", """causas = (prog[prog["cumplida"] == 0]["causa_desviacion"].value_counts()
          .rename_axis("causa").reset_index(name="ordenes"))
causas["participacion"] = causas["ordenes"] / causas["ordenes"].sum()
display(causas.round(3))

fig, ax = plt.subplots(figsize=(9.5, 4.2))
d = causas.iloc[::-1]
ax.barh(d["causa"], d["ordenes"], color=COLORES["teal"], height=0.65)
for i, (n, p) in enumerate(zip(d["ordenes"], d["participacion"])):
    ax.text(n + 2, i, f"{n} ({p:.0%})", va="center", fontsize=9)
ax.set_xlim(0, d["ordenes"].max() * 1.2)
ax.set_xlabel("Órdenes programadas no ejecutadas en su semana")
ax.set_title("Causas de desviación del programa semanal")
ax.grid(axis="y", visible=False)
fig.tight_layout()
fig.savefig(IMG / "08_causas_desviacion.png", bbox_inches="tight")
plt.show()
"""),
    ("md", """## 2. Backlog en semanas-hombre

El backlog son las órdenes abiertas (`es_backlog = 'S'`) valorizadas por **horas-hombre restantes**. Se expresa en semanas-hombre dividiendo por la capacidad neta semanal (`capacidad_semanal_h`).
"""),
    ("code", """abiertas = orden[orden["es_backlog"] == "S"].copy()
backlog_tipo = (abiertas.groupby("tipo_mantenimiento")
                .agg(ordenes=("aufnr", "count"), horas=("horas_restantes", "sum"))
                .assign(semanas_hombre=lambda d: d["horas"] / CAPACIDAD)
                .sort_values("horas", ascending=False))

total_h = abiertas["horas_restantes"].sum()
print(f"Backlog total: {total_h:,.0f} h = {total_h / CAPACIDAD:.2f} semanas-hombre (capacidad {CAPACIDAD:.0f} h/semana; meta ≤ {META_BACKLOG:.0f})")
print(f"Antigüedad promedio: {(FECHA_CORTE - abiertas['fecha_inicio_plan']).dt.days.mean():.0f} días | "
      f"máxima: {(FECHA_CORTE - abiertas['fecha_inicio_plan']).dt.days.max():.0f} días")
backlog_tipo.round(1)
"""),
    ("md", """## 3. Costo real vs. presupuesto OPEX / CAPEX

- **OPEX:** el presupuesto anual se reparte en 12 meses; a la fecha de corte se compara contra el presupuesto **vigente prorrateado** (11 meses completos + 13/31 de diciembre).
- **CAPEX:** el presupuesto se reconoce en el mes planificado de ejecución de cada proyecto.

El costo real se toma de `costo_total` de las órdenes (costos incurridos, incluso en órdenes aún abiertas).
"""),
    ("code", """CORTE = pd.Timestamp("2026-12-13")
pres = pres.copy()
pres["factor"] = 1.0
mask_2026 = pres["anio"] == 2026
pres.loc[mask_2026, "factor"] = pres.loc[mask_2026, "mes"].map(lambda m: 1.0 if m < 12 else CORTE.day / 31.0)
pres["vigente"] = pres["monto_presupuestado_usd"] * pres["factor"]

def real_vs_ppto(anio, tipo, prorratear=True):
    p = pres[(pres["anio"] == anio) & (pres["tipo_coste"] == tipo)]
    r = orden[(orden["anio"] == anio) & (orden["clase_coste"] == tipo)]
    ppto = p["vigente"].sum() if prorratear else p["monto_presupuestado_usd"].sum()
    real = r["costo_total"].sum()
    return pd.Series({"real_usd": real, "presupuesto_usd": ppto, "variacion_usd": real - ppto,
                      "variacion_pct": real / ppto - 1})

tabla_ppto = pd.DataFrame({
    "2025 OPEX": real_vs_ppto(2025, "OPEX"),
    "2025 CAPEX": real_vs_ppto(2025, "CAPEX"),
    "2026 YTD OPEX": real_vs_ppto(2026, "OPEX"),
    "2026 YTD CAPEX": real_vs_ppto(2026, "CAPEX"),
}).T
tabla_ppto.round(3)
"""),
    ("code", """# OPEX 2026 por centro de coste
opex_centro = (orden[(orden["anio"] == 2026) & (orden["clase_coste"] == "OPEX")]
               .groupby("centro_coste")["costo_total"].sum().rename("real_usd").reset_index())
ppto_centro = (pres[(pres["anio"] == 2026) & (pres["tipo_coste"] == "OPEX")]
               .groupby("centro_coste")["vigente"].sum().rename("presupuesto_usd").reset_index())
opex_centro = opex_centro.merge(ppto_centro, on="centro_coste")
opex_centro["variacion_pct"] = opex_centro["real_usd"] / opex_centro["presupuesto_usd"] - 1
opex_centro = opex_centro.sort_values("variacion_pct")
opex_show = pd.DataFrame({
    "centro_coste": opex_centro["centro_coste"],
    "real_usd_millones": (opex_centro["real_usd"] / 1e6).round(2),
    "presupuesto_usd_millones": (opex_centro["presupuesto_usd"] / 1e6).round(2),
    "variacion_pct": (opex_centro["variacion_pct"] * 100).round(1),
})
display(opex_show)

fig, ax = plt.subplots(figsize=(10, 4.2))
x = np.arange(len(opex_centro))
ax.bar(x - 0.2, opex_centro["presupuesto_usd"] / 1e6, width=0.4, color=COLORES["gray"], label="Presupuesto vigente")
ax.bar(x + 0.2, opex_centro["real_usd"] / 1e6, width=0.4, color=COLORES["navy"], label="Costo real")
for i, v in enumerate(opex_centro["variacion_pct"]):
    ax.text(i + 0.2, opex_centro["real_usd"].iloc[i] / 1e6 + 0.03, f"{v:+.1%}", ha="center", fontsize=8.5,
            color=COLORES["red"] if v > 0 else COLORES["green"])
ax.set_xticks(x)
ax.set_xticklabels(opex_centro["centro_coste"])
ax.set_ylabel("USD millones")
ax.set_title("OPEX 2026 YTD vs. presupuesto prorrateado por centro de coste")
ax.legend(frameon=False, loc="upper left")
ax.set_ylim(0, opex_centro["real_usd"].max() / 1e6 * 1.28)
fig.tight_layout()
fig.savefig(IMG / "09_opex_real_vs_presupuesto.png", bbox_inches="tight")
plt.show()
"""),
    ("code", """# CAPEX: proyectos y variación
capex = orden[orden["clase_coste"] == "CAPEX"].copy()
capex["variacion_pct"] = capex["costo_total"] / capex["costo_plan"] - 1
capex[["aufnr", "tipo_mantenimiento", "texto_breve", "anio", "centro_coste", "parada_id",
       "costo_plan", "costo_total", "variacion_pct"]].sort_values("variacion_pct", ascending=False).round(3)
"""),
    ("code", """fig, ax = plt.subplots(figsize=(10.5, 4.3))
d = capex.sort_values("variacion_pct")
x = np.arange(len(d))
ax.barh(x + 0.18, d["costo_total"] / 1e3, height=0.36, color=COLORES["navy"], label="Costo real")
ax.barh(x - 0.18, d["costo_plan"] / 1e3, height=0.36, color=COLORES["gray"], label="Presupuesto (plan)")
for i, v in enumerate(d["variacion_pct"]):
    ax.text(max(d["costo_total"].iloc[i], d["costo_plan"].iloc[i]) / 1e3 + 12, i, f"{v:+.1%}",
            va="center", fontsize=8.5, color=COLORES["red"] if v > 0 else COLORES["green"])
etiquetas = [f"{t[:44]}…" if len(t) > 45 else t for t in d["texto_breve"]]
ax.set_yticks(x)
ax.set_yticklabels(etiquetas, fontsize=8.5)
ax.set_xlabel("USD miles")
ax.set_title("CAPEX: presupuesto vs. costo real por proyecto")
ax.legend(frameon=False, loc="lower right")
ax.set_xlim(0, d["costo_total"].max() / 1e3 * 1.22)
ax.grid(axis="y", visible=False)
fig.tight_layout()
fig.savefig(IMG / "10_capex_proyectos.png", bbox_inches="tight")
plt.show()
"""),
    ("md", """## 4. Disponibilidad de repuestos críticos antes de ejecutar

Se analizan las reservas de materiales con criticidad A (`es_critico = 'S'`). Una reserva está **cubierta a tiempo** si su fecha de disponibilidad es igual o anterior a la fecha requerida. El KPI de los últimos 90 días es el que se reporta en la torre de control.
"""),
    ("code", """rc = reserva[reserva["es_critico"] == "S"].copy()
rc["fecha_requerida"] = pd.to_datetime(rc["fecha_requerida"])
desde90 = CORTE - pd.Timedelta(days=90)
rc90 = rc[(rc["fecha_requerida"] >= desde90) & (rc["fecha_requerida"] <= CORTE)]

tabla_rc = pd.DataFrame({
    "Histórico 2025-2026": {"reservas": len(rc), "cubiertas": int((rc["cobertura"] == "Cubierta").sum()),
                             "disponibilidad": (rc["cobertura"] == "Cubierta").mean()},
    "Últimos 90 días": {"reservas": len(rc90), "cubiertas": int((rc90["cobertura"] == "Cubierta").sum()),
                         "disponibilidad": (rc90["cobertura"] == "Cubierta").mean()},
}).T
print(f"Meta de disponibilidad de repuestos críticos: {META_REPUESTOS:.0%}")
display(tabla_rc.round(3))

rc90_sin = rc90[rc90["cobertura"] != "Cubierta"].merge(
    orden[["aufnr", "equnr", "texto_breve", "es_backlog", "horas_restantes"]], on="aufnr")
rc90_sin["demora_dias"] = (pd.to_datetime(rc90_sin["fecha_disponibilidad"]) - rc90_sin["fecha_requerida"]).dt.days
print(f"Reservas críticas no cubiertas en 90 días: {len(rc90_sin)} | demora promedio: {rc90_sin['demora_dias'].mean():.0f} días")
rc90_sin[rc90_sin["es_backlog"] == "S"][["aufnr", "equnr", "texto_breve", "cobertura", "demora_dias", "horas_restantes"]]
"""),
    ("code", """bloq = rc[(rc["cobertura"] != "Cubierta")].merge(orden[orden["es_backlog"] == "S"][["aufnr", "horas_restantes"]], on="aufnr")
print(f"Órdenes del backlog con repuesto crítico sin cubrir: {bloq['aufnr'].nunique()} "
      f"({bloq.drop_duplicates('aufnr')['horas_restantes'].sum():.0f} h restantes)")
"""),
    ("md", """## 5. Parada mayor 2027: Gantt, ruta crítica, materiales y riesgos

La parada `PAR-2027-01` (enero 2027) fue planificada con un DAG de actividades, cálculo CPM determinista de ruta crítica y holguras, reserva de materiales, recursos y registro de riesgos con severidad = probabilidad × impacto.
"""),
    ("code", """p27 = parada[parada["parada_id"] == "PAR-2027-01"].iloc[0]
a27 = p_act[p_act["parada_id"] == "PAR-2027-01"].copy()
crit = a27[a27["es_critica"] == "S"].sort_values("inicio_plan")

inicio_plan = pd.Timestamp(p27["fecha_inicio_plan"])
fin_plan = pd.Timestamp(p27["fecha_fin_plan"])
print(f"{p27['nombre']}")
print(f"Ventana: {inicio_plan:%Y-%m-%d %H:%M} → {fin_plan:%Y-%m-%d %H:%M} ({(fin_plan - inicio_plan).total_seconds() / 3600:.0f} h)")
print(f"Actividades: {len(a27)} | críticas: {len(crit)} | presupuesto: USD {p27['presupuesto_usd']:,.0f}")
print("Ruta crítica:", " → ".join(crit["actividad_id"]))
print(f"Holgura mínima de actividades no críticas: {a27.loc[a27['es_critica'] == 'N', 'holgura_h'].min():.0f} h")

# Gantt
fases = list(dict.fromkeys(a27.sort_values("inicio_plan")["fase"]))
colores_fase = {"Preparación": COLORES["gray"], "Ejecución": COLORES["teal"], "Pruebas": COLORES["amber"]}
fig, ax = plt.subplots(figsize=(12, 8.2))
a27 = a27.sort_values(["inicio_plan", "fin_plan"])
for i, (_, r) in enumerate(a27.iterrows()):
    es_crit = r["es_critica"] == "S"
    ax.barh(i, (r["fin_plan"] - r["inicio_plan"]).total_seconds() / 3600,
            left=mdates.date2num(r["inicio_plan"]), height=0.62,
            color=COLORES["red"] if es_crit else colores_fase.get(r["fase"], COLORES["teal"]),
            alpha=0.92 if es_crit else 0.72, edgecolor="white", linewidth=0.6)
    ax.text(mdates.date2num(r["fin_plan"]) + 0.08, i, f"{r['actividad_id']} · {r['duracion_h']:.0f} h · holgura {r['holgura_h']:.0f} h",
            va="center", fontsize=7.6, color=COLORES["navy"])
ax.set_yticks(range(len(a27)))
ax.set_yticklabels([f"{r['actividad_id']}  {r['actividad'][:52]}" for _, r in a27.iterrows()], fontsize=8)
ax.invert_yaxis()
ax.xaxis.set_major_locator(mdates.DayLocator(interval=1))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%d-%b"))
ax.set_xlim(mdates.date2num(inicio_plan - pd.Timedelta(hours=6)),
            mdates.date2num(fin_plan + pd.Timedelta(hours=40)))
ax.set_title("PAR-2027-01 · Gantt planificado (rojo = ruta crítica CPM)", loc="left", fontsize=12, weight="bold")
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=COLORES["red"], label="Ruta crítica (holgura 0)"),
                   Patch(color=colores_fase["Preparación"], label="Preparación"),
                   Patch(color=colores_fase["Ejecución"], label="Ejecución"),
                   Patch(color=colores_fase["Pruebas"], label="Pruebas")],
          loc="lower right", frameon=False, fontsize=8.5)
fig.tight_layout()
fig.savefig(IMG / "11_gantt_parada_2027.png", bbox_inches="tight")
plt.show()
"""),
    ("code", """# Materiales en riesgo para la parada 2027
m27 = p_mat[p_mat["parada_id"] == "PAR-2027-01"].copy()
m27["desfase_dias"] = (pd.to_datetime(m27["fecha_disponibilidad"]) - pd.to_datetime(m27["fecha_requerida"])).dt.days
print(f"Líneas de material: {len(m27)} | en riesgo (no disponibles a tiempo): {(m27['disponible'] != 'Sí').sum()} | "
      f"costo total: USD {m27['costo_total_usd'].sum():,.0f}")
m27["es_critica"] = m27["actividad_id"].map(a27.set_index("actividad_id")["es_critica"])
m27[m27["disponible"] != "Sí"][["actividad_id", "es_critica", "matnr", "descripcion_material", "cantidad",
                                 "disponible", "estado_entrega", "fecha_requerida", "fecha_disponibilidad",
                                 "desfase_dias", "observacion"]]
"""),
    ("code", """# Riesgos: top severidad y conteo por categoría
r27 = p_riesgo[p_riesgo["parada_id"] == "PAR-2027-01"].sort_values(["severidad", "riesgo_id"], ascending=[False, True])
print(f"Riesgos registrados: {len(r27)} | severidad ≥ 15: {(r27['severidad'] >= 15).sum()} | severidad máxima: {r27['severidad'].max()}")
display(r27[["riesgo_id", "actividad_id", "riesgo", "categoria", "probabilidad", "impacto", "severidad", "mitigacion", "responsable"]].head(10))

# Recursos con sobretiempo
rec27 = p_rec[p_rec["parada_id"] == "PAR-2027-01"].copy()
rec27["utilizacion"] = rec27["horas_demandadas"] / rec27["horas_disponibles"]
rec27[["recurso", "tipo", "personas", "horas_disponibles", "horas_demandadas", "horas_extra_requeridas", "utilizacion"]].sort_values("utilizacion", ascending=False).round(2)
"""),
    ("code", """# Parada 2026 ejecutada: plan vs. real y hallazgo
p26 = parada[parada["parada_id"] == "PAR-2026-01"].iloc[0]
a26 = p_act[p_act["parada_id"] == "PAR-2026-01"]
dur_plan = (pd.Timestamp(p26["fecha_fin_plan"]) - pd.Timestamp(p26["fecha_inicio_plan"])).total_seconds() / 3600
dur_real = (pd.Timestamp(p26["fecha_fin_real"]) - pd.Timestamp(p26["fecha_inicio_real"])).total_seconds() / 3600
hallazgo = a26[a26["actividad_id"] == "A065"].iloc[0]
print(f"PAR-2026-01: duración plan {dur_plan:.0f} h → real {dur_real:.0f} h (+{dur_real - dur_plan:.0f} h)")
print(f"Presupuesto USD {p26['presupuesto_usd']:,.0f} vs. real USD {p26['costo_real_usd']:,.0f} "
      f"({p26['costo_real_usd'] / p26['presupuesto_usd'] - 1:+.1%})")
print(f"Hallazgo no previsto: {hallazgo['actividad']} ({hallazgo['duracion_h']:.0f} h, USD {hallazgo['costo_real_usd']:,.0f})")
"""),
    ("md", """## 6. Hallazgos de planificación y control

- **Cumplimiento del programa:** 80.2 % en 2026 vs. meta de 90 % (87.0 % en 2025). La principal causa de desviación es la falta de recurso o ventana operativa, seguida por la prioridad a correctivos emergentes y la falta de repuesto crítico.
- **Backlog:** 4.47 semanas-hombre (3.20 semanas de backlog correctivo), por encima de la meta de 4. El 75 % del backlog correctivo se concentra en 9 equipos bad actors.
- **Repuestos críticos:** 88.6 % de las reservas críticas de los últimos 90 días estuvieron cubiertas a tiempo (meta 95 %). Los materiales bajo punto de pedido explican la mayor parte de los quiebres.
- **Presupuesto:** OPEX 2026 YTD +2.7 % sobre el presupuesto prorrateado, con Molienda y Mina como centros más presionados; CAPEX +9.0 %, explicado casi por completo por el sobrecosto de la parada mayor 2026 (+11.5 %) tras la grieta en la carcasa del SAG.
- **Parada 2027:** la ruta crítica pasa por el reline del SAG (A010 → … → A100 → Z010) con 224 h de ventana; hay materiales críticos con ETA posterior a la necesidad y riesgos de severidad hasta 20 que requieren plan de mitigación antes del inicio.
"""),
]


def construir(nombre: str, celdas: list[tuple[str, str]]) -> Path:
    nb = nbf.v4.new_notebook()
    nb.metadata["kernelspec"] = {"display_name": "Python 3 (Proyecto)", "language": "python", "name": "python3"}
    nb.metadata["language_info"] = {"name": "python"}
    out = []
    for tipo, contenido in celdas:
        if tipo == "md":
            out.append(nbf.v4.new_markdown_cell(contenido.strip("\n")))
        else:
            out.append(nbf.v4.new_code_cell(contenido.strip("\n")))
    nb.cells = out
    ruta = NB_DIR / nombre
    nbf.write(nb, ruta)
    return ruta


def ejecutar(ruta: Path) -> None:
    nb = nbf.read(ruta, as_version=4)
    client = NotebookClient(nb, timeout=600, kernel_name="python3",
                            resources={"metadata": {"path": str(NB_DIR)}})
    client.execute()
    nbf.write(nb, ruta)
    errores = [o for c in nb.cells if c.cell_type == "code" for o in c.get("outputs", []) if o.get("output_type") == "error"]
    print(f"  {ruta.name}: {len(nb.cells)} celdas, errores={len(errores)}")
    if errores:
        raise SystemExit(f"Error ejecutando {ruta.name}: {errores[0].get('ename')}: {errores[0].get('evalue')}")


def main() -> None:
    NB_DIR.mkdir(exist_ok=True)
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    notebooks = [
        ("01_analisis_fallas_y_bad_actors.ipynb", NB1),
        ("02_mtbf_mttr_disponibilidad.ipynb", NB2),
        ("03_backlog_cumplimiento_presupuesto_parada.ipynb", NB3),
    ]
    for nombre, celdas in notebooks:
        ruta = construir(nombre, celdas)
        print(f"Ejecutando {nombre} ...")
        ejecutar(ruta)


if __name__ == "__main__":
    main()
