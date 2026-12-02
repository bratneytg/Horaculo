# Horaculo

Tu oráculo personal. Una app web privada que vive en tu servidor y aprende de ti a partir de lo que le cuentas
(por escrito o en voz alta) para:

- **Construir tu perfil psicológico** con Claude: rasgos, fortalezas y debilidades, patrones que se repiten,
  contradicciones entre lo que dices y lo que haces, puntos ciegos, miedos, valores, sesgos y cómo decides.
  Está diseñado para ser honesto y no complaciente: busca la evidencia en contra de sus propias conclusiones.
- **Simular futuros**: le planteas una situación o decisión y te devuelve varios caminos con escenarios
  optimista, probable, pesimista e imprevisto, con probabilidades, cronología, señales tempranas y las trampas
  que *tú* en concreto tenderías a cometer.
- **Ponerte a prueba**: cuestionarios científicos, juegos de economía conductual, tareas cognitivas, dilemas y preguntas
  sobre tu vida. Las puntuaciones alimentan el perfil y el simulador, y la IA busca dónde no coincide lo que dicen las
  pruebas con lo que cuentas.
- **Convertirlo en acción**: las recomendaciones se transforman en misiones con XP, niveles y logros.

## Qué incluye

| Pantalla | Qué hace |
|---|---|
| **Panel** | Astrolabio con tus áreas de vida (se ilumina según lo que cuentas), la aguja apunta al área que menos conoce el oráculo, pregunta del día, racha, nivel y logros. |
| **Escribir** | Tres formas de entrada: preguntas que fabrica la app (banco inicial de 111 + generadas por IA + preguntas de seguimiento de tus relatos y de tus pruebas), relato libre y **grabación de voz** con transcripción local. Cada entrada puede marcarse como *solo para mí* (nunca se envía a la IA). |
| **Pruebas** | 24 pruebas en 6 grupos (cuestionarios validados, estado actual, juegos de decisión, pruebas cognitivas, dilemas y escenarios, tu historia) más **experimentos a medida** que diseña la IA para poner a prueba sus hipótesis sobre ti. Puntuación inmediata en tu servidor, gráficos propios, evolución entre repeticiones y **lectura del oráculo** que cruza cada resultado con tus relatos. |
| **Diario** | Búsqueda y filtros. Cada entrada muestra lo que ha visto el oráculo: resumen, observaciones a favor y en contra, cómo te cuentas y preguntas para tirar del hilo. |
| **Perfil** | Arquetipo, retrato, radar de los cinco grandes, dimensiones, la balanza fortalezas/debilidades, constelación de rasgos conectados, patrones (cuando → tú → y entonces), el espejo (dices / haces), rosa de áreas de vida, valores vividos vs declarados, capacidades, sesgos, recomendaciones, lo que aún no sabe de ti y evolución entre versiones. |
| **Simulador** | Situación + opciones + horizonte (1 mes a 5 años). Árbol de futuros, factores clave, caminos con escenarios desplegables, recomendación con primeros pasos convertibles en misiones y "profundizar desde aquí" para encadenar simulaciones. Se puede plantear por voz. |
| **Misiones** | Tablero por hacer / en marcha / cumplidas con XP según dificultad. |
| **Línea de vida** | El río de tu vida: relatos por etapa y cómo los vives hoy. |
| **Ajustes** | Datos sobre ti, estado y coste de la IA, sesiones, registro de accesos, contraseña, códigos de recuperación, exportar y borrar todo. |

## Pruebas

