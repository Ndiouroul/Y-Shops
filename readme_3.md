# Y-Shops — README technique et infrastructure

## 1. Présentation

Y-Shops repose sur une architecture modulaire et conteneurisée. L'objectif est de séparer clairement les responsabilités : gestion métier, stockage des données, fichiers, communication asynchrone, traitements, intelligence artificielle et supervision.

L'infrastructure doit pouvoir commencer avec une configuration relativement simple, puis évoluer progressivement vers plusieurs serveurs sans devoir reconstruire toute l'application.

Les principes fondamentaux sont :

- Séparer les responsabilités techniques.
- Éviter qu'un composant accède directement aux données internes d'un autre sans nécessité.
- Centraliser les règles métier dans le backend.
- Privilégier les traitements asynchrones lorsqu'une réponse immédiate n'est pas nécessaire.
- Assurer la traçabilité des opérations.
- Permettre l'évolution indépendante des différents composants.

## 2. Architecture générale

L'architecture s'organise autour de plusieurs ensembles :

1. Les applications clientes : desktop, mobile et interfaces web.
2. Le backend Flask : point d'entrée des opérations métier.
3. Les bases de données : PostgreSQL et ArangoDB.
4. Le stockage de fichiers : SeaweedFS.
5. Le système événementiel : Redpanda.
6. Le cache et les mécanismes temporaires : Redis.
7. Les traitements en arrière-plan : Processing Workers.
8. Le service GPU : Workshop Cloud.
9. La supervision : Prometheus et les outils associés.

### Vue d'ensemble

```text
                 APPLICATIONS CLIENTES
              Desktop / Mobile / Web
                         |
                         v
                  BACKEND FLASK
                         |
          +--------------+--------------+
          |              |              |
          v              v              v
     PostgreSQL       ArangoDB       SeaweedFS
          |              |              |
          +--------------+--------------+
                         |
                         v
                      REDPANDA
                         |
              +----------+----------+
              |                     |
              v                     v
       PROCESSING WORKERS        ANALYTICS
              |
       +------+------+ 
       |      |      |
       v      v      v
     Redis  GPU   Notifications
          Workshop    et paiements
           Cloud

             PROMETHEUS
          Supervision globale
```

Ce schéma représente les responsabilités logiques. Il ne signifie pas que chaque bloc doit nécessairement être déployé sur un serveur distinct.

## 3. Organisation des conteneurs Docker

Le déploiement initial doit utiliser Docker Compose.

Les composants seront organisés en conteneurs indépendants afin de pouvoir les redémarrer, les mettre à jour et faire évoluer leurs ressources séparément.

### 3.1 Conteneur Backend Flask

**Nom proposé : `yshops-backend`**

Il constitue le point d'entrée principal de Y-Shops.

Responsabilités :

- Exposer l'API REST.
- Authentifier les utilisateurs.
- Gérer les comptes et les permissions.
- Gérer les boutiques.
- Gérer les produits et les catalogues.
- Gérer les commandes et les ventes.
- Gérer les abonnements et les capacités des packages.
- Enregistrer les opérations comptables.
- Contrôler les demandes de partage de produits.
- Communiquer avec les bases de données.
- Publier les événements dans Redpanda.
- Déclencher les traitements nécessaires.

Le backend doit appliquer les règles métier et ne pas déléguer leur validation aux applications clientes.

Il ne doit pas effectuer directement les traitements lourds qui pourraient bloquer les requêtes des utilisateurs.

### 3.2 Conteneur PostgreSQL

**Nom proposé : `yshops-postgres`**

PostgreSQL constitue la base transactionnelle principale.

Il stocke notamment :

- Les utilisateurs et leurs comptes.
- Les boutiques et leurs paramètres.
- Les rôles et permissions.
- Les packages et abonnements.
- Les paiements et facturations.
- Les ventes et achats.
- Les commandes.
- Les mouvements comptables.
- Les journaux d'opérations.
- Les informations de synchronisation.
- Les références vers les fichiers SeaweedFS.

PostgreSQL doit assurer les transactions, les contraintes d'intégrité et la cohérence des données critiques.

Les opérations financières doivent bénéficier de transactions atomiques et de mécanismes empêchant les doubles enregistrements.

### 3.3 Conteneur ArangoDB

**Nom proposé : `yshops-arangodb`**

ArangoDB intervient principalement pour les données documentaires et les relations complexes.

