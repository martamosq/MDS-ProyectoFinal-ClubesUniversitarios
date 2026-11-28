CREATE TABLE IF NOT EXISTS clubes (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    descripcion TEXT,
    horario VARCHAR(150),
    lugar VARCHAR(150),
    contacto VARCHAR(150)
);

--faltaria por crear tabla clubes_miembros