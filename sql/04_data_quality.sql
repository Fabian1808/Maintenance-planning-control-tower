-- =============================================================================
-- 04_data_quality.sql — Controles de integridad y consistencia del modelo
-- Cada control debe devolver 0 filas con problemas para estar "CUMPLE".
-- Se ejecuta automáticamente al final de src/load_sqlite.py.
-- =============================================================================

WITH checks AS (
    -- Integridad referencial -------------------------------------------------
    SELECT '01. Órdenes con equipo inexistente' AS control,
           COUNT(*) AS fallas, '0' AS esperado
    FROM orden o LEFT JOIN equipo e ON e.equnr = o.equnr WHERE e.equnr IS NULL

    UNION ALL
    SELECT '02. Órdenes con ubicación técnica distinta a la del equipo',
           COUNT(*), '0'
    FROM orden o JOIN equipo e ON e.equnr = o.equnr
    WHERE o.ubicacion_tecnica <> e.ubicacion_tecnica

    UNION ALL
    SELECT '03. Órdenes con aviso inexistente',
           COUNT(*), '0'
    FROM orden o LEFT JOIN aviso a ON a.qmnum = o.qmnum
    WHERE o.qmnum IS NOT NULL AND a.qmnum IS NULL

    UNION ALL
    SELECT '04. Avisos con equipo inexistente',
           COUNT(*), '0'
    FROM aviso a LEFT JOIN equipo e ON e.equnr = a.equnr WHERE e.equnr IS NULL

    UNION ALL
    SELECT '05. Reservas con orden inexistente',
           COUNT(*), '0'
    FROM reserva r LEFT JOIN orden o ON o.aufnr = r.aufnr WHERE o.aufnr IS NULL

    UNION ALL
    SELECT '06. Reservas con material inexistente',
           COUNT(*), '0'
    FROM reserva r LEFT JOIN material m ON m.matnr = r.matnr WHERE m.matnr IS NULL

    UNION ALL
    SELECT '07. Programa semanal sin orden',
           COUNT(*), '0'
    FROM programa_semanal p LEFT JOIN orden o ON o.aufnr = p.aufnr WHERE o.aufnr IS NULL

    UNION ALL
    SELECT '08. Programa semanal con equipo distinto al de la orden',
           COUNT(*), '0'
    FROM programa_semanal p JOIN orden o ON o.aufnr = p.aufnr WHERE p.equnr <> o.equnr

    UNION ALL
    SELECT '09. Planes de mantenimiento con equipo inexistente',
           COUNT(*), '0'
    FROM plan_mantenimiento p LEFT JOIN equipo e ON e.equnr = p.equnr WHERE e.equnr IS NULL

    UNION ALL
    SELECT '10. Operaciones sin orden',
           COUNT(*), '0'
    FROM operaciones op LEFT JOIN orden o ON o.aufnr = op.aufnr WHERE o.aufnr IS NULL

    UNION ALL
    SELECT '11. Avisos con orden generada inexistente',
           COUNT(*), '0'
    FROM aviso a LEFT JOIN orden o ON o.aufnr = a.orden_generada
    WHERE a.orden_generada IS NOT NULL AND o.aufnr IS NULL

    -- Coherencia temporal -----------------------------------------------------
    UNION ALL
    SELECT '12. Órdenes con fecha_fin_plan anterior a fecha_inicio_plan',
           COUNT(*), '0'
    FROM orden WHERE fecha_fin_plan < fecha_inicio_plan

    UNION ALL
    SELECT '13. Órdenes con fecha_fin_real anterior a fecha_inicio_real',
           COUNT(*), '0'
    FROM orden WHERE fecha_fin_real < fecha_inicio_real

    UNION ALL
    SELECT '14. Órdenes ejecutadas (TECO/CLSD) sin fecha_fin_real',
           COUNT(*), '0'
    FROM orden WHERE estado_sistema IN ('TECO', 'CLSD') AND fecha_fin_real IS NULL

    UNION ALL
    SELECT '15. Órdenes abiertas (CRTD/REL/PCNF/CNF) con fecha_fin_real',
           COUNT(*), '0'
    FROM orden WHERE estado_sistema IN ('CRTD', 'REL', 'PCNF', 'CNF') AND fecha_fin_real IS NOT NULL

    UNION ALL
    SELECT '16. Órdenes abiertas que no están marcadas como backlog',
           COUNT(*), '0'
    FROM orden WHERE estado_sistema IN ('CRTD', 'REL', 'PCNF', 'CNF') AND es_backlog <> 'S'

    UNION ALL
    SELECT '17. Órdenes abiertas sin horas restantes',
           COUNT(*), '0'
    FROM orden WHERE es_backlog = 'S' AND horas_restantes <= 0

    UNION ALL
    SELECT '18. Órdenes cerradas con horas restantes',
           COUNT(*), '0'
    FROM orden WHERE estado_sistema IN ('TECO', 'CLSD') AND horas_restantes > 0

    UNION ALL
    SELECT '19. Órdenes con fecha real anterior a la fecha de creación',
           COUNT(*), '0'
    FROM orden WHERE fecha_inicio_real IS NOT NULL AND fecha_inicio_real < fecha_creacion

    UNION ALL
    SELECT '20. Órdenes con fechas posteriores a la fecha de corte',
           COUNT(*), '0'
    FROM orden
    WHERE (fecha_creacion > (SELECT fecha_corte FROM v_parametros) || ' 23:59')
       OR (fecha_fin_real > (SELECT fecha_corte FROM v_parametros) || ' 23:59')
       OR (fecha_inicio_plan > (SELECT fecha_corte FROM v_parametros) || ' 23:59' AND es_backlog = 'S')

    -- Coherencia de negocio ---------------------------------------------------
    UNION ALL
    SELECT '21. Órdenes OPEX con clase de orden CAPEX (PM04/PM05)',
           COUNT(*), '0'
    FROM orden WHERE clase_coste = 'OPEX' AND auart IN ('PM04', 'PM05')

    UNION ALL
    SELECT '22. Órdenes CAPEX con clase de orden OPEX (PM01/PM02/PM03)',
           COUNT(*), '0'
    FROM orden WHERE clase_coste = 'CAPEX' AND auart IN ('PM01', 'PM02', 'PM03')

    UNION ALL
    SELECT '23. Correctivos marcados como programados en el programa semanal',
           COUNT(*), '0'
    FROM programa_semanal p JOIN orden o ON o.aufnr = p.aufnr
    WHERE o.auart IN ('PM02', 'PM04', 'PM05')

    UNION ALL
    SELECT '24. Orden ejecutada con horas reales pero sin costo de mano de obra',
           COUNT(*), '0'
    FROM orden WHERE horas_reales > 0 AND costo_mano_obra <= 0

    UNION ALL
    SELECT '25. Costo total distinto de la suma de componentes (tolerancia 0,05 USD)',
           COUNT(*), '0'
    FROM orden
    WHERE ABS(costo_total - (costo_mano_obra + costo_materiales + costo_servicios)) > 0.05

    -- Programa semanal --------------------------------------------------------
    UNION ALL
    SELECT '26. Filas de programa con fecha_programada fuera de su semana',
           COUNT(*), '0'
    FROM programa_semanal
    WHERE fecha_programada < fecha_inicio_semana
       OR fecha_programada > date(fecha_inicio_semana, '+6 days')

    UNION ALL
    SELECT '27. Programa ejecutado sin fecha de ejecución',
           COUNT(*), '0'
    FROM programa_semanal
    WHERE estado_programa IN ('Ejecutada', 'Ejecutada fuera de plazo') AND fecha_ejecucion IS NULL

    UNION ALL
    SELECT '28. Programa no ejecutado con fecha de ejecución',
           COUNT(*), '0'
    FROM programa_semanal
    WHERE estado_programa = 'No ejecutada' AND fecha_ejecucion IS NOT NULL

    UNION ALL
    SELECT '29. Programa no ejecutado sin causa de desviación',
           COUNT(*), '0'
    FROM programa_semanal
    WHERE estado_programa = 'No ejecutada' AND (causa_desviacion IS NULL OR causa_desviacion = '')

    UNION ALL
    SELECT '30. Órdenes del programa con estado distinto al de la tabla orden',
           COUNT(*), '0'
    FROM programa_semanal p JOIN orden o ON o.aufnr = p.aufnr
    WHERE (p.estado_programa = 'Ejecutada' AND o.estado_sistema NOT IN ('TECO', 'CLSD'))
       OR (p.estado_programa = 'No ejecutada' AND o.estado_sistema IN ('TECO', 'CLSD'))

    -- Reservas ----------------------------------------------------------------
    UNION ALL
    SELECT '31. Reserva con costo total distinto de cantidad × costo unitario (tol. 0,05 USD)',
           COUNT(*), '0'
    FROM reserva WHERE ABS(costo_total - cantidad * costo_unitario) > 0.05

    UNION ALL
    SELECT '32. Reserva cubierta con porcentaje cubierto menor a 100 %',
           COUNT(*), '0'
    FROM reserva WHERE cobertura = 'Cubierta' AND porcentaje_cubierto < 100

    UNION ALL
    SELECT '33. Reserva sin stock con porcentaje cubierto mayor a 0',
           COUNT(*), '0'
    FROM reserva WHERE cobertura = 'Sin stock' AND porcentaje_cubierto > 0

    UNION ALL
    SELECT '34. Reserva cubierta cuya disponibilidad llega después de la fecha requerida',
           COUNT(*), '0'
    FROM reserva WHERE cobertura = 'Cubierta' AND fecha_disponibilidad > fecha_requerida

    UNION ALL
    SELECT '35. Material crítico con stock actual distinto del informado en reservas',
           COUNT(*), '0'
    FROM reserva r JOIN material m ON m.matnr = r.matnr
    WHERE r.es_critico <> CASE WHEN m.criticidad = 'A' THEN 'S' ELSE 'N' END

    -- Parada de planta --------------------------------------------------------
    UNION ALL
    SELECT '36. Actividad de parada cuya duración no coincide con sus fechas',
           COUNT(*), '0'
    FROM parada_actividad
    WHERE ABS((julianday(COALESCE(fin_real, fin_plan)) - julianday(COALESCE(inicio_real, inicio_plan))) * 24
              - duracion_h) > 0.01

    UNION ALL
    SELECT '37. Actividad de parada que comienza antes que termine una predecesora',
           COUNT(*), '0'
    FROM parada_actividad pa
    JOIN parada_actividad p
      ON p.parada_id = pa.parada_id
     AND instr(',' || pa.predecesoras || ',', ',' || p.actividad_id || ',') > 0
    WHERE COALESCE(pa.inicio_real, pa.inicio_plan) < COALESCE(p.fin_real, p.fin_plan)

    UNION ALL
    SELECT '38. Actividad crítica con holgura mayor a 0,01 h',
           COUNT(*), '0'
    FROM parada_actividad WHERE es_critica = 'S' AND holgura_h > 0.01

    UNION ALL
    SELECT '39. Materiales de parada con costo total distinto de cantidad × precio (tol. 0,05 USD)',
           COUNT(*), '0'
    FROM parada_material WHERE ABS(costo_total_usd - cantidad * precio_unitario_usd) > 0.05

    UNION ALL
    SELECT '40. Reservas de parada cuya actividad no existe',
           COUNT(*), '0'
    FROM parada_material pm LEFT JOIN parada_actividad pa
      ON pa.parada_id = pm.parada_id AND pa.actividad_id = pm.actividad_id
    WHERE pa.actividad_id IS NULL

    UNION ALL
    SELECT '41. Riesgos con severidad distinta de probabilidad × impacto',
           COUNT(*), '0'
    FROM parada_riesgo WHERE severidad <> probabilidad * impacto

    UNION ALL
    SELECT '42. Paradas planificadas con costo real informado',
           COUNT(*), '0'
    FROM parada_planta WHERE estado = 'PLANIFICADA' AND costo_real_usd IS NOT NULL
)
SELECT control, fallas, esperado,
       CASE WHEN fallas = 0 THEN 'CUMPLE' ELSE 'REVISAR' END AS estado
FROM checks
ORDER BY control;
