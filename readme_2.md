# Y-SHOPS
## README — Architecture opérationnelle et fonctionnement des services

**Version :** 1.0  
**Projet :** Y-Shops  
**Nature :** Spécifications opérationnelles  
**Statut :** Document de référence pour l'organisation des services

---

# 1. Objectif du document

Ce document décrit le fonctionnement opérationnel de Y-Shops.

Il définit les processus nécessaires pour faire fonctionner les différents services de la plateforme, depuis les actions effectuées par les utilisateurs jusqu'à leur traitement, leur validation, leur facturation et leur conservation.

Il complète le README fonctionnel.

Le présent document ne définit pas encore les détails d'implémentation des composants logiciels ou de l'infrastructure.

Il se concentre sur :

- Les processus commerciaux.
- Les abonnements.
- Les paiements.
- La facturation.
- Les services IA.
- La distribution des tâches GPU.
- La rémunération des contributeurs.
- La messagerie.
- Les notifications.
- Les opérations comptables.
- La synchronisation des données.
- L'archivage.
- La surveillance opérationnelle.

# 2. Organisation générale des services

Y-Shops fonctionne autour de plusieurs domaines opérationnels.

| Domaine | Responsabilité |
|---|---|
| Gestion commerciale | Boutiques, produits, fournisseurs et commandes |
| Gestion locale | Stocks, ventes, achats et comptabilité |
| Abonnements | Packages, capacités et renouvellements |
| Paiements | Encaissements et transferts |
| Services IA | Génération et validation |
| Workshop Cloud | Attribution et exécution des tâches GPU |
| Contribution GPU | Gestion des ressources et rémunérations |
| Messagerie | Échanges entre utilisateurs |
| Notifications | Information et alertes |
| Comptabilité | Écritures, clôtures et rapprochements |
| Analyse | Popularité, statistiques et rapports |
| Archivage | Conservation et restauration des données |

Chaque domaine doit pouvoir fonctionner indépendamment dans son périmètre tout en communiquant avec les autres.

# 3. Processus d'inscription et d'ouverture d'un compte

## 3.1. Création d'un compte

Lorsqu'un utilisateur s'inscrit :

1. Il renseigne ses informations.
2. Il confirme son numéro de téléphone.
3. Il vérifie son adresse email lorsque nécessaire.
4. Il choisit son type de compte.
5. Le système crée son espace utilisateur.
6. Il reçoit une confirmation.

Les catégories commerciales comprennent notamment :

- Commerçant.
- Fournisseur.
- Grossiste.
- Revendeur.
- Contributeur GPU indépendant.

Un même utilisateur peut disposer de plusieurs activités selon les permissions et les règles de la plateforme.

## 3.2. Création d'une boutique

Lorsqu'un commerçant crée une boutique :

1. Le système vérifie ses capacités disponibles.
2. La boutique est créée.
3. Un identifiant unique lui est attribué.
4. Son QR code est généré.
5. Son propriétaire est associé.
6. Les permissions initiales sont configurées.
7. La boutique devient disponible selon son état de publication.

La création d'une boutique supplémentaire doit toujours respecter les capacités du package.

# 4. Gestion opérationnelle des packages

## 4.1. Souscription

Le processus de souscription fonctionne ainsi :

1. Le commerçant choisit un package.
2. Le système vérifie le nombre de boutiques et de produits demandé.
3. Le montant est calculé.
4. Une demande de paiement est créée.
5. Le commerçant effectue son paiement.
6. Le prestataire confirme le paiement.
7. Le package est activé.
8. Les capacités correspondantes deviennent disponibles.
9. Le commerçant reçoit une confirmation.

Un package ne doit pas être activé sur la seule base d'une redirection réussie depuis une page de paiement. La confirmation effective du paiement doit être vérifiée.

## 4.2. Durée de validité

Chaque package possède :

- Une date de souscription.
- Une date de début.
- Une date d'expiration.
- Une durée de trente jours.
- Un statut.

Les packages simultanés sont traités indépendamment.

## 4.3. Gestion des chevauchements

Lorsqu'un commerçant souscrit un deuxième package avant l'expiration du premier :

