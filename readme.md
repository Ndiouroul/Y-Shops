# Y-SHOPS
## README — Spécifications fonctionnelles et règles métier

**Version :** 1.0 — Document initial de référence  
**Projet :** Y-Shops  
**Nature :** Plateforme de commerce, de gestion commerciale et de mise en relation  
**Statut :** Base fonctionnelle pour le développement

---

# 1. Présentation générale

## 1.1. Vision du projet

Y-Shops est une plateforme destinée à accompagner les commerçants dans la gestion de leurs activités commerciales, la présentation de leurs produits sur Internet, la gestion de leurs boutiques et l'interaction avec leurs clients, fournisseurs et partenaires.

Le projet repose sur deux environnements complémentaires :

- Un environnement local permettant au commerçant de gérer son activité, ses stocks, sa comptabilité, ses ventes, ses achats et ses opérations quotidiennes.
- Un environnement en ligne permettant de publier des boutiques, présenter des produits, recevoir des demandes et développer sa visibilité commerciale.

Ces deux environnements peuvent être utilisés indépendamment ou conjointement.

Y-Shops doit également proposer des services d'intelligence artificielle, des mécanismes de contribution GPU, un système de rémunération, une messagerie interne, des notifications et des outils d'analyse commerciale.

L'objectif est de proposer une plateforme modulaire dans laquelle chaque commerçant souscrit uniquement aux fonctionnalités et capacités dont il a besoin.

## 1.2. Principes fondamentaux

Y-Shops repose sur les principes suivants :

1. La gestion locale ne doit pas être obligatoire pour vendre en ligne.
2. La publication en ligne ne doit pas être obligatoire pour utiliser la gestion locale.
3. Les capacités des boutiques sont définies par les packages souscrits.
4. Le nombre total de produits est une capacité globale répartissable entre les boutiques.
5. Les données commerciales appartiennent au commerçant.
6. Les modifications importantes doivent être traçables.
7. Les opérations financières doivent être vérifiables.
8. Les services consommés doivent être facturés selon leur utilisation.
9. Les ressources GPU peuvent être apportées par des commerçants ou des contributeurs indépendants.
10. Les permissions doivent dépendre du rôle et du périmètre de responsabilité de chaque utilisateur.

---

# 2. Les différents modes d'utilisation

Y-Shops propose trois possibilités commerciales.

## 2.1. Mode A : gestion locale uniquement

Ce mode s'adresse aux commerçants qui souhaitent disposer d'un logiciel de gestion commerciale sans publier leurs produits sur Internet.

Fonctionnalités :

- Gestion des stocks.
- Gestion des produits.
- Gestion des achats.
- Gestion des ventes.
- Gestion des recettes et dépenses.
- Gestion des fournisseurs.
- Gestion des factures.
- Gestion des inventaires.
- Comptabilité.
- Historique des opérations.
- Rapports journaliers, hebdomadaires et mensuels.

**Tarification : 10 000 FCFA par mois.**

La gestion locale fonctionne avec une base de données propre à l'environnement du commerçant.

Un utilisateur qui ne souhaite pas gérer de stock n'est pas obligé de souscrire à cette option.

## 2.2. Mode B : boutiques en ligne uniquement

Ce mode s'adresse aux commerçants qui souhaitent simplement disposer d'une ou plusieurs boutiques sur Y-Shops.

Fonctionnalités :

- Création de boutiques.
- Publication de produits.
- Présentation des catalogues.
- Consultation des boutiques.
- Génération de QR codes.
- Réception de demandes et interactions commerciales.
- Gestion de la visibilité.
- Statistiques de popularité.
- Messagerie et notifications.

Aucun abonnement de gestion locale n'est obligatoire.

Un commerçant peut ainsi vendre des produits provenant d'un fournisseur ou d'un stock géré par une autre entreprise.

## 2.3. Mode C : gestion locale et boutiques en ligne

Ce mode combine les deux précédents.

Le commerçant dispose :

- De son logiciel local.
- De sa comptabilité.
- De sa gestion de stock.
- De ses boutiques en ligne.
- De ses capacités de publication.
- De ses fonctionnalités de gestion commerciale.

Les deux composantes sont facturées indépendamment.

Exemple :

- Gestion locale : 10 000 FCFA/mois.
- Package en ligne : 20 000 FCFA/mois.
- Total fixe : 30 000 FCFA/mois.

