import { AlertTriangle, Database, FileUp, Play, RefreshCw, Search, Server } from "lucide-react";
import { type ReactNode, useEffect, useMemo, useState } from "react";
import { Brand } from "./components/Brand";
import {
  createSyntheticDataset,
  DatasetExploration,
  ElasticStatus,
  evaluateDataset,
  Evidence,
  EvaluationResponse,
  Finding,
  getElasticStatus,
  importDataset,
  exploreDataset,
  queryEvaluation,
  QueryResponse,
  uploadDataset
} from "./lib/api";

const syntheticScenarios = [
  { value: "openstack_kalaki", label: "OpenStack Kalaki" },
  { value: "hdfs_session", label: "HDFS session" },
  { value: "bgl_line", label: "BGL line" },
  { value: "cpu_memory_latency", label: "CPU memory latency" },
  { value: "multi_service_root_cause", label: "Multi-service root cause" },
  { value: "response_time_outage", label: "Response-time outage" },
  { value: "normal_spike_vs_real_anomaly", label: "Normal spike vs anomaly" },
  { value: "normal_noise", label: "Normal noise" }
];

const importSources = [
  { value: "openstack_kalaki", label: "Kalaki OpenStack" },
  { value: "loghub_hdfs", label: "LogHub HDFS" },
  { value: "loghub_bgl", label: "LogHub BGL" },
  { value: "ait_openstack", label: "AIT OpenStack" }
];

type Status = "idle" | "loading" | "error" | "ready";
type RunResult = {
  explorationResult: DatasetExploration;
  evaluationResult: EvaluationResponse;
  demoSourceLabel?: string;
};

