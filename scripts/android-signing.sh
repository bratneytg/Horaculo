#!/usr/bin/env bash
# Crea tu clave de firma de la app Android y la guarda como secretos del repo en GitHub.
# Con ella, cada APK nueva se instala encima de la anterior (sin ella hay que desinstalar).
# Requisitos: keytool (sudo apt install openjdk-17-jre-headless) y gh con sesión iniciada (gh auth login).
set -euo pipefail
REPO=${REPO:-bratneytg/Horaculo}
OUT=${OUT:-$HOME/horaculo-android-release.jks}

[[ -e "$OUT" ]] && { echo "Ya existe $OUT; no la sobrescribo."; exit 1; }
PW=$(openssl rand -base64 24 | tr -d '/+=')
keytool -genkeypair -keystore "$OUT" -alias horaculo -keyalg RSA -keysize 4096 -validity 10000 \
  -storepass "$PW" -keypass "$PW" -dname "CN=Horaculo" >/dev/null
chmod 600 "$OUT"

base64 -w0 "$OUT" | gh secret set ANDROID_KEYSTORE_B64 -R "$REPO"
printf '%s' "$PW" | gh secret set ANDROID_KEYSTORE_PASSWORD -R "$REPO"
printf '%s' "$PW" | gh secret set ANDROID_KEY_PASSWORD -R "$REPO"
printf 'horaculo' | gh secret set ANDROID_KEY_ALIAS -R "$REPO"

echo "Listo. Clave guardada en GitHub y copia local en $OUT"
echo "Contraseña (guárdala con la clave en tu gestor de contraseñas): $PW"
echo "Lanza una compilación nueva: gh workflow run android.yml -R $REPO"
