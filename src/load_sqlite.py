#!/usr/bin/env python3
"""
load_sqlite.py — Carga los CSV sintéticos en SQLite, crea las vistas de KPI y
ejecuta los controles de calidad de datos.

Uso:
    python src/load_sqlite.py

Genera:
    data/maintenance.db          base SQLite lista para consultar
    data/sql_kpi_snapshot.json   resultado de v_kpi_ejecutivo + conteos
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
SQL_DIR = BASE_DIR / "sql"
DB_PATH = DATA_DIR / "maintenance.db"

# Orden de carga respetando dependencias lógicas (las FK se validan al final)
TABLAS = [
    ("ubicacion_tecnica", "ubicacion_tecnica.csv"),
    ("equipo", "equipo.csv"),
    ("plan_mantenimiento", "plan_mantenimiento.csv"),
    ("material", "material.csv"),
    ("parada_planta", "parada_planta.csv"),
    ("aviso", "aviso.csv"),
    ("orden", "orden.csv"),
    ("operaciones", "operaciones.csv"),
    ("programa_semanal", "programa_semanal.csv"),
    ("reserva", "reserva.csv"),
    ("presupuesto", "presupuesto.csv"),
    ("parada_actividad", "parada_actividad.csv"),
    ("parada_material", "parada_material.csv"),
    ("parada_recurso", "parada_recurso.csv"),
    ("parada_riesgo", "parada_riesgo.csv"),
    ("calendario", "calendario.csv"),
    ("parametros", "parametros.csv"),
]


# El CSV usa etiquetas legibles; la base usa los códigos estilo SAP del esquema.
MAPEO = {
    "equipo": {"estado": {"Activo": "ACT", "Inactivo": "INA"}},
    "material": {"tipo_material": {"Consumible": "CONSUMIBLE", "Repuesto": "REPUESTO",
                                   "Repuesto crítico": "REPUESTO"}},
    "reserva": {"estado_reserva": {"Entregada": "ENTREGADA", "Parcial": "PARCIAL",
                                   "Pendiente": "PENDIENTE"}},
}


def _limpiar(df: pd.DataFrame) -> pd.DataFrame:
    """Convierte cadenas vacías en NULL para que las FK y los tipos funcionen."""
    return df.replace({"": None})


def cargar(db_path: Path = DB_PATH) -> sqlite3.Connection:
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA foreign_keys = OFF")
    con.executescript((SQL_DIR / "01_schema.sql").read_text(encoding="utf-8"))
    con.execute("PRAGMA foreign_keys = OFF")  # se validan al final con foreign_key_check

    print(f"Cargando CSV en {db_path.name} ...")
    for tabla, archivo in TABLAS:
        ruta = DATA_DIR / archivo
        df = pd.read_csv(ruta, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        df = _limpiar(df)
        for col, mp in MAPEO.get(tabla, {}).items():
            df[col] = df[col].map(lambda v: mp.get(v, v))
        cols = ", ".join(f'"{c}"' for c in df.columns)
        marcas = ", ".join("?" * len(df.columns))
        con.executemany(
            f'INSERT INTO "{tabla}" ({cols}) VALUES ({marcas})',
            df.itertuples(index=False, name=None),
        )
        print(f"  {tabla:<22} {len(df):>6} filas")
    con.commit()

    con.executescript((SQL_DIR / "02_views_kpi.sql").read_text(encoding="utf-8"))
    con.commit()

    # Validación de claves foráneas (después de cargar y sin el OFF inicial)
    con.execute("PRAGMA foreign_keys = ON")
    fk = con.execute("PRAGMA foreign_key_check").fetchall()
    if fk:
        print(f"  ADVERTENCIA: {len(fk)} violaciones de clave foránea")
        for row in fk[:10]:
            print("   ", row)
    else:
        print("  Claves foráneas: OK")
    return con


def ejecutar_calidad(con: sqlite3.Connection) -> pd.DataFrame:
    sql = (SQL_DIR / "04_data_quality.sql").read_text(encoding="utf-8")
    return pd.read_sql_query(sql, con)


def exportar_snapshot(con: sqlite3.Connection, calidad: pd.DataFrame) -> dict:
    kpi = pd.read_sql_query("SELECT * FROM v_kpi_ejecutivo", con).iloc[0].to_dict()
    kpi = {k: (None if pd.isna(v) else v) for k, v in kpi.items()}
    conteos = {
        t: int(pd.read_sql_query(f"SELECT COUNT(*) AS n FROM {t}", con).iloc[0]["n"])
        for t in [
            "equipo", "aviso", "orden", "operaciones", "reserva", "programa_semanal",
            "presupuesto", "parada_planta", "parada_actividad", "parada_material",
            "parada_recurso", "parada_riesgo",
        ]
    }
    controles_ok = int((calidad["estado"] == "CUMPLE").sum())
    snapshot = {
        "kpi": kpi,
        "conteos": conteos,
        "controles_calidad": {
            "total": int(len(calidad)),
            "cumple": controles_ok,
            "revisar": int(len(calidad) - controles_ok),
            "detalle": calidad.to_dict("records"),
        },
    }
    (DATA_DIR / "sql_kpi_snapshot.json").write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return snapshot


def main() -> None:
    con = cargar()
    calidad = ejecutar_calidad(con)
    print("\nControles de calidad:")
    print(calidad.to_string(index=False))
    fallas = calidad[calidad["estado"] != "CUMPLE"]
    if len(fallas):
        print(f"\n{len(fallas)} controles requieren revisión:")
        for _, r in fallas.iterrows():
            print(f"  - {r['control']}: {r['fallas']} filas")
    else:
        print("\nTodos los controles de calidad cumplen.")

    snap = exportar_snapshot(con, calidad)
    print("\nSnapshot SQL:")
    for k, v in snap["kpi"].items():
        print(f"  {k}: {v}")
    print(f"\nDB: {DB_PATH}")
    con.close()
    if len(fallas):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
