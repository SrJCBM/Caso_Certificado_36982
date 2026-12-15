CREATE TABLE consulta_permisos (
    id INTEGER PRIMARY KEY,
    referencia_sha256 TEXT NOT NULL UNIQUE CHECK (length(referencia_sha256) = 64),
    codigo_publico TEXT NOT NULL REFERENCES consulta_documentos(codigo_publico),
    version INTEGER NOT NULL CHECK (version >= 1),
    titular_ref TEXT NOT NULL CHECK (length(titular_ref) BETWEEN 1 AND 64),
    creado_epoch INTEGER NOT NULL,
    expira_epoch INTEGER NOT NULL CHECK (expira_epoch > creado_epoch),
    estado TEXT NOT NULL DEFAULT 'disponible' CHECK (estado IN ('disponible', 'consumido', 'revocado')),
    cerrado_epoch INTEGER
);
