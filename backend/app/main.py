import tempfile
import os
import uuid
import logging
import pandas as pd
from fastapi import FastAPI, UploadFile, File, WebSocket, WebSocketDisconnect, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from app.storage import InMemoryJobStorage
from app.analyzer import PandasLogAnalyzer
from app.websocket import WebSocketManager
from app.models import AnalysisResult, LatencyMetrics, JobStatus
from app.logger import setup_logger
from app.config import AnalyzerConfig

logger = setup_logger(__name__)
app = FastAPI(title="HFT Log Analyzer")

# CORS for frontend
origins = [origin.strip() for origin in AnalyzerConfig.CORS_ORIGINS.split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Simple flat instances
storage = InMemoryJobStorage()
analyzer = PandasLogAnalyzer()
notifier = WebSocketManager()

EXPECTED_COLUMNS = [
    "timestamp",
    "md_seq",
    "md_latency_us",
    "order_latency_us",
    "cpu_pct",
    "mem_pct",
    "rx_packets",
    "tx_packets",
    "drops",
    "queue_depth",
    "nic_interrupts",
]


def validate_csv(file_path: str):
    df = pd.read_csv(file_path, nrows=1)
    headers = list(df.columns)
    for col in EXPECTED_COLUMNS:
        if col not in headers:
            raise ValueError(f"Missing or incorrect column: {col}. Expected headers: {', '.join(EXPECTED_COLUMNS)}")
    # Check data types by reading a sample
    df_sample = pd.read_csv(file_path)
    for col in ["md_seq", "md_latency_us", "order_latency_us", "cpu_pct", "mem_pct", "rx_packets", "tx_packets", "drops", "queue_depth", "nic_interrupts"]:
        if not pd.api.types.is_numeric_dtype(df_sample[col]):
            raise ValueError(f"Column {col} must be numeric.")
    try:
        pd.to_datetime(df_sample["timestamp"])
    except Exception:
        raise ValueError("Column 'timestamp' must be a valid datetime format.")


async def run_analysis(job_id: str, file_path: str):
    logger.info(f"[job_id={job_id}] Starting analysis for file: {file_path}")
    try:
        storage.update_job_status(job_id, "processing")
        logger.info(f"[job_id={job_id}] Status updated to processing")
        result = await analyzer.analyze(file_path, job_id)
        storage.update_job(job_id, result)
        logger.info(f"[job_id={job_id}] Analysis completed. Incidents found: {len(result.incidents)}")
        await notifier.notify(job_id, result)
    except Exception as e:
        logger.error(f"[job_id={job_id}] Analysis failed: {e}", exc_info=True)
        error_result = AnalysisResult(
            job_id=job_id,
            md_latency_metrics=LatencyMetrics(p50=0, p95=0, p99=0, max=0, jitter=0),
            order_latency_metrics=LatencyMetrics(p50=0, p95=0, p99=0, max=0, jitter=0),
            incidents=[],
            status=JobStatus.FAILED,
            error_message=str(e),
        )
        storage.update_job(job_id, error_result)
        await notifier.notify(job_id, error_result)
    finally:
        if os.path.exists(file_path):
            os.remove(file_path)
            logger.debug(f"[job_id={job_id}] Cleaned up temporary file: {file_path}")


@app.post("/api/v1/upload")
async def upload_csv(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    logger.info(f"Upload received: filename={file.filename}, size={file.size if hasattr(file, 'size') else 'unknown'}")
    suffix = os.path.splitext(file.filename)[1]
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name
        logger.debug(f"Saved upload to temporary file: {tmp_path}")

    try:
        validate_csv(tmp_path)
        logger.info(f"CSV validation passed for {file.filename}")
    except ValueError as e:
        logger.warning(f"CSV validation failed for {file.filename}: {e}")
        os.remove(tmp_path)
        return {"error": str(e)}

    job_id = str(uuid.uuid4())
    storage.create_job(job_id)
    logger.info(f"[job_id={job_id}] Job created, scheduling analysis")
    background_tasks.add_task(run_analysis, job_id, tmp_path)
    return {"job_id": job_id}


@app.websocket("/ws/{job_id}")
async def websocket_endpoint(websocket: WebSocket, job_id: str):
    logger.info(f"[job_id={job_id}] WebSocket connection opened")
    await websocket.accept()
    await notifier.register(job_id, websocket)

    # Check if job is already completed and send result immediately
    job = storage.get_job(job_id)
    if job and job.result and job.status.value in ["completed", "failed"]:
        logger.info(f"[job_id={job_id}] Job already finished, sending cached result immediately")
        await websocket.send_text(job.result.json())
        await websocket.close()
        return

    try:
        while True:
            # Keep connection alive, wait for client messages (or just keep open)
            data = await websocket.receive_text()
            logger.debug(f"[job_id={job_id}] WebSocket received: {data}")
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        logger.info(f"[job_id={job_id}] WebSocket disconnected")
        await notifier.unregister(job_id, websocket)
    except Exception as e:
        logger.error(f"[job_id={job_id}] WebSocket error: {e}", exc_info=True)
        await notifier.unregister(job_id, websocket)
