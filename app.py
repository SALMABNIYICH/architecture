from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

# -----------------------------------------------------------------------------
# PATHS
# -----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "1_brut"
CLEAN_DIR = DATA_DIR / "2_propre"
EXPORT_DIR = DATA_DIR / "exports"
IDENTITY_DIR = RAW_DIR / "identities"

for directory in [RAW_DIR, CLEAN_DIR, EXPORT_DIR, IDENTITY_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# -----------------------------------------------------------------------------
# PROJECT MODULES
# -----------------------------------------------------------------------------
try:
    from src.ingestion import validate_and_load
    from src.profiling import profile_dataframe
    from src.quality import quality_report
    from src.cleaning import clean_dataframe
    from src.validation import validate_final_data
except Exception as exc:  # pragma: no cover - displayed in the UI
    st.error("Impossible de charger les modules de DataDoctor.")
    st.code(str(exc))
    st.stop()

# -----------------------------------------------------------------------------
# PAGE CONFIG
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="DataDoctor — Data Quality",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -----------------------------------------------------------------------------
# CSS
# -----------------------------------------------------------------------------
st.markdown(
    """
    <style>
    .main-title {
        font-size: 2.4rem;
        font-weight: 800;
        margin-bottom: 0.2rem;
    }
    .subtitle {
        color: #64748b;
        font-size: 1rem;
        margin-bottom: 1rem;
    }
    .step-card {
        border: 1px solid #dbe4ee;
        border-radius: 12px;
        padding: 16px;
        background: #f8fafc;
        min-height: 145px;
    }
    .good {
        color: #15803d;
        font-weight: 700;
    }
    .warning {
        color: #b45309;
        font-weight: 700;
    }
    .bad {
        color: #b91c1c;
        font-weight: 700;
    }
    .small {
        color: #64748b;
        font-size: 0.86rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# SESSION STATE
# -----------------------------------------------------------------------------
def init_state() -> None:
    defaults = {
        "df_raw": None,
        "df_clean": None,
        "dataset_name": None,
        "dataset_metadata": {},
        "profile": None,
        "quality_before": None,
        "quality_after": None,
        "cleaning_journal": [],
        "validation_result": None,
        "raw_saved_path": None,
        "clean_saved_path": None,
        "project_questions": [
            "Quel chiffre d'affaires par mois et par ville ?",
            "Quels sont les 5 produits qui rapportent le plus ?",
            "Quelle est la note moyenne par produit ?",
            "Quels clients ont le plus commandé ?",
            "Quels problèmes de qualité ont le plus d'impact sur les analyses ?",
        ],
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


init_state()

# -----------------------------------------------------------------------------
# HELPERS
# -----------------------------------------------------------------------------
def score_label(score: float) -> str:
    if score >= 90:
        return "Excellent"
    if score >= 75:
        return "Bon"
    if score >= 50:
        return "À améliorer"
    return "Critique"


def score_color_class(score: float) -> str:
    if score >= 75:
        return "good"
    if score >= 50:
        return "warning"
    return "bad"


def safe_json(value: Any) -> Any:
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): safe_json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [safe_json(v) for v in value]
    if isinstance(value, tuple):
        return [safe_json(v) for v in value]
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            pass
    return value


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8-sig")


def dataframe_to_excel_bytes(df: pd.DataFrame) -> bytes:
    from io import BytesIO

    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="data")
    return buffer.getvalue()


def save_raw_copy(df: pd.DataFrame, filename: str) -> Path:
    """Sauvegarde une copie du brut sans modifier le DataFrame original."""
    target = RAW_DIR / filename
    if target.suffix.lower() == ".xlsx":
        df.to_excel(target, index=False)
    else:
        target = target.with_suffix(".csv")
        df.to_csv(target, index=False, encoding="utf-8-sig")
    return target


def save_clean_copy(df: pd.DataFrame, filename: str) -> Path:
    target = CLEAN_DIR / filename
    if target.suffix.lower() == ".xlsx":
        df.to_excel(target, index=False)
    else:
        target = target.with_suffix(".csv")
        df.to_csv(target, index=False, encoding="utf-8-sig")
    return target


def load_identity(filename: str) -> dict:
    identity_path = IDENTITY_DIR / f"{Path(filename).stem}_identity.json"
    if not identity_path.exists():
        return {}
    try:
        return json.loads(identity_path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def make_identity(filename: str, df: pd.DataFrame, upload_size: int | None = None) -> dict:
    existing = load_identity(filename)
    identity = {
        "source": existing.get("source", "À renseigner dans la fiche d'identité"),
        "producer": existing.get("producer", "Groupe DataDoctor"),
        "collection_date": existing.get(
            "collection_date", datetime.now().strftime("%Y-%m-%d")
        ),
        "license": existing.get("license", "À vérifier avant utilisation"),
        "size": existing.get(
            "size", f"{upload_size or 0} octets, {len(df)} lignes, {len(df.columns)} colonnes"
        ),
        "personal_data": existing.get("personal_data", []),
        "limitations": existing.get("limitations", "À compléter selon la source"),
    }
    return identity


def persist_identity(filename: str, identity: dict) -> Path:
    target = IDENTITY_DIR / f"{Path(filename).stem}_identity.json"
    target.write_text(
        json.dumps(safe_json(identity), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return target


def get_quality_scores(report: dict) -> dict[str, float]:
    keys = {
        "Complétude": "completeness",
        "Unicité": "uniqueness",
        "Validité": "validity",
        "Cohérence": "consistency",
        "Uniformité": "uniformity",
        "Actualité": "timeliness",
    }
    return {
        label: float(report.get(key, 0))
        for label, key in keys.items()
    }


def report_summary(report: dict) -> dict:
    summary = report.get("summary", {}) if isinstance(report, dict) else {}
    return {
        "Lignes": summary.get("rows", 0),
        "Colonnes": summary.get("columns", 0),
        "Valeurs manquantes": summary.get("missing_values", 0),
        "Doublons": summary.get("duplicate_rows", 0),
        "Score global": report.get("global_score", 0),
    }


def build_dataset_metadata(filename: str, df: pd.DataFrame) -> dict:
    identity = make_identity(filename, df)
    return {
        "dataset_name": filename,
        "file_type": Path(filename).suffix.lower().replace(".", ""),
        "rows": int(len(df)),
        "columns": int(len(df.columns)),
        "column_names": [str(c) for c in df.columns],
        "identity": identity,
        "personal_data_columns": quality_report(df).get("personal_data_columns", []),
        "created_at": datetime.now().isoformat(),
    }


def check_eight_questions(filename: str, df: pd.DataFrame, identity: dict) -> pd.DataFrame:
    """Étape 3 : les 8 questions du sujet."""
    source = identity.get("source", "")
    producer = identity.get("producer", "")
    collection_date = identity.get("collection_date", "")
    license_info = identity.get("license", "")
    personal = identity.get("personal_data", [])
    limitations = identity.get("limitations", "")

    missing_total = int(df.isna().sum().sum())
    period_cols = [
        c for c in df.columns
        if any(token in str(c).lower() for token in ["date", "time", "jour", "mois", "annee", "année"])
    ]

    checks = [
        ("1. Qui l'a produit ?", bool(producer and "renseigner" not in producer.lower()), producer or "Non renseigné"),
        ("2. Quand ?", bool(collection_date), collection_date or "Non renseigné"),
        ("3. A-t-on le droit ?", bool(license_info and "vérifier" not in license_info.lower()), license_info or "Non renseigné"),
        ("4. Y a-t-il des personnes ?", True, ", ".join(map(str, personal)) if personal else "Aucune donnée personnelle déclarée"),
        ("5. Que veut dire chaque colonne ?", len(df.columns) > 0, f"{len(df.columns)} colonnes détectées"),
        ("6. Est-il complet ?", missing_total == 0, f"{missing_total} valeur(s) manquante(s)"),
        ("7. Est-il représentatif ?", bool(limitations), limitations or "Limites non renseignées"),
        ("8. Est-il assez grand ?", len(df) >= 20 or len(df.columns) > 0, f"{len(df)} lignes"),
    ]

    rows = []
    for question, ok, detail in checks:
        rows.append({
            "Question": question,
            "Statut": "OK" if ok else "À vérifier",
            "Détail": detail,
        })
    return pd.DataFrame(rows)


def storage_postgresql(
    filename: str,
    df: pd.DataFrame,
    quality: dict,
    journal: list,
    identity: dict,
) -> tuple[bool, str]:
    """Stockage PostgreSQL minimal et autonome pour l'étape 7."""
    try:
        import psycopg2
    except ImportError:
        return False, "psycopg2-binary n'est pas installé."

    try:
        conn = psycopg2.connect(
            host=os.getenv("POSTGRES_HOST", "localhost"),
            port=os.getenv("POSTGRES_PORT", "5432"),
            dbname=os.getenv("POSTGRES_DB", "datadoctor"),
            user=os.getenv("POSTGRES_USER", "postgres"),
            password=os.getenv("POSTGRES_PASSWORD", "postgres"),
        )
        conn.autocommit = False
        cur = conn.cursor()

        cur.execute("CREATE SCHEMA IF NOT EXISTS datadoctor;")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS datadoctor.datasets (
                id SERIAL PRIMARY KEY,
                dataset_name TEXT NOT NULL,
                file_type TEXT,
                rows_count INTEGER,
                columns_count INTEGER,
                identity JSONB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS datadoctor.columns (
                id SERIAL PRIMARY KEY,
                dataset_id INTEGER REFERENCES datadoctor.datasets(id) ON DELETE CASCADE,
                column_name TEXT NOT NULL,
                data_type TEXT,
                missing_count INTEGER,
                unique_count INTEGER
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS datadoctor.quality_reports (
                id SERIAL PRIMARY KEY,
                dataset_id INTEGER REFERENCES datadoctor.datasets(id) ON DELETE CASCADE,
                completeness DOUBLE PRECISION,
                uniqueness DOUBLE PRECISION,
                validity DOUBLE PRECISION,
                consistency DOUBLE PRECISION,
                uniformity DOUBLE PRECISION,
                timeliness DOUBLE PRECISION,
                global_score DOUBLE PRECISION,
                issues JSONB,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS datadoctor.cleaning_actions (
                id SERIAL PRIMARY KEY,
                dataset_id INTEGER REFERENCES datadoctor.datasets(id) ON DELETE CASCADE,
                action_date TEXT,
                column_name TEXT,
                problem TEXT,
                rows_affected INTEGER,
                action TEXT,
                reason TEXT
            );
            """
        )

        cur.execute(
            """
            INSERT INTO datadoctor.datasets
                (dataset_name, file_type, rows_count, columns_count, identity)
            VALUES (%s, %s, %s, %s, %s::jsonb)
            RETURNING id;
            """,
            (
                filename,
                Path(filename).suffix.lower().replace(".", ""),
                len(df),
                len(df.columns),
                json.dumps(safe_json(identity), ensure_ascii=False),
            ),
        )
        dataset_id = cur.fetchone()[0]

        for column in df.columns:
            series = df[column]
            cur.execute(
                """
                INSERT INTO datadoctor.columns
                    (dataset_id, column_name, data_type, missing_count, unique_count)
                VALUES (%s, %s, %s, %s, %s);
                """,
                (
                    dataset_id,
                    str(column),
                    str(series.dtype),
                    int(series.isna().sum()),
                    int(series.nunique(dropna=True)),
                ),
            )

        scores = get_quality_scores(quality)
        issues_df = quality.get("issues", pd.DataFrame())
        issues_records = (
            issues_df.to_dict(orient="records")
            if isinstance(issues_df, pd.DataFrame)
            else issues_df
        )
        cur.execute(
            """
            INSERT INTO datadoctor.quality_reports
            (dataset_id, completeness, uniqueness, validity, consistency,
             uniformity, timeliness, global_score, issues)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb);
            """,
            (
                dataset_id,
                scores["Complétude"],
                scores["Unicité"],
                scores["Validité"],
                scores["Cohérence"],
                scores["Uniformité"],
                scores["Actualité"],
                float(quality.get("global_score", 0)),
                json.dumps(safe_json(issues_records), ensure_ascii=False),
            ),
        )

        for action in journal:
            cur.execute(
                """
                INSERT INTO datadoctor.cleaning_actions
                (dataset_id, action_date, column_name, problem,
                 rows_affected, action, reason)
                VALUES (%s,%s,%s,%s,%s,%s,%s);
                """,
                (
                    dataset_id,
                    str(action.get("date", "")),
                    str(action.get("column", "")),
                    str(action.get("problem", "")),
                    int(action.get("rows_affected", 0)),
                    str(action.get("action", "")),
                    str(action.get("reason", "")),
                ),
            )

        conn.commit()
        cur.close()
        conn.close()
        return True, f"Dataset enregistré dans PostgreSQL avec l'id {dataset_id}."
    except Exception as exc:
        try:
            conn.rollback()
            conn.close()
        except Exception:
            pass
        return False, f"Erreur PostgreSQL : {exc}"


def storage_mongodb(
    filename: str,
    df: pd.DataFrame,
    quality: dict,
    journal: list,
    identity: dict,
) -> tuple[bool, str]:
    """Stockage MongoDB dans les deux collections demandées."""
    try:
        from pymongo import MongoClient
    except ImportError:
        return False, "pymongo n'est pas installé."

    try:
        client = MongoClient(
            os.getenv("MONGODB_URI", "mongodb://localhost:27017/"),
            serverSelectionTimeoutMS=3000,
        )
        client.admin.command("ping")
        db = client[os.getenv("MONGODB_DB", "datadoctor")]

        metadata_doc = {
            "dataset_name": filename,
            "rows": int(len(df)),
            "columns": int(len(df.columns)),
            "column_names": [str(c) for c in df.columns],
            "identity": safe_json(identity),
            "created_at": datetime.now(),
        }
        metadata_result = db.datasets_metadata.insert_one(metadata_doc)

        issues_df = quality.get("issues", pd.DataFrame())
        if isinstance(issues_df, pd.DataFrame):
            records = issues_df.to_dict(orient="records")
        else:
            records = issues_df or []

        issue_docs = [
            {
                "dataset_id": str(metadata_result.inserted_id),
                "dataset_name": filename,
                "issue": safe_json(record),
                "created_at": datetime.now(),
            }
            for record in records
        ]
        if issue_docs:
            db.quality_issues.insert_many(issue_docs)

        client.close()
        return True, "Dataset et problèmes qualité enregistrés dans MongoDB."
    except Exception as exc:
        return False, f"Erreur MongoDB : {exc}"


# -----------------------------------------------------------------------------
# SIDEBAR
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown("# 🩺 DataDoctor")
    st.caption("Automated Data Quality Assessment & Cleaning")
    st.divider()

    page = st.radio(
        "Parcours du projet",
        [
            "🏠 Accueil",
            "01 · Choisir le projet",
            "02 · Collecter",
            "03 · Se méfier",
            "04 · SQL ou MongoDB",
            "05 · Mesurer la qualité",
            "06 · Nettoyer",
            "07 · Ranger & vérifier",
            "📥 Import & Profiling",
            "📊 Avant / Après",
            "📝 Journal",
            "📤 Export",
        ],
    )

    st.divider()
    st.markdown("**État du pipeline**")
    st.write("📄 Brut :", "✅" if st.session_state.df_raw is not None else "⏳")
    st.write("🔎 Qualité :", "✅" if st.session_state.quality_before is not None else "⏳")
    st.write("🧹 Nettoyage :", "✅" if st.session_state.df_clean is not None else "⏳")
    st.write("🗄️ Stockage :", "➡️ Étape 7")

# -----------------------------------------------------------------------------
# HEADER
# -----------------------------------------------------------------------------
st.markdown('<div class="main-title">🩺 DataDoctor</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="subtitle">Plateforme d’évaluation, de nettoyage et de contrôle de la qualité des données</div>',
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# HOME
# -----------------------------------------------------------------------------
if page == "🏠 Accueil":
    st.success("Projet Partie 1 — les 7 étapes sont intégrées dans le dashboard.")

    cols = st.columns(4)
    metrics = [
        ("01", "Choisir"),
        ("02", "Collecter"),
        ("03", "Se méfier"),
        ("04", "SQL / MongoDB"),
    ]
    for col, (num, label) in zip(cols, metrics):
        with col:
            st.markdown(
                f'<div class="step-card"><h3>{num}</h3><b>{label}</b><p class="small">Étape du projet</p></div>',
                unsafe_allow_html=True,
            )

    st.write("")
    cols = st.columns(3)
    metrics = [
        ("05", "Mesurer la qualité"),
        ("06", "Nettoyer"),
        ("07", "Ranger & vérifier"),
    ]
    for col, (num, label) in zip(cols, metrics):
        with col:
            st.markdown(
                f'<div class="step-card"><h3>{num}</h3><b>{label}</b><p class="small">Étape du projet</p></div>',
                unsafe_allow_html=True,
            )

    st.divider()
    st.subheader("Pipeline DataDoctor")
    st.code(
        """
1_brut/
   ↓
Validation du fichier
   ↓
Profiling + fiche d'identité
   ↓
8 questions de fiabilité
   ↓
6 dimensions de qualité
   ↓
Nettoyage contrôlé
   ↓
2_propre/
   ↓
Avant / Après + journal
   ↓
PostgreSQL + MongoDB
   ↓
Validation finale + export
        """.strip(),
        language="text",
    )

    st.info(
        "Règle fondamentale de la Partie 1 : le brut ne doit jamais être modifié. "
        "DataDoctor travaille sur une copie pour le nettoyage."
    )

# -----------------------------------------------------------------------------
# STEP 1
# -----------------------------------------------------------------------------
elif page == "01 · Choisir le projet":
    st.header("01 · Choisir le projet")
    st.markdown("### DataDoctor — Automated Data Quality Assessment and Cleaning Tool")

    st.write(
        "DataDoctor permet d'importer des fichiers CSV/Excel, d'évaluer leur qualité, "
        "de détecter les problèmes, de proposer/appliquer des corrections et de conserver "
        "un historique avant/après."
    )

    st.subheader("Les 5 critères du sujet")
    criteria = pd.DataFrame([
        ["Événements datés", "Commandes / transactions / dates", "Analyse temporelle"],
        ["Chiffres", "Prix / quantité / montant", "Calculs et comparaisons"],
        ["Au moins 4 choses reliées", "Clients / produits / commandes / transactions", "Tables, clés et JOIN"],
        ["Données souples", "Fiches, avis, listes, métadonnées", "MongoDB"],
        ["Données réellement obtenables", "CSV / Excel / collecte / open data", "Projet réalisable"],
    ], columns=["Critère", "Dans DataDoctor", "Pourquoi"])
    st.dataframe(criteria, use_container_width=True, hide_index=True)

    st.subheader("Les 5 questions métier")
    for i, question in enumerate(st.session_state.project_questions, 1):
        st.write(f"**Q{i}.** {question}")

    st.info("Une bonne question contient un chiffre + un axe + une période.")

# -----------------------------------------------------------------------------
# STEP 2
# -----------------------------------------------------------------------------
elif page == "02 · Collecter":
    st.header("02 · Collecter les données")
    st.write(
        "Les fichiers reçus sont placés dans `data/1_brut/`. Ils restent les originaux : "
        "aucun nettoyage n'est effectué directement dessus."
    )

    st.subheader("Formats acceptés")
    st.dataframe(
        pd.DataFrame([
            ["CSV", ".csv", "Table structurée"],
            ["Excel", ".xlsx / .xls", "Feuille structurée"],
        ], columns=["Format", "Extensions", "Utilisation"]),
        use_container_width=True,
        hide_index=True,
    )

    st.subheader("Taille minimale recommandée par le sujet")
    st.write("• Tables de référence : au moins 20 lignes")
    st.write("• Données événementielles : au moins 1 000 lignes sur au moins 12 mois")
    st.write("• Données souples JSON : au moins 100 documents")

    st.warning(
        "Pour une démonstration réaliste, évite un dataset 100 % propre : il faut des valeurs "
        "manquantes, doublons, formats différents ou valeurs impossibles à détecter."
    )

    st.subheader("Import rapide")
    uploaded = st.file_uploader(
        "Choisir un CSV ou Excel",
        type=["csv", "xlsx", "xls"],
        key="collector_uploader",
    )
    if uploaded is not None:
        if st.button("Importer dans DataDoctor", type="primary"):
            result = validate_and_load(uploaded)
            if not result.get("success", False):
                st.error(result.get("message", "Import impossible."))
            else:
                df = result["df"]
                st.session_state.df_raw = df.copy(deep=True)
                st.session_state.df_clean = None
                st.session_state.dataset_name = uploaded.name
                st.session_state.profile = profile_dataframe(df)
                st.session_state.quality_before = quality_report(df)
                st.session_state.quality_after = None
                st.session_state.cleaning_journal = []
                st.session_state.validation_result = None

                raw_path = save_raw_copy(df, uploaded.name)
                identity = make_identity(uploaded.name, df, getattr(uploaded, "size", None))
                identity_path = persist_identity(uploaded.name, identity)
                st.session_state.dataset_metadata = build_dataset_metadata(uploaded.name, df)
                st.session_state.dataset_metadata["identity"] = identity
                st.session_state.raw_saved_path = str(raw_path)

                st.success("Dataset importé et copie brute enregistrée.")
                st.write(f"Brut : `{raw_path}`")
                st.write(f"Fiche d'identité : `{identity_path}`")
                if result.get("warnings"):
                    for warning in result["warnings"]:
                        st.warning(str(warning))

    if st.session_state.df_raw is not None:
        st.subheader("Datasets actuellement chargés")
        df = st.session_state.df_raw
        c1, c2, c3 = st.columns(3)
        c1.metric("Lignes", len(df))
        c2.metric("Colonnes", len(df.columns))
        c3.metric("Taille mémoire", f"{df.memory_usage(deep=True).sum()/1024:.1f} KB")
        st.dataframe(df.head(10), use_container_width=True)

# -----------------------------------------------------------------------------
# STEP 3
# -----------------------------------------------------------------------------
elif page == "03 · Se méfier":
    st.header("03 · Se méfier d'un dataset")
    st.write("Cette page matérialise les 8 questions de fiabilité demandées dans le sujet.")

    if st.session_state.df_raw is None:
        st.info("Importe d'abord un dataset dans `02 · Collecter` ou `📥 Import & Profiling`.")
    else:
        filename = st.session_state.dataset_name or "dataset.csv"
        identity = st.session_state.dataset_metadata.get("identity", {})
        st.subheader("Fiche d'identité")

        identity = {
            "source": st.text_input("Source", identity.get("source", "")),
            "producer": st.text_input("Producteur", identity.get("producer", "")),
            "collection_date": st.text_input("Date de collecte / mise à jour", identity.get("collection_date", "")),
            "license": st.text_input("Droit d'utiliser / licence", identity.get("license", "")),
            "size": identity.get("size", ""),
            "personal_data": st.multiselect(
                "Données personnelles",
                options=list(st.session_state.df_raw.columns),
                default=[x for x in identity.get("personal_data", []) if x in st.session_state.df_raw.columns],
            ),
            "limitations": st.text_area("Limites / représentativité", identity.get("limitations", "")),
        }

        if st.button("Enregistrer la fiche d'identité"):
            path = persist_identity(filename, identity)
            st.session_state.dataset_metadata["identity"] = identity
            st.success(f"Fiche enregistrée : `{path}`")

        st.subheader("Les 8 contrôles")
        checks = check_eight_questions(filename, st.session_state.df_raw, identity)
        st.dataframe(checks, use_container_width=True, hide_index=True)

        st.caption(
            "La détection des données personnelles dans DataDoctor est une aide technique basée sur les noms de colonnes ; "
            "elle ne constitue pas une qualification juridique."
        )

# -----------------------------------------------------------------------------
# STEP 4
# -----------------------------------------------------------------------------
elif page == "04 · SQL ou MongoDB":
    st.header("04 · SQL ou MongoDB ?")

    st.subheader("Règle de décision")
    decision = pd.DataFrame([
        ["Même structure pour tous les éléments ?", "PostgreSQL", "MongoDB"],
        ["Fortement lié à d'autres données / JOIN ?", "PostgreSQL", "MongoDB possible"],
        ["Argent / stock / transactions ?", "PostgreSQL", "Les deux"],
        ["Bloc lu entièrement ?", "MongoDB", "PostgreSQL"],
        ["Listes / sous-objets / structure variable ?", "MongoDB", "PostgreSQL"],
    ], columns=["Question", "Si oui", "Si non"])
    st.dataframe(decision, use_container_width=True, hide_index=True)

    st.subheader("Architecture proposée pour DataDoctor")
    st.code(
        """
PostgreSQL
├── datasets
├── columns
├── quality_reports
└── cleaning_actions

MongoDB
├── datasets_metadata
└── quality_issues
        """.strip(),
        language="text",
    )

    st.success("La partie structurée et relationnelle va dans PostgreSQL ; les métadonnées souples et problèmes détaillés peuvent être conservés dans MongoDB.")

    st.subheader("Répartition des fichiers du projet")
    mapping = pd.DataFrame([
        ["clients.csv", "PostgreSQL", "Structure fixe + relations"],
        ["produits.csv / produits.xlsx", "PostgreSQL", "Référentiel produit"],
        ["commandes.csv", "PostgreSQL", "Relations client-produit + montants"],
        ["transactions.csv", "PostgreSQL", "Événements chiffrés et datés"],
        ["metadata / quality issues", "MongoDB", "Documents souples / listes / détails variables"],
    ], columns=["Fichier / objet", "Stockage", "Justification"])
    st.dataframe(mapping, use_container_width=True, hide_index=True)

    st.info("Le sujet demande au minimum 4 tables PostgreSQL et 2 collections MongoDB.")

# -----------------------------------------------------------------------------
# STEP 5
# -----------------------------------------------------------------------------
elif page == "05 · Mesurer la qualité":
    st.header("05 · Mesurer la qualité")

    if st.session_state.df_raw is None:
        st.info("Importe un dataset d'abord.")
    else:
        report = st.session_state.quality_before or quality_report(st.session_state.df_raw)
        scores = get_quality_scores(report)

        cols = st.columns(6)
        for col, (dimension, score) in zip(cols, scores.items()):
            with col:
                st.metric(dimension, f"{score:.1f}/100")
                st.caption(score_label(score))

        st.divider()
        st.metric("Score global", f"{float(report.get('global_score', 0)):.1f}/100")

        summary = report_summary(report)
        st.subheader("Résumé")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Lignes", summary["Lignes"])
        c2.metric("Colonnes", summary["Colonnes"])
        c3.metric("Valeurs manquantes", summary["Valeurs manquantes"])
        c4.metric("Doublons", summary["Doublons"])

        st.subheader("Les 6 dimensions")
        explanations = pd.DataFrame([
            ["Complétude", "Tout est rempli ?", "ville vide"],
            ["Unicité", "Chaque chose une seule fois ?", "client dupliqué"],
            ["Validité", "Les valeurs respectent les règles ?", "prix négatif / note > 5"],
            ["Cohérence", "Les fichiers sont-ils d'accord ?", "commande vers client inexistant"],
            ["Uniformité", "Même écriture partout ?", "casa / Casablanca / CASABLANCA"],
            ["Actualité", "Les données sont-elles à jour ?", "prix ancien"],
        ], columns=["Dimension", "Question", "Exemple"])
        st.dataframe(explanations, use_container_width=True, hide_index=True)

        st.subheader("Problèmes détectés")
        issues_df = report.get("issues", pd.DataFrame())
        if isinstance(issues_df, pd.DataFrame) and not issues_df.empty:
            st.dataframe(issues_df, use_container_width=True, hide_index=True)
        else:
            st.success("Aucun problème détecté par les règles actuelles.")

        st.subheader("Données personnelles détectées")
        personal = report.get("personal_data_columns", [])
        if personal:
            st.warning(", ".join(map(str, personal)))
        else:
            st.success("Aucune colonne personnelle détectée par l'heuristique.")

# -----------------------------------------------------------------------------
# STEP 6
# -----------------------------------------------------------------------------
elif page == "06 · Nettoyer":
    st.header("06 · Nettoyer les données")

    if st.session_state.df_raw is None:
        st.info("Importe un dataset d'abord.")
    else:
        st.info(
            "Le brut reste intact. Le nettoyage travaille sur une copie et produit un fichier dans `data/2_propre/`."
        )

        c1, c2, c3 = st.columns(3)
        remove_duplicates = c1.checkbox("Supprimer les doublons", True)
        trim = c2.checkbox("Supprimer les espaces", True)
        normalize_text = c3.checkbox("Normaliser le texte", True)

        c4, c5 = st.columns(2)
        decimal = c4.checkbox("Convertir les virgules décimales", True)
        dates = c5.checkbox("Normaliser les dates", True)

        if st.button("🧹 Lancer le nettoyage", type="primary"):
            with st.spinner("Nettoyage en cours..."):
                clean_df, journal = clean_dataframe(
                    st.session_state.df_raw,
                    remove_duplicates=remove_duplicates,
                    trim=trim,
                    decimal=decimal,
                    dates=dates,
                    normalize_text=normalize_text,
                )

            st.session_state.df_clean = clean_df
            st.session_state.cleaning_journal = journal
            st.session_state.quality_after = quality_report(clean_df)
            st.session_state.validation_result = validate_final_data(clean_df)

            filename = st.session_state.dataset_name or "dataset.csv"
            clean_name = f"clean_{Path(filename).stem}.csv"
            clean_path = save_clean_copy(clean_df, clean_name)
            st.session_state.clean_saved_path = str(clean_path)

            st.success("Nettoyage terminé.")
            st.write(f"Fichier propre : `{clean_path}`")

        if st.session_state.df_clean is not None:
            clean_df = st.session_state.df_clean
            st.subheader("Résultat")
            c1, c2, c3 = st.columns(3)
            c1.metric("Lignes avant", len(st.session_state.df_raw))
            c2.metric("Lignes après", len(clean_df))
            c3.metric("Actions", len(st.session_state.cleaning_journal))

            st.dataframe(clean_df.head(10), use_container_width=True)

            if st.session_state.validation_result is not None:
                st.subheader("Validation finale")
                st.json(safe_json(st.session_state.validation_result))

# -----------------------------------------------------------------------------
# STEP 7
# -----------------------------------------------------------------------------
elif page == "07 · Ranger & vérifier":
    st.header("07 · Ranger & vérifier")

    if st.session_state.df_raw is None:
        st.info("Importe et traite un dataset avant cette étape.")
    else:
        st.subheader("Contrôle avant / après")
        raw_rows = len(st.session_state.df_raw)
        clean_rows = len(st.session_state.df_clean) if st.session_state.df_clean is not None else None

        c1, c2, c3 = st.columns(3)
        c1.metric("Lignes brutes", raw_rows)
        c2.metric("Lignes propres", clean_rows if clean_rows is not None else "—")
        if clean_rows is not None:
            c3.metric("Différence", raw_rows - clean_rows)

        if st.session_state.df_clean is None:
            st.warning("Le nettoyage n'a pas encore été exécuté.")
        else:
            st.subheader("Pourquoi les lignes ont-elles changé ?")
            if raw_rows != clean_rows:
                st.write(
                    "La différence doit être expliquée par le journal de nettoyage, par exemple "
                    "la suppression de doublons exacts."
                )
            else:
                st.success("Le nombre de lignes est inchangé.")

            st.subheader("Contrôle du stockage")
            st.write("📁 Brut :", st.session_state.raw_saved_path or "non enregistré")
            st.write("📁 Propre :", st.session_state.clean_saved_path or "non enregistré")

            st.markdown("### PostgreSQL")
            if st.button("Enregistrer dans PostgreSQL"):
                ok, message = storage_postgresql(
                    st.session_state.dataset_name or "dataset.csv",
                    st.session_state.df_clean,
                    st.session_state.quality_after or quality_report(st.session_state.df_clean),
                    st.session_state.cleaning_journal,
                    st.session_state.dataset_metadata.get("identity", {}),
                )
                if ok:
                    st.success(message)
                else:
                    st.error(message)

            st.markdown("### MongoDB")
            if st.button("Enregistrer dans MongoDB"):
                ok, message = storage_mongodb(
                    st.session_state.dataset_name or "dataset.csv",
                    st.session_state.df_clean,
                    st.session_state.quality_after or quality_report(st.session_state.df_clean),
                    st.session_state.cleaning_journal,
                    st.session_state.dataset_metadata.get("identity", {}),
                )
                if ok:
                    st.success(message)
                else:
                    st.error(message)

            st.subheader("Validation finale")
            result = st.session_state.validation_result or validate_final_data(st.session_state.df_clean)
            st.json(safe_json(result))

# -----------------------------------------------------------------------------
# IMPORT & PROFILING
# -----------------------------------------------------------------------------
elif page == "📥 Import & Profiling":
    st.header("📥 Import & Profiling")

    uploaded = st.file_uploader(
        "CSV / Excel",
        type=["csv", "xlsx", "xls"],
        key="profiling_uploader",
    )

    if uploaded is not None and st.button("Analyser le fichier", type="primary"):
        result = validate_and_load(uploaded)
        if not result.get("success", False):
            st.error(result.get("message", "Import impossible."))
        else:
            df = result["df"]
            st.session_state.df_raw = df.copy(deep=True)
            st.session_state.df_clean = None
            st.session_state.dataset_name = uploaded.name
            st.session_state.profile = profile_dataframe(df)
            st.session_state.quality_before = quality_report(df)
            st.session_state.quality_after = None
            st.session_state.cleaning_journal = []
            st.session_state.validation_result = None
            identity = make_identity(uploaded.name, df, getattr(uploaded, "size", None))
            st.session_state.dataset_metadata = build_dataset_metadata(uploaded.name, df)
            st.session_state.dataset_metadata["identity"] = identity
            st.session_state.raw_saved_path = str(save_raw_copy(df, uploaded.name))
            persist_identity(uploaded.name, identity)
            st.success("Analyse terminée.")

    if st.session_state.df_raw is not None:
        st.subheader("Profiling des colonnes")
        profile = st.session_state.profile or profile_dataframe(st.session_state.df_raw)
        if isinstance(profile, pd.DataFrame):
            st.dataframe(profile, use_container_width=True, hide_index=True)
        else:
            st.json(safe_json(profile))

        st.subheader("Aperçu")
        st.dataframe(st.session_state.df_raw.head(10), use_container_width=True)

# -----------------------------------------------------------------------------
# BEFORE / AFTER
# -----------------------------------------------------------------------------
elif page == "📊 Avant / Après":
    st.header("📊 Avant / Après")

    if st.session_state.df_raw is None:
        st.info("Importe un dataset d'abord.")
    elif st.session_state.df_clean is None:
        st.warning("Lance le nettoyage dans l'étape 06.")
    else:
        raw = st.session_state.df_raw
        clean = st.session_state.df_clean

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Lignes avant", len(raw))
        c2.metric("Lignes après", len(clean))
        c3.metric("Colonnes avant", len(raw.columns))
        c4.metric("Colonnes après", len(clean.columns))

        st.subheader("Qualité avant")
        before = get_quality_scores(st.session_state.quality_before or quality_report(raw))
        st.dataframe(
            pd.DataFrame({"Dimension": list(before.keys()), "Score": list(before.values())}),
            use_container_width=True,
            hide_index=True,
        )

        st.subheader("Qualité après")
        after = get_quality_scores(st.session_state.quality_after or quality_report(clean))
        st.dataframe(
            pd.DataFrame({"Dimension": list(after.keys()), "Score": list(after.values())}),
            use_container_width=True,
            hide_index=True,
        )

        st.subheader("Aperçu brut")
        st.dataframe(raw.head(5), use_container_width=True)

        st.subheader("Aperçu propre")
        st.dataframe(clean.head(5), use_container_width=True)

# -----------------------------------------------------------------------------
# JOURNAL
# -----------------------------------------------------------------------------
elif page == "📝 Journal":
    st.header("📝 Journal de nettoyage")

    journal = st.session_state.cleaning_journal
    if not journal:
        st.info("Aucune action de nettoyage enregistrée.")
    else:
        journal_df = pd.DataFrame(journal)
        st.dataframe(journal_df, use_container_width=True, hide_index=True)

        st.subheader("Résumé des actions")
        if "problem" in journal_df.columns:
            st.bar_chart(journal_df["problem"].value_counts())

        st.info(
            "Chaque correction doit être traçable : problème, nombre de lignes, action et raison."
        )

# -----------------------------------------------------------------------------
# EXPORT
# -----------------------------------------------------------------------------
elif page == "📤 Export":
    st.header("📤 Export")

    df = st.session_state.df_clean
    if df is None:
        st.warning("Aucune donnée propre disponible. Exécute d'abord le nettoyage.")
    else:
        filename = st.session_state.dataset_name or "dataset.csv"

        st.subheader("Télécharger le dataset propre")
        st.download_button(
            "⬇️ Télécharger CSV",
            data=dataframe_to_csv_bytes(df),
            file_name=f"clean_{Path(filename).stem}.csv",
            mime="text/csv",
        )

        st.download_button(
            "⬇️ Télécharger Excel",
            data=dataframe_to_excel_bytes(df),
            file_name=f"clean_{Path(filename).stem}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

        st.subheader("Export du journal")
        journal_df = pd.DataFrame(st.session_state.cleaning_journal)
        if not journal_df.empty:
            st.download_button(
                "⬇️ Télécharger le journal CSV",
                data=journal_df.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"cleaning_log_{Path(filename).stem}.csv",
                mime="text/csv",
            )

        st.subheader("Export du rapport qualité")
        report = st.session_state.quality_after or quality_report(df)
        report_export = {
            "dataset": filename,
            "created_at": datetime.now().isoformat(),
            "quality": safe_json(report),
            "cleaning_actions": safe_json(st.session_state.cleaning_journal),
        }
        st.download_button(
            "⬇️ Télécharger le rapport JSON",
            data=json.dumps(report_export, ensure_ascii=False, indent=2).encode("utf-8"),
            file_name=f"quality_report_{Path(filename).stem}.json",
            mime="application/json",
        )

# -----------------------------------------------------------------------------
# FOOTER
# -----------------------------------------------------------------------------
st.divider()
st.caption(
    "DataDoctor · Partie 1 : Choisir → Collecter → Se méfier → SQL/MongoDB → Qualité → Nettoyage → Ranger & vérifier"
)
