from __future__ import annotations

import time
from collections import Counter

from scipy.sparse import csr_matrix, hstack
from sklearn.ensemble import IsolationForest
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import MaxAbsScaler

from backend.app.logpulse.agents import SEVERITY_SCORE, make_evidence
from backend.app.logpulse.schemas import AgentRunResult, DatasetSummary, Evidence, ParsedLogLine, TrainingReport


class MlAnomalyAgent:
    name = "ml_anomaly_agent"
    model_name = "sklearn-isolationforest-log-v1"
    training_mode = "per_dataset_fit"

    def run(self, lines: list[ParsedLogLine], dataset: DatasetSummary) -> tuple[AgentRunResult, TrainingReport]:
        started = time.perf_counter()
        if len(lines) < 20:
            report = self._fallback_report(dataset, len(lines), 0, started, "Need at least 20 rows for local ML fit.")
            return self._result([], report)

        try:
            matrix, feature_names = _features(lines)
            contamination = min(0.12, max(0.03, 12 / max(40, len(lines))))
            model = IsolationForest(
                n_estimators=120,
                contamination=contamination,
                random_state=42,
            )
            model.fit(matrix)
            scores = [-float(value) for value in model.decision_function(matrix)]
            threshold = _percentile(scores, 0.94)
            evidence = _evidence_from_scores(lines, dataset, scores, threshold)
            duration_ms = int((time.perf_counter() - started) * 1000)
            report = TrainingReport(
                agent=self.name,  # type: ignore[arg-type]
                modelType="scikit-learn IsolationForest",
                status="trained",
                datasetSource=dataset.source,
                rowsUsed=len(lines),
                featureCount=matrix.shape[1],
                durationMs=duration_ms,
                anomalyThreshold=round(threshold, 4),
                topFeatureSignals=_top_feature_signals(lines, feature_names),
                validationHit=_validation_hit(dataset.expectedAnomalyLines, evidence),
                validationDetail=_validation_detail(dataset.expectedAnomalyLines, evidence),
            )
            return self._result(evidence, report)
        except Exception as exc:
            report = self._fallback_report(dataset, len(lines), 0, started, f"ML training fallback: {exc.__class__.__name__}.")
            return self._result([], report)

    def _result(self, evidence: list[Evidence], report: TrainingReport) -> tuple[AgentRunResult, TrainingReport]:
        warnings = [] if report.status == "trained" else [report.validationDetail]
        return (
            AgentRunResult(
                agent=self.name,  # type: ignore[arg-type]
                modelName=self.model_name,
                trainingMode=self.training_mode,
                evidence=evidence,
                warnings=warnings,
            ),
            report,
        )

    def _fallback_report(
        self,
        dataset: DatasetSummary,
        rows: int,
        features: int,
        started: float,
        detail: str,
    ) -> TrainingReport:
        return TrainingReport(
            agent=self.name,  # type: ignore[arg-type]
            modelType="scikit-learn IsolationForest",
            status="fallback",
            datasetSource=dataset.source,
            rowsUsed=rows,
            featureCount=features,
            durationMs=int((time.perf_counter() - started) * 1000),
            anomalyThreshold=0.0,
            topFeatureSignals=[],
            validationHit=False,
            validationDetail=detail,
        )


