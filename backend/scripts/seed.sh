#!/usr/bin/env bash
# Genera el corpus sintético y lo ingesta en la API local.
# Uso: ./scripts/seed.sh [http://127.0.0.1:8000]
#
# Si ADMIN_TOKEN está puesto en el entorno, se manda en la cabecera: una
# instancia con escritura protegida rechaza la subida sin ella.
set -euo pipefail

API="${1:-http://127.0.0.1:8000}"
DATA="data"

python -m scripts.make_corpus "$DATA"

ingest() {
  local slug="$1" title="$2" publisher="$3"
  echo "Ingestando $title…"
  curl -sS -X POST "$API/api/games/documents" \
    ${ADMIN_TOKEN:+-H "X-Admin-Token: $ADMIN_TOKEN"} \
    -F "file=@$DATA/$slug.pdf;type=application/pdf" \
    -F "title=$title" \
    -F "publisher=$publisher"
  echo
}

ingest puerto-lunar       "Puerto Lunar"        "Ediciones Órbita"
ingest raiz-de-invierno   "Raíz de Invierno"    "Molino Verde"
ingest el-ultimo-tranvia  "El Último Tranvía"   "Cartonaje Municipal"
ingest cofradia-del-yunque "Cofradía del Yunque" "Ediciones Órbita"
