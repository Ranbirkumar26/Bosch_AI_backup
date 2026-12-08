# LogPulse Demo Coverage Checklist

Video: `demo/logpulse_full_demo.mp4`

## Covered In Video

- LogPulse purpose: historical logs to predictive incident intelligence.
- Core flow: ingest logs, parse/structure logs, detect anomalies, correlate evidence, predict incident, recommend action.
- Day 1 Milestone 1: dataset switcher, real BGL import, HDFS/OpenStack/BGL availability, schema/fields, services/components, events, sessions, metrics, compliance panel.
- Day 1 Milestone 2: anomaly findings, warning/error trends, risk, lineStart/lineEnd, cited evidence, What/Why/When/How explanations.
- Day 2 Milestone 1: correlation, prediction, risk, affected service/component, expected window, preventive recommendation.
- Day 2 Milestone 2: workflow ribbon from logs to Elasticsearch to LangGraph to anomaly to incident prediction to action.
- Stretch goals: root cause graph, forecast/time-to-failure, Ask logs natural language answer, service health, risk dashboard.
- Scenario coverage: increasing errors, CPU/memory rise, multi-service root cause, response-time spike, normal spike versus real anomaly.
- Dataset requirements: application/infrastructure logs, timestamps, component IDs, warning/error events, metrics, normal/abnormal periods, validation evidence.
- Out-of-scope boundaries: no full monitoring platform, no Grafana/Dynatrace, no live production integration, no Kubernetes/multi-cluster setup, no shared infrastructure changes.

## Verification

- Frontend build passed.
- Backend tests passed: 19 tests.
- Elasticsearch strict mode connected during recording.
- Final MP4 duration: 95.28 seconds.
- Final MP4 resolution: 1440x960.
