import pandas as pd

from src.cleaning import clean_dataframe


# ============================================================
# 1. TEST SUPPRESSION DES DOUBLONS
# ============================================================

def test_cleaning_duplicates():
    """
    Vérifie que les doublons exacts sont supprimés.
    """

    df = pd.DataFrame({
        "id": [1, 1, 2],
        "name": ["Alice", "Alice", "Bob"]
    })

    clean, journal = clean_dataframe(df)

    assert len(clean) == 2

    assert clean["id"].tolist() == [1, 2]

    assert len(journal) > 0


# ============================================================
# 2. TEST SANS SUPPRESSION DES DOUBLONS
# ============================================================

def test_cleaning_without_duplicate_removal():
    """
    Si remove_duplicates=False,
    les doublons doivent rester.
    """

    df = pd.DataFrame({
        "id": [1, 1, 2],
        "name": ["Alice", "Alice", "Bob"]
    })

    clean, journal = clean_dataframe(
        df,
        remove_duplicates=False
    )

    assert len(clean) == 3


# ============================================================
# 3. TEST TRIM DES ESPACES
# ============================================================

def test_cleaning_trim():
    """
    Vérifie la suppression des espaces
    au début et à la fin.
    """

    df = pd.DataFrame({
        "name": [
            " Alice ",
            " Bob",
            "Charlie "
        ]
    })

    clean, journal = clean_dataframe(df)

    assert clean["name"].tolist() == [
        "Alice",
        "Bob",
        "Charlie"
    ]


# ============================================================
# 4. TEST NORMALISATION DU TEXTE
# ============================================================

def test_cleaning_text_normalization():
    """
    Vérifie la normalisation avec .title().
    """

    df = pd.DataFrame({
        "name": [
            "alice",
            "BOB",
            "charlie"
        ]
    })

    clean, journal = clean_dataframe(df)

    assert clean["name"].tolist() == [
        "Alice",
        "Bob",
        "Charlie"
    ]


# ============================================================
# 5. TEST CONVERSION VIRGULE DÉCIMALE
# ============================================================

def test_cleaning_decimal_comma():
    """
    Vérifie la conversion :
    12,50 -> 12.50
    """

    df = pd.DataFrame({
        "prix": [
            "12,50",
            "25,75",
            "100,00"
        ]
    })

    clean, journal = clean_dataframe(df)

    assert pd.api.types.is_numeric_dtype(
        clean["prix"]
    )

    assert clean["prix"].tolist() == [
        12.50,
        25.75,
        100.00
    ]


# ============================================================
# 6. TEST CONVERSION DES MONTANTS
# ============================================================

def test_cleaning_amount_decimal():
    """
    Les colonnes montant doivent également
    être traitées.
    """

    df = pd.DataFrame({
        "montant": [
            "100,50",
            "200,75"
        ]
    })

    clean, journal = clean_dataframe(df)

    assert pd.api.types.is_numeric_dtype(
        clean["montant"]
    )

    assert clean["montant"].tolist() == [
        100.50,
        200.75
    ]


# ============================================================
# 7. TEST CONVERSION DES DATES
# ============================================================

def test_cleaning_dates():
    """
    Vérifie qu'une colonne contenant "date"
    est convertie en datetime.
    """

    df = pd.DataFrame({
        "date_commande": [
            "01/01/2026",
            "15/02/2026",
            "20/03/2026"
        ]
    })

    clean, journal = clean_dataframe(df)

    assert pd.api.types.is_datetime64_any_dtype(
        clean["date_commande"]
    )


# ============================================================
# 8. TEST JOURNAL DES DOUBLONS
# ============================================================

def test_cleaning_journal_duplicates():
    """
    Vérifie que la suppression des doublons
    est enregistrée dans le journal.
    """

    df = pd.DataFrame({
        "id": [1, 1, 2],
        "name": ["Alice", "Alice", "Bob"]
    })

    clean, journal = clean_dataframe(df)

    assert len(journal) > 0

    problems = [
        item["problem"]
        for item in journal
    ]

    assert "Doublons exacts" in problems


# ============================================================
# 9. TEST JOURNAL DES ESPACES
# ============================================================

def test_cleaning_journal_trim():
    """
    Vérifie que les espaces inutiles
    sont enregistrés dans le journal.
    """

    df = pd.DataFrame({
        "name": [
            " Alice ",
            "Bob"
        ]
    })

    clean, journal = clean_dataframe(df)

    problems = [
        item["problem"]
        for item in journal
    ]

    assert "Espaces inutiles" in problems


# ============================================================
# 10. TEST JOURNAL VIRGULES DÉCIMALES
# ============================================================

def test_cleaning_journal_decimal():
    """
    Vérifie que la conversion des décimales
    est enregistrée.
    """

    df = pd.DataFrame({
        "prix": [
            "12,50",
            "20,75"
        ]
    })

    clean, journal = clean_dataframe(df)

    problems = [
        item["problem"]
        for item in journal
    ]

    assert "Virgules décimales" in problems


# ============================================================
# 11. TEST VALEURS IMPOSSIBLES
# ============================================================

def test_cleaning_impossible_age():
    """
    Une valeur d'âge impossible doit être signalée
    mais PAS automatiquement inventée/corrigée.
    """

    df = pd.DataFrame({
        "age": [
            20,
            30,
            -5,
            150
        ]
    })

    clean, journal = clean_dataframe(df)

    # Les valeurs impossibles sont conservées
    assert -5 in clean["age"].values
    assert 150 in clean["age"].values

    problems = [
        item["problem"]
        for item in journal
    ]

    assert "Âges impossibles" in problems