1. Le nouveau package est activé après confirmation du paiement.
2. Ses capacités sont ajoutées aux capacités du package encore actif.
3. Les deux packages conservent leurs dates d'expiration respectives.
4. Le système calcule les capacités totales disponibles.
5. À l'expiration de l'un des packages, seules ses capacités sont retirées.

Exemple :

| Package | Boutiques | Produits |
|---|---:|---:|
| A | 5 | 100 |
| B | 10 | 450 |
| Total temporaire | 15 | 550 |

À l'expiration de A, le compte conserve les capacités de B.

Si A est renouvelé, ses capacités sont à nouveau ajoutées.

## 4.4. Processus d'expiration

Le processus d'expiration doit être automatisé.

Séquence :

1. Détection de l'approche de l'expiration.
2. Notification préventive.
3. Envoi d'un email.
4. Notification mobile.
5. Pendant les dernières vingt-quatre heures, envoi de notifications SMS.
6. Expiration du package après trente jours.
7. Ouverture du délai supplémentaire de vingt-quatre heures.
8. Vérification des éventuels renouvellements.
9. Recalcul des capacités actives.
10. Retour au package gratuit si aucun renouvellement n'est effectué.

Le package gratuit autorise une boutique et deux produits.

La sélection des éléments conservés suit la chronologie de création :

- Première boutique créée.
- Deux premiers produits créés.

Les autres boutiques et produits sont conservés dans les données mais ne sont plus publiés.

## 4.5. Réactivation

Après une nouvelle souscription :

- Les capacités correspondantes sont réactivées.
- Les anciennes boutiques peuvent être remises en ligne.
- Les produits précédemment masqués peuvent être réactivés.
- Les nouvelles capacités deviennent disponibles.

Aucune donnée commerciale ne doit être supprimée lors d'une simple expiration.

# 5. Gestion de la facturation

## 5.1. Séparation des facturations

Y-Shops doit distinguer trois grandes catégories :

**A. Abonnements fixes**

- Gestion locale : 10 000 FCFA/mois.
- Packages de boutiques en ligne.

**B. Services variables**

- Génération IA.
- Validation IA.
- Autres services facturables.

**C. Rémunérations**

- Contributions GPU.
- Paiements dus aux contributeurs.
- Compensations éventuelles sur les packages.

## 5.2. Gestion locale

La gestion locale est facturée selon un abonnement mensuel de 10 000 FCFA.

Son renouvellement est indépendant des packages en ligne.

Le commerçant peut donc :

- Souscrire uniquement à la gestion locale.
- Souscrire uniquement à un package en ligne.
- Souscrire aux deux.

## 5.3. Facturation IA

Les tarifs retenus sont :

| Service | Prix |
|---|---:|
| Génération | 0,20 FCFA/mot |
| Validation | 50 FCFA/opération |

Le Workshop Cloud comptabilise les consommations.

Pour chaque génération :

1. Une requête est identifiée.
2. Un GPU est sélectionné.
3. Le modèle exécute la requête.
4. Le texte généré est récupéré.
5. Le nombre de mots est calculé.
6. Le montant est déterminé.
7. La consommation est enregistrée.
8. Le compte du commerçant est mis à jour.

Pour une validation :

1. Une demande de validation est enregistrée.
2. Le service de validation est exécuté.
3. Le résultat est retourné.
4. Une consommation de 50 FCFA est comptabilisée.

Les tentatives techniques échouées ne doivent pas entraîner une facturation injustifiée.

Les opérations de facturation doivent être identifiées de manière unique afin d'éviter les doubles débits.

## 5.4. Relevé mensuel IA

À la fin de chaque période :

- Les générations sont cumulées.
- Les validations sont cumulées.
- Les coûts sont calculés.
- Un relevé est produit.
- Le commerçant reçoit une notification.
- Une facture récapitulative est disponible.

Les consommations IA sont postpayées.

Elles ne doivent pas être confondues avec le paiement anticipé des packages.

# 6. Gestion des paiements

## 6.1. Prestataire

PayDunya est le prestataire prévu pour la gestion des paiements.

Les moyens disponibles pourront notamment inclure :

