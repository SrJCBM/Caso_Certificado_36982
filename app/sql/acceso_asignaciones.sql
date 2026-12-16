CREATE TABLE asignaciones (
    usuario_ref TEXT NOT NULL REFERENCES usuarios(ref),
    expediente_id TEXT NOT NULL REFERENCES expedientes(id),
    vence_epoch INTEGER,
    PRIMARY KEY (usuario_ref, expediente_id)
);