Les consommations variables, notamment les services IA, sont facturées séparément.

---

# 3. Système de packages des boutiques en ligne

## 3.1. Principe général

Le commerçant souscrit un package qui lui donne accès à deux capacités :

- Un nombre maximal de boutiques.
- Un nombre maximal de produits publiables sur l'ensemble de ses boutiques.

Le quota de produits est global et librement répartissable.

Il n'existe pas d'obligation de répartir équitablement les produits entre les boutiques.

Exemple :

Un package autorisant cinq boutiques et cent produits permet :

- Une boutique avec cent produits.
- Deux boutiques avec trente et soixante-dix produits.
- Trois boutiques avec vingt, trente et cinquante produits.
- Cinq boutiques avec vingt produits chacune.

La seule règle est que le nombre de boutiques utilisées et le nombre total de produits publiés ne dépassent jamais les capacités disponibles.

## 3.2. Grille tarifaire initiale

| Package | Boutiques max. | Produits par boutique (référence) | Capacité globale | Prix mensuel |
|---|---:|---:|---:|---:|
| Découverte | 1 | 2 | 2 | Gratuit |
| Classic | 2 | 5 | 10 | 5 000 FCFA |
| Extra | 3 | 10 | 30 | 10 000 FCFA |
| Premium | 4 | 15 | 60 | 15 000 FCFA |
| Supérieur | 5 | 20 | 100 | 20 000 FCFA |
| Gold | 6 | 25 | 150 | 25 000 FCFA |
| Diamond | 7 | 30 | 210 | 30 000 FCFA |
| Elite | 8 | 35 | 280 | 35 000 FCFA |

La progression tarifaire continue selon le même principe : une boutique supplémentaire, cinq produits de référence supplémentaires par boutique et 5 000 FCFA supplémentaires par palier.

Les capacités globales sont calculées par :

- Pour le palier payant N : nombre maximal de boutiques = N.
- Produits totaux = 5 × N × (N - 1).
- Prix mensuel = 5 000 × (N - 1).

Le package gratuit constitue une exception avec une boutique et deux produits.

Les valeurs de la grille représentent des capacités de référence, pas des quotas individuels obligatoires par boutique.

## 3.3. Calcul automatique des packages

Y-Shops doit disposer d'un moteur de dimensionnement commercial.

Le commerçant peut indiquer :

- Le nombre de boutiques souhaitées.
- Le nombre total de produits à publier.

Le système calcule automatiquement le package le moins coûteux satisfaisant les deux contraintes.

Exemple :

Besoin exprimé :
- Cinq boutiques.
- Cent produits au total.

Résultat :
- Package Supérieur.
- Cinq boutiques disponibles.
- Cent produits disponibles.
- Prix : 20 000 FCFA/mois.

Le système peut également présenter les capacités restantes et proposer un package supérieur si le commerçant prévoit une croissance de son activité.

## 3.4. Attribution et utilisation des capacités

Les capacités ne sont pas attribuées définitivement à une boutique.

Le propriétaire peut :

- Créer une boutique.
- Ajouter des produits.
- Répartir ses produits entre les boutiques.
- Réorganiser cette répartition.
- Désactiver une boutique.
- Réactiver une boutique.
- Modifier la visibilité de ses produits.

Toute opération doit respecter les capacités cumulées disponibles.

---

# 4. Abonnements, renouvellements et expiration

## 4.1. Paiement des packages

Les packages en ligne sont payés au moment de leur souscription.

Le commerçant achète un package et dispose de ses capacités pendant trente jours.

Il ne s'agit pas d'une facturation postpayée.

## 4.2. Notifications d'expiration

À l'approche de l'expiration, Y-Shops informe le commerçant.

Les notifications doivent être transmises par :

- Messagerie interne.
- Notification mobile.
- Email.
- SMS, notamment pendant les dernières vingt-quatre heures.

À l'expiration des trente jours, le commerçant reçoit son avis d'expiration et dispose d'un délai supplémentaire de vingt-quatre heures pour renouveler ou choisir un autre package.

## 4.3. Retour automatique au package gratuit

En l'absence de renouvellement après le délai supplémentaire :

- Le compte revient au package gratuit.
- Une seule boutique reste active.
- Les deux premiers produits créés restent publiés.
- Les autres boutiques et produits ne sont pas supprimés.
- Les capacités excédentaires sont désactivées ou masquées de la publication publique.

