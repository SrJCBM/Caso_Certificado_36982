CREATE TABLE emision_entregas (
    id INTEGER PRIMARY KEY,
    titulo_id INTEGER NOT NULL UNIQUE REFERENCES emision_titulos(id),
    expediente_id TEXT NOT NULL REFERENCES expedientes(id),
    punto_entrega TEXT NOT NULL CHECK (punto_entrega IN ('matriz')),
    modalidad TEXT NOT NULL CHECK (modalidad IN ('personal', 'delegado')),
    receptor_ref TEXT NOT NULL CHECK (length(receptor_ref) BETWEEN 1 AND 64),
    autorizacion_id INTEGER REFERENCES emision_autorizaciones_retiro(id),
    cotejo_resultado TEXT NOT NULL CHECK (cotejo_resultado = 'conforme'),
    operador_ref TEXT NOT NULL CHECK (length(operador_ref) BETWEEN 1 AND 64),
    entregado_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
