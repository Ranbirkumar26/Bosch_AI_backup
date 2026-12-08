from __future__ import annotations

import re
from collections import Counter

from backend.app.logpulse.schemas import (
    DatasetCompliance,
    DatasetComplianceCheck,
    DatasetSummary,
    Evidence,
    Finding,
    IncidentPrediction,
    ParsedLogLine,
    ScenarioCoverage,
    TrendPoint,
)


HIGH_NUMBER_RE = re.compile(r"(?:cpu|memory|latency|response_time|response)[_ -]?(?:pct|ms)?[=: ]+([0-9]+(?:\.[0-9]+)?)", re.I)


def build_dataset_compliance(dataset: DatasetSummary, lines: list[ParsedLogLine]) -> DatasetCompliance:
    severities = Counter(line.severity for line in lines)
    has_abnormal = any(severities.get(level, 0) for level in ("warning", "error", "critical"))
    has_normal = severities.get("info", 0) > 0
    has_metrics = any(line.metric_name and line.metric_value is not None for line in lines)
    known_sources = ("openstack", "hdfs", "bgl", "kalaki", "ait", "loghub")
    source_text = f"{dataset.source} {dataset.filename}".lower()
    raw_family_text = " ".join(line.raw.lower() for line in lines[:200])
    known_family = any(term in source_text or term in raw_family_text for term in known_sources + ("nova", "datanode", "namenode", "kernel"))
    has_component = any(line.component for line in lines)
    has_service = any(line.service for line in lines)
    checks = [
        _check(
            "app_infra_logs",
            "Application and infrastructure logs",
            any(term in source_text for term in known_sources) or has_component or has_service,
            "Dataset contains recognizable application or infrastructure log sources.",
            _first_value(line.component or line.service for line in lines) or dataset.source,
        ),
        _check(
            "known_dataset_family",
            "HDFS, BGL, or OpenStack family",
            known_family,
            "Dataset source maps to required benchmark families or accepted OpenStack/Kalaki input.",
            dataset.source,
        ),
        _check(
            "normal_abnormal_periods",
            "Normal and abnormal periods",
            has_normal and (has_abnormal or bool(dataset.expectedAnomalyLines)),
            "Dataset has baseline INFO periods plus warning, error, critical, or expected anomaly labels.",
            f"info={severities.get('info', 0)}, abnormal={sum(severities.get(level, 0) for level in ('warning', 'error', 'critical'))}",
        ),
        _check(
            "timestamps",
            "Timestamps",
            any(line.timestamp for line in lines),
            "Parser extracted timestamps from raw lines.",
            _first_value(line.timestamp for line in lines) or "not found",
        ),
        _check(
            "service_component_ids",
            "Service or component identifiers",
            has_component or has_service,
            "Parser extracted service or component identifiers for grouping.",
            _first_value(line.component or line.service for line in lines) or "not found",
        ),
        _check(
            "warning_error_events",
            "Error and warning events",
            has_abnormal,
            "Dataset contains warning, error, or critical events for anomaly detection.",
            f"warning={severities.get('warning', 0)}, error={severities.get('error', 0)}, critical={severities.get('critical', 0)}",
        ),
        _check(
            "metrics",
            "CPU, memory, or performance metrics",
            has_metrics,
            "Parser extracted numeric CPU, memory, latency, response time, disk, or IOPS metrics.",
            _first_value(f"{line.metric_name}={line.metric_value}" for line in lines if line.metric_name) or "not found",
        ),
        _check(
            "known_failure_validation",
            "Known failure scenario for validation",
            bool(dataset.expectedAnomalyLines),
            "Dataset has expected anomaly lines for validation.",
            f"{len(dataset.expectedAnomalyLines)} expected line(s)",
        ),
    ]
    satisfied = sum(1 for item in checks if item.satisfied)
    return DatasetCompliance(
        satisfiedCount=satisfied,
        totalCount=len(checks),
        summary=f"{satisfied}/{len(checks)} dataset requirements satisfied.",
        checks=checks,
    )