# ============================================================
# 12. TEST VALEUR PRIX NÉGATIVE
# ============================================================

def test_cleaning_negative_price():
    """
    Une valeur négative dans une colonne prix
    doit être signalée.
    """

    df = pd.DataFrame({
        "prix": [
            100,
            200,
            -50
        ]
    })

    clean, journal = clean_dataframe(df)

    assert -50 in clean["prix"].values

    problems = [
        item["problem"]
        for item in journal
    ]

    assert "Valeurs négatives" in problems


# ============================================================
# 13. TEST PIPELINE COMPLET
# ============================================================

def test_complete_cleaning_pipeline():
    """
    Vérifie plusieurs opérations de nettoyage
    dans le même DataFrame.
    """

    df = pd.DataFrame({
        "id": [1, 1, 2],
        "name": [
            " Alice ",
            " Alice ",
            " bob "
        ],
        "prix": [
            "10,50",
            "10,50",
            "20,75"
        ],
        "date_commande": [
            "01/01/2026",
            "01/01/2026",
            "15/02/2026"
        ]
    })

    clean, journal = clean_dataframe(df)

    # Le doublon doit être supprimé
    assert len(clean) == 2

    # Les espaces doivent être supprimés
    assert clean["name"].tolist() == [
        "Alice",
        "Bob"
    ]

    # Les prix doivent être numériques
    assert pd.api.types.is_numeric_dtype(
        clean["prix"]
    )

    # Les dates doivent être converties
    assert pd.api.types.is_datetime64_any_dtype(
        clean["date_commande"]
    )

    # Le journal doit contenir plusieurs opérations
    assert len(journal) > 0


# ============================================================
# 14. TEST JOURNAL SOUS FORME DE LISTE
# ============================================================

def test_cleaning_journal_structure():
    """
    Vérifie la structure de chaque entrée
    du journal de nettoyage.
    """

    df = pd.DataFrame({
        "name": [
            " Alice "
        ]
    })

    clean, journal = clean_dataframe(df)

    assert isinstance(journal, list)

    assert len(journal) > 0

    entry = journal[0]

    assert "date" in entry
    assert "column" in entry
    assert "problem" in entry
    assert "rows_affected" in entry
    assert "action" in entry
    assert "reason" in entry


# ============================================================
# 15. TEST JOURNAL VIDE
# ============================================================

def test_empty_cleaning_journal():
    """
    Un DataFrame déjà propre ne doit générer
    aucune action de nettoyage.
    """

    df = pd.DataFrame({
        "id": [1, 2, 3],
        "name": ["Alice", "Bob", "Charlie"],
        "prix": [10.0, 20.0, 30.0]
    })

    clean, journal = clean_dataframe(
        df,
        remove_duplicates=True,
        trim=True,
        decimal=True,
        dates=True,
        normalize_text=True
    )

    assert journal == []


# ============================================================
# 16. TEST IMMUTABILITÉ DU DATAFRAME ORIGINAL
# ============================================================

def test_original_dataframe_not_modified():
    """
    Vérifie que clean_dataframe() ne modifie pas
    le DataFrame original.
    """

    df = pd.DataFrame({
        "name": [
            " Alice ",
            " Bob "
        ],
        "prix": [
            "10,50",
            "20,75"
        ]
    })

    original = df.copy(deep=True)

    clean, journal = clean_dataframe(df)

    pd.testing.assert_frame_equal(
        df,
        original
    )


# ============================================================
# 17. TEST OPTION TRIM DÉSACTIVÉE
# ============================================================

def test_trim_disabled():
    """
    Si trim=False, les espaces doivent rester.
    """

    df = pd.DataFrame({
        "name": [
            " Alice ",
            " Bob "
        ]
    })

    clean, journal = clean_dataframe(
        df,
        trim=False,
        normalize_text=False
    )

    assert clean["name"].tolist() == [
        " Alice ",
        " Bob "
    ]


# ============================================================
# 18. TEST NORMALISATION TEXTE DÉSACTIVÉE
# ============================================================

def test_text_normalization_disabled():
    """
    Si normalize_text=False,
    la casse originale doit être conservée.
    """

    df = pd.DataFrame({
        "name": [
            "alice",
            "BOB"
        ]
    })

    clean, journal = clean_dataframe(
        df,
        trim=False,
        normalize_text=False
    )

    assert clean["name"].tolist() == [
        "alice",
        "BOB"
    ]


# ============================================================
# 19. TEST SUPPRESSION DOUBLONS DÉSACTIVÉE
# ============================================================

def test_duplicate_removal_disabled():
    """
    Si remove_duplicates=False,
    les doublons doivent rester.
    """

    df = pd.DataFrame({
        "id": [1, 1, 2]
    })

    clean, journal = clean_dataframe(
        df,
        remove_duplicates=False
    )

    assert len(clean) == 3


# ============================================================
# 20. TEST DATE JOURNAL
# ============================================================

def test_date_cleaning_journal():
    """
    Vérifie que la conversion d'une date
    génère une entrée dans le journal.
    """

    df = pd.DataFrame({
        "date_commande": [
            "01/01/2026",
            "15/02/2026"
        ]
    })

    clean, journal = clean_dataframe(df)

    problems = [
        item["problem"]
        for item in journal
    ]

    assert "Date non standardisée" in problems