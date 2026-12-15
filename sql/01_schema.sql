-- =============================================================================
-- 01_schema.sql — Modelo de datos inspirado en SAP PM (dialecto SQLite)
-- Proyecto: Maintenance Planning Control Tower (datos 100 % sintéticos)
--
-- Convenciones de nombres tomadas de SAP PM:
--   tplnr  = ubicación técnica        equnr = equipo
--   warpl  = plan de mantenimiento    qmnum = aviso / notificación
--   aufnr  = orden de mantenimiento   aufpl/aplzl/vornr = operación
--   rsnum/rspos = reserva de material matnr = material
--   auart  = clase de orden (PM01..PM05)   maktx = descripción de material
--   meins  = unidad de medida         werks = planta   lgort = almacén
-- =============================================================================

PRAGMA foreign_keys = ON;

-- ----------------------------------------------------------------------------
-- Datos maestros
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS ubicacion_tecnica;
CREATE TABLE ubicacion_tecnica (
    tplnr           TEXT PRIMARY KEY,           -- código de ubicación técnica
    pltxt           TEXT NOT NULL,              -- descripción
    nivel           INTEGER NOT NULL,           -- 1 = planta, 2 = área
    tplnr_superior  TEXT REFERENCES ubicacion_tecnica(tplnr),
    proceso         TEXT,
    centro_coste    TEXT,
    responsable     TEXT
);

DROP TABLE IF EXISTS equipo;
CREATE TABLE equipo (
    equnr                  TEXT PRIMARY KEY,    -- número de equipo
    codigo                 TEXT NOT NULL UNIQUE, -- código operativo (ej. MI-SA-01)
    denominacion           TEXT NOT NULL,       -- maktx del equipo
    tipo_equipo            TEXT NOT NULL,       -- Molino SAG, Bomba de pulpa, ...
    eqart                  TEXT NOT NULL,       -- clase de objeto técnico
    ubicacion_tecnica      TEXT NOT NULL REFERENCES ubicacion_tecnica(tplnr),
    centro_coste           TEXT NOT NULL,
    criticidad             TEXT NOT NULL CHECK (criticidad IN ('A', 'B', 'C')),
    fabricante             TEXT,
    modelo                 TEXT,
    fecha_puesta_marcha    DATE,
    potencia_kw            REAL,
    horas_operacion_anual  REAL NOT NULL,       -- horas teóricas de operación al año
    estado                 TEXT NOT NULL CHECK (estado IN ('ACT', 'INA'))
);
CREATE INDEX ix_equipo_ubicacion ON equipo(ubicacion_tecnica);
CREATE INDEX ix_equipo_tipo ON equipo(tipo_equipo);

DROP TABLE IF EXISTS plan_mantenimiento;
CREATE TABLE plan_mantenimiento (
    warpl             TEXT PRIMARY KEY,         -- plan de mantenimiento
    equnr             TEXT NOT NULL REFERENCES equipo(equnr),
    pmtxt             TEXT NOT NULL,            -- texto del plan / hoja de ruta
    estrategia        TEXT NOT NULL,            -- Inspección, Lubricación, Cambio, Predictivo
    tipo_orden        TEXT NOT NULL CHECK (tipo_orden IN ('PM01', 'PM03')),
    intervalo_dias    INTEGER NOT NULL CHECK (intervalo_dias > 0),
    horas_estandar    REAL NOT NULL CHECK (horas_estandar > 0),
    duracion_h        REAL,
    ultima_ejecucion  DATE,
    proxima_ejecucion DATE,
    material_clave    TEXT,
    activo            TEXT NOT NULL DEFAULT 'S' CHECK (activo IN ('S', 'N'))
);
CREATE INDEX ix_plan_equipo ON plan_mantenimiento(equnr);