- Wave.
- Orange Money.
- Autres moyens proposés par PayDunya.

Les paiements peuvent concerner :

- Les packages.
- La gestion locale.
- Les services facturables.
- Les autres prestations commercialisées par Y-Shops.

Les retraits GPU devront également être pris en charge selon les moyens de paiement et les API disponibles.

## 6.2. Cycle d'un paiement entrant

1. Création d'une demande de paiement.
2. Attribution d'une référence unique.
3. Transmission au prestataire.
4. Présentation des moyens de paiement disponibles.
5. Validation par le client.
6. Réception de la confirmation du prestataire.
7. Vérification de la référence et du montant.
8. Enregistrement du paiement.
9. Activation du service correspondant.
10. Émission du justificatif.

Les notifications du prestataire doivent être vérifiées.

Une même confirmation reçue plusieurs fois ne doit produire qu'une seule opération comptable.

## 6.3. Paiements échoués

Lorsqu'un paiement échoue :

- Le service demandé n'est pas activé.
- Le statut de la demande est mis à jour.
- L'utilisateur est informé.
- Il peut recommencer le paiement.

Une demande de paiement abandonnée ne doit pas être considérée comme une recette.

## 6.4. Historique financier

Chaque paiement doit disposer d'un historique :

- Référence.
- Montant.
- Utilisateur.
- Date.
- Motif.
- Prestataire.
- Statut.
- Justificatif.

Les remboursements éventuels doivent être enregistrés comme de nouvelles opérations liées au paiement d'origine.

# 7. Organisation opérationnelle du Workshop Cloud

## 7.1. Objectif

Le Workshop Cloud est le centre de traitement des tâches nécessitant des ressources GPU.

Il reçoit les demandes provenant des applications et des services Y-Shops.

Il est responsable de :

- L'identification de la demande.
- La sélection du modèle.
- L'attribution d'un GPU.
- La gestion des files d'attente.
- L'exécution.
- Le suivi de consommation.
- La facturation IA.
- La traçabilité des résultats.

## 7.2. Cycle de traitement d'une requête

1. Réception de la demande.
2. Identification du commerçant.
3. Identification du service demandé.
4. Vérification des autorisations.
5. Création d'un identifiant de requête.
6. Sélection du modèle adapté.
7. Sélection d'un GPU disponible.
8. Attribution de la tâche.
9. Exécution.
10. Récupération du résultat.
11. Calcul de la consommation.
12. Enregistrement financier.
13. Retour du résultat au demandeur.

## 7.3. Sélection des GPU

Le Workshop doit tenir compte de :

- La disponibilité des GPU.
- La mémoire vidéo.
- La charge actuelle.
- Les modèles déjà chargés.
- Le temps d'attente.
- La capacité de traitement.
- La fiabilité du nœud.
- Le type de tâche.

Une tâche ne doit pas être envoyée à un GPU qui ne dispose pas des ressources nécessaires.

## 7.4. Files d'attente

Les demandes doivent être organisées selon leur nature.

Exemples :

- Conversations.
- Génération de descriptions.
- Validation de produits.
- Validation de comptes.
- Analyse d'images.
- Traitements périodiques.

Le système doit permettre de prioriser les opérations selon leur importance et leurs contraintes de temps.

## 7.5. Gestion des échecs

En cas d'indisponibilité d'un GPU :

1. Le Workshop détecte l'échec.
2. Il enregistre l'incident.
3. Il tente une nouvelle attribution si possible.
4. Il évite de facturer plusieurs fois la même opération.
5. Il conserve l'historique de traitement.

## 7.6. Validation des publications

Les demandes de validation peuvent concerner :

- Les informations d'un produit.
- Les images.
- La cohérence entre image et description.
- Les informations d'un compte.
- Les publications commerciales.

Une validation refusée doit fournir une raison compréhensible lorsque cela est possible.

Le commerçant doit pouvoir corriger et soumettre à nouveau les informations.

# 8. Contribution GPU

## 8.1. Catégories de contributeurs

Deux catégories sont prévues :

1. Commerçants Y-Shops contribuant aux ressources GPU.
2. Propriétaires de GPU indépendants.