La sélection est chronologique :

1. Première boutique créée.
2. Deux premiers produits créés.

Le propriétaire conserve la possibilité de gérer ses données, mais ne peut pas dépasser les capacités du package actif.

## 4.4. Réactivation après renouvellement

Lorsqu'un commerçant souscrit un package supérieur :

- Les anciennes boutiques conservées sont automatiquement réactivées.
- Les produits précédemment désactivés peuvent être remis en ligne.
- Les capacités supplémentaires deviennent disponibles.
- Le commerçant peut ensuite ajouter de nouvelles boutiques et de nouveaux produits.

Les données ne doivent jamais être supprimées uniquement à cause d'une expiration d'abonnement.

## 4.5. Cumul des packages simultanés

Un commerçant peut souscrire plusieurs packages avec des périodes de validité différentes.

Les capacités de tous les packages actifs sont cumulées.

Exemple :

- Package A : cinq boutiques et cent produits.
- Package B : dix boutiques et quatre cent cinquante produits.

Pendant leur période de chevauchement :

- Quinze boutiques au maximum.
- Cinq cent cinquante produits au maximum.

Chaque package possède sa propre date de début et sa propre date d'expiration.

À l'expiration du package A, ses capacités disparaissent du calcul et celles du package B restent disponibles.

Si A est renouvelé, ses capacités sont à nouveau ajoutées.

---

# 5. Gestion des boutiques

## 5.1. Création d'une boutique

Chaque boutique possède :

- Un identifiant unique.
- Un propriétaire.
- Un nom commercial.
- Une description.
- Une identité visuelle.
- Des coordonnées.
- Une adresse ou une localisation.
- Un catalogue de produits.
- Une politique commerciale.
- Une politique de remboursement.
- Des utilisateurs autorisés.
- Un QR code.
- Des statistiques.

La création d'une boutique consomme une capacité disponible du package.

## 5.2. QR codes

Chaque boutique reçoit automatiquement un QR code à sa création.

Ce QR code permet d'accéder directement à la page publique de la boutique.

L'application mobile doit permettre deux possibilités :

1. Scanner directement le QR code.
2. Charger une image contenant le QR code afin de le lire localement.

Après lecture, l'utilisateur est redirigé vers la boutique correspondante.

## 5.3. Visibilité

Une boutique peut être :

- Active et publique.
- Active mais temporairement masquée.
- Désactivée.
- En attente de validation.
- Archivée.

La visibilité publique doit toujours respecter les capacités du package.

---

# 6. Gestion des produits

Chaque produit possède notamment :

- Un identifiant.
- Un nom.
- Une description.
- Une ou plusieurs images.
- Une catégorie.
- Un prix.
- Une quantité disponible, lorsque la gestion de stock est activée.
- Un propriétaire ou une boutique de rattachement.
- Une date de création.
- Un état de publication.
- Un historique de modifications.

Les produits peuvent être publiés, masqués, désactivés ou archivés.

## 6.1. Limites de publication

La capacité globale du package s'applique à l'ensemble des produits publiés.

Les produits désactivés ne doivent pas être comptabilisés comme produits publiés si la règle commerciale retenue définit explicitement leur exclusion.

Le système doit cependant conserver leur historique et leurs données.

## 6.2. Modification et verrouillage

Seuls le propriétaire et le gérant sont autorisés à modifier les informations principales d'un produit.

Une modification déclenche un verrouillage temporaire du produit.

Pendant ce verrouillage :

- Une deuxième modification concurrente est refusée ou mise en attente.
- Les autres appareils ne peuvent pas écraser silencieusement les changements.
- Le verrou est libéré après validation ou annulation de l'opération.

Le système doit conserver un historique des modifications.

---

# 7. Fournisseurs, grossistes et revendeurs

Y-Shops doit permettre la création de différents types de comptes commerciaux.

Les catégories principales sont :

- Fournisseur.
- Grossiste.
- Revendeur ou boutique classique.

Chaque type de compte possède des informations adaptées à son activité.

## 7.1. Fournisseurs

Un fournisseur peut présenter les produits qu'il propose aux commerçants.

Il peut notamment définir :

- Les produits disponibles.
- Les prix.
- Les conditions de vente.
- Les quantités disponibles.
- Les conditions de livraison.
- Les informations commerciales.

