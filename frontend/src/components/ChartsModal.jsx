import React, { useMemo, useState, useEffect } from 'react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';

const FIELDS = [
  'md_latency_us',
  'order_latency_us',
  'cpu_pct',
  'mem_pct',
  'rx_packets',
  'tx_packets',
  'drops',
  'queue_depth',
  'nic_interrupts',
];

const fieldLabels = {
  md_latency_us: 'Market Data Latency (us)',
  order_latency_us: 'Order Latency (us)',
  cpu_pct: 'CPU %',
  mem_pct: 'Memory %',
  rx_packets: 'RX Packets',
  tx_packets: 'TX Packets',
  drops: 'Drops',
  queue_depth: 'Queue Depth',
  nic_interrupts: 'NIC Interrupts',
};

const COLORS = [
  '#8884d8',
  '#82ca9d',
  '#ffc658',
  '#ff7300',
  '#00C49F',
  '#FFBB28',
  '#FF8042',
  '#0088FE',
  '#a4de6c',
];

const MAX_POINTS = 1000;

function sampleData(data, maxPoints) {
  if (data.length <= maxPoints) return data;
  const step = Math.ceil(data.length / maxPoints);
  return data.filter((_, i) => i % step === 0);
}

const ChartsModal = ({ data, onClose }) => {
  const [loading, setLoading] = useState(true);
  const chartData = useMemo(() => sampleData(data, MAX_POINTS), [data]);

  useEffect(() => {
    const timer = setTimeout(() => setLoading(false), 100);
    return () => clearTimeout(timer);
  }, []);

  if (!chartData || chartData.length === 0) return null;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="section-title">CSV Data Charts</div>
          <button onClick={onClose} className="modal-close-btn">Close</button>
        </div>
        <div className="modal-body">
          {loading ? (
            <div className="loading-overlay">
              <div className="loading-spinner"></div>
              <div className="loading-text">Loading charts...</div>
            </div>
          ) : (
            FIELDS.map((field, index) => (
              <div key={field} className="chart-section">
                <div className="chart-title">{fieldLabels[field]}</div>
                <ResponsiveContainer width="100%" height={300}>
                  <LineChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis
                      dataKey="timestamp"
                      tick={{ fontSize: 10 }}
                      angle={-45}
                      textAnchor="end"
                      height={60}
                      interval="preserveStartEnd"
                      minTickGap={20}
                    />
                    <YAxis tick={{ fontSize: 12 }} />
                    <Tooltip
                      labelFormatter={(value) => `Time: ${value}`}
                      formatter={(value) => [value, fieldLabels[field]]}
                    />
                    <Legend />
                    <Line
                      type="monotone"
                      dataKey={field}
                      stroke={COLORS[index % COLORS.length]}
                      dot={false}
                      strokeWidth={2}
                      name={fieldLabels[field]}
                      isAnimationActive={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};

export default ChartsModal;
