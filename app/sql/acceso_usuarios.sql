CREATE TABLE usuarios (
    ref TEXT PRIMARY KEY CHECK (length(ref) BETWEEN 1 AND 64),
    usuario TEXT NOT NULL UNIQUE COLLATE NOCASE,
    rol TEXT NOT NULL,
    clave_id TEXT,
    clave_phc TEXT NOT NULL,
    activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
    totp_cifrado TEXT,
    totp_activo INTEGER NOT NULL DEFAULT 0 CHECK (totp_activo IN (0, 1)),
    totp_ultimo_paso INTEGER NOT NULL DEFAULT -1,
    clave_fallos INTEGER NOT NULL DEFAULT 0,
    totp_fallos INTEGER NOT NULL DEFAULT 0,
    bloqueado_hasta INTEGER NOT NULL DEFAULT 0,
    CHECK (totp_activo = 0 OR totp_cifrado IS NOT NULL)
);
