CREATE TABLE emision_traspasos (
    id INTEGER PRIMARY KEY,
    titulo_id INTEGER NOT NULL REFERENCES emision_titulos(id),
    etapa TEXT NOT NULL CHECK (etapa IN ('registro', 'secretaria_general', 'vicerrectorado', 'rectorado', 'custodia_matriz')),
    responsable_ref TEXT NOT NULL CHECK (length(responsable_ref) BETWEEN 1 AND 64),
    recibido_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    observacion TEXT,
    UNIQUE (titulo_id, etapa)
);
