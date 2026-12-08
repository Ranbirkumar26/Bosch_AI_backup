from __future__ import annotations

from collections import defaultdict

from backend.app.logpulse.schemas import (
    CorrelationSignal,
    Evidence,
    Finding,
    IncidentPrediction,
    PreventiveAction,
    TrendPoint,
)


class CorrelationAgent:
    name = "correlation_agent"
    model_name = "day2-correlation-window-v1"

    def run(
        self,
        findings: list[Finding],
        evidence: list[Evidence],
        trends: list[TrendPoint],
    ) -> list[CorrelationSignal]:
        evidence_by_id = {item.id: item for item in evidence}
        grouped: dict[tuple[str, int], list[Finding]] = defaultdict(list)
        for finding in findings:
            text = _finding_text(finding, evidence_by_id)
            key = (_service_hint(text), finding.lineStart // 80)
            grouped[key].append(finding)

        signals: list[CorrelationSignal] = []
        for idx, ((service, _), group) in enumerate(grouped.items(), start=1):
            line_start = min(item.lineStart for item in group)
            line_end = max(item.lineEnd for item in group)
            evidence_ids = _unique(
                evidence_id
                for finding in group
                for evidence_id in finding.primaryEvidence
                if evidence_id in evidence_by_id
            )
            related_trends = [
                trend
                for trend in trends
                if trend.lineStart <= line_end + 20 and trend.lineEnd >= line_start - 20
            ]
            max_trend_risk = max((trend.risk for trend in related_trends), default=0.0)
            mean_confidence = sum(item.confidence for item in group) / max(1, len(group))
            agreement = min(0.16, 0.04 * len(_unique(agent for finding in group for agent in finding.contributingAgents)))
            confidence = min(1.0, (0.62 * mean_confidence) + (0.24 * max_trend_risk) + agreement)
            component = _component_hint(_joined_text(group, evidence_by_id))
            session = _session_hint(_joined_text(group, evidence_by_id))
            drivers = [
                f"{len(group)} linked finding(s)",
                f"trend risk {max_trend_risk:.2f}",
                f"agent agreement {agreement:.2f}",
            ]
            if component:
                drivers.append(f"component {component}")
            signals.append(
                CorrelationSignal(
                    id=f"corr_{idx}",
                    title=f"{service} correlated incident window",
                    service=service,
                    component=component,
                    session=session,
                    lineStart=line_start,
                    lineEnd=line_end,
                    confidence=round(confidence, 3),
                    linkedFindings=[item.id for item in group],
                    evidenceIds=evidence_ids,
                    drivers=drivers,
                    what=f"Related anomaly findings converge on {service} lines {line_start}-{line_end}.",
                    why="Shared service, nearby line windows, trend risk, and agent agreement point to one operational chain.",
                    when=f"Lines {line_start}-{line_end}.",
                    how="Correlation Agent grouped findings by service/session hints and overlapping line windows, then blended finding confidence with trend risk.",
                )
            )

        return sorted(signals, key=lambda item: item.confidence, reverse=True)[:5]


class PredictionAgent:
    name = "prediction_agent"
    model_name = "day2-prediction-actions-v1"

    def run(
        self,
        correlations: list[CorrelationSignal],
        evidence: list[Evidence],
    ) -> tuple[list[IncidentPrediction], list[PreventiveAction]]:
        evidence_by_id = {item.id: item for item in evidence}
        predictions: list[IncidentPrediction] = []
        actions: list[PreventiveAction] = []
        for idx, correlation in enumerate(correlations, start=1):
            evidence_text = " ".join(
                evidence_by_id[evidence_id].excerpt.lower()
                for evidence_id in correlation.evidenceIds
                if evidence_id in evidence_by_id
            )
            incident_type, service, component = _prediction_kind(correlation, evidence_text)
            risk = min(1.0, 0.18 + correlation.confidence * 0.86)
            severity = _severity(risk, evidence_text)
            prediction = IncidentPrediction(
                id=f"pred_{idx}",
                incidentType=incident_type,
                affectedService=service,
                affectedComponent=component,
                severity=severity,
                risk=round(risk, 3),
                expectedWindow=f"Next log window after lines {correlation.lineStart}-{correlation.lineEnd}",
                lineStart=correlation.lineStart,
                lineEnd=correlation.lineEnd,
                correlationIds=[correlation.id],
                evidenceIds=correlation.evidenceIds,
                drivers=correlation.drivers,
                explanation=_prediction_explanation(incident_type, service, risk),
                what=f"{incident_type} for {service}.",
                why=f"Correlation risk {correlation.confidence:.2f} plus evidence pattern suggests escalation.",
                when=f"Next log window after lines {correlation.lineStart}-{correlation.lineEnd}.",
                how="Prediction Agent maps correlated anomaly windows to known operational failure modes and scores expected escalation risk.",
            )
            predictions.append(prediction)
            actions.extend(_actions_for_prediction(prediction, evidence_text, idx))

        return predictions, actions


def _actions_for_prediction(
    prediction: IncidentPrediction,
    evidence_text: str,
    prediction_index: int,
) -> list[PreventiveAction]:
    if "hdfs" in evidence_text or "blk_" in evidence_text or "datanode" in evidence_text:
        action = "Check DataNode health, replica placement, and affected block recovery before the next retry wave."
        owner = "storage operator"
        impact = "Reduces chance of corrupt block propagation and read/write failure."
    elif "latency" in evidence_text or "cpu" in evidence_text or "memory" in evidence_text:
        action = "Throttle noisy workload, inspect saturation metrics, and add capacity for the affected compute host."
        owner = "platform operator"
        impact = "Reduces risk of request timeouts and cascading service latency."
    elif "nova" in evidence_text or "libvirt" in evidence_text or "rabbitmq" in evidence_text:
        action = "Inspect nova-compute, libvirt, and RPC queue health for the affected compute host."
        owner = "cloud operator"
        impact = "Reduces chance of instance boot failure and control-plane retry storm."
    else:
        action = "Inspect the highlighted service window and pause risky deployments until error rate normalizes."
        owner = "service owner"
        impact = "Reduces chance of the current anomaly expanding into a user-visible incident."

    return [
        PreventiveAction(
            id=f"act_{prediction_index}",
            predictionId=prediction.id,
            priority=prediction.severity,
            action=action,
            ownerHint=owner,
            expectedImpact=impact,
            evidenceIds=prediction.evidenceIds,
            lineStart=prediction.lineStart,
            lineEnd=prediction.lineEnd,
        )
    ]


def _finding_text(finding: Finding, evidence_by_id: dict[str, Evidence]) -> str:
    evidence_text = " ".join(
        evidence_by_id[evidence_id].excerpt
        for evidence_id in finding.primaryEvidence
        if evidence_id in evidence_by_id
    )
    return " ".join([finding.title, finding.explanation, finding.recommendation, evidence_text]).lower()


def _joined_text(findings: list[Finding], evidence_by_id: dict[str, Evidence]) -> str:
    return " ".join(_finding_text(finding, evidence_by_id) for finding in findings)


def _service_hint(text: str) -> str:
    lowered = text.lower()
    if "hdfs" in lowered or "datanode" in lowered or "namenode" in lowered or "blk_" in lowered:
        return "hdfs"
    if "nova" in lowered or "libvirt" in lowered or "rabbitmq" in lowered:
        return "openstack"
    if "kernel" in lowered or "torus" in lowered or "parity" in lowered:
        return "bgl"
    if "latency" in lowered or "cpu" in lowered or "memory" in lowered:
        return "compute metrics"
    return "unknown service"


def _component_hint(text: str) -> str | None:
    lowered = text.lower()
    for component in (
        "nova-compute",
        "nova-scheduler",
        "nova-api",
        "rabbitmq",
        "libvirt",
        "datanode",
        "namenode",
        "kernel",
    ):
        if component in lowered:
            return component
    return None


def _session_hint(text: str) -> str | None:
    for token in text.replace("\n", " ").split():
        cleaned = token.strip(" ,.:;()[]")
        if cleaned.startswith("req-") or cleaned.startswith("blk_"):
            return cleaned
    return None


def _prediction_kind(correlation: CorrelationSignal, evidence_text: str) -> tuple[str, str, str | None]:
    text = " ".join([correlation.service or "", correlation.component or "", evidence_text]).lower()
    if "hdfs" in text or "blk_" in text or "datanode" in text:
        return "Storage/session degradation likely", "HDFS", correlation.component or "DataNode"
    if "latency" in text or "cpu" in text or "memory" in text:
        return "Resource saturation likely", "Compute metrics", correlation.component
    if "nova" in text or "libvirt" in text or "rabbitmq" in text or "openstack" in text:
        return "Service failure likely", "OpenStack", correlation.component or "nova-compute"
    if "kernel" in text or "parity" in text or "bgl" in text:
        return "Node hardware fault likely", "BGL", correlation.component or "kernel"
    return "Error burst may expand", correlation.service or "unknown service", correlation.component


def _prediction_explanation(incident_type: str, service: str, risk: float) -> str:
    return f"{incident_type} on {service} because correlated evidence indicates {risk:.0%} escalation risk."


def _severity(risk: float, evidence_text: str) -> str:
    if risk >= 0.88 or "critical" in evidence_text or "fatal" in evidence_text:
        return "critical"
    if risk >= 0.72:
        return "high"
    if risk >= 0.5:
        return "medium"
    return "low"


def _unique(values) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result
