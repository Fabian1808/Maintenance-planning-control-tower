# Modelo de datos

Diccionario del modelo sintético de **Maintenance Planning Control Tower**. La fuente es `src/generate_data.py`; los CSV de `data/` se cargan en SQLite con `src/load_sqlite.py` y el esquema formal está en `sql/01_schema.sql`.

> Todos los datos son sintéticos. Los nombres y códigos imitan SAP PM para facilitar la lectura, pero no replican una configuración real.

## Convenciones

| Convención | Significado |
|---|---|
| `*_id` | Identificador de negocio (aviso, orden, parada, actividad, riesgo). |
| `*_h` | Horas (planificadas, reales, de parada, de holgura). |
| `*_usd` | Monto en dólares estadounidenses. |
| Fechas | `YYYY-MM-DD`; fechas-hora `YYYY-MM-DD HH:MM`. |
| `S` / `N` | Indicador booleano legible (sí/no) en los CSV. |
| Códigos SAP | `qmnum`, `aufnr`, `matnr`, `equnr`, `tplnr`, `auart`, `warpl`, etc. |

## 1. Datos maestros

### `ubicacion_tecnica`

Jerarquía física/funcional de la planta.

| Campo | Descripción |
|---|---|
| `tplnr` | Clave de ubicación técnica. |
| `pltxt` | Descripción de la ubicación. |
| `nivel` | Nivel jerárquico (planta, área, línea, equipo). |
| `tplnr_superior` | Ubicación padre. |
| `proceso` | Proceso al que pertenece (chancado, molienda, flotación...). |
| `centro_coste` | Centro de coste asociado. |
| `responsable` | Responsable de la ubicación. |

### `equipo`

Activos mantenibles y su criticidad.

| Campo | Descripción |
|---|---|
| `equnr` | Clave del equipo. |
| `codigo` | Código operativo legible (ej. `MI-SA-01`). |
| `denominacion` | Nombre del equipo. |
| `tipo_equipo` | Molino SAG, molino de bolas, chancadora, bomba, scoop, jumbo, etc. |
| `eqart` | Clase de objeto técnico. |
| `ubicacion_tecnica` | Ubicación donde opera. |
| `centro_coste` | Centro de coste al que se imputa. |
| `criticidad` | A/B/C; A es el más crítico. |
| `fabricante`, `modelo` | Datos de fabricación. |
| `fecha_puesta_marcha` | Fecha de puesta en marcha. |
| `potencia_kw` | Potencia instalada. |
| `horas_operacion_anual` | Horas teóricas de operación al año (base de disponibilidad). |
| `estado` | Activo / Inactivo. |

### `plan_mantenimiento`

Planes preventivos/predictivos por equipo.

| Campo | Descripción |
|---|---|
| `warpl` | Clave del plan. |
| `equnr` | Equipo asociado. |
| `pmtxt` | Descripción del plan. |
| `estrategia` | Estrategia de mantenimiento. |
| `tipo_orden` | Clase de orden que genera (`PM01`, `PM03`...). |
| `intervalo_dias` | Frecuencia del plan. |
| `horas_estandar` | Horas estándar por ejecución. |
| `duracion_h` | Duración estimada. |
| `ultima_ejecucion`, `proxima_ejecucion` | Fechas de control. |
| `material_clave` | Material principal del plan. |
| `activo` | Vigencia del plan. |

### `material`

Repuestos y consumibles.

| Campo | Descripción |
|---|---|
| `matnr` | Clave del material. |
| `maktx` | Descripción. |
| `tipo_material` | Consumible, repuesto o repuesto crítico. |
| `meins` | Unidad de medida. |
| `precio_unitario` | Precio unitario. |
| `stock_actual` | Stock disponible. |
| `stock_seguridad` | Colchón mínimo. |
| `punto_pedido` | Nivel que dispara reposición. |
| `lead_time_dias` | Plazo de entrega. |
| `criticidad` | Criticidad del material. |
| `almacen`, `proveedor` | Almacén y proveedor. |
| `bajo_punto_pedido` | `S` si `stock_actual < punto_pedido`. |

## 2. Transacciones

### `aviso`

Notificación de anomalía o solicitud de trabajo.

