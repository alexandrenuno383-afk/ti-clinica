#!/usr/bin/env bash
# Prepara um conjunto determinístico e limpo antes das corridas.
set -euo pipefail
cd "$(dirname "$0")/.."
source bench/config.sh

until curl -fsS "$URL/api/health/" >/dev/null 2>&1; do sleep 1; done
docker compose exec -T web python manage.py semear --clientes 10000
docker compose exec -T db psql -q -U clinic -d clinic -c "CREATE EXTENSION IF NOT EXISTS pg_stat_statements"
docker compose exec -T redis redis-cli -n 1 FLUSHDB >/dev/null
TOKEN=$(docker compose exec -T -e LOG_LEVEL=ERROR web python manage.py aquecer --clientes 1)

# As duas variantes têm de responder exatamente o mesmo, com a cache fria e quente
for dono in 1 5000 5000 10000; do
  a=$(curl -fsS -H "Authorization: Bearer $TOKEN" "$URL/api/v1/animais/?dono=$dono")
  b=$(curl -fsS -H "Authorization: Bearer $TOKEN" "$URL/api/v1/animais-cached/?dono=$dono")
  [ "$a" = "$b" ] || { echo "A e B diferem no cliente $dono" >&2; exit 1; }
done
echo "Base pronta; A e B dão a mesma resposta."
