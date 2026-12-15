# Proceso de planificación y control de mantenimiento

> Documento metodológico del proyecto **Maintenance Planning Control Tower**.  
> Los datos que alimentan el modelo son **sintéticos** y no representan a ninguna empresa ni a SAP real.

El proyecto modela el ciclo completo de planificación de mantenimiento de una planta concentradora, desde la detección de la falla hasta el cierre de la orden, el control semanal del programa y la planificación de la parada mayor. El objetivo es demostrar cómo se conectan los datos, los indicadores y la gestión: no alcanza con reportar KPIs, hay que entender qué decisión habilita cada uno.

---

## 1. Alcance del proceso

| Etapa | Pregunta de negocio | Evidencia en los datos |
|---|---|---|
| Identificación | ¿Qué se debe hacer y por qué? | `aviso` (M1/M2/M3), modo de falla, tiempo de parada |
| Priorización | ¿Qué hacemos primero? | criticidad del equipo, prioridad de la orden, avisos con parada |
| Planificación | ¿Con qué materiales, personas y operaciones? | `operaciones`, `reserva`, `material`, horas estándar |
| Programación | ¿Cuándo y con qué capacidad? | `programa_semanal`, capacidad semanal (horas-hombre) |
| Ejecución | ¿Se cumplió lo programado? | fechas reales, horas reales, estado de la orden |
| Cierre | ¿Cuánto costó y qué aprendimos? | costos, modo de falla, cierre técnico (TECO/CLSD) |
| Control | ¿Dónde actuar esta semana? | KPIs, Pareto, backlog, presupuesto, parada |

---

## 2. Flujo de una orden (SAP PM simplificado)

```
Aviso (qmnum) ──► Orden (aufnr) ──► Operaciones (aufpl/aplzl)
      │                │
      │                ├── Reservas (rsnum/rspos) ──► Material (matnr)
      │                └── Costos (MO + materiales + servicios)
      │
      └── Modo de falla / tiempo de parada ──► Análisis de confiabilidad
```

1. **Aviso:** se registra la anomalía. Los avisos de falla (M1/M2) generan una orden correctiva; los avisos de mantenimiento (M3) respaldan la ejecución de un plan preventivo.
2. **Orden:** define el alcance, la prioridad, el centro de coste y la clase de orden:
   - `PM01` preventiva,
   - `PM02` correctiva,
   - `PM03` predictiva,
   - `PM04` parada mayor (CAPEX),
   - `PM05` mejora (CAPEX).
3. **Operaciones:** secuencia de tareas con horas planificadas y reales; permiten explicar el consumo de capacidad.
4. **Reservas:** materiales comprometidos con fecha requerida y fecha de disponibilidad; son la base del KPI de repuestos críticos.
5. **Cierre:** la orden pasa a `TECO` (ejecutada técnicamente) o `CLSD`. Las órdenes abiertas (`REL`, `PCNF`) forman el backlog.

---

## 3. Cadencia semanal de la torre de control

| Momento | Actividad | Responsable | Salida |
|---|---|---|---|
| Lunes AM | Revisión de avisos y correctivos emergentes | Supervisión + Planificación | Lista priorizada de la semana |
| Lunes PM | Planificación de órdenes: materiales, permisos, operaciones | Planificador | Órdenes listas para programar |
| Martes | Comité de programa semanal: capacidad, ventanas y restricciones | Jefe de Mantenimiento + Operaciones | Programa semanal comprometido |
| Miércoles a domingo | Ejecución y actualización diaria | Supervisión | Estado real de las órdenes |
| Viernes | Cierre de semana y cálculo de KPIs | Planificación | Reporte de cumplimiento y backlog |
| Mensual | Revisión de presupuesto OPEX/CAPEX y bad actors | Gerencia de Mantenimiento | Plan de acción y forecast |

La **capacidad neta** del modelo es de 480 horas-hombre por semana (12 equivalentes). El backlog se expresa en **semanas-hombre**: horas restantes ÷ capacidad semanal.

---

## 4. Gestión del backlog

El backlog no es “todo lo pendiente”: es la cartera de órdenes abiertas valorizada en horas-hombre y clasificada por tipo, antigüedad y criticidad. En el modelo:

- una orden abierta (`REL`, `PCNF`, `CNF`) se marca con `es_backlog = 'S'`;
- `horas_restantes` refleja el trabajo que falta, no las horas planificadas originales;
- el backlog se revisa por tipo (preventivo, predictivo, correctivo) y por equipo;
- el **Pareto de bad actors** identifica qué equipos concentran el backlog correctivo;
- la meta es **≤ 4 semanas-hombre** y el resultado del snapshot es **4,47 semanas** (3,20 de backlog correctivo).

### Regla de priorización utilizada

1. Riesgo de seguridad o medioambiental.
2. Equipo crítico A con parada de planta o pérdida de producción.
3. Correctivo con repuesto crítico disponible.
4. Preventivo/predictivo vencido o con ventana operativa.
5. Mejoras y trabajos no críticos.

---

## 5. Planificación de la parada de planta

La parada mayor se planifica como un proyecto con:

