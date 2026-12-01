#!/usr/bin/env bash
# Baixa a versão mais recente do GitHub e reinicia, com backup antes.
set -euo pipefail
cd "$(dirname "$0")/.."
sudo docker exec recomendador-cursos-ifs python -m scripts.backup
git pull --ff-only
exec bash deploy/instalar.sh
