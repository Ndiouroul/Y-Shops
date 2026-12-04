# Y-Shop
## Plateforme de digitalisation, de gestion opérationnelle et de commerce pour les entreprises

**Version :** 0.1.0 — Initial Architecture  
**Statut :** Initialisation du projet  
**Nom du projet :** Y-Shop  
**Langue de référence :** Français

---

# 1. Présentation générale

## 1.1. Vision

Y-Shop est une plateforme destinée à accompagner la digitalisation des entreprises, des petites et moyennes entreprises (PME), des commerces indépendants, des enseignes et des structures commerciales de plus grande envergure.

L'objectif est de fournir à chaque entreprise un environnement numérique complet lui permettant de gérer ses activités quotidiennes, ses ressources, ses produits, ses employés, ses ventes, ses stocks, sa comptabilité opérationnelle et sa présence commerciale sur Internet.

Y-Shop ne doit pas être considéré uniquement comme une solution de création de boutiques en ligne.

Il doit constituer un véritable système de gestion et de fonctionnement numérique des entreprises.

Chaque entreprise disposera de deux environnements complémentaires :

1. Un environnement opérationnel privé, destiné à la gestion interne de l'entreprise.
2. Un environnement commercial public, destiné à sa présence sur Internet et à ses interactions avec ses clients.

Ces deux environnements seront reliés par une infrastructure de synchronisation contrôlée.

## 1.2. Objectifs fondamentaux

Y-Shop doit permettre à une entreprise de :

- Créer et administrer sa propre boutique numérique.
- Personnaliser entièrement sa vitrine commerciale.
- Gérer ses produits, articles, services et catalogues.
- Organiser ses employés et leurs responsabilités.
- Gérer ses stocks, approvisionnements et fournisseurs.
- Enregistrer ses ventes et ses transactions.
- Suivre ses recettes, dépenses et indicateurs financiers.
- Gérer plusieurs établissements et points de vente.
- Centraliser ses informations commerciales.
- Recevoir et traiter des commandes en ligne.
- Contrôler les informations avant leur publication.
- Continuer à fonctionner même lorsque la connexion Internet est indisponible.
- Synchroniser ses données avec l'infrastructure centrale de Y-Shop.

L'architecture devra être suffisamment modulaire pour accueillir des entreprises appartenant à des secteurs d'activité très différents.

## 1.3. Principes directeurs

Le développement de Y-Shop reposera sur les principes suivants :

**Local-first :** les opérations essentielles de l'entreprise doivent pouvoir fonctionner localement, sans dépendance permanente à Internet.

**Cloud-connected :** l'infrastructure centrale permet la publication des informations, l'accès distant, la centralisation et les échanges entre les différents acteurs.

**Modularité :** les fonctionnalités doivent être organisées en modules indépendants et extensibles.

**Séparation des responsabilités :** la gestion opérationnelle, la validation des informations, le stockage et la synchronisation doivent être séparés.

**Sécurité :** les informations privées d'une entreprise ne doivent jamais être exposées automatiquement sur sa boutique publique.

**Intelligence locale :** un moteur de traitement et de validation assisté par IA doit contrôler les informations avant leur publication.

**Évolutivité :** l'architecture doit permettre de passer d'une petite boutique à une entreprise possédant plusieurs établissements.

---

# 2. Architecture fonctionnelle générale

Y-Shop sera organisé autour de deux environnements principaux.

## 2.1. Environnement privé : Business Management System

Cet environnement constitue le système de gestion interne de l'entreprise.

Il est destiné aux dirigeants, administrateurs, responsables, employés, gestionnaires de stocks et autres collaborateurs autorisés.

Il devra centraliser les activités opérationnelles de l'entreprise.

### A. Gestion des produits

Fonctionnalités :

- Création et modification de produits.
- Suppression et archivage.
- Gestion des catégories et sous-catégories.
- Gestion des variantes.
- Gestion des références internes et SKU.
- Gestion des codes-barres.
- Gestion des caractéristiques.
- Gestion des descriptions.
- Gestion des images et documents.
- Gestion des prix d'achat et de vente.
- Gestion des prix promotionnels.
- Gestion des unités de mesure.
- Gestion des lots lorsque nécessaire.
- Gestion des produits composés et des packs.
- Historique des modifications.

Chaque produit devra posséder un identifiant interne unique.

Les informations publiques et privées d'un produit devront être séparées.

Exemple :

Informations publiques :
- Nom.
- Description commerciale.
- Images.
- Prix public.
- Catégorie.
- Disponibilité indicative.
- Caractéristiques commerciales.

Informations privées :
- Prix d'achat.
- Coût de revient.
- Marge.
- Fournisseur.
- Historique des approvisionnements.
- Quantité réservée.
- Informations internes.

Une modification d'une information publique devra pouvoir être soumise à validation avant publication.

### B. Gestion des stocks

Le système devra gérer :

- Les stocks par établissement.
- Les stocks par entrepôt.
- Les stocks par point de vente.
- Les entrées et sorties.
- Les transferts.
- Les ajustements.
- Les inventaires.
- Les réservations.
- Les retours.
- Les pertes et produits endommagés.
- Les seuils d'alerte.
- Les mouvements historiques.

Les mouvements de stock devront être traçables.

Une modification de stock ne devra pas être une simple modification arbitraire d'une quantité. Elle devra correspondre à une opération identifiable : vente, réception, transfert, correction, retour ou autre événement autorisé.

### C. Gestion des fournisseurs et approvisionnements

Fonctionnalités :

- Enregistrement des fournisseurs.
- Coordonnées et informations commerciales.
- Historique des achats.
- Commandes d'approvisionnement.
- Réception des marchandises.
- Factures fournisseurs.
- Dettes fournisseurs.
- Conditions commerciales.
- Suivi des livraisons.
- Historique des prix d'achat.

### D. Gestion commerciale et ventes

Le système devra permettre :

- L'enregistrement des ventes physiques.
- Le traitement des commandes en ligne.
- La gestion des commandes en attente.
- La confirmation des commandes.
- Les annulations.
- Les retours.
- Les remboursements.
- Les remises.
- Les promotions.
- Les factures et reçus.
- Le suivi des paiements.
- La gestion des clients.

