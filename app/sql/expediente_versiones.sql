CREATE TABLE expediente_versiones (
    id INTEGER PRIMARY KEY,
    expediente_id TEXT NOT NULL REFERENCES expedientes(id),
    version INTEGER NOT NULL CHECK (version >= 1),
    contenido TEXT NOT NULL,
    huella_sha256 TEXT NOT NULL CHECK (length(huella_sha256) = 64),
    creado_por TEXT NOT NULL CHECK (length(creado_por) BETWEEN 1 AND 64),
    creado_utc TEXT NOT NULL,
    UNIQUE (expediente_id, version)
);
