CREATE TABLE emision_actas (
    id INTEGER PRIMARY KEY,
    expediente_id TEXT NOT NULL REFERENCES expedientes(id),
    version INTEGER NOT NULL CHECK (version >= 1),
    titular_ref TEXT NOT NULL CHECK (length(titular_ref) BETWEEN 1 AND 64),
    nombre_titular TEXT NOT NULL CHECK (length(nombre_titular) BETWEEN 1 AND 160),
    programa TEXT NOT NULL CHECK (length(programa) BETWEEN 1 AND 160),
    expediente_sha256 TEXT NOT NULL CHECK (length(expediente_sha256) = 64),
    fecha_expediente_completo TEXT NOT NULL CHECK (length(fecha_expediente_completo) >= 10),
    elaborado_por TEXT NOT NULL CHECK (length(elaborado_por) BETWEEN 1 AND 64),
    estado TEXT NOT NULL DEFAULT 'pendiente_firmas' CHECK (estado IN ('pendiente_firmas', 'emitida', 'invalidada')),
    fecha_emision_utc TEXT,
    creado_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (expediente_id, version)
);