DROP TABLE IF EXISTS material;
CREATE TABLE material (
    matnr             TEXT PRIMARY KEY,         -- número de material
    maktx             TEXT NOT NULL,            -- descripción
    tipo_material     TEXT NOT NULL CHECK (tipo_material IN ('REPUESTO', 'CONSUMIBLE', 'SERVICIO')),
    meins             TEXT NOT NULL,            -- unidad de medida (UN, KG, L, M, ...)
    precio_unitario   REAL NOT NULL CHECK (precio_unitario >= 0),
    stock_actual      INTEGER NOT NULL CHECK (stock_actual >= 0),
    stock_seguridad   INTEGER NOT NULL CHECK (stock_seguridad >= 0),
    punto_pedido      INTEGER NOT NULL CHECK (punto_pedido >= 0),
    lead_time_dias    INTEGER NOT NULL CHECK (lead_time_dias >= 0),
    criticidad        TEXT NOT NULL CHECK (criticidad IN ('A', 'B', 'C')),
    almacen           TEXT NOT NULL,            -- lgort
    proveedor         TEXT,
    bajo_punto_pedido TEXT NOT NULL CHECK (bajo_punto_pedido IN ('S', 'N'))
);

-- ----------------------------------------------------------------------------
-- Avisos y órdenes de mantenimiento
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS aviso;
CREATE TABLE aviso (
    qmnum              TEXT PRIMARY KEY,        -- número de aviso
    qmart              TEXT NOT NULL CHECK (qmart IN ('M1', 'M2', 'M3')), -- tipo de aviso
    equnr              TEXT NOT NULL REFERENCES equipo(equnr),
    ubicacion_tecnica  TEXT NOT NULL REFERENCES ubicacion_tecnica(tplnr),
    fecha_aviso        DATETIME NOT NULL,
    prioridad          TEXT,
    texto_breve        TEXT NOT NULL,
    modo_falla         TEXT,                    -- código de modo de falla
    descripcion_falla  TEXT,
    tiempo_parada_h    REAL NOT NULL DEFAULT 0 CHECK (tiempo_parada_h >= 0),
    sistema_estado     TEXT NOT NULL CHECK (sistema_estado IN ('OSNO', 'IPRC', 'NOCO')),
    reportado_por      TEXT,
    orden_generada     TEXT                     -- aufnr generada (si existe)
);
CREATE INDEX ix_aviso_equipo ON aviso(equnr);
CREATE INDEX ix_aviso_fecha ON aviso(fecha_aviso);

DROP TABLE IF EXISTS parada_planta;
CREATE TABLE parada_planta (
    parada_id          TEXT PRIMARY KEY,
    nombre             TEXT NOT NULL,
    tipo               TEXT NOT NULL CHECK (tipo IN ('Mayor', 'Menor')),
    estado             TEXT NOT NULL CHECK (estado IN ('PLANIFICADA', 'EN_EJECUCION', 'CLSD')),
    fecha_inicio_plan  DATETIME NOT NULL,
    fecha_fin_plan     DATETIME NOT NULL,
    fecha_inicio_real  DATETIME,
    fecha_fin_real     DATETIME,
    presupuesto_usd    REAL NOT NULL,
    costo_real_usd     REAL,
    responsable        TEXT,
    alcance            TEXT
);

