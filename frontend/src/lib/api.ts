export type DatasetSummary = {
  id: string;
  source: string;
  filename: string;
  lineCount: number;
  expectedAnomalyLines: number[];
  storageBackend: string;
  elasticIndex: string | null;
  datasetKind: "synthetic" | "real" | "upload";
};

export type DatasetExploration = {
  dataset: DatasetSummary;
  parsedLineCount: number;
  storageBackend: string;
  fields: string[];
  services: Array<{ name: string; count: number }>;
  components: Array<{ name: string; count: number }>;
  severities: Record<string, number>;
  eventTemplates: Array<{ name: string; count: number }>;
  metrics: Array<{ name: string; count: number; min: number; max: number; avg: number }>;
  sessionCount: number;
  sampleLines: Array<{
    originalLineNo: number;
    raw: string;
    severity: "debug" | "info" | "warning" | "error" | "critical";
  }>;
  compliance: DatasetCompliance;
};

export type DatasetComplianceCheck = {
  id: string;
  label: string;
  satisfied: boolean;
  detail: string;
  evidence: string;
};

export type DatasetCompliance = {
  satisfiedCount: number;
  totalCount: number;
  summary: string;
  checks: DatasetComplianceCheck[];
};

export type Evidence = {
  id: string;
  agent: AgentName;
  kind: string;
  strength: number;
  quality: number;
  weight: number;
  lineStart: number;
  lineEnd: number;
  message: string;
  excerpt: string;
  sourceDataset: string;
  modelName: string;
  what: string;
  why: string;
  when: string;
  how: string;
  elasticExplain: string | null;
};

export type AgentName =
  | "openstack_sequence"
  | "openstack_timeseries"
  | "hdfs_session"
  | "bgl_line"
  | "ml_anomaly_agent"
  | "evaluator"
  | "correlation_agent"
  | "prediction_agent"
  | "root_cause_agent"
  | "forecast_agent"
  | "query_agent";

export type Finding = {
  id: string;
  title: string;
  severity: "low" | "medium" | "high" | "critical";
  confidence: number;
  lineStart: number;
  lineEnd: number;
  primaryEvidence: string[];
  contributingAgents: AgentName[];
  explanation: string;
  recommendation: string;
  sourceDataset: string;
  scoreBreakdown: Record<string, number>;
  what: string;
  why: string;
  when: string;
  how: string;
  elasticExplain: string | null;
};

export type TrendPoint = {
  window: number;
  lineStart: number;
  lineEnd: number;
  errors: number;
  warnings: number;
  criticals: number;
  risk: number;
};

export type RiskPoint = {
  label: string;
  lineStart: number;
  lineEnd: number;
  risk: number;
  drivers: string[];
};

export type ScenarioCoverage = {
  id: string;
  label: string;
  covered: boolean;
  lineStart: number;
  lineEnd: number;
  evidenceIds: string[];
  explanation: string;
  expectedSignal: string;
  observedSignal: string;
};

export type CorrelationSignal = {
  id: string;
  title: string;
  service: string | null;
  component: string | null;
  session: string | null;
  lineStart: number;
  lineEnd: number;
  confidence: number;
  linkedFindings: string[];
  evidenceIds: string[];
  drivers: string[];
  what: string;
  why: string;
  when: string;
  how: string;
};

export type IncidentPrediction = {
  id: string;
  incidentType: string;
  affectedService: string;
  affectedComponent: string | null;
  severity: "low" | "medium" | "high" | "critical";
  risk: number;
  expectedWindow: string;
  lineStart: number;
  lineEnd: number;
  correlationIds: string[];
  evidenceIds: string[];
  drivers: string[];
  explanation: string;
  what: string;
  why: string;
  when: string;
  how: string;
};

export type PreventiveAction = {
  id: string;
  predictionId: string;
  priority: "low" | "medium" | "high" | "critical";
  action: string;
  ownerHint: string;
  expectedImpact: string;
  evidenceIds: string[];
  lineStart: number;
  lineEnd: number;
};

export type EvidenceGraphNode = {
  id: string;
  label: string;
  nodeType: "finding" | "evidence" | "correlation" | "prediction" | "action";
  lineStart: number;
  lineEnd: number;
  score: number;
  summary: string;
};

export type EvidenceGraphEdge = {
  source: string;
  target: string;
  relationship: string;
};

export type RootCauseGraph = {
  title: string;
  summary: string;
  rootCause: string;
  confidence: number;
  lineStart: number;
  lineEnd: number;
  evidenceIds: string[];
  nodes: EvidenceGraphNode[];
  edges: EvidenceGraphEdge[];
  what: string;
  why: string;
  when: string;
  how: string;
};

