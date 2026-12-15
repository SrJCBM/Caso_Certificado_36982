CREATE TABLE emision_resoluciones (
    id INTEGER PRIMARY KEY,
    codigo_resolucion TEXT NOT NULL UNIQUE CHECK (length(codigo_resolucion) BETWEEN 6 AND 64),
    expediente_id TEXT NOT NULL REFERENCES expedientes(id),
    version INTEGER NOT NULL CHECK (version >= 1),
    acta_id INTEGER NOT NULL REFERENCES emision_actas(id),
    autorizado_por TEXT NOT NULL CHECK (length(autorizado_por) BETWEEN 1 AND 64),
    estado TEXT NOT NULL DEFAULT 'vigente' CHECK (estado IN ('vigente', 'invalidada')),
    emitido_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (expediente_id, version)
);
