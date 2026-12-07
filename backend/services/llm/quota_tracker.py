"""Pelacak penggunaan token harian & manajemen multi-model failover Gemini."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping

from flask import has_app_context
from sqlalchemy.orm.attributes import flag_modified

from backend.extensions import db
from backend.models import Setting

MODEL_CHAIN_SETTING_KEY = "llm_model_chain"
TOKEN_USAGE_SETTING_KEY = "llm_token_usage_daily"

DEFAULT_GEMINI_MODEL_CHAIN: list[dict[str, Any]] = [
    {
        "model": "gemini-3.1-flash-lite",
        "label": "Gemini 3.1 Flash-Lite",
        "enabled": True,
        "daily_token_limit": 1_000_000,
        "daily_request_limit": 500,
        "notes": "Model utama cepat & hemat token",
    },
    {
        "model": "gemini-3.5-flash-lite",
        "label": "Gemini 3.5 Flash-Lite",
        "enabled": True,
        "daily_token_limit": 1_000_000,
        "daily_request_limit": 500,
        "notes": "Cadangan 1 otomatis bila model utama habis",
    },
    {
        "model": "gemini-2.5-flash-lite",
        "label": "Gemini 2.5 Flash-Lite",
        "enabled": True,
        "daily_token_limit": 1_000_000,
        "daily_request_limit": 500,
        "notes": "Cadangan 2 stabil untuk kuota harian ekstra",
    },
    {
        "model": "gemini-3.5-flash",
        "label": "Gemini 3.5 Flash",
        "enabled": True,
        "daily_token_limit": 1_000_000,
        "daily_request_limit": 250,
        "notes": "Cadangan 3 pintar (unggul untuk soal sulit & kartun AI)",
    },
    {
        "model": "gemini-3.6-flash",
        "label": "Gemini 3.6 Flash",
        "enabled": True,
        "daily_token_limit": 1_000_000,
        "daily_request_limit": 250,
        "notes": "Cadangan 4 generasi baru",
    },
    {
        "model": "gemini-flash-lite-latest",
        "label": "Gemini Flash-Lite Latest",
        "enabled": True,
        "daily_token_limit": 1_000_000,
        "daily_request_limit": 500,
        "notes": "Cadangan 5 alias terbaru",
    },
]


def _today_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(str(ts))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _read_setting(key: str, default: Any) -> Any:
    if not has_app_context():
        return deepcopy(default)
    try:
        row = db.session.get(Setting, key)
        if row is None or row.nilai is None:
            return deepcopy(default)
        return deepcopy(row.nilai)
    except Exception:
        return deepcopy(default)


def _write_setting(key: str, value: Any) -> None:
    if not has_app_context():
        return
    try:
        clean_val = deepcopy(value)
        row = db.session.get(Setting, key)
        if row is not None:
            row.nilai = clean_val
            flag_modified(row, "nilai")
        else:
            db.session.add(Setting(kunci=key, nilai=clean_val))
        db.session.commit()
    except Exception:
        db.session.rollback()


def get_model_chain(config: Mapping[str, object] | None = None) -> list[dict[str, Any]]:
    """Ambil daftar urutan multi-model Gemini dari DB (atau default bila belum diatur)."""
    stored = _read_setting(MODEL_CHAIN_SETTING_KEY, None)
    if isinstance(stored, list) and stored:
        normalized: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in stored:
            if not isinstance(item, dict):
                continue
            model_id = str(item.get("model", "")).strip()
            if not model_id or model_id in seen:
                continue
            seen.add(model_id)
            normalized.append(
                {
                    "model": model_id,
                    "label": str(item.get("label") or model_id).strip(),
                    "enabled": bool(item.get("enabled", True)),
                    "daily_token_limit": max(
                        10_000, int(item.get("daily_token_limit") or 1_000_000)
                    ),
                    "daily_request_limit": max(
                        10, int(item.get("daily_request_limit") or 500)
                    ),
                    "notes": str(item.get("notes") or "").strip(),
                }
            )
        if normalized:
            return normalized

    chain = deepcopy(DEFAULT_GEMINI_MODEL_CHAIN)
    # Jika GEMINI_MODEL di .env berbeda, tempatkan di urutan pertama
    env_model = str((config or {}).get("GEMINI_MODEL", "") or "").strip()
    if env_model:
        idx = next((i for i, m in enumerate(chain) if m["model"] == env_model), -1)
        if idx > 0:
            picked = chain.pop(idx)
            chain.insert(0, picked)
        elif idx == -1:
            chain.insert(
                0,
                {
                    "model": env_model,
                    "label": env_model,
                    "enabled": True,
                    "daily_token_limit": 1_000_000,
                    "daily_request_limit": 500,
                    "notes": "Model utama dari konfigurasi .env",
                },
            )
    return chain


def save_model_chain(chain: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Simpan konfigurasi urutan, status aktif, dan batas kuota multi-model ke DB."""
    cleaned: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in chain:
        model_id = str(item.get("model", "")).strip()
        if not model_id or model_id in seen:
            continue
        seen.add(model_id)
        cleaned.append(
            {
                "model": model_id,
                "label": str(item.get("label") or model_id).strip(),
                "enabled": bool(item.get("enabled", True)),
                "daily_token_limit": max(
                    10_000, int(item.get("daily_token_limit") or 1_000_000)
                ),
                "daily_request_limit": max(
                    10, int(item.get("daily_request_limit") or 500)
                ),
                "notes": str(item.get("notes") or "").strip(),
            }
        )
    if not cleaned:
        cleaned = deepcopy(DEFAULT_GEMINI_MODEL_CHAIN)
    _write_setting(MODEL_CHAIN_SETTING_KEY, cleaned)
    return cleaned


