CREATE TABLE sesiones (
    token_sha256 TEXT PRIMARY KEY CHECK (length(token_sha256) = 64),
    usuario_ref TEXT NOT NULL REFERENCES usuarios(ref),
    nivel TEXT NOT NULL CHECK (nivel IN ('parcial', 'completa')),
    creada_epoch INTEGER NOT NULL,
    uso_epoch INTEGER NOT NULL
);
