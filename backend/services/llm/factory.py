"""Factory pemilihan LLMProvider dari konfigurasi aplikasi."""

from __future__ import annotations

from typing import Mapping

from backend.services.llm.anthropic_client import AnthropicProvider
from backend.services.llm.base import LLMError, LLMProvider
from backend.services.llm.gemini_client import GeminiProvider
from backend.services.llm.mock_client import MockLLMProvider


def get_llm_provider(config: Mapping[str, object]) -> LLMProvider:
    provider_name = str(config.get("LLM_PROVIDER", "mock")).strip().lower()

    if provider_name == "mock":
        return MockLLMProvider()

    if provider_name == "anthropic":
        return AnthropicProvider(
            api_key=str(config.get("ANTHROPIC_API_KEY", "")),
            model=str(config.get("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")),
        )

    if provider_name == "gemini":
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
            model=str(config.get("GEMINI_MODEL", "gemini-3.1-flash-lite")),
            fallback_models=fallback_models,
            illustration_models=illustration_models,
            enable_native_image_gen=bool(config.get("GEMINI_IMAGE_GEN_ENABLED", False)),
        )

    raise LLMError(
        f"LLM_PROVIDER '{provider_name}' tidak dikenali. Pilih: mock, anthropic, atau gemini."
    )