Les contributeurs indépendants n'ont pas besoin de posséder une boutique.

## 8.2. Enregistrement des contributions

Chaque contribution doit produire un enregistrement comprenant :

- Le contributeur.
- Le GPU concerné.
- La période.
- Les ressources mises à disposition.
- Les tâches exécutées.
- Les résultats.
- Les temps de disponibilité.
- Les incidents.
- La rémunération calculée.

La rémunération doit dépendre des contributions réellement reconnues et non simplement de la déclaration de ressources disponibles.

## 8.3. Rapport mensuel

Tous les trente jours, le système produit un rapport de contribution.

Ce rapport présente :

- Le nombre de tâches réalisées.
- Les ressources utilisées.
- Les périodes de disponibilité.
- Les rémunérations.
- Les éventuelles déductions.
- Le montant disponible.

## 8.4. Rémunération des commerçants contributeurs

Les gains sont enregistrés dans un compte de rémunération GPU distinct de la comptabilité commerciale de la boutique.

Lorsqu'un commerçant achète un package :

1. Le système récupère le montant disponible.
2. Il calcule le prix du package.
3. Il applique la compensation.
4. Il calcule le reste à payer.
5. Il déclenche le paiement complémentaire.
6. Il confirme la souscription.

Exemple :

Package : 10 000 FCFA.

Rémunération GPU : 6 000 FCFA.

Reste à payer : 4 000 FCFA.

## 8.5. Retraits des indépendants

Le contributeur indépendant reçoit une notification après chaque période de trente jours.

Il peut demander le retrait de sa rémunération.

Le processus comprend :

1. Consultation du montant disponible.
2. Demande de retrait.
3. Confirmation du numéro de téléphone.
4. Choix du moyen de paiement.
5. Vérification de la demande.
6. Exécution du transfert.
7. Confirmation du paiement.
8. Génération du justificatif.
9. Envoi par email.

Le minimum de retrait correspond au minimum autorisé par le prestataire.

## 8.6. Suivi des retraits

Les demandes peuvent avoir les statuts suivants :

- En attente.
- En vérification.
- En cours de transfert.
- Payé.
- Échoué.
- Annulé.

Un retrait échoué ne doit pas diminuer définitivement la rémunération disponible.

# 9. Messagerie interne

## 9.1. Objectif

La messagerie constitue le canal de communication interne de Y-Shops.

Elle permet de communiquer sans devoir sortir de l'application.

## 9.2. Types de communications

Elle doit permettre :

- Les conversations entre commerçants.
- Les conversations entre boutiques.
- Les communications avec les fournisseurs.
- Les communications entre propriétaires et gérants.
- Les communications entre gérants et vendeurs.
- Les échanges concernant les demandes de partage.
- Les échanges commerciaux.

## 9.3. Notifications liées aux messages

Lorsqu'un message est reçu :

1. Il est enregistré.
2. Le destinataire est identifié.
3. Une notification interne est générée.
4. Une notification mobile peut être envoyée.
5. L'utilisateur peut consulter la conversation.

Les notifications doivent respecter les préférences de l'utilisateur.

# 10. Système central de notifications

## 10.1. Canaux

Y-Shops doit disposer de plusieurs canaux :

- Messagerie interne.
- Notifications push.
- Email.
- SMS.

## 10.2. Worker de notification

Le système doit pouvoir traiter les notifications indépendamment des opérations commerciales.

Chaque notification contient :

- Un identifiant.
- Un destinataire.
- Un type.
- Un message.
- Une date.
- Une priorité.
- Un canal.
- Un statut de livraison.

## 10.3. Événements déclencheurs

Les notifications sont déclenchées notamment lors de :

- Création d'une boutique.
- Réception d'une demande de partage.
- Acceptation d'un partage.
- Nouvelle commande.
- Modification importante.
- Expiration d'un package.
- Paiement confirmé.
- Paiement échoué.
- Anomalie comptable.
- Rémunération GPU disponible.
- Retrait effectué.
- Nouveau message.

## 10.4. Notifications d'expiration

Pendant les dernières vingt-quatre heures du cycle d'abonnement, le système doit particulièrement insister sur les notifications de renouvellement.

