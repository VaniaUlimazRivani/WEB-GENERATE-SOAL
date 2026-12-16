"""Skrip pembuatan tabel dan seed data awal (akun admin, 12 paket seri nyata, pengaturan, katalog ikon)."""

from __future__ import annotations

from pathlib import Path

from flask import Flask
from sqlalchemy import inspect, text

from backend.core.difficulty import DEFAULT_DIFFICULTY_WEIGHTS, DEFAULT_LEVEL_SCORES
from backend.core.sql_importer import extract_answers_from_sql_file
from backend.extensions import db
from backend.models import ExistingQuestion, Icon, Package, Setting, User
from backend.seeds.icons_seed import SEED_ICONS

DEFAULT_SETTINGS: dict[str, object] = {
    "bobot_skor": DEFAULT_DIFFICULTY_WEIGHTS,
    "skor_per_level": DEFAULT_LEVEL_SCORES,
    "warna_latar": "#FDE5C9",
    "warna_pastel": ["#FDE5C9"],
    "mode_netral": True,
    "gaya_warna_ikon": "natural",
    "kesulitan_diizinkan": ["Mudah", "Sedang", "Sulit"],
}

# Daftar paket berdasarkan bahasa & seri resmi Main Yuk!
# Catatan: jumlah_soal = 10 soal per bab (1 Volume standar = 2 Bab x 10 soal = 20 soal).
DEFAULT_PACKAGES: list[dict] = [
    # --- Bahasa Indonesia (ID) ---
    {
        "nama": "Tebak Peribahasa Populer",
        "jumlah_soal": 10,
        "komposisi": {"Mudah": 4, "Sedang": 4, "Sulit": 2},
        "batas_huruf": 17,
        "kata_min": 2,
        "kata_maks": 4,
        "bahasa_konten": "id",
        "kesulitan_diizinkan": ["Mudah", "Sedang", "Sulit"],
    },
    {
        "nama": "Tebak Kata dan Huruf",
        "jumlah_soal": 10,
        "komposisi": {"Mudah": 4, "Sedang": 4, "Sulit": 2},
        "batas_huruf": 17,
        "kata_min": 1,
        "kata_maks": 3,
        "bahasa_konten": "id",
        "kesulitan_diizinkan": ["Mudah", "Sedang", "Sulit"],
    },
    {
        "nama": "Tebak Kata Gabungan",
        "jumlah_soal": 10,
        "komposisi": {"Mudah": 4, "Sedang": 4, "Sulit": 2},
        "batas_huruf": 17,
        "kata_min": 2,
        "kata_maks": 3,
        "bahasa_konten": "id",
        "kesulitan_diizinkan": ["Mudah", "Sedang", "Sulit"],
    },
    {
        "nama": "Tebak Logika Visual",
        "jumlah_soal": 10,
        "komposisi": {"Mudah": 4, "Sedang": 4, "Sulit": 2},
        "batas_huruf": 17,
        "kata_min": 2,
        "kata_maks": 4,
        "bahasa_konten": "id",
        "kesulitan_diizinkan": ["Mudah", "Sedang", "Sulit"],
    },
    {
        "nama": "Tebak Makanan dan Hewan",
        "jumlah_soal": 10,
        "komposisi": {"Mudah": 4, "Sedang": 4, "Sulit": 2},
        "batas_huruf": 17,
        "kata_min": 2,
        "kata_maks": 3,
        "bahasa_konten": "id",
        "kesulitan_diizinkan": ["Mudah", "Sedang", "Sulit"],
    },
    {
        "nama": "Tebak Sekolah dan Profesi",
        "jumlah_soal": 10,
        "komposisi": {"Mudah": 4, "Sedang": 4, "Sulit": 2},
        "batas_huruf": 17,
        "kata_min": 2,
        "kata_maks": 4,
        "bahasa_konten": "id",
        "kesulitan_diizinkan": ["Mudah", "Sedang", "Sulit"],
    },
    {
        "nama": "Tebak Teknologi dan Internet",
        "jumlah_soal": 10,
        "komposisi": {"Mudah": 4, "Sedang": 4, "Sulit": 2},
        "batas_huruf": 17,
        "kata_min": 2,
        "kata_maks": 4,
        "bahasa_konten": "id",
        "kesulitan_diizinkan": ["Mudah", "Sedang", "Sulit"],
    },
    {
        "nama": "Tebak Tempat dan Alam",
        "jumlah_soal": 10,
        "komposisi": {"Mudah": 4, "Sedang": 4, "Sulit": 2},
        "batas_huruf": 17,
        "kata_min": 2,
        "kata_maks": 4,
        "bahasa_konten": "id",
        "kesulitan_diizinkan": ["Mudah", "Sedang", "Sulit"],
    },
    {
        "nama": "Tebak Ungkapan Sehari-hari",
        "jumlah_soal": 10,
        "komposisi": {"Mudah": 4, "Sedang": 4, "Sulit": 2},
        "batas_huruf": 17,
        "kata_min": 2,
        "kata_maks": 4,
        "bahasa_konten": "id",
        "kesulitan_diizinkan": ["Mudah", "Sedang", "Sulit"],
    },
    {
        "nama": "Pilot ilustrasi objek · review privat",
        "jumlah_soal": 10,
        "komposisi": {"Mudah": 4, "Sedang": 4, "Sulit": 2},
        "batas_huruf": 17,
        "kata_min": 1,
        "kata_maks": 3,
        "bahasa_konten": "id",
        "kesulitan_diizinkan": ["Mudah", "Sedang", "Sulit"],
    },
    # --- Bahasa Inggris (EN) ---
    {
        "nama": "English - Beginner",
        "jumlah_soal": 10,
        "komposisi": {"Mudah": 4, "Sedang": 4, "Sulit": 2},
        "batas_huruf": 20,
        "kata_min": 2,
        "kata_maks": 5,
        "bahasa_konten": "en",
        "kesulitan_diizinkan": ["Mudah", "Sedang", "Sulit"],
    },
    # --- Bahasa Minangkabau (MIN) ---
    {
        "nama": "Minangkabau — Kata Sehari-hari",
        "jumlah_soal": 10,
        "komposisi": {"Mudah": 4, "Sedang": 4, "Sulit": 2},
        "batas_huruf": 17,
        "kata_min": 1,
        "kata_maks": 3,
        "bahasa_konten": "min",
        "kesulitan_diizinkan": ["Mudah", "Sedang", "Sulit"],
    },
]


