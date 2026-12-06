// =====================================================================
// DataDoctor · Partie 1 · Étape 7 · MongoDB
// 01_nettoyage.js : nettoyer les avis, construire les fiches produits,
// contrôler, puis créer les index.
//
// Avant de lancer ce script, dans Compass, base « datadoctor » :
//   - collection avis         <- data/1_brut/avis.json
//   - collection produits_brut <- data/1_brut/produits.csv   (temporaire)
//   - collection lignes_brut   <- data/1_brut/lignes_commande.csv (temporaire)
//
// Lancement : coller le script dans le shell >_ de Compass,
// ou dans mongosh : load("C:/Users/.../DataDoctor/mongodb/01_nettoyage.js")
// =====================================================================

db = db.getSiblingDB("datadoctor");

// Sécurité : le script ne marche qu'une fois, sur des données fraîchement
// importées. Pour le relancer : supprimer avis et fiches_produits,
// puis réimporter les 3 fichiers.
if (db.produits_brut.countDocuments() === 0 || db.lignes_brut.countDocuments() === 0
    || db.avis.countDocuments({ review_id: { $exists: true } }) === 0) {
  throw new Error("Importez d'abord avis, produits_brut et lignes_brut dans Compass.");
}

print("=== Avant nettoyage ===");
print("avis          : " + db.avis.countDocuments());
print("produits_brut : " + db.produits_brut.countDocuments());
print("lignes_brut   : " + db.lignes_brut.countDocuments());


// ---------------------------------------------------------------------
// 1. AVIS : noms en français, vrais types, champs vides supprimés
// ---------------------------------------------------------------------
// Dans avis.json, tout est du texte : la note "5" n'est pas un nombre,
// les dates ne sont pas des dates. On convertit, et on renomme.
db.avis.updateMany({}, [
  { $set: {
      avis_id:      "$review_id",
      commande_id:  "$order_id",
      note:         { $convert: { input: "$review_score", to: "int",
                                  onError: null, onNull: null } },
      titre:        { $trim: { input: { $ifNull: ["$review_comment_title", ""] } } },
      texte:        { $trim: { input: { $ifNull: ["$review_comment_message", ""] } } },
      date_avis:    { $dateFromString: { dateString: "$review_creation_date",
                                         format: "%Y-%m-%d %H:%M:%S",
                                         onError: null, onNull: null } },
      date_reponse: { $dateFromString: { dateString: "$review_answer_timestamp",
                                         format: "%Y-%m-%d %H:%M:%S",
                                         onError: null, onNull: null } }
  } },
  { $unset: ["review_id", "order_id", "review_score", "review_comment_title",
             "review_comment_message", "review_creation_date",
             "review_answer_timestamp"] }
]);

// Un titre ou un texte vide ne sert à rien : on enlève le champ
// (règle du prof : on n'invente rien, on retire ce qui est vide)
const sansTitre = db.avis.updateMany({ titre: "" }, { $unset: { titre: "" } }).modifiedCount;
const sansTexte = db.avis.updateMany({ texte: "" }, { $unset: { texte: "" } }).modifiedCount;
print("titres vides retirés : " + sansTitre);
print("textes vides retirés : " + sansTexte);


// ---------------------------------------------------------------------
// 2. AVIS : ajouter le produit concerné (référence vers fiches_produits)
// ---------------------------------------------------------------------
// L'avis porte sur une commande. On va chercher le produit de cette
// commande dans lignes_brut, et on le note dans l'avis : produit_id.
db.avis.aggregate([
  { $lookup: { from: "lignes_brut", localField: "commande_id",
               foreignField: "order_id", as: "lignes" } },
  { $set: { produit_id:  { $arrayElemAt: ["$lignes.product_id", 0] },
            nb_produits: { $size: "$lignes" } } },
  { $unset: "lignes" },
  { $merge: { into: "avis", on: "_id", whenMatched: "replace" } }
]);
// Commande sans produit (annulée ou indisponible) : pas de produit_id
db.avis.updateMany({ produit_id: null }, { $unset: { produit_id: "" } });


