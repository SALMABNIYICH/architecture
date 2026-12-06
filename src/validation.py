"""Validation finale du dataset après nettoyage."""

from __future__ import annotations

from typing import Any

import pandas as pd


def validate_cleaned_dataframe(df: pd.DataFrame) -> dict[str, Any]:
    """Contrôles finaux simples."""
    checks: list[dict[str, Any]] = []

    checks.append({
        "check": "Dataset non vide",
        "status": bool(not df.empty),
        "details": f"{len(df)} ligne(s).",
    })

    duplicate_count = int(df.duplicated().sum())
    checks.append({
        "check": "Absence de doublons exacts",
        "status": duplicate_count == 0,
        "details": f"{duplicate_count} doublon(s) restant(s).",
    })

    unnamed = [
        str(c)
        for c in df.columns
        if str(c).strip() == "" or str(c).lower().startswith("unnamed:")
    ]

    checks.append({
        "check": "Colonnes nommées",
        "status": len(unnamed) == 0,
        "details": (
            "Aucune colonne sans nom."
            if not unnamed
            else f"Colonnes problématiques : {', '.join(unnamed)}"
        ),
    })

    return {
        "valid": all(item["status"] for item in checks),
        "checks": checks,
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
    }


def validation_to_dataframe(
    validation: dict[str, Any]
) -> pd.DataFrame:
    """Format tabulaire pour l'interface."""
    return pd.DataFrame(validation["checks"])


# Compatibility alias used by the Streamlit dashboard.
def validate_final_data(df: pd.DataFrame) -> dict[str, Any]:
    return validate_cleaned_dataframe(df)
