const WS_BASE_URL = import.meta.env.VITE_WS_BASE_URL || 'ws://localhost:8000';

export const connectWebSocket = (jobId, onMessage, onError, onClose) => {
  const ws = new WebSocket(`${WS_BASE_URL}/ws/${jobId}`);

  ws.onopen = () => {
    console.log(`WebSocket connected for job ${jobId}`);
  };

  ws.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data);
      onMessage(data);
      ws.close();
    } catch (err) {
      onError(err);
    }
  };

  ws.onerror = (error) => {
    onError(error);
  };

  ws.onclose = () => {
    onClose();
  };

  return ws;
};
