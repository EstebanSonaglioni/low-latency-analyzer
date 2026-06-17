import React, { useState } from 'react';
import FileUpload from './components/FileUpload';
import MetricsDisplay from './components/MetricsDisplay';
import IncidentCard from './components/IncidentCard';
import ChartsModal from './components/ChartsModal';
import { uploadCSV } from './services/api';
import { connectWebSocket } from './services/websocket';

function App() {
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState('');
  const [result, setResult] = useState(null);
  const [csvData, setCsvData] = useState(null);
  const [showModal, setShowModal] = useState(false);

  const handleUpload = async (file, data) => {
    setError(null);
    setLoading(true);
    setStatus('Uploading CSV...');
    setResult(null);
    setCsvData(data);

    try {
      const response = await uploadCSV(file);
      if (response.error) {
        throw new Error(response.error);
      }
      const jobId = response.job_id;
      setStatus(`Job ${jobId} created. Waiting for analysis via WebSocket...`);

      connectWebSocket(
        jobId,
        (analysisResult) => {
          if (analysisResult.error_message) {
            setError(`Analysis failed: ${analysisResult.error_message}`);
            setStatus('');
          } else {
            setResult(analysisResult);
            setStatus('Analysis complete.');
          }
          setLoading(false);
        },
        (err) => {
          setError(`WebSocket error: ${err.message || err}`);
          setLoading(false);
          setStatus('');
        },
        () => {
          console.log('WebSocket closed');
        }
      );
    } catch (err) {
      setError(err.message);
      setLoading(false);
      setStatus('');
    }
  };

  const handleError = (msg) => {
    setError(msg);
    setLoading(false);
    setStatus('');
    setResult(null);
    setCsvData(null);
  };

  return (
    <div className="container">
      <div className="section">
        <div className="section-title">HFT Log Analyzer</div>
        <FileUpload onUpload={handleUpload} onError={handleError} disabled={loading} />
        {status && <div className="status">&gt; {status}</div>}
        {error && <div className="error">{error}</div>}
        {csvData && (
          <button style={{ marginTop: '15px' }} onClick={() => setShowModal(true)}>
            View Charts
          </button>
        )}
      </div>

      {result && (
        <>
          <MetricsDisplay title="Market Data Latency Metrics" metrics={result.md_latency_metrics} />
          <MetricsDisplay title="Order Latency Metrics" metrics={result.order_latency_metrics} />

          <div className="section">
            <div className="section-title">Incidents Detected ({result.incidents.length})</div>
            {result.incidents.length === 0 ? (
              <div>No incidents detected.</div>
            ) : (
              result.incidents.map((incident) => (
                <IncidentCard key={incident.id} incident={incident} />
              ))
            )}
          </div>
        </>
      )}

      {showModal && (
        <ChartsModal data={csvData} onClose={() => setShowModal(false)} />
      )}
    </div>
  );
}

export default App;
