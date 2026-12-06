# Horaculo

Tu oráculo personal. Una app web privada que vive en tu servidor y aprende de ti a partir de lo que le cuentas
(por escrito o en voz alta) para:

- **Construir tu perfil psicológico** con Claude: rasgos, fortalezas y debilidades, patrones que se repiten,
  contradicciones entre lo que dices y lo que haces, puntos ciegos, miedos, valores, sesgos y cómo decides.
  Está diseñado para ser honesto y no complaciente: busca la evidencia en contra de sus propias conclusiones.
- **Simular futuros**: le planteas una situación o decisión y te devuelve varios caminos con escenarios
  optimista, probable, pesimista e imprevisto, con probabilidades, cronología, señales tempranas y las trampas
  que *tú* en concreto tenderías a cometer.
- **Convertirlo en acción**: las recomendaciones se transforman en misiones con XP, niveles y logros.

## Qué incluye

| Pantalla | Qué hace |
|---|---|
| **Panel** | Astrolabio con tus áreas de vida (se ilumina según lo que cuentas), la aguja apunta al área que menos conoce el oráculo, pregunta del día, racha, nivel y logros. |
| **Escribir** | Tres formas de entrada: preguntas que fabrica la app (banco inicial de 70 + generadas por IA + preguntas de seguimiento de tus relatos), relato libre y **grabación de voz** con transcripción local. Cada entrada puede marcarse como *solo para mí* (nunca se envía a la IA). |
| **Diario** | Búsqueda y filtros. Cada entrada muestra lo que ha visto el oráculo: resumen, observaciones a favor y en contra, cómo te cuentas y preguntas para tirar del hilo. |
| **Perfil** | Arquetipo, retrato, radar de los cinco grandes, dimensiones, la balanza fortalezas/debilidades, constelación de rasgos conectados, patrones (cuando → tú → y entonces), el espejo (dices / haces), rosa de áreas de vida, valores vividos vs declarados, capacidades, sesgos, recomendaciones, lo que aún no sabe de ti y evolución entre versiones. |
| **Simulador** | Situación + opciones + horizonte (1 mes a 5 años). Árbol de futuros, factores clave, caminos con escenarios desplegables, recomendación con primeros pasos convertibles en misiones y "profundizar desde aquí" para encadenar simulaciones. Se puede plantear por voz. |
| **Misiones** | Tablero por hacer / en marcha / cumplidas con XP según dificultad. |
| **Línea de vida** | El río de tu vida: relatos por etapa y cómo los vives hoy. |
| **Ajustes** | Datos sobre ti, modelos en uso, estado y coste de la IA, sesiones, registro de accesos, contraseña, móviles con huella, exportar y borrar todo. |

## Seguridad

Lo que protege la app:

- **Cifrado en reposo** de todo el contenido personal (relatos, análisis, perfiles, simulaciones, misiones,
  transcripciones y audios) con AES-256-GCM. La clave maestra vive en `secrets/`, **fuera** de la carpeta de
  datos: una copia de `data/` o de las copias de seguridad sin la clave es ilegible.
- **Acceso de un solo usuario**: contraseña de 12 caracteres o más (guardada con argon2id) o **huella** desde la
  app Android (clave en el chip seguro del móvil).
- **Instalación protegida por token**: nadie puede "reclamar" tu instancia antes que tú.
- **Límite de intentos**: 5 fallos por IP en 15 min o 20 en total por hora bloquean el login.
- **Sesiones** en servidor con cookie `__Host-` `HttpOnly` + `Secure` + `SameSite=Strict`, caducidad por
  inactividad (60 min) y absoluta (12 h). Puedes ver y cerrar sesiones abiertas.
- **CSRF** bloqueado con cabecera propia + comprobación de `Origin`. **CSP estricta** sin recursos de terceros
  (fuentes incluidas en el build), `X-Frame-Options: DENY`, HSTS, `no-store` en la API.
- **Contenedor endurecido**: usuario sin privilegios, sistema de ficheros de solo lectura, sin capabilities,
  `no-new-privileges`, y el puerto solo escucha en `127.0.0.1`.
- **Registro de accesos** (incluidos los fallidos), exportación y borrado total piden otra vez la contraseña.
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

