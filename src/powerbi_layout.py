"""
powerbi_layout.py — utilidades para construir el `Report/Layout` clásico de un PBIX.

Power BI Desktop guarda el informe clásico como un único JSON UTF-16-LE dentro de
la entrada `Report/Layout` del archivo .pbix. Este módulo arma las páginas y los
contenedores de visuales con la estructura que espera Desktop (version 5.51) y
permite inyectarlos sin tocar el modelo semántico (`DataModel`).

El objetivo es que el tablero sea reproducible: `src/build_powerbi_report.py`
genera el layout a partir de los agregados de `powerbi/datos_dashboard/` y lo
inyecta en la copia de trabajo del PBIX.
"""

from __future__ import annotations

import io
import json
import shutil
import zipfile
from pathlib import Path

# colores de la identidad del tablero
AZUL = "#0B4F6C"
AZUL_CLARO = "#1B7A9E"
VERDE = "#1B998B"
AMBAR = "#E3A008"
ROJO = "#C0392B"
GRIS = "#5B6770"
GRIS_CLARO = "#F4F6F8"
BORDE = "#D9E1E8"
TEXTO = "#1F2933"


def literal(value: str, quoted: bool = True) -> dict:
    """Expresión DAX literal para los `objects` de un visual."""
    if quoted:
        value = "'" + str(value).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": value}}}


def solid(color: str) -> dict:
    return {"solid": {"color": color}}


def col(entity: str, prop: str) -> dict:
    return {
        "Column": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": prop},
        "Name": f"{entity}.{prop}",
        "NativeReferenceName": prop,
    }


def measure(entity: str, prop: str) -> dict:
    return {
        "Measure": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": prop},
        "Name": f"{entity}.{prop}",
        "NativeReferenceName": prop,
    }


def agg_sum(entity: str, prop: str) -> dict:
    ref = f"Sum({entity}.{prop})"
    return {
        "Aggregation": {
            "Expression": {"Column": {"Expression": {"SourceRef": {"Source": "m"}}, "Property": prop}},
            "Function": 0,
        },
        "Name": ref,
        "NativeReferenceName": f"Suma de {prop}",
    }


def prototype(entity: str, selects: list[dict]) -> dict:
    return {
        "Version": 2,
        "From": [{"Name": "m", "Entity": entity, "Type": 0}],
        "Select": selects,
    }


def title(text: str, size: int = 12, color: str = TEXTO) -> dict:
    return {
        "title": [
            {
                "properties": {
                    "show": literal("true", False),
                    "text": literal(text),
                    "fontSize": literal(f"{size}D", False),
                    "fontColor": solid(color),
                    "alignment": literal("left"),
                }
            }
        ]
    }


def frame(fill: str = "#FFFFFF", border: str = BORDE) -> dict:
    return {
        "background": [{"properties": {"show": literal("true", False), "color": solid(fill)}}],
        "border": [
            {
                "properties": {
                    "show": literal("true", False),
                    "color": solid(border),
                    "radius": literal("4D", False),
                }
            }
        ],
    }


def visual(
    name: str,
    kind: str,
    x: int,
    y: int,
    width: int,
    height: int,
    projections: dict | None = None,
    selects: list[dict] | None = None,
    entity: str | None = None,
    objects: dict | None = None,
    vc_objects: dict | None = None,
    sort: dict | None = None,
    z: int = 0,
) -> dict:
    single: dict = {"visualType": kind, "drillFilterOtherVisuals": True}
    if projections is not None:
        single["projections"] = projections
    if selects:
        single["prototypeQuery"] = prototype(entity or "", selects)
    if objects:
        single["objects"] = objects
    if vc_objects:
        single["vcObjects"] = vc_objects
    if sort:
        single["sortDefinition"] = sort
    config = {
        "name": name,
        "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": z, "width": width, "height": height}}],
        "singleVisual": single,
    }
    return {
        "x": x,
        "y": y,
        "z": z,
        "width": width,
        "height": height,
        "config": json.dumps(config, ensure_ascii=False, separators=(",", ":")),
        "filters": "[]",
        "tabOrder": z,
    }


def card(name: str, x: int, y: int, w: int, h: int, table: str, meas: str, caption: str,
         color: str = AZUL, accent: str = GRIS) -> dict:
    vc = title(caption, 10, accent)
    vc.update(frame())
    obj = {
        "labels": [
            {
                "properties": {
                    "color": solid(color),
                    "fontSize": literal("24D", False),
                    "bold": literal("true", False),
                }
            }
        ],
        "categoryLabels": [{"properties": {"show": literal("false", False)}}],
    }
    return visual(
        name, "card", x, y, w, h,
        projections={"Values": [{"queryRef": f"{table}.{meas}"}]},
        selects=[measure(table, meas)],
        entity=table,
        objects=obj,
        vc_objects=vc,
    )


def textbox(name: str, x: int, y: int, w: int, h: int, text: str, size: int = 20,
            color: str = TEXTO, bold: bool = True, align: str = "left") -> dict:
    cfg = {
        "name": name,
        "layouts": [{"id": 0, "position": {"x": x, "y": y, "z": 0, "width": w, "height": h}}],
        "singleVisual": {
            "visualType": "textbox",
            "objects": {
                "general": [
                    {
                        "properties": {
                            "paragraphs": [
                                {
                                    "textRuns": [
                                        {
                                            "value": text,
                                            "textStyle": {
                                                "fontSize": f"{size}pt",
                                                "fontWeight": "bold" if bold else "normal",
                                                "color": color,
                                            },
                                        }
                                    ],
                                    "horizontalTextAlignment": align,
                                }
                            ]
                        }
                    }
                ]
            },
            "drillFilterOtherVisuals": True,
        },
    }
    return {
        "x": x, "y": y, "z": 0, "width": w, "height": h,
        "config": json.dumps(cfg, ensure_ascii=False, separators=(",", ":")),
        "filters": "[]",
        "tabOrder": 0,
    }


