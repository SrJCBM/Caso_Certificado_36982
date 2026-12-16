CREATE TABLE emision_lotes (
    id INTEGER PRIMARY KEY,
    codigo_lote TEXT NOT NULL UNIQUE CHECK (length(codigo_lote) BETWEEN 6 AND 64),
    preparado_por TEXT NOT NULL CHECK (length(preparado_por) BETWEEN 1 AND 64),
    autorizado_por TEXT CHECK (autorizado_por IS NULL OR length(autorizado_por) BETWEEN 1 AND 64),
    cargado_por TEXT CHECK (cargado_por IS NULL OR length(cargado_por) BETWEEN 1 AND 64),
    archivo_contenido TEXT NOT NULL,
    archivo_sha256 TEXT NOT NULL CHECK (length(archivo_sha256) = 64),
    estado TEXT NOT NULL DEFAULT 'preparado' CHECK (estado IN ('preparado', 'autorizado', 'devuelto', 'cargado', 'rechazado', 'conciliado', 'con_discrepancia')),
    motivo_estado TEXT,
    intentos_carga INTEGER NOT NULL DEFAULT 0,
    creado_utc TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    autorizado_utc TEXT,
    cargado_utc TEXT,
    CHECK (autorizado_por IS NULL OR autorizado_por <> preparado_por),
    CHECK (cargado_por IS NULL OR autorizado_por IS NULL OR cargado_por <> autorizado_por)
);
