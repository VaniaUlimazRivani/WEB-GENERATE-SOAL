"""Implementasi penuh LLMProvider untuk Google Gemini (mendukung Free Tier Google AI Studio)."""

from __future__ import annotations

import base64
import io
import logging
import time
from typing import Any

import requests
from PIL import Image

from backend.core.image_renderer import remove_solid_white_background
from backend.services.llm.base import LLMError, LLMProvider
from backend.services.llm.quota_tracker import (
    mark_model_exhausted,
    record_failover_event,
    record_model_usage,
)

logger = logging.getLogger(__name__)


class GeminiProvider(LLMProvider):
    """Provider Google Gemini memakai GEMINI_API_KEY dari environment variable.

    Menggunakan SDK resmi `google-genai` bila terpasang; bila tidak, langsung
    memanggil endpoint REST resmi Gemini (`generativelanguage.googleapis.com`)
    dengan `responseMimeType="application/json"`.

    Dilengkapi retry otomatis pada gangguan sementara (HTTP 429/500/502/503/504)
    serta fallback otomatis ke model Gemini Flash lain bila model utama sedang
    padat (503 UNAVAILABLE) atau tidak tersedia (404).
    """

    provider_name = "gemini"
    API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
    DEFAULT_FALLBACK_MODELS = (
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash-lite",
        "gemini-2.5-flash",
        "gemini-flash-lite-latest",
    )
    DEFAULT_ILLUSTRATION_MODELS = (
        "gemini-3.5-flash",
        "gemini-3.6-flash",
        "gemini-3.8-flash",
        "gemini-3.1-flash-lite",
        "gemini-3.5-flash-lite",
        "gemini-2.5-flash-lite",
    )
    DEFAULT_IMAGE_GEN_MODELS = (
        "gemini-3.1-flash-image",
        "gemini-2.5-flash-image",
        "gemini-3.1-flash-lite-image",
    )
    RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
    FALLBACK_STATUS_CODES = {404, 429, 500, 502, 503, 504}

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-3.1-flash-lite",
        timeout: int = 60,
        fallback_models: list[str] | tuple[str, ...] | None = None,
        illustration_models: list[str] | tuple[str, ...] | None = None,
        enable_native_image_gen: bool = False,
        allow_failover: bool = True,
    ) -> None:
        super().__init__()
        if not api_key:
            raise LLMError(
                "GEMINI_API_KEY belum diatur. Dapatkan kunci gratis di Google AI Studio "
                "(https://aistudio.google.com/apikey) lalu simpan di .env."
            )
        self.api_key = api_key
        self.model = model
        self.model_name = model
        self.timeout = timeout
        self.enable_native_image_gen = bool(enable_native_image_gen)
        self.allow_failover = bool(allow_failover)
        candidates = (
            list(fallback_models)
            if fallback_models is not None
            else list(self.DEFAULT_FALLBACK_MODELS)
        )
        self.candidate_models: list[str] = []
        if self.allow_failover:
            for candidate in [model, *candidates]:
                clean = candidate.strip()
                if clean and clean not in self.candidate_models:
                    self.candidate_models.append(clean)
        else:
            self.candidate_models = [model.strip()]

        illus_source = (
            list(illustration_models)
            if illustration_models is not None
            else list(self.DEFAULT_ILLUSTRATION_MODELS)
        )
        self.illustration_models: list[str] = []
        if self.allow_failover:
            for candidate in [*illus_source, *self.candidate_models]:
                clean = candidate.strip()
                if clean and clean not in self.illustration_models:
                    self.illustration_models.append(clean)
        else:
            self.illustration_models = [model.strip()]

    def _generate_raster_cartoon_png(
        self,
        *,
        subject: str,
        style_note: str = "",
    ) -> tuple[bytes, str] | None:
        """Gunakan model Gemini Image Generation native bila diaktifkan dan tersedia kuota."""
        if not self.enable_native_image_gen:
            return None

        style_extra = f", {style_note}" if style_note else ""
        prompt = (
            f"Cute 2D cartoon animation illustration of {subject}{style_extra}, "
            "expressive playful children's game art style like Tebak Gambar, vibrant natural colors, "
            "clean bold dark outline, cel-shading with glossy highlights, single centered object, "
            "isolated on a completely flat pure solid white #FFFFFF background, "
            "no text, no letters, no watermark, no background scenery, square composition."
        )
        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE"]},
        }
        for active_model in self.DEFAULT_IMAGE_GEN_MODELS:
            url = f"{self.API_BASE}/{active_model}:generateContent"
            try:
                resp = requests.post(
                    url, headers=headers, json=payload, timeout=max(self.timeout, 75)
                )
            except requests.RequestException as exc:
                logger.warning("Gemini image model %s gagal diakses: %s", active_model, exc)
                continue

            if not resp.ok:
                logger.warning(
                    "Gemini image model %s mengembalikan HTTP %d; fallback ke kartun vektor AI.",
                    active_model,
                    resp.status_code,
                )
                continue

            body = resp.json()
            candidates = body.get("candidates") or []
            if not candidates:
                continue
            parts = (candidates[0].get("content") or {}).get("parts") or []
            for part in parts:
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and inline.get("data"):
                    try:
                        raw = base64.b64decode(inline["data"])
                        img = Image.open(io.BytesIO(raw)).convert("RGBA")
                        transparent = remove_solid_white_background(img)
                        out_buf = io.BytesIO()
                        transparent.save(out_buf, format="PNG", optimize=True)
                        return out_buf.getvalue(), active_model
                    except Exception as exc:
                        logger.warning("Gagal memproses PNG dari %s: %s", active_model, exc)
        return None

    def _complete_json(
        self, system_prompt: str, user_prompt: str, context: dict[str, Any]
    ) -> str:
        prefer_illus = bool(context.get("prefer_illustration_model"))
        active_candidates = (
            self.illustration_models if prefer_illus else self.candidate_models
        )
        temperature = 0.45 if prefer_illus else 0.7
        thinking_budget = 1024 if prefer_illus else 0
        req_timeout = max(self.timeout, 90) if prefer_illus else self.timeout

        # 1. Prioritas: gunakan SDK resmi `google-genai` bila terpasang
        try:
            from google import genai  # type: ignore
            from google.genai import types  # type: ignore

            client = genai.Client(api_key=self.api_key)
            sdk_last_exc: Exception | None = None
            for active_model in active_candidates:
                for retry in range(2):
                    try:
                        response = client.models.generate_content(
                            model=active_model,
                            contents=user_prompt,
                            config=types.GenerateContentConfig(
                                system_instruction=system_prompt,
                                response_mime_type="application/json",
                                temperature=temperature,
                            ),
                        )
                        self.model_name = active_model
                        usage = getattr(response, "usage_metadata", None)
                        if usage:
                            self._record_usage(
                                getattr(usage, "prompt_token_count", 0) or 0,
                                getattr(usage, "candidates_token_count", 0) or 0,
                            )
                        text = getattr(response, "text", None) or ""
                        return text.strip()
                    except Exception as exc:
                        sdk_last_exc = exc
                        msg = str(exc)
                        is_transient = any(
                            code in msg
                            for code in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "404", "NOT_FOUND")
                        )
                        if not is_transient:
                            raise LLMError(f"Pemanggilan Google Gemini SDK gagal: {exc}") from exc
                        if retry == 0 and ("503" in msg or "429" in msg):
                            time.sleep(2)
                            continue
                        logger.warning(
                            "Gemini SDK model %s sementara gagal (%s); mencoba model cadangan...",
                            active_model,
                            msg[:120],
                        )
                        break
            raise LLMError(f"Pemanggilan Google Gemini SDK gagal: {sdk_last_exc}") from sdk_last_exc
        except ImportError:
            pass

        # 2. Fallback: endpoint REST resmi Gemini API (tanpa dependensi SDK tambahan)
        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }
        base_payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": temperature,
                "thinkingConfig": {"thinkingBudget": thinking_budget},
            },
        }

        last_error_msg: str | None = None
        last_exc: Exception | None = None

        for idx, active_model in enumerate(active_candidates):
            url = f"{self.API_BASE}/{active_model}:generateContent"
            use_thinking_config = True
            max_retries = 2 if idx == 0 else 1

            for retry in range(max_retries):
                payload = {
                    **base_payload,
                    "generationConfig": {
                        "responseMimeType": "application/json",
                        "temperature": temperature,
                        **(
                            {"thinkingConfig": {"thinkingBudget": thinking_budget}}
                            if use_thinking_config
                            else {}
                        ),
                    },
                }
                try:
                    resp = requests.post(
                        url, headers=headers, json=payload, timeout=req_timeout
                    )
                except requests.RequestException as exc:
                    last_exc = exc
                    last_error_msg = f"Pemanggilan Gemini REST API gagal ({active_model}): {exc}"
                    if retry + 1 < max_retries:
                        time.sleep(2)
                        continue
                    logger.warning(
                        "Koneksi Gemini %s gagal (%s); mencoba model cadangan...",
                        active_model,
                        exc,
                    )
                    break

                if resp.status_code == 400 and use_thinking_config:
                    use_thinking_config = False
                    try:
                        resp = requests.post(
                            url,
                            headers=headers,
                            json={
                                **base_payload,
                                "generationConfig": {
                                    "responseMimeType": "application/json",
                                    "temperature": temperature,
                                },
                            },
                            timeout=req_timeout,
                        )
                    except requests.RequestException as exc:
                        last_exc = exc
                        last_error_msg = f"Pemanggilan Gemini REST API gagal ({active_model}): {exc}"
                        break

                if resp.status_code in self.RETRYABLE_STATUS_CODES:
                    detail = resp.text[:300]
                    last_error_msg = (
                        f"Gemini API ({active_model}) mengembalikan HTTP {resp.status_code}: {detail}"
                    )
                    next_model = (
                        active_candidates[idx + 1]
                        if idx + 1 < len(active_candidates)
                        else None
                    )
                    # Jika 429 (kuota/rate limit habis), tandai model & langsung lanjut ke model Gemini berikutnya
                    if resp.status_code == 429:
                        mark_model_exhausted(
                            active_model,
                            reason=f"HTTP 429 Kuota/Rate-limit habis: {detail[:120]}",
                            cooldown_minutes=60,
                            next_model=next_model,
                        )
                        logger.warning(
                            "Kuota Gemini %s habis (HTTP 429); otomatis beralih ke %s...",
                            active_model,
                            next_model or "(tidak ada cadangan)",
                        )
                        break

                    if retry + 1 < max_retries:
                        wait_sec = 2 * (retry + 1)
                        logger.warning(
                            "Gemini %s sementara sibuk (HTTP %d), mencoba ulang dalam %d detik...",
                            active_model,
                            resp.status_code,
                            wait_sec,
                        )
                        time.sleep(wait_sec)
                        continue
                    if next_model:
                        record_failover_event(
                            active_model,
                            next_model,
                            f"HTTP {resp.status_code} sementara tidak tersedia",
                        )
                    logger.warning(
                        "Gemini %s masih mengembalikan HTTP %d; beralih ke model cadangan...",
                        active_model,
                        resp.status_code,
                    )
                    break

                if resp.status_code == 404:
                    detail = resp.text[:300]
                    last_error_msg = (
                        f"Gemini API ({active_model}) mengembalikan HTTP 404: {detail}"
                    )
                    next_model = (
                        active_candidates[idx + 1]
                        if idx + 1 < len(active_candidates)
                        else None
                    )
                    if next_model:
                        record_failover_event(active_model, next_model, "HTTP 404 model tidak tersedia")
                    logger.warning(
                        "Model Gemini %s tidak tersedia (404); beralih ke model cadangan...",
                        active_model,
                    )
                    break

                if resp.status_code >= 400:
                    detail = resp.text[:300]
                    raise LLMError(
                        f"Gemini API mengembalikan HTTP {resp.status_code}: {detail}"
                    )

                body = resp.json()
                self.model_name = active_model
                usage = body.get("usageMetadata") or {}
                in_tok = int(usage.get("promptTokenCount", 0) or 0)
                out_tok = int(usage.get("candidatesTokenCount", 0) or 0)
                self._record_usage(in_tok, out_tok)
                record_model_usage(
                    active_model, input_tokens=in_tok, output_tokens=out_tok
                )
                candidates = body.get("candidates") or []
                if not candidates:
                    raise LLMError("Respons Gemini tidak berisi kandidat teks.")
                parts = (candidates[0].get("content") or {}).get("parts") or []
                return "\n".join(str(p.get("text", "")) for p in parts).strip()

        if last_error_msg:
            raise LLMError(last_error_msg)
        raise LLMError(f"Pemanggilan Gemini REST API gagal: {last_exc}") from last_exc
