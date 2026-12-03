#!/usr/bin/env bash
# Utilidades para el servidor casero de Horaculo (Ubuntu + Docker + Tailscale).
# Se ejecuta DENTRO del servidor, en la carpeta del proyecto:
#
#   bash scripts/servidor.sh publicar          Da a Horaculo su propia dirección HTTPS en internet (Tailscale Funnel)
#   bash scripts/servidor.sh limpiar           Quita Horaculo de los puertos del Tailscale del servidor (8443…) y devuelve el panel de EConsultor
#   bash scripts/servidor.sh publico           Abre Horaculo a internet (tras publicar)
#   bash scripts/servidor.sh privado           Lo deja solo para tus dispositivos con Tailscale
#   bash scripts/servidor.sh direccion         Muestra la dirección de Horaculo
#   bash scripts/servidor.sh actualizar        Descarga cambios de GitHub y reconstruye si los hay
#   bash scripts/servidor.sh actualizaciones   Programa `actualizar` cada 10 minutos (cron); "off" para quitarlo
#   bash scripts/servidor.sh estado            Resumen corto, para pegarlo en el chat
#   bash scripts/servidor.sh ia [cambiar]      Prueba la clave de Claude (Anthropic) o pone otra, probándola antes
#   bash scripts/servidor.sh panel             Enciende el panel de control (puerto de la app + 1) y muestra dirección y contraseña
#   bash scripts/servidor.sh panel clave       Genera una contraseña nueva para el panel
#   bash scripts/servidor.sh panel wifi|local  Panel accesible también desde tu wifi (http://IP:8741) o solo por Tailscale
#   bash scripts/servidor.sh bd                Comprueba la base de datos (conexión, clave, integridad, descifrado)
#
# Horaculo usa su PROPIO nodo de Tailscale (contenedor "horaculo-tailscale", nombre horaculo.<red>.ts.net)
# con su propio puerto 443. No toca la configuración de Tailscale del servidor ni los puertos de Funnel
# de EConsultor (443), su panel (8443) o BareGlass (10000).
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$DIR"
LOG="${HOME}/horaculo-actualizar.log"
FALLIDA="${HOME}/.horaculo-actualizacion-fallida"   # versión que no arrancó: no se reintenta en bucle
TS_SOCK="--socket=/tmp/tailscaled.sock"

# ───────── ayudas de presentación ─────────
titulo() { printf '\n%s\n%s\n' "$1" "$(printf '─%.0s' $(seq 1 ${#1}))"; }
ok() { echo "[OK] $*"; }
aviso() { echo "[AVISO] $*"; }
alerta() { echo "[ALERTA] $*"; }

# `docker compose` con el nodo de Tailscale incluido si ya se publicó (existe .env.tailscale).
# Pasa la versión (se ve en el panel) y prepara lo que necesita el panel.
compose() {
  HORACULO_COMMIT="$(git rev-parse --short HEAD 2>/dev/null || true)"
  HORACULO_BUILT_AT="$(date -Is)"
  export HORACULO_COMMIT HORACULO_BUILT_AT
  preparar_panel
  if [ -f "${DIR}/.env.tailscale" ]; then docker compose --profile tailscale "$@"; else docker compose "$@"; fi
}

# ───────── panel de control ─────────
PANEL_ENV="${DIR}/.env.panel"

# Crea la contraseña del panel si no existe y fija su puerto (el de la app + 1).
preparar_panel() {
  mkdir -p "${DIR}/estado"
  # si Docker la creó antes como root, se recupera (sin pedir contraseña; si no se puede, se sigue)
  [ -w "${DIR}/estado" ] || sudo -n chown "$(id -u):$(id -g)" "${DIR}/estado" 2>/dev/null || true
  chmod 755 "${DIR}/estado" 2>/dev/null || true
  if ! grep -q '^HORACULO_PANEL_PASSWORD=.\{16,\}' "$PANEL_ENV" 2>/dev/null; then
    ( umask 077; printf 'HORACULO_PANEL_PASSWORD=%s\n' "$(openssl rand -base64 24 | tr -d '/+=\n')" > "$PANEL_ENV" )
  fi
  chmod 600 "$PANEL_ENV"
  touch .env
  local puerto; puerto="$(env_leer .env HORACULO_PORT)"
  if ! grep -q '^HORACULO_PANEL_PORT=' .env; then set_env HORACULO_PANEL_PORT "$(( ${puerto:-8740} + 1 ))"; fi
}

