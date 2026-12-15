CREATE TABLE constancias (
    id TEXT PRIMARY KEY CHECK (length(id) BETWEEN 1 AND 64),
    expediente_id TEXT NOT NULL REFERENCES expedientes(id),
    version_id INTEGER NOT NULL UNIQUE REFERENCES expediente_versiones(id),
    revision_id INTEGER NOT NULL REFERENCES expediente_firmas(id),
    actor_ref TEXT NOT NULL CHECK (length(actor_ref) BETWEEN 1 AND 64),
    clave_id TEXT NOT NULL REFERENCES expediente_claves(clave_id),
    documento TEXT NOT NULL,
    evidencia TEXT NOT NULL,
    emitida_utc TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'vigente' CHECK (estado IN ('vigente', 'reemplazada', 'anulada')),
    cerrada_utc TEXT,
    motivo_cierre TEXT CHECK (motivo_cierre IS NULL OR motivo_cierre IN ('titulo_emitido', 'correccion_expediente'))
);
