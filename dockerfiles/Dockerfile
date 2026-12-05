# syntax=docker/dockerfile:1
# =============================================================================
#  y-shops — Dockerfile de reconstruction
#
#  ⚠️  Généré à partir de l'arborescence ; le point d'entrée et les dépendances
#       restent à confirmer avec les vraies sources.
#
#  Build :
#      docker build -f dockerfiles/Dockerfile -t y-shops/app:dev .
# =============================================================================
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update \
 && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
        curl \
 && rm -rf /var/lib/apt/lists/*

# Les fichiers de requirements référencent base.txt en chemin relatif.
COPY requirements/ /tmp/requirements/
RUN pip install -r /tmp/requirements/prod.txt
