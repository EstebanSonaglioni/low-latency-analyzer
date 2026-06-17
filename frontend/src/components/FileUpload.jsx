import React, { useRef } from 'react';

const EXPECTED_HEADERS = [
  'timestamp',
  'md_seq',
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

const FileUpload = ({ onUpload, onError, disabled }) => {
  const fileInputRef = useRef(null);

  const handleClick = () => {
    if (fileInputRef.current) {
      fileInputRef.current.click();
    }
  };

  const parseCSVData = (text) => {
    const lines = text.split('\n').filter(line => line.trim());
    if (lines.length <= 1) return [];

    const headers = lines[0].trim().split(',').map(h => h.trim());
    const data = [];

    for (let i = 1; i < lines.length; i++) {
      const values = lines[i].trim().split(',');
      if (values.length !== headers.length) continue;

      const row = {};
      headers.forEach((header, index) => {
        const value = values[index].trim();
        row[header] = header === 'timestamp' ? value : Number(value);
      });
      data.push(row);
    }

    return data;
  };

  const validateFile = (file) => {
    return new Promise((resolve, reject) => {
      if (!file.name.endsWith('.csv')) {
        reject(new Error('File must be a CSV.'));
        return;
      }

      const reader = new FileReader();
      reader.onload = (e) => {
        const text = e.target.result;
        const lines = text.split('\n');
        if (lines.length === 0) {
          reject(new Error('CSV file is empty.'));
          return;
        }

        const headers = lines[0].trim().split(',').map(h => h.trim());
        const missing = [];
        const wrong = [];

        for (const expected of EXPECTED_HEADERS) {
          if (!headers.includes(expected)) {
            missing.push(expected);
          }
        }

        for (const header of headers) {
          if (header && !EXPECTED_HEADERS.includes(header)) {
            wrong.push(header);
          }
        }

        if (missing.length > 0 || wrong.length > 0) {
          let msg = 'CSV header validation failed. ';
          if (missing.length > 0) {
            msg += `Missing or incorrect fields: ${missing.join(', ')}. `;
          }
          if (wrong.length > 0) {
            msg += `Unexpected fields: ${wrong.join(', ')}. `;
          }
          msg += `Expected fields: ${EXPECTED_HEADERS.join(', ')}.`;
          reject(new Error(msg));
          return;
        }

        const data = parseCSVData(text);
        resolve({ file, data });
      };
      reader.onerror = () => reject(new Error('Failed to read file.'));
      reader.readAsText(file);
    });
  };

  const handleChange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    try {
      const { file: validatedFile, data } = await validateFile(file);
      onUpload(validatedFile, data);
    } catch (err) {
      onError(err.message);
    }
  };

  return (
    <div>
      <input
        type="file"
        accept=".csv"
        ref={fileInputRef}
        onChange={handleChange}
        disabled={disabled}
      />
      <button onClick={handleClick} disabled={disabled}>
        Upload CSV
      </button>
    </div>
  );
};

export default FileUpload;
