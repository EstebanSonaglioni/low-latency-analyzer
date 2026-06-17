from datetime import datetime
from typing import Optional
from app.models import Job, AnalysisResult, JobStatus
from app.logger import setup_logger

logger = setup_logger(__name__)


class InMemoryJobStorage:
    def __init__(self):
        self._jobs = {}

    def create_job(self, job_id: str) -> Job:
        job = Job(
            id=job_id,
            status=JobStatus.PENDING,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        self._jobs[job_id] = job
        logger.info(f"[job_id={job_id}] Job created with status=PENDING")
        return job

    def get_job(self, job_id: str) -> Optional[Job]:
        job = self._jobs.get(job_id)
        if job is None:
            logger.warning(f"[job_id={job_id}] Job not found in storage")
        return job

    def update_job(self, job_id: str, result: AnalysisResult) -> None:
        job = self._jobs.get(job_id)
        if job:
            job.result = result
            job.status = result.status
            job.updated_at = datetime.utcnow()
            logger.info(f"[job_id={job_id}] Job updated with status={result.status.value}")
        else:
            logger.warning(f"[job_id={job_id}] Cannot update job: not found")

    def update_job_status(self, job_id: str, status: str, error_message: Optional[str] = None) -> None:
        job = self._jobs.get(job_id)
        if job:
            job.status = JobStatus(status)
            job.updated_at = datetime.utcnow()
            if error_message and job.result:
                job.result.error_message = error_message
                job.result.status = JobStatus.FAILED
            logger.info(f"[job_id={job_id}] Job status updated to {status}")
        else:
            logger.warning(f"[job_id={job_id}] Cannot update job status: not found")
