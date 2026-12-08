# LogPulse Demo Script

Target: under 5 minutes.

## Opening

LogPulse is System's Eyes for historical application and infrastructure logs. It ingests logs, parses them into structured records, detects early anomalies, predicts likely incidents, and returns recommended preventive actions with cited evidence.

## Day 1 Milestone 1: Setup and Exploration

Show external import options: OpenStack, HDFS, and BGL. Run LogHub BGL as real data. Point to dataset summary, parsed fields, services, components, event templates, severities, sessions, and dataset compliance.

## Day 1 Milestone 2: Anomaly Detection

Show logs ingested to structured Elasticsearch data, anomaly findings, trends, risk, and cited evidence. Call out lineStart and lineEnd preservation on every finding and evidence card. Explain What, Why, When, and How.

## Day 2 Milestone 1: Predict and Recommend

Show Correlation Agent and Prediction Agent outputs in the Day 2 panel. Explain predicted incident, affected service/component, risk, expected window, confidence, impact, and preventive action.

## Day 2 Milestone 2: End-to-End Demonstration

Show workflow ribbon: logs ingested to structured Elasticsearch records to LangGraph workflow to anomalies to incident prediction to action. Show agent workflow with anomaly, ML, correlation, prediction, root cause, forecast, query, and evaluator agents.

## Stretch Goals and Scenarios

Switch to synthetic multi-service root-cause fixture for full scenario coverage. Show 5/5: increasing errors, CPU/memory rise, multi-service errors with one root, response-time spike, and normal spike versus real anomaly. Show service health, root cause graph, forecast/time-to-failure, and Ask logs natural-language answer.

## Close

Show out-of-scope panel to confirm this is a prototype, not a full monitoring platform or live production integration. End on expected output: logs ingested to structured data to key metrics/trends to early anomalies to prediction and recommendation with evidence.