# Deja constancia de la última actualización para el panel.
anotar_actualizacion() {
  local resultado="$1" mensaje="${2:-}"
  [ -w "${DIR}/estado" ] || return 0
  python3 - "$resultado" "$mensaje" "$(git rev-parse --short HEAD 2>/dev/null)" > "${DIR}/estado/actualizacion.json.tmp" <<'PY'
import json, sys, datetime
print(json.dumps({"fecha": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                  "resultado": sys.argv[1], "mensaje": sys.argv[2] or None, "commit": sys.argv[3] or None}))
PY
  mv "${DIR}/estado/actualizacion.json.tmp" "${DIR}/estado/actualizacion.json" || true
}

# Cambia (o añade) una variable en .env
set_env() {
  local k="$1" v="$2"
  touch .env
  if grep -q "^${k}=" .env; then sed -i "s|^${k}=.*|${k}=${v}|" .env; else echo "${k}=${v}" >> .env; fi
}

ts() { docker exec horaculo-tailscale tailscale "$TS_SOCK" "$@"; }

fqdn() {
  ts status --json 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))' 2>/dev/null || true
}

# Espera a que el contenedor de la app diga que está sano (healthcheck del Dockerfile)
esperar_sana() {
  local i s
  for i in $(seq 1 40); do
    s="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' horaculo 2>/dev/null || echo ausente)"
    case "$s" in
      healthy) return 0 ;;
      unhealthy|exited|dead|ausente) [ "$i" -gt 3 ] && return 1 ;;
    esac
    sleep 5
  done
  return 1
}

env_leer() { grep "^$2=" "$1" 2>/dev/null | head -1 | cut -d= -f2- || true; }

# ───────── IA (clave de Anthropic) ─────────
# Prueba la clave con una petición mínima (16 tokens) al modelo indicado.
ia_probar() {
  local clave="$1" modelo="$2" cab cuerpo codigo msg
  case "$clave" in
    sk-ant-oat*) alerta "Esa clave es un token de suscripción (Claude Pro / Claude Code), no una clave de API. Crea una en https://console.anthropic.com → API keys."; return 1 ;;
  esac
  cab="$(mktemp)"; cuerpo="$(mktemp)"
  ( umask 077; printf 'x-api-key: %s\n' "$clave" > "$cab" )   # la clave no aparece en la lista de procesos
  codigo="$(curl -sS -m 40 -o "$cuerpo" -w '%{http_code}' https://api.anthropic.com/v1/messages \
    -H "@${cab}" -H 'anthropic-version: 2023-06-01' -H 'content-type: application/json' \
    -d "{\"model\":\"${modelo}\",\"max_tokens\":16,\"messages\":[{\"role\":\"user\",\"content\":\"Responde solo: ok\"}]}" 2>/dev/null || echo 000)"
  msg="$(sed -n 's/.*"message":"\([^"]*\)".*/\1/p' "$cuerpo" | head -1)"
  rm -f "$cab" "$cuerpo"
  case "$codigo" in
    200) ok "Anthropic responde con el modelo ${modelo}."; return 0 ;;
    401) alerta "La clave no es válida (401). Suele ser que no se copió entera. ${msg}" ;;
    403) alerta "La clave no tiene permiso para ${modelo} (403). ${msg}" ;;
    404) alerta "El modelo «${modelo}» no existe o no está disponible para esta clave. ${msg}" ;;
    400) alerta "Anthropic rechazó la petición (400): ${msg}"; echo "Si habla de saldo o crédito, añade crédito en https://console.anthropic.com (Plans & Billing)." ;;
    429) alerta "Demasiadas peticiones o límite de la cuenta (429). ${msg}" ;;
    000) alerta "Este servidor no consigue conectar con api.anthropic.com. Revisa su conexión a internet." ;;
    *) alerta "Anthropic respondió ${codigo}. ${msg}" ;;
  esac
  return 1
}

ia_probar_todos() {
  local clave="$1" fallo=0 m
  for m in "$(env_leer .env HORACULO_MODEL_DEEP)" "$(env_leer .env HORACULO_MODEL_FAST)"; do
    ia_probar "$clave" "$m" || fallo=1
  done
  return $fallo
}