### Opción A (recomendada): dirección propia con Tailscale Funnel

```bash
bash scripts/servidor.sh publicar
```

Horaculo tiene su **propio nodo de Tailscale** (un contenedor llamado `horaculo-tailscale`) con su propia
dirección, `https://horaculo.<tu-red>.ts.net`, y Funnel en su propio puerto 443. Así:

- No necesitas nada en el móvil ni en el PC: se abre desde cualquier navegador y desde la app Android.
- **No toca el Tailscale del servidor**: EConsultor (443), MiEmpresa (8443), el panel de EConsultor (8444) y BareGlass/ModaNet (10000) siguen
  igual, y comandos como `servidor.sh direccion` de EConsultor (que hace `tailscale serve reset`) no le afectan.
- Horaculo vive en un origen distinto al de EConsultor, así que el navegador aísla sus cookies y sesiones.

El script te pide una clave de un solo uso de Tailscale (te dice dónde generarla), arranca el nodo, ajusta la
app a la dirección nueva y te la muestra. Haz una vez lo que te indica al final: desactivar la caducidad de la
clave de ese equipo en el panel de Tailscale.

`bash scripts/servidor.sh privado` lo deja solo para tus dispositivos con Tailscale; `publico` lo vuelve a abrir.

El cifrado llega hasta tu servidor: los relés de Tailscale reenvían el tráfico pero no pueden leerlo.

**Estar en internet** significa que cualquiera puede llegar a la pantalla de login (los bots la encontrarán,
porque los certificados son públicos). Lo que les frena: contraseña de 12+ caracteres con argon2id y
límite de intentos por IP y global; el login con huella tiene su propio contador para que los bots no te
puedan bloquear la app. Como no hay segundo factor, **usa una contraseña que no uses en ningún otro sitio**.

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
2. Crea tu contraseña (12 caracteres o más; una frase sirve).
3. Guárdala en tu gestor de contraseñas.
4. En **Ajustes → Sobre ti** cuenta tu situación en pocas líneas: el oráculo la usa como contexto.
5. Empieza por las preguntas del oráculo. Con 3 relatos puedes generar un primer perfil; con 15-20 repartidos
   por varias áreas empieza a ser fiable.

Para probar la interfaz sin gastar API: `HORACULO_AI_MOCK=true` en `.env` (verás "Modo demo").

**Si la app dice que la clave de Claude no es válida**: `bash scripts/servidor.sh ia` la prueba contra Anthropic
y te dice qué pasa (clave cortada, token de suscripción en vez de clave de API, modelo no disponible o sin
saldo). `bash scripts/servidor.sh ia cambiar` pone otra, probándola antes; si encuentra la de EConsultor en
el mismo servidor, te ofrece usar esa. En la web: **Ajustes → Probar conexión con Claude**.

## App Android con huella

La app abre tu Horaculo y te deja entrar con la huella en lugar de la contraseña.

**Instalar**: en el móvil abre <https://github.com/bratneytg/Horaculo/releases>, descarga la última
`horaculo-*.apk` e instálala (Android te pedirá permitir instalar apps de esa fuente). Requisitos: Android 10
o superior y una huella registrada en el móvil.

**Primer uso**:
1. Escribe la dirección HTTPS de tu servidor (la misma que en el navegador).
2. Entra una vez con tu contraseña.
3. Ve a **Ajustes → Entrar con huella → Activar huella en este móvil** y confirma con tu contraseña.

A partir de ahí la app pide la huella al abrirse y al volver después de más de 1 minuto fuera, y la huella
sustituye a la contraseña cuando la sesión caduca.

**Cómo protege**: al activar la huella, el móvil genera una clave en su chip seguro (Android Keystore) que no
se puede copiar y que solo firma después de verificar una huella. El servidor guarda la parte pública y, para
dejarte entrar, te manda un reto de un solo uso que el móvil firma. Es decir: hace falta tener *ese* móvil y
*tu* huella. Si alguien añade una huella nueva al teléfono, la clave se invalida sola. La app no deja hacer
capturas de pantalla, no tiene copias de seguridad en la nube, solo acepta HTTPS con certificados válidos y
no carga ninguna web que no sea la de tu servidor. Si pierdes el móvil, quítalo en Ajustes.

