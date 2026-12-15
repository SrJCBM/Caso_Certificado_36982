CREATE TABLE consulta_documentos (
    codigo_publico TEXT PRIMARY KEY CHECK (length(codigo_publico) BETWEEN 16 AND 64),
    tipo TEXT NOT NULL CHECK (tipo IN ('constancia', 'titulo')),
    documento_ref TEXT NOT NULL CHECK (length(documento_ref) BETWEEN 1 AND 64),
    expediente_id TEXT NOT NULL REFERENCES expedientes(id),
    creado_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (tipo, documento_ref)
);