ia() {
  [ -f .env ] || { alerta "Primero ejecuta ./scripts/install.sh"; exit 1; }
  titulo "IA (Claude)"
  [ -n "$(env_leer .env HORACULO_MODEL_DEEP)" ] || set_env HORACULO_MODEL_DEEP claude-opus-5-5
  [ -n "$(env_leer .env HORACULO_MODEL_FAST)" ] || set_env HORACULO_MODEL_FAST claude-sonnet-5-5
  local clave nueva=""
  clave="$(sudo cat secrets/anthropic_api_key 2>/dev/null | tr -d '[:space:]' || true)"

  if [ -n "$clave" ] && [ "${1:-}" != "cambiar" ]; then
    echo "Pruebo la clave guardada (${clave:0:14}…${clave: -4}):"
    if ia_probar_todos "$clave"; then ia_reiniciar; return; fi
    echo
    echo "Vamos a poner otra."
  fi

  # ¿La de EConsultor sirve? (misma cuenta de Anthropic, sin volver a pegarla)
  local env_ec clave_ec
  env_ec="$(find "$HOME" -maxdepth 4 -type f -name .env -ipath '*econsultor*' 2>/dev/null | head -1)"
  clave_ec="$( [ -n "$env_ec" ] && env_leer "$env_ec" ANTHROPIC_API_KEY | tr -d '[:space:]"' || true)"
  if [ -n "$clave_ec" ] && [ "$clave_ec" != "$clave" ]; then
    local r=""
    read -r -p "He encontrado la clave de Anthropic de EConsultor (${env_ec}). ¿Usar la misma? [S/n] " r
    case "${r:-s}" in [sS]*) nueva="$clave_ec" ;; esac
  fi

  if [ -z "$nueva" ]; then
    echo "Pega tu clave de API de Anthropic (empieza por sk-ant-api). Se crea en https://console.anthropic.com → API keys."
    echo "No se verá al escribirla. Se guarda solo en secrets/anthropic_api_key."
    read -r -s -p "Clave: " nueva; echo
    nueva="$(printf '%s' "$nueva" | tr -d '[:space:]')"
  fi
  [ -n "$nueva" ] || { alerta "No has escrito ninguna clave."; exit 1; }
  ia_probar_todos "$nueva" || { alerta "No he guardado la clave porque no funciona."; exit 1; }

  printf '%s' "$nueva" | sudo tee secrets/anthropic_api_key >/dev/null
  sudo chown 10001:10001 secrets/anthropic_api_key
  sudo chmod 600 secrets/anthropic_api_key
  ok "Clave guardada."
  ia_reiniciar
}

ia_reiniciar() {
  if [ "$(env_leer .env HORACULO_AI_MOCK)" = "true" ]; then
    set_env HORACULO_AI_MOCK false
    aviso "Estaba activado el modo demo; lo he apagado para usar la IA de verdad."
  fi
  echo "Reiniciando la app…"
  compose up -d --force-recreate horaculo >/dev/null
  esperar_sana || { alerta "La app no arranca. Mira: docker compose logs --tail 30 horaculo"; exit 1; }
  if docker compose exec -T horaculo python -c "from app.config import get_settings as g; import sys; sys.exit(0 if g().anthropic_api_key else 1)" 2>/dev/null; then
    ok "La app ya usa la clave. Puedes comprobarlo también en Ajustes → Probar conexión con Claude."
  else
    alerta "La app no ve la clave. Mira: docker compose logs --tail 30 horaculo"
  fi
}

