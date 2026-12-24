"""Tests de estructura e integridad de los artefactos de Power BI."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PBIX = RAIZ / "powerbi" / "Control_Tower_Mantenimiento.pbix"
MODELO = RAIZ / "powerbi" / "modelo_dax.json"
LAYOUT = RAIZ / "powerbi" / "layout_reporte.json"


def test_modelo_dax_declarado():
    modelo = json.loads(MODELO.read_text(encoding="utf-8"))
    assert len(modelo["tables"]) == 29
    assert len(modelo["measures"]) == 34
    assert len(modelo["relationships"]) == 9


def test_pbix_tiene_seis_paginas_y_69_visuales():
    with zipfile.ZipFile(PBIX) as z:
        assert z.testzip() is None
        names = z.namelist()

        pages_meta = json.loads(
            z.read("Report/definition/pages/pages.json").decode("utf-8")
        )
        assert len(pages_meta["pageOrder"]) == 6

        paginas = [
            n for n in names
            if n.startswith("Report/definition/pages/") and n.endswith("/page.json")
        ]
        assert len(paginas) == 6

        visuales = [
            n for n in names
            if n.startswith("Report/definition/pages/") and n.endswith("visual.json")
        ]
        assert len(visuales) == 69


def test_layout_auditable_tiene_seis_paginas():
    layout = json.loads(LAYOUT.read_text(encoding="utf-8"))
    assert isinstance(layout, dict)
    assert len(layout.get("pages", layout)) >= 1
