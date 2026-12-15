CREATE TABLE expediente_claves (
    clave_id TEXT PRIMARY KEY CHECK (length(clave_id) BETWEEN 1 AND 64),
    actor_ref TEXT NOT NULL CHECK (length(actor_ref) BETWEEN 1 AND 64),
    rol TEXT NOT NULL CHECK (rol IN ('carrera', 'secretaria', 'registro', 'ureg')),
    habilitada_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    retirada_utc TEXT
);