# ───────── actualizar ─────────
actualizar() {
  # Evita que dos ejecuciones se pisen (por ejemplo, una a mano y otra de cron).
  exec 9>/tmp/horaculo-actualizar.lock
  flock -n 9 || exit 0
  # El registro no crece sin límite
  if [ -f "$LOG" ] && [ "$(stat -c%s "$LOG")" -gt 1048576 ]; then tail -n 2000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"; fi

  git fetch -q origin
  local rama actual remoto
  rama="$(git rev-parse --abbrev-ref HEAD)"
  actual="$(git rev-parse HEAD)"
  remoto="$(git rev-parse "origin/${rama}")"
  # Si el código ya está al día (p. ej. tras un `git pull` a mano) pero la app en marcha es de otra
  # versión, se reconstruye igualmente.
  local en_marcha
  en_marcha="$(docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' horaculo 2>/dev/null | sed -n 's/^HORACULO_COMMIT=//p')"
  if [ "$actual" = "$remoto" ] && [ "$en_marcha" != "$(git rev-parse --short HEAD)" ]; then
    echo "$(date -Is) La app en marcha (${en_marcha:-sin versión}) no es la del código ($(git rev-parse --short HEAD)): reconstruyendo"
    if compose up -d --build && esperar_sana; then
      [ -f .env.tailscale ] && compose up -d --force-recreate tailscale >/dev/null 2>&1 || true
      anotar_actualizacion ok "$(git log -1 --format='%s')"
      echo "$(date -Is) Listo: $(git log -1 --format='%h %s')"
    else
      anotar_actualizacion error "La versión $(git rev-parse --short HEAD) no arranca. Mira: docker compose logs horaculo"
      echo "$(date -Is) [ALERTA] La versión $(git rev-parse --short HEAD) no arranca. Mira: docker compose logs horaculo"
    fi
    return 0
  fi
  if [ "$actual" = "$remoto" ]; then
    # una vez por hora se anota que todo sigue al día (para el panel)
    if [ ! -f estado/actualizacion.json ] || [ -n "$(find estado/actualizacion.json -mmin +60 2>/dev/null)" ]; then
      grep -q '"error"' estado/actualizacion.json 2>/dev/null || anotar_actualizacion sin-cambios
    fi
    return 0
  fi
  if [ -f "$FALLIDA" ] && [ "$(cat "$FALLIDA")" = "$remoto" ]; then return 0; fi

  echo "$(date -Is) Hay cambios en origin/${rama}: $(git log -1 --format='%h %s' "$remoto")"
  local cambia_ts=""
  git diff --quiet "$actual" "$remoto" -- deploy/ || cambia_ts=1
  git pull -q --ff-only origin "$rama"
  if compose up -d --build && esperar_sana; then
    rm -f "$FALLIDA"
    # si cambió la configuración de Tailscale (p. ej. el puerto del panel), se recarga su contenedor
    if [ -n "$cambia_ts" ] && [ -f .env.tailscale ]; then compose up -d --force-recreate tailscale >/dev/null 2>&1 || true; fi
    docker image prune -f >/dev/null
    anotar_actualizacion ok "$(git log -1 --format='%s')"
    echo "$(date -Is) Listo: $(git log -1 --format='%h %s')"
  else
    # La versión nueva no arranca: se vuelve a la anterior y no se reintenta hasta que haya otra
    echo "$(date -Is) [ALERTA] La versión ${remoto:0:7} no arranca bien. Vuelvo a ${actual:0:7}."
    echo "$remoto" > "$FALLIDA"
    git reset -q --hard "$actual"
    anotar_actualizacion error "La versión ${remoto:0:7} no arrancaba; se volvió a la anterior. Detalles en ${LOG}"
    compose up -d --build || true
    esperar_sana && echo "$(date -Is) Versión anterior funcionando." || echo "$(date -Is) [ALERTA] Tampoco arranca la anterior: mira 'docker compose logs horaculo'"
  fi
}

actualizaciones() {
  if [ "${1:-}" = "off" ]; then
    ( crontab -l 2>/dev/null | grep -v 'horaculo.*servidor.sh actualizar' || true ) | crontab -
    echo "Actualizaciones automáticas desactivadas."
    return
  fi
  local tarea="*/10 * * * * ${DIR}/scripts/servidor.sh actualizar >> ${LOG} 2>&1"
  ( crontab -l 2>/dev/null | grep -v "${DIR}/scripts/servidor.sh actualizar" || true; echo "$tarea" ) | crontab -
  echo "Programado: cada 10 minutos se comprobará GitHub. Registro en ${LOG}"
  echo "Si una versión nueva no arranca, vuelve sola a la anterior y te deja un [ALERTA] en el registro."
}