Une vente devra être enregistrée comme une opération métier complète.

Elle pourra déclencher plusieurs événements : diminution du stock, mise à jour des recettes, génération d'un reçu, mise à jour des indicateurs commerciaux et éventuellement déclenchement d'une livraison.

### E. Point de vente (POS)

Y-Shop intégrera un système de caisse destiné aux commerces physiques.

Fonctionnalités :

- Interface de vente rapide.
- Recherche de produits.
- Lecture de codes-barres.
- Gestion du panier.
- Remises.
- Paiement en espèces.
- Paiement électronique.
- Paiement mixte.
- Impression de reçus.
- Ouverture et fermeture de caisse.
- Suivi des opérations par employé.
- Gestion des annulations et corrections.

Le POS devra être utilisable en mode hors connexion.

### F. Gestion du personnel

Le système devra intégrer :

- Création des comptes employés.
- Gestion des profils.
- Affectation aux établissements.
- Gestion des rôles.
- Gestion des permissions.
- Gestion des responsables.
- Historique des connexions.
- Journal des opérations.
- Gestion des horaires.
- Gestion des présences.
- Gestion des absences.

Les droits devront être attribués selon le principe du moindre privilège.

Un employé chargé des ventes ne doit pas automatiquement pouvoir consulter les marges, les informations comptables sensibles ou les données salariales.

### G. Gestion financière et comptabilité opérationnelle

Y-Shop devra intégrer des outils de suivi financier :

- Recettes.
- Dépenses.
- Encaissements.
- Décaissements.
- Comptes de caisse.
- Transactions.
- Dettes clients.
- Créances.
- Dettes fournisseurs.
- Factures.
- Remboursements.
- Rapprochements.
- Rapports financiers.
- Historique des opérations.

Les opérations financières devront être historisées et traçables.

Les données comptables devront être cohérentes avec les opérations commerciales et les mouvements de trésorerie.

L'architecture devra permettre une évolution vers une comptabilité plus complète, avec gestion de journaux, comptes, écritures et exports réglementaires selon les pays concernés.

### H. Gestion des clients

Fonctionnalités :

- Fiches clients.
- Coordonnées.
- Historique des commandes.
- Historique des ventes.
- Historique des paiements.
- Préférences commerciales.
- Programme de fidélité.
- Gestion des réclamations.
- Gestion des comptes clients.

Les données personnelles devront être protégées et accessibles uniquement aux utilisateurs autorisés.

---

# 3. Environnement public : Digital Storefront

Chaque entreprise devra pouvoir disposer de sa propre vitrine commerciale accessible en ligne.

La vitrine sera personnalisable et pourra être consultée depuis un navigateur, un ordinateur ou un téléphone.

## 3.1. Personnalisation de la boutique

Chaque entreprise pourra définir :

- Son nom commercial.
- Son logo.
- Son identité visuelle.
- Ses couleurs.
- Son thème.
- Ses catégories.
- Ses pages.
- Ses informations de contact.
- Ses horaires.
- Ses moyens de paiement.
- Ses informations de livraison.
- Ses promotions.

Le système devra proposer plusieurs modèles de boutiques.

L'objectif à terme est de permettre une personnalisation suffisamment avancée pour que deux entreprises puissent obtenir des vitrines très différentes tout en utilisant la même infrastructure technique.

## 3.2. Catalogue public

Le catalogue public sera constitué exclusivement des produits autorisés à la publication.

Il devra contenir :

- Les produits publiés.
- Les descriptions commerciales.
- Les images validées.
- Les catégories publiques.
- Les prix publics.
- Les promotions.
- Les disponibilités indicatives.

Les informations privées ne devront jamais être exposées par les API publiques.

## 3.3. Commandes en ligne

Les clients pourront :

- Consulter les boutiques.
- Rechercher des produits.
- Consulter les détails.
- Ajouter des articles au panier.
- Passer des commandes.
- Choisir un mode de paiement.
- Demander une livraison.
- Suivre leurs commandes.

Les commandes devront être transmises à l'environnement opérationnel de l'entreprise.

Le système devra gérer les états de commande, notamment :

- CREATED
- PENDING_CONFIRMATION
- CONFIRMED
- PROCESSING
- READY
- SHIPPED
- DELIVERED
- CANCELLED
- REFUNDED

Les transitions devront être contrôlées par la logique métier.

## 3.4. Intégration avec Y-Transit

Y-Shop devra être conçu pour pouvoir communiquer avec Y-Transit.

Lorsqu'une entreprise accepte une commande nécessitant une livraison, elle pourra transmettre une demande au service Y-Transit.

L'intégration devra être réalisée par API, avec :

- Identifiant de commande.
- Identifiant de l'entreprise.
- Adresse de collecte.
- Adresse de livraison.
- Informations sur le colis.
- Informations nécessaires au destinataire.
- État de la livraison.
- Référence de suivi.

Y-Shop devra rester indépendant de Y-Transit.

Une entreprise pourra donc utiliser Y-Shop sans être obligée d'utiliser Y-Transit.

---

# 4. Architecture local-first

## 4.1. Principe général

L'un des fondements majeurs de Y-Shop est de permettre à chaque entreprise de posséder une infrastructure opérationnelle locale.

Chaque entreprise pourra disposer d'un ordinateur, mini-PC ou serveur local exécutant les services nécessaires à son fonctionnement.

Cet ordinateur constituera le centre opérationnel local de l'entreprise.

Les téléphones, ordinateurs, terminaux de caisse et autres appareils autorisés communiqueront avec ce serveur via le réseau local.

Le serveur local sera responsable de la base de données opérationnelle, de l'authentification locale, des opérations métier, de la validation et de la synchronisation.

## 4.2. Architecture locale recommandée

```text
                  ENTREPRISE
                       |
        +--------------+--------------+
        |              |              |
     Téléphones     Ordinateurs      POS
        |              |              |
        +--------------+--------------+
                       |
                  LAN / Wi-Fi
                       |
              LOCAL BUSINESS SERVER
                       |
        +--------------+--------------+
        |              |              |
     Flask API     PostgreSQL     Processing
        |                             |
        |                         Local AI
        |                         Validation
        |
     Synchronisation
        |
        +----------------------+
                               |
                         INTERNET
                               |
                         Y-SHOP CLOUD
                               |
                     Boutique publique
```

