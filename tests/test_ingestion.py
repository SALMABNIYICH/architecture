import io
import pandas as pd

from src.ingestion import (
    validate_and_load,
    ALLOWED_EXTENSIONS,
    MAX_FILE_SIZE_MB
)


class FakeUploadedFile(io.BytesIO):
    """
    Simule un fichier envoyé depuis Streamlit.
    """

    def __init__(self, content=b"", name="test.csv"):
        super().__init__(content)
        self.name = name
        self.size = len(content)


# ============================================================
# 1. TEST FORMAT NON AUTORISÉ
# ============================================================

def test_bad_extension():
    """
    Un fichier PDF doit être refusé.
    """

    fake_file = FakeUploadedFile(
        content=b"test",
        name="document.pdf"
    )

    result = validate_and_load(fake_file)

    assert result["success"] is False
    assert "Format non accepté" in result["message"]


# ============================================================
# 2. TEST FICHIER VIDE
# ============================================================

def test_empty_file():
    """
    Un fichier de taille 0 doit être refusé.
    """

    fake_file = FakeUploadedFile(
        content=b"",
        name="empty.csv"
    )

    result = validate_and_load(fake_file)

    assert result["success"] is False
    assert "vide" in result["message"].lower()


# ============================================================
# 3. TEST AUCUN FICHIER
# ============================================================

def test_no_file():
    """
    Si aucun fichier n'est fourni,
    l'import doit échouer proprement.
    """

    result = validate_and_load(None)

    assert result["success"] is False
    assert result["df"] is None
    assert "Aucun fichier" in result["message"]


# ============================================================
# 4. TEST CSV VALIDE
# ============================================================

def test_valid_csv():
    """
    Teste la lecture d'un fichier CSV valide.
    """

    csv_content = (
        "id,name,age\n"
        "1,Alice,25\n"
        "2,Bob,30\n"
        "3,Charlie,22\n"
    ).encode("utf-8")

    fake_file = FakeUploadedFile(
        content=csv_content,
        name="clients.csv"
    )

    result = validate_and_load(fake_file)

    assert result["success"] is True
    assert result["df"] is not None

    assert len(result["df"]) == 3
    assert len(result["df"].columns) == 3

    assert list(result["df"].columns) == [
        "id",
        "name",
        "age"
    ]


# ============================================================
# 5. TEST CSV AVEC COLONNES SANS NOM
# ============================================================

def test_csv_with_unnamed_column():
    """
    Vérifie que DataDoctor détecte
    une colonne sans nom.
    """

    csv_content = (
        "id,name,\n"
        "1,Alice,test\n"
        "2,Bob,test2\n"
    ).encode("utf-8")

    fake_file = FakeUploadedFile(
        content=csv_content,
        name="clients.csv"
    )

    result = validate_and_load(fake_file)

    assert result["success"] is True

    # Le dernier nom de colonne devrait être détecté
    # comme colonne sans nom.
    assert any(
        "Colonnes sans nom" in warning
        for warning in result["warnings"]
    )


# ============================================================
# 6. TEST CSV VIDE EN LIGNES
# ============================================================

def test_csv_without_rows():
    """
    Le fichier contient seulement les noms de colonnes,
    mais aucune ligne de données.
    """

    csv_content = "id,name,age\n".encode("utf-8")

    fake_file = FakeUploadedFile(
        content=csv_content,
        name="empty_rows.csv"
    )

    result = validate_and_load(fake_file)

    assert result["success"] is False
    assert "aucune ligne" in result["message"].lower()


# ============================================================
# 7. TEST FORMAT XLSX
# ============================================================

def test_valid_excel():
    """
    Vérifie que DataDoctor peut lire un fichier Excel.
    """

    buffer = io.BytesIO()

    df_original = pd.DataFrame({
        "id": [1, 2, 3],
        "name": ["Alice", "Bob", "Charlie"],
        "age": [25, 30, 22]
    })

    df_original.to_excel(
        buffer,
        index=False,
        engine="openpyxl"
    )

    buffer.seek(0)

    fake_file = FakeUploadedFile(
        content=buffer.getvalue(),
        name="clients.xlsx"
    )

    result = validate_and_load(fake_file)

    assert result["success"] is True
    assert result["df"] is not None

    assert len(result["df"]) == 3
    assert len(result["df"].columns) == 3


# ============================================================
# 8. TEST EXTENSIONS AUTORISÉES
# ============================================================

def test_allowed_extensions():
    """
    Vérifie que les extensions attendues
    sont bien configurées.
    """

    assert ".csv" in ALLOWED_EXTENSIONS
    assert ".xlsx" in ALLOWED_EXTENSIONS
    assert ".xls" in ALLOWED_EXTENSIONS


# ============================================================
# 9. TEST LIMITE DE TAILLE
# ============================================================

def test_file_too_large():
    """
    Simule un fichier dépassant la limite maximale.
    """

    fake_file = FakeUploadedFile(
        content=b"test",
        name="large.csv"
    )

    # On force la taille à dépasser la limite
    fake_file.size = (
        MAX_FILE_SIZE_MB * 1024 * 1024
    ) + 1

    result = validate_and_load(fake_file)

    assert result["success"] is False
    assert "volumineux" in result["message"].lower()


# ============================================================
# 10. TEST CSV UTF-8
# ============================================================

def test_csv_utf8():
    """
    Vérifie qu'un CSV contenant des caractères accentués
    peut être lu correctement.
    """

    csv_content = (
        "id,nom,ville\n"
        "1,Douae,Tétouan\n"
        "2,Amine,Fès\n"
    ).encode("utf-8")

    fake_file = FakeUploadedFile(
        content=csv_content,
        name="clients.csv"
    )

    result = validate_and_load(fake_file)

    assert result["success"] is True

    assert result["df"].iloc[0]["nom"] == "Douae"
    assert result["df"].iloc[0]["ville"] == "Tétouan"


# ============================================================
# 11. TEST FICHIER CSV CORRECTEMENT CHARGÉ
# ============================================================

def test_csv_data_values():
    """
    Vérifie que les valeurs sont correctement récupérées.
    """

    csv_content = (
        "id,prix,age\n"
        "1,120.5,25\n"
        "2,250.0,30\n"
    ).encode("utf-8")

    fake_file = FakeUploadedFile(
        content=csv_content,
        name="data.csv"
    )

    result = validate_and_load(fake_file)

    assert result["success"] is True

    df = result["df"]

    assert df.iloc[0]["id"] == 1
    assert df.iloc[0]["age"] == 25