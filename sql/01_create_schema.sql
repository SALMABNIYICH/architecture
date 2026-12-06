-- DataDoctor - PostgreSQL
-- 01_create_schema.sql

CREATE SCHEMA IF NOT EXISTS datadoctor;

SET search_path TO datadoctor, public;

CREATE EXTENSION IF NOT EXISTS pgcrypto;

COMMENT ON SCHEMA datadoctor IS 'Schéma de stockage des métadonnées, profils, qualité et opérations DataDoctor';
