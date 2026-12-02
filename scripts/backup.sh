#!/usr/bin/env bash
# Copia de seguridad consistente de Horaculo (base de datos + audios).
# Todo va cifrado; la clave maestra NO se incluye: guárdala aparte.
set -euo pipefail
cd "$(dirname "$0")/.."
KEEP=${KEEP:-14}
STAMP=$(date +%Y%m%d-%H%M%S)
mkdir -p backups

# Copia en caliente con la API de backup de SQLite, dentro del contenedor
docker exec horaculo python -c "
import sqlite3
src = sqlite3.connect('/data/horaculo.db'); dst = sqlite3.connect('/data/.backup.db')
src.backup(dst); dst.close(); src.close()
"
sudo tar -C data -czf "backups/horaculo-$STAMP.tar.gz" .backup.db $( sudo test -d data/audio && echo audio )
sudo rm -f data/.backup.db
sudo chmod 600 "backups/horaculo-$STAMP.tar.gz"
echo "$(date -Is) copia creada: backups/horaculo-$STAMP.tar.gz"

# Rotación: conserva las $KEEP más recientes
ls -1t backups/horaculo-*.tar.gz | tail -n +$((KEEP + 1)) | xargs -r sudo rm -f
