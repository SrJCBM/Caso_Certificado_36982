CREATE TABLE emision_autorizaciones_retiro (
    id INTEGER PRIMARY KEY,
    titulo_id INTEGER NOT NULL REFERENCES emision_titulos(id),
    titular_ref TEXT NOT NULL CHECK (length(titular_ref) BETWEEN 1 AND 64),
    delegado_ref TEXT NOT NULL CHECK (length(delegado_ref) BETWEEN 1 AND 64),
    delegado_nombre TEXT NOT NULL CHECK (length(delegado_nombre) BETWEEN 1 AND 160),
    estado TEXT NOT NULL DEFAULT 'vigente' CHECK (estado IN ('vigente', 'revocada', 'utilizada')),
    motivo_revocacion TEXT,
    creado_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    revocado_utc TEXT
);