// ---------------------------------------------------------------------
// 3. FICHES PRODUITS : une fiche par produit, caractéristiques variables
// ---------------------------------------------------------------------
// - la catégorie est écrite comme dans PostgreSQL :
//   cama_mesa_banho -> Cama Mesa Banho ; vide -> Inconnue
// - les mesures vont dans un sous-objet « caracteristiques »
// - une mesure vide n'est pas écrite : les fiches n'ont donc pas
//   toutes les mêmes champs (c'est pour ça qu'on a choisi MongoDB)
// - les colonnes mal nommées « lenght » sont renommées en français
db.produits_brut.aggregate([
  { $set: {
      cat: { $trim: { input: { $toString: { $ifNull: ["$product_category_name", ""] } } } }
  } },
  { $project: {
      _id: "$product_id",
      categorie: {
        $cond: [
          { $eq: ["$cat", ""] },
          "Inconnue",
          { $reduce: {                       // majuscule au début de chaque mot
              input: { $split: [{ $replaceAll: { input: "$cat", find: "_", replacement: " " } }, " "] },
              initialValue: "",
              in: { $concat: [
                "$$value",
                { $cond: [{ $eq: ["$$value", ""] }, "", " "] },
                { $toUpper: { $substrCP: ["$$this", 0, 1] } },
                { $substrCP: ["$$this", 1, { $strLenCP: "$$this" }] }
              ] }
          } }
        ]
      },
      caracteristiques: {
        $arrayToObject: {
          $filter: {
            input: { $objectToArray: {
              poids_g:              { $convert: { input: "$product_weight_g",           to: "int", onError: null, onNull: null } },
              longueur_cm:          { $convert: { input: "$product_length_cm",          to: "int", onError: null, onNull: null } },
              hauteur_cm:           { $convert: { input: "$product_height_cm",          to: "int", onError: null, onNull: null } },
              largeur_cm:           { $convert: { input: "$product_width_cm",           to: "int", onError: null, onNull: null } },
              nb_photos:            { $convert: { input: "$product_photos_qty",         to: "int", onError: null, onNull: null } },
              longueur_nom:         { $convert: { input: "$product_name_lenght",        to: "int", onError: null, onNull: null } },
              longueur_description: { $convert: { input: "$product_description_lenght", to: "int", onError: null, onNull: null } }
            } },
            cond: { $ne: ["$$this.v", null] }
          }
        }
      }
  } },
  { $out: "fiches_produits" }
]);


// ---------------------------------------------------------------------
// 4. CONTRÔLES (chiffres pour le journal)
// ---------------------------------------------------------------------
print("=== Après nettoyage ===");
print("avis            : " + db.avis.countDocuments());
print("fiches_produits : " + db.fiches_produits.countDocuments() + "  (attendu : 1671)");

// note hors de 1 à 5 (attendu : 0)
print("notes hors 1-5  : " + db.avis.countDocuments(
  { $or: [{ note: { $lt: 1 } }, { note: { $gt: 5 } }, { note: null }] }));

print("avis sans texte : " + db.avis.countDocuments({ texte: { $exists: false } }));
print("avis sans produit (commande sans produit) : " +
      db.avis.countDocuments({ produit_id: { $exists: false } }));
print("fiches « Inconnue » : " + db.fiches_produits.countDocuments({ categorie: "Inconnue" }));
print("fiches sans poids   : " +
      db.fiches_produits.countDocuments({ "caracteristiques.poids_g": { $exists: false } }));

// Doublons : un même avis_id deux fois ? une commande avec deux avis ?
print("avis_id en double :");
printjson(db.avis.aggregate([
  { $group: { _id: "$avis_id", nb: { $sum: 1 } } },
  { $match: { nb: { $gt: 1 } } }
]).toArray());
print("commandes avec plusieurs avis :");
printjson(db.avis.aggregate([
  { $group: { _id: "$commande_id", nb: { $sum: 1 } } },
  { $match: { nb: { $gt: 1 } } }
]).toArray());


// ---------------------------------------------------------------------
// 5. INDEX sur les champs les plus cherchés
// ---------------------------------------------------------------------
db.avis.createIndex({ produit_id: 1 });
db.avis.createIndex({ commande_id: 1 });
db.fiches_produits.createIndex({ categorie: 1 });
print("index créés");


// ---------------------------------------------------------------------
// 6. On supprime les collections temporaires
// ---------------------------------------------------------------------
db.produits_brut.drop();
db.lignes_brut.drop();
print("collections temporaires supprimées : terminé");