from pathlib import Path


def test_synthetic_dataset_and_evaluation_flow(client) -> None:
    dataset_resp = client.post(
        "/api/datasets/synthetic",
        json={"scenario": "openstack_kalaki", "lineCount": 120, "seed": 7},
    )
    assert dataset_resp.status_code == 200
    dataset_id = dataset_resp.json()["id"]

    explore_resp = client.get(f"/api/datasets/{dataset_id}/explore")
    assert explore_resp.status_code == 200
    exploration = explore_resp.json()
    assert "severity" in exploration["fields"]
    assert "severities" in exploration
    assert exploration["services"]
    assert exploration["compliance"]["checks"]

    eval_resp = client.post("/api/evaluations", json={"datasetId": dataset_id, "topK": 5})

    assert eval_resp.status_code == 200
    payload = eval_resp.json()
    assert payload["findings"]
    assert payload["trends"]
    assert payload["risks"]
    assert payload["correlations"]
    assert payload["predictions"]
    assert payload["preventiveActions"]
    assert payload["rootCauseGraph"]
    assert payload["forecast"]
    assert payload["querySuggestions"]
    assert payload["scenarioCoverage"]
    assert payload["trainingReport"]["status"] == "trained"
    assert payload["trace"]["orchestrator"] == "langgraph"
    assert all("lineStart" in item and "lineEnd" in item for item in payload["findings"])
    assert all("lineStart" in item and "lineEnd" in item for item in payload["predictions"])
    assert payload["rootCauseGraph"]["lineStart"] <= payload["rootCauseGraph"]["lineEnd"]
    assert payload["forecast"]["lineStart"] <= payload["forecast"]["lineEnd"]
    assert all(item["lineStart"] <= item["lineEnd"] for item in payload["scenarioCoverage"])
    assert payload["predictions"][0]["evidenceIds"]
    assert all(payload["findings"][0][key] for key in ["what", "why", "when", "how"])
    assert payload["trace"]["storageBackend"] == "memory"


def test_upload_rejects_empty_file(client) -> None:
    response = client.post("/api/datasets/upload", files={"file": ("empty.log", b"")})

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "empty_file"


def test_upload_fixture_flow(client, fixture_root: Path) -> None:
    content = (fixture_root / "injection_corpus.log").read_bytes()
    dataset_resp = client.post("/api/datasets/upload", files={"file": ("injection_corpus.log", content)})
    assert dataset_resp.status_code == 200

    eval_resp = client.post("/api/evaluations", json={"datasetId": dataset_resp.json()["id"], "topK": 5})
    assert eval_resp.status_code == 200
    assert eval_resp.json()["summary"]["findingCount"] >= 1


def test_missing_external_import_returns_structured_error(client) -> None:
    response = client.post("/api/datasets/import", json={"source": "openstack_kalaki", "maxLines": 100})

    assert response.status_code in {200, 404}
    if response.status_code == 404:
        assert response.json()["detail"]["code"] == "dataset_not_found"