Cette représentation décrit les responsabilités fonctionnelles. Le déploiement pourra être composé de plusieurs services Docker.

## 4.3. Fonctionnement hors ligne

En cas de perte de connexion Internet, l'entreprise devra continuer à pouvoir :

- Enregistrer des ventes.
- Ajouter des produits.
- Modifier ses informations internes.
- Consulter les stocks locaux.
- Gérer les employés.
- Effectuer des inventaires.
- Consulter ses historiques.
- Enregistrer des commandes locales.
- Utiliser son POS.
- Soumettre des informations à la validation locale.

Les opérations locales ne devront pas dépendre de la disponibilité de l'infrastructure centrale.

La synchronisation reprendra automatiquement lorsque la connexion sera rétablie.

## 4.4. Serveur local unique et accès multiappareils

Dans la première version, une entreprise utilisera un serveur local centralisé.

Les appareils ne devront pas partager directement un fichier SQLite ou une base de données sur le réseau.

Ils devront passer par les API du serveur local.

Cette architecture permet de centraliser les transactions, les permissions, la cohérence des données et la gestion des conflits.

Une architecture multi-nœuds pourra être étudiée ultérieurement.

---

# 5. Système de synchronisation local-cloud

## 5.1. Objectif

La synchronisation doit permettre de transférer les informations pertinentes entre l'environnement local de l'entreprise et l'infrastructure centrale Y-Shop.

Elle ne devra pas consister à envoyer directement et intégralement les fichiers des bases de données.

Les échanges devront être réalisés à travers des événements métier et des opérations de synchronisation explicites.

## 5.2. Architecture événementielle

Le système devra intégrer un mécanisme de type Transactional Outbox.

Chaque opération locale importante devra pouvoir générer un événement.

Exemples :

- PRODUCT_CREATED
- PRODUCT_UPDATED
- PRODUCT_SUBMITTED_FOR_VALIDATION
- PRODUCT_VALIDATED
- PRODUCT_REJECTED
- STOCK_MOVEMENT_CREATED
- ORDER_CREATED
- ORDER_CONFIRMED
- SALE_COMPLETED
- EMPLOYEE_CREATED
- STORE_UPDATED

Les événements seront enregistrés localement dans la même transaction que l'opération métier correspondante lorsque cela est nécessaire.

Un service de synchronisation pourra ensuite les transmettre au serveur central.

## 5.3. Caractéristiques obligatoires

Le système de synchronisation devra intégrer :

- Identifiants UUID.
- Identifiants d'entreprise.
- Identifiants de périphérique.
- Horodatages.
- Versionnement des objets.
- Détection des doublons.
- Idempotence.
- Accusés de réception.
- Tentatives automatiques.
- Backoff progressif.
- Journal des synchronisations.
- Détection des conflits.
- Gestion des événements échoués.
- Reprise après interruption.

Un événement déjà traité ne devra jamais produire une seconde opération métier lors d'une nouvelle transmission.

## 5.4. Séparation des données synchronisées

Trois catégories principales seront définies.

**Données publiques :**

- Catalogue publié.
- Descriptions.
- Images publiées.
- Prix publics.
- Informations commerciales.
- Informations publiques de la boutique.

Elles seront synchronisées vers l'infrastructure centrale pour alimenter la vitrine.

**Données opérationnelles :**

- Ventes.
- Stocks.
- Commandes.
- Approvisionnements.
- Transactions.
- Factures.

Leur synchronisation sera contrôlée et sécurisée selon les besoins de l'entreprise.

**Données privées sensibles :**

- Salaires.
- Informations personnelles sensibles.
- Documents internes.
- Permissions détaillées.
- Informations confidentielles.
- Données commerciales stratégiques.

Elles resteront locales par défaut, sauf nécessité métier explicite, autorisation et protection adaptée.

La politique de synchronisation devra être configurable.

## 5.5. Gestion des conflits

Le système devra distinguer les types de conflits.

Exemples :

- Deux modifications simultanées d'un produit.
- Deux appareils modifiant la même quantité.
- Modification locale et distante d'une information publique.
- Mise à jour d'une commande pendant une interruption réseau.

Il ne faudra pas appliquer une stratégie universelle du type « dernière modification gagnante ».

Les conflits devront être traités selon la nature de l'objet.

Pour les stocks, ventes et opérations financières, les événements métier et les règles transactionnelles devront primer sur les simples écrasements de valeurs.

---

# 6. Validation intelligente par IA

## 6.1. Vision

Y-Shop intégrera un système de validation intelligente fonctionnant sur l'infrastructure locale de l'entreprise.

Son objectif sera de contrôler les informations soumises par les employés avant leur publication sur la plateforme centrale.

Cette validation concernera notamment :

- Les articles.
- Les images.
- Les descriptions.
- Les caractéristiques.
- Les comptes.
- Les informations commerciales.
- Les documents soumis.
- Les incohérences entre différents champs.

Le système devra fonctionner même lorsque l'entreprise n'a pas accès à Internet.

## 6.2. Principe de fonctionnement

Une information soumise par un employé ne sera pas immédiatement publiée.

Elle passera par un circuit de validation.

Exemple : un employé ajoute un produit depuis son téléphone.

1. Le téléphone transmet les informations à l'API locale lorsqu'il est connecté au réseau de l'entreprise.
2. Le serveur local enregistre la proposition.
3. La proposition reçoit un état d'attente.
4. Le moteur Processing récupère la tâche.
5. Le moteur applique les contrôles déterministes.
6. Le modèle IA analyse les informations textuelles et visuelles.
7. Le système produit un rapport de validation.
8. La logique métier détermine le résultat.
9. Le responsable peut intervenir si nécessaire.
10. Les informations approuvées deviennent éligibles à la synchronisation publique.
11. Le serveur central reçoit les données et les rend visibles lorsque leur publication est confirmée.