**Segundo plano**: mientras grabas o subes un audio, la app muestra una notificación ("Grabando un audio",
"Subiendo tu audio") y sigue funcionando aunque apagues la pantalla o cambies de app. Con la opción
"Guardar sola al terminar de transcribir" (activada por defecto), en cuanto el audio está subido puedes cerrar
la app: el servidor lo transcribe, guarda la entrada y la analiza. Si algo queda a medias, aparece en
Escribir → Por voz → Audios pendientes. El análisis, el perfil y las simulaciones siempre corren en el
servidor, así que tampoco se paran al salir de la app.

**Actualizaciones**: cada cambio en `android/` compila una APK nueva en GitHub Actions y la publica en
Releases. Para que se instale encima de la anterior sin desinstalar, la APK tiene que ir siempre firmada con
la misma clave: créala una vez con `./scripts/android-signing.sh` (necesita `gh auth login`). Hasta entonces
las APK van firmadas con una clave temporal y para actualizar hay que desinstalar antes.

## Panel de control

Un panel aparte, en el **puerto de la app + 1 (8741)** y con su propia contraseña, parecido a los de EConsultor y
ModaNet. Corre dentro del mismo contenedor que la app, así que usa la misma base de datos y las mismas colas de
trabajo. Nunca enseña el contenido de tus relatos: solo estado, recuentos y metadatos.

```bash
bash scripts/servidor.sh panel            # lo enciende y te da la dirección y la contraseña
bash scripts/servidor.sh panel clave      # contraseña nueva
bash scripts/servidor.sh panel wifi       # abrirlo también desde tu wifi (http://IP-DEL-SERVIDOR:8741)
bash scripts/servidor.sh panel local      # volver a solo Tailscale
bash scripts/servidor.sh bd               # comprobación completa de la base de datos desde la terminal
```

Se abre en `https://horaculo.<tu-red>.ts.net:8741` desde los dispositivos con Tailscale (tu PC). **No está en
internet**: Funnel solo abre el 443 de la app, y el 8741 se queda dentro de tu red privada.

Qué tiene:
- **Estado de un vistazo**: base de datos, entradas, IA del mes, trabajos, accesos fallidos, carga del servidor.
- **Base de datos**: archivo, tamaño, tiempo de respuesta, prueba de escritura, modo WAL, que la clave maestra
  sea la de esa base de datos y una *comprobación completa* (integridad del archivo y descifrado de una muestra
  de cada columna cifrada).
- **IA**: qué modelo hace cada tarea (se cambia sin reiniciar), pulido de transcripciones, probar la clave,
  gasto diario de 30 días y gasto por tarea y por modelo.
- **Trabajos**: lo que está en marcha, los últimos errores, reintentar audios fallidos y analizar entradas pendientes.
- **Voz y actualizaciones**: modelo de Whisper y resultado de la última actualización automática.
- **Seguridad**: sesiones abiertas (y cerrarlas todas), móviles con huella (y quitarlos), últimos accesos.

Seguridad del panel: contraseña de 30 caracteres en `.env.panel` (permisos 600, fuera de Git), bloqueo de
15 minutos tras 5 fallos, sesión de 12 h que se pierde al reiniciar, protección CSRF y CSP sin recursos externos.

## Modelos de Claude

| Tarea | Modelo | Por qué |
|---|---|---|
| Análisis de cada entrada, preguntas, pulido de transcripciones | **Haiku 5.5** | Se usa a diario; es rápido y unas 40 veces más barato que Opus |
| Perfil psicológico | **Opus 5.5** | Lee todo tu archivo, busca contradicciones y contraevidencia; aquí se nota la calidad |
| Simulador | **Opus 5.5** | Es la función estrella y se usa pocas veces. Sonnet cuesta la mitad si prefieres ahorrar |

La transcripción en sí la hace Whisper en tu servidor (el audio nunca sale de casa). Después, Haiku solo le
pone puntuación y párrafos y propone un título; si su texto se aleja del original, se queda el de Whisper.
Todo se cambia en el panel, sin reiniciar.

## Mantenimiento

**Actualizaciones automáticas** (como en EConsultor):

```bash
bash scripts/servidor.sh actualizaciones      # cada 10 min mira GitHub y reconstruye si hay cambios
bash scripts/servidor.sh estado               # versión, salud, dirección y última actualización
```