Il pourra gérer :

- Les relations entre boutiques.
- Les relations entre fournisseurs, grossistes et revendeurs.
- Les réseaux de distribution.
- Les relations entre produits.
- Les relations de partage entre boutiques.
- Les recommandations.
- Les relations de popularité.
- Les parcours et connexions entre différents acteurs.

ArangoDB complète PostgreSQL. Il ne doit pas devenir une seconde base transactionnelle concurrente pour les opérations comptables et financières.

Les responsabilités de chaque base doivent rester clairement définies afin d'éviter les incohérences.

### 3.4 Conteneur SeaweedFS

**Nom proposé : `yshops-seaweedfs`**

SeaweedFS assure le stockage des fichiers et des objets.

Il accueillera notamment :

- Les photographies des produits.
- Les images des boutiques.
- Les documents PDF.
- Les factures d'achat.
- Les justificatifs.
- Les pièces jointes.
- Les documents administratifs.
- Les archives des boutiques.
- Les fichiers nécessaires aux opérations de validation.

Les bases de données conserveront les métadonnées et les références des fichiers, tandis que SeaweedFS conservera les fichiers eux-mêmes.

Le stockage devra prévoir une politique de sauvegarde et de réplication adaptée à l'évolution du volume.

### 3.5 Conteneur Redpanda

**Nom proposé : `yshops-redpanda`**

Redpanda constitue le système central de transport des événements.

Il permettra de découpler le backend des traitements secondaires.

Exemples d'événements :

- `user.created`
- `shop.created`
- `product.created`
- `product.updated`
- `product.shared`
- `order.created`
- `sale.completed`
- `purchase.recorded`
- `payment.confirmed`
- `subscription.expired`
- `gpu.job.completed`
- `accounting.daily_closure`

Les workers pourront s'abonner aux événements qui les concernent.

Un même événement pourra être exploité par plusieurs consommateurs sans que le backend doive appeler chaque service individuellement.

Les événements financiers devront être traités avec des mécanismes d'idempotence pour éviter les doublons.

Il faudra également prévoir une stratégie de reprise des messages échoués et de conservation des événements.

### 3.6 Conteneur Redis

**Nom proposé : `yshops-redis`**

Redis sera utilisé pour les données temporaires et les opérations nécessitant un accès rapide.

Utilisations possibles :

- Cache des données fréquemment consultées.
- Sessions temporaires.
- Données temporaires de synchronisation.
- Limitation du nombre de requêtes.
- Verrous temporaires lors de certaines modifications.
- Petits états intermédiaires de traitement.

Pour les modifications simultanées d'un produit, Redis pourra participer à la gestion des verrous temporaires.

Cependant, PostgreSQL devra rester l'autorité finale grâce à la vérification des versions et aux contraintes transactionnelles.

Redis ne doit pas être considéré comme la source de vérité des données métier.

### 3.7 Conteneur Processing Workers

**Nom proposé : `yshops-processing`**

Ce conteneur regroupe les processus de traitement en arrière-plan.

Il consomme les événements Redpanda et exécute les opérations qui ne nécessitent pas une réponse immédiate au client.

Ses responsabilités pourront inclure :

- Traitements comptables.
- Vérifications de cohérence.
- Clôtures journalières.
- Calculs de facturation.
- Gestion des expirations d'abonnements.
- Notifications par email et SMS.
- Traitement des paiements.
- Gestion des remboursements.
- Archivage et restauration des boutiques.
- Calculs statistiques.
- Mise à jour des classements.
- Traitements de validation par intelligence artificielle.
- Préparation des rapports.

Les traitements devront être organisés en modules indépendants.

À mesure que la charge augmente, certains modules pourront être séparés dans leurs propres conteneurs afin de disposer de ressources et de capacités de traitement indépendantes.

## 4. Workshop Cloud — Infrastructure GPU

Workshop Cloud constitue le service d'intelligence artificielle partagé de Y-Shops.

Il doit être conçu comme un service indépendant du backend principal.

Le backend ne doit pas gérer directement les GPU. Il transmet des demandes au service Workshop Cloud, qui se charge de leur exécution.

### Responsabilités

- Enregistrer les machines GPU disponibles.
- Connaître leurs ressources et capacités.
- Gérer les modèles disponibles.
- Recevoir les demandes d'inférence.
- Organiser les files de traitement.
- Distribuer les demandes aux machines appropriées.
- Récupérer les résultats.
- Mesurer les consommations.
- Calculer les coûts des opérations.
- Produire les relevés de consommation.