Si un employé soumet une information depuis l'extérieur du réseau local, le système devra utiliser un mécanisme sécurisé de relais ou de mise en attente cloud. Le serveur local récupérera ensuite la proposition pour validation. Le relais cloud ne devra jamais rendre automatiquement cette proposition publique.

## 6.3. Contrôles déterministes

Tous les contrôles ne doivent pas dépendre d'un modèle IA.

Le code métier devra vérifier :

- La présence des champs obligatoires.
- Le format des informations.
- La validité des identifiants.
- Les permissions de l'utilisateur.
- Les formats de prix.
- Les règles de quantité.
- Les contraintes de catégories.
- Les doublons.
- Les règles de publication.
- Les cohérences comptables calculables.
- Les contraintes de sécurité.

Ces contrôles doivent être déterministes et reproductibles.

## 6.4. Contrôles assistés par IA

Le modèle IA pourra effectuer :

**Analyse textuelle :**
- Cohérence entre le titre et la description.
- Détection des informations contradictoires.
- Identification des descriptions trompeuses ou incohérentes.
- Classification des produits.
- Détection des informations manquantes.

**Analyse visuelle :**
- Cohérence entre la photo et le produit déclaré.
- Identification de la catégorie visuelle.
- Détection d'images inutilisables.
- Détection de plusieurs objets incompatibles avec la description.
- Vérification de la qualité générale de l'image.

**Analyse multimodale :**
- Comparaison du texte et de l'image.
- Vérification de la cohérence des caractéristiques.
- Détection des contradictions entre plusieurs informations.

**Analyse de comptes :**
- Détection de champs incohérents.
- Vérification de la complétude.
- Identification de situations nécessitant un contrôle supplémentaire.

L'IA ne devra toutefois pas être considérée comme une preuve d'identité, d'authenticité ou de propriété d'un article.

La vérification d'identité, des coordonnées et des droits d'accès devra reposer sur des mécanismes dédiés : vérification par email, téléphone, documents, règles d'autorisation et intervention humaine lorsque nécessaire.

## 6.5. États de validation

Le cycle de vie devra distinguer les états suivants :

- DRAFT : brouillon.
- PENDING_LOCAL_VALIDATION : en attente de validation locale.
- PROCESSING : traitement en cours.
- NEEDS_REVIEW : intervention humaine nécessaire.
- VALIDATED_LOCAL : validation locale réussie.
- REJECTED : validation refusée.
- PENDING_CLOUD_SYNC : validation réussie, synchronisation en attente.
- SYNC_FAILED : échec de synchronisation.
- PUBLISHED : publication confirmée.
- ARCHIVED : information archivée.

Il est essentiel de distinguer la validation locale de la publication effective.

Une information peut être validée alors que l'entreprise est hors ligne. Elle ne devient publique qu'après confirmation de sa publication centrale.

## 6.6. Rapport de validation

Chaque traitement devra produire un rapport structuré.

Exemple conceptuel :

```json
{
  "validation_id": "uuid",
  "entity_type": "product",
  "entity_id": "uuid",
  "status": "NEEDS_REVIEW",
  "checks": {
    "required_fields": "PASSED",
    "text_coherence": "PASSED",
    "image_coherence": "UNCERTAIN",
    "category_consistency": "PASSED"
  },
  "issues": [
    {
      "code": "IMAGE_DESCRIPTION_UNCERTAIN",
      "severity": "WARNING",
      "message": "La correspondance entre la photo et la description nécessite une vérification."
    }
  ],
  "model_version": "configured-model-version",
  "created_at": "ISO-8601"
}
```

Ce format est illustratif. Le schéma définitif devra être versionné.

## 6.7. Human-in-the-loop

L'IA ne devra pas avoir systématiquement le dernier mot.

Lorsqu'elle rencontre une situation incertaine, elle devra transmettre le dossier à un responsable.

Le responsable pourra :

- Accepter.
- Refuser.
- Demander une correction.
- Demander une nouvelle image.
- Ajouter un commentaire.

Toutes les décisions devront être enregistrées.

## 6.8. Modèles IA interchangeables

Y-Shop ne devra pas être dépendant d'un seul modèle ou d'un seul moteur d'inférence.

Le moteur de validation devra pouvoir communiquer avec différents fournisseurs de modèles, notamment des moteurs locaux compatibles avec une API de type OpenAI.

La configuration devra permettre de définir :

- Le modèle de conversation ou d'analyse textuelle.
- Le modèle multimodal.
- Le moteur d'inférence.
- Les paramètres de génération.
- Les limites de ressources.
- Les délais d'exécution.
- Les politiques de traitement.
- Les seuils de décision.

Le système devra supporter plusieurs profils matériels :

1. Profil léger : contrôles déterministes et modèle compact.
2. Profil standard : modèle multimodal local.
3. Profil avancé : matériel plus puissant et modèles plus performants.

Le matériel de l'entreprise ne devra pas imposer une architecture logicielle différente.

---

# 7. Architecture technique et infrastructure Docker

## 7.1. Vue d'ensemble

La première infrastructure de développement sera organisée autour de cinq conteneurs principaux :

1. `yshop-backend` : API Flask et logique métier.
2. `yshop-postgres` : base relationnelle PostgreSQL.
3. `yshop-arango` : base orientée graphes et documents ArangoDB.
4. `yshop-seaweedfs` : stockage des fichiers et objets.
5. `yshop-processing` : traitement asynchrone et validation.

Chaque conteneur devra avoir une responsabilité claire.

Les services devront communiquer au travers d'un réseau Docker privé.

## 7.2. Conteneur Flask Backend

**Nom :** `yshop-backend`

**Technologie :** Python / Flask.

Ce conteneur sera le point d'entrée applicatif de Y-Shop.

Il devra exposer une API REST versionnée.

Responsabilités :

- Authentification.
- Autorisation.
- Gestion des entreprises.
- Gestion des établissements.
- Gestion des employés.
- Gestion des produits.
- Gestion des catégories.
- Gestion des stocks.
- Gestion des commandes.
- Gestion des ventes.
- Gestion des fournisseurs.
- Gestion des clients.
- Gestion des demandes de validation.
- Gestion des publications.
- Gestion des synchronisations.
- Gestion des fichiers.
- Gestion des événements métier.

