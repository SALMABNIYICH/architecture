-- DataDoctor - PostgreSQL
-- 04_quality_queries.sql

SET search_path TO datadoctor, public;

-- 1. Vue générale des datasets
SELECT
    dataset_id,
    dataset_name,
    original_filename,
    row_count_before,
    row_count_after,
    column_count,
    personal_data,
    imported_at
FROM datasets
ORDER BY imported_at DESC;

-- 2. Score global par dataset
SELECT
    d.dataset_name,
    q.completeness,
    q.uniqueness,
    q.validity,
    q.consistency,
    q.uniformity,
    q.timeliness,
    q.global_score,
    q.issues_count
FROM datasets d
JOIN quality_reports q ON q.dataset_id = d.dataset_id
ORDER BY q.global_score DESC;

-- 3. Colonnes avec valeurs manquantes
SELECT
    d.dataset_name,
    c.column_name,
    c.missing_count,
    c.missing_percent
FROM columns c
JOIN datasets d ON d.dataset_id = c.dataset_id
WHERE c.missing_count > 0
ORDER BY c.missing_percent DESC;

-- 4. Colonnes contenant des données personnelles
SELECT
    d.dataset_name,
    c.column_name,
    c.is_personal_data
FROM columns c
JOIN datasets d ON d.dataset_id = c.dataset_id
WHERE c.is_personal_data = TRUE
ORDER BY d.dataset_name, c.column_name;

-- 5. Historique du nettoyage
SELECT
    d.dataset_name,
    ca.action_date,
    ca.column_name,
    ca.problem,
    ca.affected_rows,
    ca.action,
    ca.reason
FROM cleaning_actions ca
JOIN datasets d ON d.dataset_id = ca.dataset_id
ORDER BY ca.action_date DESC;

-- 6. Datasets nécessitant une attention
SELECT
    d.dataset_name,
    q.global_score,
    q.issues_count
FROM datasets d
JOIN quality_reports q ON q.dataset_id = d.dataset_id
WHERE q.global_score < 90 OR q.issues_count > 0
ORDER BY q.global_score ASC;