def _ensure_schema_columns() -> None:
    """Tambahkan kolom baru pada database eksisting bila belum tersedia."""
    inspector = inspect(db.engine)
    if inspector.has_table("icons"):
        cols = {c["name"] for c in inspector.get_columns("icons")}
        if "kata_utama" not in cols:
            db.session.execute(
                text(
                    "ALTER TABLE icons ADD COLUMN kata_utama VARCHAR(100) NOT NULL DEFAULT ''"
                )
            )
        if "ambigu" not in cols:
            db.session.execute(
                text(
                    "ALTER TABLE icons ADD COLUMN ambigu BOOLEAN NOT NULL DEFAULT 0"
                )
            )
        if "lisensi_meta" not in cols:
            db.session.execute(
                text("ALTER TABLE icons ADD COLUMN lisensi_meta JSON")
            )
    if inspector.has_table("drafts"):
        cols = {c["name"] for c in inspector.get_columns("drafts")}
        if "warna_latar" not in cols:
            db.session.execute(
                text("ALTER TABLE drafts ADD COLUMN warna_latar VARCHAR(16)")
            )
        if "bab" not in cols:
            db.session.execute(
                text("ALTER TABLE drafts ADD COLUMN bab INTEGER NOT NULL DEFAULT 1")
            )
    if inspector.has_table("generation_jobs"):
        cols = {c["name"] for c in inspector.get_columns("generation_jobs")}
        if "llm_usage" not in cols:
            db.session.execute(
                text("ALTER TABLE generation_jobs ADD COLUMN llm_usage JSON")
            )
        if "jumlah_bab" not in cols:
            db.session.execute(
                text(
                    "ALTER TABLE generation_jobs ADD COLUMN jumlah_bab INTEGER NOT NULL DEFAULT 1"
                )
            )
        if "nama_volume" not in cols:
            db.session.execute(
                text(
                    "ALTER TABLE generation_jobs ADD COLUMN nama_volume VARCHAR(100) NOT NULL DEFAULT ''"
                )
            )
        if "jenis_konten" not in cols:
            db.session.execute(
                text(
                    "ALTER TABLE generation_jobs ADD COLUMN jenis_konten VARCHAR(32) NOT NULL DEFAULT 'paket_volume'"
                )
            )
        if "kategori_slug" not in cols:
            db.session.execute(
                text(
                    "ALTER TABLE generation_jobs ADD COLUMN kategori_slug VARCHAR(64) NOT NULL DEFAULT ''"
                )
            )
        if "lisensi_meta" not in cols:
            db.session.execute(
                text("ALTER TABLE generation_jobs ADD COLUMN lisensi_meta JSON")
            )
    db.session.commit()