| Campo | Descripción |
|---|---|
| `qmnum` | Clave del aviso. |
| `qmart` | Tipo: M1 falla, M2 degradación, M3 mantenimiento. |
| `equnr` | Equipo afectado. |
| `ubicacion_tecnica` | Ubicación del aviso. |
| `fecha_aviso` | Fecha de registro. |
| `prioridad` | Prioridad del aviso. |
| `texto_breve` | Resumen. |
| `modo_falla` | Modo de falla (para análisis de confiabilidad). |
| `descripcion_falla` | Detalle. |
| `tiempo_parada_h` | Horas de parada asociadas. |
| `sistema_estado` | Estado del aviso. |
| `reportado_por` | Rol que reporta. |
| `orden_generada` | Orden creada a partir del aviso. |

### `orden`

Documento que autoriza y ejecuta el trabajo.

| Campo | Descripción |
|---|---|
| `aufnr` | Clave de la orden. |
| `auart` | Clase: `PM01` preventiva, `PM02` correctiva, `PM03` predictiva, `PM04` parada mayor, `PM05` mejora. |
| `tipo_mantenimiento` | Preventivo, Predictivo, Correctivo. |
| `equnr`, `ubicacion_tecnica` | Equipo y ubicación. |
| `centro_coste` | Centro de coste. |
| `qmnum` | Aviso de origen. |
| `aufnr_origen` | Orden de origen, si aplica. |
| `texto_breve` | Descripción del trabajo. |
| `prioridad` | Prioridad de ejecución. |
| `estado_sistema` | `CRTD`, `REL`, `PCNF`, `CNF`, `TECO`, `CLSD`. |
| `clase_coste` | `OPEX` o `CAPEX`. |
| `fecha_creacion`, `fecha_inicio_plan`, `fecha_fin_plan` | Fechas de planificación. |
| `fecha_inicio_real`, `fecha_fin_real` | Fechas reales. |
| `horas_plan`, `horas_reales` | Horas-hombre planificadas y reales. |
| `duracion_parada_h` | Horas de parada de producción. |
| `costo_mano_obra`, `costo_materiales`, `costo_servicios` | Componentes del costo. |
| `costo_total`, `costo_plan`, `moneda` | Costo real, costo planificado y moneda. |
| `responsable` | Responsable de la orden. |
| `semana_programa`, `semana_ejecucion` | Semanas ISO de programa y ejecución. |
| `programada` | `S` si está en el programa semanal. |
| `es_backlog` | `S` si la orden abierta forma parte del backlog. |
| `horas_restantes` | Horas-hombre que faltan para cerrar. |
| `parada_id` | Parada mayor asociada, si aplica. |

### `operaciones`

Pasos de la hoja de ruta de una orden.

| Campo | Descripción |
|---|---|
| `aufnr` | Orden. |
| `aufpl`, `aplzl`, `vornr` | Plan, secuencia y número de operación. |
| `ltxa1` | Descripción de la operación. |
| `steus` | Clase de operación. |
| `arbeit_h`, `arbeit_ist_h` | Horas planificadas y reales. |
| `werks`, `kostl` | Planta y centro de coste. |
| `precio_hora` | Tarifa horaria. |

### `reserva`

Compromiso de material para una orden.

| Campo | Descripción |
|---|---|
| `rsnum`, `rspos` | Número y posición de reserva. |
| `aufnr` | Orden. |
| `matnr` | Material. |
| `werks`, `lgort` | Planta y almacén. |
| `cantidad`, `meins` | Cantidad y unidad. |
| `fecha_requerida` | Fecha en que se necesita. |
| `fecha_disponibilidad` | Fecha estimada de disponibilidad. |
| `cobertura` | `Cubierta`, `Parcial` o `Sin stock`. |
| `porcentaje_cubierto` | Porcentaje de la cantidad cubierta. |
| `costo_unitario`, `costo_total` | Valorización. |
| `es_critico` | `S` si el material es crítico. |
| `bloquea_ejecucion` | `S` si el faltante bloquea la orden. |
| `estado_reserva` | Entregada, Parcial o Pendiente. |
| `demora_dias` | Días de diferencia entre disponibilidad y necesidad. |

### `programa_semanal`

Compromiso semanal de ejecución.

