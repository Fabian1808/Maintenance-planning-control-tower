# Glosario

Términos de mantenimiento, planificación y SAP PM utilizados en el proyecto.  
Los datos del repositorio son **sintéticos**; el glosario describe el modelo, no una implementación real de SAP.

## Datos maestros

| Término | Código / campo | Definición |
|---|---|---|
| Ubicación técnica | `tplnr` / `ubicacion_tecnica` | Posición física o funcional dentro de la planta (planta, área, equipo). |
| Equipo | `equnr` / `equipo` | Objeto técnico que se mantiene. En el proyecto se identifica además con un código operativo (`codigo`, ej. `MI-SA-01`). |
| Clase de objeto técnico | `eqart` | Tipo de objeto (molino, bomba, chancadora, etc.). |
| Criticidad | `criticidad` | Clasificación A/B/C según impacto en seguridad, producción y costo. A es el más crítico. |
| Plan de mantenimiento | `warpl` | Hoja de ruta con estrategia, intervalo, horas estándar y material clave. |
| Material | `matnr` | Repuesto, consumible o servicio con precio, stock, punto de pedido y lead time. |
| Punto de pedido | `punto_pedido` | Nivel de stock que dispara reposición. Si `stock_actual < punto_pedido`, el material está bajo punto de pedido. |
| Stock de seguridad | `stock_seguridad` | Colchón mínimo para absorber variabilidad. |

## Transacciones

| Término | Código / campo | Definición |
|---|---|---|
| Aviso / notificación | `qmnum` | Registro de una anomalía o solicitud de trabajo. Tipos M1 (falla), M2 (degradación), M3 (mantenimiento). |
| Orden de mantenimiento | `aufnr` | Documento que autoriza y ejecuta el trabajo. Contiene operaciones, materiales y costos. |
| Clase de orden | `auart` | PM01 preventiva, PM02 correctiva, PM03 predictiva, PM04 parada mayor, PM05 mejora. |
| Operación | `aufpl`, `aplzl`, `vornr` | Paso de la hoja de ruta con horas planificadas (`arbeit_h`) y reales (`arbeit_ist_h`). |
| Reserva | `rsnum`, `rspos` | Compromiso de material para una orden, con fecha requerida y fecha de disponibilidad. |
| Estado de orden | `estado_sistema` | `CRTD` creada, `REL` liberada, `PCNF` parcialmente confirmada, `CNF` confirmada, `TECO` cerrada técnicamente, `CLSD` cerrada. |
| Clase de coste | `clase_coste` | `OPEX` (operación) o `CAPEX` (inversión/mejora/parada mayor). |
| Centro de coste | `centro_coste` | Unidad organizativa a la que se imputan los costos (Chancado, Molienda, Flotación, etc.). |

## Planificación y control

| Término | Definición |
|---|---|
| Programa semanal | Compromiso de órdenes a ejecutar en una semana ISO, con día programado y responsable. |
| Cumplimiento del programa | Órdenes ejecutadas **en su semana** ÷ órdenes programadas. Las ejecutadas fuera de plazo no cuentan como cumplidas. |
| Backlog | Órdenes abiertas valorizadas en horas-hombre restantes. |
| Semanas-hombre | Horas de backlog ÷ capacidad neta semanal. Expresa el backlog en unidades de tiempo de trabajo del equipo. |
| Capacidad semanal | Horas-hombre netas disponibles para órdenes de mantenimiento (480 h en el modelo). |
| Bad actor | Equipo que concentra una proporción desproporcionada de fallas, parada o backlog. En el proyecto, el 15 % de los equipos (9 de 60) concentra ~75 % del backlog correctivo. |
| Pareto | Análisis de concentración: ordenar de mayor a menor y calcular la participación acumulada. |
| PM / CM | Preventivo (PM) vs. correctivo (CM). El ratio se calcula en horas ejecutadas. |
| MTBF | Mean Time Between Failures: tiempo medio entre fallas. |
| MTTR | Mean Time To Repair: tiempo medio de reparación. |
| Disponibilidad | Proporción del tiempo teórico en que el equipo está operativo: 1 − parada ÷ horas teóricas. |
| Repuesto crítico | Material con criticidad A cuyo faltante bloquea la ejecución de una orden. |
| Cobertura de reserva | `Cubierta` (disponible a tiempo), `Parcial` (cantidad insuficiente) o `Sin stock`. |

## Parada de planta

| Término | Definición |
|---|---|
| Parada mayor | Detención planificada de la planta para intervenciones que requieren ventana prolongada. |
| Parada menor | Detención acotada a un área o sistema. |
| CPM | Critical Path Method: cálculo de fechas tempranas/tardías, holgura y ruta crítica de un DAG de actividades. |
| Ruta crítica | Secuencia de actividades con holgura cero; cualquier atraso mueve el fin de la parada. |
| Holgura | Tiempo que una actividad puede retrasarse sin afectar el fin del proyecto. |
| Gantt | Representación temporal de actividades y dependencias. |
| Severidad de riesgo | Probabilidad (1–5) × impacto (1–5). En el registro de parada se consideran altos los valores ≥ 15. |
| Material en riesgo | Material cuya fecha de disponibilidad es posterior a la fecha requerida por la actividad. |

## Presupuesto

| Término | Definición |
|---|---|
| OPEX | Gastos operativos de mantenimiento (mano de obra, materiales, servicios). |
| CAPEX | Inversiones de capital: paradas mayores, mejoras, reemplazos estratégicos. |
| Presupuesto vigente | Presupuesto prorrateado a la fecha de corte. Para 2026: 11 meses completos + 13/31 de diciembre. |
| Variación | (real − presupuesto) ÷ presupuesto. Positiva = sobreejecución. |
| Forecast | Proyección de cierre basada en el avance y los compromisos. |

## Siglas

| Sigla | Significado |
|---|---|
| SAP PM | Plant Maintenance (módulo de mantenimiento de SAP). |
| WO | Work Order (orden de trabajo). |
| LOTO | Lock Out / Tag Out (bloqueo y etiquetado de energía). |
| SAG | Semi-Autogenous Grinding (molienda semi-autógena). |
| KPI | Key Performance Indicator. |
| YTD | Year To Date. |
| ETA | Estimated Time of Arrival (fecha estimada de disponibilidad de material). |
| DAG | Directed Acyclic Graph (grafo dirigido sin ciclos). |
