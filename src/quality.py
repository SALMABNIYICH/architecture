"""Évaluation des six dimensions de qualité DataDoctor."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

import pandas as pd

PERSONAL_KEYWORDS = {
    "nom", "prenom", "name", "first_name", "last_name",
    "email", "mail", "telephone", "phone", "tel",
    "adresse", "address", "cin", "cni",
    "date_naissance", "birth", "birth_date",
}


def _score(value: float) -> float:
    return round(max(0.0, min(100.0, float(value))), 2)


def _contains_keyword(column: str, keywords: set[str]) -> bool:
    normalized = re.sub(r"[^a-z0-9_]", "_", column.lower())
    return any(
        normalized == keyword or normalized.startswith(keyword + "_")
        or normalized.endswith("_" + keyword)
        for keyword in keywords
    )


def detect_personal_data_columns(df: pd.DataFrame) -> list[str]:
    """Détection heuristique des colonnes pouvant contenir des données personnelles."""
    return [
        str(col)
        for col in df.columns
        if _contains_keyword(str(col), PERSONAL_KEYWORDS)
    ]


def completeness_score(df: pd.DataFrame) -> float:
    total_cells = df.shape[0] * df.shape[1]
    if total_cells == 0:
        return 0.0
    non_missing = int(df.notna().sum().sum())
    return _score(non_missing / total_cells * 100)


def uniqueness_score(df: pd.DataFrame) -> float:
    rows = len(df)
    if rows == 0:
        return 0.0
    duplicates = int(df.duplicated().sum())
    return _score((1 - duplicates / rows) * 100)


def _numeric_like(series: pd.Series) -> pd.Series:
    text = series.astype("string").str.strip().str.replace(" ", "", regex=False)
    text = text.str.replace(",", ".", regex=False)
    return pd.to_numeric(text, errors="coerce")


def _validity_for_column(name: str, series: pd.Series) -> tuple[int, int]:
    """Retourne (nombre de valeurs testées, nombre de valeurs valides)."""
    s = series.dropna()
    if s.empty:
        return 0, 0

    lname = name.lower()

    if any(k in lname for k in ["email", "mail"]):
        valid = s.astype(str).str.match(
            r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
            na=False,
        )
        return len(s), int(valid.sum())

    if any(k in lname for k in ["age"]):
        values = _numeric_like(s)
        valid = values.between(0, 120)
        return len(s), int(valid.sum())

    if any(k in lname for k in ["note", "rating", "score"]):
        values = _numeric_like(s)
        valid = values.between(0, 5)
        return len(s), int(valid.sum())

    if any(k in lname for k in [
        "prix", "price", "montant", "amount", "salaire", "salary", "total"
    ]):
        values = _numeric_like(s)
        valid = values >= 0
        return len(s), int(valid.sum())

    return len(s), len(s)


def validity_score(df: pd.DataFrame) -> float:
    tested = 0
    valid = 0

    for col in df.columns:
        t, v = _validity_for_column(str(col), df[col])
        tested += t
        valid += v

    return _score(valid / tested * 100) if tested else 100.0


def consistency_score(df: pd.DataFrame) -> float:
    """
    Contrôle simple de cohérence interne :
    - colonnes d'identifiant/code ne devraient pas être vides ;
    - les colonnes texte ne devraient pas contenir de valeurs uniquement vides.
    """
    total_checks = 0
    passed = 0

    for col in df.columns:
        lname = str(col).lower()

        if any(k in lname for k in ["id", "code"]):
            total_checks += len(df)
            passed += int(
                df[col].astype("string").str.strip().replace("", pd.NA).notna().sum()
            )

    if total_checks == 0:
        return 100.0

    return _score(passed / total_checks * 100)


def uniformity_score(df: pd.DataFrame) -> float:
    """
    Mesure les valeurs texte ayant des espaces superflus.
    Un dataset sans anomalie de ce type obtient 100.
    """
    text_columns = df.select_dtypes(include=["object", "string"]).columns

    if len(text_columns) == 0 or len(df) == 0:
        return 100.0

    total = 0
    uniform = 0

    for col in text_columns:
        s = df[col].dropna().astype(str)
        total += len(s)
        uniform += int((s == s.str.strip()).sum())

    return _score(uniform / total * 100) if total else 100.0


def timeliness_score(
    df: pd.DataFrame,
    reference_date: datetime | None = None,
) -> float:
    """
    Évalue la fraîcheur des colonnes de date.
    Si aucune date n'est détectée, 100 est retourné car la dimension
    n'est pas applicable au dataset.
    """
    reference = pd.Timestamp(reference_date or datetime.now())

    date_columns = []
    for col in df.columns:
        lname = str(col).lower()
        if any(k in lname for k in ["date", "time", "timestamp"]):
            date_columns.append(col)

    if not date_columns:
        return 100.0

    scores = []

    for col in date_columns:
        dates = pd.to_datetime(df[col], errors="coerce")
        dates = dates.dropna()

        if dates.empty:
            continue

        age_days = (reference - dates).dt.days.clip(lower=0)

        def row_score(days: int) -> int:
            if days <= 365:
                return 100
            if days <= 730:
                return 80
            if days <= 1095:
                return 60
            return 40

        scores.extend(age_days.map(row_score).tolist())

    return _score(sum(scores) / len(scores)) if scores else 100.0


def find_quality_issues(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Liste les anomalies principales détectables automatiquement."""
    issues: list[dict[str, Any]] = []

    duplicate_count = int(df.duplicated().sum())
    if duplicate_count:
        issues.append({
            "type": "duplicate",
            "severity": "high",
            "column": None,
            "count": duplicate_count,
            "message": f"{duplicate_count} ligne(s) dupliquée(s).",
        })

    for col in df.columns:
        series = df[col]
        missing = int(series.isna().sum())

        if missing:
            issues.append({
                "type": "missing",
                "severity": "medium",
                "column": str(col),
                "count": missing,
                "message": f"{missing} valeur(s) manquante(s).",
            })

        tested, valid = _validity_for_column(str(col), series)
        invalid = tested - valid

        if invalid:
            issues.append({
                "type": "invalid",
                "severity": "high",
                "column": str(col),
                "count": invalid,
                "message": f"{invalid} valeur(s) potentiellement invalides.",
            })

        lname = str(col).lower()

        if any(k in lname for k in ["id", "code"]):
            blank = int(
                series.astype("string").str.strip().replace("", pd.NA).isna().sum()
            )
            if blank:
                issues.append({
                    "type": "inconsistent",
                    "severity": "medium",
                    "column": str(col),
                    "count": blank,
                    "message": f"{blank} identifiant(s)/code(s) vide(s).",
                })

        if pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):
            text = series.dropna().astype(str)
            whitespace = int((text != text.str.strip()).sum())

            if whitespace:
                issues.append({
                    "type": "uniformity",
                    "severity": "low",
                    "column": str(col),
                    "count": whitespace,
                    "message": f"{whitespace} valeur(s) contiennent des espaces superflus.",
                })

    return issues


