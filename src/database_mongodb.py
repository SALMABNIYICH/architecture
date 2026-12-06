"""Accès MongoDB pour DataDoctor."""

from __future__ import annotations

import os
from typing import Any

from pymongo import MongoClient
from pymongo.errors import PyMongoError


def get_client() -> MongoClient:
    """Crée le client MongoDB."""
    uri = os.getenv(
        "MONGODB_URI",
        "mongodb://localhost:27017/",
    )
    return MongoClient(uri, serverSelectionTimeoutMS=3000)


def get_database():
    """Retourne la base datadoctor."""
    return get_client()["datadoctor"]


def test_connection() -> tuple[bool, str]:
    """Teste MongoDB."""
    try:
        client = get_client()
        client.admin.command("ping")
        return True, "Connexion MongoDB OK."
    except PyMongoError as exc:
        return False, f"Connexion MongoDB échouée : {exc}"


def ensure_collections() -> None:
    """Crée les deux collections et leurs index si nécessaire."""
    db = get_database()

    existing = set(db.list_collection_names())

    if "datasets_metadata" not in existing:
        db.create_collection("datasets_metadata")

    if "quality_issues" not in existing:
        db.create_collection("quality_issues")

    db.datasets_metadata.create_index(
        [("dataset_name", 1)],
        unique=True,
    )

    db.datasets_metadata.create_index(
        [("imported_at", -1)]
    )

    db.quality_issues.create_index(
        [("dataset_name", 1)]
    )

    db.quality_issues.create_index(
        [("severity", 1)]
    )


def save_dataset_metadata(
    metadata: dict[str, Any],
    profile: dict[str, Any],
    quality: dict[str, Any],
) -> Any:
    """Enregistre ou met à jour les métadonnées d'un dataset."""
    from datetime import datetime

    ensure_collections()
    db = get_database()

    document = {
        "dataset_name": metadata.get(
            "dataset_name",
            metadata.get("filename", "dataset").rsplit(".", 1)[0],
        ),
        "filename": metadata.get("filename"),
        "format": metadata.get("format"),
        "size_bytes": metadata.get("size_bytes"),
        "source": metadata.get("source", ""),
        "producer": metadata.get("producer", ""),
        "collection_date": metadata.get("collection_date"),
        "license": metadata.get("license", ""),
        "personal_data": bool(quality.get("personal_data_columns")),
        "personal_data_fields": quality.get(
            "personal_data_columns", []
        ),
        "rows_before": profile.get("rows"),
        "columns": profile.get("columns"),
        "quality_global_score": quality.get("global_score"),
        "issues_count": quality.get("issues_count"),
        "limitations": metadata.get("limitations", []),
        "imported_at": datetime.utcnow(),
    }

    result = db.datasets_metadata.update_one(
        {"dataset_name": document["dataset_name"]},
        {"$set": document},
        upsert=True,
    )

    return result.upserted_id or document["dataset_name"]


def save_quality_issues(
    dataset_name: str,
    issues: list[dict[str, Any]],
) -> int:
    """Enregistre les anomalies détaillées."""
    if not issues:
        return 0

    from datetime import datetime

    ensure_collections()
    db = get_database()

    documents = []

    for issue in issues:
        documents.append({
            "dataset_name": dataset_name,
            **issue,
            "detected_at": datetime.utcnow(),
            "resolved": False,
        })

    result = db.quality_issues.insert_many(documents)
    return len(result.inserted_ids)


def get_dataset_metadata(dataset_name: str) -> dict[str, Any] | None:
    """Récupère les métadonnées d'un dataset."""
    ensure_collections()
    db = get_database()

    return db.datasets_metadata.find_one(
        {"dataset_name": dataset_name},
        {"_id": 0},
    )


def get_quality_issues(
    dataset_name: str | None = None,
) -> list[dict[str, Any]]:
    """Récupère les anomalies."""
    ensure_collections()
    db = get_database()

    query = {}
    if dataset_name:
        query["dataset_name"] = dataset_name

    return list(
        db.quality_issues.find(
            query,
            {"_id": 0},
        ).sort("detected_at", -1)
    )