## 7.2. Grossistes

Un grossiste propose des produits en quantités importantes.

Il peut définir des conditions particulières de commande et de tarification.

## 7.3. Quantités minimales de commande

Les quantités minimales sont définies par chaque fournisseur ou boutique selon sa politique commerciale.

Y-Shops doit présenter ces conditions avant la validation d'une commande.

---

# 8. Partage contractuel de produits entre boutiques

Y-Shops doit permettre à deux boutiques de partager des produits selon un accord explicite.

## 8.1. Processus de partage

1. La boutique A sélectionne un produit ou plusieurs produits.
2. Elle adresse une demande à la boutique B.
3. La boutique B reçoit une notification.
4. Elle consulte les conditions proposées.
5. Elle accepte ou refuse.
6. En cas d'acceptation, le partage est enregistré.
7. Les produits concernés deviennent disponibles dans le périmètre autorisé.

Le partage ne doit jamais être effectué sans acceptation du destinataire.

## 8.2. Respect des packages

Le partage est soumis aux capacités du destinataire.

Exemple :

Une boutique possède une capacité globale de quarante-cinq produits.

Elle en utilise déjà vingt.

Il lui reste donc vingt-cinq capacités disponibles.

Si une autre boutique lui propose quarante produits :

- Les vingt-cinq premiers produits admissibles peuvent être intégrés.
- Les quinze autres ne peuvent pas être intégrés tant que le destinataire n'augmente pas sa capacité.

Le système doit afficher clairement cette limite avant la validation.

## 8.3. Traçabilité contractuelle

Chaque partage conserve :

- L'identité des deux boutiques.
- Les produits concernés.
- La date de la demande.
- La décision du destinataire.
- Les conditions acceptées.
- La date d'activation.
- L'état du partage.

La fin d'un partage doit être gérée sans supprimer les données historiques.

---

# 9. Gestion commerciale et comptabilité locale

## 9.1. Objectif

La gestion locale doit permettre à un commerçant de suivre l'intégralité de son activité commerciale.

Chaque boutique possède une comptabilité propre.

Le propriétaire peut disposer d'une vue consolidée sur plusieurs boutiques.

## 9.2. Gestion des ventes

Le système doit enregistrer :

- Les produits vendus.
- Les quantités.
- Les prix unitaires.
- Les remises.
- Les montants totaux.
- Les clients.
- Le vendeur responsable.
- Le mode de paiement.
- Le statut du paiement.
- La date et l'heure.

Les ventes peuvent être payées immédiatement ou à crédit selon les règles de la boutique.

Une vente à crédit doit être distinguée d'un encaissement effectif.

## 9.3. Gestion des achats

Chaque achat doit être enregistré avec :

- Le fournisseur.
- Les produits achetés.
- Les quantités.
- Les prix.
- Le montant total.
- Les dates.
- Le mode de paiement.
- Le justificatif correspondant.

## 9.4. Factures et justificatifs

Les commerçants doivent pouvoir conserver les factures d'achat sous forme :

- D'images.
- De fichiers PDF.
- De documents numérisés.

Chaque facture doit être associée aux achats concernés et, lorsque cela est pertinent, aux produits correspondants.

Le système doit permettre de retrouver rapidement une facture à partir d'un produit, d'un achat ou d'un fournisseur.

## 9.5. Dépenses et recettes

Toutes les recettes et dépenses doivent être enregistrées.

Le système doit permettre de distinguer :

- Les ventes encaissées.
- Les ventes non encore encaissées.
- Les achats payés.
- Les achats restant à payer.
- Les dépenses d'exploitation.
- Les versements du propriétaire.
- Les transferts entre comptes.
- Les autres mouvements financiers.

## 9.6. Rapports comptables

Chaque boutique doit disposer de rapports :

- Journaliers.
- Hebdomadaires.
- Mensuels.
- Périodiques personnalisés.

Le propriétaire peut consulter les résultats d'une boutique ou obtenir une vue consolidée de plusieurs boutiques.

---

# 10. Comptabilité vérifiable et traçabilité cryptographique

## 10.1. Principe

Y-Shops adopte une approche inspirée de la blockchain, sans imposer une blockchain distribuée.

La comptabilité repose sur un journal d'événements traçable et un mécanisme de vérification cryptographique.

