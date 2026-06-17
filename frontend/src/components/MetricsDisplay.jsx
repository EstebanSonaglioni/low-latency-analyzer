import React from 'react';

const MetricsDisplay = ({ title, metrics }) => {
  if (!metrics) return null;

  return (
    <div className="section">
      <div className="section-title">{title}</div>
      <div className="metrics-grid">
        <div className="metric-item">
          <span className="metric-label">P50</span>
          <span className="metric-value">{metrics.p50?.toFixed(3)} us</span>
        </div>
        <div className="metric-item">
          <span className="metric-label">P95</span>
          <span className="metric-value">{metrics.p95?.toFixed(3)} us</span>
        </div>
        <div className="metric-item">
          <span className="metric-label">P99</span>
          <span className="metric-value">{metrics.p99?.toFixed(3)} us</span>
        </div>
        <div className="metric-item">
          <span className="metric-label">MAX</span>
          <span className="metric-value">{metrics.max?.toFixed(3)} us</span>
        </div>
        <div className="metric-item">
          <span className="metric-label">JITTER</span>
          <span className="metric-value">{metrics.jitter?.toFixed(3)} us</span>
        </div>
      </div>
    </div>
  );
};

export default MetricsDisplay;
