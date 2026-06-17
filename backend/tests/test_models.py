import pytest
from datetime import datetime
from app.models import LatencyMetrics, Incident, AnalysisResult, Job, JobStatus


class TestLatencyMetrics:
    def test_latency_metrics_creation(self):
        metrics = LatencyMetrics(p50=10.0, p95=20.0, p99=30.0, max=40.0, jitter=5.0)
        assert metrics.p50 == 10.0
        assert metrics.p95 == 20.0
        assert metrics.p99 == 30.0
        assert metrics.max == 40.0
        assert metrics.jitter == 5.0

    def test_latency_metrics_negative_values(self):
        """Metrics should accept negative values (edge case)."""
        metrics = LatencyMetrics(p50=-10.0, p95=-5.0, p99=-1.0, max=0.0, jitter=0.0)
        assert metrics.p50 == -10.0

    def test_latency_metrics_zero_values(self):
        """Metrics should accept zero values."""
        metrics = LatencyMetrics(p50=0.0, p95=0.0, p99=0.0, max=0.0, jitter=0.0)
        assert metrics.max == 0.0

    def test_latency_metrics_missing_field_raises_error(self):
        """Missing required field should raise validation error."""
        with pytest.raises(Exception):
            LatencyMetrics(p50=10.0, p95=20.0)

    def test_latency_metrics_serialization(self):
        """Test that metrics can be serialized to dict."""
        metrics = LatencyMetrics(p50=10.0, p95=20.0, p99=30.0, max=40.0, jitter=5.0)
        data = metrics.dict()
        assert data["p50"] == 10.0
        assert data["jitter"] == 5.0


class TestIncident:
    def test_incident_creation(self):
        incident = Incident(
            id="INC-1",
            start_time="2024-01-01 12:00:00.000000",
            end_time="2024-01-01 12:00:01.000000",
            duration_seconds=1.0,
            type="md_latency_us",
            highest_latency=100.0,
            reason="Hardware Saturation",
            confidence="High",
            evidence="Max Lat: 100.0 us",
        )
        assert incident.id == "INC-1"
        assert incident.duration_seconds == 1.0

    def test_incident_with_zero_duration(self):
        """Incident with zero duration (single point anomaly)."""
        incident = Incident(
            id="INC-1",
            start_time="2024-01-01 12:00:00.000000",
            end_time="2024-01-01 12:00:00.000000",
            duration_seconds=0.0,
            type="order_latency_us",
            highest_latency=50.0,
            reason="Test",
            confidence="Low",
            evidence="",
        )
        assert incident.duration_seconds == 0.0

    def test_incident_missing_field_raises_error(self):
        with pytest.raises(Exception):
            Incident(
                id="INC-1",
                start_time="2024-01-01 12:00:00.000000",
            )


class TestAnalysisResult:
    def test_analysis_result_creation(self, sample_latency_metrics, sample_incident):
        result = AnalysisResult(
            job_id="job-1",
            md_latency_metrics=sample_latency_metrics,
            order_latency_metrics=sample_latency_metrics,
            incidents=[sample_incident],
            status=JobStatus.COMPLETED,
        )
        assert result.job_id == "job-1"
        assert result.status == JobStatus.COMPLETED
        assert result.error_message is None

    def test_analysis_result_with_error(self, sample_latency_metrics):
        result = AnalysisResult(
            job_id="job-1",
            md_latency_metrics=sample_latency_metrics,
            order_latency_metrics=sample_latency_metrics,
            incidents=[],
            status=JobStatus.FAILED,
            error_message="Analysis failed",
        )
        assert result.status == JobStatus.FAILED
        assert result.error_message == "Analysis failed"
        assert len(result.incidents) == 0

    def test_analysis_result_empty_incidents(self, sample_latency_metrics):
        result = AnalysisResult(
            job_id="job-1",
            md_latency_metrics=sample_latency_metrics,
            order_latency_metrics=sample_latency_metrics,
            incidents=[],
            status=JobStatus.COMPLETED,
        )
        assert len(result.incidents) == 0

    def test_analysis_result_json_serialization(self, sample_analysis_result):
        json_str = sample_analysis_result.model_dump_json()
        assert "job_id" in json_str
        assert "completed" in json_str

    def test_analysis_result_dict_serialization(self, sample_analysis_result):
        data = sample_analysis_result.dict()
        assert data["job_id"] == "test-job-123"
        assert data["status"] == "completed"


class TestJob:
    def test_job_creation(self):
        job = Job(
            id="job-1",
            status=JobStatus.PENDING,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        assert job.id == "job-1"
        assert job.status == JobStatus.PENDING
        assert job.result is None

    def test_job_with_result(self, sample_analysis_result):
        job = Job(
            id="job-1",
            status=JobStatus.COMPLETED,
            result=sample_analysis_result,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        assert job.status == JobStatus.COMPLETED
        assert job.result is not None
        assert job.result.job_id == "test-job-123"

    def test_job_status_values(self):
        """Test all job status enum values."""
        assert JobStatus.PENDING == "pending"
        assert JobStatus.PROCESSING == "processing"
        assert JobStatus.COMPLETED == "completed"
        assert JobStatus.FAILED == "failed"

    def test_job_status_from_string(self):
        """Test creating status from string."""
        status = JobStatus("completed")
        assert status == JobStatus.COMPLETED

    def test_job_status_invalid_string(self):
        """Test invalid status string."""
        with pytest.raises(ValueError):
            JobStatus("invalid")