| Campo | Descripción |
|---|---|
| `semana` | Semana ISO (ej. `2026-W50`). |
| `fecha_inicio_semana` | Lunes de la semana. |
| `anio`, `semana_iso` | Año y número de semana. |
| `aufnr`, `equnr`, `centro_coste` | Orden, equipo y centro. |
| `tipo_mantenimiento`, `prioridad` | Tipo y prioridad. |
| `dia_programado`, `fecha_programada` | Día y fecha comprometidos. |
| `horas_plan` | Horas comprometidas. |
| `estado_programa` | Ejecutada, Ejecutada fuera de plazo o No ejecutada. |
| `fecha_ejecucion` | Fecha real de ejecución. |
| `causa_desviacion` | Causa cuando no se ejecuta en su semana. |
| `responsable` | Responsable de la ejecución. |

## 3. Planificación y control

### `presupuesto`

Presupuesto mensual por centro y tipo de coste.

| Campo | Descripción |
|---|---|
| `anio`, `mes` | Periodo. |
| `centro_coste` | Centro de coste. |
| `tipo_coste` | `OPEX` o `CAPEX`. |
| `concepto` | Concepto presupuestario. |
| `monto_presupuestado_usd` | Monto presupuestado. |

### `calendario`

Dimensión de fechas para análisis temporal.

| Campo | Descripción |
|---|---|
| `fecha` | Fecha. |
| `anio`, `mes`, `nombre_mes`, `anio_mes`, `trimestre` | Atributos de periodo. |
| `semana_iso`, `anio_semana` | Semana ISO. |
| `dia_semana`, `nombre_dia` | Día de la semana. |
| `es_fin_semana`, `es_dia_corte` | Indicadores. |

### `parametros`

Parámetros de gobierno del modelo.

| Campo | Descripción |
|---|---|
| `parametro` | Nombre del parámetro. |
| `valor` | Valor. |
| `unidad` | Unidad. |
| `descripcion` | Descripción. |

Parámetros clave: capacidad semanal (480 h), metas de cumplimiento, backlog, disponibilidad y repuestos críticos.

## 4. Parada de planta

### `parada_planta`

Cabecera de la parada mayor.

| Campo | Descripción |
|---|---|
| `parada_id` | Clave de la parada. |
| `nombre`, `tipo`, `estado` | Identificación y estado. |
| `fecha_inicio_plan`, `fecha_fin_plan` | Ventana planificada. |
| `fecha_inicio_real`, `fecha_fin_real` | Ventana real. |
| `presupuesto_usd`, `costo_real_usd` | Presupuesto y costo real. |
| `responsable`, `alcance` | Responsable y alcance. |

### `parada_actividad`

Actividades del DAG y resultados del CPM.

| Campo | Descripción |
|---|---|
| `parada_id`, `actividad_id` | Parada y actividad. |
| `actividad`, `fase`, `area`, `especialidad` | Descripción y clasificación. |
| `duracion_h` | Duración. |
| `predecesoras` | Predecesoras de fin a inicio. |
| `recurso`, `personal` | Recurso y dotación. |
| `costo_plan_usd`, `costo_real_usd` | Costos. |
| `riesgo`, `descripcion_riesgo` | Riesgo asociado. |
| `avance_pct` | Avance real. |
| `es_critica` | `S` si está en la ruta crítica. |
| `holgura_h` | Holgura total. |
| `inicio_plan`, `fin_plan`, `inicio_real`, `fin_real` | Fechas. |

### `parada_material`

Materiales requeridos por actividad.

| Campo | Descripción |
|---|---|
| `parada_id`, `actividad_id` | Parada y actividad. |
| `matnr`, `descripcion_material` | Material. |
| `cantidad`, `meins` | Cantidad y unidad. |
| `stock_actual` | Stock disponible. |
| `disponible` | `Sí`, `Parcial` o `No`. |
| `fecha_requerida`, `fecha_disponibilidad` | Necesidad vs. disponibilidad. |
| `lead_time_dias`, `proveedor`, `estado_entrega` | Procura. |
| `observacion` | Comentario. |
| `precio_unitario_usd`, `costo_total_usd` | Valorización. |

### `parada_recurso`

Capacidad y demanda de recursos.

