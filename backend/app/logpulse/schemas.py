from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


Severity = Literal["debug", "info", "warning", "error", "critical"]
AgentName = Literal[
    "openstack_sequence",
    "openstack_timeseries",
    "hdfs_session",
    "bgl_line",
    "ml_anomaly_agent",
    "evaluator",
    "correlation_agent",
    "prediction_agent",
    "root_cause_agent",
    "forecast_agent",
    "query_agent",
]


class ParsedLogLine(BaseModel):
    original_line_no: int = Field(ge=1)
    raw: str
    timestamp: str | None = None
    service: str | None = None
    component: str | None = None
    severity: Severity = "info"
    message: str
    template: str
    session_id: str | None = None
    metric_name: str | None = None
    metric_value: float | None = None


class DatasetRecord(BaseModel):
    id: str
    source: str
    filename: str
    content: str
    lineCount: int
    expectedAnomalyLines: list[int] = Field(default_factory=list)
    storageBackend: str = "memory"
    elasticIndex: str | None = None
    datasetKind: Literal["synthetic", "real", "upload"] = "synthetic"


class DatasetSummary(BaseModel):
    id: str
    source: str
    filename: str
    lineCount: int
    expectedAnomalyLines: list[int] = Field(default_factory=list)
    storageBackend: str = "memory"
    elasticIndex: str | None = None
    datasetKind: Literal["synthetic", "real", "upload"] = "synthetic"


class SyntheticDatasetRequest(BaseModel):
    scenario: Literal[
        "openstack_kalaki",
        "hdfs_session",
        "bgl_line",
        "normal_noise",
        "cpu_memory_latency",
        "multi_service_root_cause",
        "response_time_outage",
        "normal_spike_vs_real_anomaly",
    ] = "openstack_kalaki"
    lineCount: int = Field(default=180, ge=40, le=5000)
    seed: int = 42


class ImportDatasetRequest(BaseModel):
    source: Literal["openstack_kalaki", "loghub_hdfs", "loghub_bgl", "ait_openstack"]
    maxLines: int = Field(default=5000, ge=50, le=100000)


class EvaluationRequest(BaseModel):
    datasetId: str
    topK: int = Field(default=10, ge=1, le=50)
    useLlmNarrative: bool = False


class Evidence(BaseModel):
    id: str
    agent: AgentName
    kind: Literal["signature", "temporal", "statistical", "contextual", "line"]
    strength: float = Field(ge=0.0, le=1.0)
    quality: float = Field(ge=0.0, le=1.0)
    weight: float = Field(ge=0.0)
    lineStart: int = Field(ge=1)
    lineEnd: int = Field(ge=1)
    message: str
    excerpt: str
    sourceDataset: str
    modelName: str
    what: str = ""
    why: str = ""
    when: str = ""
    how: str = ""
    elasticExplain: str | None = None


class Finding(BaseModel):
    id: str
    title: str
    severity: Literal["low", "medium", "high", "critical"]
    confidence: float = Field(ge=0.0, le=1.0)
    lineStart: int = Field(ge=1)
    lineEnd: int = Field(ge=1)
    primaryEvidence: list[str]
    contributingAgents: list[AgentName]
    explanation: str
    recommendation: str
    sourceDataset: str
    scoreBreakdown: dict[str, float] = Field(default_factory=dict)
    what: str = ""
    why: str = ""
    when: str = ""
    how: str = ""
    elasticExplain: str | None = None


class TrendPoint(BaseModel):
    window: int
    lineStart: int
    lineEnd: int
    errors: int
    warnings: int
    criticals: int
    risk: float = Field(ge=0.0, le=1.0)


class RiskPoint(BaseModel):
    label: str
    lineStart: int
    lineEnd: int
    risk: float = Field(ge=0.0, le=1.0)
    drivers: list[str]


class ScenarioCoverage(BaseModel):
    id: str
    label: str
    covered: bool
    lineStart: int = Field(ge=1)
    lineEnd: int = Field(ge=1)
    evidenceIds: list[str] = Field(default_factory=list)
    explanation: str
    expectedSignal: str
    observedSignal: str


class CorrelationSignal(BaseModel):
    id: str
    title: str
    service: str | None = None
    component: str | None = None
    session: str | None = None
    lineStart: int = Field(ge=1)
    lineEnd: int = Field(ge=1)
    confidence: float = Field(ge=0.0, le=1.0)
    linkedFindings: list[str]
    evidenceIds: list[str]
    drivers: list[str]
    what: str
    why: str
    when: str
    how: str


class IncidentPrediction(BaseModel):
    id: str
    incidentType: str
    affectedService: str
    affectedComponent: str | None = None
    severity: Literal["low", "medium", "high", "critical"]
    risk: float = Field(ge=0.0, le=1.0)
    expectedWindow: str
    lineStart: int = Field(ge=1)
    lineEnd: int = Field(ge=1)
    correlationIds: list[str]
    evidenceIds: list[str]
    drivers: list[str]
    explanation: str
    what: str
    why: str
    when: str
    how: str