# ───────── dirección propia con Tailscale ─────────
# Si en el Tailscale del SERVIDOR quedó algún puerto apuntando a Horaculo (p. ej. el 8443 que se usó al
# principio, que es el del panel de EConsultor), lo quita y deja el panel como estaba.
limpiar_tailscale_servidor() {
  command -v tailscale >/dev/null || return 0
  local puertos
  puertos="$(tailscale serve status --json 2>/dev/null | python3 -c '
import json, sys
try:
    cfg = json.load(sys.stdin)
except Exception:
    sys.exit(0)
for hostport, web in (cfg.get("Web") or {}).items():
    for h in (web.get("Handlers") or {}).values():
        if ":8740" in str(h.get("Proxy", "")):
            print(hostport.rsplit(":", 1)[1])
' | sort -u)"
  [ -n "$puertos" ] || return 0
  local p
  for p in $puertos; do
    aviso "El Tailscale del servidor tiene Horaculo en su puerto ${p}. Lo quito (Horaculo va a tener su propia dirección)."
    sudo tailscale funnel --https="$p" off >/dev/null 2>&1 || true
    sudo tailscale serve --https="$p" off >/dev/null 2>&1 || true
    if [ "$p" = 8443 ] && curl -fsS -m 5 http://127.0.0.1:8788/healthz >/dev/null 2>&1; then
      sudo tailscale serve --bg --https=8443 http://127.0.0.1:8788 >/dev/null
      ok "Panel de EConsultor restaurado en el 8443 (solo dentro de tu Tailscale, como estaba)."
    fi
  done
}

publicar() {
  [ -f .env ] || { alerta "Primero ejecuta ./scripts/install.sh"; exit 1; }
  titulo "Dirección propia para Horaculo"

  limpiar_tailscale_servidor
  # ¿El nodo ya está dado de alta? (contenedor respondiendo o sesión guardada en data/tailscale)
  local registrado=0
  if [ -n "$(fqdn)" ] || sudo test -s data/tailscale/tailscaled.state 2>/dev/null; then registrado=1; fi
  if [ "$registrado" = 0 ] && ! grep -q '^TS_AUTHKEY=tskey-' .env.tailscale 2>/dev/null; then
    cat <<'TXT'
Horaculo tendrá su propio "equipo" en tu red de Tailscale, con su propio nombre y su propio
puerto 443. Necesito una clave de un solo uso:

  1. Abre https://login.tailscale.com/admin/settings/keys
  2. "Generate auth key…": deja "Reusable" y "Ephemeral" DESACTIVADOS y pulsa Generate.
  3. Copia la clave (empieza por tskey-auth-).
TXT
    local key=""
    read -r -s -p "Pega la clave aquí: " key; echo
    case "$key" in tskey-*) ;; *) alerta "Eso no parece una clave de Tailscale."; exit 1 ;; esac
    ( umask 077; printf 'TS_AUTHKEY=%s\n' "$key" > .env.tailscale )
  fi
  touch .env.tailscale && chmod 600 .env.tailscale

  set_env HORACULO_TS_MODO "${1:-publico}"
  compose up -d --build
  echo "Esperando a que el nodo se conecte…"
  local d="" i
  for i in $(seq 1 30); do d="$(fqdn)"; [ -n "$d" ] && break; sleep 3; done
  if [ -z "$d" ]; then
    alerta "El nodo no se ha conectado. Mira: docker logs horaculo-tailscale"
    exit 1
  fi
  # La web compara el Origin: así acepta la dirección nueva aunque el proxy cambie la cabecera Host
  set_env HORACULO_ALLOWED_ORIGINS "https://${d}"
  compose up -d horaculo
  # La clave ya no hace falta (la sesión queda guardada en data/tailscale)
  ( umask 077; echo "TS_AUTHKEY=" > .env.tailscale )
  esperar_sana || aviso "La app tarda en arrancar; comprueba con: bash scripts/servidor.sh estado"

  ok "Horaculo está en:  https://${d}"
  if [ "${1:-publico}" = "publico" ]; then
    echo "   Abierto a internet: sirve en cualquier navegador y en la app Android, sin instalar nada en el móvil."
  else
    echo "   Solo para tus dispositivos con Tailscale."
  fi
  cat <<TXT

IMPORTANTE, una vez: en https://login.tailscale.com/admin/machines busca "${d%%.*}",
menú "…" → "Disable key expiry". Si no, Tailscale lo desconecta a los 180 días.
TXT
}