export function App() {
  const [scenario, setScenario] = useState("openstack_kalaki");
  const [importSource, setImportSource] = useState("openstack_kalaki");
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState("");
  const [evaluation, setEvaluation] = useState<EvaluationResponse | null>(null);
  const [exploration, setExploration] = useState<DatasetExploration | null>(null);
  const [elasticStatus, setElasticStatus] = useState<ElasticStatus | null>(null);
  const [selectedFindingId, setSelectedFindingId] = useState<string | null>(null);
  const [demoSourceLabel, setDemoSourceLabel] = useState("No demo run yet");
  const [queryQuestion, setQueryQuestion] = useState("What is wrong with these logs?");
  const [queryAnswer, setQueryAnswer] = useState<QueryResponse | null>(null);
  const [queryLoading, setQueryLoading] = useState(false);

  useEffect(() => {
    void refreshElasticStatus();
  }, []);

  const selectedFinding = useMemo(() => {
    if (!evaluation) return null;
    return evaluation.findings.find((finding) => finding.id === selectedFindingId) ?? evaluation.findings[0] ?? null;
  }, [evaluation, selectedFindingId]);

  const evidenceById = useMemo(() => {
    const map = new Map<string, Evidence>();
    evaluation?.evidence.forEach((item) => map.set(item.id, item));
    return map;
  }, [evaluation]);

  async function runSynthetic() {
    await run(async () => {
      const dataset = await createSyntheticDataset(scenario, 180, 42);
      const [explore, evaluationResult] = await Promise.all([exploreDataset(dataset.id), evaluateDataset(dataset.id)]);
      return { explorationResult: explore, evaluationResult, demoSourceLabel: `Synthetic ${scenarioLabel(scenario)}` };
    });
  }

  async function runImport() {
    await run(async () => {
      const dataset = await importDataset(importSource);
      const [explore, evaluationResult] = await Promise.all([exploreDataset(dataset.id), evaluateDataset(dataset.id)]);
      return { explorationResult: explore, evaluationResult, demoSourceLabel: `Imported ${importSourceLabel(importSource)}` };
    });
  }

  async function runEndToEndDemo() {
    await run(async () => {
      let dataset;
      let sourceLabel = "";
      try {
        dataset = await importDataset(importSource);
        sourceLabel = `Imported ${importSourceLabel(importSource)}`;
      } catch {
        dataset = await createSyntheticDataset("multi_service_root_cause", 220, 42);
        sourceLabel = "Synthetic full coverage fallback";
      }
      const [explore, evaluationResult] = await Promise.all([exploreDataset(dataset.id), evaluateDataset(dataset.id)]);
      return { explorationResult: explore, evaluationResult, demoSourceLabel: sourceLabel };
    });
  }

  async function runUpload(file: File | null) {
    if (!file) return;
    await run(async () => {
      const dataset = await uploadDataset(file);
      const [explore, evaluationResult] = await Promise.all([exploreDataset(dataset.id), evaluateDataset(dataset.id)]);
      return { explorationResult: explore, evaluationResult, demoSourceLabel: `Uploaded ${dataset.filename}` };
    });
  }

  async function run(action: () => Promise<RunResult>) {
    setStatus("loading");
    setError("");
    try {
      const result = await action();
      setExploration(result.explorationResult);
      setEvaluation(result.evaluationResult);
      setSelectedFindingId(result.evaluationResult.findings[0]?.id ?? null);
      setDemoSourceLabel(result.demoSourceLabel ?? "Manual evaluation");
      const defaultQuestion = result.evaluationResult.querySuggestions[0] ?? "What is wrong with these logs?";
      setQueryQuestion(defaultQuestion);
      setQueryAnswer(null);
      await askLogs(result.evaluationResult.evaluationId, defaultQuestion);
      setStatus("ready");
    } catch (caught) {
      setStatus("error");
      setError(caught instanceof Error ? caught.message : "Analysis failed.");
    } finally {
      void refreshElasticStatus();
    }
  }

  async function askLogs(evaluationId: string, question: string) {
    setQueryLoading(true);
    try {
      setQueryAnswer(await queryEvaluation(evaluationId, question));
    } catch {
      setQueryAnswer(null);
    } finally {
      setQueryLoading(false);
    }
  }

  async function runQuery() {
    if (!evaluation || queryQuestion.trim().length < 3) return;
    await askLogs(evaluation.evaluationId, queryQuestion);
  }

  async function refreshElasticStatus() {
    try {
      setElasticStatus(await getElasticStatus());
    } catch {
      setElasticStatus(null);
    }
  }

  return (
    <main className="app-shell">
      <header className="topbar">
        <Brand />
        <div className="topbar-status">
          <div className="status-pill">
            <span className={`status-dot ${status}`} />
            {statusLabel(status)}
          </div>
          <div className={`status-pill ${elasticStatus?.available ? "elastic-ready" : "elastic-offline"}`}>
            <span className={`status-dot ${elasticStatus?.available ? "ready" : "error"}`} />
            {elasticStatus?.available ? "Elastic connected" : "Elastic fallback"}
          </div>
        </div>
      </header>

      <WorkflowRibbon evaluation={evaluation} exploration={exploration} elasticStatus={elasticStatus} />

      <section className="workspace">
        <aside className="panel control-panel">
          <SectionTitle icon={<Database size={16} />} title="Dataset" />

          <div className="demo-run-box">
            <strong>Day 2 milestone 2</strong>
            <span>Logs to anomalies to prediction to action</span>
            <button className="primary-button" onClick={runEndToEndDemo} disabled={status === "loading"}>
              <Play size={16} />
              Run end-to-end demo
            </button>
          </div>

          <div className="divider" />

          <label className="field">
            <span>Synthetic fixture</span>
            <select value={scenario} onChange={(event) => setScenario(event.target.value)}>
              {syntheticScenarios.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          <button className="primary-button" onClick={runSynthetic} disabled={status === "loading"}>
            <Play size={16} />
            Run synthetic
          </button>

          <div className="divider" />

          <label className="field">
            <span>External import</span>
            <select value={importSource} onChange={(event) => setImportSource(event.target.value)}>
              {importSources.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          <button className="secondary-button" onClick={runImport} disabled={status === "loading"}>
            <RefreshCw size={16} />
            Import local dataset
          </button>

          <div className="divider" />

          <label className="upload-box">
            <FileUp size={18} />
            <span>Upload log file</span>
            <input
              type="file"
              accept=".log,.txt,.csv,.jsonl,.json"
              onChange={(event) => runUpload(event.target.files?.[0] ?? null)}
            />
          </label>

          {error ? (
            <div className="error-box">
              <AlertTriangle size={16} />
              <span>{error}</span>
            </div>
          ) : null}

          <SummaryCards evaluation={evaluation} />
          <ElasticStackPanel status={elasticStatus} evaluation={evaluation} onRefresh={refreshElasticStatus} />
        </aside>

        <section className="panel log-panel">
          <div className="panel-heading">
            <div>
              <h2>Workspace</h2>
              <p>{evaluation ? evaluation.dataset.filename : "No evaluation loaded"}</p>
            </div>
            {evaluation ? <span className="muted">{evaluation.dataset.lineCount} lines</span> : null}
          </div>
          {evaluation ? (
            <>
              <DemoSummary evaluation={evaluation} exploration={exploration} demoSourceLabel={demoSourceLabel} />
              <LogViewer evaluation={evaluation} selectedFinding={selectedFinding} />
            </>
          ) : (
            <div className="empty-state">Run a fixture, import a local dataset, or upload logs.</div>
          )}
        </section>

        <aside className="right-stack">
          <section className="panel">
            <div className="panel-heading tight">
              <h2>Exploration</h2>
              {exploration ? <span className="muted">{exploration.parsedLineCount} parsed</span> : null}
            </div>
            <ExplorationPanel exploration={exploration} />
          </section>

          <section className="panel coverage-panel">
            <div className="panel-heading tight">
              <h2>Dataset compliance</h2>
              {exploration ? <span className="muted">{exploration.compliance.summary}</span> : null}
            </div>
            <DatasetCompliancePanel exploration={exploration} />
          </section>

          <section className="panel coverage-panel">
            <div className="panel-heading tight">
              <h2>Scenario coverage</h2>
              {evaluation ? <span className="muted">{coverageSummary(evaluation)}</span> : null}
            </div>
            <ScenarioCoveragePanel evaluation={evaluation} />
          </section>

          <section className="panel training-panel">
            <div className="panel-heading tight">
              <h2>Training</h2>
              {evaluation?.trainingReport ? <span className="muted">{evaluation.trainingReport.status}</span> : null}
            </div>
            <TrainingPanel evaluation={evaluation} />
          </section>

          <section className="panel scope-panel">
            <div className="panel-heading tight">
              <h2>Out of scope</h2>
            </div>
            <OutOfScopePanel />
          </section>

          <section className="panel day2-panel">
            <div className="panel-heading tight">
              <h2>Day 2: Predict & Recommend</h2>
              {evaluation ? <span className="muted">{evaluation.predictions.length} prediction(s)</span> : null}
            </div>
            <Day2Panel evaluation={evaluation} />
          </section>

          <section className="panel stretch-panel">
            <div className="panel-heading tight">
              <h2>Service health</h2>
            </div>
            <ServiceHealthPanel evaluation={evaluation} />
          </section>

          <section className="panel stretch-panel">
            <div className="panel-heading tight">
              <h2>Root cause graph</h2>
            </div>
            <RootCausePanel evaluation={evaluation} />
          </section>

          <section className="panel stretch-panel">
            <div className="panel-heading tight">
              <h2>Forecast</h2>
            </div>
            <ForecastPanel evaluation={evaluation} />
          </section>

          <section className="panel stretch-panel">
            <div className="panel-heading tight">
              <h2>Ask logs</h2>
            </div>
            <AskLogsPanel
              evaluation={evaluation}
              question={queryQuestion}
              answer={queryAnswer}
              loading={queryLoading}
              onQuestionChange={setQueryQuestion}
              onAsk={runQuery}
            />
          </section>

          <section className="panel">
            <div className="panel-heading tight">
              <h2>Findings</h2>
              {evaluation ? <span className="muted">{evaluation.findings.length}</span> : null}
            </div>
            <FindingList
              findings={evaluation?.findings ?? []}
              selectedId={selectedFinding?.id ?? null}
              onSelect={setSelectedFindingId}
            />
          </section>

          <section className="panel">
            <div className="panel-heading tight">
              <h2>Evidence</h2>
            </div>
            <EvidencePanel finding={selectedFinding} evidenceById={evidenceById} />
          </section>

          <section className="panel">
            <div className="panel-heading tight">
              <h2>Trends</h2>
            </div>
            <TrendPanel evaluation={evaluation} />
          </section>

          <section className="panel">
            <div className="panel-heading tight">
              <h2>Risk</h2>
            </div>
            <RiskPanel evaluation={evaluation} />
          </section>
        </aside>
      </section>
    </main>
  );
}

function SectionTitle({ icon, title }: { icon: ReactNode; title: string }) {
  return (
    <div className="section-title">
      {icon}
      <h2>{title}</h2>
    </div>
  );
}

function WorkflowRibbon({
  evaluation,
  exploration,
  elasticStatus
}: {
  evaluation: EvaluationResponse | null;
  exploration: DatasetExploration | null;
  elasticStatus: ElasticStatus | null;
}) {
  const topFinding = evaluation?.findings[0];
  const topPrediction = evaluation?.predictions[0];
  const topAction = evaluation?.preventiveActions[0];
  const stages = [
    {
      label: "Logs ingested",
      value: evaluation ? `${evaluation.dataset.lineCount} lines` : "waiting",
      complete: Boolean(evaluation)
    },
    {
      label: "Structured in Elasticsearch",
      value: evaluation?.trace.storageBackend ?? (elasticStatus?.available ? "connected" : "waiting"),
      complete: Boolean(evaluation?.trace.storageBackend === "elasticsearch")
    },
    {
      label: "LangGraph workflow",
      value: evaluation?.trace.orchestrator ?? "waiting",
      complete: Boolean(evaluation?.trace.orchestrator === "langgraph")
    },
    {
      label: "Anomalies detected",
      value: topFinding ? `Lines ${topFinding.lineStart}-${topFinding.lineEnd}` : "waiting",
      complete: Boolean(topFinding)
    },
    {
      label: "Incident predicted",
      value: topPrediction ? `${topPrediction.incidentType} ${percent(topPrediction.risk)}` : "waiting",
      complete: Boolean(topPrediction)
    },
    {
      label: "Action recommended",
      value: topAction ? `Lines ${topAction.lineStart}-${topAction.lineEnd}` : "waiting",
      complete: Boolean(topAction)
    }
  ];
  return (
    <section className="workflow-ribbon">
      {stages.map((stage, index) => (
        <div className={`workflow-stage ${stage.complete ? "complete" : ""}`} key={stage.label}>
          <span>{index + 1}</span>
          <strong>{stage.label}</strong>
          <em>{stage.value}</em>
        </div>
      ))}
      <div className="workflow-meta">
        <strong>{exploration ? `${exploration.parsedLineCount} parsed` : "No dataset loaded"}</strong>
        <span>{elasticStatus?.message ?? "Elastic status unavailable"}</span>
      </div>
    </section>
  );
}

function SummaryCards({ evaluation }: { evaluation: EvaluationResponse | null }) {
  const cards = [
    ["Lines", evaluation?.summary.lineCount ?? 0],
    ["Findings", evaluation?.summary.findingCount ?? 0],
    ["Evidence", evaluation?.summary.evidenceCount ?? 0],
    ["Confidence", percent(Number(evaluation?.summary.confidence ?? 0))]
  ];
  return (
    <div className="summary-grid">
      {cards.map(([label, value]) => (
        <div className="summary-card" key={label}>
          <span>{label}</span>
          <strong>{value}</strong>
        </div>
      ))}
    </div>
  );
}

function DemoSummary({
  evaluation,
  exploration,
  demoSourceLabel
}: {
  evaluation: EvaluationResponse;
  exploration: DatasetExploration | null;
  demoSourceLabel: string;
}) {
  const anomaly = evaluation.findings[0];
  const prediction = evaluation.predictions[0];
  const action = evaluation.preventiveActions[0];
  return (
    <section className="demo-summary">
      <div className="demo-summary-heading">
        <div>
          <h2>End-to-end demonstration</h2>
          <p>{demoSourceLabel}</p>
        </div>
        <span>{evaluation.trace.storageBackend}</span>
      </div>
      <div className="demo-summary-grid">
        <SummaryMetric label="Dataset" value={evaluation.dataset.filename} detail={`${evaluation.dataset.lineCount} ${evaluation.dataset.datasetKind} logs`} />
        <SummaryMetric label="Structured fields" value={`${exploration?.fields.length ?? 0}`} detail={`${exploration?.sessionCount ?? 0} sessions`} />
        <SummaryMetric
          label="Anomaly"
          value={anomaly?.title ?? "None"}
          detail={anomaly ? `Lines ${anomaly.lineStart}-${anomaly.lineEnd}` : "No evidence"}
        />
        <SummaryMetric
          label="Prediction"
          value={prediction?.incidentType ?? "None"}
          detail={prediction ? `${percent(prediction.risk)} risk` : "No prediction"}
        />
        <SummaryMetric
          label="Recommended action"
          value={action?.ownerHint ?? "None"}
          detail={action ? `Evidence lines ${action.lineStart}-${action.lineEnd}` : "No action"}
        />
      </div>
      <AgentWorkflow agents={evaluation.trace.agentsRun} />
    </section>
  );
}

function SummaryMetric({ label, value, detail }: { label: string; value: string; detail: string }) {
  return (
    <article>
      <span>{label}</span>
      <strong>{value}</strong>
      <em>{detail}</em>
    </article>
  );
}

function AgentWorkflow({ agents }: { agents: string[] }) {
  return (
    <div className="agent-workflow">
      {agents.map((agent, index) => (
        <div key={`${agent}-${index}`}>
          <span>{index + 1}</span>
          <strong>{agentLabel(agent)}</strong>
        </div>
      ))}
    </div>
  );
}

function ElasticStackPanel({
  status,
  evaluation,
  onRefresh
}: {
  status: ElasticStatus | null;
  evaluation: EvaluationResponse | null;
  onRefresh: () => void;
}) {
  const backend = evaluation?.trace.storageBackend ?? "memory";
  return (
    <div className="elastic-stack">
      <div className="elastic-stack-heading">
        <div>
          <strong>Elastic Stack</strong>
          <span>{status?.message ?? "Status not loaded."}</span>
        </div>
        <button className="icon-button" onClick={onRefresh} aria-label="Refresh Elastic status">
          <RefreshCw size={14} />
        </button>
      </div>
      <div className="elastic-meter">
        <Server size={15} />
        <span>{status?.available ? "Elasticsearch source of truth" : "Memory fallback active"}</span>
      </div>
      <div className="elastic-facts">
        <div>
          <span>Mode</span>
          <strong>{status?.mode ?? "unknown"}</strong>
        </div>
        <div>
          <span>Backend</span>
          <strong>{backend}</strong>
        </div>
        <div>
          <span>Indices</span>
          <strong>{status?.indexCount ?? 0}</strong>
        </div>
        <div>
          <span>Docs</span>
          <strong>{status?.documentCount ?? 0}</strong>
        </div>
      </div>
      <div className="toolchain-list">
        {(status?.toolchain ?? []).map((tool) => (
          <article key={tool.name}>
            <strong>{tool.name}</strong>
            <span>{tool.role}</span>
            <em>{tool.output}</em>
          </article>
        ))}
      </div>
      {status?.kibanaUrl ? (
        <a className="kibana-link" href={status.kibanaUrl} target="_blank" rel="noreferrer">
          Open Kibana
        </a>
      ) : null}
    </div>
  );
}

function FindingList({
  findings,
  selectedId,
  onSelect
}: {
  findings: Finding[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  if (!findings.length) {
    return <div className="empty-small">No findings yet.</div>;
  }
  return (
    <div className="finding-list">
      {findings.map((finding) => (
        <button
          key={finding.id}
          className={`finding-row ${finding.id === selectedId ? "selected" : ""}`}
          onClick={() => onSelect(finding.id)}
        >
          <span className={`severity ${finding.severity}`}>{finding.severity}</span>
          <span className="finding-title">{finding.title}</span>
          <span className="line-range">Lines {finding.lineStart}-{finding.lineEnd}</span>
          <span className="confidence">{percent(finding.confidence)}</span>
        </button>
      ))}
    </div>
  );
}

function EvidencePanel({
  finding,
  evidenceById
}: {
  finding: Finding | null;
  evidenceById: Map<string, Evidence>;
}) {
  if (!finding) {
    return <div className="empty-small">Select a finding.</div>;
  }
  const evidence = finding.primaryEvidence.map((id) => evidenceById.get(id)).filter(Boolean) as Evidence[];
  return (
    <div className="evidence-panel">
      <div className="explain-grid">
        <ExplainItem label="What" value={finding.what || finding.title} />
        <ExplainItem label="Why" value={finding.why || finding.explanation} />
        <ExplainItem label="When" value={finding.when || `Lines ${finding.lineStart}-${finding.lineEnd}`} />
        <ExplainItem label="How" value={finding.how || "Weighted agent evidence fusion."} />
      </div>
      {finding.elasticExplain ? <div className="elastic-explain">{finding.elasticExplain}</div> : null}
      <div className="recommendation">{finding.recommendation}</div>
      <div className="score-breakdown">
        {Object.entries(finding.scoreBreakdown).map(([key, value]) => (
          <div key={key}>
            <span>{labelize(key)}</span>
            <strong>{value.toFixed(2)}</strong>
          </div>
        ))}
      </div>
      {evidence.map((item) => (
        <article className="evidence-card" key={item.id}>
          <div>
            <strong>{labelize(item.agent)}</strong>
            <span>Lines {item.lineStart}-{item.lineEnd}</span>
          </div>
          <p>{item.message}</p>
          <div className="evidence-detail">
            <ExplainItem label="What" value={item.what || item.message} />
            <ExplainItem label="Why" value={item.why || "Agent score crossed anomaly threshold."} />
            <ExplainItem label="When" value={item.when || `Lines ${item.lineStart}-${item.lineEnd}`} />
            <ExplainItem label="How" value={item.how || "Parsed line evidence with preserved line numbers."} />
          </div>
          {item.elasticExplain ? <div className="elastic-explain">{item.elasticExplain}</div> : null}
          <code>{item.excerpt}</code>
        </article>
      ))}
    </div>
  );
}

function ExplainItem({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function ExplorationPanel({ exploration }: { exploration: DatasetExploration | null }) {
  if (!exploration) {
    return <div className="empty-small">Load a dataset to inspect schema and structure.</div>;
  }
  return (
    <div className="exploration-panel">
      <div className="pill-row">
        {exploration.fields.map((field) => (
          <span className="field-pill" key={field}>
            {field}
          </span>
        ))}
      </div>
      <MiniCount title="Services" items={exploration.services} />
      <MiniCount title="Components" items={exploration.components} />
      <MiniCount title="Events" items={exploration.eventTemplates.slice(0, 5)} />
      <div className="metric-row">
        <strong>Sessions</strong>
        <span>{exploration.sessionCount}</span>
      </div>
      {exploration.metrics.length ? (
        <div className="metric-list">
          {exploration.metrics.slice(0, 4).map((metric) => (
            <div className="metric-row" key={metric.name}>
              <strong>{metric.name}</strong>
              <span>{Math.round(metric.min)}-{Math.round(metric.max)}</span>
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}

function DatasetCompliancePanel({ exploration }: { exploration: DatasetExploration | null }) {
  if (!exploration) {
    return <div className="empty-small">Load a dataset to check slide requirements.</div>;
  }
  return (
    <div className="coverage-list">
      {exploration.compliance.checks.map((check) => (
        <article className={check.satisfied ? "covered" : "missing"} key={check.id}>
          <div>
            <span>{check.satisfied ? "Met" : "Gap"}</span>
            <strong>{check.label}</strong>
          </div>
          <p>{check.detail}</p>
          <em>{check.evidence}</em>
        </article>
      ))}
    </div>
  );
}

function ScenarioCoveragePanel({ evaluation }: { evaluation: EvaluationResponse | null }) {
  if (!evaluation) {
    return <div className="empty-small">Run an evaluation to map required scenarios.</div>;
  }
  return (
    <div className="coverage-list">
      {evaluation.scenarioCoverage.map((item) => (
        <article className={item.covered ? "covered" : "missing"} key={item.id}>
          <div>
            <span>{item.covered ? "Covered" : "Missing"}</span>
            <strong>{item.label}</strong>
          </div>
          <p>{item.observedSignal}</p>
          <em>Lines {item.lineStart}-{item.lineEnd}</em>
        </article>
      ))}
    </div>
  );
}

function TrainingPanel({ evaluation }: { evaluation: EvaluationResponse | null }) {
  const report = evaluation?.trainingReport;
  if (!report) {
    return <div className="empty-small">Run evaluation to train local ML model.</div>;
  }
  return (
    <div className="training-panel-content">
      <article>
        <div>
          <strong>{report.modelType}</strong>
          <span>{report.status}</span>
        </div>
        <p>{report.validationDetail}</p>
      </article>
      <div className="training-facts">
        <div>
          <span>Rows</span>
          <strong>{report.rowsUsed}</strong>
        </div>
        <div>
          <span>Features</span>
          <strong>{report.featureCount}</strong>
        </div>
        <div>
          <span>Threshold</span>
          <strong>{report.anomalyThreshold.toFixed(3)}</strong>
        </div>
        <div>
          <span>Validation</span>
          <strong>{report.validationHit ? "hit" : "unlabeled"}</strong>
        </div>
      </div>
      <div className="driver-list">
        {report.topFeatureSignals.map((signal) => (
          <span key={signal}>{signal}</span>
        ))}
      </div>
      <div className="workflow-step-list">
        {(evaluation?.trace.workflowSteps ?? []).map((step) => (
          <span key={step}>{labelize(step)}</span>
        ))}
      </div>
    </div>
  );
}

function OutOfScopePanel() {
  const items = [
    "Full monitoring platform",
    "Dynatrace or Grafana integration",
    "Live production integration",
    "Kubernetes or multi-cluster setup",
    "Shared infrastructure changes"
  ];
  return (
    <div className="scope-list">
      {items.map((item) => (
        <span key={item}>{item}</span>
      ))}
    </div>
  );
}

function MiniCount({ title, items }: { title: string; items: Array<{ name: string; count: number }> }) {
  return (
    <div className="mini-count">
      <strong>{title}</strong>
      {items.length ? (
        items.slice(0, 4).map((item) => (
          <div key={`${title}-${item.name}`}>
            <span>{item.name}</span>
            <em>{item.count}</em>
          </div>
        ))
      ) : (
        <span className="muted">None detected</span>
      )}
    </div>
  );
}

function LogViewer({
  evaluation,
  selectedFinding
}: {
  evaluation: EvaluationResponse;
  selectedFinding: Finding | null;
}) {
  const evidenceLines = useMemo(() => {
    const ranges = evaluation.findings.map((finding) => [finding.lineStart, finding.lineEnd]);
    return new Set(ranges.flatMap(([start, end]) => range(start, end)));
  }, [evaluation]);
  const predictionLines = useMemo(() => {
    const predictionRanges = evaluation.predictions.map((prediction) => [prediction.lineStart, prediction.lineEnd]);
    const actionRanges = evaluation.preventiveActions.map((action) => [action.lineStart, action.lineEnd]);
    return new Set([...predictionRanges, ...actionRanges].flatMap(([start, end]) => range(start, end)));
  }, [evaluation]);
  const selectedLines = selectedFinding ? new Set(range(selectedFinding.lineStart, selectedFinding.lineEnd)) : new Set<number>();
  const lines = useMemo(() => {
    if (!evaluation.logLines.length) return [{ originalLineNo: 1, raw: "No log lines available.", severity: "info" as const }];
    return evaluation.logLines.slice(0, 500);
  }, [evaluation]);

  return (
    <div className="log-viewer">
      {lines.map((line) => {
        const lineNumber = line.originalLineNo;
        const isSelected = selectedLines.has(lineNumber);
        const isFinding = evidenceLines.has(lineNumber);
        const isPrediction = predictionLines.has(lineNumber);
        return (
          <div
            className={`log-line ${line.severity} ${isSelected ? "selected" : ""} ${isFinding ? "finding" : ""} ${isPrediction ? "prediction" : ""}`}
            key={`${lineNumber}-${line.raw}`}
          >
            <span className="line-no">{lineNumber}</span>
            <span className="line-text">{line.raw}</span>
          </div>
        );
      })}
    </div>
  );
}

function TrendPanel({ evaluation }: { evaluation: EvaluationResponse | null }) {
  const trends = evaluation?.trends ?? [];
  if (!trends.length) return <div className="empty-small">No trend data.</div>;
  return (
    <div className="trend-list">
      {trends.slice(0, 10).map((point) => (
        <div className="trend-row" key={point.window}>
          <span>{point.lineStart}-{point.lineEnd}</span>
          <div className="bar-track">
            <div className="bar-fill" style={{ width: `${Math.max(4, point.risk * 100)}%` }} />
          </div>
          <strong>{percent(point.risk)}</strong>
        </div>
      ))}
    </div>
  );
}

function RiskPanel({ evaluation }: { evaluation: EvaluationResponse | null }) {
  const risks = evaluation?.risks ?? [];
  if (!risks.length) return <div className="empty-small">No risk score.</div>;
  return (
    <div className="risk-list">
      {risks.map((risk) => (
        <article className="risk-card" key={`${risk.label}-${risk.lineStart}`}>
          <div>
            <strong>{risk.label}</strong>
            <span>Lines {risk.lineStart}-{risk.lineEnd}</span>
          </div>
          <div className="risk-meter">
            <div style={{ width: `${risk.risk * 100}%` }} />
          </div>
          <span>{percent(risk.risk)}</span>
        </article>
      ))}
    </div>
  );
}

function Day2Panel({ evaluation }: { evaluation: EvaluationResponse | null }) {
  if (!evaluation) {
    return <div className="empty-small">Run an evaluation to generate predictions.</div>;
  }
  const prediction = evaluation.predictions[0];
  if (!prediction) {
    return <div className="empty-small">No incident prediction above threshold.</div>;
  }
  const actions = evaluation.preventiveActions.filter((action) => action.predictionId === prediction.id);
  const correlation = evaluation.correlations.find((item) => prediction.correlationIds.includes(item.id));
  return (
    <div className="day2-content">
      <article className="prediction-card">
        <div className="prediction-topline">
          <span className={`severity ${prediction.severity}`}>{prediction.severity}</span>
          <strong>{prediction.incidentType}</strong>
          <em>{percent(prediction.risk)}</em>
        </div>
        <div className="prediction-facts">
          <div>
            <span>Service</span>
            <strong>{prediction.affectedService}</strong>
          </div>
          <div>
            <span>Component</span>
            <strong>{prediction.affectedComponent ?? "unknown"}</strong>
          </div>
          <div>
            <span>Window</span>
            <strong>Lines {prediction.lineStart}-{prediction.lineEnd}</strong>
          </div>
          <div>
            <span>Expected</span>
            <strong>{prediction.expectedWindow}</strong>
          </div>
        </div>
        <div className="explain-grid compact">
          <ExplainItem label="What" value={prediction.what} />
          <ExplainItem label="Why" value={prediction.why} />
          <ExplainItem label="When" value={prediction.when} />
          <ExplainItem label="How" value={prediction.how} />
        </div>
        <p>{prediction.explanation}</p>
        {correlation ? (
          <div className="correlation-card">
            <strong>{correlation.title}</strong>
            <span>{correlation.why}</span>
            <em>{correlation.drivers.join(" | ")}</em>
          </div>
        ) : null}
      </article>

      <div className="action-list">
        <strong>Recommended preventive actions</strong>
        {actions.map((action) => (
          <article key={action.id}>
            <div>
              <span className={`severity ${action.priority}`}>{action.priority}</span>
              <strong>{action.ownerHint}</strong>
            </div>
            <p>{action.action}</p>
            <em>{action.expectedImpact}</em>
            <span>Evidence lines {action.lineStart}-{action.lineEnd}</span>
          </article>
        ))}
      </div>
    </div>
  );
}

function ServiceHealthPanel({ evaluation }: { evaluation: EvaluationResponse | null }) {
  if (!evaluation) {
    return <div className="empty-small">Run end-to-end demo to score service health.</div>;
  }
  const rows = serviceHealthRows(evaluation);
  if (!rows.length) {
    return <div className="empty-small">No service risk above baseline.</div>;
  }
  return (
    <div className="service-health-list">
      {rows.map((row) => (
        <article key={`${row.service}-${row.component}-${row.lineStart}`}>
          <div>
            <strong>{row.service}</strong>
            <span>{row.component}</span>
          </div>
          <div className="risk-meter">
            <div style={{ width: `${row.risk * 100}%` }} />
          </div>
          <footer>
            <span>Lines {row.lineStart}-{row.lineEnd}</span>
            <em>{percent(row.risk)}</em>
          </footer>
        </article>
      ))}
    </div>
  );
}

function RootCausePanel({ evaluation }: { evaluation: EvaluationResponse | null }) {
  const graph = evaluation?.rootCauseGraph;
  if (!graph) {
    return <div className="empty-small">No root-cause graph available.</div>;
  }
  return (
    <div className="root-cause-panel">
      <article className="root-cause-card">
        <div>
          <strong>{graph.rootCause}</strong>
          <span>{percent(graph.confidence)}</span>
        </div>
        <p>{graph.summary}</p>
        <em>Lines {graph.lineStart}-{graph.lineEnd}</em>
      </article>
      <div className="graph-node-list">
        {graph.nodes.slice(0, 7).map((node) => (
          <div className={`graph-node ${node.nodeType}`} key={node.id}>
            <span>{nodeTypeLabel(node.nodeType)}</span>
            <strong>{node.label}</strong>
            <em>Lines {node.lineStart}-{node.lineEnd}</em>
          </div>
        ))}
      </div>
      <div className="graph-edge-count">{graph.edges.length} linked relationship(s)</div>
    </div>
  );
}

function ForecastPanel({ evaluation }: { evaluation: EvaluationResponse | null }) {
  const forecast = evaluation?.forecast;
  if (!forecast) {
    return <div className="empty-small">No forecast available.</div>;
  }
  return (
    <div className="forecast-panel">
      <div className="forecast-topline">
        <strong>{forecast.title}</strong>
        <span className={`direction ${forecast.direction}`}>{forecast.direction}</span>
      </div>
      <div className="forecast-meter">
        <div style={{ width: `${forecast.risk * 100}%` }} />
      </div>
      <div className="forecast-facts">
        <div>
          <span>Risk</span>
          <strong>{percent(forecast.risk)}</strong>
        </div>
        <div>
          <span>Confidence</span>
          <strong>{percent(forecast.confidence)}</strong>
        </div>
      </div>
      <p>{forecast.timeToFailure}</p>
      <div className="driver-list">
        {forecast.drivers.map((driver) => (
          <span key={driver}>{driver}</span>
        ))}
      </div>
      <div className="explain-grid compact">
        <ExplainItem label="What" value={forecast.what} />
        <ExplainItem label="Why" value={forecast.why} />
        <ExplainItem label="How" value={forecast.how} />
      </div>
    </div>
  );
}

function AskLogsPanel({
  evaluation,
  question,
  answer,
  loading,
  onQuestionChange,
  onAsk
}: {
  evaluation: EvaluationResponse | null;
  question: string;
  answer: QueryResponse | null;
  loading: boolean;
  onQuestionChange: (value: string) => void;
  onAsk: () => void;
}) {
  if (!evaluation) {
    return <div className="empty-small">Run an evaluation before asking log questions.</div>;
  }
  return (
    <div className="ask-panel">
      <label className="query-field">
        <span>Question</span>
        <textarea value={question} onChange={(event) => onQuestionChange(event.target.value)} rows={3} />
      </label>
      <button className="secondary-button" onClick={onAsk} disabled={loading || question.trim().length < 3}>
        <Search size={16} />
        {loading ? "Searching" : "Ask"}
      </button>
      {answer ? (
        <article className="query-answer">
          <strong>{answer.answer}</strong>
          <div className="explain-grid compact">
            <ExplainItem label="What" value={answer.what} />
            <ExplainItem label="Why" value={answer.why} />
            <ExplainItem label="When" value={answer.when} />
            <ExplainItem label="How" value={answer.how} />
          </div>
          <div className="citation-list">
            {answer.citations.map((citation) => (
              <code key={citation.evidenceId}>
                Lines {citation.lineStart}-{citation.lineEnd}: {citation.excerpt}
              </code>
            ))}
          </div>
        </article>
      ) : null}
    </div>
  );
}

function statusLabel(status: Status) {
  if (status === "loading") return "Running";
  if (status === "error") return "Needs attention";
  if (status === "ready") return "Ready";
  return "Idle";
}

function percent(value: number) {
  return `${Math.round(value * 100)}%`;
}

function coverageSummary(evaluation: EvaluationResponse) {
  const covered = evaluation.scenarioCoverage.filter((item) => item.covered).length;
  return `${covered}/${evaluation.scenarioCoverage.length} covered`;
}

function range(start: number, end: number) {
  return Array.from({ length: end - start + 1 }, (_, index) => start + index);
}

function labelize(value: string) {
  return value.replaceAll("_", " ");
}

function scenarioLabel(value: string) {
  return syntheticScenarios.find((item) => item.value === value)?.label ?? labelize(value);
}

function importSourceLabel(value: string) {
  return importSources.find((item) => item.value === value)?.label ?? labelize(value);
}

function agentLabel(value: string) {
  const labels: Record<string, string> = {
    openstack_sequence: "OpenStack sequence",
    openstack_timeseries: "OpenStack time-series",
    hdfs_session: "HDFS session",
    bgl_line: "BGL localizer",
    ml_anomaly_agent: "ML Anomaly Agent",
    correlation_agent: "Correlation Agent",
    prediction_agent: "Prediction Agent",
    root_cause_agent: "Root Cause Agent",
    forecast_agent: "Forecast Agent",
    query_agent: "Query Agent",
    evaluator: "Evaluator"
  };
  return labels[value] ?? labelize(value);
}

function serviceHealthRows(evaluation: EvaluationResponse) {
  const predictionRows = evaluation.predictions.map((prediction) => ({
    service: prediction.affectedService,
    component: prediction.affectedComponent ?? "unknown",
    risk: prediction.risk,
    lineStart: prediction.lineStart,
    lineEnd: prediction.lineEnd
  }));
  const correlationRows = evaluation.correlations.map((correlation) => ({
    service: correlation.service ?? "unknown service",
    component: correlation.component ?? correlation.session ?? "mixed component",
    risk: correlation.confidence,
    lineStart: correlation.lineStart,
    lineEnd: correlation.lineEnd
  }));
  return [...predictionRows, ...correlationRows]
    .sort((left, right) => right.risk - left.risk)
    .slice(0, 5);
}

function nodeTypeLabel(value: string) {
  const labels: Record<string, string> = {
    finding: "Finding",
    evidence: "Evidence",
    correlation: "Correlation",
    prediction: "Prediction",
    action: "Action"
  };
  return labels[value] ?? labelize(value);
}
