CREATE TABLE emision_firmas (
    id INTEGER PRIMARY KEY,
    tipo_documento TEXT NOT NULL CHECK (tipo_documento IN ('acta', 'resolucion', 'lote', 'titulo_legalizacion')),
    documento_id INTEGER NOT NULL,
    expediente_id TEXT REFERENCES expedientes(id),
    version INTEGER NOT NULL CHECK (version >= 1),
    etapa TEXT NOT NULL CHECK (length(etapa) BETWEEN 1 AND 64),
    firmante_ref TEXT NOT NULL CHECK (length(firmante_ref) BETWEEN 1 AND 64),
    rol TEXT NOT NULL CHECK (length(rol) BETWEEN 1 AND 64),
    clave_id TEXT NOT NULL CHECK (length(clave_id) BETWEEN 1 AND 64),
    payload_json TEXT NOT NULL,
    evidencia_json TEXT NOT NULL,
    firmado_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (tipo_documento, documento_id, etapa)
);