export type ForecastResult = {
  id: string;
  title: string;
  direction: "rising" | "steady" | "falling" | "unknown";
  risk: number;
  confidence: number;
  timeToFailure: string;
  lineStart: number;
  lineEnd: number;
  evidenceIds: string[];
  drivers: string[];
  what: string;
  why: string;
  when: string;
  how: string;
};

export type QueryResponse = {
  question: string;
  answer: string;
  citations: Array<{
    evidenceId: string;
    lineStart: number;
    lineEnd: number;
    excerpt: string;
    why: string;
  }>;
  relatedFindingIds: string[];
  relatedPredictionIds: string[];
  what: string;
  why: string;
  when: string;
  how: string;
};

export type TrainingReport = {
  agent: AgentName;
  modelType: string;
  status: "trained" | "fallback";
  datasetSource: string;
  rowsUsed: number;
  featureCount: number;
  durationMs: number;
  anomalyThreshold: number;
  topFeatureSignals: string[];
  validationHit: boolean;
  validationDetail: string;
};

export type EvaluationResponse = {
  evaluationId: string;
  dataset: DatasetSummary;
  status: "completed";
  summary: Record<string, number | string>;
  findings: Finding[];
  evidence: Evidence[];
  correlations: CorrelationSignal[];
  predictions: IncidentPrediction[];
  preventiveActions: PreventiveAction[];
  rootCauseGraph: RootCauseGraph | null;
  forecast: ForecastResult | null;
  querySuggestions: string[];
  scenarioCoverage: ScenarioCoverage[];
  trainingReport: TrainingReport | null;
  trace: {
    agentsRun: AgentName[];
    durationMs: number;
    weightingVersion: string;
    combination: string;
    warnings: string[];
    storageBackend: string;
    elasticAvailable: boolean;
    orchestrator: string;
    workflowSteps: string[];
  };
  trends: TrendPoint[];
  risks: RiskPoint[];
  logLines: Array<{
    originalLineNo: number;
    raw: string;
    severity: "debug" | "info" | "warning" | "error" | "critical";
  }>;
};

export type ProductionTool = {
  name: string;
  role: string;
  status: "active" | "planned" | "deferred" | "unavailable";
  output: string;
};

export type ElasticStatus = {
  mode: "auto" | "strict" | "off";
  enabled: boolean;
  available: boolean;
  url: string;
  kibanaUrl: string | null;
  indexPrefix: string;
  indexCount: number;
  documentCount: number;
  message: string;
  toolchain: ProductionTool[];
};

const apiBase = import.meta.env.VITE_API_URL ?? "";

async function parseJson<T>(response: Response): Promise<T> {
  const payload = await response.json();
  if (!response.ok) {
    const detail = payload.detail;
    const message = detail?.message ?? "Request failed.";
    throw new Error(message);
  }
  return payload as T;
}

export async function createSyntheticDataset(
  scenario: string,
  lineCount: number,
  seed: number
): Promise<DatasetSummary> {
  const response = await fetch(`${apiBase}/api/datasets/synthetic`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ scenario, lineCount, seed })
  });
  return parseJson<DatasetSummary>(response);
}

export async function importDataset(source: string): Promise<DatasetSummary> {
  const response = await fetch(`${apiBase}/api/datasets/import`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source, maxLines: 5000 })
  });
  return parseJson<DatasetSummary>(response);
}

export async function uploadDataset(file: File): Promise<DatasetSummary> {
  const form = new FormData();
  form.append("file", file);
  const response = await fetch(`${apiBase}/api/datasets/upload`, {
    method: "POST",
    body: form
  });
  return parseJson<DatasetSummary>(response);
}

export async function evaluateDataset(datasetId: string): Promise<EvaluationResponse> {
  const response = await fetch(`${apiBase}/api/evaluations`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ datasetId, topK: 10, useLlmNarrative: false })
  });
  return parseJson<EvaluationResponse>(response);
}

export async function exploreDataset(datasetId: string): Promise<DatasetExploration> {
  const response = await fetch(`${apiBase}/api/datasets/${datasetId}/explore`);
  return parseJson<DatasetExploration>(response);
}

export async function getElasticStatus(): Promise<ElasticStatus> {
  const response = await fetch(`${apiBase}/api/elastic/status`);
  return parseJson<ElasticStatus>(response);
}

export async function queryEvaluation(evaluationId: string, question: string): Promise<QueryResponse> {
  const response = await fetch(`${apiBase}/api/evaluations/${evaluationId}/query`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question })
  });
  return parseJson<QueryResponse>(response);
}
