"""Cliente de Claude con salida estructurada (o modo simulado sin API)."""
from __future__ import annotations

import json
import logging
from typing import Any

from ..config import get_settings
from ..db import db_session
from ..jobs import JobError
from ..models import AIUsage
from . import mock

log = logging.getLogger("horaculo.ai")

_client = None


def _anthropic():
    global _client
    if _client is None:
        import anthropic

        _client = anthropic.Anthropic(
            api_key=get_settings().anthropic_api_key, timeout=900.0, max_retries=3,
        )
    return _client


def is_mock() -> bool:
    s = get_settings()
    return s.ai_mock or not s.anthropic_api_key


def structured(*, kind: str, model: str, system: str, blocks: list[dict], schema: dict,
               max_tokens: int, mock_input: dict | None = None) -> dict:
    """Llama a Claude y devuelve el JSON validado por el esquema.

    `blocks` es el contenido del mensaje de usuario (bloques de texto; el primero puede
    llevar cache_control para reutilizar contexto entre llamadas).
    """
    if is_mock():
        data = mock.respond(kind, mock_input or {})
        _record(kind, "mock", 0, 0, 0, 0, True)
        return data

    with _anthropic().messages.stream(
        model=model,
        max_tokens=max_tokens,
        system=[{"type": "text", "text": system}],
        messages=[{"role": "user", "content": blocks}],
        output_config={"format": {"type": "json_schema", "schema": schema}},
    ) as stream:
        msg = stream.get_final_message()

    u = msg.usage
    _record(kind, model, u.input_tokens or 0, u.output_tokens or 0,
            getattr(u, "cache_read_input_tokens", 0) or 0,
            getattr(u, "cache_creation_input_tokens", 0) or 0, False)

    if msg.stop_reason == "refusal":
        raise JobError("Claude se negó a procesar este contenido.")
    if msg.stop_reason == "max_tokens":
        raise JobError("La respuesta de Claude se cortó por longitud. Vuelve a intentarlo.")
    text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        # no se registra el contenido: podría contener datos personales
        log.error("JSON inválido de Claude (%s), %d caracteres", kind, len(text))
        raise JobError("Claude devolvió una respuesta ilegible.") from exc


def _record(kind: str, model: str, inp: int, out: int, cr: int, cw: int, is_mock_: bool) -> None:
    with db_session() as db:
        db.add(AIUsage(kind=kind, model=model, input_tokens=inp, output_tokens=out,
                       cache_read_tokens=cr, cache_write_tokens=cw, mock=is_mock_))
        db.commit()


# Precios por millón de tokens (USD) para estimar coste en Ajustes.
PRICES: dict[str, tuple[float, float]] = {
    "claude-fable-5-2": (8.0, 40.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
}


# Multiplicador de lectura de caché sobre el precio de entrada.
CACHE_READ_MULT: dict[str, float] = {"claude-fable-5-2": 0.025, "claude-opus-5-5": 0.05, "claude-sonnet-5-5": 0.05}


def estimate_cost(model: str, inp: int, out: int, cache_read: int, cache_write: int) -> float:
    pin, pout = PRICES.get(model, (4.0, 20.0))
    read_mult = CACHE_READ_MULT.get(model, 0.1)
    return (inp * pin + out * pout + cache_read * pin * read_mult + cache_write * pin * 1.25) / 1_000_000


def text_block(text: str, cache: bool = False) -> dict[str, Any]:
    block: dict[str, Any] = {"type": "text", "text": text}
    if cache:
        block["cache_control"] = {"type": "ephemeral"}
    return block
