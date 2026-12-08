from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal


ElasticMode = Literal["auto", "strict", "off"]


@dataclass(frozen=True)
class Settings:
    elastic_mode: ElasticMode
    elasticsearch_url: str
    elasticsearch_username: str | None
    elasticsearch_password: str | None
    elasticsearch_api_key: str | None
    elastic_index_prefix: str
    kibana_url: str | None


def get_settings() -> Settings:
    return Settings(
        elastic_mode=_elastic_mode(os.getenv("LOGPULSE_ELASTIC_MODE", "auto")),
        elasticsearch_url=os.getenv("ELASTICSEARCH_URL", "http://localhost:9200"),
        elasticsearch_username=_optional(os.getenv("ELASTICSEARCH_USERNAME")),
        elasticsearch_password=_optional(os.getenv("ELASTICSEARCH_PASSWORD")),
        elasticsearch_api_key=_optional(os.getenv("ELASTICSEARCH_API_KEY")),
        elastic_index_prefix=os.getenv("LOGPULSE_ELASTIC_INDEX_PREFIX", "logpulse-logs"),
        kibana_url=_optional(os.getenv("KIBANA_URL", "http://localhost:5601")),
    )


def _elastic_mode(value: str) -> ElasticMode:
    normalized = value.strip().lower()
    if normalized in {"auto", "strict", "off"}:
        return normalized  # type: ignore[return-value]
    return "auto"


def _optional(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None
