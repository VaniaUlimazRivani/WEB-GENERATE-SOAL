"""Factory pemilihan LLMProvider dari konfigurasi aplikasi."""

from __future__ import annotations

from typing import Mapping

from backend.services.llm.anthropic_client import AnthropicProvider
from backend.services.llm.base import LLMError, LLMProvider
from backend.services.llm.gemini_client import GeminiProvider
from backend.services.llm.mock_client import MockLLMProvider
from backend.services.llm.quota_tracker import get_ordered_candidate_models


def get_llm_provider(
    config: Mapping[str, object],
    *,
    preferred_model: str | None = None,
    allow_failover: bool = True,
) -> LLMProvider:
    provider_name = str(config.get("LLM_PROVIDER", "mock")).strip().lower()

    if provider_name == "mock":
        mock = MockLLMProvider()
        if preferred_model:
            mock.model_name = preferred_model.strip()
        return mock

    if provider_name == "anthropic":
        return AnthropicProvider(
            api_key=str(config.get("ANTHROPIC_API_KEY", "")),
            model=preferred_model or str(config.get("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")),
        )

    if provider_name == "gemini":
        ordered_models = get_ordered_candidate_models(config)
        if preferred_model:
            primary_model = preferred_model.strip()
            fallback_models = (
                [m for m in ordered_models if m != primary_model]
                if allow_failover
                else []
            )
        elif ordered_models:
            primary_model = ordered_models[0]
            fallback_models = ordered_models[1:]
        else:
            primary_model = str(config.get("GEMINI_MODEL", "gemini-3.1-flash-lite"))
            raw_fallbacks = config.get("GEMINI_FALLBACK_MODELS")
            fallback_models = (
                list(raw_fallbacks)
                if isinstance(raw_fallbacks, (list, tuple)) and raw_fallbacks
                else None
            )

        raw_illus = config.get("GEMINI_ILLUSTRATION_MODELS")
        illustration_models = (
            list(raw_illus)
            if isinstance(raw_illus, (list, tuple)) and raw_illus
            else None
        )
        return GeminiProvider(
            api_key=str(config.get("GEMINI_API_KEY", "")),
            model=primary_model,
            fallback_models=fallback_models,
            illustration_models=illustration_models,
            enable_native_image_gen=bool(config.get("GEMINI_IMAGE_GEN_ENABLED", False)),
            allow_failover=allow_failover,
        )

    raise LLMError(
        f"LLM_PROVIDER '{provider_name}' tidak dikenali. Pilih: mock, anthropic, atau gemini."
    )
