-- ============================================================================
-- PROYECTO: SISTEMA DE PRÉSTAMO DE EQUIPO AUDIOVISUAL
-- MOTOR: PostgreSQL
-- DESCRIPCIÓN: Script de creación de estructura, reglas de negocio, 
--              procedimientos, auditoría y seguridad.
-- ============================================================================

-- ----------------------------------------------------------------------------
-- FASE 1: EXTENSIONES DEL SISTEMA
-- ----------------------------------------------------------------------------
-- pgcrypto: Para cifrado AES-256 (Documentos e Incidencias)
CREATE EXTENSION IF NOT EXISTS pgcrypto;
-- dblink: Para transacciones autónomas (Log de errores)
CREATE EXTENSION IF NOT EXISTS dblink;
-- tablefunc: Para la función CROSSTAB (PIVOT)
CREATE EXTENSION IF NOT EXISTS tablefunc;

-- ----------------------------------------------------------------------------
-- FASE 2: CREACIÓN DE TABLAS Y RESTRICCIONES
-- ----------------------------------------------------------------------------

-- 1. Tabla Solicitantes
CREATE TABLE "Solicitantes" (
    "IdSolicitante" INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    "Nombre" VARCHAR(100) NOT NULL,
    "Correo" VARCHAR(150) NOT NULL UNIQUE,
    "Documento" BYTEA NOT NULL,
    CONSTRAINT chk_max_999_solicitantes CHECK ("IdSolicitante" <= 999)
);

-- 2. Tabla Categorias
CREATE TABLE "Categorias" (
    "IdCategoria" INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    "Nombre" VARCHAR(80) NOT NULL UNIQUE,
    CONSTRAINT chk_categorias_audiovisuales CHECK (
        "Nombre" IN ('Cámaras', 'Micrófonos', 'Equipos de Audio', 'Iluminación', 'Trípodes y Soportes', 'Cables y Adaptadores')
    ),
    CONSTRAINT chk_max_999_categorias CHECK ("IdCategoria" <= 999)
);

-- 3. Tabla Equipos
CREATE TABLE "Equipos" (
    "IdEquipo" INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    "IdCategoria" INT NOT NULL,
    "Inventario" VARCHAR(30) NOT NULL UNIQUE,
    "Estado" VARCHAR(20) NOT NULL DEFAULT 'Disponible',
    CONSTRAINT fk_equipo_categoria FOREIGN KEY ("IdCategoria") REFERENCES "Categorias"("IdCategoria") ON DELETE RESTRICT,
    CONSTRAINT chk_max_999_equipos CHECK ("IdEquipo" <= 999),
    CONSTRAINT chk_estado_equipo CHECK ("Estado" IN ('Disponible', 'Apartado', 'En uso', 'En revisión', 'Agotado'))
);

-- Secuencia para el inventario automático (INV-1000...)
CREATE SEQUENCE seq_inventario START WITH 1000;
ALTER TABLE "Equipos" ALTER COLUMN "Inventario" SET DEFAULT 'INV-' || nextval('seq_inventario');

-- 4. Tabla Reservas
CREATE TABLE "Reservas" (
    "IdReserva" INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    "Folio" BIGINT NOT NULL UNIQUE,
    "IdSolicitante" INT NOT NULL,
    "Inicio" TIMESTAMPTZ NOT NULL,
    "Fin" TIMESTAMPTZ NOT NULL,
    "Estado" VARCHAR(20) NOT NULL DEFAULT 'Pendiente',
    CONSTRAINT fk_reserva_solicitante FOREIGN KEY ("IdSolicitante") REFERENCES "Solicitantes"("IdSolicitante") ON DELETE RESTRICT,
    CONSTRAINT chk_max_999_reservas CHECK ("IdReserva" <= 999),
    CONSTRAINT chk_estado_reserva CHECK ("Estado" IN ('Pendiente', 'Confirmada', 'Cancelada', 'Completada')),
    CONSTRAINT chk_fin_posterior_inicio CHECK ("Fin" > "Inicio")
);