modo() {
  [ -f .env.tailscale ] || { alerta "Primero: bash scripts/servidor.sh publicar"; exit 1; }
  set_env HORACULO_TS_MODO "$1"
  compose up -d --force-recreate tailscale
  sleep 5
  if [ "$1" = "publico" ]; then ok "Horaculo abierto a internet: https://$(fqdn)"; else ok "Horaculo solo dentro de tu red de Tailscale: https://$(fqdn)"; fi
}

# Comprueba, paso a paso, todo el camino desde internet hasta la app y dice dónde se corta.
diagnostico_red() {
  local puerto; puerto="$(env_leer .env HORACULO_PORT)"; puerto="${puerto:-8740}"
  if curl -fsS -m 5 "http://127.0.0.1:${puerto}/api/health" >/dev/null 2>&1; then ok "La app responde en el servidor (127.0.0.1:${puerto})."
  else alerta "La app no responde en 127.0.0.1:${puerto}. Mira: docker compose logs --tail 30 horaculo"; return; fi

  if [ ! -f .env.tailscale ]; then aviso "Sin dirección propia todavía (bash scripts/servidor.sh publicar)."; return; fi
  if [ "$(docker inspect -f '{{.State.Running}}' horaculo-tailscale 2>/dev/null)" != true ]; then
    alerta "El contenedor de Tailscale no está encendido. Prueba: bash scripts/servidor.sh publicar"; return
  fi
  local d; d="$(fqdn)"
  if [ -z "$d" ]; then alerta "El nodo de Tailscale no está conectado. Mira: docker logs --tail 30 horaculo-tailscale"; return; fi
  ok "Nodo de Tailscale conectado: ${d}"

  if docker exec horaculo-tailscale wget -qO- -T 5 http://horaculo-app:8000/api/health >/dev/null 2>&1; then ok "Tailscale llega a la app."
  else alerta "El contenedor de Tailscale no llega a la app (http://horaculo-app:8000). Haz: git pull && bash scripts/servidor.sh publicar"; fi

  local funnel; funnel="$(ts funnel status 2>&1 || true)"
  if echo "$funnel" | grep -qi 'funnel on'; then ok "Funnel activo: abierto a internet."
  elif grep -q '^HORACULO_TS_MODO=privado' .env; then ok "Modo privado: solo tus dispositivos con Tailscale."
  else alerta "Funnel no está activo en el nodo. Salida: $(echo "$funnel" | head -3 | tr '\n' ' ')"; fi

  if curl -fsS -m 10 "https://dns.google/resolve?name=${d}&type=A" 2>/dev/null | grep -q '"Answer"'; then ok "La dirección ya existe en el DNS público."
  else aviso "La dirección aún no aparece en el DNS público. Tras publicar puede tardar hasta 10 minutos (a veces más)."; fi

  local codigo; codigo="$(curl -sS -m 15 -o /dev/null -w '%{http_code}' "https://${d}/api/health" 2>/dev/null || echo 000)"
  if [ "$codigo" = 200 ]; then ok "https://${d} responde (HTTPS correcto)."
  else aviso "https://${d} devuelve ${codigo} desde el propio servidor (000 = no conecta todavía)."; fi
}

direccion() {
  local d; d="$(fqdn)"
  if [ -n "$d" ]; then echo "https://${d}"; else aviso "Aún no tiene dirección propia: bash scripts/servidor.sh publicar"; fi
}