Chaque opération doit être conservée de manière à pouvoir reconstituer l'état comptable de la boutique.

## 10.2. Enregistrement des événements

Les opérations suivantes doivent produire des événements :

- Vente.
- Achat.
- Dépense.
- Encaissement.
- Versement.
- Mouvement de stock.
- Création d'une créance.
- Règlement d'une dette.
- Correction comptable.
- Annulation autorisée.

Chaque événement contient notamment :

- Un identifiant unique.
- Une date et une heure.
- L'utilisateur responsable.
- Le type d'opération.
- Les données financières.
- Une référence à l'opération précédente lorsque nécessaire.

## 10.3. Contrôle permanent

Les écritures doivent être équilibrées selon les principes de la comptabilité en partie double.

Le système vérifie les mouvements en temps réel et réalise des contrôles consolidés.

À minuit, une clôture journalière est effectuée.

Elle compare :

- L'état initial.
- Les opérations de la journée.
- L'état final théorique.
- Les soldes déclarés.
- Les mouvements de stock.

## 10.4. Empreintes cryptographiques

Chaque événement est associé à une empreinte cryptographique.

Les empreintes sont liées chronologiquement afin de détecter toute modification rétroactive.

La clôture journalière est signée et son empreinte finale est conservée indépendamment.

## 10.5. Gestion des anomalies

En cas d'incohérence :

1. Le système identifie l'écart.
2. Il recherche les opérations concernées.
3. Il génère un rapport d'anomalie.
4. Il notifie le gérant et le propriétaire.
5. Il conserve l'anomalie dans l'historique.
6. Il attend une justification ou une correction autorisée.

Aucune correction ne doit effacer l'opération initiale.

Toute correction produit une nouvelle écriture liée à l'opération d'origine.

## 10.6. Versements du propriétaire

Le propriétaire peut déclarer les versements qu'il récupère.

Il indique notamment :

- Le montant.
- La date.
- Le compte concerné.
- Le mode de versement.
- Le justificatif éventuel.

Le système distingue un versement du propriétaire d'une nouvelle recette commerciale.

Les confirmations disponibles auprès des prestataires de paiement peuvent être rapprochées de ces déclarations.

---

# 11. Politiques commerciales, remboursements et conditions de vente

Chaque boutique est responsable de ses propres conditions commerciales.

Le propriétaire ou le gérant peut définir :

- Les conditions générales de vente.
- Les conditions de livraison.
- Les quantités minimales.
- Les délais de remboursement.
- Les conditions d'annulation.
- Les conditions de retour.
- Les exclusions éventuelles.

Ces règles doivent être présentées au client avant la validation de son achat.

Y-Shops fournit les mécanismes de gestion et de présentation de ces politiques, mais chaque boutique définit sa propre politique dans le respect des règles applicables.

---

# 12. Comptes, utilisateurs et permissions

Y-Shops doit gérer plusieurs niveaux d'accès.

## 12.1. Propriétaire

Le propriétaire possède les droits principaux sur son activité.

Il peut :

- Créer et gérer plusieurs boutiques.
- Nommer des gérants.
- Recruter des vendeurs.
- Consulter toutes les informations de ses boutiques.
- Consulter les rapports comptables.
- Modifier les produits.
- Gérer les packages.
- Définir les politiques commerciales.
- Consulter les rémunérations et dépenses.
- Gérer les permissions.

## 12.2. Gérant

Le gérant est responsable d'une boutique particulière.

Il dispose d'un accès global aux informations de cette boutique.

Il peut notamment :

- Consulter les ventes.
- Gérer les produits.
- Modifier les informations commerciales.
- Gérer le stock.
- Consulter la comptabilité.
- Consulter les rapports.
- Superviser les vendeurs.
- Consulter les anomalies comptables.

Il ne peut pas accéder automatiquement aux autres boutiques du propriétaire.

## 12.3. Vendeur

Le vendeur possède des permissions limitées.

Il peut :

- Enregistrer ses ventes.
- Consulter ses opérations quotidiennes.
- Consulter les informations nécessaires à son travail.

Il ne peut pas modifier les informations principales des produits.

L'accès aux historiques des journées précédentes doit être accordé par le gérant.

## 12.4. Périmètre des permissions

Les permissions doivent être associées à la boutique concernée.

Un utilisateur peut donc avoir des rôles différents dans plusieurs boutiques.

Exemple :

