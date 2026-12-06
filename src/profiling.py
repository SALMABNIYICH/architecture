"""Profilage statistique des colonnes."""

from __future__ import annotations

from typing import Any

import pandas as pd


def _detect_type(series: pd.Series) -> str:
    """Retourne un type métier lisible."""
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_integer_dtype(series):
        return "integer"
    if pd.api.types.is_float_dtype(series):
        return "float"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"

    non_null = series.dropna()

    if not non_null.empty:
        as_dates = pd.to_datetime(non_null, errors="coerce")
        if as_dates.notna().mean() >= 0.80:
            return "datetime"

    return "string"


def profile_column(series: pd.Series) -> dict[str, Any]:
    """Calcule le profil d'une colonne."""
    total = len(series)
    missing = int(series.isna().sum())
    unique = int(series.nunique(dropna=True))

    duplicated_values = int(
        series.dropna().duplicated(keep=False).sum()
    )

    return {
        "name": str(series.name),
        "detected_type": _detect_type(series),
        "row_count": total,
        "missing_count": missing,
        "missing_percent": round((missing / total) * 100, 2) if total else 0,
        "unique_count": unique,
        "duplicate_value_count": duplicated_values,
    }


def profile_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    """Retourne un profil complet du dataset."""
    columns = [profile_column(df[col]) for col in df.columns]

    return {
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "duplicate_rows": int(df.duplicated().sum()),
        "memory_usage_bytes": int(df.memory_usage(deep=True).sum()),
        "columns_profile": columns,
    }


def profile_to_dataframe(profile: dict[str, Any]) -> pd.DataFrame:
    """Transforme le profil en DataFrame pour Streamlit."""
    return pd.DataFrame(profile["columns_profile"])
