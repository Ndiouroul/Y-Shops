# Y-Shops — implémentation

Application Flask 3 + SQLAlchemy 2 (PostgreSQL en production, SQLite en local), rendu serveur,
charte bleue (`#1d5bd6`) et couleurs personnalisables par boutique.

## Démarrer

```bash
cp .env.example .env        # remplir SECRET_KEY (32+ caractères) et POSTGRES_PASSWORD
docker compose up -d --build
# http://127.0.0.1:5006 — avec SEED_DEMO=true : compte demo / Demo2026!
```

Services : `postgres`, `backend` (gunicorn), `worker` (tâches planifiées).
Optionnels (`--profile full`) : `seaweedfs` (STORAGE_BACKEND=s3), `redpanda` (KAFKA_BROKERS).

Tests (dans l'image, sans Python local) :

```bash
docker build -f dockerfiles/Dockerfile.flask -t y-shops/backend:dev .
docker run --rm --user root -v "$PWD/layers/flask_app:/src:ro" -w /src -e PYTHONPATH=/src \
  y-shops/backend:dev sh -c "pip install -q pytest && python -m pytest -q -p no:cacheprovider"
```

## Organisation (`layers/flask_app`)

| Dossier | Rôle |
|---|---|
| `yshops/models.py` | Modèle de données complet |
| `yshops/services/` | Règles métier : packages, boutiques, produits, comptabilité, paiements, IA, partage, commandes, découverte, archives, messagerie, tâches |
| `yshops/web/` | Blueprints : public, auth, dashboard, shop_admin, admin, api (`/api/v1`) |
| `yshops/theme.py` | Moteur de thèmes des boutiques |
| `templates/`, `static/` | Interface (CSS maison, aucun script tiers) |
| `tests/` | 29 tests : règles métier, sécurité, parcours HTTP, rendu de toutes les pages |

## Couleurs des boutiques

Page *Apparence & couleurs* de chaque boutique : 8 palettes prêtes, couleur principale et
d'accent libres, fond clair / teinté / sombre, arrondis, aperçu en direct. Les couleurs sont
validées (hexadécimal strict) et le contraste du texte est ajusté automatiquement (WCAG AA).
Le thème est injecté en variables CSS `--shop-*` sur la page publique uniquement.

## Sécurité

- CSRF sur tous les formulaires ; API : jeton `X-CSRFToken` ou jeton de service (comparaison en temps constant).
- CSP stricte : `script-src 'self'`, aucun script inline ni tiers (le scanner QR utilise l'API native
  `BarcodeDetector`, avec repli sur l'appareil photo du téléphone ou la saisie du code).
- IP client = `remote_addr` ; en-têtes `X-Forwarded-*` acceptés seulement si `TRUSTED_PROXY_COUNT>0`.
- Connexion : seuls les échecs sont limités (10 par compte et par IP, 100 par IP), pour ne pas bloquer les IP partagées.
- Sessions invalidées au changement de mot de passe ; un paiement d'autrui répond 404 (pas d'énumération).
- Administrateur créé seulement pour l'email `DASH_EMAIL`, jamais par simple pseudo.
- En `APP_ENV=production`, démarrage refusé si : clé secrète faible, données de démo, paiement simulé, `DASH_PWD` < 12 caractères.
- Conteneurs : utilisateur non root, système de fichiers en lecture seule, `no-new-privileges`, aucune capacité,
  port publié sur `127.0.0.1` seulement, base de données non exposée.
- Initialisation sérialisée par verrou PostgreSQL (plusieurs workers).

## Production — à faire

1. Placer un reverse proxy HTTPS devant le backend, puis `TRUSTED_PROXY_COUNT=1`, `FORWARDED_ALLOW_IPS=<ip du proxy>`,
   `SESSION_COOKIE_SECURE=true`, `APP_ENV=production`.
2. `PAYMENT_PROVIDER=paydunya` + clés ; valider les appels checkout/confirm et l'IPN en sandbox.
3. Choisir le fournisseur SMS (les SMS sont aujourd'hui journalisés).
4. Brancher Workshop Cloud (`WORKSHOP_URL`, `WORKSHOP_TOKEN`, `YSHOPS_SERVICE_TOKEN`).
5. Limiteur de tentatives : mémoire par processus ; pour plusieurs serveurs, passer sur un stockage partagé.
