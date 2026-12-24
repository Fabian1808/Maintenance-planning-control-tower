"""Tests de carga SQLite y de los 42 controles de calidad declarados."""
from __future__ import annotations

import sqlite3

from src.load_sqlite import cargar, ejecutar_calidad


def test_carga_sqlite_y_controles_de_calidad(tmp_path):
    db_path = tmp_path / "maintenance_test.db"
    con: sqlite3.Connection = cargar(db_path)
    try:
        # Claves foráneas: el esquema declara las relaciones y no debe haber huérfanos
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []

        calidad = ejecutar_calidad(con)
        assert len(calidad) == 42
        assert set(calidad["estado"]) == {"CUMPLE"}, calidad[calidad["estado"] != "CUMPLE"]

        # Las vistas de KPI existen y devuelven exactamente una fila ejecutiva
        fila = con.execute("SELECT * FROM v_kpi_ejecutivo").fetchone()
        assert fila is not None
        assert len(con.execute("SELECT * FROM v_kpi_ejecutivo").fetchall()) == 1

        tablas = {
            r[0] for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert {"equipo", "orden", "aviso", "programa_semanal", "presupuesto"} <= tablas
    finally:
        con.close()