-- Secuencia para el folio de reserva
CREATE SEQUENCE seq_folio_reserva START WITH 1000;
ALTER TABLE "Reservas" ALTER COLUMN "Folio" SET DEFAULT nextval('seq_folio_reserva');

-- 5. Tabla DetalleReservas
CREATE TABLE "DetalleReservas" (
    "IdDetalle" INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    "IdReserva" INT NOT NULL,
    "IdEquipo" INT NOT NULL,
    CONSTRAINT fk_detalle_reserva FOREIGN KEY ("IdReserva") REFERENCES "Reservas"("IdReserva") ON DELETE CASCADE,
    CONSTRAINT fk_detalle_equipo FOREIGN KEY ("IdEquipo") REFERENCES "Equipos"("IdEquipo") ON DELETE RESTRICT
);

-- 6. Tabla Prestamos
CREATE TABLE "Prestamos" (
    "IdPrestamo" INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    "IdDetalle" INT NOT NULL UNIQUE,
    "Entrega" TIMESTAMPTZ NOT NULL,
    "Devolucion" TIMESTAMPTZ NULL,
    CONSTRAINT fk_prestamo_detalle FOREIGN KEY ("IdDetalle") REFERENCES "DetalleReservas"("IdDetalle") ON DELETE RESTRICT
);

-- 7. Tabla Incidencias
CREATE TABLE "Incidencias" (
    "IdIncidencia" INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    "IdPrestamo" INT NOT NULL,
    "Fecha" TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "Descripcion" BYTEA NOT NULL,
    CONSTRAINT fk_incidencia_prestamo FOREIGN KEY ("IdPrestamo") REFERENCES "Prestamos"("IdPrestamo") ON DELETE CASCADE
);

-- 8. Tabla DocumentosSolicitantes (Fragmentación Vertical)
CREATE TABLE "DocumentosSolicitantes" (
    "IdSolicitante" INT PRIMARY KEY,
    "Documento" BYTEA NOT NULL,
    CONSTRAINT fk_doc_solicitante FOREIGN KEY ("IdSolicitante") REFERENCES "Solicitantes"("IdSolicitante") ON DELETE CASCADE
);

-- ----------------------------------------------------------------------------
-- FASE 3: AUDITORÍA, TRIGGERS Y LOG DE ERRORES
-- ----------------------------------------------------------------------------

-- Tablas de Auditoría
CREATE TABLE aud_solicitantes (id_aud SERIAL PRIMARY KEY, op VARCHAR(10), usuario VARCHAR(50) DEFAULT current_user, fecha TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP, datos_old JSONB, datos_new JSONB);
CREATE TABLE aud_categorias (id_aud SERIAL PRIMARY KEY, op VARCHAR(10), usuario VARCHAR(50) DEFAULT current_user, fecha TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP, datos_old JSONB, datos_new JSONB);
CREATE TABLE aud_equipos (id_aud SERIAL PRIMARY KEY, op VARCHAR(10), usuario VARCHAR(50) DEFAULT current_user, fecha TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP, datos_old JSONB, datos_new JSONB);
CREATE TABLE aud_reservas (id_aud SERIAL PRIMARY KEY, op VARCHAR(10), usuario VARCHAR(50) DEFAULT current_user, fecha TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP, datos_old JSONB, datos_new JSONB);
CREATE TABLE aud_prestamos (id_aud SERIAL PRIMARY KEY, op VARCHAR(10), usuario VARCHAR(50) DEFAULT current_user, fecha TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP, datos_old JSONB, datos_new JSONB);

-- Tabla de Log de Errores
CREATE TABLE log_errores (
    id_log SERIAL PRIMARY KEY,
    fecha TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    usuario VARCHAR(50) DEFAULT current_user,
    procedimiento VARCHAR(100),
    mensaje_error TEXT
);

