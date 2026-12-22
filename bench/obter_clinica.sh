#!/usr/bin/env bash
# Põe em .clinica/ o código da clínica, sempre no mesmo commit: é ele que é medido.
set -euo pipefail
cd "$(dirname "$0")/.."
COMMIT=5582ae4cdc685e51efc3c47ef4b60f1354388492
[ -d .clinica ] || git clone --quiet https://github.com/alexandrenuno383-afk/clinica.git .clinica
git -C .clinica fetch --quiet origin
git -C .clinica checkout --quiet --detach "$COMMIT"
echo "Código da clínica: $(git -C .clinica log -1 --format='%h %s')"