Le backend ne devra pas exécuter directement les traitements lourds d'IA dans les requêtes HTTP.

Il devra enregistrer les tâches et les transmettre au conteneur Processing.

### Organisation interne recommandée

```text
backend/
├── app/
│   ├── __init__.py
│   ├── config/
│   ├── extensions/
│   ├── api/
│   │   └── v1/
│   ├── auth/
│   ├── businesses/
│   ├── stores/
│   ├── employees/
│   ├── products/
│   ├── inventory/
│   ├── suppliers/
│   ├── customers/
│   ├── sales/
│   ├── orders/
│   ├── finance/
│   ├── validation/
│   ├── publication/
│   ├── synchronization/
│   ├── storage/
│   ├── events/
│   ├── services/
│   ├── repositories/
│   └── common/
├── migrations/
├── tests/
├── requirements.txt
├── Dockerfile
└── run.py
```

Cette organisation est indicative et pourra évoluer en fonction de la complexité des modules.

## 7.3. PostgreSQL

**Nom :** `yshop-postgres`

PostgreSQL sera la base relationnelle principale.

Il contiendra les données nécessitant des relations structurées, des transactions et des contraintes d'intégrité.

Domaines principaux :

- Entreprises.
- Établissements.
- Utilisateurs.
- Employés.
- Rôles.
- Permissions.
- Produits.
- Variantes.
- Catégories.
- Stocks.
- Mouvements.
- Fournisseurs.
- Clients.
- Commandes.
- Ventes.
- Paiements.
- Factures.
- Dépenses.
- Recettes.
- Événements de synchronisation.
- Tâches de validation.
- Journaux d'audit.

PostgreSQL sera la source de vérité transactionnelle pour les données métier structurées.

Les transactions importantes devront utiliser les mécanismes transactionnels de PostgreSQL.

L'accès à la base devra être réalisé depuis les services autorisés, et non directement depuis les clients.

## 7.4. ArangoDB

**Nom :** `yshop-arango`

ArangoDB sera utilisé pour les données orientées documents et graphes lorsque leur structure apporte une réelle valeur.

Il pourra notamment servir à représenter :

- Les relations entre entreprises.
- Les relations entre établissements.
- Les relations entre produits et catégories.
- Les relations entre produits et caractéristiques.
- Les relations entre fournisseurs et catalogues.
- Les relations entre clients et interactions commerciales.
- Les associations entre objets métier.
- Les structures hiérarchiques complexes.
- Les relations de recommandation.

ArangoDB permettra de représenter des relations complexes et de réaliser des traversées de graphes.

Il ne devra pas devenir une seconde source de vérité transactionnelle pour les ventes et les stocks.

Les responsabilités entre PostgreSQL et ArangoDB devront être explicites.

Lorsqu'une donnée relationnelle est représentée dans ArangoDB, les mécanismes de synchronisation entre les deux bases devront garantir la cohérence nécessaire.

L'utilisation d'ArangoDB devra être justifiée par les besoins fonctionnels. Les données simples et fortement transactionnelles resteront dans PostgreSQL.

## 7.5. SeaweedFS

**Nom :** `yshop-seaweedfs`

SeaweedFS sera utilisé pour le stockage des fichiers et objets.

Il ne s'agit pas d'une base de données métier supplémentaire, mais d'un système de stockage distribué de fichiers.

Il accueillera notamment :

- Images de produits.
- Images des boutiques.
- Logos.
- Documents commerciaux.
- Factures PDF.
- Reçus.
- Documents fournisseurs.
- Pièces jointes.
- Médias soumis à validation.
- Images originales et images optimisées.
- Documents d'archives.

Les fichiers ne devront pas être stockés directement dans PostgreSQL ou ArangoDB.

Les bases de données conserveront les métadonnées et les références vers les objets.

### Organisation logique

```text
yshop/
├── businesses/
│   └── {business_id}/
│       ├── products/
│       │   └── {product_id}/
│       │       ├── originals/
│       │       ├── optimized/
│       │       └── validation/
│       ├── storefront/
│       ├── documents/
│       ├── invoices/
│       └── archives/
```

Cette organisation représente une convention logique. Les objets seront identifiés par des clés uniques et associés à leur propriétaire dans les métadonnées.

Les fichiers devront être protégés par des politiques d'accès.

Les médias en attente de validation ne devront pas être accessibles publiquement.

Les URL publiques ne seront générées qu'après publication autorisée.

## 7.6. Conteneur Processing

**Nom :** `yshop-processing`

Ce conteneur sera indépendant du backend Flask.

Il constituera le moteur d'exécution des traitements asynchrones de Y-Shop.

Il devra permettre de traiter des opérations qui ne doivent pas bloquer les requêtes HTTP.

Responsabilités :

- Validation des produits.
- Analyse textuelle.
- Analyse d'images.
- Analyse multimodale.
- Extraction de métadonnées.
- Optimisation d'images.
- Génération de miniatures.
- Traitement de documents.
- Contrôles de cohérence.
- Exécution des tâches de synchronisation.
- Traitement des événements.
- Génération de rapports.
- Traitement des opérations périodiques.

### Architecture interne

```text
processing/
├── app/
│   ├── __init__.py
│   ├── config/
│   ├── workers/
│   ├── queues/
│   ├── tasks/
│   ├── validation/
│   │   ├── deterministic/
│   │   ├── text/
│   │   ├── image/
│   │   ├── multimodal/
│   │   └── reports/
│   ├── ai/
│   │   ├── providers/
│   │   ├── clients/
│   │   ├── models/
│   │   └── adapters/
│   ├── media/
│   ├── documents/
│   ├── synchronization/
│   ├── events/
│   ├── monitoring/
│   └── common/
├── tests/
├── requirements.txt
└── Dockerfile
```

### Fonctionnement

Le backend enregistre une tâche de traitement.

Le système de traitement la récupère dans une file de tâches, exécute les opérations nécessaires et transmet le résultat au backend.

Le traitement devra être :

- Asynchrone.
- Reprenable.
- Traçable.
- Idempotent lorsque possible.
- Limité en ressources.
- Configurable.
- Observable.