def _get_daily_usage_doc() -> dict[str, Any]:
    today = _today_str()
    doc = _read_setting(TOKEN_USAGE_SETTING_KEY, None)
    if not isinstance(doc, dict) or doc.get("date") != today:
        return {"date": today, "models": {}, "failover_events": []}
    doc.setdefault("models", {})
    doc.setdefault("failover_events", [])
    return doc


def _ensure_model_entry(doc: dict[str, Any], model_id: str) -> dict[str, Any]:
    models = doc.setdefault("models", {})
    if model_id not in models or not isinstance(models[model_id], dict):
        models[model_id] = {
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
            "requests": 0,
            "exhausted_until": None,
            "last_error": None,
            "last_used_at": None,
        }
    return models[model_id]


def record_model_usage(
    model_id: str, *, input_tokens: int, output_tokens: int
) -> None:
    """Catat pemakaian token aktual suatu model pada hari ini."""
    clean_model = (model_id or "").strip()
    if not clean_model:
        return
    doc = _get_daily_usage_doc()
    entry = _ensure_model_entry(doc, clean_model)
    in_tok = max(0, int(input_tokens or 0))
    out_tok = max(0, int(output_tokens or 0))
    entry["input_tokens"] = int(entry.get("input_tokens", 0)) + in_tok
    entry["output_tokens"] = int(entry.get("output_tokens", 0)) + out_tok
    entry["total_tokens"] = int(entry.get("total_tokens", 0)) + in_tok + out_tok
    entry["requests"] = int(entry.get("requests", 0)) + 1
    entry["last_used_at"] = _now_iso()
    entry["last_error"] = None
    entry["exhausted_until"] = None
    _write_setting(TOKEN_USAGE_SETTING_KEY, doc)


def mark_model_exhausted(
    model_id: str,
    *,
    reason: str = "Kuota habis (HTTP 429)",
    cooldown_minutes: int = 60,
    next_model: str | None = None,
) -> None:
    """Tandai model sebagai kuota habis sementara agar panggilan berikutnya otomatis lanjut ke model cadangan."""
    clean_model = (model_id or "").strip()
    if not clean_model:
        return
    doc = _get_daily_usage_doc()
    entry = _ensure_model_entry(doc, clean_model)
    until = datetime.now(timezone.utc) + timedelta(minutes=max(1, cooldown_minutes))
    entry["exhausted_until"] = until.isoformat()
    entry["last_error"] = str(reason or "Kuota habis")[:240]

    events = list(doc.get("failover_events") or [])
    events.insert(
        0,
        {
            "timestamp": _now_iso(),
            "from_model": clean_model,
            "to_model": next_model or "",
            "reason": str(reason or "Kuota habis")[:180],
        },
    )
    doc["failover_events"] = events[:20]
    _write_setting(TOKEN_USAGE_SETTING_KEY, doc)


def record_failover_event(from_model: str, to_model: str, reason: str) -> None:
    doc = _get_daily_usage_doc()
    events = list(doc.get("failover_events") or [])
    events.insert(
        0,
        {
            "timestamp": _now_iso(),
            "from_model": from_model,
            "to_model": to_model,
            "reason": str(reason or "Failover")[:180],
        },
    )
    doc["failover_events"] = events[:20]
    _write_setting(TOKEN_USAGE_SETTING_KEY, doc)


def reset_daily_quota(model_id: str | None = None) -> dict[str, Any]:
    """Reset catatan pemakaian token & status kuota habis untuk 1 model atau semua model."""
    doc = _get_daily_usage_doc()
    if model_id:
        clean = model_id.strip()
        if clean in doc.get("models", {}):
            del doc["models"][clean]
    else:
        doc = {"date": _today_str(), "models": {}, "failover_events": []}
    _write_setting(TOKEN_USAGE_SETTING_KEY, doc)
    return doc


