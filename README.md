# DataDoctor

Import CSV/Excel → profiling → six dimensions of quality → cleaning → validation → PostgreSQL/MongoDB → export.

## Lancer
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py

## PostgreSQL
Créer la base `datadoctor`, puis exécuter `sql/01_create_schema.sql` et `sql/02_create_tables.sql`.

## MongoDB
Lancer MongoDB puis exécuter `mongodb/collections.js` dans mongosh.

## Données
Les originaux vont dans `data/1_brut/`. Les copies nettoyées vont dans `data/2_propre/`.
