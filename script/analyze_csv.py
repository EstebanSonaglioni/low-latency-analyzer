import sys
import os
import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import List, Optional


THRESHOLD_SIGMA = 5.0
CLEAN_DATA_QUANTILE = 0.95
GAP_THRESHOLD_MS = 2000.0
MIN_INCIDENT_DURATION_SECONDS = 0.0
SIGNIFICANCE_BASE_SCORE = 1.0


@dataclass
class LatencyMetrics:
    p50: float
    p95: float
    p99: float
    max: float
    jitter: float


@dataclass
class Incident:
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


@dataclass
class AnalysisResult:
    job_id: str
    md_latency_metrics: LatencyMetrics
    order_latency_metrics: LatencyMetrics
    incidents: List[Incident]


class PandasLogAnalyzer:
    def analyze(self, file_path: str, job_id: str) -> AnalysisResult:
        return self._blocking_analyze(file_path, job_id)

    def _blocking_analyze(self, file_path: str, job_id: str) -> AnalysisResult:
        print(f"[INFO] Reading CSV: {file_path}")
        df = pd.read_csv(file_path)
        print(f"[INFO] CSV loaded: {len(df)} rows, columns={list(df.columns)}")
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.sort_values("timestamp").reset_index(drop=True)

        md_metrics = self._calc_metrics(df["md_latency_us"])
        order_metrics = self._calc_metrics(df["order_latency_us"])
        print("[INFO] Metrics calculated")

        incidents = self._detect_incidents(df)
        print(f"[INFO] Incidents detected: {len(incidents)}")

        return AnalysisResult(
            job_id=job_id,
            md_latency_metrics=md_metrics,
            order_latency_metrics=order_metrics,
            incidents=incidents,
        )

    def _calc_metrics(self, series: pd.Series) -> LatencyMetrics:
        if len(series) <= 1:
            jitter = 0.0
        else:
            jitter = np.mean(np.abs(np.diff(series)))
        return LatencyMetrics(
            p50=series.quantile(0.50),
            p95=series.quantile(0.95),
            p99=series.quantile(0.99),
            max=series.max(),
            jitter=jitter,
        )

    def _detect_incidents(self, df: pd.DataFrame) -> list:
        cpu_col = "cpu_core_pct" if "cpu_core_pct" in df.columns else "cpu_pct"

        df = df.copy()
        df["seq_diff"] = df["md_seq"].diff()
        df["anomaly_seq"] = (df["seq_diff"] != 1) & (df["seq_diff"].notna())

        thresholds = self._compute_thresholds(df, cpu_col)
        print(f"[INFO] Thresholds: MD={thresholds['md']:.1f}us, Order={thresholds['order']:.1f}us")

        df_latency_anomalies = self._detect_sustained_anomalies(df, thresholds)
        latency_incidents = []
        if len(df_latency_anomalies) > 0:
            grouped_latency = self._group_anomalies_into_incidents(df_latency_anomalies)
            for idx, group in grouped_latency:
                duration = (group["timestamp"].max() - group["timestamp"].min()).total_seconds()
                if duration < MIN_INCIDENT_DURATION_SECONDS:
                    continue
                incident = self._build_incident(idx, group, cpu_col, thresholds)
                latency_incidents.append(incident)

        no_affectation_incidents = self._detect_no_affectation_incidents(df, df_latency_anomalies, cpu_col, thresholds)

        seq_gap_incidents = self._detect_standalone_seq_gap_incidents(df, df_latency_anomalies, cpu_col, thresholds)

        all_incidents = latency_incidents + no_affectation_incidents + seq_gap_incidents
        all_incidents.sort(key=lambda x: x.start_time)

        for i, inc in enumerate(all_incidents):
            inc.id = f"INC-{i}"

        return all_incidents

    def _compute_thresholds(self, df: pd.DataFrame, cpu_col: str) -> dict:
        sigma = THRESHOLD_SIGMA
        quantile = CLEAN_DATA_QUANTILE

        md_clean = df[df["md_latency_us"] <= df["md_latency_us"].quantile(quantile)]["md_latency_us"]
        order_clean = df[df["order_latency_us"] <= df["order_latency_us"].quantile(quantile)]["order_latency_us"]

        md_threshold = md_clean.mean() + sigma * md_clean.std()
        order_threshold = order_clean.mean() + sigma * order_clean.std()

        return {
            "md": md_threshold,
            "order": order_threshold,
            "cpu": df[cpu_col].mean() + sigma * df[cpu_col].std(),
            "mem": df["mem_pct"].mean() + sigma * df["mem_pct"].std(),
            "queue": df["queue_depth"].mean() + sigma * df["queue_depth"].std(),
            "nic_interrupts": df["nic_interrupts"].mean() + sigma * df["nic_interrupts"].std(),
            "rx_packets": df["rx_packets"].mean() + sigma * df["rx_packets"].std(),
            "tx_packets": df["tx_packets"].mean() + sigma * df["tx_packets"].std(),
        }

    def _detect_sustained_anomalies(self, df: pd.DataFrame, thresholds: dict) -> pd.DataFrame:
        df = df.copy()
        df["anomaly_md"] = df["md_latency_us"] > thresholds["md"]
        df["anomaly_order"] = df["order_latency_us"] > thresholds["order"]
        df["anomaly_row"] = df["anomaly_md"] | df["anomaly_order"]
        df["is_sustained"] = df["anomaly_row"]
        return df[df["is_sustained"]].copy()

    def _group_anomalies_into_incidents(self, df_anomalies: pd.DataFrame):
        df_anomalies = df_anomalies.sort_values("timestamp").reset_index(drop=True)
        df_anomalies["time_diff_ms"] = df_anomalies["timestamp"].diff().dt.total_seconds() * 1000
        df_anomalies["new_group"] = df_anomalies["time_diff_ms"] > GAP_THRESHOLD_MS
        df_anomalies["incident_id"] = df_anomalies["new_group"].cumsum()
        return df_anomalies.groupby("incident_id")

    def _build_incident(self, idx, group: pd.DataFrame, cpu_col: str, thresholds: dict) -> Incident:
        start = group["timestamp"].min()
        end = group["timestamp"].max()
        duration = (end - start).total_seconds()
        num_rows = len(group)

        reason, confidence = self._classify_reason(group, cpu_col, thresholds)
        type_str, highest = self._determine_type_and_highest_latency(group)
        evidence = self._build_evidence(group, cpu_col, duration, num_rows)

        return Incident(
            id=f"INC-{idx}",
            start_time=start.strftime("%Y-%m-%d %H:%M:%S.%f"),
            end_time=end.strftime("%Y-%m-%d %H:%M:%S.%f"),
            duration_seconds=duration,
            type=type_str,
            highest_latency=highest,
            reason=reason,
            confidence=confidence,
            evidence=evidence,
            affectation=True,
        )

    def _detect_no_affectation_incidents(self, df, latency_anomalies_df, cpu_col, thresholds):
        """Detect infrastructure anomalies that don't affect latency.

        Incidents containing packet drops or md_seq gaps are escalated to
        affectation=True regardless of latency levels.
        """
        df = df.copy()
        df["anomaly_cpu"] = df[cpu_col] > thresholds["cpu"]
        df["anomaly_mem"] = df["mem_pct"] > thresholds["mem"]
        df["anomaly_queue"] = df["queue_depth"] > thresholds["queue"]
        df["anomaly_drops"] = df["drops"] > 0
        df["anomaly_nic"] = df["nic_interrupts"] > thresholds["nic_interrupts"]
        df["anomaly_rx"] = df["rx_packets"] > thresholds["rx_packets"]
        df["anomaly_tx"] = df["tx_packets"] > thresholds["tx_packets"]

        df["latency_normal"] = (df["md_latency_us"] <= thresholds["md"]) & (df["order_latency_us"] <= thresholds["order"])
        infra_cols = ["anomaly_cpu", "anomaly_mem", "anomaly_queue", "anomaly_drops", "anomaly_nic", "anomaly_rx", "anomaly_tx"]
        df["infra_anomaly"] = df[infra_cols].any(axis=1)
        df["candidate"] = df["infra_anomaly"] & df["latency_normal"]

        if len(latency_anomalies_df) > 0:
            latency_timestamps = set(latency_anomalies_df["timestamp"])
            df["in_latency_anomaly"] = df["timestamp"].isin(latency_timestamps)
            df["candidate"] = df["candidate"] & ~df["in_latency_anomaly"]

        candidates = df[df["candidate"]].copy()
        if len(candidates) == 0:
            return []

        grouped = self._group_anomalies_into_incidents(candidates)
        incidents = []
        for idx, group in grouped:
            duration = (group["timestamp"].max() - group["timestamp"].min()).total_seconds()
            if duration < MIN_INCIDENT_DURATION_SECONDS:
                continue

            affected_metrics = []
            if group["anomaly_cpu"].any():
                affected_metrics.append(cpu_col)
            if group["anomaly_mem"].any():
                affected_metrics.append("mem_pct")
            if group["anomaly_queue"].any():
                affected_metrics.append("queue_depth")
            if group["anomaly_drops"].any():
                affected_metrics.append("drops")
            if group["anomaly_nic"].any():
                affected_metrics.append("nic_interrupts")
            if group["anomaly_rx"].any():
                affected_metrics.append("rx_packets")
            if group["anomaly_tx"].any():
                affected_metrics.append("tx_packets")
            if group["anomaly_seq"].any():
                affected_metrics.append("md_seq")

            type_str = ", ".join(affected_metrics) if affected_metrics else "unknown"

            # Escalate to affectation if drops or sequence gaps are present
            has_affectation_markers = group["anomaly_drops"].any() or group["anomaly_seq"].any()
            if has_affectation_markers:
                reason, confidence = self._classify_reason(group, cpu_col, thresholds)
                affectation = True
            else:
                reason, confidence = self._classify_no_affectation_reason(group, cpu_col, thresholds)
                affectation = False

            start = group["timestamp"].min()
            end = group["timestamp"].max()
            num_rows = len(group)
            max_order = group["order_latency_us"].max()
            max_md = group["md_latency_us"].max()
            highest = max(max_md, max_order)
            evidence = self._build_evidence(group, cpu_col, duration, num_rows)

            incident = Incident(
                id=f"INC-NA-{idx}",
                start_time=start.strftime("%Y-%m-%d %H:%M:%S.%f"),
                end_time=end.strftime("%Y-%m-%d %H:%M:%S.%f"),
                duration_seconds=duration,
                type=type_str,
                highest_latency=highest,
                reason=reason,
                confidence=confidence,
                evidence=evidence,
                affectation=affectation,
            )
            incidents.append(incident)

        return incidents

    def _detect_standalone_seq_gap_incidents(self, df, latency_anomalies_df, cpu_col, thresholds):
        df = df.copy()
        df["latency_normal"] = (df["md_latency_us"] <= thresholds["md"]) & (df["order_latency_us"] <= thresholds["order"])
        df["infra_anomaly"] = (
            (df[cpu_col] > thresholds["cpu"]) |
            (df["mem_pct"] > thresholds["mem"]) |
            (df["queue_depth"] > thresholds["queue"]) |
            (df["drops"] > 0) |
            (df["nic_interrupts"] > thresholds["nic_interrupts"]) |
            (df["rx_packets"] > thresholds["rx_packets"]) |
            (df["tx_packets"] > thresholds["tx_packets"])
        )
        df["candidate"] = df["anomaly_seq"] & df["latency_normal"] & ~df["infra_anomaly"]

        if len(latency_anomalies_df) > 0:
            latency_timestamps = set(latency_anomalies_df["timestamp"])
            df["in_latency_anomaly"] = df["timestamp"].isin(latency_timestamps)
            df["candidate"] = df["candidate"] & ~df["in_latency_anomaly"]

        candidates = df[df["candidate"]].copy()
        if len(candidates) == 0:
            return []

        grouped = self._group_anomalies_into_incidents(candidates)
        incidents = []
        for idx, group in grouped:
            duration = (group["timestamp"].max() - group["timestamp"].min()).total_seconds()
            if duration < MIN_INCIDENT_DURATION_SECONDS:
                continue

            start = group["timestamp"].min()
            end = group["timestamp"].max()
            num_rows = len(group)
            max_order = group["order_latency_us"].max()
            max_md = group["md_latency_us"].max()
            highest = max(max_md, max_order)

            first_row = group.iloc[0]
            seq_diff = int(first_row["seq_diff"])
            last_md_seq = int(first_row["md_seq"] - seq_diff)
            next_md_seq = int(first_row["md_seq"])
            missed = max(0, seq_diff - 1)

            reason = f"Market Data Sequence Gap (missed {missed} sequence(s))"
            evidence = self._build_evidence(group, cpu_col, duration, num_rows)

            incident = Incident(
                id=f"INC-SG-{idx}",
                start_time=start.strftime("%Y-%m-%d %H:%M:%S.%f"),
                end_time=end.strftime("%Y-%m-%d %H:%M:%S.%f"),
                duration_seconds=duration,
                type="md_seq",
                highest_latency=highest,
                reason=reason,
                confidence="High",
                evidence=evidence,
                affectation=True,
                last_md_seq=last_md_seq,
                next_md_seq=next_md_seq,
            )
            incidents.append(incident)

        return incidents

    def _classify_reason(self, group: pd.DataFrame, cpu_col: str, thresholds: dict) -> tuple:
        had_drops = group["drops"].max() > 0
        had_high_queue = group["queue_depth"].max() > thresholds["queue"]
        had_high_cpu = group[cpu_col].max() > thresholds["cpu"]
        had_high_mem = group["mem_pct"].max() > thresholds["mem"]
        had_sequence_jump = group["anomaly_seq"].any() if "anomaly_seq" in group.columns else False

        if had_drops:
            return "Hardware Saturation (NIC Packet Drops)", "Critical / Absolute"
        if had_sequence_jump and not had_drops:
            return "External Network Packet Loss (Sequence Gap)", "High"
        if had_high_queue and had_high_cpu:
            return "CPU Saturation (Queued processing threads)", "High"
        if had_high_queue and not had_high_cpu:
            return "Macroscopic Traffic Burst (Network Microburst / Full Queue)", "High"
        if had_high_cpu:
            return "Computation Overload (CPU Spike without network impact)", "Medium"
        if had_high_mem:
            return "Memory Saturation (Possible Memory Leak / GC Pause)", "Medium"
        return "Undetermined / Application Noise", "Low"

    def _classify_no_affectation_reason(self, group: pd.DataFrame, cpu_col: str, thresholds: dict) -> tuple:
        had_drops = group["drops"].max() > 0
        had_high_queue = group["queue_depth"].max() > thresholds["queue"]
        had_high_cpu = group[cpu_col].max() > thresholds["cpu"]
        had_high_mem = group["mem_pct"].max() > thresholds["mem"]
        had_sequence_jump = group["anomaly_seq"].any() if "anomaly_seq" in group.columns else False

        if had_drops:
            return "Hardware Saturation (NIC Packet Drops) without Latency Impact", "Medium"
        if had_sequence_jump and not had_drops:
            return "External Network Packet Loss (Sequence Gap) without Latency Impact", "Medium"
        if had_high_queue and had_high_cpu:
            return "CPU Saturation (Queued processing threads) without Latency Impact", "Medium"
        if had_high_queue and not had_high_cpu:
            return "Macroscopic Traffic Burst (Network Microburst / Full Queue) without Latency Impact", "Medium"
        if had_high_cpu:
            return "Computation Overload (CPU Spike without network impact) without Latency Impact", "Low"
        if had_high_mem:
            return "Memory Saturation (Possible Memory Leak / GC Pause) without Latency Impact", "Low"
        return "Infrastructure Anomaly without Latency Impact", "Low"

    def _determine_type_and_highest_latency(self, group: pd.DataFrame) -> tuple:
        max_order_lat = group["order_latency_us"].max()
        max_md_lat = group["md_latency_us"].max()
        if group["anomaly_md"].any() and group["anomaly_order"].any():
            return "md_latency_us & order_latency_us", max(max_md_lat, max_order_lat)
        if group["anomaly_md"].any():
            return "md_latency_us", max_md_lat
        if group["anomaly_order"].any():
            return "order_latency_us", max_order_lat
        return "unknown", max(max_md_lat, max_order_lat)

    def _build_evidence(self, group: pd.DataFrame, cpu_col: str, duration: float, num_rows: int) -> str:
        return (
            f"Duration: {duration:.1f}s | Rows: {num_rows} | "
            f"Max Order Lat: {group['order_latency_us'].max():.1f} us | "
            f"Max MD Lat: {group['md_latency_us'].max():.1f} us | "
            f"Drops: {group['drops'].sum()} | "
            f"Max CPU: {group[cpu_col].max():.1f}% | "
            f"Max Queue: {group['queue_depth'].max():.1f}"
        )