def _features(lines: list[ParsedLogLine]):
    texts = [
        " ".join(
            [
                line.template,
                line.message,
                line.component or "",
                line.service or "",
            ]
        )
        for line in lines
    ]
    vectorizer = TfidfVectorizer(max_features=96, ngram_range=(1, 2), min_df=1)
    text_matrix = vectorizer.fit_transform(texts)
    template_counts = Counter(line.template for line in lines)
    component_counts = Counter(line.component or "unknown" for line in lines)
    max_template = max(template_counts.values(), default=1)
    max_component = max(component_counts.values(), default=1)
    numeric_rows: list[list[float]] = []
    for idx, line in enumerate(lines):
        neighbors = lines[max(0, idx - 4) : min(len(lines), idx + 5)]
        rolling_errors = sum(1 for item in neighbors if item.severity in {"error", "critical"})
        rolling_warnings = sum(1 for item in neighbors if item.severity == "warning")
        metric_value = line.metric_value or 0.0
        template_rarity = 1.0 - (template_counts[line.template] / max_template)
        component_rarity = 1.0 - (component_counts[line.component or "unknown"] / max_component)
        keyword = 1.0 if _keyword_signal(line.raw) else 0.0
        numeric_rows.append(
            [
                SEVERITY_SCORE[line.severity],
                rolling_errors,
                rolling_warnings,
                template_rarity,
                component_rarity,
                metric_value,
                keyword,
            ]
        )
    scaled_numeric = MaxAbsScaler().fit_transform(csr_matrix(numeric_rows))
    names = list(vectorizer.get_feature_names_out()) + [
        "severity_score",
        "rolling_errors",
        "rolling_warnings",
        "template_rarity",
        "component_rarity",
        "metric_value",
        "keyword_prior",
    ]
    return hstack([text_matrix, scaled_numeric], format="csr"), names


def _evidence_from_scores(
    lines: list[ParsedLogLine],
    dataset: DatasetSummary,
    scores: list[float],
    threshold: float,
) -> list[Evidence]:
    evidence: list[Evidence] = []
    ordered = sorted(enumerate(scores), key=lambda item: item[1], reverse=True)
    max_score = max(scores) if scores else 1.0
    min_score = min(scores) if scores else 0.0
    spread = max(0.0001, max_score - min_score)
    for idx, score in ordered[:24]:
        line = lines[idx]
        normalized = (score - min_score) / spread
        if score < threshold and line.severity not in {"error", "critical"}:
            continue
        if not _has_operational_signal(line):
            continue
        window = lines[max(0, idx - 2) : min(len(lines), idx + 3)]
        line_start = window[0].original_line_no
        line_end = window[-1].original_line_no
        evidence.append(
            make_evidence(
                "ml_anomaly_agent",
                "statistical",
                min(1.0, 0.38 + normalized * 0.6),
                0.86 if line.severity in {"warning", "error", "critical"} else 0.68,
                line_start,
                line_end,
                f"IsolationForest anomaly score {score:.4f} crossed threshold {threshold:.4f}.",
                "\n".join(item.raw for item in window),
                dataset.source,
                "sklearn-isolationforest-log-v1",
            )
        )
    return evidence[:12]


def _has_operational_signal(line: ParsedLogLine) -> bool:
    return (
        line.severity in {"warning", "error", "critical"}
        or (line.metric_value is not None and line.metric_value >= 80)
        or _keyword_signal(line.raw)
    )


def _keyword_signal(raw: str) -> bool:
    lowered = raw.lower()
    return any(
        term in lowered
        for term in (
            "error",
            "failed",
            "failure",
            "fatal",
            "critical",
            "timeout",
            "exception",
            "corrupt",
            "panic",
            "latency",
            "response_time",
            "memory",
            "cpu",
        )
    )


def _top_feature_signals(lines: list[ParsedLogLine], feature_names: list[str]) -> list[str]:
    severity_counts = Counter(line.severity for line in lines)
    metric_names = sorted({line.metric_name for line in lines if line.metric_name})
    signals = [
        f"{level}:{count}"
        for level, count in severity_counts.most_common()
        if level in {"warning", "error", "critical"}
    ][:4]
    signals.extend(f"metric:{name}" for name in metric_names[:4])
    signals.extend(name for name in feature_names[:4] if name not in signals)
    return signals[:8]


def _validation_hit(expected_lines: list[int], evidence: list[Evidence]) -> bool:
    if not expected_lines:
        return False
    expected = set(expected_lines)
    return any(expected & set(range(item.lineStart, item.lineEnd + 1)) for item in evidence)


def _validation_detail(expected_lines: list[int], evidence: list[Evidence]) -> str:
    if not expected_lines:
        return "No expected anomaly lines available for validation."
    return (
        "ML top evidence overlaps expected anomaly lines."
        if _validation_hit(expected_lines, evidence)
        else "ML top evidence did not overlap expected anomaly lines."
    )


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int((len(ordered) - 1) * pct)))
    return ordered[idx]
