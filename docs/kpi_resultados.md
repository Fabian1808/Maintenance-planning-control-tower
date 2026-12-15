# Resultados de KPIs (snapshot sintético)

Generado automáticamente por `src/kpis.py` a partir de los CSV de `data/`. Fecha de corte: **2026-12-13**.
Todos los datos son sintéticos (ver README).

## Resumen ejecutivo

| KPI | Resultado | Meta | Lectura |
|---|---:|---:|---|
| Cumplimiento del programa semanal (2026) | 80.2 % | 90.0 % | 210 órdenes no ejecutadas en su semana |
| Backlog total | 4.47 semanas-hombre (2146 h) | ≤ 4 | Capacidad neta: 480 h/semana |
| Backlog correctivo | 3.20 semanas-hombre | — | 71.6 % del backlog total |
| Concentración del backlog correctivo | Top 9 equipos (9/60 = 15 %) → 75.2 % | — | Pareto de bad actors |
| Horas preventivas + predictivas | 42.6 % | 75.0 % | Ratio horas PM+PdM / CM = 0.74 |
| Disponibilidad ponderada de flota | 98.9 % | 95.0 % | 3 equipos bajo la meta |
| MTBF / MTTR globales | 1022 h / 11.3 h | — | 794 fallas, 9000 h de parada |
| Repuestos críticos disponibles antes de ejecutar (90 días) | 88.6 % | 95.0 % | 2 órdenes del backlog bloqueadas (10 h) |
| OPEX 2026 YTD vs. presupuesto prorrateado | 2.7 % | — | Real USD 5,494,000 vs. ppto. USD 5,351,365 |
| CAPEX 2026 YTD vs. presupuesto | 9.1 % | — | Real USD 1,872,528 vs. ppto. USD 1,716,345 |
| OPEX 2025 vs. presupuesto | -1.0 % | — | Cierre completo |
| CAPEX 2025 vs. presupuesto | 0.7 % | — | Cierre completo |

## 1. Cumplimiento del programa semanal

- Órdenes programadas: **3622**; ejecutadas en su semana: **3028**; ejecutadas fuera de plazo: **384**; no ejecutadas: **210**.
- Cumplimiento global: **83.6 %**; 2025: 87.0 %; 2026: 80.2 %.
- Por tipo de orden: Predictivo: 86.9 %; Preventivo: 82.8 %.

### Causas de desviación

| Causa | Órdenes |
|---|---:|
| Falta de recurso / ventana operativa | 172 |
| Prioridad a correctivo emergente | 139 |
| Falta de repuesto crítico | 100 |
| Equipo no disponible por operación | 81 |
| Reprogramación por producción | 64 |
| Otros | 38 |

## 2. Backlog y Pareto de bad actors

- Backlog total: **2146 h** = **4.47 semanas-hombre** (291 órdenes abiertas; capacidad 480 h/semana).
- Por tipo (horas restantes): Correctivo: 1536 h; Predictivo: 71 h; Preventivo: 538 h.
- El backlog correctivo (1536 h) representa **71.6 %** del total.
- **Top 9 equipos (15 % de 60) = 75.2 % del backlog correctivo.**

| # | Equipo | Tipo | Horas backlog correctivo | % del total | % acumulado |
|---:|---|---|---:|---:|---:|
| 1 | MI-SA-01 | Molino SAG | 281 | 18.3 % | 18.3 % |
| 2 | MI-BO-02 | Molino de bolas | 232 | 15.1 % | 33.4 % |
| 3 | CH-SE-01 | Chancadora | 165 | 10.7 % | 44.1 % |
| 4 | JU-01 | Jumbo | 161 | 10.5 % | 54.6 % |
| 5 | BA-PU-05 | Bomba de pulpa | 99 | 6.5 % | 61.1 % |
| 6 | BA-PU-09 | Bomba de pulpa | 68 | 4.5 % | 65.5 % |
| 7 | SC-02 | Scoop | 59 | 3.8 % | 69.4 % |
| 8 | SC-04 | Scoop | 50 | 3.3 % | 72.7 % |
| 9 | MI-BO-01 | Molino de bolas | 38 | 2.5 % | 75.2 % |
| 10 | CH-TE-01 | Chancadora | 37 | 2.4 % | 77.6 % |
| 11 | SC-01 | Scoop | 36 | 2.4 % | 80.0 % |
| 12 | JU-02 | Jumbo | 34 | 2.2 % | 82.2 % |

## 3. Ratio preventivo / correctivo

- Horas ejecutadas (órdenes OPEX cerradas): Preventivo 10,401 h; Predictivo 2,115 h; Correctivo 16,880 h.
- Participación de horas preventivas + predictivas: **42.6 %** (meta 75.0 %); ratio PM+PdM/CM = **0.74**.
- Por cantidad de órdenes, las preventivas + predictivas son **82.7 %** del total: el correctivo pesa mucho más en horas que en número de órdenes.

## 4. MTBF, MTTR y disponibilidad

- Disponibilidad ponderada de la flota: **98.9 %** (meta 95.0 %); promedio simple: 98.8 %.
- MTBF global: **1022 h**; MTTR global: **11.3 h**; 794 fallas con 9,000 h de parada no programada.
- **3 equipos** están bajo la meta de 95.0 %.