- Gérant dans la boutique A.
- Vendeur dans la boutique B.
- Aucun accès à la boutique C.

---

# 13. Messagerie interne et notifications

Y-Shops doit intégrer un système de communication interne.

## 13.1. Messagerie

La messagerie permet notamment :

- Les échanges entre commerçants.
- Les échanges entre boutiques.
- Les échanges entre propriétaires, gérants et vendeurs.
- Les communications avec les fournisseurs.
- Les notifications liées aux demandes de partage.
- Les échanges concernant les commandes et opérations commerciales.

Les messages doivent être associés à leur contexte commercial lorsque nécessaire.

## 13.2. Notifications

Le système doit proposer plusieurs catégories de notifications :

- Notifications commerciales.
- Notifications de commandes.
- Notifications de partage de produits.
- Notifications de sécurité.
- Notifications comptables.
- Notifications d'abonnement.
- Notifications financières.
- Notifications GPU.
- Notifications administratives.

## 13.3. Canaux

Les notifications peuvent être transmises par :

- Messagerie interne.
- Notifications push mobiles.
- Email.
- SMS.

Les utilisateurs doivent pouvoir consulter leur historique de notifications.

Les événements importants, notamment les expirations de packages, les anomalies comptables et les confirmations de paiement, doivent bénéficier d'une notification adaptée.

---

# 14. Popularité, interactions et publicité

Y-Shops doit permettre de mesurer l'activité et la popularité des boutiques.

Les indicateurs comprennent :

- Nombre de vues.
- Nombre de likes.
- Nombre de votes.
- Nombre d'abonnés.
- Nombre de consultations des produits.
- Nombre d'interactions.
- Nombre de demandes commerciales.

Ces données permettent d'établir des classements et des statistiques.

## 14.1. Évaluation des boutiques

Le système peut calculer différents indicateurs :

- Boutiques les plus consultées.
- Boutiques les plus appréciées.
- Boutiques les plus suivies.
- Produits les plus populaires.
- Produits les plus consultés.

Les indicateurs doivent être présentés avec des critères transparents.

Une popularité élevée ne doit pas être automatiquement interprétée comme une garantie de qualité ou de fiabilité commerciale.

## 14.2. Publicité

Y-Shops doit prévoir un système de publicité permettant de mettre en avant certaines boutiques ou certains produits.

Les fonctionnalités publicitaires, les tarifs, les durées et les critères de diffusion seront définis dans une politique commerciale distincte.

---

# 15. Intelligence artificielle et services cloud

## 15.1. Services IA

Y-Shops propose des services d'intelligence artificielle pour assister les utilisateurs.

Ils peuvent notamment concerner :

- L'assistance commerciale.
- L'accompagnement des utilisateurs.
- La présentation des produits.
- La validation des publications.
- Le contrôle de cohérence des informations.
- L'analyse des images.
- La vérification des descriptions.
- La modération.

## 15.2. Tarification

Les tarifs initiaux retenus sont :

| Service | Tarif |
|---|---:|
| Génération de texte | 0,20 FCFA par mot généré |
| Validation IA | 50 FCFA par validation |

Le comptage et le calcul sont effectués côté service cloud.

Le nombre de mots facturables correspond au texte effectivement généré.

Les validations sont comptabilisées individuellement.

## 15.3. Facturation IA

Les consommations sont cumulées au fil des utilisations.

Le commerçant peut consulter son historique et son montant consommé.

Les montants liés aux services GPU sont postpayés : ils sont calculés à partir de la consommation réelle, indépendamment du paiement anticipé des packages de boutiques.

Le système présente un relevé mensuel et la somme correspondante.

Les règles exactes de ventilation entre frais de service, rémunération des contributeurs GPU et marge de la plateforme doivent être précisées dans la politique financière.

---

# 16. Contribution GPU et rémunération

Y-Shops permet à des utilisateurs de contribuer aux ressources GPU nécessaires au fonctionnement des services d'intelligence artificielle.

Deux catégories de contributeurs sont prévues.

## 16.1. Commerçants contributeurs

Un commerçant possédant une boutique peut mettre des ressources GPU à disposition.

Il accumule une rémunération en fonction des contributions reconnues par le système.

Cette rémunération peut être utilisée pour compléter l'achat d'un nouveau package.

Exemple :

