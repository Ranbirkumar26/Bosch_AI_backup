from __future__ import annotations

import math
import time
from collections import defaultdict
from typing import Any, TypedDict

from backend.app.logpulse.agents import (
    BglLineAgent,
    HdfsSessionAgent,
    OpenStackSequenceAgent,
    OpenStackTimeSeriesAgent,
)
from backend.app.logpulse.day2_agents import CorrelationAgent, PredictionAgent
from backend.app.logpulse.llm import build_narrative
from backend.app.logpulse.ml_agent import MlAnomalyAgent
from backend.app.logpulse.schemas import (
    AgentRunResult,
    CorrelationSignal,
    DatasetSummary,
    EvaluationResponse,
    EvaluationTrace,
    Evidence,
    Finding,
    ForecastResult,
    LogLineView,
    ParsedLogLine,
    PreventiveAction,
    RiskPoint,
    RootCauseGraph,
    ScenarioCoverage,
    TrainingReport,
    TrendPoint,
)
from backend.app.logpulse.slide_coverage import build_scenario_coverage
from backend.app.logpulse.stretch_agents import ForecastAgent, RootCauseAgent, query_suggestions

try:
    from langgraph.graph import END, START, StateGraph

    LANGGRAPH_AVAILABLE = True
except Exception:
    END = START = None  # type: ignore[assignment]
    StateGraph = None  # type: ignore[assignment]
    LANGGRAPH_AVAILABLE = False


class EvaluationState(TypedDict, total=False):
    dataset: DatasetSummary
    lines: list[ParsedLogLine]
    top_k: int
    use_llm_narrative: bool
    run_results: list[AgentRunResult]
    evidence: list[Evidence]
    findings: list[Finding]
    trends: list[TrendPoint]
    risks: list[RiskPoint]
    correlations: list[CorrelationSignal]
    predictions: list[Any]
    preventive_actions: list[PreventiveAction]
    root_cause_graph: RootCauseGraph | None
    forecast: ForecastResult | None
    scenario_coverage: list[ScenarioCoverage]
    training_report: TrainingReport | None
    orchestrator: str
    workflow_steps: list[str]
    workflow_warning: str