DROP TABLE IF EXISTS orden;
CREATE TABLE orden (
    aufnr               TEXT PRIMARY KEY,       -- número de orden
    auart               TEXT NOT NULL CHECK (auart IN ('PM01', 'PM02', 'PM03', 'PM04', 'PM05')),
    tipo_mantenimiento  TEXT NOT NULL CHECK (tipo_mantenimiento IN ('Preventivo', 'Predictivo', 'Correctivo', 'Parada mayor', 'Mejora')),
    equnr               TEXT NOT NULL REFERENCES equipo(equnr),
    ubicacion_tecnica   TEXT NOT NULL REFERENCES ubicacion_tecnica(tplnr),
    centro_coste        TEXT NOT NULL,
    qmnum               TEXT REFERENCES aviso(qmnum),
    aufnr_origen        TEXT,
    texto_breve         TEXT NOT NULL,
    prioridad           TEXT,
    estado_sistema      TEXT NOT NULL CHECK (estado_sistema IN ('CRTD', 'REL', 'PCNF', 'CNF', 'TECO', 'CLSD')),
    clase_coste         TEXT NOT NULL CHECK (clase_coste IN ('OPEX', 'CAPEX')),
    fecha_creacion      DATETIME NOT NULL,
    fecha_inicio_plan   DATETIME,
    fecha_fin_plan      DATETIME,
    fecha_inicio_real   DATETIME,
    fecha_fin_real      DATETIME,
    horas_plan          REAL NOT NULL CHECK (horas_plan >= 0),
    horas_reales        REAL NOT NULL DEFAULT 0 CHECK (horas_reales >= 0),
    duracion_parada_h   REAL NOT NULL DEFAULT 0 CHECK (duracion_parada_h >= 0),
    costo_mano_obra     REAL NOT NULL DEFAULT 0,
    costo_materiales    REAL NOT NULL DEFAULT 0,
    costo_servicios     REAL NOT NULL DEFAULT 0,
    costo_total         REAL NOT NULL DEFAULT 0,
    costo_plan          REAL,
    moneda              TEXT NOT NULL DEFAULT 'USD',
    responsable         TEXT,
    semana_programa     TEXT,                   -- semana ISO en que se programó (si aplica)
    semana_ejecucion    TEXT,                   -- semana ISO en que se ejecutó
    programada          TEXT NOT NULL DEFAULT 'N' CHECK (programada IN ('S', 'N')),
    es_backlog          TEXT NOT NULL DEFAULT 'N' CHECK (es_backlog IN ('S', 'N')),
    horas_restantes     REAL NOT NULL DEFAULT 0 CHECK (horas_restantes >= 0),
    parada_id           TEXT REFERENCES parada_planta(parada_id)
);
CREATE INDEX ix_orden_equipo ON orden(equnr);
CREATE INDEX ix_orden_aviso ON orden(qmnum);
CREATE INDEX ix_orden_estado ON orden(estado_sistema);
CREATE INDEX ix_orden_creacion ON orden(fecha_creacion);
CREATE INDEX ix_orden_backlog ON orden(es_backlog);
CREATE INDEX ix_orden_parada ON orden(parada_id);

DROP TABLE IF EXISTS operaciones;
CREATE TABLE operaciones (
    aufnr          TEXT NOT NULL REFERENCES orden(aufnr) ON DELETE CASCADE,
    aufpl          TEXT NOT NULL,               -- número de hoja de ruta
    aplzl          TEXT NOT NULL,               -- contador de operación
    vornr          TEXT NOT NULL,               -- número de operación (0010, 0020, ...)
    ltxa1          TEXT NOT NULL,               -- descripción de la operación
    steus          TEXT NOT NULL,               -- clase de control (clase de operación)
    arbeit_h       REAL NOT NULL CHECK (arbeit_h >= 0),   -- horas planificadas
    arbeit_ist_h   REAL NOT NULL DEFAULT 0 CHECK (arbeit_ist_h >= 0), -- horas reales
    werks          TEXT NOT NULL,
    kostl          TEXT NOT NULL,
    precio_hora    REAL NOT NULL,
    PRIMARY KEY (aufnr, aplzl)
);
CREATE INDEX ix_oper_aufpl ON operaciones(aufpl);

-- ----------------------------------------------------------------------------
-- Programa semanal (vista de planificación: una fila por orden programada)
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS programa_semanal;
CREATE TABLE programa_semanal (
    semana              TEXT NOT NULL,          -- '2026-W50'
    fecha_inicio_semana DATE NOT NULL,
    anio                INTEGER NOT NULL,
    semana_iso          INTEGER NOT NULL,
    aufnr               TEXT NOT NULL REFERENCES orden(aufnr),
    equnr               TEXT NOT NULL REFERENCES equipo(equnr),
    centro_coste        TEXT NOT NULL,
    tipo_mantenimiento  TEXT NOT NULL,
    prioridad           TEXT,
    dia_programado      INTEGER,
    fecha_programada    DATE NOT NULL,
    horas_plan          REAL NOT NULL,
    estado_programa     TEXT NOT NULL CHECK (estado_programa IN ('Ejecutada', 'Ejecutada fuera de plazo', 'No ejecutada')),
    fecha_ejecucion     DATE,
    causa_desviacion    TEXT,
    responsable         TEXT,
    PRIMARY KEY (semana, aufnr)
);
CREATE INDEX ix_prog_orden ON programa_semanal(aufnr);
CREATE INDEX ix_prog_equipo ON programa_semanal(equnr);
CREATE INDEX ix_prog_estado ON programa_semanal(estado_programa);

