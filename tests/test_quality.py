import pandas as pd

from src.quality import (
    completeness,
    uniqueness,
    validity,
    consistency,
    uniformity,
    timeliness,
    personal_columns,
    issues,
    quality_report
)


# ============================================================
# 1. TEST COMPLÉTUDE
# ============================================================

def test_completeness():
    """
    4 cellules sur 6 sont remplies.
    Complétude = 4 / 6 * 100 = 66.67 %
    """

    df = pd.DataFrame({
        "name": ["Alice", "Bob", None],
        "age": [25, None, 30]
    })

    score = completeness(df)

    assert round(score, 2) == 66.67


# ============================================================
# 2. TEST COMPLÉTUDE 100 %
# ============================================================

def test_completeness_100():
    """
    Dataset sans valeur manquante.
    """

    df = pd.DataFrame({
        "name": ["Alice", "Bob"],
        "age": [25, 30]
    })

    score = completeness(df)

    assert score == 100.0


# ============================================================
# 3. TEST UNICITÉ
# ============================================================

def test_uniqueness():
    """
    3 lignes dont 1 doublon.
    Unicité = 1 - 1/3.
    """

    df = pd.DataFrame({
        "id": [1, 2, 2],
        "name": ["Alice", "Bob", "Bob"]
    })

    score = uniqueness(df)

    expected = 100 * (1 - 1 / 3)

    assert round(score, 2) == round(expected, 2)


# ============================================================
# 4. TEST UNICITÉ 100 %
# ============================================================

def test_uniqueness_100():
    """
    Aucun doublon.
    """

    df = pd.DataFrame({
        "id": [1, 2, 3],
        "name": ["Alice", "Bob", "Charlie"]
    })

    score = uniqueness(df)

    assert score == 100.0


# ============================================================
# 5. TEST VALIDITÉ DES ÂGES
# ============================================================

def test_validity_age():
    """
    Un âge négatif et un âge > 120 sont invalides.
    """

    df = pd.DataFrame({
        "age": [20, 30, -5, 150]
    })

    score = validity(df)

    assert score < 100
    assert score >= 0


# ============================================================
# 6. TEST VALIDITÉ DES PRIX
# ============================================================

def test_validity_price():
    """
    Un prix négatif est considéré comme invalide.
    """

    df = pd.DataFrame({
        "prix": [100, 250, -50]
    })

    score = validity(df)

    assert score < 100


# ============================================================
# 7. TEST VALIDITÉ DES NOTES
# ============================================================

def test_validity_note():
    """
    Une note doit être comprise entre 0 et 5.
    """

    df = pd.DataFrame({
        "note": [4, 5, 3, 8]
    })

    score = validity(df)

    assert score < 100


# ============================================================
# 8. TEST VALIDITÉ DES EMAILS
# ============================================================

def test_validity_email():
    """
    Vérifie la détection d'un email invalide.
    """

    df = pd.DataFrame({
        "email": [
            "alice@gmail.com",
            "bob@gmail.com",
            "email_invalide"
        ]
    })

    score = validity(df)

    assert score < 100


# ============================================================
# 9. TEST EMAILS TOUS VALIDES
# ============================================================

def test_validity_valid_emails():
    """
    Tous les emails sont corrects.
    """

    df = pd.DataFrame({
        "email": [
            "alice@gmail.com",
            "bob@gmail.com",
            "charlie@gmail.com"
        ]
    })

    score = validity(df)

    assert score == 100.0


# ============================================================
# 10. TEST COHÉRENCE
# ============================================================

def test_consistency():
    """
    Un identifiant manquant est une incohérence.
    """

    df = pd.DataFrame({
        "id_client": [1, 2, None],
        "name": ["Alice", "Bob", "Charlie"]
    })

    score = consistency(df)

    assert score < 100


# ============================================================
# 11. TEST COHÉRENCE SANS IDENTIFIANT
# ============================================================

def test_consistency_without_id():
    """
    Si aucune colonne id/code n'existe,
    la fonction retourne 100.
    """

    df = pd.DataFrame({
        "name": ["Alice", "Bob"],
        "city": ["Tétouan", "Fès"]
    })

    score = consistency(df)

    assert score == 100.0


# ============================================================
# 12. TEST UNIFORMITÉ
# ============================================================

def test_uniformity():
    """
    Les espaces avant/après les chaînes
    sont considérés comme un problème d'uniformité.
    """

    df = pd.DataFrame({
        "name": [
            "Alice",
            " Bob",
            "Charlie "
        ]
    })

    score = uniformity(df)

    assert score < 100


# ============================================================
# 13. TEST UNIFORMITÉ PARFAITE
# ============================================================