class PreventiveAction(BaseModel):
    id: str
    predictionId: str
    priority: Literal["low", "medium", "high", "critical"]
    action: str
    ownerHint: str
    expectedImpact: str
    evidenceIds: list[str]
    lineStart: int = Field(ge=1)
    lineEnd: int = Field(ge=1)


class EvidenceGraphNode(BaseModel):
    id: str
    label: str
    nodeType: Literal["finding", "evidence", "correlation", "prediction", "action"]
    lineStart: int = Field(ge=1)
    lineEnd: int = Field(ge=1)
    score: float = Field(ge=0.0, le=1.0)
    summary: str


class EvidenceGraphEdge(BaseModel):
    source: str
    target: str
    relationship: str


class RootCauseGraph(BaseModel):
    title: str
    summary: str
    rootCause: str
    confidence: float = Field(ge=0.0, le=1.0)
    lineStart: int = Field(ge=1)
    lineEnd: int = Field(ge=1)
    evidenceIds: list[str]
    nodes: list[EvidenceGraphNode]
    edges: list[EvidenceGraphEdge]
    what: str
    why: str
    when: str
    how: str


class ForecastResult(BaseModel):
    id: str
    title: str
    direction: Literal["rising", "steady", "falling", "unknown"]
    risk: float = Field(ge=0.0, le=1.0)
    confidence: float = Field(ge=0.0, le=1.0)
    timeToFailure: str
    lineStart: int = Field(ge=1)
    lineEnd: int = Field(ge=1)
    evidenceIds: list[str]
    drivers: list[str]
    what: str
    why: str
    when: str
    how: str


class QueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=240)


class QueryCitation(BaseModel):
    evidenceId: str
    lineStart: int = Field(ge=1)
    lineEnd: int = Field(ge=1)
    excerpt: str
    why: str


class QueryResponse(BaseModel):
    question: str
    answer: str
    citations: list[QueryCitation]
    relatedFindingIds: list[str]
    relatedPredictionIds: list[str]
    what: str
    why: str
    when: str
    how: str


class TrainingReport(BaseModel):
    agent: AgentName
    modelType: str
    status: Literal["trained", "fallback"]
    datasetSource: str
    rowsUsed: int
    featureCount: int
    durationMs: int
    anomalyThreshold: float
    topFeatureSignals: list[str]
    validationHit: bool
    validationDetail: str


class LogLineView(BaseModel):
    originalLineNo: int = Field(ge=1)
    raw: str
    severity: Severity


class EvaluationTrace(BaseModel):
    agentsRun: list[AgentName]
    durationMs: int
    weightingVersion: str
    combination: str
    warnings: list[str] = Field(default_factory=list)
    storageBackend: str = "memory"
    elasticAvailable: bool = False
    orchestrator: str = "procedural"
    workflowSteps: list[str] = Field(default_factory=list)


class EvaluationResponse(BaseModel):
    evaluationId: str
    dataset: DatasetSummary
    status: Literal["completed"]
    summary: dict[str, int | float | str]
    findings: list[Finding]
    evidence: list[Evidence]
    correlations: list[CorrelationSignal] = Field(default_factory=list)
    predictions: list[IncidentPrediction] = Field(default_factory=list)
    preventiveActions: list[PreventiveAction] = Field(default_factory=list)
    rootCauseGraph: RootCauseGraph | None = None
    forecast: ForecastResult | None = None
    querySuggestions: list[str] = Field(default_factory=list)
    scenarioCoverage: list[ScenarioCoverage] = Field(default_factory=list)
    trainingReport: TrainingReport | None = None
    trace: EvaluationTrace
    trends: list[TrendPoint]
    risks: list[RiskPoint]
    logLines: list[LogLineView]


class ModelStatus(BaseModel):
    name: AgentName
    status: Literal["ready", "not_ready"]
    modelType: str
    lastTrainingMode: str
    weight: float


class DatasetComplianceCheck(BaseModel):
    id: str
    label: str
    satisfied: bool
    detail: str
    evidence: str


class DatasetCompliance(BaseModel):
    satisfiedCount: int
    totalCount: int
    summary: str
    checks: list[DatasetComplianceCheck]


class DatasetExploration(BaseModel):
    dataset: DatasetSummary
    parsedLineCount: int
    storageBackend: str = "memory"
    fields: list[str]
    services: list[dict[str, int | str]]
    components: list[dict[str, int | str]]
    severities: dict[str, int]
    eventTemplates: list[dict[str, int | str]]
    metrics: list[dict[str, float | int | str]]
    sessionCount: int
    sampleLines: list[LogLineView]
    compliance: DatasetCompliance


class AgentRunResult(BaseModel):
    agent: AgentName
    modelName: str
    trainingMode: str
    evidence: list[Evidence]
    warnings: list[str] = Field(default_factory=list)


class ProductionTool(BaseModel):
    name: str
    role: str
    status: Literal["active", "planned", "deferred", "unavailable"]
    output: str


class ElasticStatus(BaseModel):
    mode: Literal["auto", "strict", "off"]
    enabled: bool
    available: bool
    url: str
    kibanaUrl: str | None = None
    indexPrefix: str
    indexCount: int = 0
    documentCount: int = 0
    message: str
    toolchain: list[ProductionTool] = Field(default_factory=list)