-- ----------------------------------------------------------------------------
-- Reservas de repuestos
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS reserva;
CREATE TABLE reserva (
    rsnum                TEXT NOT NULL,         -- número de reserva
    rspos                INTEGER NOT NULL,      -- posición
    aufnr                TEXT NOT NULL REFERENCES orden(aufnr),
    matnr                TEXT NOT NULL REFERENCES material(matnr),
    werks                TEXT NOT NULL,
    lgort                TEXT NOT NULL,
    cantidad             INTEGER NOT NULL CHECK (cantidad > 0),
    meins                TEXT NOT NULL,
    fecha_requerida      DATE NOT NULL,
    fecha_disponibilidad DATE,
    cobertura            TEXT NOT NULL CHECK (cobertura IN ('Cubierta', 'Parcial', 'Sin stock')),
    porcentaje_cubierto  REAL NOT NULL CHECK (porcentaje_cubierto BETWEEN 0 AND 100),
    costo_unitario       REAL NOT NULL,
    costo_total          REAL NOT NULL,
    es_critico           TEXT NOT NULL CHECK (es_critico IN ('S', 'N')),
    bloquea_ejecucion    TEXT NOT NULL CHECK (bloquea_ejecucion IN ('S', 'N')),
    estado_reserva       TEXT NOT NULL,
    demora_dias          INTEGER NOT NULL DEFAULT 0 CHECK (demora_dias >= 0),
    PRIMARY KEY (rsnum, rspos)
);
CREATE INDEX ix_reserva_aufnr ON reserva(aufnr);
CREATE INDEX ix_reserva_matnr ON reserva(matnr);

-- ----------------------------------------------------------------------------
-- Presupuesto OPEX / CAPEX
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS presupuesto;
CREATE TABLE presupuesto (
    anio                   INTEGER NOT NULL CHECK (anio BETWEEN 2025 AND 2027),
    mes                    INTEGER NOT NULL CHECK (mes BETWEEN 1 AND 12),
    centro_coste           TEXT NOT NULL,
    tipo_coste             TEXT NOT NULL CHECK (tipo_coste IN ('OPEX', 'CAPEX')),
    concepto               TEXT NOT NULL,
    monto_presupuestado_usd REAL NOT NULL CHECK (monto_presupuestado_usd >= 0),
    PRIMARY KEY (anio, mes, centro_coste, tipo_coste, concepto)
);

-- ----------------------------------------------------------------------------
-- Módulo de parada de planta: actividades (Gantt/CPM), materiales, recursos y riesgos
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS parada_actividad;
CREATE TABLE parada_actividad (
    parada_id          TEXT NOT NULL REFERENCES parada_planta(parada_id) ON DELETE CASCADE,
    actividad_id       TEXT NOT NULL,
    actividad          TEXT NOT NULL,
    fase               TEXT NOT NULL,
    area               TEXT NOT NULL,
    especialidad       TEXT NOT NULL,
    duracion_h         REAL NOT NULL CHECK (duracion_h > 0),
    predecesoras       TEXT,                    -- lista separada por comas (FS, sin rezago)
    recurso            TEXT NOT NULL,
    personal           INTEGER NOT NULL CHECK (personal > 0),
    costo_plan_usd     REAL NOT NULL,
    costo_real_usd     REAL,
    riesgo             TEXT,
    descripcion_riesgo TEXT,
    avance_pct         REAL NOT NULL DEFAULT 0 CHECK (avance_pct BETWEEN 0 AND 100),
    es_critica         TEXT NOT NULL CHECK (es_critica IN ('S', 'N')),
    holgura_h          REAL NOT NULL DEFAULT 0 CHECK (holgura_h >= 0),
    inicio_plan        DATETIME NOT NULL,
    fin_plan           DATETIME NOT NULL,
    inicio_real        DATETIME,
    fin_real           DATETIME,
    PRIMARY KEY (parada_id, actividad_id)
);

