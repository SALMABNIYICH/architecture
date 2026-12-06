// DataDoctor - MongoDB
// collections.js
// À exécuter dans mongosh après avoir sélectionné la base "datadoctor".

use datadoctor;

db.datasets_metadata.drop();
db.quality_issues.drop();

db.createCollection("datasets_metadata");
db.createCollection("quality_issues");

// Index utiles
db.datasets_metadata.createIndex({ dataset_name: 1 }, { unique: true });
db.datasets_metadata.createIndex({ imported_at: -1 });

db.quality_issues.createIndex({ dataset_name: 1 });
db.quality_issues.createIndex({ severity: 1 });
db.quality_issues.createIndex({ type: 1 });

// Métadonnées des 4 datasets
db.datasets_metadata.insertMany([
  {
    dataset_name: "clients",
    filename: "clients.csv",
    format: "CSV",
    source: "Données synthétiques générées pour le projet DataDoctor",
    producer: "Équipe DataDoctor",
    collection_date: ISODate("2026-04-20"),
    license: "Projet pédagogique - usage interne",
    personal_data: true,
    personal_data_fields: ["prenom","nom","email","telephone","ville","age"],
    rows_before: 21,
    columns: 8,
    limitations: [
      "Données fictives",
      "Anomalies volontairement introduites"
    ],
    imported_at: new Date()
  },
  {
    dataset_name: "produits",
    filename: "produits.csv",
    format: "CSV",
    source: "Données synthétiques générées pour le projet DataDoctor",
    producer: "Équipe DataDoctor",
    collection_date: ISODate("2026-04-20"),
    license: "Projet pédagogique - usage interne",
    personal_data: false,
    personal_data_fields: [],
    rows_before: 21,
    columns: 6,
    limitations: [
      "Données fictives",
      "Anomalies volontairement introduites"
    ],
    imported_at: new Date()
  },
  {
    dataset_name: "commandes",
    filename: "commandes.csv",
    format: "CSV",
    source: "Données synthétiques générées pour le projet DataDoctor",
    producer: "Équipe DataDoctor",
    collection_date: ISODate("2026-04-20"),
    license: "Projet pédagogique - usage interne",
    personal_data: true,
    personal_data_fields: ["client_id"],
    rows_before: 21,
    columns: 8,
    limitations: [
      "Données fictives",
      "Une référence client inexistante et des anomalies sont présentes"
    ],
    imported_at: new Date()
  },
  {
    dataset_name: "transactions",
    filename: "transactions.csv",
    format: "CSV",
    source: "Données synthétiques générées pour le projet DataDoctor",
    producer: "Équipe DataDoctor",
    collection_date: ISODate("2026-04-20"),
    license: "Projet pédagogique - usage interne",
    personal_data: true,
    personal_data_fields: ["client_id"],
    rows_before: 21,
    columns: 8,
    limitations: [
      "Données fictives",
      "Anomalies de montant, statut et date volontairement introduites"
    ],
    imported_at: new Date()
  }
]);

print("Collections et métadonnées créées.");
printjson(db.datasets_metadata.find().toArray());