| Grupo | Pruebas |
|---|---|
| Personalidad | Los cinco grandes con 30 facetas (IPIP-NEO-120), Brújula de valores (PVQ-21 de Schwartz), Cómo te vinculas (apego adulto, ECR-R), El lado oscuro (Dirty Dozen), Cómo te tratas (Rosenberg + autocompasión SCS-SF), Qué haces con lo que sientes (ERQ), Motor interno (Grit-S + autocontrol BSCS + mentalidad de Dweck), Búho o alondra (cronotipo rMEQ + horario real) |
| Cómo estás ahora | Termómetro vital (SWLS, WHO-5, PSS-10, soledad UCLA-3; pensado para repetir cada mes), Rueda de la vida (satisfacción frente a importancia en 12 áreas) |
| Juegos de decisión | La lotería (aversión al riesgo de Holt y Laury, aversión a la pérdida, paradoja de Ellsberg, búsqueda de sensaciones), El precio de esperar (descuento temporal y sesgo del presente), Juegos de confianza (dictador, ultimátum, confianza, bienes públicos, castigo), El globo (BART) |
| Mente en acción | Pensar rápido, pensar despacio (reflexión cognitiva), Colores traicioneros (Stroop), Memoria de dígitos |
| Dilemas y escenarios | Dilemas morales (sacrificio, honestidad cotidiana y Oxford Utilitarianism Scale), Escenarios del día a día (estilos de conflicto de Thomas-Kilmann en 12 situaciones), Esto o aquello (32 duelos con tiempo de respuesta: donde más tardas es donde dudas), ¿Y si…? (16 hipotéticos) |
| Tu historia | Tu vida en escenas (inspirada en la entrevista de historia de vida de McAdams), Frases incompletas, La subasta de la vida |

- El progreso se guarda solo: puedes dejar una prueba a medias y seguir otro día. Atajos de teclado (1-7, Intro, flechas).
- Las respuestas abiertas (¿Y si…?, escenas, frases) se guardan también en tu **diario** y se analizan como cualquier relato.
- **Experimentos del oráculo**: la IA revisa perfil, pruebas y relatos, elige 2-4 hipótesis sobre ti de las que está
  poco segura y diseña un experimento con escenarios, afirmaciones (algunas inversas) y preguntas abiertas. Al terminarlo
  te da un veredicto por hipótesis: confirmada, matizada o refutada.
- Los resultados entran en el **perfil** (ancla de los cinco grandes, apego y valores, y una sección nueva de
  discrepancias entre pruebas y relatos), en el **simulador** (riesgo, paciencia, confianza… para predecir cómo decidirías)
  y en las **preguntas** que fabrica la IA.
- Avisos de calidad (respuestas demasiado rápidas o todas iguales) y, si el bienestar o el estrés salen preocupantes, una
  recomendación tranquila de hablar con un profesional. Nada de esto es un diagnóstico.
- Cada resultado puede marcarse como *solo para mí*: no se envía a la IA ni cuenta para el perfil.

Los cuestionarios son de dominio público o de uso libre no comercial (la fuente aparece en cada prueba); las
traducciones al castellano son propias. Las puntuaciones 0-100 son posición en la escala de respuesta, no percentiles.

## Seguridad

Lo que protege la app:

- **Cifrado en reposo** de todo el contenido personal (relatos, análisis, perfiles, simulaciones, misiones,
  transcripciones y audios) con AES-256-GCM. La clave maestra vive en `secrets/`, **fuera** de la carpeta de
  datos: una copia de `data/` o de las copias de seguridad sin la clave es ilegible.
- **Acceso de un solo usuario**: contraseña (argon2id) + **2FA obligatorio** (TOTP) + 10 códigos de recuperación
  de un solo uso. Protección contra reutilización de códigos TOTP.
- **Instalación protegida por token**: nadie puede "reclamar" tu instancia antes que tú.
- **Límite de intentos**: 5 fallos por IP en 15 min o 20 en total por hora bloquean el login.
- **Sesiones** en servidor con cookie `__Host-` `HttpOnly` + `Secure` + `SameSite=Strict`, caducidad por
  inactividad (60 min) y absoluta (12 h). Puedes ver y cerrar sesiones abiertas.
- **CSRF** bloqueado con cabecera propia + comprobación de `Origin`. **CSP estricta** sin recursos de terceros
  (fuentes incluidas en el build), `X-Frame-Options: DENY`, HSTS, `no-store` en la API.
- **Contenedor endurecido**: usuario sin privilegios, sistema de ficheros de solo lectura, sin capabilities,
  `no-new-privileges`, y el puerto solo escucha en `127.0.0.1`.
- **Registro de accesos** (incluidos los fallidos), exportación y borrado total protegidos con 2FA.
- El audio se **transcribe en tu servidor** (faster-whisper) y por defecto se borra (sobrescrito) al terminar.

Lo que debes saber:

- Para analizar, **el texto que no marcas como privado se envía a la API de Anthropic**. El audio nunca sale de
  tu servidor: solo viaja la transcripción. Si algo no quieres que salga de casa, márcalo como *solo para mí*.