### Types de traitements

Deux grandes catégories sont prévues :

**Génération**

- Assistance aux commerçants.
- Génération de descriptions.
- Aide à la rédaction.
- Autres fonctions conversationnelles.

Le tarif prévu est de 0,20 FCFA par mot généré.

**Validation**

- Vérification des photographies.
- Vérification de la cohérence entre image et description.
- Vérification des informations publiées.
- Contrôle de certaines informations de compte.

Le tarif prévu est de 50 FCFA par opération de validation.

### Facturation GPU

Seul le service GPU est postpayé.

Chaque demande devra être identifiée et associée à son utilisateur, sa boutique et son type de traitement.

Après exécution, Workshop Cloud transmettra les informations de consommation et le coût calculé.

Les consommations seront cumulées pour produire la facturation périodique.

Les contributions GPU des commerçants et des propriétaires indépendants seront également suivies séparément afin de calculer leurs rémunérations.

## 5. Paiements et services financiers

Le système de paiement doit être isolé dans des modules spécialisés.

PayDunya est le fournisseur envisagé pour l'intégration des paiements.

Les modules devront gérer :

- Les paiements des packages.
- Les paiements des services GPU.
- Les confirmations de paiement.
- Les notifications de paiement.
- Les remboursements.
- Les demandes de retrait des contributeurs GPU.
- Les rapports de transactions.

Les confirmations devront être vérifiées à partir des notifications fiables du fournisseur et non simplement à partir du retour de l'utilisateur sur le site.

Chaque transaction devra posséder un identifiant unique permettant d'éviter les doubles traitements.

Les possibilités réelles de transfert sortant vers Wave et Orange Money devront être confirmées auprès du fournisseur avant leur implémentation.

## 6. Comptabilité et intégrité des données

Le système comptable doit être construit autour d'un historique fiable des opérations.

Chaque boutique possède ses propres données comptables.

Les opérations doivent être enregistrées de manière traçable.

L'architecture devra permettre :

- L'enregistrement des ventes.
- L'enregistrement des achats.
- Le suivi des recettes et dépenses.
- Le suivi des mouvements financiers.
- Les rapprochements comptables.
- Les clôtures journalières.
- Les rapports périodiques.

Une piste d'audit cryptographique pourra être mise en place.

À chaque clôture, le système pourra calculer une empreinte des opérations et de l'état comptable afin de détecter les modifications ultérieures.

Une incohérence devra déclencher une alerte et un rapport destiné aux responsables concernés.

L'empreinte cryptographique permettra de détecter certaines altérations, mais ne remplacera pas les contrôles comptables et les vérifications de cohérence.

Les corrections devront être traçables et ne pas effacer silencieusement l'historique des opérations.

## 7. Gestion des événements et statistiques

Redpanda permettra de transmettre les événements utiles aux systèmes statistiques.

Les données exploitées pourront concerner :

- Les consultations de boutiques.
- Les consultations de produits.
- Les likes.
- Les votes.
- Les interactions.
- Les ventes.
- Les produits les plus consultés.
- Les boutiques les plus populaires.
- Les tendances commerciales.

Les workers pourront agréger ces événements et produire des indicateurs.

Les données statistiques ne devront pas ralentir les opérations commerciales principales.

## 8. Notifications

Le système de notifications sera géré par des workers spécialisés.

Il devra prendre en charge :

- Les emails.
- Les SMS.
- Les notifications relatives aux packages.
- Les rappels d'expiration.
- Les confirmations de paiement.
- Les rapports de consommation GPU.
- Les rapports de rémunération.
- Les alertes comptables.
- Les alertes de sécurité.

Les notifications devront être déclenchées à partir d'événements ou de traitements planifiés.

Les fournisseurs de SMS et d'email devront être configurables par variables d'environnement.

## 9. Gestion des archives

La fermeture définitive d'une boutique ne doit pas entraîner la suppression immédiate de ses données.

Le système devra pouvoir :

1. Identifier les données de la boutique.
2. Préparer une archive cohérente.
3. Compresser les données.
4. Conserver les fichiers associés.
5. Enregistrer les références de l'archive.
6. Permettre une restauration ultérieure.

SeaweedFS accueillera les fichiers d'archives et PostgreSQL conservera les informations nécessaires à leur gestion.