Le commerçant doit pouvoir accéder directement à son espace d'abonnement depuis la notification.

## 10.5. Historique

Toutes les notifications importantes doivent conserver leur historique.

Le système doit distinguer :

- Notification créée.
- Notification envoyée.
- Notification reçue lorsque le canal permet cette confirmation.
- Notification consultée.

L'échec d'un SMS ou d'un email ne doit pas supprimer la notification interne.

# 11. Services SMS et email

## 11.1. SMS

Un service dédié doit gérer l'envoi des SMS.

Il sera utilisé pour :

- Les alertes d'expiration.
- Les confirmations sensibles.
- Les notifications financières importantes.
- Les vérifications de téléphone.
- Les alertes de sécurité.

Le prestataire pourra être Orange ou un autre opérateur disposant d'une API adaptée.

## 11.2. Email

Le service email doit gérer :

- Les factures.
- Les rapports mensuels.
- Les confirmations de paiement.
- Les rapports de rémunération GPU.
- Les anomalies comptables.
- Les notifications importantes.
- Les communications administratives.

Les emails importants doivent pouvoir être retrouvés dans l'historique du compte.

# 12. Gestion opérationnelle de la comptabilité

## 12.1. Principe

Chaque boutique possède son propre journal comptable.

Toutes les opérations financières doivent être enregistrées au moment où elles sont effectuées.

Le système doit utiliser une comptabilité en partie double.

## 12.2. Événements comptables

Les événements comprennent :

- Vente.
- Achat.
- Dépense.
- Encaissement.
- Versement.
- Création de créance.
- Règlement de dette.
- Mouvement de stock.
- Correction.
- Annulation autorisée.

Chaque événement doit être identifiable et traçable.

## 12.3. Contrôle en temps réel

À chaque nouvelle opération :

1. Le système vérifie les autorisations.
2. Il vérifie la cohérence de l'opération.
3. Il enregistre les écritures.
4. Il actualise les soldes.
5. Il diffuse l'événement aux services concernés.

Une opération financière ne doit pas être considérée comme validée si ses écritures associées sont incomplètes.

## 12.4. Clôture journalière

Chaque jour à minuit :

1. Le système récupère l'état initial.
2. Il rassemble les événements de la journée.
3. Il recalcule les soldes.
4. Il vérifie les mouvements de stock.
5. Il contrôle les écritures.
6. Il produit un rapport.
7. Il calcule une empreinte cryptographique.
8. Il signe la clôture.
9. Il conserve le résultat.

## 12.5. Gestion des incohérences

Lorsqu'un écart est détecté :

- Un incident est créé.
- Les opérations concernées sont identifiées.
- Un rapport est généré.
- Le gérant est notifié.
- Le propriétaire est notifié.
- Une justification est demandée.

La correction doit être effectuée par une nouvelle écriture autorisée.

L'historique initial reste conservé.

## 12.6. Contrôle hebdomadaire et mensuel

Les clôtures journalières sont consolidées.

Le système produit :

- Des rapports hebdomadaires.
- Des rapports mensuels.
- Des états comparatifs.
- Des rapports d'anomalies.
- Des états de rapprochement.

## 12.7. Versements du propriétaire

Le propriétaire déclare les versements qu'il reçoit.

Le système vérifie que ces mouvements correspondent aux opérations commerciales enregistrées.

Un versement n'est pas une nouvelle vente.

Il représente un mouvement entre comptes.

---

# 13. Gestion des stocks et synchronisation

## 13.1. Enregistrement des mouvements

Chaque entrée ou sortie de stock doit produire un événement.

Exemples :

- Réception fournisseur.
- Vente.
- Retour client.
- Transfert.
- Perte.
- Correction d'inventaire.

## 13.2. Modification concurrente

Les modifications principales des produits sont réservées au propriétaire et au gérant.

Un produit en cours de modification doit être verrouillé.

Si une autre application tente de modifier le même produit :

- Le système vérifie son état.
- Il détecte le verrou.
- Il refuse ou reporte la seconde modification.
- Il informe l'utilisateur.

## 13.3. Synchronisation

