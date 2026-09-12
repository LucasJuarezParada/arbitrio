#!/usr/bin/env bash
# Genera el reglamento de ejemplo y lo ingesta en la API local.
# Uso: ./scripts/seed.sh [http://127.0.0.1:8000]
set -euo pipefail

API="${1:-http://127.0.0.1:8000}"
PDF="data/puerto-lunar.pdf"

python scripts/make_sample_rulebook.py "$PDF"

curl -sS -X POST "$API/api/games/documents" \
  -F "file=@$PDF;type=application/pdf" \
  -F "title=Puerto Lunar" \
  -F "publisher=Ediciones Órbita"
echo