-- Función Genérica de Auditoría
CREATE OR REPLACE FUNCTION fn_auditoria_generica()
RETURNS TRIGGER AS $$
DECLARE
    v_tabla_aud TEXT;
BEGIN
    v_tabla_aud := 'aud_' || lower(TG_TABLE_NAME);
    IF (TG_OP = 'DELETE') THEN
        EXECUTE format('INSERT INTO %I (op, datos_old) VALUES ($1, $2)', v_tabla_aud) USING 'DELETE', to_jsonb(OLD);
        RETURN OLD;
    ELSIF (TG_OP = 'UPDATE') THEN
        EXECUTE format('INSERT INTO %I (op, datos_old, datos_new) VALUES ($1, $2, $3)', v_tabla_aud) USING 'UPDATE', to_jsonb(OLD), to_jsonb(NEW);
        RETURN NEW;
    ELSIF (TG_OP = 'INSERT') THEN
        EXECUTE format('INSERT INTO %I (op, datos_new) VALUES ($1, $2)', v_tabla_aud) USING 'INSERT', to_jsonb(NEW);
        RETURN NEW;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

-- Asociación de Triggers de Auditoría
CREATE TRIGGER trg_aud_solicitantes AFTER INSERT OR UPDATE OR DELETE ON "Solicitantes" FOR EACH ROW EXECUTE FUNCTION fn_auditoria_generica();
CREATE TRIGGER trg_aud_categorias AFTER INSERT OR UPDATE OR DELETE ON "Categorias" FOR EACH ROW EXECUTE FUNCTION fn_auditoria_generica();
CREATE TRIGGER trg_aud_equipos AFTER INSERT OR UPDATE OR DELETE ON "Equipos" FOR EACH ROW EXECUTE FUNCTION fn_auditoria_generica();
CREATE TRIGGER trg_aud_reservas AFTER INSERT OR UPDATE OR DELETE ON "Reservas" FOR EACH ROW EXECUTE FUNCTION fn_auditoria_generica();
CREATE TRIGGER trg_aud_prestamos AFTER INSERT OR UPDATE OR DELETE ON "Prestamos" FOR EACH ROW EXECUTE FUNCTION fn_auditoria_generica();

-- Trigger para cambiar estado del equipo al reservar (Pasa a 'Apartado')
CREATE OR REPLACE FUNCTION fn_cambiar_estado_al_reservar()
RETURNS TRIGGER AS $$
BEGIN
    UPDATE "Equipos" SET "Estado" = 'Apartado' WHERE "IdEquipo" = NEW."IdEquipo";
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_reserva_aparta_equipo
AFTER INSERT ON "DetalleReservas"
FOR EACH ROW EXECUTE FUNCTION fn_cambiar_estado_al_reservar();

-- ----------------------------------------------------------------------------
-- FASE 4: CIFRADO AES-256
-- ----------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION encriptar_dato(p_texto TEXT, p_clave TEXT)
RETURNS BYTEA AS $$
BEGIN
    RETURN pgp_sym_encrypt(p_texto, p_clave, 'cipher-algo=aes256');
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION desencriptar_dato(p_dato BYTEA, p_clave TEXT)
RETURNS TEXT AS $$
BEGIN
    RETURN pgp_sym_decrypt(p_dato, p_clave);
END;
$$ LANGUAGE plpgsql;

-- ----------------------------------------------------------------------------
-- FASE 5: PROCEDIMIENTOS ALMACENADOS (Lógica de Negocio)
-- ----------------------------------------------------------------------------

