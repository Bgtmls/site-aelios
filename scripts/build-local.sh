#!/usr/bin/env bash
# Construction locale, identique à la GitHub Action (pour les sessions de développement).
# Usage : scripts/build-local.sh <dossier Quartz v5 avec npm ci fait> <racine du coffre> [dossier de sortie]
set -euo pipefail
QUARTZ_DIR="$(cd "$1" && pwd)"
SOURCE="$2"
SITE="$(cd "$(dirname "$0")/.." && pwd)"
# Hors du dépôt : Quartz ignore les fichiers listés dans .gitignore
WORK="${BUILD_DIR:-${TMPDIR:-/tmp}/site-aelios-build}"
OUT="${3:-$WORK/public}"
mkdir -p "$WORK"
python3 "$SITE/scripts/prepare.py" "$SOURCE" "$WORK/content" "$WORK/manifest.json"
cp -R "$SITE/quartz/static/." "$QUARTZ_DIR/quartz/static/"
cp "$SITE/quartz/styles/custom.scss" "$QUARTZ_DIR/quartz/styles/custom.scss"
cd "$QUARTZ_DIR"
npx quartz plugin install --config "$SITE/quartz.config.yaml"
rm -rf "$OUT"
npx quartz build --config "$SITE/quartz.config.yaml" --directory "$WORK/content" --output "$OUT"
python3 "$SITE/scripts/mask_titles.py" "$OUT"
for f in "$OUT"/static/scripts/*.js; do node --check "$f"; done
python3 "$SITE/scripts/verify.py" "$OUT" "$WORK/manifest.json"
