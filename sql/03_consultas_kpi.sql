-- =============================================================================
-- 03_consultas_kpi.sql — Consultas de negocio sobre el modelo (dialecto SQLite)
-- Cada bloque está precedido por la pregunta que responde y el KPI asociado.
-- Se pueden ejecutar individualmente en DBeaver / SQLiteStudio / Python.
-- =============================================================================

-- -----------------------------------------------------------------------------
-- Q1. ¿Cómo está la torre de control en una sola fila? (resumen ejecutivo)
-- -----------------------------------------------------------------------------
SELECT * FROM v_kpi_ejecutivo;

-- -----------------------------------------------------------------------------
-- Q2. Cumplimiento del programa semanal por año y centro de coste
-- KPI: cumplimiento del programa (meta 90 %)
-- -----------------------------------------------------------------------------
SELECT * FROM v_cumplimiento_resumen ORDER BY ambito, valor;

-- -----------------------------------------------------------------------------
-- Q3. Las 10 peores semanas del programa: dónde se rompe la planificación
-- -----------------------------------------------------------------------------
SELECT semana, centro_coste, ordenes_programadas, ejecutadas,
       ejecutadas_fuera_plazo, no_ejecutadas, cumplimiento
FROM v_cumplimiento_semanal
WHERE ordenes_programadas >= 5
ORDER BY cumplimiento ASC, ordenes_programadas DESC
LIMIT 10;

-- -----------------------------------------------------------------------------
-- Q4. ¿Por qué no se ejecutan las órdenes programadas? (causas de desviación)
-- -----------------------------------------------------------------------------
SELECT * FROM v_causas_desviacion ORDER BY ordenes DESC;

-- -----------------------------------------------------------------------------
-- Q5. Backlog total y por tipo de mantenimiento, en horas y semanas-hombre
-- KPI: backlog ≤ 4 semanas-hombre con capacidad de 480 h/semana
-- -----------------------------------------------------------------------------
SELECT * FROM v_backlog_tipo ORDER BY horas_restantes DESC;
SELECT * FROM v_backlog_total;

-- -----------------------------------------------------------------------------
-- Q6. Pareto de bad actors: ¿qué equipos concentran el backlog correctivo?
-- KPI: top 15 % de equipos (9 de 60) → participación del backlog correctivo
-- -----------------------------------------------------------------------------
SELECT ranking, codigo, tipo_equipo, centro_coste, criticidad,
       ordenes_correctivas_abiertas, horas_correctivo,
       ROUND(participacion * 100, 1) AS pct,
       ROUND(participacion_acumulada * 100, 1) AS pct_acumulado,
       es_top15
FROM v_pareto_bad_actors
ORDER BY ranking
LIMIT 15;

SELECT ROUND(SUM(participacion) * 100, 1) AS pct_backlog_correctivo_top15
FROM v_pareto_bad_actors
WHERE es_top15 = 1;

-- -----------------------------------------------------------------------------
-- Q7. Ratio preventivo/correctivo (horas y órdenes ejecutadas)
-- KPI: % de horas preventivas + predictivas sobre el total
-- -----------------------------------------------------------------------------
SELECT * FROM v_ratio_pm_cm;

SELECT anio_creacion,
       ROUND(SUM(CASE WHEN tipo_mantenimiento IN ('Preventivo','Predictivo') THEN horas_reales ELSE 0 END), 0) AS horas_planificadas,
       ROUND(SUM(CASE WHEN tipo_mantenimiento = 'Correctivo' THEN horas_reales ELSE 0 END), 0) AS horas_correctivas,
       ROUND(SUM(CASE WHEN tipo_mantenimiento IN ('Preventivo','Predictivo') THEN horas_reales ELSE 0 END) /
             SUM(horas_reales) * 100, 1) AS pct_planificadas
FROM v_orden
WHERE clase_coste = 'OPEX' AND estado_sistema IN ('TECO','CLSD')
GROUP BY anio_creacion;

-- -----------------------------------------------------------------------------
-- Q8. Los 12 equipos con peor disponibilidad y su MTBF / MTTR
-- KPI: disponibilidad ≥ 95 %, MTBF y MTTR
-- -----------------------------------------------------------------------------
SELECT codigo, tipo_equipo, centro_coste, criticidad, n_fallas,
       horas_parada, ROUND(disponibilidad * 100, 1) AS disponibilidad_pct,
       mtbf_h, mttr_h
FROM v_confiabilidad_equipo
ORDER BY disponibilidad ASC
LIMIT 12;

SELECT * FROM v_confiabilidad_resumen ORDER BY disponibilidad ASC;

-- -----------------------------------------------------------------------------
-- Q9. Repuestos críticos: disponibilidad antes de ejecutar (90 días)
-- KPI: ≥ 95 % de reservas críticas cubiertas a tiempo
-- -----------------------------------------------------------------------------
SELECT COUNT(*) AS reservas_criticas_90d,
       SUM(cubierta) AS cubiertas,
       ROUND(AVG(cubierta) * 100, 1) AS disponibilidad_pct,
       ROUND(AVG(porcentaje_cubierto), 1) AS cobertura_promedio_pct
FROM v_repuestos_criticos
WHERE en_ventana_90d = 1;

SELECT aufnr, matnr, maktx, cantidad, cobertura, demora_dias,
       fecha_requerida, fecha_disponibilidad, tipo_mantenimiento
FROM v_repuestos_criticos
WHERE en_ventana_90d = 1 AND cobertura <> 'Cubierta'
ORDER BY demora_dias DESC;

