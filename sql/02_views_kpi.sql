-- =============================================================================
-- 02_views_kpi.sql — Vistas de cálculo de KPIs (dialecto SQLite)
-- Todas las vistas son deterministas y se recalculan sobre el snapshot cargado.
-- La fecha de corte se lee de la tabla `parametros` (parametro = 'fecha_corte').
-- =============================================================================

DROP VIEW IF EXISTS v_parametros;
CREATE VIEW v_parametros AS
SELECT
    MAX(CASE WHEN parametro = 'fecha_corte' THEN valor END) AS fecha_corte,
    CAST(MAX(CASE WHEN parametro = 'capacidad_semanal_h' THEN valor END) AS REAL) AS capacidad_semanal_h,
    CAST(MAX(CASE WHEN parametro = 'meta_cumplimiento_programa' THEN valor END) AS REAL) AS meta_cumplimiento,
    CAST(MAX(CASE WHEN parametro = 'meta_disponibilidad' THEN valor END) AS REAL) AS meta_disponibilidad,
    CAST(MAX(CASE WHEN parametro = 'meta_backlog_semanas' THEN valor END) AS REAL) AS meta_backlog_semanas,
    CAST(MAX(CASE WHEN parametro = 'meta_repuestos_criticos' THEN valor END) AS REAL) AS meta_repuestos_criticos,
    CAST(MAX(CASE WHEN parametro = 'meta_ratio_preventivo' THEN valor END) AS REAL) AS meta_ratio_preventivo
FROM parametros;

-- ----------------------------------------------------------------------------
-- Órdenes enriquecidas
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS v_orden;
CREATE VIEW v_orden AS
SELECT
    o.*,
    CAST(strftime('%Y', o.fecha_creacion) AS INTEGER) AS anio_creacion,
    CAST(strftime('%m', o.fecha_creacion) AS INTEGER) AS mes_creacion,
    CAST(strftime('%Y', o.fecha_inicio_plan) AS INTEGER) AS anio_plan,
    e.codigo AS codigo_equipo,
    e.tipo_equipo,
    e.criticidad,
    CASE WHEN o.estado_sistema IN ('TECO', 'CLSD') THEN 1 ELSE 0 END AS es_ejecutada,
    CASE WHEN o.tipo_mantenimiento IN ('Preventivo', 'Predictivo') THEN 1 ELSE 0 END AS es_planificada,
    CASE WHEN o.duracion_parada_h > 0 THEN 1 ELSE 0 END AS tuvo_parada
FROM orden o
JOIN equipo e ON e.equnr = o.equnr;

-- ----------------------------------------------------------------------------
-- 1. Cumplimiento del programa semanal
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS v_cumplimiento_semanal;
CREATE VIEW v_cumplimiento_semanal AS
SELECT
    semana,
    anio,
    semana_iso,
    fecha_inicio_semana,
    centro_coste,
    COUNT(*) AS ordenes_programadas,
    SUM(CASE WHEN estado_programa = 'Ejecutada' THEN 1 ELSE 0 END) AS ejecutadas,
    SUM(CASE WHEN estado_programa = 'Ejecutada fuera de plazo' THEN 1 ELSE 0 END) AS ejecutadas_fuera_plazo,
    SUM(CASE WHEN estado_programa = 'No ejecutada' THEN 1 ELSE 0 END) AS no_ejecutadas,
    ROUND(1.0 * SUM(CASE WHEN estado_programa = 'Ejecutada' THEN 1 ELSE 0 END) / COUNT(*), 4) AS cumplimiento,
    SUM(horas_plan) AS horas_programadas,
    ROUND(SUM(CASE WHEN estado_programa = 'Ejecutada' THEN horas_plan ELSE 0 END), 1) AS horas_cumplidas
FROM programa_semanal
GROUP BY semana, anio, semana_iso, fecha_inicio_semana, centro_coste;

DROP VIEW IF EXISTS v_cumplimiento_resumen;
CREATE VIEW v_cumplimiento_resumen AS
SELECT
    'Global' AS ambito, 'Todos' AS valor,
    COUNT(*) AS programadas,
    SUM(CASE WHEN estado_programa = 'Ejecutada' THEN 1 ELSE 0 END) AS ejecutadas,
    ROUND(1.0 * SUM(CASE WHEN estado_programa = 'Ejecutada' THEN 1 ELSE 0 END) / COUNT(*), 4) AS cumplimiento
