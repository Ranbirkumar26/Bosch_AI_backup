# LogPulse Project Notes

## Decision log

- 2026-12-07: Day-1 goal is a working anomaly-localisation MVP, not deep model research.
- 2026-12-07: Backend shell is FastAPI, frontend shell is React/Vite.
- 2026-12-07: Five agents are internal model-service wrappers: OpenStack sequence, OpenStack time-series, HDFS session, BGL line localizer, and Evaluator.
- 2026-12-07: Ingest and parser are modules, not agents.
- 2026-12-07: Real datasets are primary integration targets: OpenStack/Kalaki, HDFS, and BGL. Synthetic data is retained for fixtures, demo fallback, and CPU/memory/latency trends.
- 2026-12-07: Line-number preservation is mandatory. Every finding must include `lineStart` and `lineEnd`.
- 2026-12-07: LLM narrative is optional and evidence-only. It must never decide anomaly status.
- 2026-12-08: Target production architecture is Elastic Stack first: Elasticsearch ingest pipeline, Elasticsearch search and aggregations, Elasticsearch `_explain`, Kibana companion view, and Elastic-backed RAG retrieval.
- 2026-12-08: OpenSearch is not part of the strict Elastic path. Kafka remains deferred until high-volume firehose buffering is needed.
- 2026-12-08: Local demo runs `LOGPULSE_ELASTIC_MODE=auto` by default for resilience and `strict` for Elasticsearch-only presentation mode.
- 2026-12-08: Day-2 Predict & Recommend uses two formal deterministic agents: Correlation Agent groups service/session/windows, Prediction Agent maps correlated evidence to incident risk and preventive actions.
- 2026-12-08: Day-2 End-to-End Demonstration is a guided dashboard flow, not a new backend pipeline: it runs ingest, exploration, evaluation, prediction, and recommendation through existing API responses.
- 2026-12-08: Stretch goals are implemented as thin deterministic agents: Root Cause Agent builds evidence graphs, Forecast Agent estimates short-term risk direction, and Query Agent answers from stored cited evidence only.
- 2026-12-08: Slide coverage proof is explicit in API and dashboard: Dataset Compliance, Scenario Coverage, and Out of Scope panels.
- 2026-12-08: LangGraph is the active workflow orchestrator. CrewAI remains unused because one agentic framework satisfies the slide ask with less LLM/runtime overhead.
- 2026-12-08: scikit-learn IsolationForest is the trainable ML layer. It trains per evaluation on TF-IDF log text plus severity, rarity, rolling error and metric features, then emits line-preserved evidence.
- 2026-12-08: Real datasets were fetched into `data/external`: LogHub HDFS/BGL/OpenStack, AIT anomaly datasets, and Kalaki OpenStack. Synthetic fixtures remain fallback and validation support.

## Deferred features

- "Full deep learning model training for OpenStack, HDFS and BGL."
- "Live production integration."
- "Grafana, Dynatrace or Kubernetes integration."
- "Long-running model registry and benchmark dashboard."
- "Embedding-based semantic log retrieval."
- "Multi-user auth and persistence beyond day-1 local JSON/in-memory state."
- "Paid Elastic ML anomaly jobs and Elastic AI Assistant."
- "Kafka buffering for massive production log firehose."
- "Production TLS/auth hardening for Elasticsearch and Kibana."
