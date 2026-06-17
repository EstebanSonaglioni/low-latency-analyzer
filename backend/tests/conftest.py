import pytest
import tempfile
import os
import pandas as pd
from datetime import datetime
from app.models import LatencyMetrics, Incident, AnalysisResult, Job, JobStatus


@pytest.fixture
def sample_latency_metrics():
    return LatencyMetrics(p50=10.0, p95=20.0, p99=30.0, max=40.0, jitter=5.0)


@pytest.fixture
def sample_incident():
    return Incident(
        id="INC-1",
        start_time="2024-01-01 12:00:00.000000",
        end_time="2024-01-01 12:00:01.000000",
        duration_seconds=1.0,
        type="md_latency_us",
        highest_latency=100.0,
        reason="Test reason",
        confidence="High",
        evidence="Test evidence",
    )


@pytest.fixture
def sample_analysis_result(sample_latency_metrics, sample_incident):
    return AnalysisResult(
        job_id="test-job-123",
        md_latency_metrics=sample_latency_metrics,
        order_latency_metrics=sample_latency_metrics,
        incidents=[sample_incident],
        status=JobStatus.COMPLETED,
    )


@pytest.fixture
def sample_job():
    return Job(
        id="test-job-123",
        status=JobStatus.PENDING,
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow(),
    )


@pytest.fixture
def empty_csv_file():
    """Create a valid CSV with no anomalies."""
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=100, freq="1ms"),
        "md_seq": range(100),
        "md_latency_us": [1.0] * 100,
        "order_latency_us": [1.0] * 100,
        "cpu_pct": [1.0] * 100,
        "mem_pct": [1.0] * 100,
        "rx_packets": [1000] * 100,
        "tx_packets": [1000] * 100,
        "drops": [0] * 100,
        "queue_depth": [1.0] * 100,
        "nic_interrupts": [100] * 100,
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


@pytest.fixture
def csv_with_anomalies():
    """Create a CSV with clear anomalies."""
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=100, freq="1ms"),
        "md_seq": range(100),
        "md_latency_us": [1.0] * 98 + [1000000.0] * 2,
        "order_latency_us": [1.0] * 98 + [1000000.0] * 2,
        "cpu_pct": [1.0] * 100,
        "mem_pct": [1.0] * 100,
        "rx_packets": [1000] * 100,
        "tx_packets": [1000] * 100,
        "drops": [0] * 100,
        "queue_depth": [1.0] * 100,
        "nic_interrupts": [100] * 100,
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


@pytest.fixture
def csv_with_drops():
    """Create a CSV with packet drops."""
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=100, freq="1ms"),
        "md_seq": range(100),
        "md_latency_us": [1.0] * 50 + [1000000.0] * 2 + [1.0] * 48,
        "order_latency_us": [1.0] * 50 + [1000000.0] * 2 + [1.0] * 48,
        "cpu_pct": [1.0] * 100,
        "mem_pct": [1.0] * 100,
        "rx_packets": [1000] * 100,
        "tx_packets": [1000] * 100,
        "drops": [0] * 50 + [5] * 2 + [0] * 48,
        "queue_depth": [1.0] * 100,
        "nic_interrupts": [100] * 100,
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass



@pytest.fixture
def csv_with_sequence_gap():
    """Create a CSV with sequence gap."""
    seqs = list(range(100))
    seqs[99] = 200  # Big jump
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=100, freq="1ms"),
        "md_seq": seqs,
        "md_latency_us": [1.0] * 98 + [1000000.0] * 2,
        "order_latency_us": [1.0] * 98 + [1000000.0] * 2,
        "cpu_pct": [1.0] * 100,
        "mem_pct": [1.0] * 100,
        "rx_packets": [1000] * 100,
        "tx_packets": [1000] * 100,
        "drops": [0] * 100,
        "queue_depth": [1.0] * 100,
        "nic_interrupts": [100] * 100,
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


@pytest.fixture
def csv_with_cpu_spike():
    """Create a CSV with CPU spike and queue depth."""
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=100, freq="1ms"),
        "md_seq": range(100),
        "md_latency_us": [1.0] * 98 + [1000000.0] * 2,
        "order_latency_us": [1.0] * 98 + [1000000.0] * 2,
        "cpu_pct": [1.0] * 98 + [95.0] * 2,
        "mem_pct": [1.0] * 100,
        "rx_packets": [1000] * 100,
        "tx_packets": [1000] * 100,
        "drops": [0] * 100,
        "queue_depth": [1.0] * 98 + [500.0] * 2,
        "nic_interrupts": [100] * 100,
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