Lorsqu'une boutique est restaurée, ses données devront retrouver leur état antérieur.

Sa publication restera toutefois soumise aux capacités du package actuellement actif.

## 10. Supervision et observabilité

### 10.1 Prometheus

**Nom proposé : `yshops-prometheus`**

Prometheus sera utilisé pour collecter les métriques techniques.

Il surveillera notamment :

- L'utilisation du CPU.
- L'utilisation de la mémoire.
- L'espace disque.
- L'état des conteneurs.
- Les performances du backend.
- Le nombre de requêtes.
- Les erreurs HTTP.
- Les temps de réponse.
- Les files de traitement.
- Les performances des workers.
- Les ressources GPU lorsqu'elles sont exposées par les machines concernées.

Des exportateurs adaptés pourront être ajoutés pour PostgreSQL, Redis, les machines et les conteneurs.

Une interface de visualisation comme Grafana pourra être ajoutée pour consulter les tableaux de bord.

### 10.2 Journalisation

Les composants devront produire des journaux structurés.

Chaque opération importante devra pouvoir être reliée à un identifiant de requête ou de traitement.

Cela permettra de suivre le parcours d'une opération depuis le backend jusqu'au worker ou au service GPU.

Les informations sensibles, mots de passe et clés API ne devront jamais être enregistrés dans les journaux.

## 11. Sécurité

Les communications internes devront être limitées au réseau Docker ou aux réseaux privés prévus pour l'infrastructure.

Les règles suivantes devront être appliquées :

- Ne pas exposer directement PostgreSQL sur Internet.
- Ne pas exposer directement ArangoDB sur Internet.
- Ne pas exposer directement Redis sur Internet.
- Ne pas exposer directement SeaweedFS sur Internet.
- Protéger les interfaces d'administration.
- Utiliser des secrets pour les clés API.
- Séparer les droits des différents services.
- Chiffrer les communications sensibles.
- Limiter les accès au service GPU.
- Mettre en place des sauvegardes protégées.

Les applications clientes ne devront jamais accéder directement aux bases de données.

Toutes les opérations métier passeront par les interfaces prévues.

## 12. Sauvegardes et restauration

Les données critiques devront être sauvegardées régulièrement.

Les sauvegardes concerneront :

- PostgreSQL.
- ArangoDB.
- SeaweedFS.
- Les configurations nécessaires au redémarrage des services.
- Les informations indispensables à la restauration des archives.

Les sauvegardes devront être stockées sur un emplacement distinct de celui des données principales.

Il faudra tester régulièrement la restauration, et pas seulement vérifier que les sauvegardes existent.

La politique de sauvegarde devra définir les fréquences, la durée de conservation et les objectifs de récupération.

## 13. Organisation Docker Compose

Le projet devra être organisé de manière lisible.

Arborescence proposée :

```text
Y-Shops/
│
├── README.md
├── docker-compose.yml
├── .env.example
├── .gitignore
│
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── services/
│   │   ├── repositories/
│   │   ├── security/
│   │   └── config/
│   └── tests/
│
├── processing/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── workers/
│   │   ├── accounting/
│   │   ├── billing/
│   │   ├── payments/
│   │   ├── notifications/
│   │   ├── archives/
│   │   ├── analytics/
│   │   └── ai_validation/
│   └── tests/
│
├── infrastructure/
│   ├── postgres/
│   ├── arangodb/
│   ├── seaweedfs/
│   ├── redpanda/
│   ├── redis/
│   └── prometheus/
│
├── workshop-cloud/
│   ├── gateway/
│   ├── scheduler/
│   ├── metering/
│   └── workers/
│
├── scripts/
│   ├── backup/
│   ├── restore/
│   └── maintenance/
│
└── docs/
    ├── functional/
    ├── operational/
    └── technical/
```

Cette arborescence constitue une proposition initiale. Les modules pourront évoluer sans imposer une séparation artificielle de tous les services dès le départ.

## 14. Variables d'environnement

Les configurations sensibles ne devront pas être inscrites directement dans le code.

Un fichier `.env.example` indiquera les variables nécessaires.

Exemples de catégories :

- Configuration Flask.
- Identifiants PostgreSQL.
- Identifiants ArangoDB.
- Configuration SeaweedFS.
- Configuration Redpanda.
- Configuration Redis.
- Clés API PayDunya.
- Configuration email et SMS.
- Adresse du service Workshop Cloud.
- Paramètres de supervision.