| Campo | Descripción |
|---|---|
| `parada_id` | Parada. |
| `recurso`, `especialidad`, `tipo` | Identificación. |
| `personas` | Dotación. |
| `costo_hora_usd` | Tarifa. |
| `horas_disponibles_turno`, `dias_disponibles` | Disponibilidad. |
| `horas_disponibles`, `horas_demandadas` | Capacidad y demanda. |
| `horas_extra_requeridas` | Brecha de capacidad. |
| `costo_total_usd` | Costo del recurso. |

### `parada_riesgo`

Registro de riesgos de la parada.

| Campo | Descripción |
|---|---|
| `riesgo_id`, `parada_id`, `actividad_id` | Identificación. |
| `riesgo`, `categoria` | Descripción y categoría. |
| `probabilidad`, `impacto` | Escalas 1–5. |
| `severidad` | `probabilidad × impacto`. |
| `mitigacion`, `responsable`, `estado` | Gestión del riesgo. |

## 5. Relaciones principales

```text
ubicacion_tecnica 1 ── N equipo
equipo            1 ── N aviso
equipo            1 ── N orden
equipo            1 ── N plan_mantenimiento
aviso             1 ── 0..1 orden        (orden.qmnum)
orden             1 ── N operaciones     (operaciones.aufnr)
orden             1 ── N reserva         (reserva.aufnr)
material          1 ── N reserva         (reserva.matnr)
orden             1 ── N programa_semanal
parada_planta     1 ── N parada_actividad / parada_material / parada_recurso / parada_riesgo
parada_actividad  1 ── N parada_material / parada_riesgo
```

## 6. Vistas de KPI

Las vistas de `sql/02_views_kpi.sql` encapsulan los cálculos:

| Vista | Contenido |
|---|---|
| `v_parametros` | Parámetros con su unidad. |
| `v_orden` | Órdenes enriquecidas con centro, equipo y tipo. |
| `v_cumplimiento_semanal` | Cumplimiento por semana. |
| `v_cumplimiento_resumen` | Cumplimiento global y por año. |
| `v_causas_desviacion` | Causas de no ejecución. |
| `v_backlog_tipo` | Backlog por tipo de mantenimiento. |
| `v_backlog_total` | Backlog total en horas y semanas-hombre. |
| `v_pareto_bad_actors` | Pareto de equipos por backlog correctivo. |
| `v_ratio_pm_cm` | Horas preventivas/predictivas vs. correctivas. |
| `v_confiabilidad_equipo` | MTBF, MTTR y disponibilidad por equipo. |
| `v_confiabilidad_resumen` | Agregados de confiabilidad. |
| `v_repuestos_criticos` | Cobertura de reservas críticas. |
| `v_presupuesto_mensual` | Presupuesto por mes y centro. |
| `v_presupuesto_vs_real` | Real vs. presupuesto vigente. |
| `v_parada_ruta_critica` | Ruta crítica de la parada. |
| `v_parada_materiales_riesgo` | Materiales con disponibilidad posterior a la necesidad. |
| `v_parada_resumen` | Resumen de la parada. |
| `v_kpi_ejecutivo` | Snapshot ejecutivo de KPIs. |

## 7. Tablas agregadas del tablero

`src/build_powerbi_model.py` deriva 29 tablas para Power BI (`powerbi/modelo_dax.json` y `powerbi/datos_dashboard/*.csv`). Las principales:

- `kpi`, `kpi_texto`: tarjetas y semáforo ejecutivo.
- `cumplimiento_semanal`, `cumplimiento_centro`, `cumplimiento_centro_2026`, `causas_desviacion`.
- `backlog_tipo`, `backlog_centro`, `bad_actors`, `bad_actors_top9`.
- `confiabilidad_equipo`, `confiabilidad_tipo`, `confiabilidad_peores`.
- `presupuesto_mensual`, `presupuesto_centro`, `opex_mensual_2026`, `opex_centro_2026`, `capex_proyectos`.
- `repuestos_mensual`, `repuestos_90d`.
- `parada_planta`, `parada_2027_actividades`, `parada_2027_materiales`, `parada_2027_materiales_riesgo`, `parada_2027_riesgos`, `parada_2027_recursos`, `gantt_2027`, `gantt_2027_critico`.

Cada tabla se puede auditar en CSV; el layout del informe se documenta en [`powerbi/README.md`](../powerbi/README.md).
