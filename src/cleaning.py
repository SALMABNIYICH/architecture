"""Nettoyage contrôlé et journalisation des corrections."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

import pandas as pd


def _numeric_candidate(column: str) -> bool:
    lname = column.lower()
    return any(
        key in lname
        for key in ["prix", "price", "montant", "amount", "salaire", "salary", "total"]
    )


def clean_duplicates(
    df: pd.DataFrame,
    journal: list[dict[str, Any]],
) -> pd.DataFrame:
    """Supprime les doublons exacts."""
    count = int(df.duplicated().sum())

    if count:
        df = df.drop_duplicates().reset_index(drop=True)
        journal.append({
            "date": datetime.now().isoformat(timespec="seconds"),
            "column": "",
            "problem": "Doublons",
            "affected_rows": count,
            "action": "Suppression des doublons exacts",
            "reason": "Conserver une seule occurrence de chaque ligne identique.",
        })

    return df


def clean_strings(
    df: pd.DataFrame,
    journal: list[dict[str, Any]],
) -> pd.DataFrame:
    """Supprime les espaces inutiles au début et à la fin."""
    for col in df.select_dtypes(include=["object", "string"]).columns:
        s = df[col]
        changed = s.notna() & (s.astype(str) != s.astype(str).str.strip())
        count = int(changed.sum())

        if count:
            df[col] = s.astype("string").str.strip()
            journal.append({
                "date": datetime.now().isoformat(timespec="seconds"),
                "column": str(col),
                "problem": "Espaces superflus",
                "affected_rows": count,
                "action": "Suppression des espaces début/fin",
                "reason": "Uniformiser les valeurs textuelles.",
            })

    return df


def clean_decimal_commas(
    df: pd.DataFrame,
    journal: list[dict[str, Any]],
) -> pd.DataFrame:
    """Convertit les virgules décimales dans les colonnes numériques probables."""
    for col in df.columns:
        if not _numeric_candidate(str(col)):
            continue

        before = df[col].copy()

        normalized = (
            before.astype("string")
            .str.strip()
            .str.replace(" ", "", regex=False)
            .str.replace(",", ".", regex=False)
        )

        converted = pd.to_numeric(normalized, errors="coerce")

        changed = (
            before.notna()
            & converted.notna()
            & (before.astype("string") != converted.astype("string"))
        )

        count = int(changed.sum())

        if count:
            df[col] = converted
            journal.append({
                "date": datetime.now().isoformat(timespec="seconds"),
                "column": str(col),
                "problem": "Virgule décimale / format numérique",
                "affected_rows": count,
                "action": "Conversion vers un format numérique standard",
                "reason": "Permettre les calculs et comparaisons numériques.",
            })

    return df


def clean_dates(
    df: pd.DataFrame,
    journal: list[dict[str, Any]],
) -> pd.DataFrame:
    """Normalise les colonnes dont le nom indique une date/heure."""
    for col in df.columns:
        lname = str(col).lower()

        if not any(k in lname for k in ["date", "time", "timestamp"]):
            continue

        before = df[col].copy()
        converted = pd.to_datetime(before, errors="coerce")

        valid_before = before.notna()
        invalid_after = valid_before & converted.isna()
        count_invalid = int(invalid_after.sum())

        # On normalise seulement les valeurs qui peuvent être converties.
        changed = (
            valid_before
            & converted.notna()
            & (
                before.astype("string")
                != converted.dt.strftime("%Y-%m-%d %H:%M:%S").astype("string")
            )
        )

        count_changed = int(changed.sum())

        if count_changed or count_invalid:
            df[col] = converted

            journal.append({
                "date": datetime.now().isoformat(timespec="seconds"),
                "column": str(col),
                "problem": "Format de date",
                "affected_rows": count_changed,
                "action": "Normalisation des dates convertibles",
                "reason": (
                    "Uniformiser les dates pour faciliter les analyses. "
                    f"{count_invalid} valeur(s) non convertibles restent NaT."
                ),
            })

    return df


def flag_impossible_values(
    df: pd.DataFrame,
    journal: list[dict[str, Any]],
) -> pd.DataFrame:
    """
    Signale les valeurs impossibles sans inventer une valeur de remplacement.

    Règles :
    - âge : 0 à 120
    - prix/montant/salaire/total : >= 0
    - note/rating/score : 0 à 5
    """
    for col in df.columns:
        lname = str(col).lower()
        values = (
            df[col]
            .astype("string")
            .str.strip()
            .str.replace(" ", "", regex=False)
            .str.replace(",", ".", regex=False)
        )
        numeric = pd.to_numeric(values, errors="coerce")

        if "age" in lname:
            mask = numeric.notna() & ~numeric.between(0, 120)
            count = int(mask.sum())
            rule = "âge compris entre 0 et 120"

        elif any(k in lname for k in [
            "prix", "price", "montant", "amount", "salaire", "salary", "total"
        ]):
            mask = numeric.notna() & (numeric < 0)
            count = int(mask.sum())
            rule = "valeur monétaire supérieure ou égale à 0"

        elif any(k in lname for k in ["note", "rating", "score"]):
            mask = numeric.notna() & ~numeric.between(0, 5)
            count = int(mask.sum())
            rule = "score compris entre 0 et 5"

        else:
            continue

        if count:
            journal.append({
                "date": datetime.now().isoformat(timespec="seconds"),
                "column": str(col),
                "problem": "Valeurs impossibles",
                "affected_rows": count,
                "action": "Anomalie signalée, aucune valeur inventée",
                "reason": f"Règle métier : {rule}.",
            })

    return df


def clean_dataframe(
    df: pd.DataFrame,
    remove_duplicates: bool = True,
    trim_strings: bool = True,
    normalize_decimal_commas: bool = True,
    normalize_dates: bool = True,
    flag_impossible: bool = True,
    # Noms alternatifs utilisés par l'interface Streamlit
    trim: bool | None = None,
    decimal: bool | None = None,
    dates: bool | None = None,
    normalize_text: bool = False,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """
    Pipeline de nettoyage.

    Retourne le dataframe nettoyé et le journal des actions.
    """
    cleaned = df.copy()
    journal: list[dict[str, Any]] = []

    # Compatibilité avec les noms courts de l'interface.
    if trim is not None:
        trim_strings = trim
    if decimal is not None:
        normalize_decimal_commas = decimal
    if dates is not None:
        normalize_dates = dates

    if remove_duplicates:
        cleaned = clean_duplicates(cleaned, journal)

    if trim_strings:
        cleaned = clean_strings(cleaned, journal)

    if normalize_text:
        for col in cleaned.select_dtypes(include=["object", "string"]).columns:
            series = cleaned[col]
            non_null = series.notna()
            if non_null.any():
                before = series.astype("string")
                after = before.str.strip().str.title()
                changed = non_null & (before != after)
                count = int(changed.sum())
                if count:
                    cleaned[col] = after
                    journal.append({
                        "date": datetime.now().isoformat(timespec="seconds"),
                        "column": str(col),
                        "problem": "Normalisation du texte",
                        "affected_rows": count,
                        "action": "Normalisation de la casse",
                        "reason": "Uniformiser les valeurs textuelles.",
                    })

    if normalize_decimal_commas:
        cleaned = clean_decimal_commas(cleaned, journal)

    if normalize_dates:
        cleaned = clean_dates(cleaned, journal)

    if flag_impossible:
        cleaned = flag_impossible_values(cleaned, journal)

    return cleaned, journal


def cleaning_journal_to_dataframe(
    journal: list[dict[str, Any]]
) -> pd.DataFrame:
    """Transforme le journal en DataFrame."""
    columns = [
        "date",
        "column",
        "problem",
        "affected_rows",
        "action",
        "reason",
    ]

    if not journal:
        return pd.DataFrame(columns=columns)

    return pd.DataFrame(journal, columns=columns)