class EvaluatorAgent:
    def __init__(self) -> None:
        self.agents = [
            OpenStackSequenceAgent(),
            OpenStackTimeSeriesAgent(),
            HdfsSessionAgent(),
            BglLineAgent(),
        ]
        self.ml_agent = MlAnomalyAgent()
        self.correlation_agent = CorrelationAgent()
        self.prediction_agent = PredictionAgent()
        self.root_cause_agent = RootCauseAgent()
        self.forecast_agent = ForecastAgent()

    def evaluate(
        self,
        evaluation_id: str,
        dataset: DatasetSummary,
        lines: list[ParsedLogLine],
        top_k: int,
        use_llm_narrative: bool = False,
    ) -> EvaluationResponse:
        started = time.perf_counter()
        state = self._run_workflow(dataset, lines, top_k, use_llm_narrative)
        run_results = state.get("run_results", [])
        evidence = state.get("evidence", [])
        findings = state.get("findings", [])
        trends = state.get("trends", [])
        risks = state.get("risks", [])
        correlations = state.get("correlations", [])
        predictions = state.get("predictions", [])
        preventive_actions = state.get("preventive_actions", [])
        root_cause_graph = state.get("root_cause_graph")
        forecast = state.get("forecast")
        scenario_coverage = state.get("scenario_coverage", [])
        training_report = state.get("training_report")
        duration_ms = int((time.perf_counter() - started) * 1000)
        warnings = [warning for result in run_results for warning in result.warnings]
        if state.get("workflow_warning"):
            warnings.append(state["workflow_warning"])
        if not evidence:
            warnings.append("No agent produced evidence above threshold.")
        summary = {
            "lineCount": dataset.lineCount,
            "findingCount": len(findings),
            "evidenceCount": len(evidence),
            "correlationCount": len(correlations),
            "predictionCount": len(predictions),
            "preventiveActionCount": len(preventive_actions),
            "rootCauseNodeCount": len(root_cause_graph.nodes) if root_cause_graph else 0,
            "forecastRisk": round(forecast.risk if forecast else 0.0, 3),
            "scenarioCoverageCount": sum(1 for item in scenario_coverage if item.covered),
            "topSeverity": findings[0].severity if findings else "none",
            "confidence": round(findings[0].confidence if findings else 0.0, 3),
            "topPredictedRisk": round(predictions[0].risk if predictions else 0.0, 3),
        }
        return EvaluationResponse(
            evaluationId=evaluation_id,
            dataset=dataset,
            status="completed",
            summary=summary,
            findings=findings,
            evidence=evidence,
            correlations=correlations,
            predictions=predictions,
            preventiveActions=preventive_actions,
            trace=EvaluationTrace(
                agentsRun=[
                    "openstack_sequence",
                    "openstack_timeseries",
                    "hdfs_session",
                    "bgl_line",
                    "ml_anomaly_agent",
                    "correlation_agent",
                    "prediction_agent",
                    "root_cause_agent",
                    "forecast_agent",
                    "evaluator",
                ],
                durationMs=duration_ms,
                weightingVersion="day2-e2e-stretch-v1",
                combination="weighted-evidence-plus-correlation-prediction-root-cause-forecast",
                warnings=warnings,
                orchestrator=state.get("orchestrator", "procedural"),
                workflowSteps=state.get("workflow_steps", []),
            ),
            rootCauseGraph=root_cause_graph,
            forecast=forecast,
            querySuggestions=query_suggestions(),
            scenarioCoverage=scenario_coverage,
            trainingReport=training_report,
            trends=trends,
            risks=risks,
            logLines=[
                LogLineView(
                    originalLineNo=line.original_line_no,
                    raw=line.raw,
                    severity=line.severity,
                )
                for line in lines[:5000]
            ],
        )

    def _run_workflow(
        self,
        dataset: DatasetSummary,
        lines: list[ParsedLogLine],
        top_k: int,
        use_llm_narrative: bool,
    ) -> EvaluationState:
        initial: EvaluationState = {
            "dataset": dataset,
            "lines": lines,
            "top_k": top_k,
            "use_llm_narrative": use_llm_narrative,
        }
        if not LANGGRAPH_AVAILABLE or StateGraph is None:
            state = self._run_procedural(initial)
            state["orchestrator"] = "procedural-fallback"
            state["workflow_warning"] = "LangGraph is unavailable, procedural workflow used."
            return state
        try:
            graph = StateGraph(EvaluationState)
            graph.add_node("base_agents", self._base_agents_node)
            graph.add_node("ml_training", self._ml_training_node)
            graph.add_node("fuse_findings", self._fuse_findings_node)
            graph.add_node("predict_and_explain", self._predict_and_explain_node)
            graph.add_edge(START, "base_agents")
            graph.add_edge("base_agents", "ml_training")
            graph.add_edge("ml_training", "fuse_findings")
            graph.add_edge("fuse_findings", "predict_and_explain")
            graph.add_edge("predict_and_explain", END)
            state = graph.compile().invoke(initial)
            state["orchestrator"] = "langgraph"
            state["workflow_steps"] = ["base_agents", "ml_training", "fuse_findings", "predict_and_explain"]
            return state
        except Exception as exc:
            state = self._run_procedural(initial)
            state["orchestrator"] = "procedural-fallback"
            state["workflow_warning"] = f"LangGraph workflow fallback: {exc.__class__.__name__}."
            return state

    def _run_procedural(self, state: EvaluationState) -> EvaluationState:
        for node in (
            self._base_agents_node,
            self._ml_training_node,
            self._fuse_findings_node,
            self._predict_and_explain_node,
        ):
            state.update(node(state))
        state["workflow_steps"] = ["base_agents", "ml_training", "fuse_findings", "predict_and_explain"]
        return state

    def _base_agents_node(self, state: EvaluationState) -> EvaluationState:
        dataset = state["dataset"]
        lines = state["lines"]
        run_results = [agent.run(lines, dataset.source) for agent in self.agents]
        evidence = [item for result in run_results for item in result.evidence]
        return {"run_results": run_results, "evidence": evidence}

    def _ml_training_node(self, state: EvaluationState) -> EvaluationState:
        run_result, training_report = self.ml_agent.run(state["lines"], state["dataset"])
        return {
            "run_results": [*state.get("run_results", []), run_result],
            "evidence": [*state.get("evidence", []), *run_result.evidence],
            "training_report": training_report,
        }

    def _fuse_findings_node(self, state: EvaluationState) -> EvaluationState:
        dataset = state["dataset"]
        findings = self._build_findings(state.get("evidence", []), dataset.source, state["top_k"])
        if state.get("use_llm_narrative"):
            findings = [
                finding.model_copy(update={"explanation": build_narrative(finding)})
                for finding in findings
            ]
        trends = build_trends(state["lines"])
        risks = build_risks(findings, trends)
        return {"findings": findings, "trends": trends, "risks": risks}

    def _predict_and_explain_node(self, state: EvaluationState) -> EvaluationState:
        dataset = state["dataset"]
        lines = state["lines"]
        evidence = state.get("evidence", [])
        findings = state.get("findings", [])
        trends = state.get("trends", [])
        correlations = self.correlation_agent.run(findings, evidence, trends)
        predictions, preventive_actions = self.prediction_agent.run(correlations, evidence)
        root_cause_graph = self.root_cause_agent.run(findings, evidence, correlations, predictions, preventive_actions)
        forecast = self.forecast_agent.run(trends, predictions, findings)
        scenario_coverage = build_scenario_coverage(dataset, lines, findings, evidence, trends, predictions)
        return {
            "correlations": correlations,
            "predictions": predictions,
            "preventive_actions": preventive_actions,
            "root_cause_graph": root_cause_graph,
            "forecast": forecast,
            "scenario_coverage": scenario_coverage,
        }

    def _build_findings(
        self,
        evidence: list[Evidence],
        source_dataset: str,
        top_k: int,
    ) -> list[Finding]:
        clusters = _cluster_evidence(evidence)
        findings: list[Finding] = []
        for idx, cluster in enumerate(clusters, start=1):
            agents = sorted({item.agent for item in cluster})
            line_start = min(item.lineStart for item in cluster)
            line_end = max(item.lineEnd for item in cluster)
            raw_score = sum(item.weight * item.strength * item.quality for item in cluster)
            agreement_bonus = 0.35 * max(0, len(agents) - 1)
            duplicate_penalty = max(0, len(cluster) - len({(item.agent, item.lineStart, item.lineEnd) for item in cluster})) * 0.12
            broad_span_penalty = 0.35 if line_end - line_start > 120 else 0.0
            confidence = _sigmoid(raw_score + agreement_bonus - duplicate_penalty - broad_span_penalty - 1.0)
            severity = _severity(confidence, cluster)
            primary = sorted(cluster, key=lambda item: item.weight * item.strength * item.quality, reverse=True)[:4]
            finding = Finding(
                id=f"finding_{idx}",
                title=_title(primary[0]),
                severity=severity,
                confidence=round(confidence, 3),
                lineStart=line_start,
                lineEnd=line_end,
                primaryEvidence=[item.id for item in primary],
                contributingAgents=agents,  # type: ignore[arg-type]
                explanation=_explanation(primary, agents),
                recommendation=_recommendation(primary[0]),
                sourceDataset=source_dataset,
                scoreBreakdown={
                    "weightedEvidence": round(raw_score, 3),
                    "agreementBonus": round(agreement_bonus, 3),
                    "duplicatePenalty": round(duplicate_penalty, 3),
                    "uncertaintyPenalty": round(broad_span_penalty, 3),
                },
                what=f"{_title(primary[0])} across lines {line_start}-{line_end}.",
                why=_explanation(primary, agents),
                when=f"Lines {line_start}-{line_end} in {source_dataset}.",
                how="Evaluator fused line-preserved evidence with benchmark weights, agreement bonus, duplicate penalty, and span penalty.",
            )
            findings.append(finding)
        return sorted(findings, key=lambda item: item.confidence, reverse=True)[:top_k]