estado() {
  titulo "Horaculo"
  git fetch -q origin 2>/dev/null || true
  local rama; rama="$(git rev-parse --abbrev-ref HEAD)"
  echo "Versión: $(git log -1 --format='%h %s (%cr)')"
  if [ "$(git rev-parse HEAD)" != "$(git rev-parse "origin/${rama}" 2>/dev/null)" ]; then aviso "Hay una versión más nueva en GitHub."; fi
  if crontab -l 2>/dev/null | grep -q "${DIR}/scripts/servidor.sh actualizar"; then ok "Actualizaciones automáticas: activadas (cada 10 min)."
  else aviso "Actualizaciones automáticas: desactivadas (bash scripts/servidor.sh actualizaciones)."; fi
  [ -f "$FALLIDA" ] && alerta "La versión $(cut -c1-7 "$FALLIDA") no arrancó y se descartó. Mira ${LOG}"
  local s; s="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' horaculo 2>/dev/null || echo 'no existe')"
  if [ "$s" = healthy ]; then ok "App: funcionando."; else alerta "App: ${s}. Mira: docker compose logs --tail 30 horaculo"; fi
  if [ "$s" = healthy ]; then
    if docker compose exec -T horaculo python -m app.cli dbcheck >/tmp/horaculo-bd.txt 2>&1; then
      ok "Base de datos: $(grep -E '^Conexión' /tmp/horaculo-bd.txt | head -1); $(grep -E '^Contenido' /tmp/horaculo-bd.txt | head -1)"
    else
      alerta "Base de datos con problemas:"; grep -E 'PROBLEMA|No existe|Falta' /tmp/horaculo-bd.txt | sed 's/^/    /'
    fi
    rm -f /tmp/horaculo-bd.txt
    local pp; pp="$(env_leer .env HORACULO_PANEL_PORT)"
    if curl -fsS "http://127.0.0.1:${pp:-8741}/healthz" >/dev/null 2>&1; then ok "Panel: funcionando en el puerto ${pp:-8741}."
    else aviso "Panel: no responde en el puerto ${pp:-8741} (bash scripts/servidor.sh panel)."; fi
  fi
  diagnostico_red
  [ -f "$LOG" ] && echo "Última actualización: $(grep -E 'Listo|ALERTA' "$LOG" | tail -1)"
  echo
  compose ps --format 'table {{.Service}}\t{{.State}}\t{{.Status}}' 2>/dev/null || true
}

panel() {
  case "${1:-}" in
    clave) rm -f "$PANEL_ENV" ;;
    wifi) set_env HORACULO_PANEL_BIND 0.0.0.0 ;;
    local) set_env HORACULO_PANEL_BIND 127.0.0.1 ;;
  esac
  preparar_panel
  echo "Aplicando…"
  compose up -d --force-recreate horaculo >/dev/null
  esperar_sana || { alerta "La app no arranca. Mira: docker compose logs --tail 30 horaculo"; exit 1; }
  [ -f .env.tailscale ] && compose up -d --force-recreate tailscale >/dev/null 2>&1 || true
  local puerto bind d ip
  puerto="$(env_leer .env HORACULO_PANEL_PORT)"; bind="$(env_leer .env HORACULO_PANEL_BIND)"
  if curl -fsS "http://127.0.0.1:${puerto}/healthz" >/dev/null 2>&1; then ok "Panel funcionando en el puerto ${puerto}."
  else alerta "El panel no responde en 127.0.0.1:${puerto}. Mira: docker compose logs --tail 30 horaculo"; fi
  titulo "Panel de control de Horaculo"
  d="$(fqdn)"
  [ -n "$d" ] && echo "Desde cualquier dispositivo con Tailscale (tu PC):  https://${d}:8741"
  echo "Desde el propio servidor:                          http://127.0.0.1:${puerto}"
  if [ "$bind" = "0.0.0.0" ]; then
    ip="$(hostname -I 2>/dev/null | awk '{print $1}')"
    echo "Desde tu wifi de casa:                             http://${ip}:${puerto}"
    aviso "En la wifi va sin HTTPS. No abras ese puerto en el router. Para quitarlo: bash scripts/servidor.sh panel local"
  fi
  echo "El panel NO está en internet: con el móvil fuera de casa no se puede abrir (a propósito)."
  echo
  echo "Contraseña del panel (guárdala en tu gestor de contraseñas):"
  echo "    $(env_leer "$PANEL_ENV" HORACULO_PANEL_PASSWORD)"
  echo "Para cambiarla: bash scripts/servidor.sh panel clave"
}

bd() {
  docker compose exec -T horaculo python -m app.cli dbcheck
}

case "${1:-}" in
  actualizar) actualizar ;;
  actualizaciones) actualizaciones "${2:-}" ;;
  publicar) publicar publico ;;
  limpiar) limpiar_tailscale_servidor; ok "Tailscale del servidor revisado." ;;
  publico) modo publico ;;
  privado) modo privado ;;
  direccion) direccion ;;
  estado) estado ;;
  ia) ia "${2:-}" ;;
  panel) panel "${2:-}" ;;
  bd) bd ;;
  *) sed -n '2,21p' "$0" | sed 's/^# \{0,1\}//' ;;
esac