DROP TABLE IF EXISTS parada_material;
CREATE TABLE parada_material (
    parada_id            TEXT NOT NULL REFERENCES parada_planta(parada_id) ON DELETE CASCADE,
    actividad_id         TEXT NOT NULL,
    matnr                TEXT NOT NULL REFERENCES material(matnr),
    descripcion_material TEXT NOT NULL,
    cantidad             INTEGER NOT NULL CHECK (cantidad > 0),
    meins                TEXT NOT NULL,
    stock_actual         INTEGER NOT NULL,
    disponible           TEXT NOT NULL CHECK (disponible IN ('Sí', 'Parcial', 'No')),
    fecha_requerida      DATE NOT NULL,
    fecha_disponibilidad DATE,
    lead_time_dias       INTEGER NOT NULL,
    proveedor            TEXT,
    estado_entrega       TEXT,
    observacion          TEXT,
    precio_unitario_usd  REAL NOT NULL,
    costo_total_usd      REAL NOT NULL,
    PRIMARY KEY (parada_id, actividad_id, matnr)
);

DROP TABLE IF EXISTS parada_recurso;
CREATE TABLE parada_recurso (
    parada_id               TEXT NOT NULL REFERENCES parada_planta(parada_id) ON DELETE CASCADE,
    recurso                 TEXT NOT NULL,
    especialidad            TEXT NOT NULL,
    tipo                    TEXT NOT NULL CHECK (tipo IN ('Interno', 'Contratista')),
    personas                INTEGER NOT NULL,
    costo_hora_usd          REAL NOT NULL,
    horas_disponibles_turno REAL NOT NULL,
    dias_disponibles        INTEGER NOT NULL,
    horas_disponibles       REAL NOT NULL,
    horas_demandadas        REAL NOT NULL,
    horas_extra_requeridas  REAL NOT NULL DEFAULT 0,
    costo_total_usd         REAL NOT NULL,
    PRIMARY KEY (parada_id, recurso)
);

DROP TABLE IF EXISTS parada_riesgo;
CREATE TABLE parada_riesgo (
    riesgo_id     TEXT PRIMARY KEY,
    parada_id     TEXT NOT NULL REFERENCES parada_planta(parada_id) ON DELETE CASCADE,
    actividad_id  TEXT,
    riesgo        TEXT NOT NULL,
    categoria     TEXT NOT NULL,
    probabilidad  INTEGER NOT NULL CHECK (probabilidad BETWEEN 1 AND 5),
    impacto       INTEGER NOT NULL CHECK (impacto BETWEEN 1 AND 5),
    severidad     INTEGER NOT NULL CHECK (severidad = probabilidad * impacto),
    mitigacion    TEXT,
    responsable   TEXT,
    estado        TEXT NOT NULL
);

-- ----------------------------------------------------------------------------
-- Calendario y parámetros de gobierno del KPI
-- ----------------------------------------------------------------------------
DROP TABLE IF EXISTS calendario;
CREATE TABLE calendario (
    fecha          DATE PRIMARY KEY,
    anio           INTEGER NOT NULL,
    mes            INTEGER NOT NULL,
    nombre_mes     TEXT NOT NULL,
    anio_mes       TEXT NOT NULL,
    trimestre      INTEGER NOT NULL,
    semana_iso     INTEGER NOT NULL,
    anio_semana    INTEGER NOT NULL,
    dia_semana     INTEGER NOT NULL,            -- 1 = lunes ... 7 = domingo
    nombre_dia     TEXT NOT NULL,
    es_fin_semana  TEXT NOT NULL CHECK (es_fin_semana IN ('S', 'N')),
    es_dia_corte   TEXT NOT NULL CHECK (es_dia_corte IN ('S', 'N'))
);

DROP TABLE IF EXISTS parametros;
CREATE TABLE parametros (
    parametro    TEXT PRIMARY KEY,
    valor        TEXT NOT NULL,
    unidad       TEXT,
    descripcion  TEXT
);
