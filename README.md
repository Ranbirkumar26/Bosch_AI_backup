# LogPulse

Predictive incident intelligence MVP for historical logs. The day-1 build focuses on anomaly localisation:

```text
log collection -> suspicious session/window -> exact lines -> evidence-backed diagnosis
```

## Run locally

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
pytest
uvicorn backend.app.api.main:app --reload
```

In another shell:

```bash
cd frontend
npm install
npm run dev
```

Backend API runs at `http://127.0.0.1:8000`. Frontend runs at `http://127.0.0.1:5173`.

## Run with Elastic Stack

```bash
cp .env.example .env
docker compose -f docker-compose.elastic.yml up -d
LOGPULSE_ELASTIC_MODE=strict uvicorn backend.app.api.main:app --reload
```

Elasticsearch runs at `http://127.0.0.1:9200`. Kibana runs at `http://127.0.0.1:5601`.

Elastic-backed flow:

```text
logs ingested -> Elasticsearch ingest pipeline -> indexed structured logs -> dashboard search and aggregations -> anomaly evidence -> _explain-backed findings
```

Day-2 demo flow:

```text
logs -> structured fields -> anomaly findings -> predicted incident -> preventive action -> root cause graph -> forecast -> cited query answer
```

Stretch panels in the dashboard are deterministic and evidence-only:

- Service health and risk by affected service/component.
- Root-cause graph linking evidence, finding, correlation, prediction, and action nodes.
- Forecast panel with risk direction, time-to-failure text, and cited line range.
- Ask logs query panel using stored evaluation evidence and cited log lines.
- Dataset compliance panel proving timestamps, service/component IDs, warnings/errors, metrics, normal/abnormal periods, and known failure labels.
- Scenario coverage panel proving increasing errors, CPU or memory rise, multi-service root cause, response-time spike, and normal spike separation.
- Out-of-scope panel listing excluded monitoring platform, Dynatrace/Grafana, live production, Kubernetes, and shared infrastructure work.
- LangGraph workflow trace showing parse, base agents, ML training, fusion, prediction, root cause, and forecast stages.
- Training panel showing scikit-learn IsolationForest status, rows trained, feature count, threshold, validation result, and top feature signals.

`LOGPULSE_ELASTIC_MODE=auto` keeps the demo usable when Docker is down. `LOGPULSE_ELASTIC_MODE=strict` requires Elasticsearch for ingest, exploration, evaluation, and evidence retrieval.

The local compose file binds only to `127.0.0.1` and disables Elastic security for hackathon demo speed. Production must enable TLS, auth, index privileges, snapshots, and encrypted disks through deployment configuration.

## Dataset imports

Synthetic fixtures work immediately. To fetch external data targets:

```bash
./scripts/fetch_datasets.sh
```

The app looks under `data/external` for LogHub/AIT/OpenStack files. If not present, import endpoints return a structured error and the synthetic fixtures still work. `scripts/fetch_datasets.sh` clones LogHub, AIT anomaly data, and Kalaki OpenStack locally. Real imports are marked as `datasetKind=real` in API and UI.