SELECT COUNT(DISTINCT r.aufnr) AS ordenes_backlog_bloqueadas,
       ROUND(SUM(o.horas_restantes), 1) AS horas_backlog_bloqueadas
FROM reserva r
JOIN orden o ON o.aufnr = r.aufnr
WHERE r.es_critico = 'S' AND r.cobertura <> 'Cubierta' AND o.es_backlog = 'S';

-- -----------------------------------------------------------------------------
-- Q10. Materiales bajo punto de pedido (riesgo de quiebre de stock)
-- -----------------------------------------------------------------------------
SELECT matnr, maktx, tipo_material, stock_actual, punto_pedido, stock_seguridad,
       lead_time_dias, criticidad, proveedor
FROM material
WHERE bajo_punto_pedido = 'S'
ORDER BY criticidad, lead_time_dias DESC;

-- -----------------------------------------------------------------------------
-- Q11. OPEX 2026 YTD vs. presupuesto por centro de coste (prorrateado al corte)
-- KPI: costo real vs. presupuesto
-- -----------------------------------------------------------------------------
SELECT centro_coste,
       ROUND(SUM(costo_real_usd), 0) AS real_usd,
       ROUND(SUM(presupuesto_vigente_usd), 0) AS presupuesto_usd,
       ROUND(SUM(costo_real_usd) - SUM(presupuesto_vigente_usd), 0) AS variacion_usd,
       ROUND((SUM(costo_real_usd) / NULLIF(SUM(presupuesto_vigente_usd), 0) - 1) * 100, 1) AS variacion_pct
FROM v_presupuesto_vs_real
WHERE anio = 2026 AND tipo_coste = 'OPEX'
GROUP BY centro_coste
ORDER BY variacion_pct DESC;

-- -----------------------------------------------------------------------------
-- Q12. CAPEX 2026: proyectos ejecutados vs. presupuesto
-- KPI: desvío CAPEX; el sobrecosto se concentra en la parada mayor
-- -----------------------------------------------------------------------------
SELECT o.aufnr, o.texto_breve, o.centro_coste, o.parada_id,
       ROUND(o.costo_plan, 0) AS presupuesto_usd,
       ROUND(o.costo_total, 0) AS real_usd,
       ROUND((o.costo_total / NULLIF(o.costo_plan, 0) - 1) * 100, 1) AS variacion_pct
FROM orden o
WHERE o.clase_coste = 'CAPEX'
ORDER BY variacion_pct DESC;

-- -----------------------------------------------------------------------------
-- Q13. Parada mayor 2027: ruta crítica y fechas planificadas
-- Módulo de parada: Gantt + CPM (holgura = 0)
-- -----------------------------------------------------------------------------
SELECT actividad_id, actividad, fase, duracion_h, inicio_plan, fin_plan,
       predecesoras, recurso, personal, costo_plan_usd
FROM parada_actividad
WHERE parada_id = 'PAR-2027-01' AND es_critica = 'S'
ORDER BY inicio_plan;

-- -----------------------------------------------------------------------------
-- Q14. Parada 2027: materiales en riesgo y desfase contra la necesidad
-- KPI: disponibilidad de repuestos críticos antes de ejecutar (parada)
-- -----------------------------------------------------------------------------
SELECT actividad_id, actividad, matnr, descripcion_material, disponible,
       estado_entrega, fecha_requerida, fecha_disponibilidad, desfase_dias,
       es_critica, observacion
FROM v_parada_materiales_riesgo
WHERE parada_id = 'PAR-2027-01'
ORDER BY es_critica DESC, desfase_dias DESC;

-- -----------------------------------------------------------------------------
-- Q15. Parada 2027: top riesgos por severidad (probabilidad × impacto)
-- -----------------------------------------------------------------------------
SELECT riesgo_id, actividad_id, riesgo, categoria, probabilidad, impacto,
       severidad, mitigacion, responsable, estado
FROM parada_riesgo
WHERE parada_id = 'PAR-2027-01'
ORDER BY severidad DESC, riesgo_id
LIMIT 10;

-- -----------------------------------------------------------------------------
-- Q16. Parada 2027: recursos con sobretiempo requerido
-- -----------------------------------------------------------------------------
SELECT recurso, tipo, personas, horas_disponibles, horas_demandadas,
       horas_extra_requeridas,
       ROUND(horas_demandadas / NULLIF(horas_disponibles, 0) * 100, 1) AS utilizacion_pct
FROM parada_recurso
WHERE parada_id = 'PAR-2027-01'
ORDER BY utilizacion_pct DESC;

-- -----------------------------------------------------------------------------
-- Q17. Parada 2026 ejecutada: plan vs. real y hallazgos
-- -----------------------------------------------------------------------------
SELECT * FROM v_parada_resumen ORDER BY fecha_inicio_plan;

SELECT actividad_id, actividad, duracion_h, costo_plan_usd, costo_real_usd,
       fin_plan, fin_real, es_critica
FROM parada_actividad
WHERE parada_id = 'PAR-2026-01'
ORDER BY inicio_plan;

-- -----------------------------------------------------------------------------
-- Q18. Serie semanal para tendencia (Power BI / notebook)
-- -----------------------------------------------------------------------------
SELECT anio, semana_iso,
       ROUND(SUM(ejecutadas) * 1.0 / SUM(ordenes_programadas) * 100, 1) AS cumplimiento_pct,
       SUM(ordenes_programadas) AS ordenes
FROM v_cumplimiento_semanal
GROUP BY anio, semana_iso
ORDER BY anio, semana_iso;