def is_model_exhausted(
    model_id: str, config: Mapping[str, object] | None = None
) -> bool:
    """Cek apakah model sedang habis kuota (baik karena 429 cooldown maupun batas token/request harian)."""
    clean = (model_id or "").strip()
    if not clean:
        return False
    doc = _get_daily_usage_doc()
    entry = (doc.get("models") or {}).get(clean) or {}
    until_dt = _parse_iso(entry.get("exhausted_until"))
    if until_dt and until_dt > datetime.now(timezone.utc):
        return True

    chain = get_model_chain(config)
    meta = next((m for m in chain if m["model"] == clean), None)
    if meta:
        if int(entry.get("total_tokens", 0)) >= int(meta["daily_token_limit"]):
            return True
        if int(entry.get("requests", 0)) >= int(meta["daily_request_limit"]):
            return True
    return False


def get_ordered_candidate_models(
    config: Mapping[str, object] | None = None,
) -> list[str]:
    """Kembalikan daftar model Gemini aktif terurut: model belum habis kuota didahulukan, lalu cadangan."""
    chain = get_model_chain(config)
    available: list[str] = []
    exhausted: list[str] = []
    for item in chain:
        if not item.get("enabled", True):
            continue
        mid = item["model"]
        if is_model_exhausted(mid, config):
            exhausted.append(mid)
        else:
            available.append(mid)

    # Tambahkan fallback dari .env bila ada yang belum masuk chain
    raw_env_fb = (config or {}).get("GEMINI_FALLBACK_MODELS")
    if isinstance(raw_env_fb, (list, tuple)):
        for m in raw_env_fb:
            clean = str(m).strip()
            if clean and clean not in available and clean not in exhausted:
                available.append(clean)

    # Tetap taruh model exhausted di paling akhir sebagai upaya terakhir bila semua habis
    return available + exhausted


def get_quota_snapshot(config: Mapping[str, object] | None = None) -> dict[str, Any]:
    """Ringkasan lengkap penggunaan token, sisa kuota per model, dan model yang sedang aktif."""
    chain = get_model_chain(config)
    doc = _get_daily_usage_doc()
    usage_map = doc.get("models") or {}
    now_utc = datetime.now(timezone.utc)

    active_model: str | None = None
    models_summary: list[dict[str, Any]] = []

    total_used = 0
    total_limit = 0
    total_requests = 0

    for idx, cfg in enumerate(chain, start=1):
        mid = cfg["model"]
        enabled = bool(cfg.get("enabled", True))
        token_limit = int(cfg.get("daily_token_limit", 1_000_000))
        req_limit = int(cfg.get("daily_request_limit", 500))

        u = usage_map.get(mid) or {}
        in_tok = int(u.get("input_tokens", 0) or 0)
        out_tok = int(u.get("output_tokens", 0) or 0)
        used_tok = int(u.get("total_tokens", 0) or 0)
        reqs = int(u.get("requests", 0) or 0)

        until_dt = _parse_iso(u.get("exhausted_until"))
        in_cooldown = bool(until_dt and until_dt > now_utc)
        tok_remaining = max(0, token_limit - used_tok)
        req_remaining = max(0, req_limit - reqs)
        remaining_pct = round((tok_remaining / token_limit) * 100.0, 2) if token_limit > 0 else 0.0
        if in_cooldown:
            remaining_pct = 0.0
            tok_remaining = 0

        exhausted = in_cooldown or used_tok >= token_limit or reqs >= req_limit

        if not enabled:
            status = "nonaktif"
        elif exhausted:
            status = "kuota_habis"
        elif active_model is None:
            active_model = mid
            status = "hampir_habis" if remaining_pct <= 15.0 else "aktif"
        else:
            status = "hampir_habis" if remaining_pct <= 15.0 else "cadangan"

        if enabled:
            total_used += used_tok
            total_limit += token_limit
            total_requests += reqs

        models_summary.append(
            {
                "priority": idx,
                "model": mid,
                "label": cfg.get("label") or mid,
                "enabled": enabled,
                "notes": cfg.get("notes") or "",
                "status": status,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "total_tokens": used_tok,
                "daily_token_limit": token_limit,
                "tokens_remaining": tok_remaining,
                "remaining_pct": remaining_pct,
                "requests": reqs,
                "daily_request_limit": req_limit,
                "requests_remaining": req_remaining,
                "exhausted_until": u.get("exhausted_until"),
                "last_error": u.get("last_error"),
                "last_used_at": u.get("last_used_at"),
            }
        )

    total_remaining = max(0, total_limit - total_used)
    total_remaining_pct = (
        round((total_remaining / total_limit) * 100.0, 2) if total_limit > 0 else 0.0
    )

    provider_name = str((config or {}).get("LLM_PROVIDER", "gemini")).strip().lower()
    return {
        "date": doc.get("date") or _today_str(),
        "provider": provider_name,
        "active_model": active_model or (chain[0]["model"] if chain else "gemini-3.1-flash-lite"),
        "total_tokens_used": total_used,
        "total_tokens_limit": total_limit,
        "total_tokens_remaining": total_remaining,
        "total_remaining_pct": total_remaining_pct,
        "total_requests_today": total_requests,
        "models": models_summary,
        "failover_events": list(doc.get("failover_events") or [])[:15],
    }