Le véritable fichier `.env` ne devra jamais être envoyé dans le dépôt Git.

Les secrets de production devront être gérés de manière sécurisée.

## 15. Évolution et montée en charge

L'infrastructure doit pouvoir évoluer progressivement.

### Première étape

Déploiement initial sur un seul serveur :

- Backend Flask.
- PostgreSQL.
- ArangoDB.
- SeaweedFS.
- Redpanda.
- Redis.
- Processing Workers.
- Prometheus.

### Deuxième étape

Séparation des ressources :

- Backend sur un serveur applicatif.
- Bases de données sur un serveur dédié.
- Stockage sur un espace adapté.
- Processing Workers sur un serveur indépendant.
- Workshop Cloud sur une infrastructure GPU séparée.

### Troisième étape

Évolution vers une architecture distribuée :

- Plusieurs instances du backend.
- Plusieurs groupes de workers.
- Répartition des traitements Redpanda.
- Réplication des bases de données.
- Stockage distribué.
- Plusieurs machines GPU.
- Supervision centralisée.

L'objectif est de pouvoir augmenter les capacités de chaque partie indépendamment des autres.

## 16. Technologies retenues

| Technologie | Rôle |
|---|---|
| Python / Flask | Backend et API |
| PostgreSQL | Données transactionnelles |
| ArangoDB | Relations et données documentaires |
| SeaweedFS | Fichiers et objets |
| Redpanda | Événements et communication asynchrone |
| Redis | Cache et données temporaires |
| Docker / Compose | Conteneurisation |
| Prometheus | Collecte des métriques |
| Grafana | Visualisation de la supervision, prévue |
| Workshop Cloud | Exécution et gestion des services GPU |

### Technologie non retenue pour le démarrage

**Apache Airflow**

Airflow n'est pas prévu dans la première version.

Les traitements événementiels et les tâches planifiées seront initialement pris en charge par les workers et les mécanismes de planification adaptés.

Airflow pourra être étudié ultérieurement si Y-Shops nécessite des workflows complexes, longs et dépendants les uns des autres.

## 17. Principes techniques non négociables

1. PostgreSQL reste la référence pour les transactions métier et financières.
2. ArangoDB complète PostgreSQL, sans le remplacer.
3. SeaweedFS stocke les fichiers, pas les données relationnelles métier.
4. Redpanda transporte les événements entre les composants.
5. Redis reste un système auxiliaire, jamais la source de vérité.
6. Les workers exécutent les traitements asynchrones.
7. Workshop Cloud reste indépendant de l'application principale.
8. Les opérations financières doivent être traçables et protégées contre les doublons.
9. Les données des boutiques ne doivent pas être supprimées lors de leur fermeture.
10. Chaque composant doit pouvoir évoluer sans rendre toute l'infrastructure dépendante d'un seul processus.

## 18. Conclusion

Y-Shops doit être construit comme une plateforme modulaire, capable de fonctionner initialement sur une infrastructure modeste et d'évoluer vers une architecture distribuée.

La séparation entre backend, bases de données, stockage, événements, traitements et infrastructure GPU permettra de faire évoluer chaque domaine selon ses propres besoins.

La priorité du développement sera de disposer d'un socle fiable : API Flask, PostgreSQL, ArangoDB, SeaweedFS, Redpanda, Redis et Processing Workers.

La supervision avec Prometheus sera intégrée dès le départ afin de suivre le comportement réel du système.

L'architecture devra rester suffisamment souple pour accueillir progressivement de nouvelles fonctionnalités et de nouvelles capacités sans remettre en cause les fondations de Y-Shops.

---

# Annexe — Pile de données et préparation de la version 2

*Ajoutée le 2026-12-06. Décision du propriétaire. Règles communes : `readme_cons.md` §35.*

## Trois systèmes de données, propres à Y-Shops

La pile Docker de Y-Shops a **ses propres** instances (`yshops-postgres`, `yshops-arango`, `yshops-seaweedfs`). Aucune base n'est partagée avec un autre projet.