Le mécanisme de file de tâches pourra être basé sur Redis avec Celery ou une autre solution adaptée.

Redis, s'il est retenu, constituera un service d'infrastructure complémentaire et non une nouvelle base métier.

Pour la première version, une file persistante pourra également être construite autour de PostgreSQL, notamment à partir des tâches et événements enregistrés transactionnellement.

Le choix définitif du broker devra être réalisé lors de l'initialisation technique.

### Indépendance du moteur IA

Le conteneur Processing ne devra pas embarquer obligatoirement le modèle lui-même.

Il devra pouvoir appeler un moteur d'inférence local ou distant.

Exemples :

- RustingStrata.
- Un serveur compatible avec l'API OpenAI.
- Un moteur multimodal local.
- Un moteur d'inférence externe autorisé.

Le moteur pourra être exécuté sur le même ordinateur ou sur une machine GPU distincte.

Les traitements classiques devront rester fonctionnels même si le moteur IA est indisponible.

---

# 8. Architecture des conteneurs

## 8.1. Organisation Docker initiale

```text
Y-Shop/
│
├── backend/
│
├── processing/
│
├── infrastructure/
│   ├── postgres/
│   ├── arango/
│   └── seaweedfs/
│
├── docker-compose.yml
├── .env.example
├── .dockerignore
├── .gitignore
│
├── storage/
│   ├── postgres/
│   ├── arango/
│   └── seaweedfs/
│
├── scripts/
│
├── docs/
│
└── README.md
```

Les répertoires de données persistantes devront être séparés du code applicatif.

Les données ne devront pas disparaître lors de la reconstruction des conteneurs.

## 8.2. Services Docker

| Service | Responsabilité | Technologie |
|---|---|---|
| yshop-backend | API et logique métier | Flask |
| yshop-postgres | Données relationnelles | PostgreSQL |
| yshop-arango | Documents et graphes | ArangoDB |
| yshop-seaweedfs | Fichiers et médias | SeaweedFS |
| yshop-processing | Traitements asynchrones | Python |
| Broker éventuel | Files de tâches | Redis ou équivalent |

Chaque service devra disposer de :

- Son propre Dockerfile lorsque nécessaire.
- Ses variables d'environnement.
- Ses volumes persistants.
- Ses contrôles de santé.
- Ses politiques de redémarrage.
- Ses limites de ressources.
- Ses dépendances réseau.

Les versions des images devront être explicitement fixées pour assurer la reproductibilité des déploiements.

## 8.3. Réseau Docker

Les services internes communiqueront sur un réseau privé Docker.

Le backend pourra accéder aux bases de données et au stockage.

Processing pourra accéder aux services nécessaires à ses traitements.

Les bases de données et les services internes ne devront pas être exposés publiquement.

Seuls les points d'entrée explicitement nécessaires devront être publiés sur l'hôte.

## 8.4. Configuration

Les informations sensibles ne devront jamais être inscrites en dur dans les sources.

Le fichier `.env.example` devra documenter les variables nécessaires sans contenir de véritables secrets.

Exemples de catégories :

- Configuration Flask.
- URL PostgreSQL.
- Configuration ArangoDB.
- Configuration SeaweedFS.
- Configuration des files de tâches.
- URL du moteur IA.
- Paramètres de synchronisation.
- Identifiants d'entreprise et d'environnement lorsque nécessaires.

Les secrets réels devront être gérés hors du dépôt Git.

---

# 9. Modèle de données et séparation des responsabilités

## 9.1. Multi-entreprise

Y-Shop devra être conçu dès le départ comme une plateforme multi-entreprise.

Une entreprise ne devra jamais pouvoir consulter les données d'une autre entreprise sans autorisation explicite.

Les principales entités devront être associées à un `business_id`.

Le système devra intégrer une séparation stricte des données entre tenants.

Les vérifications d'autorisation devront être effectuées côté serveur, indépendamment des informations fournies par le client.

## 9.2. Multi-établissements

Une entreprise pourra posséder :

- Un siège.
- Plusieurs magasins.
- Plusieurs entrepôts.
- Plusieurs points de vente.
- Plusieurs équipes.
- Plusieurs responsables.

Les stocks, ventes et opérations devront pouvoir être rattachés à un établissement.

Les responsables autorisés pourront disposer d'une vision consolidée de l'entreprise.

## 9.3. Identifiants

Les objets métier devront utiliser des identifiants uniques, de préférence UUID.

Les identifiants devront être compatibles avec le fonctionnement hors ligne et la synchronisation entre différents systèmes.

## 9.4. Historisation

Les opérations sensibles devront conserver :

- L'identifiant de l'acteur.
- La date et l'heure.
- L'objet concerné.
- L'action réalisée.
- L'état précédent lorsque nécessaire.
- Le nouvel état.
- L'origine de l'opération.
- L'identifiant du périphérique.
- Les informations de traçabilité.

Les journaux d'audit ne devront pas être modifiables par les utilisateurs ordinaires.

---

# 10. Sécurité

La sécurité doit être intégrée dès la première version.

## 10.1. Authentification

Le système devra prendre en charge :

- Authentification des utilisateurs.
- Gestion des sessions.
- Renouvellement des jetons.
- Révocation des sessions.
- Vérification des adresses email.
- Vérification des numéros de téléphone lorsque nécessaire.
- Récupération de compte.
- Protection contre les tentatives répétées.

## 10.2. Autorisation

Le système devra utiliser un modèle RBAC (Role-Based Access Control), complété si nécessaire par des règles d'accès contextuelles.

Exemples de rôles :

- Business Owner.
- Business Administrator.
- Store Manager.
- Inventory Manager.
- Sales Manager.
- Cashier.
- Accountant.
- Employee.
- Auditor.

Les permissions devront être granulaires.

## 10.3. Protection des communications

Les communications distantes devront utiliser HTTPS.

Les communications entre le téléphone d'un employé et le serveur local devront également être sécurisées, notamment lorsque le réseau local n'est pas entièrement maîtrisé.

Les connexions distantes au serveur local devront passer par des mécanismes sécurisés, tels qu'un tunnel ou une connexion sortante authentifiée.

