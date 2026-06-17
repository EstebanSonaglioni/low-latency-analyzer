from enum import Enum
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel


class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class LatencyMetrics(BaseModel):
    p50: float
    p95: float
    p99: float
    max: float
    jitter: float


class Incident(BaseModel):
    id: str
    start_time: str
    end_time: str
    duration_seconds: float
    type: str
    highest_latency: float
    reason: str
    confidence: str
    evidence: str
    affectation: bool = True
    last_md_seq: Optional[int] = None
    next_md_seq: Optional[int] = None


class AnalysisResult(BaseModel):
    job_id: str
    md_latency_metrics: LatencyMetrics
    order_latency_metrics: LatencyMetrics
    incidents: List[Incident]
    status: JobStatus
    error_message: Optional[str] = None


class Job(BaseModel):
    id: str
    status: JobStatus
    result: Optional[AnalysisResult] = None
    created_at: datetime
    updated_at: datetime