Cada 10 minutos compara tu copia con GitHub. Si hay cambios, los descarga, reconstruye y espera a que la app
diga que está sana. **Si la versión nueva no arranca, vuelve sola a la anterior** y no la reintenta hasta que
haya otra más nueva (verás un `[ALERTA]` en `~/horaculo-actualizar.log` y en `estado`). Los cambios de la
base de datos entre versiones se aplican solos al arrancar, sin tocar tus datos.
`bash scripts/servidor.sh actualizaciones off` las desactiva.

```bash
bash scripts/servidor.sh actualizar          # actualizar ahora a mano
docker compose logs -f horaculo               # ver logs
./scripts/backup.sh                           # copia (data cifrada, sin la clave)
```

Copias automáticas cada noche: `crontab -e` y añade
`30 4 * * * /ruta/a/horaculo/scripts/backup.sh >> /ruta/a/horaculo/backups/backup.log 2>&1`.
Se conservan las 14 últimas (`KEEP=30 ./scripts/backup.sh` para cambiarlo). Copia `backups/` fuera del
servidor de vez en cuando.

**Restaurar**: para el contenedor, extrae la copia en `data/` (renombrando `.backup.db` a `horaculo.db` y borrando `horaculo.db-wal`/`-shm` si existen),
asegúrate de tener la misma `secrets/master.key` y arranca.

**Perdiste el móvil**: entra con la contraseña y quítalo en Ajustes → Entrar con huella.
**Olvidaste la contraseña**: `docker compose exec horaculo python -m app.cli reset-account` borra la cuenta y los
móviles vinculados (no tus datos) y te deja repetir la instalación con el token.

## Configuración (`.env`)

| Variable | Por defecto | Para qué |
|---|---|---|
| `HORACULO_PORT` | `8740` | Puerto local (solo 127.0.0.1) |
| `HORACULO_PANEL_PORT` | `8741` | Puerto del panel (lo fija `servidor.sh panel`: el de la app + 1) |
| `HORACULO_PANEL_BIND` | `127.0.0.1` | `0.0.0.0` para abrir el panel en tu wifi |
| `HORACULO_MODEL_FAST` | `claude-haiku-5-5` | Recogida: análisis por entrada, preguntas y pulido de transcripciones |
| `HORACULO_MODEL_DEEP` | `claude-opus-5-5` | Perfil y simulador |
| `HORACULO_MODEL_PROFILE` / `HORACULO_MODEL_SCENARIO` | vacío | Un modelo distinto solo para esa tarea |
| `HORACULO_POLISH_TRANSCRIPTS` | `true` | Pulir las transcripciones con Haiku |
| `HORACULO_AUTO_ANALYZE` | `true` | Analizar cada entrada al guardarla |
| `HORACULO_AI_MOCK` | `false` | Respuestas simuladas (demo) |
| `HORACULO_TRANSCRIBE` | `true` | Transcripción local |
| `HORACULO_WHISPER_MODEL` | `small` | `tiny`/`base` si el servidor va justo, `medium` para más precisión |
| `HORACULO_KEEP_AUDIO` | `false` | Guardar el audio cifrado tras transcribir |
| `HORACULO_SESSION_IDLE_MINUTES` | `60` | Cierre por inactividad |
| `HORACULO_SESSION_MAX_HOURS` | `12` | Duración máxima de la sesión |
| `HORACULO_ALLOWED_ORIGINS` | vacío | Orígenes extra si tu proxy reescribe `Host` |
| `HORACULO_TZ` | `Europe/Berlin` | Zona horaria para rachas |

**Coste orientativo**: analizar una entrada con Haiku cuesta décimas de céntimo; un perfil completo con Opus sobre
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
  security.py        argon2id, sesiones, límites de intentos
  models.py          esquema (columnas cifradas)
  ai/                prompts, esquemas JSON, cliente Claude (structured outputs) y modo demo
  transcribe.py      faster-whisper local
  routers/           auth, entries, audio, questions, profile, scenarios, missions, system
frontend/src
  pages/             Panel, Escribir, Diario, Perfil, Simulador, Misiones, Línea de vida, Ajustes
  components/        Astrolabio, gráficos SVG, grabadora
```
