CREATE TABLE expediente_firmas (
    id INTEGER PRIMARY KEY,
    version_id INTEGER NOT NULL REFERENCES expediente_versiones(id),
    rol TEXT NOT NULL CHECK (rol IN ('carrera', 'secretaria', 'registro')),
    decision TEXT NOT NULL CHECK (decision IN ('cumple', 'conforme', 'aprobada', 'observada')),
    motivo TEXT CHECK (motivo IS NULL OR length(motivo) BETWEEN 1 AND 500),
    actor_ref TEXT NOT NULL CHECK (length(actor_ref) BETWEEN 1 AND 64),
    clave_id TEXT NOT NULL REFERENCES expediente_claves(clave_id),
    documento TEXT NOT NULL,
    evidencia TEXT NOT NULL,
    fecha_utc TEXT NOT NULL,
    UNIQUE (version_id, rol)
);
