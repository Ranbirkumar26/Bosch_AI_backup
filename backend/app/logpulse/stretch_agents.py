from __future__ import annotations

from backend.app.logpulse.schemas import (
    CorrelationSignal,
    EvaluationResponse,
    Evidence,
    EvidenceGraphEdge,
    EvidenceGraphNode,
    Finding,
    ForecastResult,
    IncidentPrediction,
    PreventiveAction,
    QueryCitation,
    QueryResponse,
    RootCauseGraph,
    TrendPoint,
)


class RootCauseAgent:
    name = "root_cause_agent"
    model_name = "stretch-root-cause-graph-v1"

    def run(
        self,
        findings: list[Finding],
        evidence: list[Evidence],
        correlations: list[CorrelationSignal],
        predictions: list[IncidentPrediction],
        actions: list[PreventiveAction],
    ) -> RootCauseGraph | None:
        if not findings:
            return None

        evidence_by_id = {item.id: item for item in evidence}
        top_prediction = predictions[0] if predictions else None
        top_correlation = correlations[0] if correlations else None
        top_finding = findings[0]
        selected_evidence_ids = _unique(
            [
                *(top_prediction.evidenceIds if top_prediction else []),
                *(top_correlation.evidenceIds if top_correlation else []),
                *top_finding.primaryEvidence,
            ]
        )[:5]
        selected_evidence = [evidence_by_id[item] for item in selected_evidence_ids if item in evidence_by_id]
        graph_actions = actions[:2]

        nodes: list[EvidenceGraphNode] = [
            EvidenceGraphNode(
                id=top_finding.id,
                label=top_finding.title,
                nodeType="finding",
                lineStart=top_finding.lineStart,
                lineEnd=top_finding.lineEnd,
                score=top_finding.confidence,
                summary=top_finding.what or top_finding.explanation,
            )
        ]
        if top_correlation:
            nodes.append(
                EvidenceGraphNode(
                    id=top_correlation.id,
                    label=top_correlation.title,
                    nodeType="correlation",
                    lineStart=top_correlation.lineStart,
                    lineEnd=top_correlation.lineEnd,
                    score=top_correlation.confidence,
                    summary=top_correlation.why,
                )
            )
        if top_prediction:
            nodes.append(
                EvidenceGraphNode(
                    id=top_prediction.id,
                    label=top_prediction.incidentType,
                    nodeType="prediction",
                    lineStart=top_prediction.lineStart,
                    lineEnd=top_prediction.lineEnd,
                    score=top_prediction.risk,
                    summary=top_prediction.explanation,
                )
            )
        for item in selected_evidence:
            nodes.append(
                EvidenceGraphNode(
                    id=item.id,
                    label=item.message,
                    nodeType="evidence",
                    lineStart=item.lineStart,
                    lineEnd=item.lineEnd,
                    score=item.strength,
                    summary=item.excerpt,
                )
            )
        for item in graph_actions:
            nodes.append(
                EvidenceGraphNode(
                    id=item.id,
                    label=item.ownerHint,
                    nodeType="action",
                    lineStart=item.lineStart,
                    lineEnd=item.lineEnd,
                    score=_priority_score(item.priority),
                    summary=item.action,
                )
            )

        edges: list[EvidenceGraphEdge] = [
            EvidenceGraphEdge(source=item.id, target=top_finding.id, relationship="supports")
            for item in selected_evidence
        ]
        if top_correlation:
            edges.append(EvidenceGraphEdge(source=top_finding.id, target=top_correlation.id, relationship="groups into"))
        if top_prediction:
            edges.append(
                EvidenceGraphEdge(
                    source=top_correlation.id if top_correlation else top_finding.id,
                    target=top_prediction.id,
                    relationship="predicts",
                )
            )
            edges.extend(
                EvidenceGraphEdge(source=top_prediction.id, target=item.id, relationship="recommends")
                for item in graph_actions
            )

        line_start = min(node.lineStart for node in nodes)
        line_end = max(node.lineEnd for node in nodes)
        evidence_text = " ".join(item.excerpt for item in selected_evidence)
        root_cause = _root_cause_label(evidence_text, top_prediction, top_finding)
        confidence = max(
            top_finding.confidence,
            top_prediction.risk if top_prediction else 0.0,
            top_correlation.confidence if top_correlation else 0.0,
        )
        return RootCauseGraph(
            title="Root cause evidence graph",
            summary=f"{root_cause} is most consistent with cited evidence across lines {line_start}-{line_end}.",
            rootCause=root_cause,
            confidence=round(confidence, 3),
            lineStart=line_start,
            lineEnd=line_end,
            evidenceIds=[item.id for item in selected_evidence],
            nodes=nodes,
            edges=edges,
            what=f"{root_cause} linked to {top_finding.title}.",
            why="Evidence nodes support the finding, the finding maps to correlated risk, and prediction/action nodes close the operational chain.",
            when=f"Lines {line_start}-{line_end}.",
            how="Root Cause Agent builds a deterministic graph from evidence IDs already cited by anomaly, correlation, prediction, and action records.",
        )