Aucun accès direct non sécurisé à l'API locale ne devra être autorisé depuis Internet.

## 10.4. Protection des données

Les données sensibles devront être protégées au repos et en transit.

Les fichiers privés ne devront pas être servis directement depuis un stockage public.

Les sauvegardes devront être chiffrées lorsque nécessaire.

Les opérations de suppression, d'export et de restauration devront être contrôlées.

---

# 11. Sauvegarde et récupération

Une entreprise ne doit pas perdre ses données à la suite d'une panne de son serveur local.

Le système devra prévoir :

- Sauvegardes PostgreSQL.
- Sauvegardes ArangoDB.
- Sauvegardes des objets SeaweedFS.
- Sauvegardes des configurations.
- Historique des sauvegardes.
- Vérification de l'intégrité.
- Procédures de restauration.
- Copie externe sécurisée.
- Surveillance des échecs.

Les sauvegardes locales devront pouvoir être transférées vers une destination externe autorisée.

La réplication ou la sauvegarde cloud ne devra pas remplacer les sauvegardes restaurables.

Des tests réguliers de restauration seront nécessaires.

---

# 12. API et conventions

## 12.1. Versionnement

L'API sera versionnée.

Préfixe initial :

`/api/v1/`

Les contrats d'API devront être documentés.

Une modification incompatible devra entraîner une évolution de version ou une stratégie de compatibilité explicite.

## 12.2. Domaines API

Première proposition de regroupement :

```text
/api/v1/auth
/api/v1/businesses
/api/v1/stores
/api/v1/employees
/api/v1/roles
/api/v1/products
/api/v1/categories
/api/v1/inventory
/api/v1/suppliers
/api/v1/customers
/api/v1/orders
/api/v1/sales
/api/v1/finance
/api/v1/pos
/api/v1/media
/api/v1/validation
/api/v1/publication
/api/v1/synchronization
/api/v1/events
/api/v1/reports
```

Les routes publiques devront être séparées logiquement des routes internes.

Exemples :

```text
/api/v1/public/stores/{store_slug}
/api/v1/public/stores/{store_slug}/products
/api/v1/public/products/{product_id}
```

Ces routes ne devront retourner que les données explicitement publiées.

## 12.3. Contrats et documentation

Le backend devra produire une documentation OpenAPI.

Les réponses API devront adopter un format cohérent.

Les erreurs devront comporter des codes identifiables, des messages explicites et des informations de diagnostic adaptées.

Les informations sensibles ne devront jamais être incluses dans les réponses d'erreur.

---

# 13. Observabilité et supervision

Y-Shop devra intégrer des mécanismes de supervision.

Les composants devront pouvoir être surveillés individuellement.

Indicateurs recommandés :

- Disponibilité du backend.
- Temps de réponse des API.
- Nombre de tâches en attente.
- Nombre de traitements en cours.
- Nombre de validations réussies.
- Nombre de validations refusées.
- Nombre de dossiers nécessitant une intervention humaine.
- Nombre de synchronisations en attente.
- Nombre de synchronisations échouées.
- Utilisation CPU.
- Utilisation RAM.
- Utilisation GPU.
- Espace disque disponible.
- État des bases de données.
- État du stockage.

Les journaux devront être structurés et inclure des identifiants de corrélation permettant de suivre une opération entre plusieurs services.

---

# 14. Extensibilité sectorielle

Y-Shop devra être capable de s'adapter à plusieurs secteurs d'activité.

Les modules génériques constitueront le noyau commun.

Des extensions spécialisées pourront ensuite être ajoutées.

Exemples :

**Commerce général :**
- Produits.
- Catégories.
- Stocks.
- Caisse.
- Commandes.

**Restauration :**
- Menus.
- Recettes.
- Ingrédients.
- Gestion des tables.
- Commandes de cuisine.
- Gestion des préparations.

**Habillement :**
- Tailles.
- Couleurs.
- Variantes.
- Collections.

**Électronique :**
- Références techniques.
- Numéros de série.
- Garanties.
- Accessoires.

**Grossistes et distributeurs :**
- Tarifs professionnels.
- Quantités minimales.
- Commandes en volume.
- Gestion des clients professionnels.

**Pharmacies et produits réglementés :**
- Gestion de lots.
- Dates de péremption.
- Traçabilité.
- Contrôles réglementaires spécifiques.

Les fonctionnalités réglementées devront être conçues selon les exigences du pays et du secteur. Leur présence dans le catalogue ne signifie pas que Y-Shop sera automatiquement conforme à toutes les réglementations applicables.

---

# 15. Architecture logique globale

La plateforme complète pourra être représentée ainsi :

```text
                       Y-SHOP CLOUD
                            |
            +---------------+---------------+
            |               |               |
       Public Store     Central API     Synchronization
            |               |               |
            +---------------+---------------+
                            |
                     Business Local
                            |
              +-------------+-------------+
              |             |             |
          Flask API     PostgreSQL    ArangoDB
              |                           |
              |                        Relations
              |
        +-----+------------------+
        |                        |
   SeaweedFS                 Processing
        |                        |
     Médias              +-------+-------+
                         |       |       |
                       Rules   AI      Media
                         |       |       |
                         +-------+-------+
                                 |
                          Validation Engine
                                 |
                          Publication Control
```

L'architecture centrale et l'architecture locale devront partager des contrats de données et des règles métier compatibles.

Cependant, les deux environnements ne devront pas être obligés d'avoir exactement les mêmes ressources matérielles ou la même topologie de déploiement.

---

# 16. Organisation du développement

Le projet sera développé progressivement.

Il est important de ne pas commencer par implémenter simultanément tous les modules fonctionnels.

La priorité sera de construire un socle technique fiable.

## Phase 1 — Infrastructure fondamentale

Objectif : démarrer l'environnement technique.

Travaux :

- Initialisation du dépôt.
- Structure des répertoires.
- Docker Compose.
- Conteneur Flask.
- Conteneur PostgreSQL.
- Conteneur ArangoDB.
- Conteneur SeaweedFS.
- Conteneur Processing.
- Réseau Docker.
- Volumes persistants.
- Variables d'environnement.
- Healthchecks.
- Connexions interservices.

