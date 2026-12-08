from __future__ import annotations

import hashlib
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from backend.app.logpulse.elastic_store import ElasticLogStore, ElasticUnavailable
from backend.app.logpulse.evaluator import EvaluatorAgent
from backend.app.logpulse.explorer import explore_dataset
from backend.app.logpulse.importers import import_external_dataset
from backend.app.logpulse.parser import parse_log_text
from backend.app.logpulse.repository import Repository, repository
from backend.app.logpulse.schemas import (
    DatasetRecord,
    ElasticStatus,
    DatasetExploration,
    DatasetSummary,
    EvaluationRequest,
    EvaluationResponse,
    ImportDatasetRequest,
    ModelStatus,
    QueryRequest,
    QueryResponse,
    SyntheticDatasetRequest,
)
from backend.app.logpulse.stretch_agents import QueryAgent
from backend.app.logpulse.synthetic import generate_synthetic_log

router = APIRouter()
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
elastic_store = ElasticLogStore()


def get_repository() -> Repository:
    return repository


def get_elastic_store() -> ElasticLogStore:
    return elastic_store


def to_summary(dataset: DatasetRecord) -> DatasetSummary:
    return DatasetSummary(
        id=dataset.id,
        source=dataset.source,
        filename=dataset.filename,
        lineCount=dataset.lineCount,
        expectedAnomalyLines=dataset.expectedAnomalyLines,
        storageBackend=dataset.storageBackend,
        elasticIndex=dataset.elasticIndex,
        datasetKind=dataset.datasetKind,
    )


@router.get("/elastic/status", response_model=ElasticStatus)
async def elastic_status(store: ElasticLogStore = Depends(get_elastic_store)) -> ElasticStatus:
    return store.status()


@router.post("/datasets/synthetic", response_model=DatasetSummary)
async def create_synthetic_dataset(
    request: SyntheticDatasetRequest,
    repo: Repository = Depends(get_repository),
    store: ElasticLogStore = Depends(get_elastic_store),
) -> DatasetSummary:
    content, expected = generate_synthetic_log(request.scenario, request.lineCount, request.seed)
    lines = parse_log_text(content)
    dataset_id = _dataset_id(content)
    dataset = DatasetRecord(
        id=dataset_id,
        source=request.scenario,
        filename=f"{request.scenario}.log",
        content=content,
        lineCount=len(content.splitlines()),
        expectedAnomalyLines=expected,
        datasetKind="synthetic",
    )
    _store_dataset(dataset, lines, repo, store)
    return to_summary(dataset)


@router.post("/datasets/import", response_model=DatasetSummary)
async def import_dataset(
    request: ImportDatasetRequest,
    repo: Repository = Depends(get_repository),
    store: ElasticLogStore = Depends(get_elastic_store),
) -> DatasetSummary:
    try:
        filename, content = import_external_dataset(request.source, request.maxLines)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail={"code": "dataset_not_found", "message": str(exc)},
        ) from exc
    dataset = DatasetRecord(
        id=_dataset_id(content),
        source=request.source,
        filename=filename,
        content=content,
        lineCount=len(content.splitlines()),
        datasetKind="real",
    )
    _store_dataset(dataset, parse_log_text(content), repo, store)
    return to_summary(dataset)


@router.post("/datasets/upload", response_model=DatasetSummary)
async def upload_dataset(
    file: UploadFile = File(...),
    repo: Repository = Depends(get_repository),
    store: ElasticLogStore = Depends(get_elastic_store),
) -> DatasetSummary:
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail={"code": "empty_file", "message": "Uploaded file is empty."})
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail={"code": "file_too_large", "message": "Upload exceeds 8 MB."})
    content = raw.decode("utf-8", errors="replace")
    parsed = parse_log_text(content)
    if not parsed:
        raise HTTPException(status_code=400, detail={"code": "parse_failed", "message": "No log lines parsed."})
    dataset = DatasetRecord(
        id=_dataset_id(content),
        source="upload",
        filename=file.filename or "uploaded.log",
        content=content,
        lineCount=len(content.splitlines()),
        datasetKind="upload",
    )
    _store_dataset(dataset, parsed, repo, store)
    return to_summary(dataset)


@router.get("/datasets/{dataset_id}", response_model=DatasetSummary)
async def get_dataset(dataset_id: str, repo: Repository = Depends(get_repository)) -> DatasetSummary:
    dataset = repo.get_dataset(dataset_id)
    if dataset is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Dataset not found."})
    return to_summary(dataset)


@router.get("/datasets/{dataset_id}/explore", response_model=DatasetExploration)
async def explore_dataset_endpoint(
    dataset_id: str,
    repo: Repository = Depends(get_repository),
    store: ElasticLogStore = Depends(get_elastic_store),
) -> DatasetExploration:
    dataset = repo.get_dataset(dataset_id)
    if dataset is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Dataset not found."})
    lines, backend = _load_lines(dataset, store)
    if not lines:
        raise HTTPException(status_code=400, detail={"code": "parse_failed", "message": "No log lines parsed."})
    summary = to_summary(dataset).model_copy(update={"storageBackend": backend})
    exploration = explore_dataset(summary, lines)
    return exploration.model_copy(update={"storageBackend": backend})


