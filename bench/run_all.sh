#!/usr/bin/env bash
# 120 corridas: 20 repetições x (0, 80, 99 %) x (A, B), ordem embaralhada em cada repetição.
# O número de repetições fixa-se ANTES de medir: parar quando o resultado agrada enviesa-o.
# Pode interromper-se (Ctrl+C) e voltar a correr: salta as corridas já registadas.
set -euo pipefail
cd "$(dirname "$0")/.."
REPS="${REPS:-20}"
export RESULTS_DIR="${RESULTS_DIR:-results-clinica}"
for rep in $(seq 1 "$REPS"); do
  printf '%s\n' "A 0" "B 0" "A 80" "B 80" "A 99" "B 99" | shuf | while read -r v h; do
    grep -qs "^${v}_h${h}_r${rep}," "$RESULTS_DIR/results.csv" && continue
    bench/run_one.sh "$v" "$h" "$rep" < /dev/null
    sleep 5
  done
done
echo "Concluído. Resultados em $RESULTS_DIR/results.csv"
