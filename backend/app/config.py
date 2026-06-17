import os
from dotenv import load_dotenv

load_dotenv()


class AnalyzerConfig:
    """Configuration for the HFT log analyzer, loaded from environment variables."""

    # CORS origins (comma-separated list, or * for all)
    CORS_ORIGINS: str = os.getenv("CORS_ORIGINS", "*")

    # Threshold computation
    THRESHOLD_SIGMA: float = float(os.getenv("ANALYZER_THRESHOLD_SIGMA", "5.0"))
    CLEAN_DATA_QUANTILE: float = float(os.getenv("ANALYZER_CLEAN_DATA_QUANTILE", "0.95"))

    # Incident grouping
    GAP_THRESHOLD_MS: float = float(os.getenv("ANALYZER_GAP_THRESHOLD_MS", "2000.0"))

    # Minimum incident duration in seconds (0.0 to allow single-row incidents)
    MIN_INCIDENT_DURATION_SECONDS: float = float(os.getenv("ANALYZER_MIN_INCIDENT_DURATION_SECONDS", "0.0"))

    # Sorting / ranking
    SIGNIFICANCE_BASE_SCORE: float = float(os.getenv("ANALYZER_SIGNIFICANCE_BASE_SCORE", "1.0"))
