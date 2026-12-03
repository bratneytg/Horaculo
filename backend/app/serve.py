"""Arranca la app (puerto 8000) y el panel (puerto 8001) en el mismo proceso.

Comparten la base de datos, la clave maestra y las colas de trabajo, así que el panel ve
y controla exactamente lo mismo que usa la app. Desde fuera, docker-compose publica la app
en 127.0.0.1:8740 y el panel en 127.0.0.1:8741.

    python -m app.serve
"""
from __future__ import annotations

import asyncio
import contextlib
import os
import signal

import uvicorn


class _Server(uvicorn.Server):
    # Las señales las gestiona main(): con dos servidores, cada uno robaría las del otro.
    @contextlib.contextmanager
    def capture_signals(self):
        yield


async def main() -> None:
    # Ojo: HORACULO_HOST es el nombre para Caddy (.env), no la dirección donde escuchar.
    host = os.environ.get("HORACULO_LISTEN", "0.0.0.0")
    common = dict(host=host, server_header=False,
                  access_log=False, log_level="info")
    app = _Server(uvicorn.Config("app.main:app", port=int(os.environ.get("HORACULO_APP_PORT", "8000")),
                                 lifespan="on", **common))
    servers = [app]
    if os.environ.get("HORACULO_PANEL", "true").lower() not in {"0", "false", "no", "off"}:
        panel = _Server(uvicorn.Config("app.panel.server:panel_app",
                                       port=int(os.environ.get("HORACULO_PANEL_INTERNAL_PORT", "8001")),
                                       lifespan="off", **common))
        servers.append(panel)

    loop = asyncio.get_running_loop()

    def stop() -> None:
        for s in servers:
            s.should_exit = True

    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop)

    app_task = asyncio.create_task(app.serve())
    # el panel arranca cuando la app ya ha abierto la base de datos
    while not app.started and not app_task.done():
        await asyncio.sleep(0.05)
    tasks = [app_task] + [asyncio.create_task(s.serve()) for s in servers[1:]]
    done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    stop()  # si uno se cae, se para todo y Docker reinicia el contenedor
    await asyncio.gather(*tasks, return_exceptions=True)
    if app_task in done and app_task.exception():
        raise app_task.exception()
    if not app.started:
        raise SystemExit(1)  # la app no llegó a arrancar (clave, permisos, base de datos…)


if __name__ == "__main__":
    asyncio.run(main())