def build_trends(lines: list[ParsedLogLine]) -> list[TrendPoint]:
    if not lines:
        return []
    window = max(10, min(40, len(lines) // 10 or 10))
    trends: list[TrendPoint] = []
    for idx, start in enumerate(range(0, len(lines), window), start=1):
        chunk = lines[start : start + window]
        errors = sum(1 for line in chunk if line.severity == "error")
        warnings = sum(1 for line in chunk if line.severity == "warning")
        criticals = sum(1 for line in chunk if line.severity == "critical")
        risk = min(1.0, (errors * 0.22) + (warnings * 0.08) + (criticals * 0.35))
        trends.append(
            TrendPoint(
                window=idx,
                lineStart=chunk[0].original_line_no,
                lineEnd=chunk[-1].original_line_no,
                errors=errors,
                warnings=warnings,
                criticals=criticals,
                risk=round(risk, 3),
            )
        )
    return trends


def build_risks(findings: list[Finding], trends: list[TrendPoint]) -> list[RiskPoint]:
    points: list[RiskPoint] = []
    for finding in findings[:5]:
        points.append(
            RiskPoint(
                label=finding.title,
                lineStart=finding.lineStart,
                lineEnd=finding.lineEnd,
                risk=finding.confidence,
                drivers=finding.contributingAgents,
            )
        )
    if not points and trends:
        top = max(trends, key=lambda item: item.risk)
        points.append(
            RiskPoint(
                label="Highest severity trend window",
                lineStart=top.lineStart,
                lineEnd=top.lineEnd,
                risk=top.risk,
                drivers=["severity trend"],
            )
        )
    return points


def _cluster_evidence(evidence: list[Evidence]) -> list[list[Evidence]]:
    ordered = sorted(evidence, key=lambda item: (item.lineStart, item.lineEnd))
    clusters: list[list[Evidence]] = []
    for item in ordered:
        placed = False
        for cluster in clusters:
            cluster_start = min(ev.lineStart for ev in cluster)
            cluster_end = max(ev.lineEnd for ev in cluster)
            if item.lineStart <= cluster_end + 8 and item.lineEnd >= cluster_start - 8:
                cluster.append(item)
                placed = True
                break
        if not placed:
            clusters.append([item])
    return clusters


def _sigmoid(value: float) -> float:
    return 1.0 / (1.0 + math.exp(-value))


def _severity(confidence: float, cluster: list[Evidence]) -> str:
    if confidence >= 0.88 or any("critical" in item.excerpt.lower() or "fatal" in item.excerpt.lower() for item in cluster):
        return "critical"
    if confidence >= 0.72:
        return "high"
    if confidence >= 0.5:
        return "medium"
    return "low"


def _title(primary: Evidence) -> str:
    if primary.agent == "openstack_sequence":
        return "Failure sequence detected"
    if primary.agent == "openstack_timeseries":
        return "Severity trend anomaly detected"
    if primary.agent == "hdfs_session":
        return "Abnormal HDFS session detected"
    if primary.agent == "bgl_line":
        return "Suspicious log line localized"
    return "Anomalous evidence cluster detected"


def _explanation(primary: list[Evidence], agents: list[str]) -> str:
    messages = " ".join(item.message for item in primary[:2])
    return f"{messages} Contributing agents: {', '.join(agents)}."


def _recommendation(primary: Evidence) -> str:
    text = primary.message.lower() + " " + primary.excerpt.lower()
    if "libvirt" in text or "nova" in text:
        return "Inspect nova-compute and hypervisor logs around the highlighted lines."
    if "hdfs" in text or "blk_" in text or "corrupt" in text:
        return "Inspect affected HDFS block replicas and DataNode health for the highlighted session."
    if "latency" in text or "cpu" in text or "memory" in text:
        return "Check resource saturation and request latency near the highlighted window."
    return "Review highlighted lines with adjacent context and correlate with recent deployment or infrastructure changes."
