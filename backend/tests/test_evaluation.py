from pathlib import Path

from backend.app.logpulse.evaluator import EvaluatorAgent
from backend.app.logpulse.parser import parse_log_text
from backend.app.logpulse.schemas import DatasetSummary


def test_golden_fixture_known_lines_appear_in_top_findings(fixture_root: Path) -> None:
    content = (fixture_root / "injection_corpus.log").read_text()
    lines = parse_log_text(content)
    dataset = DatasetSummary(
        id="ds_fixture",
        source="golden_fixture",
        filename="injection_corpus.log",
        lineCount=len(content.splitlines()),
        expectedAnomalyLines=[17, 18, 19],
    )

    response = EvaluatorAgent().evaluate("eval_fixture", dataset, lines, top_k=5)

    assert response.findings
    assert all(finding.lineStart >= 1 and finding.lineEnd >= finding.lineStart for finding in response.findings)
    covered = {
        line
        for finding in response.findings
        for line in range(finding.lineStart, finding.lineEnd + 1)
    }
    assert {17, 18, 19} & covered


def test_evaluator_ranks_agreement_higher_than_single_weak_signal(fixture_root: Path) -> None:
    content = (fixture_root / "injection_corpus.log").read_text()
    lines = parse_log_text(content)
    dataset = DatasetSummary(id="ds_fixture", source="golden_fixture", filename="fixture.log", lineCount=30)

    response = EvaluatorAgent().evaluate("eval_fixture", dataset, lines, top_k=5)

    top = response.findings[0]
    assert len(top.contributingAgents) >= 2
    assert top.scoreBreakdown["agreementBonus"] > 0


def test_day2_prediction_outputs_are_evidence_backed(fixture_root: Path) -> None:
    content = (fixture_root / "injection_corpus.log").read_text()
    lines = parse_log_text(content)
    dataset = DatasetSummary(id="ds_fixture", source="golden_fixture", filename="fixture.log", lineCount=30)

    response = EvaluatorAgent().evaluate("eval_fixture", dataset, lines, top_k=5)

    assert response.correlations
    assert response.predictions
    assert response.preventiveActions
    assert response.rootCauseGraph
    assert response.forecast
    assert response.scenarioCoverage
    assert response.trainingReport
    assert response.trace.orchestrator == "langgraph"
    evidence_ids = {item.id for item in response.evidence}
    prediction = response.predictions[0]
    assert prediction.lineStart >= 1
    assert prediction.lineEnd >= prediction.lineStart
    assert set(prediction.evidenceIds) <= evidence_ids
    assert prediction.what
    assert prediction.why
    assert prediction.when
    assert prediction.how
    assert set(response.rootCauseGraph.evidenceIds) <= evidence_ids
    assert response.rootCauseGraph.nodes
    assert response.rootCauseGraph.edges
    assert response.forecast.risk > 0
    assert response.forecast.timeToFailure
    assert all(item.lineStart <= item.lineEnd for item in response.scenarioCoverage)
    assert response.trainingReport.status == "trained"
    assert response.trainingReport.rowsUsed == len(lines)
