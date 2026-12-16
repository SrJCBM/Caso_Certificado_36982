CREATE TABLE codigos_recuperacion (
    codigo_sha256 TEXT PRIMARY KEY CHECK (length(codigo_sha256) = 64),
    usuario_ref TEXT NOT NULL REFERENCES usuarios(ref)
);
