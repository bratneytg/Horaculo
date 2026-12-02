#!/usr/bin/env bash
# Prepara Horaculo en un servidor Ubuntu: secretos, .env y permisos.
# No toca nada que ya exista (puedes ejecutarlo varias veces).
set -euo pipefail
cd "$(dirname "$0")/.."

APP_UID=10001
say() { printf '\033[1;33m▸\033[0m %s\n' "$*"; }
warn() { printf '\033[1;31m!\033[0m %s\n' "$*"; }

command -v docker >/dev/null || { warn "Falta Docker. Instálalo: https://docs.docker.com/engine/install/ubuntu/"; exit 1; }
docker compose version >/dev/null 2>&1 || { warn "Falta el plugin 'docker compose'."; exit 1; }
command -v openssl >/dev/null || { warn "Falta openssl (sudo apt install openssl)."; exit 1; }

mkdir -p data backups
# Si ya se ejecutó antes, secrets/ pertenece al usuario del contenedor: lo recuperamos para trabajar
# y al final se lo devolvemos.
if [[ -d secrets && ! ( -r secrets && -w secrets && -x secrets ) ]]; then
  sudo chown -R "$(id -u):$(id -g)" secrets
fi
mkdir -p secrets
chmod 700 secrets

if [[ -s secrets/master.key ]]; then
  say "La clave maestra ya existe (no la toco)."
else
  openssl rand -base64 32 | tr -d '\n' > secrets/master.key
  say "Clave maestra creada en secrets/master.key"
  warn "Guarda una copia de esa clave fuera del servidor (gestor de contraseñas). Sin ella tus datos son irrecuperables."
fi

if [[ -s secrets/setup_token ]]; then
  say "El token de instalación ya existe."
else
  openssl rand -base64 24 | tr -d '/+=\n' > secrets/setup_token
  say "Token de instalación creado."
fi

if [[ -e secrets/anthropic_api_key ]]; then
  say "La API key de Anthropic ya está configurada (secrets/anthropic_api_key)."
else
  read -r -s -p "Pega tu API key de Anthropic (Enter para dejarla vacía y usar el modo demo): " KEY; echo
  printf '%s' "$KEY" > secrets/anthropic_api_key
  if [[ -z "$KEY" ]]; then
    warn "Sin API key: la IA estará apagada. Para probar la interfaz pon HORACULO_AI_MOCK=true en .env"
  fi
fi

[[ -f .env ]] || { cp .env.example .env; say ".env creado a partir de .env.example"; }
set -a; source .env; set +a

# Permisos ANTES de cambiar el dueño (después tu usuario ya no puede listar secrets/)
chmod 600 secrets/master.key secrets/setup_token secrets/anthropic_api_key
# El contenedor corre como el usuario $APP_UID sin privilegios
sudo chown -R "$APP_UID:$APP_UID" data secrets
sudo chmod 700 data secrets

cat <<MSG

Listo. Siguientes pasos:
  1) docker compose up -d --build   (o directamente el paso 2, que también arranca la app)
  2) Dale su dirección HTTPS (nodo propio de Tailscale; no toca EConsultor):
       bash scripts/servidor.sh publicar
     y que se actualice solo cada 10 minutos:
       bash scripts/servidor.sh actualizaciones
  3) Abre la URL que te dé Tailscale y completa la instalación con este token:
       $(sudo cat secrets/setup_token)
  4) Programa copias:  crontab -e  y añade
       30 4 * * * $(pwd)/scripts/backup.sh >> $(pwd)/backups/backup.log 2>&1
MSG