class ForecastAgent:
    name = "forecast_agent"
    model_name = "stretch-risk-forecast-v1"

    def run(
        self,
        trends: list[TrendPoint],
        predictions: list[IncidentPrediction],
        findings: list[Finding],
    ) -> ForecastResult | None:
        if not trends and not predictions and not findings:
            return None

        top_prediction = predictions[0] if predictions else None
        top_finding = findings[0] if findings else None
        top_trend = max(trends, key=lambda item: item.risk) if trends else None
        direction = _trend_direction(trends)
        risk = max(
            top_prediction.risk if top_prediction else 0.0,
            top_finding.confidence if top_finding else 0.0,
            top_trend.risk if top_trend else 0.0,
        )
        confidence = min(1.0, 0.42 + risk * 0.5 + (0.08 if direction == "rising" else 0.0))
        line_start = min(
            item
            for item in [
                top_prediction.lineStart if top_prediction else None,
                top_finding.lineStart if top_finding else None,
                top_trend.lineStart if top_trend else None,
            ]
            if item is not None
        )
        line_end = max(
            item
            for item in [
                top_prediction.lineEnd if top_prediction else None,
                top_finding.lineEnd if top_finding else None,
                top_trend.lineEnd if top_trend else None,
            ]
            if item is not None
        )
        drivers = [
            f"risk {risk:.2f}",
            f"trend {direction}",
        ]
        if top_prediction:
            drivers.append(top_prediction.incidentType)
        if top_trend:
            drivers.append(f"peak trend window {top_trend.lineStart}-{top_trend.lineEnd}")
        time_to_failure = _time_to_failure(risk, direction)
        return ForecastResult(
            id="forecast_1",
            title="Short-term incident forecast",
            direction=direction,
            risk=round(risk, 3),
            confidence=round(confidence, 3),
            timeToFailure=time_to_failure,
            lineStart=line_start,
            lineEnd=line_end,
            evidenceIds=top_prediction.evidenceIds if top_prediction else (top_finding.primaryEvidence if top_finding else []),
            drivers=drivers,
            what=f"Incident risk is {direction} at {risk:.0%}.",
            why="Recent severity windows and predicted incident risk remain elevated around cited lines.",
            when=time_to_failure,
            how="Forecast Agent compares early and late trend-window risk, then combines that direction with top prediction and finding confidence.",
        )


