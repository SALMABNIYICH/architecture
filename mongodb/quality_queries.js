// DataDoctor - MongoDB
// quality_queries.js

use datadoctor;

// 1. Lister les datasets
db.datasets_metadata.find(
  {},
  {
    _id: 0,
    dataset_name: 1,
    filename: 1,
    format: 1,
    personal_data: 1,
    rows_before: 1,
    columns: 1
  }
).sort({ dataset_name: 1 });

// 2. Datasets contenant des données personnelles
db.datasets_metadata.find(
  { personal_data: true },
  {
    _id: 0,
    dataset_name: 1,
    personal_data_fields: 1
  }
);

// 3. Problèmes par gravité
db.quality_issues.aggregate([
  {
    $group: {
      _id: "$severity",
      count: { $sum: 1 }
    }
  },
  { $sort: { count: -1 } }
]);

// 4. Problèmes par dataset
db.quality_issues.aggregate([
  {
    $group: {
      _id: "$dataset_name",
      total_issues: { $sum: 1 }
    }
  },
  { $sort: { total_issues: -1 } }
]);

// 5. Problèmes de valeurs manquantes
db.quality_issues.find({
  type: "missing"
}).sort({
  dataset_name: 1,
  column: 1
});

// 6. Problèmes de doublons
db.quality_issues.find({
  type: "duplicate"
});

// 7. Problèmes de validité
db.quality_issues.find({
  type: "invalid"
});

// 8. Problèmes d'uniformité
db.quality_issues.find({
  type: "uniformity"
});

// 9. Exemple de documents d'anomalies à insérer
db.quality_issues.insertMany([
  {
    dataset_name: "clients",
    type: "missing",
    severity: "medium",
    column: "ville",
    row_reference: 11,
    message: "Valeur manquante détectée dans la colonne ville.",
    detected_at: new Date(),
    resolved: false
  },
  {
    dataset_name: "clients",
    type: "invalid",
    severity: "high",
    column: "email",
    row_reference: 5,
    message: "Adresse email invalide.",
    detected_at: new Date(),
    resolved: false
  },
  {
    dataset_name: "clients",
    type: "invalid",
    severity: "critical",
    column: "age",
    row_reference: 13,
    message: "Âge impossible : valeur supérieure à 120.",
    detected_at: new Date(),
    resolved: false
  },
  {
    dataset_name: "produits",
    type: "invalid",
    severity: "critical",
    column: "prix",
    row_reference: 4,
    message: "Prix négatif détecté.",
    detected_at: new Date(),
    resolved: false
  },
  {
    dataset_name: "commandes",
    type: "invalid",
    severity: "high",
    column: "client_id",
    row_reference: 6,
    message: "Référence client inexistante : C999.",
    detected_at: new Date(),
    resolved: false
  },
  {
    dataset_name: "transactions",
    type: "invalid",
    severity: "critical",
    column: "montant",
    row_reference: 19,
    message: "Montant négatif détecté.",
    detected_at: new Date(),
    resolved: false
  }
]);

print("Requêtes MongoDB prêtes.");