Critère de réussite : tous les conteneurs démarrent et communiquent correctement.

## Phase 2 — Noyau applicatif

Objectif : créer les fondations métier.

Travaux :

- Configuration Flask.
- Architecture modulaire.
- Connexion PostgreSQL.
- Connexion ArangoDB.
- Connexion SeaweedFS.
- Migrations.
- Gestion des erreurs.
- Documentation OpenAPI.
- Tests.
- Journalisation.

## Phase 3 — Identité et multi-entreprise

Objectif : permettre la création et la gestion des entreprises.

Travaux :

- Utilisateurs.
- Authentification.
- Entreprises.
- Établissements.
- Employés.
- Rôles.
- Permissions.
- Isolation des tenants.
- Audit.

## Phase 4 — Catalogue et stockage

Objectif : permettre aux entreprises de gérer leurs produits.

Travaux :

- Catégories.
- Produits.
- Variantes.
- Attributs.
- Médias.
- Téléversement.
- Stockage SeaweedFS.
- Métadonnées.
- Historisation.

## Phase 5 — Processing et validation

Objectif : construire le système de contrôle des informations.

Travaux :

- File de tâches.
- Workers.
- Tâches asynchrones.
- Contrôles déterministes.
- Pipeline de validation.
- Connexion à un moteur IA.
- Analyse textuelle.
- Analyse visuelle.
- Rapports.
- Intervention humaine.
- États de validation.

## Phase 6 — Publication et synchronisation

Objectif : rendre les boutiques visibles en ligne.

Travaux :

- Catalogue public.
- Publication contrôlée.
- Outbox.
- Synchronisation.
- Idempotence.
- Reprise après panne.
- Gestion des conflits.
- Accusés de réception.
- États de publication.

## Phase 7 — Gestion opérationnelle

Objectif : permettre l'exploitation quotidienne de l'entreprise.

Travaux :

- Stocks.
- Fournisseurs.
- Approvisionnements.
- Ventes.
- Clients.
- Commandes.
- Caisse.
- Finance opérationnelle.
- Rapports.

## Phase 8 — Fonctionnement multiétablissements

Objectif : supporter les entreprises plus complexes.

Travaux :

- Entrepôts multiples.
- Magasins multiples.
- Transferts.
- Consolidation.
- Permissions par établissement.
- Rapports consolidés.

## Phase 9 — Extensions et intégrations

Objectif : développer l'écosystème.

Travaux :

- Intégration Y-Transit.
- Paiements.
- Modules sectoriels.
- Personnalisation avancée des vitrines.
- Analyses avancées.
- Recommandations.
- Assistants IA.

---

# 17. Exigences techniques non négociables

Les règles suivantes devront être respectées pendant tout le développement :

1. Aucune opération métier importante ne devra dépendre exclusivement de la disponibilité d'Internet.
2. Le backend Flask ne devra pas exécuter directement les traitements lourds.
3. Le conteneur Processing devra être indépendant et extensible.
4. PostgreSQL sera la source de vérité transactionnelle des données métier structurées.
5. ArangoDB sera utilisé pour les documents et relations complexes, sans duplication incontrôlée des responsabilités.
6. SeaweedFS sera responsable du stockage des objets et médias.
7. Les fichiers ne devront pas être stockés directement dans les bases relationnelles.
8. Les données privées ne devront jamais être publiées automatiquement.
9. Toute publication devra être autorisée et traçable.
10. La validation IA devra être distincte des contrôles déterministes.
11. Une incertitude de l'IA devra pouvoir déclencher une intervention humaine.
12. Les traitements devront être traçables et reprendre après interruption.
13. Les événements de synchronisation devront être idempotents.
14. Les données d'une entreprise devront être isolées de celles des autres entreprises.
15. Les opérations financières et de stock devront préserver leur cohérence transactionnelle.
16. Les conteneurs devront utiliser des volumes persistants.
17. Les secrets ne devront jamais être versionnés dans Git.
18. Les interfaces publiques ne devront jamais exposer les données internes.
19. Le système devra permettre de remplacer le moteur IA sans réécrire les modules métier.
20. Les sauvegardes et procédures de restauration devront être testées.

---

# 18. Première cible de réalisation

La première version technique de Y-Shop ne cherchera pas à implémenter immédiatement un ERP complet.

Elle devra d'abord démontrer la viabilité de son architecture.

Le premier scénario fonctionnel de bout en bout sera :

1. Un administrateur crée une entreprise.
2. Il crée un établissement.
3. Il crée un compte employé.
4. L'employé se connecte.
5. Il crée une catégorie.
6. Il soumet un produit avec une description et des images.
7. Le produit est enregistré dans PostgreSQL.
8. Les médias sont enregistrés dans SeaweedFS.
9. Une tâche de validation est créée.
10. Le conteneur Processing récupère la tâche.
11. Les contrôles déterministes et IA sont exécutés.
12. Un rapport de validation est généré.
13. Le produit est accepté, refusé ou transmis à un responsable.
14. Si accepté, il devient éligible à la synchronisation.
15. Le système transmet le produit au service central.
16. La publication est confirmée.
17. Le produit devient visible sur la boutique publique.

Ce scénario permettra de vérifier les interactions entre tous les composants fondamentaux.

---

# 19. Conclusion

Y-Shop ambitionne de devenir une infrastructure numérique complète pour les entreprises.

Sa valeur ne résidera pas uniquement dans la création de vitrines commerciales, mais dans sa capacité à relier les activités physiques d'une entreprise à un environnement numérique cohérent.

La combinaison d'un système local-first, d'une infrastructure centrale, d'un moteur de traitement indépendant et d'une validation intelligente doit permettre de proposer une solution adaptable à des entreprises de tailles et de secteurs différents.

Le développement devra privilégier la fiabilité, la cohérence des données, la sécurité, la modularité et la continuité opérationnelle.

**La première mission de l'équipe de développement est de construire le socle Docker et les connexions entre les cinq composants fondamentaux : Flask, PostgreSQL, ArangoDB, SeaweedFS et Processing.**

Ce socle devra être suffisamment propre pour accueillir progressivement les modules métier sans nécessiter de réécriture fondamentale de l'architecture.
