"""
Prépare le dossier data/1_brut/ à partir du dataset Olist (Kaggle).

Ce script NE NETTOIE RIEN : il prend un échantillon de commandes de 2017,
garde toutes les lignes liées (clients, produits, paiements, avis)
et les enregistre tels quels, avec les noms de fichiers du projet.

Utilisation (dans le dossier DataDoctor) :
    python preparer_brut.py "C:\\chemin\\vers\\olist" data\\1_brut
"""

import json
import sys
from pathlib import Path

import pandas as pd

NB_COMMANDES = 2000   # taille de l'échantillon
ANNEE = 2017          # année étudiée (12 mois complets)
GRAINE = 42           # pour obtenir toujours le même échantillon


def lire(dossier: Path, nom: str) -> pd.DataFrame:
    # dtype=str : on lit tout en texte, comme une table de transit
    return pd.read_csv(dossier / nom, dtype=str, keep_default_na=False)


def main(dossier_olist: str, dossier_sortie: str) -> None:
    src = Path(dossier_olist)
    out = Path(dossier_sortie)
    out.mkdir(parents=True, exist_ok=True)

    commandes = lire(src, "olist_orders_dataset.csv")
    clients = lire(src, "olist_customers_dataset.csv")
    lignes = lire(src, "olist_order_items_dataset.csv")
    produits = lire(src, "olist_products_dataset.csv")
    paiements = lire(src, "olist_order_payments_dataset.csv")
    avis = lire(src, "olist_order_reviews_dataset.csv")

    # 1. Les commandes passées pendant l'année choisie
    annee = commandes["order_purchase_timestamp"].str[:4] == str(ANNEE)
    commandes = commandes[annee]
    commandes = commandes.sample(n=min(NB_COMMANDES, len(commandes)), random_state=GRAINE)
    ids_commandes = set(commandes["order_id"])

    # 2. Tout ce qui est lié à ces commandes
    lignes = lignes[lignes["order_id"].isin(ids_commandes)]
    paiements = paiements[paiements["order_id"].isin(ids_commandes)]
    avis = avis[avis["order_id"].isin(ids_commandes)]
    clients = clients[clients["customer_id"].isin(set(commandes["customer_id"]))]
    produits = produits[produits["product_id"].isin(set(lignes["product_id"]))]

    # 3. Les CSV, avec les noms du projet (contenu inchangé)
    fichiers = {
        "clients.csv": clients,
        "produits.csv": produits,
        "commandes.csv": commandes,
        "lignes_commande.csv": lignes,
        "transactions.csv": paiements,
    }
    for nom, df in fichiers.items():
        df.to_csv(out / nom, index=False, encoding="utf-8")

    # 4. avis.json : un document par avis.
    #    Les champs vides ne sont pas écrits : les documents n'ont donc
    #    pas tous les mêmes champs (données « souples » pour MongoDB).
    documents = []
    for ligne in avis.to_dict(orient="records"):
        documents.append({cle: val for cle, val in ligne.items() if val != ""})
    with open(out / "avis.json", "w", encoding="utf-8") as f:
        json.dump(documents, f, ensure_ascii=False, indent=2)

    # 5. Bilan à recopier dans les fiches d'identité
    print(f"Commandes de {ANNEE} retenues : {len(commandes)}")
    for nom, df in fichiers.items():
        print(f"{nom:22} {len(df):6} lignes  {len(df.columns):3} colonnes")
    print(f"{'avis.json':22} {len(documents):6} documents")
    dates = commandes["order_purchase_timestamp"].str[:7]
    print(f"Période : de {dates.min()} à {dates.max()} ({dates.nunique()} mois)")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1], sys.argv[2])