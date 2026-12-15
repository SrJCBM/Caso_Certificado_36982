CREATE TABLE emision_alertas (
    id INTEGER PRIMARY KEY,
    tipo TEXT NOT NULL CHECK (tipo IN ('sniese_ajeno', 'sniese_alterado', 'sniese_faltante', 'retiro_bloqueado', 'firma_invalida')),
    expediente_id TEXT REFERENCES expedientes(id),
    lote_id INTEGER REFERENCES emision_lotes(id),
    detalle TEXT NOT NULL CHECK (length(detalle) BETWEEN 1 AND 300),
    registrado_por TEXT NOT NULL CHECK (length(registrado_por) BETWEEN 1 AND 64),
    creado_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
