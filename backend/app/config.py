"""Configuración de Horaculo (variables de entorno con prefijo HORACULO_)."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="HORACULO_", env_file=".env", extra="ignore")

    # --- Rutas y claves -------------------------------------------------
    data_dir: Path = Path("./data")
    # Clave maestra (32 bytes en base64). Mejor usar master_key_file (fuera del volumen de datos).
    master_key: str | None = None
    master_key_file: Path | None = None
    # Token necesario para crear la cuenta la primera vez (evita que otro "reclame" la instancia).
    setup_token: str | None = None
    setup_token_file: Path | None = None

    # --- Servidor --------------------------------------------------------
    dev: bool = False                   # activa /docs y relaja cookies; NUNCA en producción
    cookie_secure: bool = True          # requiere HTTPS (necesario también para el micrófono)
    trust_proxy: bool = False           # confiar en X-Forwarded-For/Host (solo detrás de Caddy/nginx/Tailscale)
    allowed_origins: str = ""           # orígenes extra permitidos, separados por comas (https://mi.dominio)
    session_idle_minutes: int = 60
    session_max_hours: int = 12
    max_audio_mb: int = 60
    static_dir: Path | None = None      # build del frontend
    tz: str = "Europe/Berlin"           # para rachas y fechas

    # --- Panel de control (otro puerto, otra contraseña) ------------------
    panel_password: str | None = None
    panel_password_file: Path | None = None

    # --- IA (Claude) -----------------------------------------------------
    anthropic_api_key: str | None = Field(default=None, validation_alias="ANTHROPIC_API_KEY")
    # Modelos por tarea (valores iniciales; se pueden cambiar en el panel sin reiniciar).
    model_fast: str = "claude-haiku-5-5"    # recogida de datos: análisis de cada entrada, preguntas y pulido de transcripciones
    model_deep: str = "claude-opus-5-5"     # análisis profundo: perfil y simulador
    model_profile: str | None = None        # si se define, sustituye a model_deep solo para el perfil
    model_scenario: str | None = None       # si se define, sustituye a model_deep solo para el simulador
    polish_transcripts: bool = True         # Haiku pone puntuación y párrafos a lo que transcribe Whisper
    ai_mock: bool = False               # respuestas simuladas (demo / tests) sin gastar API
    auto_analyze: bool = True           # analizar cada entrada nueva automáticamente
    max_context_chars: int = 900_000    # tope de texto de relatos que se envía de una vez

    # --- Transcripción local (faster-whisper) ----------------------------
    transcribe: bool = True
    whisper_model: str = "small"        # tiny | base | small | medium | large-v3
    whisper_device: str = "cpu"
    whisper_compute: str = "int8"
    whisper_language: str = "es"
    keep_audio: bool = False            # por defecto el audio cifrado se borra tras transcribir

    @property
    def db_path(self) -> Path:
        return self.data_dir / "horaculo.db"

    @property
    def audio_dir(self) -> Path:
        return self.data_dir / "audio"

    @property
    def models_dir(self) -> Path:
        return self.data_dir / "models"

    @property
    def ai_enabled(self) -> bool:
        return self.ai_mock or bool(self.anthropic_api_key)

    def resolved_master_key(self) -> str | None:
        if self.master_key:
            return self.master_key.strip()
        if self.master_key_file and self.master_key_file.exists():
            return self.master_key_file.read_text().strip()
        return None

    def resolved_panel_password(self) -> str | None:
        if self.panel_password:
            return self.panel_password.strip() or None
        if self.panel_password_file and self.panel_password_file.exists():
            return self.panel_password_file.read_text().strip() or None
        return None

    def resolved_setup_token(self) -> str | None:
        if self.setup_token:
            return self.setup_token.strip()
        if self.setup_token_file and self.setup_token_file.exists():
            return self.setup_token_file.read_text().strip()
        return None


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if not os.environ.get("ANTHROPIC_API_KEY") and s.anthropic_api_key is None:
        key_file = os.environ.get("ANTHROPIC_API_KEY_FILE")
        if key_file and Path(key_file).exists():
            s.anthropic_api_key = "".join(Path(key_file).read_text().split()) or None
    if s.anthropic_api_key:
        s.anthropic_api_key = "".join(s.anthropic_api_key.split()) or None
    return s
