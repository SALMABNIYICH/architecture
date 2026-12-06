"""
Crée une fiche d'identité JSON pour chaque fichier de data/1_brut/.

La taille (octets, lignes, colonnes) est calculée automatiquement.
Le reste (source, licence, limites) est écrit ci-dessous : relisez-le
et corrigez-le si la page Kaggle dit autre chose.

Utilisation (dans le dossier DataDoctor) :
    python creer_fiches.py data\\1_brut
"""

import json
import sys
from pathlib import Path

import pandas as pd

# --- À vérifier sur la page Kaggle du dataset ---------------------------
SOURCE = ("Kaggle : « Brazilian E-Commerce Public Dataset by Olist » "
          "(échantillon de 2 000 commandes de 2017, tiré par preparer_brut.py)")
PRODUCTEUR = "Olist (boutique en ligne brésilienne), publié sur Kaggle"
DATE = "commandes de 2016 à 2018 ; échantillon limité à l'année 2017"
LICENCE = "CC BY-NC-SA 4.0 (usage non commercial, citer Olist)"
# -------------------------------------------------------------------------

FICHES = {
    "clients.csv": {
        "personal_data": ["customer_id", "customer_unique_id",
                          "customer_zip_code_prefix", "customer_city", "customer_state"],
        "personal_data_note": "pas de nom ni de téléphone : les clients sont "
                              "anonymisés par Olist (identifiants codés).",
        "limitations": [
            "Clients brésiliens uniquement : pas représentatif du Maroc.",
            "Seuls les clients ayant commandé dans l'échantillon sont présents.",
        ],
    },
    "produits.csv": {
        "personal_data": [],
        "limitations": [
            "Catégories écrites en portugais.",
            "Noms de colonnes avec une faute d'origine (« lenght »).",
            "Pas de nom de produit, seulement une catégorie et des mesures.",
        ],
    },
    "commandes.csv": {
        "personal_data": ["customer_id"],
        "limitations": [
            "Échantillon aléatoire : 2 000 commandes sur environ 45 000 en 2017.",
            "Dates de livraison absentes pour les commandes non livrées.",
        ],
    },
    "lignes_commande.csv": {
        "personal_data": [],
        "limitations": [
            "Prix en réals brésiliens (BRL), pas en dirhams.",
            "Une commande peut avoir plusieurs lignes (plusieurs produits).",
        ],
    },
    "transactions.csv": {
        "personal_data": [],
        "limitations": [
            "Montants en BRL.",
            "Une commande peut être payée en plusieurs fois ou avec un bon d'achat.",
        ],
    },
    "avis.json": {
        "personal_data": ["review_comment_message"],
        "personal_data_note": "le commentaire est un texte libre : il peut "
                              "contenir un prénom écrit par le client.",
        "limitations": [
            "Textes en portugais.",
            "Beaucoup d'avis sans titre ni commentaire (seulement une note).",
            "Seuls les clients volontaires laissent un avis.",
        ],
    },
}


def taille(chemin: Path) -> str:
    octets = chemin.stat().st_size
    if chemin.suffix == ".json":
        docs = json.loads(chemin.read_text(encoding="utf-8"))
        champs = {cle for doc in docs for cle in doc}
        return f"{octets} octets, {len(docs)} documents, jusqu'à {len(champs)} champs"
    df = pd.read_csv(chemin, dtype=str)
    return f"{octets} octets, {len(df)} lignes, {len(df.columns)} colonnes"


def main(dossier: str) -> None:
    brut = Path(dossier)
    sortie = brut / "identities"
    sortie.mkdir(exist_ok=True)

    for nom, infos in FICHES.items():
        chemin = brut / nom
        if not chemin.exists():
            print(f"absent : {nom}")
            continue
        fiche = {
            "file": nom,
            "source": SOURCE,
            "producer": PRODUCTEUR,
            "collection_date": DATE,
            "license": LICENCE,
            "size": taille(chemin),
            **infos,
        }
        cible = sortie / (Path(nom).stem + "_identity.json")
        cible.write_text(json.dumps(fiche, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{cible.name:32} {fiche['size']}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1])