- **PostgreSQL** : la source de vérité. Toute écriture métier commence ici.
- **SeaweedFS**, bucket `yshops-files` : tous les fichiers (images des produits et des boutiques, logos, documents). Ce stockage est toujours actif (`YS_STORAGE_BACKEND=s3` par défaut). Les fichiers privés sont servis par l'application après contrôle d'accès. Y-GPU les lit par un lien signé qui expire (`/media/t`). Au démarrage du worker, les fichiers de l'ancien stockage local sont repris dans le bucket sans rien écraser.
- **ArangoDB**, base `yshops` : les **relations entre entités** (boutiques, abonnements, votes, gérants, vendeurs, produits, commandes…). C'est une projection de PostgreSQL, réconciliée par le worker toutes les `GRAPH_SYNC_SECONDS` (300 s par défaut) et reconstructible à tout moment. Une panne d'ArangoDB ne bloque aucune opération.

Identifiants dans `.env` (mode 600) : `YS_SEAWEED_ACCESS_KEY`, `YS_SEAWEED_SECRET_KEY`, `YS_ARANGO_PASSWORD`. La configuration S3 de SeaweedFS (`seaweedfs-s3.local.json`) est générée et n'est pas versionnée. Les sauvegardes chiffrées (`.backup.env`, clé détenue par le worker seul) comprennent PostgreSQL, le bucket et l'export JSONL du graphe.

## Graphe des relations (`services/graph.py`, graphe `yshops`)

Le graphe ne contient aucune donnée personnelle : ni e-mail, ni téléphone, ni nom de personne, ni adresse, ni montant de paiement. Le test `tests/test_graph.py` le vérifie.

Sommets :

| Collection | Table source | Attributs copiés |
|---|---|---|
| `users` | `User` | account_type, status |
| `shops` | `Shop` | kind, slug, name, city, status |
| `categories` | `Category` | name, slug |
| `products` | `Product` | name, brand, status |
| `subscriptions` | `Subscription` | kind, tier, name, status, starts_at, expires_at |
| `orders` | `Order` | number, status, delivery_mode, created_at |
| `suppliers` | `Supplier` | name |
| `shares` | `ShareRequest` | status, created_at |

Arêtes :

| Relation | Sens | Source (clé → clé) | Attributs |
|---|---|---|---|
| `owns` | `users` → `shops` | `Shop` (owner_id → id) | |
| `member_of` | `users` → `shops` | `ShopMember` (user_id → shop_id) | role, status, expires_at |
| `category_of` | `categories` → `shops` | `Category` (id → shop_id) | |
| `sells` | `shops` → `products` | `Product` (shop_id → id) | |
| `in_category` | `products` → `categories` | `Product` (id → category_id) | |
| `subscribed` | `users` → `subscriptions` | `Subscription` (user_id → id) | |
| `ordered_from` | `orders` → `shops` | `Order` (id → shop_id) | |
| `ordered_product` | `orders` → `products` | `Order` (id → product_id) | quantity |
| `placed` | `users` → `orders` | `Order` (customer_user_id → id) | |
| `supplies` | `suppliers` → `shops` | `Supplier` (id → shop_id) | |
| `supplier_is_shop` | `suppliers` → `shops` | `Supplier` (id → linked_shop_id) | |
| `shares_from` | `shares` → `shops` | `ShareRequest` (id → from_shop_id) | |
| `shares_to` | `shares` → `shops` | `ShareRequest` (id → to_shop_id) | |
| `listed_in` | `products` → `shops` | `SharedListing` (product_id → shop_id) | active |
| `voted` | `users` → `shops` | `Rating` (voter_user_id → shop_id) | score |
| `reacted` | `users` → `shops` | `Reaction` (voter_user_id → shop_id) | kind |

Lecture des relations : `graph.neighbors("<collection>", "<id>", depth)`.

## Version 2 : architecture hexagonale

La version 2 réorganisera Y-Shops en ports et adaptateurs, selon la cible commune de `readme_cons.md` §35.4 :
- `domain/` : règles métier en Python pur ;
- `application/` : cas d'usage ;
- `ports/` : interfaces ;
- `adapters/` : PostgreSQL, SeaweedFS, ArangoDB, Y-GPU, paiements, e-mail, comptabilité, web.

Pour la migration :
- le module de stockage actuel devient l'adaptateur SeaweedFS du port `FileStore` ;
- `services/graph.py` devient la déclaration du graphe côté domaine et l'adaptateur ArangoDB du port `RelationGraph` ;
- les modules `services/*.py` se répartissent entre `domain/` et `application/` ;
- les tests actuels restent le filet de sécurité de la migration.

La pile de données ne change pas.