FROM programa_semanal
UNION ALL
SELECT 'Anio', CAST(anio AS TEXT), COUNT(*),
       SUM(CASE WHEN estado_programa = 'Ejecutada' THEN 1 ELSE 0 END),
       ROUND(1.0 * SUM(CASE WHEN estado_programa = 'Ejecutada' THEN 1 ELSE 0 END) / COUNT(*), 4)
FROM programa_semanal GROUP BY anio
UNION ALL
SELECT 'Centro', centro_coste, COUNT(*),
       SUM(CASE WHEN estado_programa = 'Ejecutada' THEN 1 ELSE 0 END),
       ROUND(1.0 * SUM(CASE WHEN estado_programa = 'Ejecutada' THEN 1 ELSE 0 END) / COUNT(*), 4)
FROM programa_semanal GROUP BY centro_coste;

DROP VIEW IF EXISTS v_causas_desviacion;
CREATE VIEW v_causas_desviacion AS
SELECT
    COALESCE(causa_desviacion, 'Sin causa registrada') AS causa_desviacion,
    COUNT(*) AS ordenes,
    ROUND(1.0 * COUNT(*) / (SELECT COUNT(*) FROM programa_semanal WHERE estado_programa <> 'Ejecutada'), 4) AS participacion
FROM programa_semanal
WHERE estado_programa <> 'Ejecutada'
GROUP BY COALESCE(causa_desviacion, 'Sin causa registrada');

-- ----------------------------------------------------------------------------
-- 2. Backlog en semanas-hombre y Pareto de bad actors
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS v_backlog_tipo;
CREATE VIEW v_backlog_tipo AS
SELECT
    o.tipo_mantenimiento,
    COUNT(*) AS ordenes_abiertas,
    ROUND(SUM(o.horas_restantes), 1) AS horas_restantes,
    ROUND(SUM(o.horas_restantes) / (SELECT capacidad_semanal_h FROM v_parametros), 2) AS semanas_hombre
FROM orden o
WHERE o.es_backlog = 'S'
GROUP BY o.tipo_mantenimiento;

DROP VIEW IF EXISTS v_backlog_total;
CREATE VIEW v_backlog_total AS
SELECT
    COUNT(*) AS ordenes_abiertas,
    ROUND(SUM(o.horas_restantes), 1) AS horas_restantes,
    ROUND(SUM(o.horas_restantes) / (SELECT capacidad_semanal_h FROM v_parametros), 2) AS semanas_hombre,
    ROUND(AVG(julianday((SELECT fecha_corte FROM v_parametros)) - julianday(o.fecha_inicio_plan)), 1) AS antiguedad_promedio_dias
FROM orden o
WHERE o.es_backlog = 'S';

