-- DataDoctor - PostgreSQL
-- 02_create_tables.sql

SET search_path TO datadoctor, public;

DROP TABLE IF EXISTS cleaning_actions CASCADE;
DROP TABLE IF EXISTS quality_reports CASCADE;
DROP TABLE IF EXISTS columns CASCADE;
DROP TABLE IF EXISTS datasets CASCADE;

CREATE TABLE datasets (
    dataset_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    dataset_name VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    file_format VARCHAR(20) NOT NULL,
    file_size_bytes BIGINT,
    source VARCHAR(500),
    producer VARCHAR(255),
    collection_date DATE,
    license VARCHAR(255),
    personal_data BOOLEAN NOT NULL DEFAULT FALSE,
    personal_data_fields JSONB NOT NULL DEFAULT '[]'::jsonb,
    limitations JSONB NOT NULL DEFAULT '[]'::jsonb,
    row_count_before INTEGER,
    row_count_after INTEGER,
    column_count INTEGER,
    imported_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE columns (
    column_id BIGSERIAL PRIMARY KEY,
    dataset_id UUID NOT NULL REFERENCES datasets(dataset_id) ON DELETE CASCADE,
    column_name VARCHAR(255) NOT NULL,
    detected_type VARCHAR(50),
    row_count INTEGER,
    missing_count INTEGER DEFAULT 0,
    missing_percent NUMERIC(7,2),
    unique_count INTEGER DEFAULT 0,
    duplicate_value_count INTEGER DEFAULT 0,
    is_personal_data BOOLEAN DEFAULT FALSE,
    profile JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE quality_reports (
    quality_report_id BIGSERIAL PRIMARY KEY,
    dataset_id UUID NOT NULL REFERENCES datasets(dataset_id) ON DELETE CASCADE,
    completeness NUMERIC(6,2) NOT NULL,
    uniqueness NUMERIC(6,2) NOT NULL,
    validity NUMERIC(6,2) NOT NULL,
    consistency NUMERIC(6,2) NOT NULL,
    uniformity NUMERIC(6,2) NOT NULL,
    timeliness NUMERIC(6,2) NOT NULL,
    global_score NUMERIC(6,2) NOT NULL,
    issues_count INTEGER DEFAULT 0,
    issues JSONB NOT NULL DEFAULT '[]'::jsonb,
    generated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE cleaning_actions (
    action_id BIGSERIAL PRIMARY KEY,
    dataset_id UUID NOT NULL REFERENCES datasets(dataset_id) ON DELETE CASCADE,
    action_date TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    column_name VARCHAR(255),
    problem VARCHAR(255) NOT NULL,
    affected_rows INTEGER NOT NULL DEFAULT 0,
    action VARCHAR(500) NOT NULL,
    reason TEXT
);

CREATE INDEX idx_columns_dataset ON columns(dataset_id);
CREATE INDEX idx_quality_dataset ON quality_reports(dataset_id);
CREATE INDEX idx_cleaning_dataset ON cleaning_actions(dataset_id);
CREATE INDEX idx_datasets_imported_at ON datasets(imported_at);