Les opérations doivent être synchronisées entre les applications autorisées.

Le système doit :

- Identifier les opérations.
- Conserver leur ordre logique.
- Éviter les doublons.
- Gérer les conflits.
- Conserver les modifications validées.
- Produire des alertes en cas d'échec.

Les opérations comptables sensibles doivent faire l'objet d'une validation centrale avant d'être considérées comme définitivement enregistrées.

# 14. Partage de produits entre boutiques

## 14.1. Processus

Lorsqu'une boutique souhaite partager des produits :

1. Elle sélectionne les produits.
2. Elle désigne la boutique destinataire.
3. Elle transmet la demande.
4. Le destinataire reçoit une notification.
5. Il accepte ou refuse.
6. Le système vérifie les capacités disponibles.
7. Les produits admissibles sont intégrés.
8. Le partage est enregistré.

## 14.2. Contrôle des capacités

Le système doit vérifier les quotas avant chaque intégration.

Si une boutique possède vingt-cinq capacités libres et reçoit une demande portant sur quarante produits, seuls les vingt-cinq premiers produits admissibles peuvent être intégrés selon l'ordre de sélection et les règles acceptées.

Les autres restent non intégrés.

Une notification informe les deux parties.

# 15. Gestion des événements de popularité

Les événements suivants doivent être enregistrés :

- Vue d'une boutique.
- Vue d'un produit.
- Like.
- Vote.
- Abonnement.
- Interaction commerciale.

Ces événements alimentent les statistiques.

Le traitement peut être effectué de manière asynchrone.

Les rapports permettent d'identifier :

- Les boutiques populaires.
- Les produits les plus consultés.
- Les boutiques les plus suivies.
- Les tendances.
- Les évolutions périodiques.

Les événements doivent être protégés contre les duplications et les manipulations évidentes.

# 16. Gestion de la publicité

Le système publicitaire doit permettre :

- La création de campagnes.
- Le choix des boutiques ou produits.
- La définition des périodes.
- La gestion des budgets.
- Le suivi des impressions.
- Le suivi des interactions.
- La production de rapports.

Les modalités commerciales et les tarifs seront définis séparément.

# 17. Archivage et restauration

## 17.1. Fermeture définitive

Lorsqu'une boutique est définitivement fermée :

1. Le propriétaire confirme la fermeture.
2. Le système vérifie les opérations en cours.
3. Les données sont figées.
4. Les documents sont regroupés.
5. Les données sont compressées.
6. Une archive est créée.
7. L'intégrité de l'archive est vérifiée.
8. L'archive est conservée.
9. Les références de restauration sont enregistrées.

Une boutique présentant des paiements, litiges ou opérations comptables non résolus ne doit pas être archivée définitivement sans traitement préalable.

## 17.2. Réouverture

Lorsqu'une boutique est réouverte :

1. Le propriétaire demande sa restauration.
2. Le système retrouve l'archive.
3. L'intégrité est vérifiée.
4. Les données sont extraites.
5. Les informations sont restaurées.
6. Les documents sont réassociés.
7. Les utilisateurs autorisés sont rétablis selon les permissions actuelles.
8. La boutique retrouve son état commercial antérieur.

Les capacités de publication restent soumises au package actif.

# 18. Rapports et tableaux de bord

Chaque profil dispose d'un tableau de bord adapté.

## 18.1. Propriétaire

Le propriétaire peut consulter :

- Les ventes de toutes ses boutiques.
- Les dépenses.
- Les recettes.
- Les stocks.
- Les résultats.
- Les anomalies.
- Les abonnements.
- Les consommations IA.
- Les rémunérations GPU.
- Les utilisateurs.
- Les performances commerciales.

## 18.2. Gérant

Le gérant dispose d'un tableau de bord limité à sa boutique.

Il peut consulter les informations commerciales, comptables et opérationnelles nécessaires à sa responsabilité.

## 18.3. Vendeur

Le vendeur consulte principalement :

- Ses ventes quotidiennes.
- Ses opérations.
- Les informations nécessaires à son activité.

L'accès aux anciens historiques nécessite une autorisation du gérant.