-- Procedimiento: Crear Reserva
CREATE OR REPLACE PROCEDURE sp_crear_reserva(
    p_id_solicitante INT,
    p_id_equipo INT,
    p_inicio TIMESTAMPTZ,
    p_fin TIMESTAMPTZ
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_folio BIGINT;
    v_id_reserva INT;
    v_conflicto INT;
BEGIN
    IF p_inicio < CURRENT_TIMESTAMP THEN
        RAISE EXCEPTION 'Error: No se pueden crear reservas con fecha de inicio en el pasado.';
    END IF;
    IF p_fin <= p_inicio THEN
        RAISE EXCEPTION 'Error: El fin de la reserva debe ser posterior al inicio.';
    END IF;

    PERFORM "IdEquipo" FROM "Equipos" WHERE "IdEquipo" = p_id_equipo FOR UPDATE;
    
    SELECT COUNT(*) INTO v_conflicto
    FROM "Reservas" r
    JOIN "DetalleReservas" dr ON r."IdReserva" = dr."IdReserva"
    WHERE dr."IdEquipo" = p_id_equipo
      AND r."Estado" = 'Confirmada'
      AND (p_inicio < r."Fin" AND p_fin > r."Inicio");

    IF v_conflicto > 0 THEN
        RAISE EXCEPTION 'Conflicto: El equipo ya esta reservado en ese horario.';
    END IF;

    v_folio := nextval('seq_folio_reserva');

    INSERT INTO "Reservas" ("Folio", "IdSolicitante", "Inicio", "Fin", "Estado")
    VALUES (v_folio, p_id_solicitante, p_inicio, p_fin, 'Confirmada')
    RETURNING "IdReserva" INTO v_id_reserva;

    INSERT INTO "DetalleReservas" ("IdReserva", "IdEquipo")
    VALUES (v_id_reserva, p_id_equipo);

    RAISE NOTICE 'Exito: Reserva creada con folio %', v_folio;
EXCEPTION
    WHEN OTHERS THEN
        PERFORM dblink_exec(
            'dbname=prestamosaudiovisuales user=proyectobd password=24123214',
            format('INSERT INTO log_errores (procedimiento, mensaje_error) VALUES (%L, %L)', 'sp_crear_reserva', SQLERRM)
        );
        RAISE EXCEPTION 'Error en la transaccion: %', SQLERRM;
END;
$$;

-- Procedimiento: Entregar Equipo
CREATE OR REPLACE PROCEDURE sp_entregar_equipo(
    p_id_detalle INT
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_estado_reserva VARCHAR(20);
    v_id_equipo INT;
BEGIN
    SELECT r."Estado", dr."IdEquipo" INTO v_estado_reserva, v_id_equipo
    FROM "DetalleReservas" dr
    JOIN "Reservas" r ON dr."IdReserva" = r."IdReserva"
    WHERE dr."IdDetalle" = p_id_detalle;

    IF v_estado_reserva != 'Confirmada' THEN
        RAISE EXCEPTION 'Error: Solo se pueden entregar equipos de reservas en estado Confirmada.';
    END IF;
    IF EXISTS (SELECT 1 FROM "Prestamos" WHERE "IdDetalle" = p_id_detalle) THEN
        RAISE EXCEPTION 'Error: Este equipo ya fue entregado previamente.';
    END IF;

    INSERT INTO "Prestamos" ("IdDetalle", "Entrega") VALUES (p_id_detalle, CURRENT_TIMESTAMP);
    UPDATE "Equipos" SET "Estado" = 'En uso' WHERE "IdEquipo" = v_id_equipo;
    RAISE NOTICE 'Exito: Equipo entregado y en uso.';
EXCEPTION
    WHEN OTHERS THEN
        PERFORM dblink_exec(
            'dbname=prestamosaudiovisuales user=proyectobd password=24123214',
            format('INSERT INTO log_errores (procedimiento, mensaje_error) VALUES (%L, %L)', 'sp_entregar_equipo', SQLERRM)
        );
        RAISE EXCEPTION 'Error al entregar: %', SQLERRM;
END;
$$;

-- Procedimiento: Registrar Devolución
CREATE OR REPLACE PROCEDURE sp_registrar_devolucion(
    p_id_prestamo INT,
    p_descripcion_incidencia TEXT DEFAULT NULL
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_id_equipo INT;
BEGIN
    UPDATE "Prestamos" SET "Devolucion" = CURRENT_TIMESTAMP
    WHERE "IdPrestamo" = p_id_prestamo AND "Devolucion" IS NULL;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Error: El prestamo no existe o ya fue devuelto.';
    END IF;

    SELECT dr."IdEquipo" INTO v_id_equipo
    FROM "Prestamos" p
    JOIN "DetalleReservas" dr ON p."IdDetalle" = dr."IdDetalle"
    WHERE p."IdPrestamo" = p_id_prestamo;

    IF p_descripcion_incidencia IS NOT NULL THEN
        INSERT INTO "Incidencias" ("IdPrestamo", "Fecha", "Descripcion")
        VALUES (p_id_prestamo, CURRENT_TIMESTAMP, convert_to(p_descripcion_incidencia, 'UTF8'));
        UPDATE "Equipos" SET "Estado" = 'En revisión' WHERE "IdEquipo" = v_id_equipo;
        RAISE NOTICE 'Devolucion registrada CON incidencia. Equipo en revision.';
    ELSE
        UPDATE "Equipos" SET "Estado" = 'Disponible' WHERE "IdEquipo" = v_id_equipo;
        RAISE NOTICE 'Devolucion registrada SIN incidencia. Equipo disponible.';
    END IF;
END;
$$;

-- ----------------------------------------------------------------------------
-- FASE 6: VISTAS Y CONSULTAS AVANZADAS
-- ----------------------------------------------------------------------------

-- Vista: Ranking con DENSE_RANK
CREATE OR REPLACE VIEW vw_ranking_categorias AS
SELECT 
    c."Nombre" AS Categoria,
    COUNT(p."IdPrestamo") AS Total_Prestamos,
    DENSE_RANK() OVER (ORDER BY COUNT(p."IdPrestamo") DESC) AS Ranking
FROM "Categorias" c
JOIN "Equipos" e ON c."IdCategoria" = e."IdCategoria"
JOIN "DetalleReservas" dr ON e."IdEquipo" = dr."IdEquipo"
JOIN "Prestamos" p ON dr."IdDetalle" = p."IdDetalle"
GROUP BY c."Nombre";

-- Vista: Clasificación con CASE
CREATE OR REPLACE VIEW vw_clasificacion_devoluciones AS
SELECT 
    r."Folio",
    p."Devolucion",
    r."Fin" AS Fin_Programado,
    CASE 
        WHEN p."Devolucion" < r."Fin" THEN 'Anticipada'
        WHEN p."Devolucion" = r."Fin" THEN 'A tiempo'
        WHEN p."Devolucion" > r."Fin" THEN 'Con retraso'
        ELSE 'No devuelto'
    END AS Clasificacion
FROM "Prestamos" p
JOIN "DetalleReservas" dr ON p."IdDetalle" = dr."IdDetalle"
JOIN "Reservas" r ON dr."IdReserva" = r."IdReserva";

-- Nota: La consulta del PIVOT (CROSSTAB) se ejecuta directamente en Django 
-- para obtener los resultados dinámicos en el front-end.

-- ----------------------------------------------------------------------------
-- FASE 7: ÍNDICES Y PERMISOS
-- ----------------------------------------------------------------------------

-- Índices para optimización
CREATE INDEX idx_solicitantes_correo ON "Solicitantes" ("Correo");
CREATE INDEX idx_detalle_equipo_fechas ON "DetalleReservas" ("IdEquipo");
CREATE INDEX idx_reservas_fechas ON "Reservas" ("Inicio", "Fin") WHERE "Estado" = 'Confirmada';

-- Permisos para el usuario de Django
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO proyectobd;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO proyectobd;