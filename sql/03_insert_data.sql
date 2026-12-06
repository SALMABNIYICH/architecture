-- DataDoctor - PostgreSQL
-- 03_insert_data.sql
-- Exemples d'insertion de métadonnées et résultats.
-- Les données brutes restent dans les CSV ; PostgreSQL stocke le référentiel
-- Data Quality et les journaux.

SET search_path TO datadoctor, public;

-- Exemple dataset
INSERT INTO datasets (
    dataset_name, original_filename, file_format, file_size_bytes,
    source, producer, collection_date, license,
    personal_data, personal_data_fields, limitations,
    row_count_before, row_count_after, column_count
)
VALUES (
    'clients',
    'clients.csv',
    'CSV',
    NULL,
    'Données synthétiques générées pour le projet DataDoctor',
    'Équipe DataDoctor',
    DATE '2026-04-20',
    'Projet pédagogique - usage interne',
    TRUE,
    '["prenom","nom","email","telephone","ville","age"]'::jsonb,
    '["Données fictives","Anomalies volontairement introduites"]'::jsonb,
    21,
    NULL,
    8
)
ON CONFLICT DO NOTHING;

-- Exemple de rapport de qualité
INSERT INTO quality_reports (
    dataset_id, completeness, uniqueness, validity,
    consistency, uniformity, timeliness,
    global_score, issues_count, issues
)
SELECT
    dataset_id,
    95.00, 95.24, 91.00,
    96.00, 94.00, 100.00,
    95.04, 4,
    '[
      {"type":"missing","column":"ville","count":1},
      {"type":"invalid_email","column":"email","count":1},
      {"type":"impossible_value","column":"age","count":1},
      {"type":"duplicate_row","count":1}
    ]'::jsonb
FROM datasets
WHERE dataset_name = 'clients'
ORDER BY imported_at DESC
LIMIT 1;