def test_elastic_status_endpoint_is_structured(client) -> None:
    response = client.get("/api/elastic/status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["mode"] == "off"
    assert payload["available"] is False
    assert payload["toolchain"]


def test_model_status_includes_day2_agents(client) -> None:
    response = client.get("/api/models/status")

    assert response.status_code == 200
    names = {item["name"] for item in response.json()}
    assert "correlation_agent" in names
    assert "prediction_agent" in names
    assert "ml_anomaly_agent" in names
    assert "root_cause_agent" in names
    assert "forecast_agent" in names
    assert "query_agent" in names


def test_end_to_end_demo_payload_has_full_chain(client) -> None:
    dataset_resp = client.post(
        "/api/datasets/synthetic",
        json={"scenario": "openstack_kalaki", "lineCount": 180, "seed": 42},
    )
    assert dataset_resp.status_code == 200
    dataset_id = dataset_resp.json()["id"]

    explore_resp = client.get(f"/api/datasets/{dataset_id}/explore")
    eval_resp = client.post("/api/evaluations", json={"datasetId": dataset_id, "topK": 10})

    assert explore_resp.status_code == 200
    assert eval_resp.status_code == 200
    exploration = explore_resp.json()
    evaluation = eval_resp.json()
    assert exploration["parsedLineCount"] == evaluation["dataset"]["lineCount"]
    assert evaluation["findings"]
    assert evaluation["predictions"]
    assert evaluation["preventiveActions"]
    assert evaluation["rootCauseGraph"]["nodes"]
    assert evaluation["rootCauseGraph"]["edges"]
    assert evaluation["forecast"]["risk"] > 0
    assert evaluation["trace"]["agentsRun"] == [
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
    ]
    assert evaluation["predictions"][0]["risk"] > 0
    assert evaluation["preventiveActions"][0]["action"]
    assert evaluation["preventiveActions"][0]["lineStart"] <= evaluation["preventiveActions"][0]["lineEnd"]


def test_query_endpoint_answers_with_cited_lines(client) -> None:
    dataset_resp = client.post(
        "/api/datasets/synthetic",
        json={"scenario": "hdfs_session", "lineCount": 180, "seed": 11},
    )
    assert dataset_resp.status_code == 200
    eval_resp = client.post("/api/evaluations", json={"datasetId": dataset_resp.json()["id"], "topK": 10})
    assert eval_resp.status_code == 200

    query_resp = client.post(
        f"/api/evaluations/{eval_resp.json()['evaluationId']}/query",
        json={"question": "What is wrong with these logs?"},
    )

    assert query_resp.status_code == 200
    payload = query_resp.json()
    assert payload["answer"]
    assert payload["citations"]
    assert payload["citations"][0]["lineStart"] <= payload["citations"][0]["lineEnd"]
    assert payload["relatedFindingIds"]


def test_full_coverage_synthetic_fixture_maps_slide_scenarios(client) -> None:
    dataset_resp = client.post(
        "/api/datasets/synthetic",
        json={"scenario": "multi_service_root_cause", "lineCount": 220, "seed": 42},
    )
    assert dataset_resp.status_code == 200
    dataset_id = dataset_resp.json()["id"]

    explore_resp = client.get(f"/api/datasets/{dataset_id}/explore")
    eval_resp = client.post("/api/evaluations", json={"datasetId": dataset_id, "topK": 10})

    assert explore_resp.status_code == 200
    assert eval_resp.status_code == 200
    compliance = explore_resp.json()["compliance"]
    assert compliance["satisfiedCount"] >= 7
    coverage = {item["id"]: item for item in eval_resp.json()["scenarioCoverage"]}
    expected = {
        "increasing_errors_before_failure",
        "cpu_memory_rising_before_degradation",
        "multiple_service_errors_one_root",
        "response_time_spike_before_outage",
        "normal_spikes_vs_real_anomalies",
    }
    assert expected <= set(coverage)
    assert all(coverage[item]["covered"] for item in expected)
    assert all(coverage[item]["lineStart"] <= coverage[item]["lineEnd"] for item in expected)


def test_normal_spike_fixture_keeps_benign_spike_below_real_anomaly(client) -> None:
    dataset_resp = client.post(
        "/api/datasets/synthetic",
        json={"scenario": "normal_spike_vs_real_anomaly", "lineCount": 150, "seed": 13},
    )
    assert dataset_resp.status_code == 200

    eval_resp = client.post("/api/evaluations", json={"datasetId": dataset_resp.json()["id"], "topK": 10})

    assert eval_resp.status_code == 200
    payload = eval_resp.json()
    normal_check = next(item for item in payload["scenarioCoverage"] if item["id"] == "normal_spikes_vs_real_anomalies")
    assert normal_check["covered"] is True
    assert payload["findings"][0]["lineStart"] > 40


def test_real_loghub_hdfs_import_when_dataset_fetched(client, fixture_root: Path) -> None:
    root = fixture_root.parents[1]
    if not (root / "data" / "external" / "loghub" / "HDFS" / "HDFS_2k.log").exists():
        import pytest

        pytest.skip("LogHub HDFS sample not fetched.")

    dataset_resp = client.post("/api/datasets/import", json={"source": "loghub_hdfs", "maxLines": 200})
    assert dataset_resp.status_code == 200
    dataset = dataset_resp.json()
    assert dataset["datasetKind"] == "real"
    assert dataset["filename"] == "HDFS_2k.log"

    explore_resp = client.get(f"/api/datasets/{dataset['id']}/explore")
    assert explore_resp.status_code == 200
    exploration = explore_resp.json()
    assert exploration["parsedLineCount"] == 200
    assert exploration["compliance"]["satisfiedCount"] >= 5