@pytest.fixture
def csv_with_memory_spike():
    """Create a CSV with memory spike."""
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=100, freq="1ms"),
        "md_seq": range(100),
        "md_latency_us": [1.0] * 98 + [1000000.0] * 2,
        "order_latency_us": [1.0] * 98 + [1000000.0] * 2,
        "cpu_pct": [1.0] * 100,
        "mem_pct": [1.0] * 98 + [95.0] * 2,
        "rx_packets": [1000] * 100,
        "tx_packets": [1000] * 100,
        "drops": [0] * 100,
        "queue_depth": [1.0] * 100,
        "nic_interrupts": [100] * 100,
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


@pytest.fixture
def csv_with_multiple_incidents():
    """Create a CSV with multiple separated incidents."""
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=300, freq="1ms"),
        "md_seq": range(300),
        "md_latency_us": [1.0] * 300,
        "order_latency_us": [1.0] * 300,
        "cpu_pct": [1.0] * 300,
        "mem_pct": [1.0] * 300,
        "rx_packets": [1000] * 300,
        "tx_packets": [1000] * 300,
        "drops": [0] * 300,
        "queue_depth": [1.0] * 300,
        "nic_interrupts": [100] * 300,
    }
    # First incident: rows 50-51
    for i in range(50, 52):
        data["md_latency_us"][i] = 1000000.0
        data["order_latency_us"][i] = 1000000.0
    # Second incident: rows 200-201
    for i in range(200, 202):
        data["md_latency_us"][i] = 1000000.0
        data["order_latency_us"][i] = 1000000.0
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


@pytest.fixture
def csv_with_very_few_rows():
    """Create a CSV with very few rows."""
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=10, freq="1ms"),
        "md_seq": range(10),
        "md_latency_us": [1.0] * 8 + [1000000.0] * 2,
        "order_latency_us": [1.0] * 8 + [1000000.0] * 2,
        "cpu_pct": [1.0] * 10,
        "mem_pct": [1.0] * 10,
        "rx_packets": [1000] * 10,
        "tx_packets": [1000] * 10,
        "drops": [0] * 10,
        "queue_depth": [1.0] * 10,
        "nic_interrupts": [100] * 10,
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    os.remove(path)


@pytest.fixture
def csv_with_no_affectation_cpu():
    """Create a CSV with CPU spike but no latency spike."""
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=100, freq="1ms"),
        "md_seq": range(100),
        "md_latency_us": [1.0] * 100,
        "order_latency_us": [1.0] * 100,
        "cpu_pct": [1.0] * 98 + [95.0] * 2,
        "mem_pct": [1.0] * 100,
        "rx_packets": [1000] * 100,
        "tx_packets": [1000] * 100,
        "drops": [0] * 100,
        "queue_depth": [1.0] * 100,
        "nic_interrupts": [100] * 100,
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


@pytest.fixture
def csv_with_no_affectation_multiple():
    """Create a CSV with CPU and memory spikes but no latency spike."""
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=100, freq="1ms"),
        "md_seq": range(100),
        "md_latency_us": [1.0] * 100,
        "order_latency_us": [1.0] * 100,
        "cpu_pct": [1.0] * 98 + [95.0] * 2,
        "mem_pct": [1.0] * 98 + [95.0] * 2,
        "rx_packets": [1000] * 100,
        "tx_packets": [1000] * 100,
        "drops": [0] * 100,
        "queue_depth": [1.0] * 100,
        "nic_interrupts": [100] * 100,
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


@pytest.fixture
def csv_with_mixed_incidents():
    """Create a CSV with both latency and non-latency anomalies."""
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=200, freq="1ms"),
        "md_seq": range(200),
        "md_latency_us": [1.0] * 200,
        "order_latency_us": [1.0] * 200,
        "cpu_pct": [1.0] * 200,
        "mem_pct": [1.0] * 200,
        "rx_packets": [1000] * 200,
        "tx_packets": [1000] * 200,
        "drops": [0] * 200,
        "queue_depth": [1.0] * 200,
        "nic_interrupts": [100] * 200,
    }
    # Latency spike at rows 50-51
    for i in range(50, 52):
        data["md_latency_us"][i] = 1000000.0
        data["order_latency_us"][i] = 1000000.0
    # CPU spike at rows 150-151 (no latency spike)
    for i in range(150, 152):
        data["cpu_pct"][i] = 95.0
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


@pytest.fixture
def csv_with_high_variance():
    """Create a CSV with high variance data."""
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=1000, freq="1ms"),
        "md_seq": range(1000),
        "md_latency_us": [1.0] * 1000,
        "order_latency_us": [1.0] * 1000,
        "cpu_pct": [1.0] * 1000,
        "mem_pct": [1.0] * 1000,
        "rx_packets": [1000] * 1000,
        "tx_packets": [1000] * 1000,
        "drops": [0] * 1000,
        "queue_depth": [1.0] * 1000,
        "nic_interrupts": [100] * 1000,
    }
    # Add some random-like spikes
    for i in [100, 101, 500, 501, 502, 900, 901, 902, 903]:
        data["md_latency_us"][i] = 5000000.0
        data["order_latency_us"][i] = 5000000.0
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


