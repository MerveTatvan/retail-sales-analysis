#!/usr/bin/env bash
# Beş notebook'u sırayla çalıştırır ve images/ klasöründeki grafikleri yeniler.
set -euo pipefail
cd "$(dirname "$0")/../notebooks"
source ../.venv/bin/activate
for nb in 0*.ipynb; do
  echo "→ $nb"
  jupyter nbconvert --to notebook --execute --inplace "$nb"
done
