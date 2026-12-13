#!/usr/bin/env bash
# Mac kurulumu: sanal ortam oluşturur, paketleri yükler, veriyi hazırlar.
# Kullanım (proje klasöründe):  bash scripts/setup_mac.sh
set -euo pipefail
cd "$(dirname "$0")/.."

if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 bulunamadı. https://www.python.org/downloads/macos/ adresinden kurun ya da: brew install python"
  exit 1
fi

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt

for f in train.csv features.csv stores.csv; do
  if [ ! -f "data/raw/$f" ]; then
    echo "Eksik: data/raw/$f  → README'deki 'Get the data' adımına bakın."
    exit 1
  fi
done

python src/retail/data.py
echo
echo "Kurulum tamam. Dashboard için:  bash scripts/run_dashboard.sh"