def calculate_quality_report(
    df: pd.DataFrame,
    reference_date: datetime | None = None,
) -> dict[str, Any]:
    """Calcule les six dimensions et le score global."""
    scores = {
        "completeness": completeness_score(df),
        "uniqueness": uniqueness_score(df),
        "validity": validity_score(df),
        "consistency": consistency_score(df),
        "uniformity": uniformity_score(df),
        "timeliness": timeliness_score(df, reference_date),
    }

    scores["global_score"] = _score(sum(scores.values()) / 6)

    return {
        **scores,
        "issues": find_quality_issues(df),
        "issues_count": len(find_quality_issues(df)),
        "personal_data_columns": detect_personal_data_columns(df),
    }


def quality_report_to_dataframe(report: dict[str, Any]) -> pd.DataFrame:
    """Format tabulaire des six dimensions."""
    labels = {
        "completeness": "Complétude",
        "uniqueness": "Unicité",
        "validity": "Validité",
        "consistency": "Cohérence",
        "uniformity": "Uniformité",
        "timeliness": "Actualité",
    }

    rows = [
        {"Dimension": labels[key], "Score": report[key]}
        for key in labels
    ]

    return pd.DataFrame(rows)


# Compatibility alias used by the Streamlit dashboard.
def quality_report(
    df: pd.DataFrame,
    reference_date: datetime | None = None,
) -> dict[str, Any]:
    return calculate_quality_report(df, reference_date)