- Package souhaité : 10 000 FCFA.
- Rémunération GPU accumulée : 6 000 FCFA.
- Montant restant à payer : 4 000 FCFA.

La rémunération est déduite du montant à régler.

## 16.2. Contributeurs indépendants

Un propriétaire de GPU peut participer sans posséder de boutique Y-Shops.

Il dispose d'un compte contributeur indépendant.

À la fin de chaque période de trente jours, il reçoit un rapport indiquant sa rémunération accumulée.

Il peut demander un retrait.

Le système doit :

1. Afficher le montant disponible.
2. Demander la confirmation de son numéro de téléphone.
3. Permettre de choisir le moyen de paiement disponible.
4. Transmettre la demande de paiement.
5. Confirmer le transfert.
6. Générer une facture ou un justificatif.
7. Envoyer le document par email.

Le minimum de retrait sera celui autorisé par le prestataire de paiement choisi.

## 16.3. Historique des contributions

Chaque contributeur doit disposer de :

- Son historique de contributions.
- Ses périodes d'activité.
- Ses rémunérations.
- Ses retraits.
- Ses paiements en attente.
- Ses paiements confirmés.

---

# 17. Paiements et facturation

## 17.1. Prestataire de paiement

Y-Shops prévoit d'utiliser PayDunya pour la gestion des paiements.

Les moyens de paiement disponibles pourront notamment inclure :

- Wave.
- Orange Money.
- Autres moyens proposés par PayDunya.

Les paiements doivent pouvoir concerner :

- Les packages.
- La gestion locale.
- Les services facturables.
- Les retraits des contributeurs GPU.

## 17.2. Historique financier

Chaque opération financière doit disposer d'un historique identifiable.

Les informations à conserver comprennent :

- Identifiant de transaction.
- Utilisateur concerné.
- Montant.
- Date.
- Motif.
- Moyen de paiement.
- Référence du prestataire.
- Statut.
- Justificatif.

Une opération ne doit pas être comptabilisée plusieurs fois à cause d'une notification répétée du prestataire.

## 17.3. Comptabilité de la boutique et portefeuille Y-Shops

Ces deux notions doivent rester séparées.

La comptabilité commerciale appartient à chaque boutique.

Le compte de rémunération GPU représente les montants que Y-Shops doit éventuellement à un contributeur.

Une rémunération GPU n'est pas une recette commerciale de la boutique.

---

# 18. Archivage et réouverture des boutiques

Une boutique définitivement fermée ne doit pas perdre son historique.

Avant son archivage :

- Les opérations sont figées.
- Les données commerciales sont conservées.
- Les documents sont associés à leurs références.
- Les rapports comptables sont conservés.
- Les empreintes de clôture sont préservées.

Les données peuvent ensuite être compressées et archivées.

Lorsqu'une boutique est réouverte :

1. Le système retrouve son archive.
2. Il vérifie son intégrité.
3. Il restaure les informations.
4. Il recharge les documents nécessaires.
5. Il restitue son état commercial précédent.

La restauration doit permettre au commerçant de retrouver son activité là où il l'avait laissée.

Une boutique simplement désactivée ne doit pas être confondue avec une boutique définitivement archivée.

---

# 19. Recherche et navigation commerciale

Y-Shops doit permettre de rechercher :

- Des boutiques.
- Des commerçants.
- Des fournisseurs.
- Des grossistes.
- Des produits.
- Des catégories.
- Des marques.
- Des services.

Les relations entre ces éléments doivent permettre de retrouver facilement :

- Les produits d'une boutique.
- Les boutiques d'un propriétaire.
- Les fournisseurs d'un commerçant.
- Les boutiques proposant un produit donné.
- Les produits partagés.
- Les historiques commerciaux associés.

Les résultats peuvent être organisés selon la pertinence, la catégorie, la popularité et les critères commerciaux.

---

# 20. Expérience utilisateur

Y-Shops doit proposer des interfaces adaptées aux différents profils.

## 20.1. Application mobile

L'application mobile permet notamment :

- De consulter les boutiques.
- De scanner les QR codes.
- De gérer les opérations autorisées.
- De consulter les notifications.
- D'accéder à la messagerie.
- De consulter les rapports selon les permissions.
- De suivre les consommations et abonnements.

## 20.2. Application desktop

L'application desktop constitue l'environnement principal de gestion locale.

Elle doit permettre une gestion approfondie :

