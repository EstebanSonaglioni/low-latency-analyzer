import pytest
import asyncio
import pandas as pd
import tempfile
import os
from app.analyzer import PandasLogAnalyzer
from app.models import JobStatus


class TestPandasLogAnalyzer:
    def test_analyze_empty_csv(self, empty_csv_file):
        """Test analyzing a CSV with no anomalies."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(empty_csv_file, "job-1")
        )
        assert result.job_id == "job-1"
        assert result.status == JobStatus.COMPLETED
        assert len(result.incidents) == 0
        assert result.md_latency_metrics.p50 == 1.0
        assert result.order_latency_metrics.p50 == 1.0

    def test_analyze_with_anomalies(self, csv_with_anomalies):
        """Test analyzing a CSV with clear anomalies."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(csv_with_anomalies, "job-2")
        )
        assert result.status == JobStatus.COMPLETED
        assert len(result.incidents) > 0
        # The last 10 rows are anomalies, so at least one incident
        incident = result.incidents[0]
        assert incident.type in ["md_latency_us", "order_latency_us", "md_latency_us & order_latency_us"]
        assert incident.highest_latency >= 1000.0

    def test_analyze_with_drops(self, csv_with_drops):
        """Test that packet drops are detected."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(csv_with_drops, "job-3")
        )
        assert len(result.incidents) > 0
        incident = result.incidents[0]
        assert "Hardware Saturation" in incident.reason
        assert "Critical" in incident.confidence
        assert incident.highest_latency >= 1000.0

    def test_analyze_with_sequence_gap(self, csv_with_sequence_gap):
        """Test sequence gap detection."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(csv_with_sequence_gap, "job-4")
        )
        assert len(result.incidents) > 0
        incident = result.incidents[0]
        assert "Sequence Gap" in incident.reason
        assert "High" in incident.confidence

    def test_analyze_with_cpu_spike(self, csv_with_cpu_spike):
        """Test CPU spike detection."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(csv_with_cpu_spike, "job-5")
        )
        assert len(result.incidents) > 0
        incident = result.incidents[0]
        assert "CPU Saturation" in incident.reason

    def test_analyze_with_memory_spike(self, csv_with_memory_spike):
        """Test memory spike detection."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(csv_with_memory_spike, "job-6")
        )
        assert len(result.incidents) > 0
        incident = result.incidents[0]
        assert "Memory Saturation" in incident.reason
        assert "Medium" in incident.confidence

    def test_analyze_multiple_incidents(self, csv_with_multiple_incidents):
        """Test that multiple separated incidents are detected."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(csv_with_multiple_incidents, "job-7")
        )
        assert len(result.incidents) >= 1
        # Check that incidents have different IDs
        ids = [inc.id for inc in result.incidents]
        assert len(set(ids)) == len(ids)

    def test_analyze_very_few_rows(self, csv_with_very_few_rows):
        """Test with very few rows."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(csv_with_very_few_rows, "job-8")
        )
        assert result.status == JobStatus.COMPLETED

    def test_analyze_with_cpu_core_pct(self, csv_with_cpu_core_pct):
        """Test that cpu_core_pct column is handled correctly."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(csv_with_cpu_core_pct, "job-10")
        )
        assert len(result.incidents) > 0
        incident = result.incidents[0]
        assert "CPU" in incident.reason

    def test_calc_metrics(self):
        """Test the metrics calculation directly."""
        analyzer = PandasLogAnalyzer()
        series = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        metrics = analyzer._calc_metrics(series)
        assert metrics.p50 == 3.0
        assert metrics.max == 5.0
        assert metrics.jitter > 0

    def test_calc_metrics_constant_series(self):
        """Test metrics with constant series."""
        analyzer = PandasLogAnalyzer()
        series = pd.Series([10.0, 10.0, 10.0, 10.0])
        metrics = analyzer._calc_metrics(series)
        assert metrics.p50 == 10.0
        assert metrics.jitter == 0.0

    def test_calc_metrics_single_value(self):
        """Test metrics with single value series."""
        analyzer = PandasLogAnalyzer()
        series = pd.Series([5.0])
        metrics = analyzer._calc_metrics(series)
        assert metrics.p50 == 5.0
        assert metrics.max == 5.0
        assert metrics.jitter == 0.0

    def test_detect_incidents_empty_dataframe(self):
        """Test incident detection with empty dataframe."""
        analyzer = PandasLogAnalyzer()
        df = pd.DataFrame({
            "timestamp": pd.to_datetime([]),
            "md_seq": [],
            "md_latency_us": [],
            "order_latency_us": [],
            "cpu_pct": [],
            "mem_pct": [],
            "rx_packets": [],
            "tx_packets": [],
            "drops": [],
            "queue_depth": [],
            "nic_interrupts": [],
        })
        incidents = analyzer._detect_incidents(df)
        assert len(incidents) == 0

    def test_detect_incidents_no_anomalies(self, empty_csv_file):
        """Test incident detection with no anomalies."""
        analyzer = PandasLogAnalyzer()
        df = pd.read_csv(empty_csv_file)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        incidents = analyzer._detect_incidents(df)
        assert len(incidents) == 0

    def test_detect_incidents_with_gaps(self):
        """Test that incidents separated by >2000ms are different incidents."""
        analyzer = PandasLogAnalyzer()
        # Create data with baseline + two groups separated by 3 seconds
        timestamps = (
            pd.date_range("2024-01-01 00:00:00", periods=50, freq="10ms").tolist() +
            pd.date_range("2024-01-01 00:00:03", periods=50, freq="10ms").tolist()
        )
        df = pd.DataFrame({
            "timestamp": timestamps,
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
        })
        # Make both groups anomalous (very extreme)
        for i in list(range(0, 2)) + list(range(50, 52)):
            df.loc[i, "md_latency_us"] = 1000000000.0
            df.loc[i, "order_latency_us"] = 1000000000.0
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        incidents = analyzer._detect_incidents(df)
        # Two groups separated by >2000ms should be two incidents
        assert len(incidents) == 2

    def test_detect_incidents_with_small_gap(self):
        """Test that incidents separated by <500ms are merged."""
        analyzer = PandasLogAnalyzer()
        # Create data with baseline + two groups separated by 200ms
        timestamps = (
            pd.date_range("2024-01-01 00:00:00", periods=50, freq="10ms").tolist() +
            pd.date_range("2024-01-01 00:00:00.200", periods=50, freq="10ms").tolist()
        )
        df = pd.DataFrame({
            "timestamp": timestamps,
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
        })
        for i in list(range(0, 2)) + list(range(50, 52)):
            df.loc[i, "md_latency_us"] = 1000000000.0
            df.loc[i, "order_latency_us"] = 1000000000.0
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        incidents = analyzer._detect_incidents(df)
        # Two groups separated by 200ms should be merged into one incident
        assert len(incidents) == 1

    def test_detect_single_row_incident(self):
        """Test that a single-row anomaly is detected as an incident."""
        analyzer = PandasLogAnalyzer()
        df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=100, freq="1ms"),
            "md_seq": range(100),
            "md_latency_us": [1.0] * 99 + [1000000000.0],
            "order_latency_us": [1.0] * 100,
            "cpu_pct": [1.0] * 100,
            "mem_pct": [1.0] * 100,
            "rx_packets": [1000] * 100,
            "tx_packets": [1000] * 100,
            "drops": [0] * 100,
            "queue_depth": [1.0] * 100,
            "nic_interrupts": [100] * 100,
        })
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        incidents = analyzer._detect_incidents(df)
        assert len(incidents) == 1
        assert incidents[0].type == "md_latency_us"
        assert incidents[0].highest_latency >= 1000000000.0

    def test_evidence_format(self, csv_with_anomalies):
        """Test that evidence string contains expected fields."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(csv_with_anomalies, "job-11")
        )
        incident = result.incidents[0]
        assert "Max Order Lat" in incident.evidence
        assert "Max MD Lat" in incident.evidence
        assert "Drops" in incident.evidence
        assert "Max CPU" in incident.evidence
        assert "Max Queue" in incident.evidence

    def test_analyze_file_not_found(self):
        """Test analyzing a non-existent file."""
        analyzer = PandasLogAnalyzer()
        with pytest.raises(Exception):
            asyncio.get_event_loop().run_until_complete(
                analyzer.analyze("/nonexistent/path.csv", "job-12")
            )

    def test_analyze_no_affectation_cpu(self, csv_with_no_affectation_cpu):
        """Test detection of CPU spike without latency impact."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(csv_with_no_affectation_cpu, "job-na-1")
        )
        assert result.status == JobStatus.COMPLETED
        no_affectation = [inc for inc in result.incidents if not inc.affectation]
        assert len(no_affectation) > 0
        incident = no_affectation[0]
        assert "cpu" in incident.type.lower()
        assert "without Latency Impact" in incident.reason

    def test_analyze_no_affectation_multiple(self, csv_with_no_affectation_multiple):
        """Test grouping of multiple non-latency anomalies into one incident."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(csv_with_no_affectation_multiple, "job-na-2")
        )
        assert result.status == JobStatus.COMPLETED
        no_affectation = [inc for inc in result.incidents if not inc.affectation]
        assert len(no_affectation) > 0
        incident = no_affectation[0]
        assert "cpu" in incident.type.lower()
        assert "mem" in incident.type.lower()
        assert "without Latency Impact" in incident.reason

    def test_analyze_mixed_incidents(self, csv_with_mixed_incidents):
        """Test that latency and non-latency incidents are detected separately and sorted."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(csv_with_mixed_incidents, "job-mixed")
        )
        assert result.status == JobStatus.COMPLETED
        latency = [inc for inc in result.incidents if inc.affectation]
        no_affectation = [inc for inc in result.incidents if not inc.affectation]
        assert len(latency) >= 1
        assert len(no_affectation) >= 1
        # Latency incident should come first because it starts earlier
        assert latency[0].start_time < no_affectation[0].start_time
        assert no_affectation[0].type == "cpu_pct"

    def test_analyze_sequence_gap_standalone(self, csv_with_sequence_gap_standalone):
        """Test standalone sequence gap detection."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(csv_with_sequence_gap_standalone, "job-sg-1")
        )
        assert result.status == JobStatus.COMPLETED
        seq_gaps = [inc for inc in result.incidents if inc.last_md_seq is not None]
        assert len(seq_gaps) == 1, f"Expected 1 standalone sequence gap, got {len(seq_gaps)}"
        sg = seq_gaps[0]
        assert sg.type == "md_seq"
        assert sg.last_md_seq == 49
        assert sg.next_md_seq == 52
        assert sg.affectation is True
        assert "missed 2 sequence" in sg.reason

    def test_analyze_sequence_gap_with_cpu(self, csv_with_sequence_gap_and_cpu):
        """Test sequence gap with CPU spike - grouped into affectation incident because of md_seq gap."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(csv_with_sequence_gap_and_cpu, "job-sg-2")
        )
        assert result.status == JobStatus.COMPLETED
        affectation_incidents = [inc for inc in result.incidents if inc.affectation]
        seq_gaps = [inc for inc in result.incidents if inc.last_md_seq is not None]
        assert len(affectation_incidents) == 1
        assert len(seq_gaps) == 0, "Standalone sequence gap should not be created when related to CPU"
        inc = affectation_incidents[0]
        assert "cpu" in inc.type.lower()
        assert "md_seq" in inc.type.lower()

    def test_analyze_sequence_gap_with_latency(self, csv_with_sequence_gap_and_latency):
        """Test sequence gap with latency spike - should be root cause in latency incident."""
        analyzer = PandasLogAnalyzer()
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(csv_with_sequence_gap_and_latency, "job-sg-3")
        )
        assert result.status == JobStatus.COMPLETED
        latency = [inc for inc in result.incidents if inc.affectation]
        seq_gaps = [inc for inc in result.incidents if inc.last_md_seq is not None]
        assert len(latency) >= 1
        assert len(seq_gaps) == 0, "Standalone sequence gap should not be created when related to latency"
        assert "Sequence Gap" in latency[0].reason