def table_visual(name: str, x: int, y: int, w: int, h: int, entity: str,
                 columns: list[str], caption: str, widths: dict[str, int] | None = None,
                 sort: dict | None = None) -> dict:
    vc = title(caption, 11)
    vc.update(frame())
    obj = {}
    if widths:
        obj["columnWidth"] = [
            {"properties": {"value": literal(f"{px}D", False)}, "selector": {"metadata": f"{entity}.{c}"}}
            for c, px in widths.items()
        ]
    obj["grid"] = [
        {"properties": {"gridVertical": literal("false", False), "gridHorizontal": literal("true", False),
                        "rowPadding": literal("2D", False)}}
    ]
    return visual(
        name, "tableEx", x, y, w, h,
        projections={"Values": [{"queryRef": f"{entity}.{c}"} for c in columns]},
        selects=[col(entity, c) for c in columns],
        entity=entity,
        objects=obj,
        vc_objects=vc,
        sort=sort,
    )


def chart(name: str, kind: str, x: int, y: int, w: int, h: int, entity: str,
          category: str, values: list[str], caption: str,
          category_is_measure: bool = False, values_are_columns: bool = False,
          series: str | None = None, sort: dict | None = None) -> dict:
    vc = title(caption, 11)
    vc.update(frame())
    selects = []
    if category_is_measure:
        selects.append(measure(entity, category))
    else:
        selects.append(col(entity, category))
    if values_are_columns:
        selects.extend(agg_sum(entity, v) for v in values)
        y_refs = [f"Sum({entity}.{v})" for v in values]
    else:
        selects.extend(measure(entity, v) for v in values)
        y_refs = [f"{entity}.{v}" for v in values]
    proj = {
        "Category": [{"queryRef": f"{entity}.{category}"}],
        "Y": [{"queryRef": ref} for ref in y_refs],
    }
    if series:
        selects.append(col(entity, series))
        proj["Series"] = [{"queryRef": f"{entity}.{series}"}]
    return visual(
        name, kind, x, y, w, h,
        projections=proj,
        selects=selects,
        entity=entity,
        vc_objects=vc,
        sort=sort,
    )


def scatter(name: str, x: int, y: int, w: int, h: int, entity: str,
            details: str, x_value: str, y_value: str, caption: str,
            size_value: str | None = None, values_are_columns: bool = True) -> dict:
    """Gráfico de dispersión: detalles, eje X, eje Y y tamaño opcional."""
    vc = title(caption, 11)
    vc.update(frame())

    def sel(prop: str) -> tuple[dict, str]:
        if values_are_columns:
            return agg_sum(entity, prop), f"Sum({entity}.{prop})"
        return measure(entity, prop), f"{entity}.{prop}"

    selects = [col(entity, details)]
    proj = {"Category": [{"queryRef": f"{entity}.{details}"}]}
    for clave, prop in (("X", x_value), ("Y", y_value)):
        s, ref = sel(prop)
        selects.append(s)
        proj[clave] = [{"queryRef": ref}]
    if size_value:
        s, ref = sel(size_value)
        selects.append(s)
        proj["Size"] = [{"queryRef": ref}]
    return visual(
        name, "scatterChart", x, y, w, h,
        projections=proj,
        selects=selects,
        entity=entity,
        vc_objects=vc,
    )


def page(name: str, display: str, ordinal: int, containers: list[dict],
         width: int = 1280, height: int = 720) -> dict:
    return {
        "id": ordinal,
        "name": name,
        "displayName": display,
        "filters": "[]",
        "ordinal": ordinal,
        "visualContainers": containers,
        "config": "{}",
        "displayOption": 1,
        "width": width,
        "height": height,
    }


def build_layout(sections: list[dict]) -> dict:
    config = {
        "version": "5.51",
        "themeCollection": {"baseTheme": {"name": "CY24SU02", "version": "5.51", "type": 2}},
        "activeSectionIndex": 0,
        "defaultDrillFilterOtherVisuals": True,
        "linguisticSchemaSyncVersion": 2,
        "settings": {
            "useNewFilterPaneExperience": True,
            "allowChangeFilterTypes": True,
            "useStylableVisualContainerHeader": True,
            "queryLimitOption": 6,
            "exportDataMode": 1,
            "useDefaultAggregateDisplayName": True,
        },
        "objects": {
            "section": [{"properties": {"verticalAlignment": literal("Top")}}],
            "outspacePane": [{"properties": {"expanded": literal("true", False)}}],
        },
    }
    return {
        "id": 0,
        "resourcePackages": [
            {
                "resourcePackage": {
                    "name": "SharedResources",
                    "type": 2,
                    "items": [{"type": 202, "path": "BaseThemes/CY24SU02.json", "name": "CY24SU02"}],
                    "disabled": False,
                }
            }
        ],
        "sections": sections,
        "config": json.dumps(config, ensure_ascii=False, separators=(",", ":")),
        "layoutOptimization": 0,
    }


def inject_layout(src: Path, dst: Path, layout: dict) -> None:
    """Copia un PBIX reemplazando únicamente `Report/Layout`."""
    raw = json.dumps(layout, ensure_ascii=False, separators=(",", ":")).encode("utf-16-le")
    tmp = dst.with_suffix(".tmp")
    with zipfile.ZipFile(src, "r") as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "Report/Layout":
                data = raw
            zout.writestr(item, data)
    shutil.move(tmp, dst)