- Des stocks.
- Des ventes.
- Des achats.
- De la comptabilité.
- Des fournisseurs.
- Des produits.
- Des factures.
- Des rapports.

## 20.3. Synchronisation

Les applications doivent pouvoir travailler avec les données auxquelles elles sont autorisées.

Les modifications doivent être synchronisées sans écrasement silencieux des données.

Les opérations comptables doivent être traçables, même lorsqu'elles sont effectuées depuis plusieurs appareils.

---

# 21. Règles générales de sécurité fonctionnelle

Y-Shops doit respecter les principes suivants :

- Un utilisateur ne peut accéder qu'aux ressources autorisées.
- Les permissions sont vérifiées à chaque opération sensible.
- Les modifications de produits sont protégées contre les écritures concurrentes.
- Les opérations financières sont traçables.
- Les événements comptables ne sont pas supprimés silencieusement.
- Les données des boutiques restent séparées.
- Les archives doivent pouvoir être vérifiées avant restauration.
- Les opérations de paiement doivent être confirmées.
- Les notifications importantes doivent conserver un historique.
- Les informations personnelles et commerciales doivent être protégées.

---

# 22. Synthèse des règles commerciales de référence

| Élément | Règle |
|---|---|
| Gestion locale | 10 000 FCFA/mois |
| Package gratuit | 1 boutique, 2 produits |
| Progression des packages | +1 boutique, +5 produits de référence par boutique |
| Progression tarifaire | +5 000 FCFA par palier |
| Quota de produits | Global et librement répartissable |
| Achat de package | Paiement à la souscription |
| Durée | 30 jours |
| Délai supplémentaire | 24 heures |
| Après expiration | Retour au package gratuit |
| Conservation | Première boutique et deux premiers produits |
| Packages simultanés | Cumul des capacités actives |
| Génération IA | 0,20 FCFA par mot |
| Validation IA | 50 FCFA |
| Consommation GPU | Postpayée |
| Contribution GPU | Commerçants et indépendants |
| Retrait GPU | Minimum imposé par le prestataire |
| Paiements | PayDunya |
| Fournisseurs | Fournisseur, grossiste, revendeur |
| Partage de produits | Accord obligatoire |
| QR code | Généré à la création de la boutique |
| Comptabilité | Journaux traçables et contrôles de cohérence |
| Archivage | Conservation et restauration des données |

---

# 23. Points restant à formaliser

Les fonctionnalités principales et les règles métier fondamentales sont définies. Certains paramètres devront être précisés pendant la conception détaillée :

1. La ventilation financière exacte des revenus des services IA entre Y-Shops et les contributeurs GPU.
2. Les modalités de calcul de la rémunération GPU selon les ressources réellement fournies.
3. Les conditions commerciales détaillées du service publicitaire.
4. Les modalités de validation et de modération des publications.
5. Les règles détaillées de commande et de livraison.
6. Les règles de conservation et de protection des données.
7. Les conditions de fermeture définitive et de réouverture des comptes.
8. Les modalités précises de gestion des notifications et des préférences utilisateurs.
9. Les conditions de facturation des services locaux additionnels.
10. Les politiques de conservation des documents comptables.

Ces éléments ne remettent pas en cause les fondations fonctionnelles définies dans ce document.

---

# 24. Conclusion

Y-Shops est conçu comme un environnement commercial modulaire, permettant à des commerçants de différentes tailles et de différents modèles économiques de travailler sur une même plateforme.

Un petit revendeur peut simplement utiliser une boutique en ligne gratuite.

Un commerçant plus structuré peut disposer de plusieurs boutiques et d'une gestion locale complète.

Un grossiste peut présenter son catalogue et travailler avec plusieurs revendeurs.

Un propriétaire peut gérer plusieurs boutiques, plusieurs gérants et plusieurs vendeurs.

Un contributeur indépendant peut mettre ses ressources GPU à disposition et recevoir une rémunération sans avoir besoin de posséder une boutique.

La plateforme doit assurer la cohérence entre les activités commerciales, la gestion locale, les publications en ligne, les paiements, les services cloud et les données comptables.

**Ce document constitue la référence fonctionnelle initiale de Y-Shops.** Les documents opérationnel et technique viendront préciser respectivement l'organisation des services, les processus d'exploitation, les composants logiciels et l'infrastructure nécessaires à sa réalisation.