## 18.4. Contributeur GPU

Le contributeur consulte :

- Ses ressources.
- Ses contributions.
- Ses tâches.
- Ses rémunérations.
- Ses retraits.
- Ses rapports périodiques.

# 19. Surveillance opérationnelle

Les services doivent être surveillés indépendamment.

Les événements à surveiller comprennent :

- Indisponibilité du Workshop.
- GPU indisponible.
- Échec d'une tâche.
- Retard de file d'attente.
- Paiement non confirmé.
- Notification non envoyée.
- SMS échoué.
- Email échoué.
- Échec de synchronisation.
- Échec de clôture comptable.
- Échec d'archivage.
- Anomalie de données.

Chaque incident doit avoir :

- Un identifiant.
- Une date.
- Un service concerné.
- Une gravité.
- Un état.
- Une description.
- Une action corrective éventuelle.

# 20. Règles de reprise après incident

Les opérations doivent être conçues pour pouvoir reprendre après une interruption.

En cas de panne :

- Les événements déjà validés doivent être conservés.
- Les tâches non terminées doivent être identifiées.
- Les paiements doivent être rapprochés.
- Les notifications en attente doivent être reprises.
- Les consommations IA ne doivent pas être facturées en double.
- Les clôtures doivent pouvoir être vérifiées.
- Les archives doivent rester accessibles.

Une reprise ne doit jamais entraîner la duplication d'une opération commerciale ou financière.

# 21. Ordre opérationnel de traitement des événements

Les événements suivent généralement le cycle suivant :

1. Réception.
2. Identification.
3. Validation.
4. Autorisation.
5. Enregistrement.
6. Publication de l'événement.
7. Traitement par les workers concernés.
8. Mise à jour des états dérivés.
9. Notification.
10. Archivage ou conservation selon la nature de l'opération.

Pour les opérations financières, l'enregistrement comptable constitue une étape obligatoire et doit être effectué de manière atomique.

# 22. Principes de fiabilité

Y-Shops doit respecter les règles opérationnelles suivantes :

- Aucune opération financière ne doit être perdue silencieusement.
- Aucun paiement ne doit être enregistré deux fois.
- Aucune consommation IA ne doit être facturée deux fois.
- Aucune modification comptable ne doit effacer son historique.
- Aucun partage de produit ne doit contourner les quotas.
- Aucun utilisateur ne doit dépasser ses permissions.
- Aucun package expiré ne doit conserver artificiellement ses capacités.
- Aucune archive ne doit être considérée comme valide sans vérification.
- Aucun retrait GPU ne doit être marqué comme payé sans confirmation.
- Toute opération importante doit pouvoir être retracée.

# 23. Éléments opérationnels à finaliser

Les processus principaux sont définis. Certains paramètres doivent être déterminés avant leur mise en production :

1. Les règles précises de rémunération GPU.
2. La ventilation financière des consommations IA.
3. Les fournisseurs SMS et email.
4. Les délais et politiques de nouvelle tentative des paiements.
5. Les règles de traitement des litiges.
6. Les modalités de rapprochement bancaire et mobile money.
7. Les règles de conservation des journaux et archives.
8. Les politiques de sauvegarde et de reprise.
9. Les seuils d'alerte du Workshop Cloud.
10. Les modalités de contrôle et de modération des contributions GPU.

---

# 24. Conclusion

L'organisation opérationnelle de Y-Shops repose sur des services spécialisés qui travaillent ensemble à travers des événements identifiables et traçables.

Le système doit assurer une continuité entre :

- Les applications locales.
- Les boutiques en ligne.
- La gestion commerciale.
- Les paiements.
- Les abonnements.
- Les services IA.
- Le Workshop Cloud.
- Les contributeurs GPU.
- La comptabilité.
- Les notifications.
- Les archives.

Chaque opération doit suivre un cycle maîtrisé, depuis sa création jusqu'à sa validation, son enregistrement, sa communication et sa conservation.

**Ce README constitue la référence opérationnelle initiale de Y-Shops.** Il servira de base pour définir les workers, les services spécialisés, les files de traitement et les processus d'exploitation dans le document technique et infrastructurel.