| Equipo | Tipo | Disponibilidad | MTBF (h) | MTTR (h) | Fallas | Parada (h) |
|---|---|---:|---:|---:|---:|---:|
| JU-01 | Jumbo | 91.3 % | 244 | 23.3 | 35 | 817 |
| MI-SA-01 | Molino SAG | 91.3 % | 509 | 48.4 | 28 | 1356 |
| MI-BO-02 | Molino de bolas | 93.6 % | 451 | 30.7 | 32 | 982 |
| SC-02 | Scoop | 95.6 % | 262 | 12.0 | 37 | 445 |
| SC-04 | Scoop | 96.8 % | 350 | 11.5 | 27 | 311 |
| SC-03 | Scoop | 97.0 % | 478 | 14.7 | 21 | 308 |
| MI-BO-01 | Molino de bolas | 97.3 % | 750 | 20.8 | 20 | 416 |
| BA-PU-05 | Bomba de pulpa | 97.6 % | 344 | 8.5 | 42 | 357 |
| JU-03 | Jumbo | 97.7 % | 515 | 12.4 | 17 | 211 |
| CH-SE-01 | Chancadora | 98.1 % | 689 | 13.1 | 20 | 263 |

## 5. Disponibilidad de repuestos críticos antes de ejecutar

- Últimos 90 días: **31 de 35 reservas críticas cubiertas a tiempo = 88.6 %** (meta 95.0 %).
- Histórico completo: 91.7 % de 278 reservas críticas.
- Órdenes del backlog bloqueadas por repuesto crítico: **2** (10 h restantes).
- Demora promedio de las reservas no cubiertas: 20 días.
- Materiales bajo punto de pedido: Sello mecánico bomba de pulpa 6/4 (stock 3 / punto 8); Rodamiento de rodillos molino SAG (stock 1 / punto 2); Cóncavas chancadora primaria (stock 2 / punto 3); Manto y bowl liner chancadora secundaria (stock 1 / punto 2); Kit de sellos hidráulicos scoop (stock 2 / punto 3); Variador de frecuencia 250 kW (stock 0 / punto 1); Trommel SAG unidad (stock 0 / punto 1); Kit de frenos y neumáticos scoop (stock 1 / punto 2).

## 6. Costo real vs. presupuesto OPEX / CAPEX

| Periodo | Tipo | Real (USD) | Presupuesto (USD) | Variación |
|---|---|---:|---:|---:|
| 2026 YTD (a la fecha de corte) | OPEX | 5,494,000 | 5,351,365 | 2.7 % |
| 2026 YTD (a la fecha de corte) | CAPEX | 1,872,528 | 1,716,345 | 9.1 % |
| 2025 cierre | OPEX | 5,632,421 | 5,691,157 | -1.0 % |
| 2025 cierre | CAPEX | 700,000 | 695,000 | 0.7 % |

Nota metodológica: el presupuesto OPEX 2026 se prorratea a la fecha de corte (meses completos enero–noviembre y 13/31 de diciembre). El presupuesto CAPEX se reconoce en el mes planificado de ejecución del proyecto.

## 7. Parada de planta

### Parada mayor planificada PAR-2027-01

- Ventana: 2027-01-18 06:00 → 2027-01-27 14:00 (224 h).
- Actividades: 44; críticas: 12.
- Ruta crítica: A010 → A020 → A030 → A040 → A050 → A055 → A060 → A070 → A080 → A090 → A100 → Z010.
- Presupuesto: USD 1,070,815; costo planificado de actividades: USD 973,468.
- Materiales: 18 líneas, 7 con disponibilidad parcial/no disponible.
- Riesgos: 12 registrados, 4 con severidad ≥ 15 (máx. 20).

Materiales en riesgo:

| Actividad | Material | Disponibilidad | Entrega | Requerido | Disponible desde |
|---|---|---|---|---|---|
| A055 | Trommel SAG unidad | Parcial | En tránsito | 2027-01-19 | 2027-01-22 |
| A070 | Juego de revestimientos molino SAG | Parcial | En tránsito | 2027-01-21 | 2027-01-24 |
| C020 | Sello mecánico bomba de pulpa 6/4 | No | Pedido retrasado | 2027-01-16 | 2027-01-28 |
| D020 | Cóncavas chancadora primaria | No | Pedido retrasado | 2027-01-16 | 2027-01-28 |
| E020 | Rotor y estator celda de flotación | Parcial | Por recibir | 2027-01-16 | 2027-01-18 |
| E030 | Rotor y estator celda de flotación | Parcial | Por recibir | 2027-01-16 | 2027-01-18 |
| E050 | Revestimiento cerámico celda flotación | Parcial | Por recibir | 2027-01-18 | 2027-01-20 |

### Parada mayor ejecutada PAR-2026-01

- Plan: 224 h; real: 260 h (2026-05-15 02:00 vs. plan 2026-05-13 14:00).
- Presupuesto USD 1,051,345 vs. costo real USD 1,173,528 (**11.6 %**).
- Hallazgo no previsto: Reparación de grieta en carcasa SAG (hallazgo) (24 h, USD 110,101), incorporado a la ruta crítica real.