- **DAG de actividades** con predecesoras de fin a inicio;
- **CPM determinista** (forward/backward pass) para calcular fechas tempranas, tardías, holgura y ruta crítica;
- **recursos** (cuadrillas internas y contratistas) con horas disponibles y demanda;
- **materiales** con fecha requerida, lead time, stock y fecha de disponibilidad;
- **riesgos** con probabilidad × impacto, mitigación y responsable.

El modelo contiene tres paradas cerradas (2025 y 2026) y una parada mayor planificada para enero de 2027 (`PAR-2027-01`). La ruta crítica de 2027 es:

```
A010 → A020 → A030 → A040 → A050 → A055 → A060 → A070 → A080 → A090 → A100 → Z010
```

La ventana planificada es de **224 horas** (9,3 días). Los materiales con ETA posterior a la necesidad y los riesgos de severidad alta se reportan como alertas previas al inicio.

### Lección de la parada 2026

La parada mayor 2026 cerró **11,5 % sobre presupuesto** y con una duración mayor a la planificada. La causa principal fue un hallazgo no previsto: una grieta en la carcasa del molino SAG (actividad `A065`), que agregó 24 horas de soldadura calificada y unos USD 95 mil de costo extra. El aprendizaje se incorporó al registro de riesgos y al alcance de la parada 2027.

---

## 6. Gobierno de indicadores

| KPI | Fórmula | Meta | Frecuencia |
|---|---|---|---|
| Cumplimiento del programa | órdenes ejecutadas en su semana ÷ órdenes programadas | ≥ 90 % | Semanal |
| Backlog | Σ horas-hombre restantes ÷ capacidad semanal | ≤ 4 semanas-hombre | Semanal |
| Ratio PM/CM | horas preventivas + predictivas ÷ horas correctivas | ≥ 75 % de horas planificadas | Mensual |
| MTBF | (horas teóricas − horas de parada) ÷ nº de fallas | Referencia por equipo | Mensual |
| MTTR | horas de parada ÷ nº de fallas | Referencia por equipo | Mensual |
| Disponibilidad | 1 − horas de parada ÷ horas teóricas | ≥ 95 % | Mensual |
| Repuestos críticos | reservas críticas cubiertas a tiempo ÷ reservas críticas | ≥ 95 % | Semanal |
| OPEX / CAPEX | costo real vs. presupuesto vigente | ≤ 100 % | Mensual |

Cada KPI tiene un dueño, una fuente de datos y una acción esperada. El dashboard no es un tablero pasivo: cada página responde a una pregunta de decisión.

---

## 7. Roles simulados

| Rol | Responsabilidad |
|---|---|
| Gerente de Mantenimiento | Aprueba prioridades, presupuesto y parada |
| Jefe de Planificación | Gobierno del programa semanal y del backlog |
| Planificador | Prepara órdenes, materiales y ventanas |
| Supervisor de área | Ejecuta y reporta avance |
| Confiabilidad | Analiza fallas, MTBF/MTTR y bad actors |
| Almacén / Procura | Asegura disponibilidad de repuestos críticos |
| Operaciones | Concede ventanas y equipos |
| Seguridad | Permisos, LOTO y riesgos de parada |

---

## 8. Supuestos y simplificaciones

- Los datos son **sintéticos** y fueron generados con una semilla reproducible.
- El modelo no replica la configuración real de SAP PM: usa nombres y códigos inspirados en SAP para facilitar la lectura.
- La disponibilidad se calcula sobre horas teóricas anuales; no se modela la estacionalidad de la producción ni la disponibilidad por guardia.
- El presupuesto OPEX 2026 se compara contra el presupuesto **prorrateado** a la fecha de corte.
- La parada 2027 está en estado `PLANIFICADA`; no tiene fechas reales ni costo real.
- El dashboard de Power BI consume los CSV; el modelo SQLite es la fuente reproducible para SQL y notebooks.

---

## 9. Cómo se conecta con el resto del repositorio

| Artefacto | Uso |
|---|---|
| `src/generate_data.py` | Genera los CSV sintéticos con reglas de negocio y semilla |
| `src/kpis.py` | Calcula los KPIs y escribe el snapshot JSON y el reporte Markdown |
| `src/load_sqlite.py` | Carga los CSV, crea las vistas y ejecuta los controles de calidad |
| `sql/01_schema.sql` | Modelo relacional inspirado en SAP PM |
| `sql/02_views_kpi.sql` | Vistas de cálculo de KPIs |
| `sql/03_consultas_kpi.sql` | Consultas de negocio listas para ejecutar |
| `sql/04_data_quality.sql` | 42 controles de integridad y consistencia |
| `notebooks/` | Análisis exploratorio, Pareto, MTBF/MTTR, presupuesto y parada |
| `src/build_notebooks.py` | Ejecuta y versiona los notebooks con sus salidas |
| `src/build_powerbi_model.py` | Genera agregados, medidas DAX y relaciones del tablero |
| `src/build_powerbi_report.py` | Construye las 6 páginas del tablero y las inyecta en el PBIX |
| `src/audit_pbix.py` | Audita la consistencia entre modelo, PBIX y layout |
| `powerbi/` | PBIX, layout auditable, datos agregados y medidas DAX |
| `README.md` | Presentación, hallazgos, arquitectura y guía de reproducción |
| `docs/modelo_datos.md` | Diccionario de tablas, campos y relaciones |
| `docs/kpi_resultados.md` | Resultados del snapshot y lectura ejecutiva |
