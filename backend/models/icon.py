"""Model tabel icons untuk katalog ikon Twemoji (dengan kata_utama dan tanda ambigu)."""

from __future__ import annotations

from backend.extensions import db


class Icon(db.Model):
    __tablename__ = "icons"

    id = db.Column(db.Integer, primary_key=True)
    kode_hex = db.Column(db.String(64), unique=True, nullable=False, index=True)
    nama_id = db.Column(db.String(100), nullable=False, index=True)
    kata_utama = db.Column(db.String(100), nullable=False, default="", index=True)
    ambigu = db.Column(db.Boolean, nullable=False, default=False)
    sinonim = db.Column(db.JSON, nullable=False, default=list)
    nama_en = db.Column(db.String(100), nullable=False, default="")
    deskripsi_netral = db.Column(db.Text, nullable=False)
    deskripsi_netral_en = db.Column(db.Text, nullable=False, default="")
    tag = db.Column(db.JSON, nullable=False, default=list)
    lisensi_meta = db.Column(db.JSON, nullable=True)

    def to_dict(self) -> dict:
        kata_utama = (self.kata_utama or self.nama_id or "").strip().lower()
        return {
            "id": self.id,
            "kode_hex": self.kode_hex,
            "nama_id": self.nama_id,
            "kata_utama": kata_utama,
            "ambigu": bool(self.ambigu),
            "sinonim": self.sinonim or [],
            "nama_en": self.nama_en,
            "deskripsi_netral": self.deskripsi_netral,
            "deskripsi_netral_en": self.deskripsi_netral_en,
            "tag": self.tag or [],
            "lisensi_meta": self.lisensi_meta,
        }