def sync_puzzles_sql_bank(sql_path: Path | str | None = None) -> dict[str, int]:
    """Sinkronkan seluruh jawaban dari puzzles.sql ke tabel existing_questions (idempoten)."""
    path = Path(sql_path) if sql_path else Path(__file__).resolve().parents[2] / "puzzles.sql"
    if not path.exists():
        return {"diimpor": 0, "dilewati": 0, "total_sql": 0}

    extracted = extract_answers_from_sql_file(path)
    if not extracted:
        return {"diimpor": 0, "dilewati": 0, "total_sql": 0}

    existing_norms = {
        row[0] for row in db.session.query(ExistingQuestion.jawaban_norm).all()
    }
    imported = 0
    skipped = 0
    for item in extracted:
        norm = item["jawaban_norm"]
        if norm in existing_norms:
            skipped += 1
            continue
        db.session.add(
            ExistingQuestion(
                jawaban=item["jawaban"],
                jawaban_norm=norm,
                paket_id=None,
                sumber="puzzles_sql",
            )
        )
        existing_norms.add(norm)
        imported += 1

    if imported:
        db.session.commit()
    return {"diimpor": imported, "dilewati": skipped, "total_sql": len(extracted)}


def seed_all(app: Flask) -> dict[str, int]:
    """Buat seluruh tabel (jika belum ada) dan masukkan seed idempoten."""
    counts = {"users": 0, "packages": 0, "icons": 0, "settings": 0, "puzzles_sql": 0}

    with app.app_context():
        db.create_all()
        _ensure_schema_columns()

        # 1. Seed akun admin awal dari environment variable
        admin_username = app.config.get("ADMIN_USERNAME", "admin")
        admin_password = app.config.get("ADMIN_PASSWORD", "admin123")
        existing_admin = User.query.filter_by(username=admin_username).first()
        if not existing_admin:
            admin = User(username=admin_username)
            admin.set_password(admin_password)
            db.session.add(admin)
            counts["users"] += 1

        # 2. Seed daftar paket seri resmi (ID, EN, MIN)
        for pkg_data in DEFAULT_PACKAGES:
            if not Package.query.filter_by(nama=pkg_data["nama"]).first():
                db.session.add(Package(**pkg_data))
                counts["packages"] += 1

        # 3. Seed & sinkronkan pengaturan default (perbarui bobot_skor ke rumus baru bila masih skema lama)
        for kunci, nilai in DEFAULT_SETTINGS.items():
            existing_setting = db.session.get(Setting, kunci)
            if not existing_setting:
                db.session.add(Setting(kunci=kunci, nilai=nilai))
                counts["settings"] += 1
            elif kunci == "bobot_skor" and isinstance(existing_setting.nilai, dict):
                if "per_extra_cell" not in existing_setting.nilai:
                    existing_setting.nilai = nilai

        # 4. Seed katalog ikon (hanya tambahkan ikon baru / isi field kosong; JANGAN timpa editan user)
        existing_icons = {ic.kode_hex: ic for ic in Icon.query.all()}
        for icon_data in SEED_ICONS:
            existing_ic = existing_icons.get(icon_data["kode_hex"])
            if not existing_ic:
                db.session.add(Icon(**icon_data))
                counts["icons"] += 1
            else:
                if not existing_ic.kata_utama:
                    existing_ic.kata_utama = icon_data["kata_utama"]
                if not existing_ic.deskripsi_netral_en and icon_data.get("deskripsi_netral_en"):
                    existing_ic.deskripsi_netral_en = icon_data["deskripsi_netral_en"]

        db.session.commit()

        # 5. Sinkronisasi otomatis bank soal dari puzzles.sql (anti-duplikat)
        if app.config.get("AUTO_SYNC_PUZZLES_SQL", True):
            sql_file = app.config.get("PUZZLES_SQL_PATH")
            sync_res = sync_puzzles_sql_bank(sql_file)
            counts["puzzles_sql"] = sync_res["diimpor"]

    return counts


if __name__ == "__main__":
    from backend.app import create_app

    application = create_app()
    result = seed_all(application)
    print(f"Seed selesai: {result}")