def print_report(result: AnalysisResult):
    print()
    print("=" * 80)
    print("LOW LATENCY LOG ANALYZER REPORT")
    print("=" * 80)

    print("\nMARKET DATA LATENCY METRICS")
    print("-" * 40)
    print(f"  p50:    {result.md_latency_metrics.p50:.2f} us")
    print(f"  p95:    {result.md_latency_metrics.p95:.2f} us")
    print(f"  p99:    {result.md_latency_metrics.p99:.2f} us")
    print(f"  max:    {result.md_latency_metrics.max:.2f} us")
    print(f"  jitter: {result.md_latency_metrics.jitter:.2f} us")

    print("\nORDER LATENCY METRICS")
    print("-" * 40)
    print(f"  p50:    {result.order_latency_metrics.p50:.2f} us")
    print(f"  p95:    {result.order_latency_metrics.p95:.2f} us")
    print(f"  p99:    {result.order_latency_metrics.p99:.2f} us")
    print(f"  max:    {result.order_latency_metrics.max:.2f} us")
    print(f"  jitter: {result.order_latency_metrics.jitter:.2f} us")

    print(f"\n{'=' * 80}")
    print(f"INCIDENTS DETECTED: {len(result.incidents)}")
    print(f"{'=' * 80}")

    if not result.incidents:
        print("\n  No incidents detected.")
        return

    for i, inc in enumerate(result.incidents):
        print(f"\n{'-' * 80}")
        print(f"INCIDENT #{i + 1}: {inc.id}")
        print(f"{'-' * 80}")
        print(f"  Type:              {inc.type}")
        print(f"  Affectation:       {'YES' if inc.affectation else 'NO'}")
        print(f"  Start Time:        {inc.start_time}")
        print(f"  End Time:          {inc.end_time}")
        print(f"  Duration:          {inc.duration_seconds:.2f} s")

        if inc.last_md_seq is not None:
            print(f"  Last md_seq:       {inc.last_md_seq}")
            print(f"  Next md_seq:       {inc.next_md_seq}")
            print(f"  Missed:            {inc.next_md_seq - inc.last_md_seq - 1}")
        else:
            print(f"  Highest Latency:   {inc.highest_latency:.1f} us")

        print(f"  Reason:            {inc.reason}")
        print(f"  Confidence:        {inc.confidence}")
        print(f"  Evidence:          {inc.evidence}")

    print(f"\n{'=' * 80}")
    print("END OF REPORT")
    print(f"{'=' * 80}\n")


def main():
    if len(sys.argv) >= 2:
        file_path = sys.argv[1]
    else:
        file_path = input("Enter the path to the CSV file: ").strip()

    if not file_path:
        print("[ERROR] No file path provided.")
        sys.exit(1)

    if not os.path.exists(file_path):
        print(f"[ERROR] File not found: {file_path}")
        sys.exit(1)

    analyzer = PandasLogAnalyzer()
    result = analyzer.analyze(file_path, "standalone-analysis")
    print_report(result)


if __name__ == "__main__":
    main()
