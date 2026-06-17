# HFT Log Analyzer

A full-stack **Low Latency Analyzer** designed for High-Frequency Trading (HFT) infrastructure. It ingests CSV logs containing market-data and order latency metrics, detects anomalies, classifies root causes, and presents results through a reactive web UI with real-time charts.

---

## Architecture

| Layer | Technology |
|-------|------------|
| **Backend** | Python 3.12+ · FastAPI · Pandas · NumPy |
| **Frontend** | React 19 · Vite · Recharts |
| **Deployment** | Docker Compose |

---

## Main Features

### 1. Statistical Latency Metrics
Computes percentile and jitter statistics for both **Market Data** (`md_latency_us`) and **Order** (`order_latency_us`) paths:
- **P50, P95, P99, Max, Jitter**

### 2. Adaptive Anomaly Detection
Uses a robust, data-driven threshold per metric:
- Filters out the top 5 % tail (`clean_data_quantile = 0.95`)
- Threshold = `mean + 5σ` on the cleaned distribution
- Automatically adapts to each CSV file’s baseline behavior

### 3. Multi-Phase Incident Detection
Detects and groups incidents across three independent phases:

| Phase | What it catches |
|-------|-----------------|
| **Latency Anomalies** | Sustained spikes in `md_latency_us` and/or `order_latency_us` |
| **Infrastructure Anomalies** | CPU, memory, queue-depth, NIC interrupt, packet (RX/TX), or drop spikes **without** corresponding latency spikes |
| **Standalone Sequence Gaps** | `md_seq` discontinuities isolated from other anomalies |

Incidents are grouped by time gaps (`> 2 s` by default) and sorted chronologically.

### 4. Intelligent Root-Cause Classification
Each incident is assigned a **reason** and a **confidence** level based on correlated signals:

| Reason | Confidence |
|--------|------------|
| Hardware Saturation (NIC Packet Drops) | Critical / Absolute |
| External Network Packet Loss (Sequence Gap) | High |
| CPU Saturation (Queued processing threads) | High |
| Macroscopic Traffic Burst (Network Microburst / Full Queue) | High |
| Computation Overload (CPU Spike without network impact) | Medium |
| Memory Saturation (Possible Memory Leak / GC Pause) | Medium |
| Undetermined / Application Noise | Low |

Infrastructure-only incidents receive parallel classifications with a *"without Latency Impact"* suffix and reduced confidence.

### 5. Affectation Flagging
Incidents are tagged with an **`affectation`** boolean:
- `true` — the anomaly directly impacted trading latency (or contained packet drops / sequence gaps)
- `false` — the anomaly was observed in infrastructure metrics but latency remained normal

### 6. Real-Time WebSocket Notifications
The backend pushes analysis results to connected clients instantly via WebSocket, so the UI updates live without polling.

### 7. Interactive React Dashboard
- **Drag-and-drop CSV upload** with client-side header validation
- **Metrics cards** for quick overview
- **Incident cards** with full evidence, timestamps, duration, and sequence-gap details
- **Charts modal** — interactive Recharts line graphs for every metric (down-sampled to 1 000 points for performance)

### 8. Standalone CLI Script
`script/analyze_csv.py` lets you run the exact same analysis engine from the command line, producing a formatted text report without the web stack.

### 9. Configurable via Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `ANALYZER_THRESHOLD_SIGMA` | `5.0` | Number of standard deviations for anomaly thresholds |
| `ANALYZER_CLEAN_DATA_QUANTILE` | `0.95` | Quantile used to discard tail noise before threshold computation |
| `ANALYZER_GAP_THRESHOLD_MS` | `2000.0` | Time gap (ms) that splits adjacent anomalies into separate incidents |
| `ANALYZER_MIN_INCIDENT_DURATION_SECONDS` | `0.0` | Minimum duration for an incident to be reported |
| `ANALYZER_SIGNIFICANCE_BASE_SCORE` | `1.0` | Base multiplier for incident significance ranking |
| `CORS_ORIGINS` | `*` | Allowed CORS origins |

### 10. Docker Compose Deployment
One command spins up both backend (`:8000`) and frontend (`:80`) containers.

---

## CSV Format

The analyzer expects CSV files with the following columns:

```csv
timestamp,md_seq,md_latency_us,order_latency_us,cpu_pct,mem_pct,rx_packets,tx_packets,drops,queue_depth,nic_interrupts
```

- `timestamp` — any parseable datetime string
- Numeric columns must contain valid numbers
- Optional column `cpu_core_pct` is accepted as a CPU alternative

---

## Quick Start

### Run with Docker Compose

```bash
docker compose up --build
```

- Frontend: http://localhost
- Backend API: http://localhost:8000

### Run Locally (Backend)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # .venv\Scripts\activate on Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Run Locally (Frontend)

```bash
cd frontend
npm install
npm run dev
```

### Run Standalone CLI

```bash
python script/analyze_csv.py path/to/log.csv
```

---

## Testing

The backend includes a comprehensive pytest suite covering:
- CSV validation
- Metric calculations
- Anomaly detection (latency spikes, drops, sequence gaps, CPU/memory spikes)
- Multi-incident scenarios
- Edge cases (empty files, very few rows, malformed data)

```bash
cd backend
pytest
```

---

## License

This project is provided as-is for demonstration and internal tooling purposes.
