CREATE TABLE IF NOT EXISTS clubes (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    descripcion TEXT,
    horario VARCHAR(150),
    lugar VARCHAR(150),
    contacto VARCHAR(150)
);

--faltaria por crear tabla clubes_miembros
CREATE TABLE IF NOT EXISTS clubes_miembros (
    id SERIAL PRIMARY KEY,
    usuario_id INTEGER NOT NULL CHECK (usuario_id > 0),
    club_id INTEGER NOT NULL REFERENCES clubes(id),
    fecha_inscripcion TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (usuario_id, club_id)
);
