"""Export des datasets nettoyés."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pandas as pd


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Prépare un CSV UTF-8 avec BOM, pratique pour Excel."""
    return df.to_csv(index=False, encoding="utf-8-sig").encode("utf-8-sig")


def dataframe_to_excel_bytes(df: pd.DataFrame) -> bytes:
    """Prépare un fichier Excel en mémoire."""
    buffer = BytesIO()

    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Data")

    buffer.seek(0)
    return buffer.getvalue()


def export_csv(df: pd.DataFrame, output_path: str | Path) -> Path:
    """Écrit le CSV sur disque."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    return output_path


def export_excel(df: pd.DataFrame, output_path: str | Path) -> Path:
    """Écrit Excel sur disque."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_excel(output_path, index=False)
    return output_path
