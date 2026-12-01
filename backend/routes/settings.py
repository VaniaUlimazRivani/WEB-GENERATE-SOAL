"""Endpoint pengaturan sistem (/api/settings)."""

from __future__ import annotations

from copy import deepcopy

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from sqlalchemy.orm.attributes import flag_modified

from backend.extensions import db
from backend.models import Setting
from backend.services.generator_service import get_runtime_settings

settings_bp = Blueprint("settings", __name__, url_prefix="/api/settings")


@settings_bp.get("")
@jwt_required()
def get_settings():
    return jsonify({"settings": get_runtime_settings()}), 200


@settings_bp.patch("")
@jwt_required()
def update_settings():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict) or not data:
        return jsonify({"error": "Body JSON pengaturan tidak valid."}), 400

    for kunci, nilai in data.items():
        clean_val = deepcopy(nilai)
        row = db.session.get(Setting, str(kunci))
        if row:
            row.nilai = clean_val
            flag_modified(row, "nilai")
        else:
            db.session.add(Setting(kunci=str(kunci), nilai=clean_val))

    db.session.commit()
    return jsonify({"settings": get_runtime_settings()}), 200
