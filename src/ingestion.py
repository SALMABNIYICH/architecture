"""Ingestion et validation initiale des fichiers DataDoctor."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any

import pandas as pd

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls"}
MAX_FILE_SIZE_MB = 20
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024


class IngestionError(Exception):
    """Erreur contrôlée lors de l'importation d'un dataset."""


def get_extension(filename: str) -> str:
    return Path(filename).suffix.lower()


def validate_file_metadata(filename: str, size_bytes: int) -> dict[str, Any]:
    """Vérifie extension et taille avant lecture."""
    if not filename:
        raise IngestionError("Nom de fichier absent.")

    extension = get_extension(filename)

    if extension not in ALLOWED_EXTENSIONS:
        raise IngestionError(
            f"Format non supporté : {extension or 'aucune extension'}. "
            f"Formats acceptés : {', '.join(sorted(ALLOWED_EXTENSIONS))}."
        )

    if size_bytes <= 0:
        raise IngestionError("Le fichier est vide.")

    if size_bytes > MAX_FILE_SIZE_BYTES:
        raise IngestionError(
            f"Fichier trop volumineux : {size_bytes / (1024 * 1024):.2f} MB. "
            f"Limite : {MAX_FILE_SIZE_MB} MB."
        )

    return {
        "filename": filename,
        "extension": extension,
        "size_bytes": size_bytes,
        "size_mb": round(size_bytes / (1024 * 1024), 3),
    }


def _read_csv(file_obj: Any) -> pd.DataFrame:
    """Lecture CSV avec fallback d'encodage."""
    try:
        return pd.read_csv(file_obj, encoding="utf-8")
    except UnicodeDecodeError:
        if hasattr(file_obj, "seek"):
            file_obj.seek(0)
        return pd.read_csv(file_obj, encoding="latin-1")


def read_uploaded_file(file_obj: Any) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Lit un objet Streamlit UploadedFile ou un objet fichier équivalent.

    Retourne :
        dataframe, metadata
    """
    filename = getattr(file_obj, "name", "")
    size_bytes = int(getattr(file_obj, "size", 0) or 0)

    validate_file_metadata(filename, size_bytes)

    extension = get_extension(filename)

    try:
        if extension == ".csv":
            df = _read_csv(file_obj)
        else:
            if hasattr(file_obj, "seek"):
                file_obj.seek(0)
            df = pd.read_excel(file_obj)
    except Exception as exc:
        raise IngestionError(f"Impossible de lire le fichier : {exc}") from exc

    if df.empty:
        raise IngestionError("Le fichier est lisible mais ne contient aucune ligne.")

    warnings = []

    unnamed_columns = [
        str(col)
        for col in df.columns
        if str(col).strip() == "" or str(col).lower().startswith("unnamed:")
    ]

    duplicate_columns = df.columns[df.columns.duplicated()].tolist()

    if unnamed_columns:
        warnings.append(
            f"Colonnes sans nom détectées : {', '.join(unnamed_columns)}"
        )

    if duplicate_columns:
        warnings.append(
            "Colonnes dupliquées détectées : "
            + ", ".join(map(str, duplicate_columns))
        )

    metadata = {
        "filename": filename,
        "extension": extension,
        "format": extension.replace(".", "").upper(),
        "size_bytes": size_bytes,
        "size_mb": round(size_bytes / (1024 * 1024), 3),
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "warnings": warnings,
        "empty": False,
    }

    return df, metadata


def read_local_file(path: str | Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Lit un fichier local en appliquant les mêmes contrôles."""
    path = Path(path)

    if not path.exists():
        raise IngestionError(f"Fichier introuvable : {path}")

    with path.open("rb") as f:
        content = f.read()

    class LocalFile:
        def __init__(self, name: str, data: bytes):
            self.name = name
            self.size = len(data)
            self._buffer = BytesIO(data)

        def read(self, *args):
            return self._buffer.read(*args)

        def seek(self, *args):
            return self._buffer.seek(*args)

    return read_uploaded_file(LocalFile(path.name, content))


def validate_and_load(file_obj: Any) -> dict[str, Any]:
    """Compatibility wrapper used by the Streamlit dashboard."""
    try:
        df, metadata = read_uploaded_file(file_obj)
        return {
            "success": True,
            "df": df,
            "metadata": metadata,
            "warnings": metadata.get("warnings", []),
            "message": "Fichier chargé avec succès.",
        }
    except IngestionError as exc:
        return {
            "success": False,
            "df": None,
            "metadata": {},
            "warnings": [],
            "message": str(exc),
        }
