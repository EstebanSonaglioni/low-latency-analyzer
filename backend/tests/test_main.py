import pytest
import os
import tempfile
from fastapi.testclient import TestClient
from httpx import AsyncClient
from app.main import app, validate_csv, run_analysis, storage
from app.models import JobStatus, AnalysisResult, LatencyMetrics


client = TestClient(app)


class TestValidateCSV:
    def test_valid_csv(self, empty_csv_file):
        """Test validating a valid CSV."""
        # Should not raise
        validate_csv(empty_csv_file)

    def test_invalid_csv_missing_columns(self, invalid_csv_file):
        """Test validating CSV with missing columns."""
        with pytest.raises(ValueError) as exc_info:
            validate_csv(invalid_csv_file)
        assert "Missing or incorrect column" in str(exc_info.value)

    def test_invalid_csv_non_numeric(self, csv_with_non_numeric):
        """Test validating CSV with non-numeric values."""
        with pytest.raises(ValueError) as exc_info:
            validate_csv(csv_with_non_numeric)
        assert "must be numeric" in str(exc_info.value)

    def test_invalid_csv_timestamp(self, csv_with_invalid_timestamp):
        """Test validating CSV with invalid timestamp."""
        with pytest.raises(ValueError) as exc_info:
            validate_csv(csv_with_invalid_timestamp)
        assert "timestamp" in str(exc_info.value)


class TestUploadEndpoint:
    def test_upload_valid_csv(self, empty_csv_file):
        """Test uploading a valid CSV."""
        with open(empty_csv_file, "rb") as f:
            response = client.post("/api/v1/upload", files={"file": f})
        assert response.status_code == 200
        data = response.json()
        assert "job_id" in data
        assert "error" not in data

    def test_upload_invalid_csv(self, invalid_csv_file):
        """Test uploading an invalid CSV."""
        with open(invalid_csv_file, "rb") as f:
            response = client.post("/api/v1/upload", files={"file": f})
        assert response.status_code == 200
        data = response.json()
        assert "error" in data
        assert "Missing or incorrect column" in data["error"]

    def test_upload_non_numeric_csv(self, csv_with_non_numeric):
        """Test uploading CSV with non-numeric data."""
        with open(csv_with_non_numeric, "rb") as f:
            response = client.post("/api/v1/upload", files={"file": f})
        assert response.status_code == 200
        data = response.json()
        assert "error" in data
        assert "numeric" in data["error"]

    def test_upload_invalid_timestamp_csv(self, csv_with_invalid_timestamp):
        """Test uploading CSV with invalid timestamp."""
        with open(csv_with_invalid_timestamp, "rb") as f:
            response = client.post("/api/v1/upload", files={"file": f})
        assert response.status_code == 200
        data = response.json()
        assert "error" in data
        assert "timestamp" in data["error"]

    def test_upload_no_file(self):
        """Test uploading without a file."""
        response = client.post("/api/v1/upload")
        assert response.status_code == 422

    def test_job_created_after_upload(self, empty_csv_file):
        """Test that a job is created in storage after upload."""
        with open(empty_csv_file, "rb") as f:
            response = client.post("/api/v1/upload", files={"file": f})
        data = response.json()
        job_id = data["job_id"]
        job = storage.get_job(job_id)
        assert job is not None
        # Job may be completed by the time we check due to fast async processing
        assert job.status in [JobStatus.PENDING, JobStatus.COMPLETED, JobStatus.PROCESSING]

    def test_upload_analyzes_csv(self, csv_with_anomalies):
        """Test that upload triggers analysis."""
        with open(csv_with_anomalies, "rb") as f:
            response = client.post("/api/v1/upload", files={"file": f})
        data = response.json()
        assert "job_id" in data
        assert "error" not in data


class TestRunAnalysis:
    def test_run_analysis_success(self, empty_csv_file):
        """Test running analysis successfully."""
        import asyncio
        job_id = "test-run-job-1"
        storage.create_job(job_id)
        asyncio.get_event_loop().run_until_complete(run_analysis(job_id, empty_csv_file))
        job = storage.get_job(job_id)
        assert job.status == JobStatus.COMPLETED
        assert job.result is not None

    def test_run_analysis_failure(self):
        """Test running analysis with invalid file."""
        import asyncio
        job_id = "test-run-job-2"
        storage.create_job(job_id)
        asyncio.get_event_loop().run_until_complete(run_analysis(job_id, "/nonexistent.csv"))
        job = storage.get_job(job_id)
        assert job.status == JobStatus.FAILED
        assert job.result is not None
        assert job.result.error_message is not None

    def test_run_analysis_cleans_up_file(self, empty_csv_file):
        """Test that temporary file is cleaned up after analysis."""
        import asyncio
        import shutil
        # Copy file to a temp location so we can check it's deleted
        fd, tmp_path = tempfile.mkstemp(suffix=".csv")
        os.close(fd)
        shutil.copy(empty_csv_file, tmp_path)
        assert os.path.exists(tmp_path)
        job_id = "test-run-job-3"
        storage.create_job(job_id)
        asyncio.get_event_loop().run_until_complete(run_analysis(job_id, tmp_path))
        assert not os.path.exists(tmp_path)


class TestWebSocketEndpoint:
    def test_websocket_endpoint_connect(self):
        """Test that websocket endpoint accepts connections."""
        job_id = "test-ws-job-1"
        storage.create_job(job_id)
        with client.websocket_connect(f"/ws/{job_id}") as websocket:
            # Connection should be established
            pass

    def test_websocket_endpoint_with_completed_job(self):
        """Test websocket with already completed job."""
        job_id = "test-ws-job-2"
        storage.create_job(job_id)
        result = AnalysisResult(
            job_id=job_id,
            md_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            order_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            incidents=[],
            status=JobStatus.COMPLETED,
        )
        storage.update_job(job_id, result)
        with client.websocket_connect(f"/ws/{job_id}") as websocket:
            # Should receive the result immediately
            data = websocket.receive_text()
            assert job_id in data

    def test_websocket_endpoint_ping_pong(self):
        """Test websocket ping/pong."""
        job_id = "test-ws-job-3"
        storage.create_job(job_id)
        with client.websocket_connect(f"/ws/{job_id}") as websocket:
            websocket.send_text("ping")
            response = websocket.receive_text()
            assert response == "pong"

    def test_websocket_endpoint_invalid_job(self):
        """Test websocket with non-existent job."""
        job_id = "non-existent-job"
        with client.websocket_connect(f"/ws/{job_id}") as websocket:
            # Should still connect but not send anything
            websocket.send_text("ping")
            response = websocket.receive_text()
            assert response == "pong"


class TestCORS:
    def test_cors_headers(self):
        """Test that CORS headers are present on cross-origin requests."""
        headers = {"Origin": "http://localhost:3000"}
        response = client.post("/api/v1/upload", headers=headers)
        assert response.status_code == 422  # missing file
        assert "access-control-allow-origin" in response.headers
        assert response.headers["access-control-allow-origin"] == "http://localhost:3000"

    def test_cors_preflight(self):
        """Test CORS preflight request."""
        headers = {
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type",
        }
        response = client.options("/api/v1/upload", headers=headers)
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == "http://localhost:3000"


class TestAppInfo:
    def test_app_title(self):
        """Test that the app has the correct title."""
        assert app.title == "HFT Log Analyzer"

    def test_app_routes(self):
        """Test that expected routes exist."""
        routes = [route.path for route in app.routes]
        assert "/api/v1/upload" in routes
        assert "/ws/{job_id}" in routes
