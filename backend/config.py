"""Konfigurasi backend berbasis environment variable."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent

# Muat .env dari root proyek atau folder backend jika ada
load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BASE_DIR / ".env")


def _resolve_database_url() -> str:
    raw = os.getenv("DATABASE_URL", "").strip()
    if not raw:
        db_dir = BASE_DIR / "instance"
        db_dir.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{(db_dir / 'main_yuk.db').as_posix()}"
    if raw.startswith("sqlite:///") and not raw.startswith("sqlite:////"):
        # Pastikan path relatif sqlite tetap konsisten terhadap BASE_DIR/instance
        rel = raw[len("sqlite:///") :]
        if rel == ":memory:":
            return raw
        if not Path(rel).is_absolute():
            db_dir = BASE_DIR / "instance"
            db_dir.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{(db_dir / rel).as_posix()}"
    return raw


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    SQLALCHEMY_DATABASE_URI = _resolve_database_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    JWT_SECRET_KEY = os.getenv(
        "JWT_SECRET_KEY", "dev-jwt-secret-key-minimal-32-bytes-panjangnya"
    )
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        hours=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_HOURS", "12"))
    )

    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")

    LLM_PROVIDER = os.getenv("LLM_PROVIDER", "mock").strip().lower()
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
    ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514").strip()
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite").strip()
    GEMINI_FALLBACK_MODELS = [
        m.strip()
        for m in os.getenv("GEMINI_FALLBACK_MODELS", "").split(",")
        if m.strip()
    ]
    GEMINI_ILLUSTRATION_MODELS = [
        m.strip()
        for m in os.getenv("GEMINI_ILLUSTRATION_MODELS", "").split(",")
        if m.strip()
    ]
    GEMINI_IMAGE_GEN_ENABLED = (
        os.getenv("GEMINI_IMAGE_GEN_ENABLED", "false").strip().lower()
        in ("1", "true", "yes")
    )

    ADMIN_CLIENT = os.getenv("ADMIN_CLIENT", "file").strip().lower()
    FILE_ADMIN_DATA_DIR = os.getenv(
        "FILE_ADMIN_DATA_DIR", str(BASE_DIR / "data" / "admin_files")
    )
    ADMIN_API_BASE_URL = os.getenv("ADMIN_API_BASE_URL", "").strip()
    ADMIN_API_TOKEN = os.getenv("ADMIN_API_TOKEN", "").strip()

    # Direktori aset & gambar kartu soal yang dirender
    GENERATED_IMAGES_DIR = os.getenv(
        "GENERATED_IMAGES_DIR", str(BASE_DIR / "data" / "generated_images")
    )
    TWEMOJI_CACHE_DIR = os.getenv(
        "TWEMOJI_CACHE_DIR", str(PROJECT_ROOT / "assets" / "twemoji_cache")
    )
    FONT_POPPINS_BOLD_PATH = os.getenv(
        "FONT_POPPINS_BOLD_PATH",
        str(PROJECT_ROOT / "assets" / "fonts" / "Poppins-Bold.ttf"),
    )
    PUZZLES_SQL_PATH = os.getenv(
        "PUZZLES_SQL_PATH",
        str(PROJECT_ROOT / "puzzles.sql"),
    )
    AUTO_SYNC_PUZZLES_SQL = (
        os.getenv("AUTO_SYNC_PUZZLES_SQL", "true").strip().lower()
        in ("1", "true", "yes")
    )

    # Batas laju (rate limiting) endpoint /api/generate
    GENERATE_RATE_LIMIT_MAX = int(os.getenv("GENERATE_RATE_LIMIT_MAX", "10"))
    GENERATE_RATE_LIMIT_WINDOW_SECONDS = int(
        os.getenv("GENERATE_RATE_LIMIT_WINDOW_SECONDS", "60")
    )

    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

    CORS_ORIGINS = [
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
        if o.strip()
    ]


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    JWT_SECRET_KEY = "test-jwt-secret-key-minimal-32-bytes-panjangnya"
    SECRET_KEY = "test-secret-key-minimal-32-bytes-panjangnya"
    LLM_PROVIDER = "mock"
    ADMIN_CLIENT = "file"
    GENERATE_RATE_LIMIT_MAX = 0  # Nonaktifkan pada tes umum; diaktifkan eksplisit di tes rate limit
    AUTO_SYNC_PUZZLES_SQL = False  # Nonaktifkan auto-sync puzzles.sql pada tes unit mock agar tidak bentrok dengan frasa mock