-- Backlog correctivo por equipo con participación y acumulado (Pareto)
DROP VIEW IF EXISTS v_pareto_bad_actors;
CREATE VIEW v_pareto_bad_actors AS
WITH por_equipo AS (
    SELECT
        e.equnr, e.codigo, e.tipo_equipo, e.centro_coste, e.criticidad,
        COUNT(*) AS ordenes_correctivas_abiertas,
        SUM(o.horas_restantes) AS horas_correctivo
    FROM orden o
    JOIN equipo e ON e.equnr = o.equnr
    WHERE o.es_backlog = 'S' AND o.tipo_mantenimiento = 'Correctivo'
    GROUP BY e.equnr, e.codigo, e.tipo_equipo, e.centro_coste, e.criticidad
),
total AS (
    SELECT SUM(horas_correctivo) AS horas_total FROM por_equipo
),
ranked AS (
    SELECT
        p.*,
        ROUND(p.horas_correctivo / (SELECT horas_total FROM total), 4) AS participacion,
        ROW_NUMBER() OVER (ORDER BY p.horas_correctivo DESC, p.codigo) AS ranking
    FROM por_equipo p
)
SELECT
    r.ranking,
    r.equnr, r.codigo, r.tipo_equipo, r.centro_coste, r.criticidad,
    r.ordenes_correctivas_abiertas,
    ROUND(r.horas_correctivo, 1) AS horas_correctivo,
    r.participacion,
    ROUND(SUM(r.participacion) OVER (ORDER BY r.ranking ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 4) AS participacion_acumulada,
    r.ranking <= CAST(ROUND(0.15 * (SELECT COUNT(*) FROM equipo)) AS INTEGER) AS es_top15
FROM ranked r;

-- ----------------------------------------------------------------------------
-- 3. Ratio preventivo / correctivo (horas ejecutadas, órdenes OPEX cerradas)
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS v_ratio_pm_cm;
CREATE VIEW v_ratio_pm_cm AS
WITH base AS (
    SELECT tipo_mantenimiento, horas_reales, costo_total
    FROM orden
    WHERE clase_coste = 'OPEX' AND estado_sistema IN ('TECO', 'CLSD')
),
tot AS (
    SELECT SUM(horas_reales) AS horas_totales FROM base
)
SELECT
    ROUND(SUM(CASE WHEN tipo_mantenimiento = 'Preventivo' THEN horas_reales ELSE 0 END), 1) AS horas_preventivo,
    ROUND(SUM(CASE WHEN tipo_mantenimiento = 'Predictivo' THEN horas_reales ELSE 0 END), 1) AS horas_predictivo,
    ROUND(SUM(CASE WHEN tipo_mantenimiento = 'Correctivo' THEN horas_reales ELSE 0 END), 1) AS horas_correctivo,
    ROUND(SUM(CASE WHEN tipo_mantenimiento IN ('Preventivo', 'Predictivo') THEN horas_reales ELSE 0 END) /
          (SELECT horas_totales FROM tot), 4) AS pct_horas_prev_predictivas,
    ROUND(SUM(CASE WHEN tipo_mantenimiento IN ('Preventivo', 'Predictivo') THEN horas_reales ELSE 0 END) /
          SUM(CASE WHEN tipo_mantenimiento = 'Correctivo' THEN horas_reales ELSE 0 END), 2) AS ratio_horas_prev_corr,
    ROUND(SUM(CASE WHEN tipo_mantenimiento IN ('Preventivo', 'Predictivo') THEN 1.0 ELSE 0 END) / COUNT(*), 4) AS pct_ordenes_prev_predictivas,
    ROUND(SUM(CASE WHEN tipo_mantenimiento = 'Correctivo' THEN costo_total ELSE 0 END), 2) AS costo_correctivo,
    ROUND(SUM(CASE WHEN tipo_mantenimiento IN ('Preventivo', 'Predictivo') THEN costo_total ELSE 0 END), 2) AS costo_prev_predictivo
FROM base;

-- ----------------------------------------------------------------------------
-- 4. MTBF, MTTR y disponibilidad por equipo (fallas = correctivos con parada)
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS v_confiabilidad_equipo;
CREATE VIEW v_confiabilidad_equipo AS
WITH fallas AS (
    SELECT equnr, COUNT(*) AS n_fallas, SUM(duracion_parada_h) AS downtime_h, SUM(horas_reales) AS horas_labor_cm
    FROM orden
    WHERE tipo_mantenimiento = 'Correctivo' AND duracion_parada_h > 0
    GROUP BY equnr
),
periodo AS (
    SELECT CAST(julianday(fecha_corte) - julianday('2025-01-01') + 1 AS REAL) / 365.0 AS anios
    FROM v_parametros
)
SELECT
    e.equnr, e.codigo, e.tipo_equipo, e.centro_coste, e.criticidad,
    ROUND(e.horas_operacion_anual * p.anios, 1) AS horas_teoricas,
    ROUND(COALESCE(f.downtime_h, 0), 1) AS horas_parada,
    ROUND(e.horas_operacion_anual * p.anios - COALESCE(f.downtime_h, 0), 1) AS horas_operacion,
    COALESCE(f.n_fallas, 0) AS n_fallas,
    ROUND(COALESCE(f.horas_labor_cm, 0), 1) AS horas_labor_cm,
    ROUND(1.0 - COALESCE(f.downtime_h, 0) / (e.horas_operacion_anual * p.anios), 4) AS disponibilidad,
    ROUND((e.horas_operacion_anual * p.anios - COALESCE(f.downtime_h, 0)) / NULLIF(f.n_fallas, 0), 1) AS mtbf_h,
    ROUND(COALESCE(f.downtime_h, 0) / NULLIF(f.n_fallas, 0), 2) AS mttr_h
FROM equipo e
CROSS JOIN periodo p
LEFT JOIN fallas f ON f.equnr = e.equnr;

DROP VIEW IF EXISTS v_confiabilidad_resumen;
CREATE VIEW v_confiabilidad_resumen AS
SELECT
    'Flota (ponderada por horas)' AS ambito,
    ROUND(SUM(horas_operacion) / SUM(horas_teoricas), 4) AS disponibilidad,
    ROUND(SUM(horas_operacion) / SUM(n_fallas), 1) AS mtbf_h,
    ROUND(SUM(horas_parada) / SUM(n_fallas), 2) AS mttr_h,
    SUM(n_fallas) AS fallas,
    ROUND(SUM(horas_parada), 1) AS horas_parada,
    SUM(CASE WHEN disponibilidad < (SELECT meta_disponibilidad FROM v_parametros) THEN 1 ELSE 0 END) AS equipos_bajo_meta
FROM v_confiabilidad_equipo
UNION ALL
SELECT
    'Tipo: ' || tipo_equipo,
    ROUND(SUM(horas_operacion) / SUM(horas_teoricas), 4),
    ROUND(SUM(horas_operacion) / SUM(n_fallas), 1),
    ROUND(SUM(horas_parada) / NULLIF(SUM(n_fallas), 0), 2),
    SUM(n_fallas),
    ROUND(SUM(horas_parada), 1),
    SUM(CASE WHEN disponibilidad < (SELECT meta_disponibilidad FROM v_parametros) THEN 1 ELSE 0 END)
FROM v_confiabilidad_equipo
GROUP BY tipo_equipo;

-- ----------------------------------------------------------------------------
-- 5. Disponibilidad de repuestos críticos antes de ejecutar
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS v_repuestos_criticos;
CREATE VIEW v_repuestos_criticos AS
SELECT
    r.rsnum, r.rspos, r.aufnr, r.matnr, m.maktx, m.criticidad AS criticidad_material,
    r.cantidad, r.fecha_requerida, r.fecha_disponibilidad, r.cobertura, r.porcentaje_cubierto,
    r.demora_dias, r.bloquea_ejecucion,
    CASE WHEN r.cobertura = 'Cubierta' THEN 1 ELSE 0 END AS cubierta,
    o.equnr, o.tipo_mantenimiento, o.estado_sistema, o.es_backlog,
    CASE WHEN r.fecha_requerida >= date((SELECT fecha_corte FROM v_parametros), '-90 days')
          AND r.fecha_requerida <= (SELECT fecha_corte FROM v_parametros) THEN 1 ELSE 0 END AS en_ventana_90d
FROM reserva r
JOIN material m ON m.matnr = r.matnr
JOIN orden o ON o.aufnr = r.aufnr
WHERE r.es_critico = 'S';

-- ----------------------------------------------------------------------------
-- 6. Costo real vs. presupuesto OPEX / CAPEX (con prorrateo diario a la fecha de corte)
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS v_presupuesto_mensual;
CREATE VIEW v_presupuesto_mensual AS
WITH p AS (SELECT fecha_corte FROM v_parametros),
meses AS (
    SELECT anio, mes,
           date(printf('%04d-%02d-01', anio, mes)) AS inicio_mes,
           date(printf('%04d-%02d-01', anio, mes), '+1 month', '-1 day') AS fin_mes
    FROM (SELECT DISTINCT anio, mes FROM presupuesto)
),
vigencia AS (
    SELECT
        m.anio, m.mes,
        CAST(julianday(m.fin_mes) - julianday(m.inicio_mes) + 1 AS REAL) AS dias_mes,
        MAX(0.0, MIN(
            CAST(julianday(m.fin_mes) - julianday(m.inicio_mes) + 1 AS REAL),
            julianday((SELECT fecha_corte FROM p)) - julianday(m.inicio_mes) + 1
        )) AS dias_vigentes
    FROM meses m
)
SELECT
    b.anio, b.mes, b.centro_coste, b.tipo_coste, b.concepto,
    b.monto_presupuestado_usd,
    ROUND(b.monto_presupuestado_usd * v.dias_vigentes / v.dias_mes, 2) AS presupuesto_vigente_usd,
    v.dias_vigentes / v.dias_mes AS factor_vigencia
FROM presupuesto b
JOIN vigencia v ON v.anio = b.anio AND v.mes = b.mes;

DROP VIEW IF EXISTS v_presupuesto_vs_real;
CREATE VIEW v_presupuesto_vs_real AS
WITH real_mes AS (
    SELECT anio_creacion AS anio, mes_creacion AS mes, centro_coste, clase_coste AS tipo_coste,
           SUM(costo_total) AS costo_real_usd
    FROM v_orden
    GROUP BY anio_creacion, mes_creacion, centro_coste, clase_coste
),
ppto_mes AS (
    SELECT anio, mes, centro_coste, tipo_coste, SUM(presupuesto_vigente_usd) AS presupuesto_vigente_usd
    FROM v_presupuesto_mensual
    GROUP BY anio, mes, centro_coste, tipo_coste
),
claves AS (
    SELECT anio, mes, centro_coste, tipo_coste FROM real_mes
    UNION
    SELECT anio, mes, centro_coste, tipo_coste FROM ppto_mes
)
SELECT
    k.anio, k.mes, k.centro_coste, k.tipo_coste,
    ROUND(COALESCE(r.costo_real_usd, 0), 2) AS costo_real_usd,
    ROUND(COALESCE(p.presupuesto_vigente_usd, 0), 2) AS presupuesto_vigente_usd,
    ROUND(COALESCE(r.costo_real_usd, 0) - COALESCE(p.presupuesto_vigente_usd, 0), 2) AS variacion_usd
FROM claves k
LEFT JOIN real_mes r ON r.anio = k.anio AND r.mes = k.mes AND r.centro_coste = k.centro_coste AND r.tipo_coste = k.tipo_coste
LEFT JOIN ppto_mes p ON p.anio = k.anio AND p.mes = k.mes AND p.centro_coste = k.centro_coste AND p.tipo_coste = k.tipo_coste;

-- ----------------------------------------------------------------------------
-- 7. Parada de planta: ruta crítica, materiales en riesgo, recursos y riesgos
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS v_parada_ruta_critica;
CREATE VIEW v_parada_ruta_critica AS
SELECT
    a.parada_id, a.actividad_id, a.actividad, a.fase, a.area, a.especialidad,
    a.duracion_h, a.inicio_plan, a.fin_plan, a.inicio_real, a.fin_real,
    a.holgura_h, a.recurso, a.personal, a.costo_plan_usd, a.avance_pct
FROM parada_actividad a
WHERE a.es_critica = 'S';

DROP VIEW IF EXISTS v_parada_materiales_riesgo;
CREATE VIEW v_parada_materiales_riesgo AS
SELECT
    pm.parada_id, pm.actividad_id, pa.actividad, pm.matnr, pm.descripcion_material,
    pm.cantidad, pm.meins, pm.stock_actual, pm.disponible, pm.estado_entrega,
    pm.fecha_requerida, pm.fecha_disponibilidad,
    CAST(julianday(pm.fecha_disponibilidad) - julianday(pm.fecha_requerida) AS INTEGER) AS desfase_dias,
    pa.es_critica, pm.costo_total_usd, pm.observacion
FROM parada_material pm
JOIN parada_actividad pa ON pa.parada_id = pm.parada_id AND pa.actividad_id = pm.actividad_id
WHERE pm.disponible <> 'Sí';

DROP VIEW IF EXISTS v_parada_resumen;
CREATE VIEW v_parada_resumen AS
SELECT
    p.parada_id, p.nombre, p.tipo, p.estado, p.fecha_inicio_plan, p.fecha_fin_plan,
    p.fecha_inicio_real, p.fecha_fin_real, p.presupuesto_usd, p.costo_real_usd,
    ROUND((julianday(p.fecha_fin_plan) - julianday(p.fecha_inicio_plan)) * 24, 1) AS duracion_plan_h,
    CASE WHEN p.fecha_fin_real IS NOT NULL
         THEN ROUND((julianday(p.fecha_fin_real) - julianday(p.fecha_inicio_real)) * 24, 1) END AS duracion_real_h,
    (SELECT COUNT(*) FROM parada_actividad a WHERE a.parada_id = p.parada_id) AS actividades,
    (SELECT COUNT(*) FROM parada_actividad a WHERE a.parada_id = p.parada_id AND a.es_critica = 'S') AS actividades_criticas,
    (SELECT COUNT(*) FROM parada_material m WHERE m.parada_id = p.parada_id) AS materiales,
    (SELECT COUNT(*) FROM parada_material m WHERE m.parada_id = p.parada_id AND m.disponible <> 'Sí') AS materiales_en_riesgo,
    (SELECT COUNT(*) FROM parada_riesgo r WHERE r.parada_id = p.parada_id) AS riesgos,
    (SELECT COALESCE(MAX(r.severidad), 0) FROM parada_riesgo r WHERE r.parada_id = p.parada_id) AS severidad_max
FROM parada_planta p;

-- ----------------------------------------------------------------------------
-- 8. Vista ejecutiva de una fila con los KPIs principales
-- ----------------------------------------------------------------------------
DROP VIEW IF EXISTS v_kpi_ejecutivo;
CREATE VIEW v_kpi_ejecutivo AS
SELECT
    (SELECT fecha_corte FROM v_parametros) AS fecha_corte,
    (SELECT cumplimiento FROM v_cumplimiento_resumen WHERE ambito = 'Anio'
       AND valor = strftime('%Y', (SELECT fecha_corte FROM v_parametros))) AS cumplimiento_anio_corte,
    (SELECT meta_cumplimiento FROM v_parametros) AS meta_cumplimiento,
    (SELECT semanas_hombre FROM v_backlog_total) AS backlog_semanas_hombre,
    (SELECT meta_backlog_semanas FROM v_parametros) AS meta_backlog_semanas,
    (SELECT ROUND(SUM(participacion), 4) FROM v_pareto_bad_actors WHERE es_top15 = 1) AS top15_share_backlog_correctivo,
    (SELECT pct_horas_prev_predictivas FROM v_ratio_pm_cm) AS pct_horas_prev_predictivas,
    (SELECT ratio_horas_prev_corr FROM v_ratio_pm_cm) AS ratio_prev_corr,
    (SELECT disponibilidad FROM v_confiabilidad_resumen WHERE ambito = 'Flota (ponderada por horas)') AS disponibilidad_flota,
    (SELECT mtbf_h FROM v_confiabilidad_resumen WHERE ambito = 'Flota (ponderada por horas)') AS mtbf_h,
    (SELECT mttr_h FROM v_confiabilidad_resumen WHERE ambito = 'Flota (ponderada por horas)') AS mttr_h,
    (SELECT equipos_bajo_meta FROM v_confiabilidad_resumen WHERE ambito = 'Flota (ponderada por horas)') AS equipos_bajo_meta_disponibilidad,
    (SELECT ROUND(AVG(cubierta), 4) FROM v_repuestos_criticos WHERE en_ventana_90d = 1) AS disponibilidad_repuestos_criticos_90d,
    (SELECT meta_repuestos_criticos FROM v_parametros) AS meta_repuestos_criticos,
    (SELECT COUNT(DISTINCT aufnr) FROM v_repuestos_criticos WHERE es_backlog = 'S' AND cobertura <> 'Cubierta') AS ordenes_backlog_bloqueadas_repuesto,
    (SELECT ROUND(SUM(costo_real_usd), 2) FROM v_presupuesto_vs_real
      WHERE tipo_coste = 'OPEX' AND anio = CAST(strftime('%Y', (SELECT fecha_corte FROM v_parametros)) AS INTEGER)) AS opex_real_ytd,
    (SELECT ROUND(SUM(presupuesto_vigente_usd), 2) FROM v_presupuesto_vs_real
      WHERE tipo_coste = 'OPEX' AND anio = CAST(strftime('%Y', (SELECT fecha_corte FROM v_parametros)) AS INTEGER)) AS opex_presupuesto_ytd,
    (SELECT ROUND(SUM(costo_real_usd), 2) FROM v_presupuesto_vs_real
      WHERE tipo_coste = 'CAPEX' AND anio = CAST(strftime('%Y', (SELECT fecha_corte FROM v_parametros)) AS INTEGER)) AS capex_real_ytd,
    (SELECT ROUND(SUM(presupuesto_vigente_usd), 2) FROM v_presupuesto_vs_real
      WHERE tipo_coste = 'CAPEX' AND anio = CAST(strftime('%Y', (SELECT fecha_corte FROM v_parametros)) AS INTEGER)) AS capex_presupuesto_ytd;