def test_uniformity_100():
    """
    Aucun espace inutile.
    """

    df = pd.DataFrame({
        "name": [
            "Alice",
            "Bob",
            "Charlie"
        ]
    })

    score = uniformity(df)

    assert score == 100.0


# ============================================================
# 14. TEST ACTUALITÉ
# ============================================================

def test_timeliness_recent_date():
    """
    Une date récente doit obtenir un bon score.
    """

    df = pd.DataFrame({
        "date_commande": [
            pd.Timestamp.now()
        ]
    })

    score = timeliness(df)

    assert score == 100.0


# ============================================================
# 15. TEST ACTUALITÉ SANS COLONNE DATE
# ============================================================

def test_timeliness_without_date():
    """
    S'il n'existe aucune colonne date/time,
    la fonction retourne 100.
    """

    df = pd.DataFrame({
        "name": ["Alice", "Bob"]
    })

    score = timeliness(df)

    assert score == 100.0


# ============================================================
# 16. TEST DÉTECTION DONNÉES PERSONNELLES
# ============================================================

def test_personal_columns():
    """
    Vérifie que les colonnes personnelles
    sont détectées automatiquement.
    """

    df = pd.DataFrame({
        "nom": ["Alice", "Bob"],
        "prenom": ["A", "B"],
        "email": [
            "alice@gmail.com",
            "bob@gmail.com"
        ],
        "age": [20, 25]
    })

    columns = personal_columns(df)

    assert "nom" in columns
    assert "prenom" in columns
    assert "email" in columns

    assert "age" not in columns


# ============================================================
# 17. TEST DÉTECTION TÉLÉPHONE
# ============================================================

def test_personal_phone_column():
    """
    Vérifie la détection d'une colonne téléphone.
    """

    df = pd.DataFrame({
        "telephone": [
            "0612345678",
            "0678901234"
        ]
    })

    columns = personal_columns(df)

    assert "telephone" in columns


# ============================================================
# 18. TEST DÉTECTION CIN
# ============================================================

def test_personal_cin_column():
    """
    Vérifie la détection d'une colonne CIN.
    """

    df = pd.DataFrame({
        "cin": [
            "AB123456",
            "CD789012"
        ]
    })

    columns = personal_columns(df)

    assert "cin" in columns


# ============================================================
# 19. TEST DÉTECTION DES PROBLÈMES
# ============================================================

def test_issues():
    """
    Vérifie que DataDoctor détecte :
    - valeurs manquantes
    - âges impossibles
    - doublons
    """

    df = pd.DataFrame({
        "id": [1, 2, 2],
        "name": ["Alice", None, "Bob"],
        "age": [25, -5, -5]
    })

    result = issues(df)

    assert isinstance(result, pd.DataFrame)
    assert not result.empty

    problems = result["problem"].tolist()

    assert "Valeurs manquantes" in problems
    assert "Âges impossibles" in problems
    assert "Doublons de lignes" in problems


# ============================================================
# 20. TEST RAPPORT COMPLET
# ============================================================

def test_quality_report():
    """
    Vérifie la structure complète
    du rapport de qualité.
    """

    df = pd.DataFrame({
        "id": [1, 2, 2],
        "name": ["Alice", None, "Bob"],
        "age": [20, 30, -5],
        "email": [
            "alice@gmail.com",
            "email_invalide",
            "bob@gmail.com"
        ]
    })

    report = quality_report(df)

    # Vérification des 6 dimensions
    assert "completeness" in report
    assert "uniqueness" in report
    assert "validity" in report
    assert "consistency" in report
    assert "uniformity" in report
    assert "timeliness" in report

    # Score global
    assert "global_score" in report

    assert 0 <= report["global_score"] <= 100

    # Problèmes
    assert "issues" in report
    assert isinstance(report["issues"], pd.DataFrame)

    # Données personnelles
    assert "personal_data_columns" in report

    # Résumé
    assert "summary" in report

    assert report["summary"]["rows"] == 3
    assert report["summary"]["columns"] == 4

    assert report["summary"]["duplicate_rows"] == 1
    assert report["summary"]["missing_values"] == 1


# ============================================================
# 21. TEST DATASET VIDE
# ============================================================

def test_quality_empty_dataframe():
    """
    Vérifie le comportement avec un DataFrame vide.
    """

    df = pd.DataFrame()

    report = quality_report(df)

    assert report["completeness"] == 100.0
    assert report["uniqueness"] == 100.0
    assert report["validity"] == 100.0
    assert report["consistency"] == 100.0
    assert report["uniformity"] == 100.0
    assert report["timeliness"] == 100.0

    assert report["summary"]["rows"] == 0
    assert report["summary"]["columns"] == 0