@pytest.fixture
def csv_with_cpu_core_pct():
    """Create a CSV with cpu_core_pct instead of cpu_pct."""
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=100, freq="1ms"),
        "md_seq": range(100),
        "md_latency_us": [1.0] * 98 + [1000000.0] * 2,
        "order_latency_us": [1.0] * 98 + [1000000.0] * 2,
        "cpu_core_pct": [1.0] * 98 + [95.0] * 2,
        "mem_pct": [1.0] * 100,
        "rx_packets": [1000] * 100,
        "tx_packets": [1000] * 100,
        "drops": [0] * 100,
        "queue_depth": [1.0] * 100,
        "nic_interrupts": [100] * 100,
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


@pytest.fixture
def invalid_csv_file():
    """Create an invalid CSV with missing columns."""
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=10, freq="1ms"),
        "wrong_column": range(10),
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    os.remove(path)


@pytest.fixture
def csv_with_non_numeric():
    """Create a CSV with non-numeric values where numeric expected."""
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=10, freq="1ms"),
        "md_seq": list(range(10)),
        "md_latency_us": ["foo"] * 10,
        "order_latency_us": [10.0] * 10,
        "cpu_pct": [10.0] * 10,
        "mem_pct": [10.0] * 10,
        "rx_packets": [1000] * 10,
        "tx_packets": [1000] * 10,
        "drops": [0] * 10,
        "queue_depth": [10.0] * 10,
        "nic_interrupts": [100] * 10,
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    os.remove(path)


@pytest.fixture
def csv_with_invalid_timestamp():
    """Create a CSV with invalid timestamp format."""
    data = {
        "timestamp": ["not-a-date"] * 10,
        "md_seq": range(10),
        "md_latency_us": [10.0] * 10,
        "order_latency_us": [10.0] * 10,
        "cpu_pct": [10.0] * 10,
        "mem_pct": [10.0] * 10,
        "rx_packets": [1000] * 10,
        "tx_packets": [1000] * 10,
        "drops": [0] * 10,
        "queue_depth": [10.0] * 10,
        "nic_interrupts": [100] * 10,
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    os.remove(path)


@pytest.fixture
def csv_with_sequence_gap_standalone():
    """Create a CSV with a standalone sequence gap (no latency spike)."""
    seqs = list(range(100))
    seqs[50] = 52  # Skip 50 and 51
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=100, freq="1ms"),
        "md_seq": seqs,
        "md_latency_us": [1.0] * 100,
        "order_latency_us": [1.0] * 100,
        "cpu_pct": [1.0] * 100,
        "mem_pct": [1.0] * 100,
        "rx_packets": [1000] * 100,
        "tx_packets": [1000] * 100,
        "drops": [0] * 100,
        "queue_depth": [1.0] * 100,
        "nic_interrupts": [100] * 100,
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


@pytest.fixture
def csv_with_sequence_gap_and_cpu():
    """Create a CSV with sequence gap and CPU spike (no latency spike)."""
    seqs = list(range(100))
    seqs[50] = 52  # Skip 50 and 51
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=100, freq="1ms"),
        "md_seq": seqs,
        "md_latency_us": [1.0] * 100,
        "order_latency_us": [1.0] * 100,
        "cpu_pct": [1.0] * 50 + [95.0] * 2 + [1.0] * 48,
        "mem_pct": [1.0] * 100,
        "rx_packets": [1000] * 100,
        "tx_packets": [1000] * 100,
        "drops": [0] * 100,
        "queue_depth": [1.0] * 100,
        "nic_interrupts": [100] * 100,
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


@pytest.fixture
def csv_with_sequence_gap_and_latency():
    """Create a CSV with sequence gap and latency spike at the same rows."""
    seqs = list(range(100))
    seqs[98] = 100  # Skip 98 and 99, aligned with latency spike rows
    data = {
        "timestamp": pd.date_range(start="2024-01-01", periods=100, freq="1ms"),
        "md_seq": seqs,
        "md_latency_us": [1.0] * 98 + [1000000.0] * 2,
        "order_latency_us": [1.0] * 98 + [1000000.0] * 2,
        "cpu_pct": [1.0] * 100,
        "mem_pct": [1.0] * 100,
        "rx_packets": [1000] * 100,
        "tx_packets": [1000] * 100,
        "drops": [0] * 100,
        "queue_depth": [1.0] * 100,
        "nic_interrupts": [100] * 100,
    }
    df = pd.DataFrame(data)
    fd, path = tempfile.mkstemp(suffix=".csv")
    os.close(fd)
    df.to_csv(path, index=False)
    yield path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