- La exportación JSON **no está cifrada**: guárdala con cuidado.
- **Guarda la clave maestra** (`secrets/master.key`) en tu gestor de contraseñas. Si la pierdes, los datos son
  irrecuperables; si la cambias, la app se niega a arrancar para no corromper nada.
- El perfil lo genera una IA a partir de lo que tú cuentas: es una herramienta de reflexión, no un diagnóstico.

## Instalación en tu servidor Ubuntu

Requisitos: Docker con el plugin `docker compose` y una API key de Anthropic
(<https://console.anthropic.com>). La primera transcripción descarga el modelo Whisper (`small`, ~500 MB) en
`data/models`. Con 4 GB de RAM va sobrado.

```bash
git clone https://github.com/bratneytg/Horaculo.git horaculo
cd horaculo
./scripts/install.sh            # crea secrets/, .env y te pide la API key
docker compose up -d --build
```

Horaculo queda escuchando en `127.0.0.1:8740` (cámbialo con `HORACULO_PORT` en `.env` si choca con EConsultor
o Bicho). Ahora ponle HTTPS delante: **el navegador solo deja usar el micrófono con HTTPS**.

### Opción A (recomendada): Tailscale

Accedes desde el móvil y el PC estés donde estés, con certificado válido y sin abrir puertos en el router:

```bash
sudo tailscale serve --bg --https=8443 8740
```

Abre la URL que te muestra (`https://tu-servidor.tu-tailnet.ts.net:8443`). Si ya usas el 443 para otra app,
este comando usa el 8443 y no la pisa.

### Opción B: Caddy (incluido)

```bash
# en .env: HORACULO_HOST=horaculo.tudominio.com   (o un nombre local)
docker compose --profile caddy up -d
```

Con un dominio real, quita la línea `tls internal` de `deploy/Caddyfile` para obtener un certificado de
Let's Encrypt. Con `tls internal` (solo red local) tendrás que instalar la CA de Caddy en tus dispositivos.

### Opción C: tu nginx actual

Si EConsultor y Bicho ya van detrás de nginx, usa `deploy/nginx-horaculo.conf` como plantilla.

### Primer uso

1. Abre la URL y pega el **token de instalación**: `sudo cat secrets/setup_token`.
2. Crea tu contraseña y escanea el QR con tu app 2FA (Aegis, 2FAS, Google Authenticator…).
3. Guarda los códigos de recuperación.
4. En **Ajustes → Sobre ti** cuenta tu situación en pocas líneas: el oráculo la usa como contexto.
5. Empieza por las preguntas del oráculo. Con 3 relatos puedes generar un primer perfil; con 15-20 repartidos
   por varias áreas empieza a ser fiable.

Para probar la interfaz sin gastar API: `HORACULO_AI_MOCK=true` en `.env` (verás "Modo demo").

## App Android con huella

La app abre tu Horaculo y te deja entrar con la huella en lugar de contraseña + 2FA.

**Instalar**: en el móvil abre <https://github.com/bratneytg/Horaculo/releases>, descarga la última
`horaculo-*.apk` e instálala (Android te pedirá permitir instalar apps de esa fuente). Requisitos: Android 10
o superior, una huella registrada en el móvil y la app de Tailscale conectada si usas Tailscale.

**Primer uso**:
1. Escribe la dirección HTTPS de tu servidor (la misma que en el navegador).
2. Entra una vez con contraseña y código 2FA.
3. Ve a **Ajustes → Entrar con huella → Activar huella en este móvil** y confirma con un código 2FA.

A partir de ahí la app pide la huella al abrirse y al volver después de más de 1 minuto fuera, y la huella
sustituye a la contraseña cuando la sesión caduca.

**Cómo protege**: al activar la huella, el móvil genera una clave en su chip seguro (Android Keystore) que no
se puede copiar y que solo firma después de verificar una huella. El servidor guarda la parte pública y, para
dejarte entrar, te manda un reto de un solo uso que el móvil firma. Es decir: hace falta tener *ese* móvil y
*tu* huella. Si alguien añade una huella nueva al teléfono, la clave se invalida sola. La app no deja hacer
capturas de pantalla, no tiene copias de seguridad en la nube, solo acepta HTTPS con certificados válidos y
no carga ninguna web que no sea la de tu servidor. Si pierdes el móvil, quítalo en Ajustes.

**Actualizaciones**: cada cambio en `android/` compila una APK nueva en GitHub Actions y la publica en
Releases. Para que se instale encima de la anterior sin desinstalar, la APK tiene que ir siempre firmada con
la misma clave: créala una vez con `./scripts/android-signing.sh` (necesita `gh auth login`). Hasta entonces
las APK van firmadas con una clave temporal y para actualizar hay que desinstalar antes.

## Mantenimiento

```bash
git pull && docker compose up -d --build     # actualizar
docker compose logs -f horaculo               # ver logs
./scripts/backup.sh                           # copia (data cifrada, sin la clave)
```

Copias automáticas cada noche: `crontab -e` y añade
`30 4 * * * /ruta/a/horaculo/scripts/backup.sh >> /ruta/a/horaculo/backups/backup.log 2>&1`.
Se conservan las 14 últimas (`KEEP=30 ./scripts/backup.sh` para cambiarlo). Copia `backups/` fuera del
servidor de vez en cuando.

**Restaurar**: para el contenedor, extrae la copia en `data/` (renombrando `.backup.db` a `horaculo.db` y borrando `horaculo.db-wal`/`-shm` si existen),
asegúrate de tener la misma `secrets/master.key` y arranca.

**Perdiste el móvil del 2FA**: entra con un código de recuperación y genera otros en Ajustes.
**Perdiste también los códigos**: `docker compose exec horaculo python -m app.cli reset-account` borra la cuenta
(no los datos) y te deja repetir la instalación con el token.

## Configuración (`.env`)

| Variable | Por defecto | Para qué |
|---|---|---|
| `HORACULO_PORT` | `8740` | Puerto local (solo 127.0.0.1) |
| `HORACULO_MODEL_DEEP` | `claude-opus-5-5` | Perfil y simulador |
| `HORACULO_MODEL_FAST` | `claude-sonnet-5-5` | Análisis por entrada y preguntas |
| `HORACULO_AUTO_ANALYZE` | `true` | Analizar cada entrada al guardarla |
| `HORACULO_AI_MOCK` | `false` | Respuestas simuladas (demo) |
| `HORACULO_TRANSCRIBE` | `true` | Transcripción local |
| `HORACULO_WHISPER_MODEL` | `small` | `tiny`/`base` si el servidor va justo, `medium` para más precisión |
| `HORACULO_KEEP_AUDIO` | `false` | Guardar el audio cifrado tras transcribir |
| `HORACULO_SESSION_IDLE_MINUTES` | `60` | Cierre por inactividad |
| `HORACULO_SESSION_MAX_HOURS` | `12` | Duración máxima de la sesión |
| `HORACULO_ALLOWED_ORIGINS` | vacío | Orígenes extra si tu proxy reescribe `Host` |
| `HORACULO_TZ` | `Europe/Berlin` | Zona horaria para rachas |

**Coste orientativo**: analizar una entrada con Sonnet cuesta céntimos; un perfil completo con Opus sobre
50 relatos, del orden de 0,30-0,80 $ (depende de cuánto razone el modelo). En Ajustes ves el gasto estimado del mes.

## Desarrollo

```bash
./scripts/dev.sh                     # backend :8000 en modo demo + Vite :5173
cd backend && pip install -r requirements-dev.txt && pytest -q
```

```
backend/app
  main.py            app, cabeceras de seguridad, CSRF, SPA
  crypto.py          AES-256-GCM, HKDF, HMAC
  security.py        argon2id, TOTP, sesiones, rate limit
  models.py          esquema (columnas cifradas)
  ai/                prompts, esquemas JSON, cliente Claude (structured outputs) y modo demo
  transcribe.py      faster-whisper local
  psico/             catálogo de pruebas (defs.py, ipip.py), puntuación local (scoring.py) y contexto para la IA
  routers/           auth, entries, audio, questions, profile, scenarios, missions, pruebas, system
frontend/src
  pages/             Panel, Escribir, Pruebas, Diario, Perfil, Simulador, Misiones, Línea de vida, Ajustes
  components/        Astrolabio, gráficos SVG, grabadora, juegos (globo, Stroop, dígitos) y gráficos de pruebas
```
