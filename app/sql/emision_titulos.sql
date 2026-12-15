CREATE TABLE emision_titulos (
    id INTEGER PRIMARY KEY,
    documento_ref TEXT NOT NULL UNIQUE CHECK (length(documento_ref) BETWEEN 4 AND 64),
    expediente_id TEXT NOT NULL REFERENCES expedientes(id),
    version INTEGER NOT NULL CHECK (version >= 1),
    resolucion_id INTEGER NOT NULL REFERENCES emision_resoluciones(id),
    lote_item_id INTEGER NOT NULL REFERENCES emision_lote_items(id),
    titular_ref TEXT NOT NULL CHECK (length(titular_ref) BETWEEN 1 AND 64),
    nombre_titular TEXT NOT NULL CHECK (length(nombre_titular) BETWEEN 1 AND 160),
    programa TEXT NOT NULL CHECK (length(programa) BETWEEN 1 AND 160),
    estado TEXT NOT NULL DEFAULT 'en_tramite' CHECK (estado IN ('en_tramite', 'en_legalizacion', 'emitido', 'disponible_matriz', 'entregado', 'anulado')),
    en_custodia_matriz INTEGER NOT NULL DEFAULT 0 CHECK (en_custodia_matriz IN (0, 1)),
    aviso_disponible_utc TEXT,
    emitido_utc TEXT,
    creado_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (expediente_id, version)
);
