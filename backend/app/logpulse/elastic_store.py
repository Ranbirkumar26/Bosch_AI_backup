from __future__ import annotations

import hashlib
import re
from typing import Any

from backend.app.logpulse.config import Settings, get_settings
from backend.app.logpulse.schemas import (
    DatasetRecord,
    ElasticStatus,
    EvaluationResponse,
    Evidence,
    ParsedLogLine,
    ProductionTool,
)

try:
    from elasticsearch import ApiError, Elasticsearch, helpers
except ImportError:  # pragma: no cover - exercised when optional dependency is absent.
    ApiError = Exception  # type: ignore[assignment]
    Elasticsearch = None  # type: ignore[assignment]
    helpers = None  # type: ignore[assignment]


PIPELINE_NAME = "logpulse_parse_mask_v1"
TEMPLATE_NAME = "logpulse_logs_v1"
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
HEX_RE = re.compile(r"\b[0-9a-fA-F]{16,}\b")


class ElasticUnavailable(RuntimeError):
    pass


class ElasticLogStore:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._client: Any | None = None

    @property
    def enabled(self) -> bool:
        return self.settings.elastic_mode != "off"

    @property
    def strict(self) -> bool:
        return self.settings.elastic_mode == "strict"

    def status(self) -> ElasticStatus:
        if not self.enabled:
            return ElasticStatus(
                mode=self.settings.elastic_mode,
                enabled=False,
                available=False,
                url=self.settings.elasticsearch_url,
                kibanaUrl=self.settings.kibana_url,
                indexPrefix=self.settings.elastic_index_prefix,
                message="Elastic mode is off.",
                toolchain=self._toolchain(False),
            )
        if Elasticsearch is None:
            return ElasticStatus(
                mode=self.settings.elastic_mode,
                enabled=True,
                available=False,
                url=self.settings.elasticsearch_url,
                kibanaUrl=self.settings.kibana_url,
                indexPrefix=self.settings.elastic_index_prefix,
                message="Python elasticsearch package is not installed.",
                toolchain=self._toolchain(False),
            )
        try:
            client = self._get_client()
            available = bool(client.ping())
            index_count, document_count = self._index_stats(client) if available else (0, 0)
            return ElasticStatus(
                mode=self.settings.elastic_mode,
                enabled=True,
                available=available,
                url=self.settings.elasticsearch_url,
                kibanaUrl=self.settings.kibana_url,
                indexPrefix=self.settings.elastic_index_prefix,
                indexCount=index_count,
                documentCount=document_count,
                message="Elasticsearch is connected." if available else "Elasticsearch did not answer ping.",
                toolchain=self._toolchain(available),
            )
        except Exception as exc:
            return ElasticStatus(
                mode=self.settings.elastic_mode,
                enabled=True,
                available=False,
                url=self.settings.elasticsearch_url,
                kibanaUrl=self.settings.kibana_url,
                indexPrefix=self.settings.elastic_index_prefix,
                message=f"Elasticsearch unavailable: {exc.__class__.__name__}.",
                toolchain=self._toolchain(False),
            )

    def index_dataset(self, dataset: DatasetRecord, lines: list[ParsedLogLine]) -> str | None:
        if not self.enabled:
            return None
        if not self._available():
            if self.strict:
                raise ElasticUnavailable("Elasticsearch is required but unavailable.")
            return None
        client = self._get_client()
        index_name = self.index_name(dataset.id)
        try:
            self._ensure_setup(client)
            actions = [
                {
                    "_op_type": "index",
                    "_index": index_name,
                    "_id": self.document_id(dataset.id, line.original_line_no),
                    "_source": self._document(dataset, line),
                }
                for line in lines
            ]
            if actions and helpers is not None:
                helpers.bulk(client, actions, pipeline=PIPELINE_NAME, refresh=True, request_timeout=30)
        except Exception as exc:
            if self.strict:
                raise ElasticUnavailable(f"Elasticsearch indexing failed: {exc.__class__.__name__}.") from exc
            return None
        return index_name

    def fetch_lines(self, dataset_id: str, limit: int = 10_000) -> list[ParsedLogLine]:
        if not self.enabled or not self._available():
            if self.strict:
                raise ElasticUnavailable("Elasticsearch is required but unavailable.")
            return []
        client = self._get_client()
        try:
            response = client.search(
                index=self.index_name(dataset_id),
                query={"term": {"datasetId": dataset_id}},
                sort=[{"lineNo": {"order": "asc"}}],
                size=limit,
            )
        except Exception as exc:
            if self.strict:
                raise ElasticUnavailable(f"Elasticsearch read failed: {exc.__class__.__name__}.") from exc
            return []
        return [_line_from_source(hit["_source"]) for hit in response.get("hits", {}).get("hits", [])]

    def annotate_evaluation(self, response: EvaluationResponse) -> EvaluationResponse:
        if not self.enabled or not self._available():
            return response
        explain_by_id: dict[str, str] = {}
        updated_evidence: list[Evidence] = []
        for idx, evidence in enumerate(response.evidence):
            elastic_explain = self._explain_evidence(response.dataset.id, evidence) if idx < 25 else None
            if elastic_explain:
                explain_by_id[evidence.id] = elastic_explain
                updated_evidence.append(evidence.model_copy(update={"elasticExplain": elastic_explain}))
            else:
                updated_evidence.append(evidence)

        updated_findings = []
        for finding in response.findings:
            primary_explain = next(
                (explain_by_id[evidence_id] for evidence_id in finding.primaryEvidence if evidence_id in explain_by_id),
                None,
            )
            updated_findings.append(
                finding.model_copy(
                    update={
                        "elasticExplain": primary_explain,
                        "how": f"{finding.how} Elasticsearch stored the source log lines and supplied cited evidence retrieval.",
                    }
                )
            )

        return response.model_copy(update={"evidence": updated_evidence, "findings": updated_findings})

    def index_name(self, dataset_id: str) -> str:
        safe_dataset = re.sub(r"[^a-z0-9-]+", "-", dataset_id.lower()).strip("-")
        return f"{self.settings.elastic_index_prefix}-{safe_dataset}"

    @staticmethod
    def document_id(dataset_id: str, line_no: int) -> str:
        return f"{dataset_id}:{line_no}"

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        if Elasticsearch is None:
            raise ElasticUnavailable("Python elasticsearch package is not installed.")
        kwargs: dict[str, Any] = {"request_timeout": 5}
        if self.settings.elasticsearch_api_key:
            kwargs["api_key"] = self.settings.elasticsearch_api_key
        elif self.settings.elasticsearch_username and self.settings.elasticsearch_password:
            kwargs["basic_auth"] = (
                self.settings.elasticsearch_username,
                self.settings.elasticsearch_password,
            )
        self._client = Elasticsearch(self.settings.elasticsearch_url, **kwargs)
        return self._client

    def _available(self) -> bool:
        if not self.enabled or Elasticsearch is None:
            return False
        try:
            return bool(self._get_client().ping())
        except Exception:
            return False

    def _ensure_setup(self, client: Any) -> None:
        client.ingest.put_pipeline(
            id=PIPELINE_NAME,
            description="LogPulse masking and enrichment pipeline for indexed log evidence.",
            processors=[
                {"set": {"field": "elasticPipeline", "value": PIPELINE_NAME}},
                {"set": {"field": "storageBackend", "value": "elasticsearch"}},
            ],
        )
        client.indices.put_index_template(
            name=TEMPLATE_NAME,
            index_patterns=[f"{self.settings.elastic_index_prefix}-*"],
            template={
                "mappings": {
                    "properties": {
                        "datasetId": {"type": "keyword"},
                        "sourceDataset": {"type": "keyword"},
                        "filename": {"type": "keyword"},
                        "lineNo": {"type": "integer"},
                        "lineStart": {"type": "integer"},
                        "lineEnd": {"type": "integer"},
                        "lineBucket": {"type": "integer"},
                        "raw": {"type": "text"},
                        "maskedRaw": {"type": "text"},
                        "severity": {"type": "keyword"},
                        "service": {"type": "keyword"},
                        "component": {"type": "keyword"},
                        "template": {"type": "text", "fields": {"keyword": {"type": "keyword"}}},
                        "eventId": {"type": "keyword"},
                        "sessionId": {"type": "keyword"},
                        "metricName": {"type": "keyword"},
                        "metricValue": {"type": "double"},
                        "rawTimestamp": {"type": "keyword"},
                        "rawHash": {"type": "keyword"},
                    }
                }
            },
        )

    def _document(self, dataset: DatasetRecord, line: ParsedLogLine) -> dict[str, Any]:
        return {
            "datasetId": dataset.id,
            "sourceDataset": dataset.source,
            "filename": dataset.filename,
            "lineNo": line.original_line_no,
            "lineStart": line.original_line_no,
            "lineEnd": line.original_line_no,
            "lineBucket": max(1, (line.original_line_no - 1) // 40 + 1),
            "raw": line.raw,
            "maskedRaw": _mask_sensitive(line.raw),
            "severity": line.severity,
            "service": line.service or "unknown",
            "component": line.component or "unknown",
            "template": line.template,
            "eventId": hashlib.sha1(line.template.encode("utf-8", errors="replace")).hexdigest()[:12],
            "sessionId": line.session_id,
            "metricName": line.metric_name,
            "metricValue": line.metric_value,
            "message": line.message,
            "rawTimestamp": line.timestamp,
            "rawHash": hashlib.sha256(line.raw.encode("utf-8", errors="replace")).hexdigest(),
        }

    def _explain_evidence(self, dataset_id: str, evidence: Evidence) -> str | None:
        try:
            explanation = self._get_client().explain(
                index=self.index_name(dataset_id),
                id=self.document_id(dataset_id, evidence.lineStart),
                query={
                    "bool": {
                        "filter": [
                            {"term": {"datasetId": dataset_id}},
                            {"range": {"lineNo": {"gte": evidence.lineStart, "lte": evidence.lineEnd}}},
                        ],
                        "should": [
                            {"match": {"raw": {"query": evidence.excerpt[:300], "operator": "or"}}},
                            {"match": {"raw": {"query": evidence.message, "operator": "or"}}},
                        ],
                        "minimum_should_match": 1,
                    }
                },
            )
        except Exception:
            return None
        score = explanation.get("explanation", {}).get("value", 0.0)
        description = explanation.get("explanation", {}).get("description", "query matched evidence document")
        matched = "matched" if explanation.get("matched") else "not matched"
        return f"Elasticsearch _explain {matched} line {evidence.lineStart} with score {score:.3f}: {description[:180]}"

    def _index_stats(self, client: Any) -> tuple[int, int]:
        pattern = f"{self.settings.elastic_index_prefix}-*"
        try:
            indices = client.indices.get(index=pattern)
            count = client.count(index=pattern)
        except Exception:
            return 0, 0
        return len(indices), int(count.get("count", 0))

    def _toolchain(self, active: bool) -> list[ProductionTool]:
        status = "active" if active else "unavailable"
        return [
            ProductionTool(
                name="Elasticsearch ingest pipeline",
                role="Parse, mask, enrich, and index log documents",
                status=status,
                output="Structured line-preserved log records",
            ),
            ProductionTool(
                name="Elasticsearch search and aggregations",
                role="Power dashboard summaries, trends, evidence lookup, and RAG retrieval",
                status=status,
                output="Metrics, top events, raw evidence, and retrieval hits",
            ),
            ProductionTool(
                name="Elasticsearch _explain",
                role="Explain why cited evidence matched a query",
                status=status,
                output="Scoring explanation attached to evidence cards",
            ),
            ProductionTool(
                name="Kibana",
                role="Elastic-native dashboard and discovery companion",
                status=status,
                output="Discover and Lens views for indexed logs",
            ),
        ]


def _line_from_source(source: dict[str, Any]) -> ParsedLogLine:
    return ParsedLogLine(
        original_line_no=int(source["lineNo"]),
        raw=str(source.get("raw") or ""),
        timestamp=_none_if_unknown(source.get("rawTimestamp")),
        service=_none_if_unknown(source.get("service")),
        component=_none_if_unknown(source.get("component")),
        severity=str(source.get("severity") or "info"),  # type: ignore[arg-type]
        message=str(source.get("message") or source.get("raw") or ""),
        template=str(source.get("template") or ""),
        session_id=_none_if_unknown(source.get("sessionId")),
        metric_name=_none_if_unknown(source.get("metricName")),
        metric_value=_float_or_none(source.get("metricValue")),
    )


def _none_if_unknown(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text == "unknown":
        return None
    return text


def _float_or_none(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _mask_sensitive(value: str) -> str:
    return HEX_RE.sub("<hex>", IP_RE.sub("<ip>", value))
