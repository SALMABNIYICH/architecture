"""Accès PostgreSQL pour DataDoctor."""

from __future__ import annotations

import json
import os
from typing import Any

import psycopg2
from psycopg2.extras import Json


def get_connection():
    """Crée une connexion PostgreSQL à partir des variables d'environnement."""
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "datadoctor"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD", "postgres"),
    )


def test_connection() -> tuple[bool, str]:
    """Teste la connexion et retourne un message lisible."""
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT version();")
                version = cur.fetchone()[0]
        return True, f"Connexion PostgreSQL OK : {version}"
    except Exception as exc:
        return False, f"Connexion PostgreSQL échouée : {exc}"


def insert_dataset(
    metadata: dict[str, Any],
    profile: dict[str, Any],
    quality: dict[str, Any],
) -> str:
    """Insère dataset + colonnes + rapport qualité."""
    sql_dataset = """
        INSERT INTO datadoctor.datasets (
            dataset_name,
            original_filename,
            file_format,
            file_size_bytes,
            source,
            producer,
            collection_date,
            license,
            personal_data,
            personal_data_fields,
            limitations,
            row_count_before,
            row_count_after,
            column_count
        )
        VALUES (
            %(dataset_name)s,
            %(original_filename)s,
            %(file_format)s,
            %(file_size_bytes)s,
            %(source)s,
            %(producer)s,
            %(collection_date)s,
            %(license)s,
            %(personal_data)s,
            %(personal_data_fields)s,
            %(limitations)s,
            %(row_count_before)s,
            %(row_count_after)s,
            %(column_count)s
        )
        RETURNING dataset_id;
    """

    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    sql_dataset,
                    {
                        "dataset_name": metadata.get(
                            "dataset_name",
                            metadata.get("filename", "dataset")
                            .rsplit(".", 1)[0],
                        ),
                        "original_filename": metadata.get("filename", ""),
                        "file_format": metadata.get("format", ""),
                        "file_size_bytes": metadata.get("size_bytes"),
                        "source": metadata.get("source", ""),
                        "producer": metadata.get("producer", ""),
                        "collection_date": metadata.get("collection_date"),
                        "license": metadata.get("license", ""),
                        "personal_data": bool(
                            quality.get("personal_data_columns")
                        ),
                        "personal_data_fields": Json(
                            quality.get("personal_data_columns", [])
                        ),
                        "limitations": Json(metadata.get("limitations", [])),
                        "row_count_before": profile.get("rows"),
                        "row_count_after": metadata.get("row_count_after"),
                        "column_count": profile.get("columns"),
                    },
                )

                dataset_id = str(cur.fetchone()[0])

                for column in profile.get("columns_profile", []):
                    cur.execute(
                        """
                        INSERT INTO datadoctor.columns (
                            dataset_id,
                            column_name,
                            detected_type,
                            row_count,
                            missing_count,
                            missing_percent,
                            unique_count,
                            duplicate_value_count,
                            is_personal_data,
                            profile
                        )
                        VALUES (
                            %s,%s,%s,%s,%s,%s,%s,%s,%s,%s
                        );
                        """,
                        (
                            dataset_id,
                            column["name"],
                            column["detected_type"],
                            column["row_count"],
                            column["missing_count"],
                            column["missing_percent"],
                            column["unique_count"],
                            column["duplicate_value_count"],
                            column["name"]
                            in quality.get("personal_data_columns", []),
                            Json(column),
                        ),
                    )

                cur.execute(
                    """
                    INSERT INTO datadoctor.quality_reports (
                        dataset_id,
                        completeness,
                        uniqueness,
                        validity,
                        consistency,
                        uniformity,
                        timeliness,
                        global_score,
                        issues_count,
                        issues
                    )
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s);
                    """,
                    (
                        dataset_id,
                        quality["completeness"],
                        quality["uniqueness"],
                        quality["validity"],
                        quality["consistency"],
                        quality["uniformity"],
                        quality["timeliness"],
                        quality["global_score"],
                        quality["issues_count"],
                        Json(quality.get("issues", [])),
                    ),
                )

        return dataset_id

    except Exception as exc:
        raise RuntimeError(
            f"Erreur lors de l'enregistrement PostgreSQL : {exc}"
        ) from exc


def insert_cleaning_actions(
    dataset_id: str,
    journal: list[dict[str, Any]],
) -> int:
    """Insère le journal de nettoyage."""
    if not journal:
        return 0

    sql = """
        INSERT INTO datadoctor.cleaning_actions (
            dataset_id,
            action_date,
            column_name,
            problem,
            affected_rows,
            action,
            reason
        )
        VALUES (
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s
        );
    """

    inserted = 0

    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                for item in journal:
                    cur.execute(
                        sql,
                        (
                            dataset_id,
                            item.get("date"),
                            item.get("column"),
                            item.get("problem"),
                            item.get("affected_rows", 0),
                            item.get("action"),
                            item.get("reason"),
                        ),
                    )
                    inserted += 1

        return inserted

    except Exception as exc:
        raise RuntimeError(
            f"Erreur lors de l'enregistrement du journal PostgreSQL : {exc}"
        ) from exc


def save_cleaned_row_count(
    dataset_id: str,
    row_count_after: int,
) -> None:
    """Met à jour le nombre de lignes après nettoyage."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE datadoctor.datasets
                SET row_count_after = %s
                WHERE dataset_id = %s;
                """,
                (row_count_after, dataset_id),
            )


def fetch_quality_summary() -> list[tuple]:
    """Retourne les scores pour le dashboard."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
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
                FROM datadoctor.datasets d
                JOIN datadoctor.quality_reports q
                  ON q.dataset_id = d.dataset_id
                ORDER BY q.generated_at DESC;
                """
            )
            return cur.fetchall()
