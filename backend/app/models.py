"""Modelos de datos. Todo lo personal va en columnas Encrypted*."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base, EncryptedJSON, EncryptedText


def now() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid.uuid4().hex


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    totp_secret: Mapped[str] = mapped_column(EncryptedText("users.totp_secret"))
    totp_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    totp_last_step: Mapped[int] = mapped_column(Integer, default=0)
    recovery_codes: Mapped[list | None] = mapped_column(EncryptedJSON("users.recovery_codes"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[object] = mapped_column(EncryptedJSON("settings.value"))


class Meta(Base):
    """Valores no sensibles (huella de la clave, versión de esquema)."""
    __tablename__ = "meta"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text)


class AuthSession(Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    last_seen: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ip: Mapped[str | None] = mapped_column(EncryptedText("sessions.ip"), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(EncryptedText("sessions.ua"), nullable=True)


class AuthEvent(Base):
    __tablename__ = "auth_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    event: Mapped[str] = mapped_column(String(32))
    ok: Mapped[bool] = mapped_column(Boolean)
    ip_mac: Mapped[str] = mapped_column(String(64), index=True)  # HMAC de la IP (para rate limit)
    ip: Mapped[str | None] = mapped_column(EncryptedText("auth_events.ip"), nullable=True)
    detail: Mapped[str | None] = mapped_column(EncryptedText("auth_events.detail"), nullable=True)


class Entry(Base):
    __tablename__ = "entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(16))          # question | story | audio
    category: Mapped[str] = mapped_column(String(24), index=True)
    period: Mapped[str] = mapped_column(String(24), default="presente")
    intensity: Mapped[int] = mapped_column(Integer, default=3)  # 1..5 carga emocional
    valence: Mapped[int] = mapped_column(Integer, default=0)    # -2..2 cómo lo vives
    private: Mapped[bool] = mapped_column(Boolean, default=False)  # nunca se envía a la IA
    title: Mapped[str | None] = mapped_column(EncryptedText("entries.title"), nullable=True)
    question: Mapped[str | None] = mapped_column(EncryptedText("entries.question"), nullable=True)
    body: Mapped[str] = mapped_column(EncryptedText("entries.body"))
    tags: Mapped[list | None] = mapped_column(EncryptedJSON("entries.tags"), nullable=True)
    analysis: Mapped[dict | None] = mapped_column(EncryptedJSON("entries.analysis"), nullable=True)
    analyzed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    word_count: Mapped[int] = mapped_column(Integer, default=0)
    xp: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    insights: Mapped[list["Insight"]] = relationship(back_populates="entry", cascade="all, delete-orphan")


class Insight(Base):
    __tablename__ = "insights"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(24))
    polarity: Mapped[str] = mapped_column(String(16))
    confidence: Mapped[str] = mapped_column(String(8))
    label: Mapped[str] = mapped_column(EncryptedText("insights.label"))
    detail: Mapped[str] = mapped_column(EncryptedText("insights.detail"))
    evidence: Mapped[str | None] = mapped_column(EncryptedText("insights.evidence"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)

    entry: Mapped[Entry] = relationship(back_populates="insights")


class AudioClip(Base):
    __tablename__ = "audio_clips"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    status: Mapped[str] = mapped_column(String(16), default="pending")  # pending|transcribing|done|error
    mime: Mapped[str] = mapped_column(String(64))
    size: Mapped[int] = mapped_column(Integer)
    duration: Mapped[float | None] = mapped_column(Float, nullable=True)
    has_file: Mapped[bool] = mapped_column(Boolean, default=True)
    transcript: Mapped[str | None] = mapped_column(EncryptedText("audio.transcript"), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    entry_id: Mapped[int | None] = mapped_column(ForeignKey("entries.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Question(Base):
    __tablename__ = "questions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(8))      # bank | ai | followup
    category: Mapped[str] = mapped_column(String(24))
    depth: Mapped[str] = mapped_column(String(12))      # ligera | profunda | incomoda
    status: Mapped[str] = mapped_column(String(12), default="open", index=True)  # open|answered|skipped
    bank_key: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    text: Mapped[str] = mapped_column(EncryptedText("questions.text"))
    rationale: Mapped[str | None] = mapped_column(EncryptedText("questions.rationale"), nullable=True)
    entry_id: Mapped[int | None] = mapped_column(ForeignKey("entries.id", ondelete="SET NULL"), nullable=True)
    # entrada de la que nace una pregunta de seguimiento
    from_entry_id: Mapped[int | None] = mapped_column(ForeignKey("entries.id", ondelete="CASCADE"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ProfileVersion(Base):
    __tablename__ = "profiles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    model: Mapped[str] = mapped_column(String(64))
    entry_count: Mapped[int] = mapped_column(Integer)
    data: Mapped[dict] = mapped_column(EncryptedJSON("profiles.data"))


class Mission(Base):
    __tablename__ = "missions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source: Mapped[str] = mapped_column(String(12))  # profile | scenario | manual
    area: Mapped[str] = mapped_column(String(24))
    priority: Mapped[str] = mapped_column(String(8), default="media")
    difficulty: Mapped[str] = mapped_column(String(8), default="media")
    status: Mapped[str] = mapped_column(String(12), default="todo")  # todo|doing|done|dismissed
    xp: Mapped[int] = mapped_column(Integer, default=40)
    title: Mapped[str] = mapped_column(EncryptedText("missions.title"))
    detail: Mapped[str | None] = mapped_column(EncryptedText("missions.detail"), nullable=True)
    why: Mapped[str | None] = mapped_column(EncryptedText("missions.why"), nullable=True)
    first_step: Mapped[str | None] = mapped_column(EncryptedText("missions.first_step"), nullable=True)
    profile_id: Mapped[int | None] = mapped_column(ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    scenario_id: Mapped[int | None] = mapped_column(ForeignKey("scenarios.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Scenario(Base):
    __tablename__ = "scenarios"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("scenarios.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="pending")  # pending|done|error
    horizon: Mapped[str] = mapped_column(String(16))
    situation: Mapped[str] = mapped_column(EncryptedText("scenarios.situation"))
    options: Mapped[list] = mapped_column(EncryptedJSON("scenarios.options"))
    context: Mapped[str | None] = mapped_column(EncryptedText("scenarios.context"), nullable=True)
    result: Mapped[dict | None] = mapped_column(EncryptedJSON("scenarios.result"), nullable=True)
    model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    profile_id: Mapped[int | None] = mapped_column(ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    kind: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(12), default="queued")  # queued|running|done|error
    progress: Mapped[str | None] = mapped_column(Text, nullable=True)
    ref_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    result: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON pequeño, sin datos personales
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AIUsage(Base):
    __tablename__ = "ai_usage"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    kind: Mapped[str] = mapped_column(String(24))
    model: Mapped[str] = mapped_column(String(64))
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cache_read_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cache_write_tokens: Mapped[int] = mapped_column(Integer, default=0)
    mock: Mapped[bool] = mapped_column(Boolean, default=False)


class CustomTest(Base):
    """Experimento diseñado por la IA para poner a prueba sus hipótesis sobre el usuario."""
    __tablename__ = "custom_tests"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    model: Mapped[str] = mapped_column(String(64))
    focus: Mapped[str | None] = mapped_column(EncryptedText("custom_tests.focus"), nullable=True)
    definition: Mapped[dict] = mapped_column(EncryptedJSON("custom_tests.definition"))


class TestSession(Base):
    """Una pasada por una prueba: en curso (respuestas parciales) o terminada (con resultado)."""
    __tablename__ = "test_sessions"
    __test__ = False  # que pytest no la confunda con una clase de tests
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    instrument: Mapped[str] = mapped_column(String(40), index=True)
    custom_id: Mapped[int | None] = mapped_column(ForeignKey("custom_tests.id", ondelete="CASCADE"), nullable=True)
    status: Mapped[str] = mapped_column(String(12), default="in_progress", index=True)  # in_progress | done
    private: Mapped[bool] = mapped_column(Boolean, default=False)  # nunca se envía a la IA
    answers: Mapped[dict] = mapped_column(EncryptedJSON("tests.answers"))
    result: Mapped[dict | None] = mapped_column(EncryptedJSON("tests.result"), nullable=True)
    reading: Mapped[dict | None] = mapped_column(EncryptedJSON("tests.reading"), nullable=True)
    reading_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    entry_ids: Mapped[list | None] = mapped_column(EncryptedJSON("tests.entry_ids"), nullable=True)
    xp: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)


class Device(Base):
    """Móvil vinculado: guarda la clave pública cuya privada vive en el chip seguro del teléfono
    y solo se puede usar tras verificar la huella."""
    __tablename__ = "devices"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(EncryptedText("devices.name"))
    public_key: Mapped[str] = mapped_column(Text)  # SubjectPublicKeyInfo DER en base64 (no es secreta)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    last_used: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DeviceChallenge(Base):
    __tablename__ = "device_challenges"
    nonce_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    device_id: Mapped[str] = mapped_column(ForeignKey("devices.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
