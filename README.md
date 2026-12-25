# Maintenance Planning Control Tower

**Torre de control de planificación de mantenimiento** inspirada en SAP PM: del aviso a la orden, del programa semanal al backlog, y de la parada mayor al presupuesto OPEX/CAPEX.

> **Datos 100 % sintéticos.** El repositorio no contiene información de ninguna empresa ni de un SAP real. El objetivo es demostrar modelado de datos, cálculo de KPIs, análisis de confiabilidad y diseño de un tablero de control con decisiones asociadas.

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/SQL-SQLite-003B57?logo=sqlite&logoColor=white)
![Power BI](https://img.shields.io/badge/Dashboard-Power%20BI-F2C811?logo=powerbi&logoColor=black)
![Licencia](https://img.shields.io/badge/Licencia-MIT-green)
[![CI](https://github.com/Fabian1808/Maintenance-planning-control-tower/actions/workflows/ci.yml/badge.svg)](https://github.com/Fabian1808/Maintenance-planning-control-tower/actions/workflows/ci.yml)

**[▶ Ver el tablero en línea](https://app.powerbi.com/view?r=eyJrIjoiNmZhZmI0ZGEtZmZlNS00YTlhLTkxMGMtY2U1YmVkN2VhYjZjIiwidCI6ImM0YTY2YzM0LTJiYjctNDUxZi04YmUxLWIyYzI2YTQzMDE1OCIsImMiOjR9)** · sin instalación, directo en el navegador.

---

## 1. Qué resuelve

Una planta concentradora necesita responder cada semana cuatro preguntas:

1. **¿Qué trabajo está pendiente y cuánto capacidad consume?** → backlog en horas-hombre y semanas-hombre.
2. **¿Qué se cumplió de lo programado y por qué falló el resto?** → cumplimiento semanal y causas de desviación.
3. **¿Qué equipos concentran las fallas y la parada?** → Pareto de bad actors, MTBF, MTTR y disponibilidad.
4. **¿Cuánto cuesta y qué riesgo tiene la próxima parada mayor?** → OPEX/CAPEX, CPM, materiales y riesgos.

El proyecto conecta esas preguntas con un modelo relacional, consultas SQL, notebooks reproducibles y un tablero de seis páginas.

## 2. Hallazgos principales

| Indicador | Resultado | Meta | Lectura |
|---|---:|---:|---|
| Cumplimiento del programa (2026) | **80.2 %** | ≥ 90 % | 210 órdenes no ejecutadas en su semana |
| Backlog total | **4.47 semanas-hombre** | ≤ 4 | 2,146 h restantes sobre 480 h/semana |
| Backlog correctivo | **3.20 semanas-hombre** | — | 71.6 % del backlog total |
| Concentración de bad actors | **Top 9 = 75.2 %** | — | 15 % de los equipos concentra el backlog correctivo |
| Horas PM + PdM | **42.6 %** | ≥ 75 % | Ratio PM+PdM/CM = 0.74 |
| Disponibilidad de flota | **98.9 %** | ≥ 95 % | 3 equipos bajo la meta |
| MTBF / MTTR global | **1,022 h / 11.3 h** | — | 794 fallas y 9,000 h de parada |
| Repuestos críticos a tiempo (90 d) | **88.6 %** | ≥ 95 % | 2 órdenes del backlog bloqueadas |
| OPEX 2026 YTD vs. presupuesto | **+2.7 %** | ≤ 100 % | USD 5.49 M real vs. USD 5.35 M vigente |
| CAPEX 2026 YTD vs. presupuesto | **+9.1 %** | ≤ 100 % | USD 1.87 M real vs. USD 1.72 M vigente |

**Parada mayor PAR-2027-01:** 224 h de ventana, 44 actividades (12 críticas), presupuesto USD 1.07 M, 18 líneas de material (7 en riesgo) y 12 riesgos (4 con severidad ≥ 15).

Resultados completos y notas metodológicas: [`docs/kpi_resultados.md`](docs/kpi_resultados.md).

## 3. Arquitectura

```text
src/generate_data.py          CSV sintéticos con semilla reproducible
        │
        ├──► data/*.csv ──────────────► src/kpis.py ──► data/kpi_snapshot.json
        │                                       └────► docs/kpi_resultados.md
        │
        ├──► src/load_sqlite.py ──────► data/maintenance.db
        │        │                       sql/01_schema.sql
        │        │                       sql/02_views_kpi.sql
        │        │                       sql/03_consultas_kpi.sql
        │        └────────────────────── sql/04_data_quality.sql (42 controles)
        │
        ├──► notebooks/*.ipynb ◄────── src/build_notebooks.py
        │        └──► docs/img/*.png
        │
        └──► src/build_powerbi_model.py ──► powerbi/modelo_dax.json
                     │                        powerbi/datos_dashboard/*.csv
                     └──► src/build_powerbi_report.py ──► PBIX (6 páginas, 69 visuales)
```

## 4. Estructura del repositorio

| Ruta | Contenido |
|---|---|
| `data/` | CSV sintéticos, snapshot de KPIs y base SQLite generada |
| `src/generate_data.py` | Generador determinista de datos y reglas de negocio |
| `src/kpis.py` | Cálculo reproducible de KPIs y reporte Markdown |
| `src/load_sqlite.py` | Carga de CSV, creación de vistas y controles de calidad |
| `src/build_notebooks.py` | Construcción y ejecución de los notebooks |
| `src/build_powerbi_model.py` | Agregados y medidas DAX del tablero |
| `src/powerbi_layout.py` | Utilidades para construir el layout del PBIX |
| `src/build_powerbi_report.py` | Genera las páginas del tablero y las inyecta en el PBIX |
| `src/audit_pbix.py` | Auditoría opcional de consistencia modelo/PBIX/layout |
| `sql/` | Esquema, vistas de KPI, consultas de negocio y 42 controles |
| `notebooks/` | Análisis de fallas, confiabilidad, backlog, presupuesto y parada |
| `powerbi/` | PBIX, modelo DAX, datos agregados y layout auditable |
| `docs/` | Proceso, resultados, glosario y gráficos |
| `docs/img/` | Gráficos generados por los notebooks |

## 5. Cómo reproducirlo

Requisitos: **Python 3.11+** (probado con 3.12/3.13) y, para abrir o regenerar el tablero, **Power BI Desktop** (opcional).

```bash
python -m venv .venv
# Linux / macOS
source .venv/bin/activate
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Pipeline completo:

```bash
python src/generate_data.py        # regenera los CSV (semilla fija)
python src/kpis.py                 # KPIs en JSON + Markdown
python src/load_sqlite.py          # SQLite, vistas y 42 controles
python src/build_powerbi_model.py  # 29 tablas agregadas y 34 medidas DAX
python src/build_powerbi_report.py # layout de 6 páginas dentro del PBIX
python src/build_notebooks.py      # notebooks ejecutados y PNG (opcional)
pytest -q                          # tests de KPIs, SQL y PBIX
ruff check src tests               # lint (config en ruff.toml)
```

> `generate_data.py` es determinista: con la semilla `20261214` vuelve a producir exactamente los mismos datos. Si no necesitas regenerar los CSV, puedes ejecutar solo `kpis.py`, `load_sqlite.py` y los scripts de Power BI.
>
> `build_powerbi_model.py` genera las definiciones agregadas (`modelo_dax.json` y CSV), pero **no reconstruye el `DataModel` embebido del PBIX**. `build_powerbi_report.py` conserva ese modelo y reemplaza solo el layout. Si cambias la semilla o las tablas, reconstruye el modelo en Power BI Desktop/Tabular Editor antes de regenerar el informe.

### Consultas SQL

La base `data/maintenance.db` se puede abrir con cualquier cliente SQLite. Por ejemplo:

```bash
sqlite3 data/maintenance.db ".read sql/03_consultas_kpi.sql"
```

o desde Python:

```python
import sqlite3, pandas as pd
con = sqlite3.connect("data/maintenance.db")
print(pd.read_sql("SELECT * FROM v_kpi_ejecutivo", con))
```

## 6. Tablero de Power BI

**Ver en línea:** https://app.powerbi.com/view?r=eyJrIjoiNmZhZmI0ZGEtZmZlNS00YTlhLTkxMGMtY2U1YmVkN2VhYjZjIiwidCI6ImM0YTY2YzM0LTJiYjctNDUxZi04YmUxLWIyYzI2YTQzMDE1OCIsImMiOjR9

El archivo `powerbi/Control_Tower_Mantenimiento.pbix` contiene un modelo embebido y un informe de **6 páginas / 69 visuales**, generado de forma reproducible:

| Página | Pregunta de decisión | Visuales principales |
|---|---|---|
| 1 · Resumen ejecutivo | ¿Cómo está la operación a la fecha de corte? | 8 tarjetas KPI, semáforo, backlog por tipo, disponibilidad por tipo |
| 2 · Cumplimiento del programa | ¿Se ejecutó lo programado en su semana? | Evolución semanal, media móvil, centros, causas de desviación |
| 3 · Backlog y bad actors | ¿Dónde está el trabajo pendiente? | Backlog por tipo y centro, Pareto Top 9 |
| 4 · Confiabilidad | ¿Qué equipos explican la parada? | Disponibilidad, MTBF vs. MTTR, peores equipos |
| 5 · Presupuesto OPEX/CAPEX | ¿Estamos dentro del presupuesto? | OPEX mensual real vs. vigente, variación por centro, CAPEX |
| 6 · Parada mayor 2027 | ¿Qué riesgos tiene la próxima parada? | Actividades, materiales en riesgo, riesgos, recursos |

Para regenerar solo el informe:

```bash
python src/build_powerbi_model.py
python src/build_powerbi_report.py
```

`build_powerbi_report.py` conserva el `DataModel` y reemplaza únicamente `Report/Layout`. Antes de escribir, guarda una copia en `powerbi/_backup/` y deja el layout legible en `powerbi/layout_reporte.json`. Usa `--dry-run` para auditar sin tocar el PBIX.

> La versión en línea se publicó con **Publicar en la web**. Si regeneras el layout, vuelve a abrir el PBIX en Power BI Desktop y usa `Inicio → Publicar` para actualizar el enlace; la URL se mantiene.
>
> Tras la publicación, Power BI Desktop guardó el PBIX en formato **PBIR** (`Report/definition/...`). `build_powerbi_report.py` genera el layout legacy: para volver a ejecutarlo, guarda una copia con PBIR desactivado o parte de `powerbi/_backup/`. La auditoría (`audit_pbix.py`) funciona con ambos formatos.

## 7. Notebooks

| Notebook | Contenido |
|---|---|
| [`01_analisis_fallas_y_bad_actors.ipynb`](notebooks/01_analisis_fallas_y_bad_actors.ipynb) | Pareto de fallas, modos de falla y bad actors |
| [`02_mtbf_mttr_disponibilidad.ipynb`](notebooks/02_mtbf_mttr_disponibilidad.ipynb) | MTBF, MTTR y disponibilidad por equipo/tipo |
| [`03_backlog_cumplimiento_presupuesto_parada.ipynb`](notebooks/03_backlog_cumplimiento_presupuesto_parada.ipynb) | Backlog, cumplimiento, presupuesto y parada 2027 |

Los notebooks se ejecutan y guardan con salidas incrustadas mediante `src/build_notebooks.py`. Los gráficos también quedan en `docs/img/`.

### Algunos gráficos

| Pareto de bad actors | Disponibilidad por tipo |
|---|---|
| ![Pareto de backlog correctivo](docs/img/02_pareto_backlog_correctivo.png) | ![Disponibilidad por tipo de equipo](docs/img/04_disponibilidad_tipo_equipo.png) |

| MTBF vs. MTTR | Gantt de la parada 2027 |
|---|---|
| ![MTBF vs MTTR](docs/img/06_mtbf_vs_mttr.png) | ![Gantt parada 2027](docs/img/11_gantt_parada_2027.png) |

## 8. Modelo de datos

El esquema simplifica SAP PM en 17 tablas:

- **Maestros:** `ubicacion_tecnica`, `equipo`, `plan_mantenimiento`, `material`.
- **Transacciones:** `aviso`, `orden`, `operaciones`, `reserva`, `programa_semanal`.
- **Planificación y control:** `presupuesto`, `calendario`, `parametros`.
- **Parada de planta:** `parada_planta`, `parada_actividad`, `parada_material`, `parada_recurso`, `parada_riesgo`.

Flujo lógico:

```text
Aviso (qmnum) ──► Orden (aufnr) ──► Operaciones
      │                ├── Reservas ──► Material
      │                └── Costos OPEX/CAPEX
      └── Modo de falla / parada ──► Confiabilidad
```

Documentación detallada: [`docs/modelo_datos.md`](docs/modelo_datos.md), [`docs/proceso_planificacion.md`](docs/proceso_planificacion.md) y [`docs/glosario.md`](docs/glosario.md).

## 9. Calidad y reproducibilidad

- **42 controles de calidad** en `sql/04_data_quality.sql`: integridad referencial, coherencia temporal, estados, costos y consistencia de la parada. Todos deben devolver 0 fallas.
- **Semilla fija** (`20261214`) para regenerar los datos.
- **KPIs versionados** en `data/kpi_snapshot.json` y `data/sql_kpi_snapshot.json`.
- **Layout del tablero auditable** en `powerbi/layout_reporte.json`.
- **Suite pytest** (`tests/`): valida que el snapshot de KPIs coincida con `src/kpis.py`, que los 42 controles SQL devuelvan 0 fallas, las claves foráneas y las 6 páginas/69 visuales del PBIX. Se ejecuta en GitHub Actions junto con **Ruff** (`ruff check src tests`).
- **Auditoría del PBIX** con `python src/audit_pbix.py` (requiere `pip install pbixray`): compara tablas, columnas, filas, medidas y referencias del informe.
- **Copia de seguridad automática** del PBIX antes de inyectar el layout.

## 10. Estado del proyecto y próximos pasos

**Completado**

- [x] Generación de datos sintéticos y diccionario de campos.
- [x] Modelo SQLite, vistas de KPI, consultas de negocio y 42 controles.
- [x] Cálculo reproducible de KPIs y reporte ejecutivo.
- [x] Tres notebooks ejecutados con gráficos exportados.
- [x] Agregados y medidas DAX para Power BI.
- [x] Layout del tablero de 6 páginas y script de inyección reproducible.
- [x] Auditoría de consistencia modelo/PBIX/layout.
- [x] Documentación de proceso, glosario y resultados.
- [x] Tests automatizados de KPIs, controles SQL, integridad SQLite y estructura del PBIX, ejecutados en CI con lint Ruff.

**Pendiente / opcional**

- [ ] Automatizar la reconstrucción del `DataModel` del PBIX desde `modelo_dax.json` (hoy el script conserva el modelo embebido y solo regenera el layout).
- [ ] Crear las 9 relaciones del modelo en el PBIX (están definidas en `modelo_dax.json`, pero el modelo embebido actual no las incluye).
- [ ] Validar el render final en Power BI Desktop y ajustar formatos visuales si hace falta (el entorno de desarrollo no tiene Power BI Desktop instalado).
- [ ] Corregir la tarjeta **«Órdenes bloqueadas»** del tablero publicado: muestra «(En blanco)» aunque el snapshot y los CSV contienen 4 órdenes bloqueadas; requiere refrescar el modelo en Power BI Desktop y republicar.
- [ ] Exportar capturas o PDF del tablero para el portafolio.
- [ ] Publicar el PBIX en Power BI Service con un gateway o actualización programada.
- [ ] Incorporar escenarios what-if de capacidad y presupuesto.

## 11. Autor y licencia

Proyecto de portafolio de **Fabian Urteaga Ramírez**. Distribuido bajo licencia [MIT](LICENSE).

> Si este repositorio te resulta útil, ten en cuenta que los datos son sintéticos: los resultados sirven para demostrar metodología, no para tomar decisiones sobre una planta real.