class QueryAgent:
    name = "query_agent"
    model_name = "stretch-evidence-query-v1"

    def run(self, evaluation: EvaluationResponse, question: str) -> QueryResponse:
        question_clean = " ".join(question.strip().split())
        lowered = question_clean.lower()
        finding = evaluation.findings[0] if evaluation.findings else None
        prediction = evaluation.predictions[0] if evaluation.predictions else None
        action = evaluation.preventiveActions[0] if evaluation.preventiveActions else None
        root = evaluation.rootCauseGraph
        forecast = evaluation.forecast

        if not finding:
            return QueryResponse(
                question=question_clean,
                answer="No anomaly crossed the detection threshold in this evaluation.",
                citations=[],
                relatedFindingIds=[],
                relatedPredictionIds=[],
                what="No anomaly above threshold.",
                why="No agent produced evidence strong enough for a finding.",
                when="Current evaluation.",
                how="Query Agent searched evaluation findings and evidence records.",
            )

        evidence_ids = _query_evidence_ids(lowered, finding, prediction, root)
        evidence_by_id = {item.id: item for item in evaluation.evidence}
        citations = [
            QueryCitation(
                evidenceId=item.id,
                lineStart=item.lineStart,
                lineEnd=item.lineEnd,
                excerpt=item.excerpt,
                why=item.message,
            )
            for item in [evidence_by_id[evidence_id] for evidence_id in evidence_ids if evidence_id in evidence_by_id][:4]
        ]

        if "root" in lowered or "cause" in lowered or "why" in lowered:
            answer = root.summary if root else finding.why
        elif "predict" in lowered or "fail" in lowered or "risk" in lowered or "forecast" in lowered:
            if prediction and forecast:
                answer = f"{prediction.incidentType}. {forecast.what} {forecast.when}"
            elif prediction:
                answer = prediction.explanation
            else:
                answer = finding.explanation
        elif "action" in lowered or "fix" in lowered or "recommend" in lowered:
            answer = action.action if action else finding.recommendation
        else:
            pieces = [finding.what or finding.title]
            if prediction:
                pieces.append(prediction.what)
            if action:
                pieces.append(f"Recommended action: {action.action}")
            answer = " ".join(pieces)

        return QueryResponse(
            question=question_clean,
            answer=answer,
            citations=citations,
            relatedFindingIds=[finding.id],
            relatedPredictionIds=[prediction.id] if prediction else [],
            what=finding.what or finding.title,
            why=root.why if root else finding.why,
            when=f"Lines {finding.lineStart}-{finding.lineEnd}.",
            how="Query Agent retrieves matching finding, prediction, action, and cited evidence records from the stored evaluation.",
        )


def query_suggestions() -> list[str]:
    return [
        "What is wrong with these logs?",
        "What incident is likely next?",
        "What should we do first?",
    ]


def _root_cause_label(
    evidence_text: str,
    prediction: IncidentPrediction | None,
    finding: Finding,
) -> str:
    text = " ".join([evidence_text, prediction.incidentType if prediction else "", finding.title]).lower()
    if "hdfs" in text or "datanode" in text or "blk_" in text:
        return "HDFS DataNode or block-replica instability"
    if "nova" in text or "libvirt" in text or "rabbitmq" in text or "openstack" in text:
        return "OpenStack compute or control-plane failure sequence"
    if "cpu" in text or "memory" in text or "latency" in text:
        return "Resource saturation around compute workload"
    if "kernel" in text or "torus" in text or "parity" in text or "bgl" in text:
        return "BGL node hardware or kernel fault pattern"
    return "Concentrated error burst in highlighted service window"


def _trend_direction(trends: list[TrendPoint]) -> str:
    if len(trends) < 3:
        return "unknown"
    midpoint = max(1, len(trends) // 2)
    early = sum(item.risk for item in trends[:midpoint]) / midpoint
    late_items = trends[midpoint:] or trends[-1:]
    late = sum(item.risk for item in late_items) / len(late_items)
    delta = late - early
    if delta >= 0.08:
        return "rising"
    if delta <= -0.08:
        return "falling"
    return "steady"


def _time_to_failure(risk: float, direction: str) -> str:
    if risk >= 0.8 and direction == "rising":
        return "Likely within the next log window unless the driver is removed."
    if risk >= 0.7:
        return "Possible within 1-2 upcoming log windows."
    if risk >= 0.5:
        return "Watch over the next 2-3 log windows."
    return "No immediate failure window, continue monitoring."


def _query_evidence_ids(
    question: str,
    finding: Finding,
    prediction: IncidentPrediction | None,
    root: RootCauseGraph | None,
) -> list[str]:
    if "root" in question or "cause" in question or "why" in question:
        return root.evidenceIds if root else finding.primaryEvidence
    if "predict" in question or "fail" in question or "risk" in question:
        return prediction.evidenceIds if prediction else finding.primaryEvidence
    return _unique([*finding.primaryEvidence, *(prediction.evidenceIds if prediction else [])])


def _priority_score(priority: str) -> float:
    return {
        "critical": 1.0,
        "high": 0.82,
        "medium": 0.58,
        "low": 0.32,
    }.get(priority, 0.3)


def _unique(values: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for value in values:
        if value and value not in seen:
            seen.add(value)
            result.append(value)
    return result
