CREATE TABLE emision_lote_items (
    id INTEGER PRIMARY KEY,
    lote_id INTEGER NOT NULL REFERENCES emision_lotes(id),
    expediente_id TEXT NOT NULL REFERENCES expedientes(id),
    version INTEGER NOT NULL CHECK (version >= 1),
    resolucion_id INTEGER NOT NULL REFERENCES emision_resoluciones(id),
    numero_registro_sniese TEXT,
    sniese_evento_id TEXT UNIQUE,
    estado_conciliacion TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado_conciliacion IN ('pendiente', 'conciliado', 'rechazado', 'discrepancia')),
    detalle_conciliacion TEXT,
    UNIQUE (lote_id, expediente_id, version)
);
