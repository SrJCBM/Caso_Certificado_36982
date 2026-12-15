CREATE TABLE auditoria (
    id INTEGER PRIMARY KEY,
    actor_ref TEXT NOT NULL CHECK (length(actor_ref) BETWEEN 1 AND 64),
    accion TEXT NOT NULL CHECK (length(accion) BETWEEN 1 AND 64),
    expediente_id TEXT REFERENCES expedientes(id),
    resultado TEXT NOT NULL CHECK (resultado IN ('exito', 'denegado', 'error')),
    fecha_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