@router.post("/evaluations", response_model=EvaluationResponse)
async def create_evaluation(
    request: EvaluationRequest,
    repo: Repository = Depends(get_repository),
    store: ElasticLogStore = Depends(get_elastic_store),
) -> EvaluationResponse:
    dataset = repo.get_dataset(request.datasetId)
    if dataset is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Dataset not found."})
    lines, backend = _load_lines(dataset, store)
    if not lines:
        raise HTTPException(status_code=400, detail={"code": "parse_failed", "message": "No log lines parsed."})
    evaluation_id = f"eval_{uuid.uuid4().hex[:12]}"
    evaluator = EvaluatorAgent()
    evaluation = evaluator.evaluate(
        evaluation_id=evaluation_id,
        dataset=to_summary(dataset),
        lines=lines,
        top_k=request.topK,
        use_llm_narrative=request.useLlmNarrative,
    )
    if backend == "elasticsearch":
        evaluation = store.annotate_evaluation(evaluation)
    evaluation = _with_storage_trace(evaluation, backend, store.status().available)
    repo.put_evaluation(evaluation)
    return evaluation


@router.get("/evaluations/{evaluation_id}", response_model=EvaluationResponse)
async def get_evaluation(
    evaluation_id: str,
    repo: Repository = Depends(get_repository),
) -> EvaluationResponse:
    evaluation = repo.get_evaluation(evaluation_id)
    if evaluation is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Evaluation not found."})
    return evaluation


@router.post("/evaluations/{evaluation_id}/query", response_model=QueryResponse)
async def query_evaluation(
    evaluation_id: str,
    request: QueryRequest,
    repo: Repository = Depends(get_repository),
) -> QueryResponse:
    evaluation = repo.get_evaluation(evaluation_id)
    if evaluation is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Evaluation not found."})
    return QueryAgent().run(evaluation, request.question)


@router.get("/models/status", response_model=list[ModelStatus])
async def model_status() -> list[ModelStatus]:
    return [
        ModelStatus(
            name="openstack_sequence",
            status="ready",
            modelType="sequence motif classifier",
            lastTrainingMode="Elasticsearch-backed dataset statistical fit",
            weight=1.2,
        ),
        ModelStatus(
            name="openstack_timeseries",
            status="ready",
            modelType="robust trend detector",
            lastTrainingMode="Elasticsearch-backed median/MAD fit",
            weight=0.85,
        ),
        ModelStatus(
            name="hdfs_session",
            status="ready",
            modelType="session feature anomaly detector",
            lastTrainingMode="Elasticsearch-backed template/session baseline fit",
            weight=0.65,
        ),
        ModelStatus(
            name="bgl_line",
            status="ready",
            modelType="line-level rarity localizer",
            lastTrainingMode="Elasticsearch-backed template rarity fit",
            weight=1.1,
        ),
        ModelStatus(
            name="ml_anomaly_agent",
            status="ready",
            modelType="scikit-learn IsolationForest over TF-IDF, severity, rarity and metrics",
            lastTrainingMode="per-evaluation local training with golden-line validation",
            weight=1.05,
        ),
        ModelStatus(
            name="correlation_agent",
            status="ready",
            modelType="service/session/window correlation agent",
            lastTrainingMode="deterministic correlation over Elasticsearch-backed evidence",
            weight=0.9,
        ),
        ModelStatus(
            name="prediction_agent",
            status="ready",
            modelType="incident prediction and preventive action agent",
            lastTrainingMode="deterministic failure-mode mapping with cited evidence",
            weight=0.95,
        ),
        ModelStatus(
            name="root_cause_agent",
            status="ready",
            modelType="evidence graph root-cause agent",
            lastTrainingMode="deterministic graph assembly over cited evidence",
            weight=0.88,
        ),
        ModelStatus(
            name="forecast_agent",
            status="ready",
            modelType="short-term risk forecast agent",
            lastTrainingMode="trend-window risk extrapolation with prediction confidence",
            weight=0.82,
        ),
        ModelStatus(
            name="query_agent",
            status="ready",
            modelType="natural-language evidence retrieval agent",
            lastTrainingMode="retrieval over stored evaluation evidence",
            weight=0.72,
        ),
        ModelStatus(
            name="evaluator",
            status="ready",
            modelType="weighted evidence fusion",
            lastTrainingMode="benchmark fallback weights with Elasticsearch cited evidence",
            weight=1.0,
        ),
    ]


def _store_dataset(
    dataset: DatasetRecord,
    lines: list,
    repo: Repository,
    store: ElasticLogStore,
) -> None:
    try:
        elastic_index = store.index_dataset(dataset, lines)
    except ElasticUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "elasticsearch_unavailable", "message": str(exc)},
        ) from exc
    if elastic_index:
        dataset.storageBackend = "elasticsearch"
        dataset.elasticIndex = elastic_index
    repo.put_dataset(dataset)


def _load_lines(dataset: DatasetRecord, store: ElasticLogStore) -> tuple[list, str]:
    if dataset.elasticIndex:
        try:
            elastic_lines = store.fetch_lines(dataset.id)
        except ElasticUnavailable as exc:
            raise HTTPException(
                status_code=503,
                detail={"code": "elasticsearch_unavailable", "message": str(exc)},
            ) from exc
        if elastic_lines:
            return elastic_lines, "elasticsearch"
    if store.strict:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "elasticsearch_required",
                "message": "Strict mode requires logs to be indexed in Elasticsearch.",
            },
        )
    return parse_log_text(dataset.content), dataset.storageBackend


def _with_storage_trace(
    evaluation: EvaluationResponse,
    backend: str,
    elastic_available: bool,
) -> EvaluationResponse:
    trace = evaluation.trace.model_copy(
        update={"storageBackend": backend, "elasticAvailable": elastic_available}
    )
    summary = dict(evaluation.summary)
    summary["storageBackend"] = backend
    summary["elasticAvailable"] = elastic_available
    return evaluation.model_copy(update={"trace": trace, "summary": summary})


def _dataset_id(content: str) -> str:
    return f"ds_{hashlib.sha256(content.encode('utf-8', errors='replace')).hexdigest()[:12]}"
