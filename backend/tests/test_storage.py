import pytest
from datetime import datetime
from app.storage import InMemoryJobStorage
from app.models import JobStatus, AnalysisResult, LatencyMetrics


class TestInMemoryJobStorage:
    def test_create_job(self):
        storage = InMemoryJobStorage()
        job = storage.create_job("job-1")
        assert job.id == "job-1"
        assert job.status == JobStatus.PENDING
        assert job.result is None

    def test_create_job_multiple(self):
        """Test creating multiple jobs."""
        storage = InMemoryJobStorage()
        job1 = storage.create_job("job-1")
        job2 = storage.create_job("job-2")
        assert job1.id == "job-1"
        assert job2.id == "job-2"
        assert job1.id != job2.id

    def test_get_job_exists(self):
        storage = InMemoryJobStorage()
        storage.create_job("job-1")
        job = storage.get_job("job-1")
        assert job is not None
        assert job.id == "job-1"

    def test_get_job_not_exists(self):
        """Test getting a non-existent job."""
        storage = InMemoryJobStorage()
        job = storage.get_job("non-existent")
        assert job is None

    def test_update_job(self):
        storage = InMemoryJobStorage()
        storage.create_job("job-1")
        result = AnalysisResult(
            job_id="job-1",
            md_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            order_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            incidents=[],
            status=JobStatus.COMPLETED,
        )
        storage.update_job("job-1", result)
        job = storage.get_job("job-1")
        assert job.status == JobStatus.COMPLETED
        assert job.result is not None
        assert job.result.job_id == "job-1"

    def test_update_job_not_exists(self):
        """Test updating a non-existent job does not crash."""
        storage = InMemoryJobStorage()
        result = AnalysisResult(
            job_id="job-1",
            md_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            order_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            incidents=[],
            status=JobStatus.COMPLETED,
        )
        # Should not raise
        storage.update_job("non-existent", result)
        assert storage.get_job("non-existent") is None

    def test_update_job_status(self):
        storage = InMemoryJobStorage()
        storage.create_job("job-1")
        storage.update_job_status("job-1", "processing")
        job = storage.get_job("job-1")
        assert job.status == JobStatus.PROCESSING

    def test_update_job_status_to_failed(self):
        storage = InMemoryJobStorage()
        storage.create_job("job-1")
        result = AnalysisResult(
            job_id="job-1",
            md_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            order_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            incidents=[],
            status=JobStatus.COMPLETED,
        )
        storage.update_job("job-1", result)
        storage.update_job_status("job-1", "failed", error_message="Something went wrong")
        job = storage.get_job("job-1")
        assert job.status == JobStatus.FAILED
        assert job.result.error_message == "Something went wrong"
        assert job.result.status == JobStatus.FAILED

    def test_update_job_status_without_error(self):
        """Test updating status without error_message."""
        storage = InMemoryJobStorage()
        storage.create_job("job-1")
        storage.update_job_status("job-1", "failed")
        job = storage.get_job("job-1")
        assert job.status == JobStatus.FAILED

    def test_update_job_status_not_exists(self):
        """Test updating status for non-existent job does not crash."""
        storage = InMemoryJobStorage()
        storage.update_job_status("non-existent", "failed")
        assert storage.get_job("non-existent") is None

    def test_update_job_status_invalid_status(self):
        """Test invalid status string."""
        storage = InMemoryJobStorage()
        storage.create_job("job-1")
        with pytest.raises(ValueError):
            storage.update_job_status("job-1", "invalid_status")

    def test_job_updated_at_changes(self):
        """Test that updated_at changes after updates."""
        storage = InMemoryJobStorage()
        job = storage.create_job("job-1")
        original_updated_at = job.updated_at
        storage.update_job_status("job-1", "processing")
        updated_job = storage.get_job("job-1")
        assert updated_job.updated_at > original_updated_at