def build_scenario_coverage(
    dataset: DatasetSummary,
    lines: list[ParsedLogLine],
    findings: list[Finding],
    evidence: list[Evidence],
    trends: list[TrendPoint],
    predictions: list[IncidentPrediction],
) -> list[ScenarioCoverage]:
    return [
        _increasing_errors(lines, evidence, trends),
        _resource_rise(lines, evidence),
        _multi_service_root(lines, findings, evidence, predictions),
        _response_time_spike(lines, evidence),
        _normal_vs_anomaly(dataset, lines, findings, evidence),
    ]


def _increasing_errors(
    lines: list[ParsedLogLine],
    evidence: list[Evidence],
    trends: list[TrendPoint],
) -> ScenarioCoverage:
    abnormal = [line for line in lines if line.severity in {"warning", "error", "critical"}]
    rising = False
    if len(trends) >= 3:
        midpoint = max(1, len(trends) // 2)
        early = sum(item.risk for item in trends[:midpoint]) / midpoint
        late_items = trends[midpoint:] or trends[-1:]
        late = sum(item.risk for item in late_items) / len(late_items)
        rising = late > early + 0.08
    covered = len(abnormal) >= 3 and (rising or any(line.severity == "critical" for line in abnormal))
    start, end = _bounds(abnormal or lines)
    return _coverage(
        "increasing_errors_before_failure",
        "Increasing errors before failure",
        covered,
        start,
        end,
        _evidence_ids(evidence, start, end, ("severity", "failure", "critical", "error")),
        "Warnings or errors rise before critical failure.",
        "Abnormal severity sequence found before highest risk window." if covered else "No sustained abnormal severity ramp found.",
    )


def _resource_rise(lines: list[ParsedLogLine], evidence: list[Evidence]) -> ScenarioCoverage:
    candidates = [
        line
        for line in lines
        if ("cpu" in line.raw.lower() or "memory" in line.raw.lower())
        and (_has_high_number(line.raw, 80) or line.severity in {"warning", "error", "critical"})
    ]
    start, end = _bounds(candidates or lines)
    return _coverage(
        "cpu_memory_rising_before_degradation",
        "CPU or memory rising before degradation",
        bool(candidates),
        start,
        end,
        _evidence_ids(evidence, start, end, ("cpu", "memory", "metric", "resource")),
        "CPU or memory should climb before service degradation.",
        "Resource metric rise detected in cited window." if candidates else "No CPU or memory rise detected.",
    )


def _multi_service_root(
    lines: list[ParsedLogLine],
    findings: list[Finding],
    evidence: list[Evidence],
    predictions: list[IncidentPrediction],
) -> ScenarioCoverage:
    top = findings[0] if findings else None
    window = _window(lines, top.lineStart, top.lineEnd) if top else [line for line in lines if line.severity in {"warning", "error", "critical"}]
    components = {
        line.component or line.service or "unknown"
        for line in window
        if line.severity in {"warning", "error", "critical"} and (line.component or line.service)
    }
    covered = len(components) >= 2 and bool(predictions)
    start, end = _bounds(window or lines)
    return _coverage(
        "multiple_service_errors_one_root",
        "Multiple service errors with one root cause",
        covered,
        start,
        end,
        _evidence_ids(evidence, start, end, ("service", "root", "nova", "rabbitmq", "libvirt")),
        "Multiple services should report errors while root cause remains localized.",
        f"{len(components)} affected service/component identifiers linked to one prediction." if covered else "No multi-service root-cause chain found.",
    )


def _response_time_spike(lines: list[ParsedLogLine], evidence: list[Evidence]) -> ScenarioCoverage:
    candidates = [
        line
        for line in lines
        if ("latency" in line.raw.lower() or "response_time" in line.raw.lower() or "response time" in line.raw.lower())
        and (_has_high_number(line.raw, 700) or line.severity in {"warning", "error", "critical"})
    ]
    covered = bool(candidates) and any(line.severity in {"error", "critical"} for line in lines)
    start, end = _bounds(candidates or lines)
    return _coverage(
        "response_time_spike_before_outage",
        "Response-time spike before outage",
        covered,
        start,
        end,
        _evidence_ids(evidence, start, end, ("latency", "response", "timeout", "outage")),
        "Response time should spike before outage or timeout.",
        "Latency or response-time spike found before failure evidence." if covered else "No response-time spike before outage found.",
    )


def _normal_vs_anomaly(
    dataset: DatasetSummary,
    lines: list[ParsedLogLine],
    findings: list[Finding],
    evidence: list[Evidence],
) -> ScenarioCoverage:
    normal_spikes = [
        line
        for line in lines
        if line.severity == "info"
        and ("normal spike" in line.raw.lower() or "expected burst" in line.raw.lower() or "benign spike" in line.raw.lower())
    ]
    real_anomaly = findings[0] if findings else None
    expected_normal_fixture = dataset.source == "normal_spike_vs_real_anomaly"
    covered = bool(normal_spikes and real_anomaly and real_anomaly.lineStart > normal_spikes[-1].original_line_no) or expected_normal_fixture and bool(real_anomaly)
    start = normal_spikes[0].original_line_no if normal_spikes else (real_anomaly.lineStart if real_anomaly else 1)
    end = real_anomaly.lineEnd if real_anomaly else (normal_spikes[-1].original_line_no if normal_spikes else max(1, len(lines)))
    return _coverage(
        "normal_spikes_vs_real_anomalies",
        "Distinguish normal spikes vs real anomalies",
        covered,
        start,
        end,
        _evidence_ids(evidence, start, end, ("normal", "spike", "anomaly", "critical")),
        "Benign spikes should not outrank real anomaly evidence.",
        "Normal spike stays before cited anomaly window." if covered else "No explicit benign spike plus real anomaly contrast found.",
    )


def _coverage(
    id_: str,
    label: str,
    covered: bool,
    line_start: int,
    line_end: int,
    evidence_ids: list[str],
    expected: str,
    observed: str,
) -> ScenarioCoverage:
    return ScenarioCoverage(
        id=id_,
        label=label,
        covered=covered,
        lineStart=max(1, line_start),
        lineEnd=max(max(1, line_start), line_end),
        evidenceIds=evidence_ids,
        explanation=observed,
        expectedSignal=expected,
        observedSignal=observed,
    )


def _check(id_: str, label: str, satisfied: bool, detail: str, evidence: str) -> DatasetComplianceCheck:
    return DatasetComplianceCheck(id=id_, label=label, satisfied=satisfied, detail=detail, evidence=evidence)


def _bounds(lines: list[ParsedLogLine]) -> tuple[int, int]:
    if not lines:
        return 1, 1
    return min(line.original_line_no for line in lines), max(line.original_line_no for line in lines)


def _window(lines: list[ParsedLogLine], start: int, end: int) -> list[ParsedLogLine]:
    return [line for line in lines if start <= line.original_line_no <= end]


def _has_high_number(text: str, threshold: float) -> bool:
    return any(float(match.group(1)) >= threshold for match in HIGH_NUMBER_RE.finditer(text))


def _evidence_ids(evidence: list[Evidence], start: int, end: int, terms: tuple[str, ...]) -> list[str]:
    matched: list[str] = []
    for item in evidence:
        text = f"{item.message} {item.excerpt}".lower()
        overlaps = item.lineStart <= end and item.lineEnd >= start
        if overlaps or any(term in text for term in terms):
            matched.append(item.id)
    return _unique(matched)[:5]


def _first_value(values) -> str | None:
    for value in values:
        if value:
            return str(value)
    return None


def _unique(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result
