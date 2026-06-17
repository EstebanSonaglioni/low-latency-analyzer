import json
from typing import Dict, List
from fastapi import WebSocket
from app.models import AnalysisResult
from app.logger import setup_logger

logger = setup_logger(__name__)


class WebSocketManager:
    def __init__(self):
        self._connections: Dict[str, List[WebSocket]] = {}

    async def register(self, job_id: str, websocket: WebSocket) -> None:
        if job_id not in self._connections:
            self._connections[job_id] = []
        self._connections[job_id].append(websocket)
        logger.info(f"[job_id={job_id}] WebSocket registered. Total connections: {len(self._connections[job_id])}")

    async def unregister(self, job_id: str, websocket: WebSocket) -> None:
        if job_id in self._connections:
            try:
                self._connections[job_id].remove(websocket)
                logger.info(f"[job_id={job_id}] WebSocket unregistered")
            except ValueError:
                pass
            if not self._connections[job_id]:
                del self._connections[job_id]

    async def notify(self, job_id: str, result: AnalysisResult) -> None:
        if job_id not in self._connections:
            logger.debug(f"[job_id={job_id}] No WebSocket connections to notify")
            return

        message = json.dumps(result.dict())
        logger.info(f"[job_id={job_id}] Notifying {len(self._connections[job_id])} WebSocket client(s)")
        disconnected = []
        for ws in self._connections[job_id]:
            try:
                await ws.send_text(message)
            except Exception as e:
                logger.warning(f"[job_id={job_id}] Failed to send to WebSocket: {e}")
                disconnected.append(ws)

        for ws in disconnected:
            self._connections[job_id].remove(ws)
        if not self._connections[job_id]:
            del self._connections[job_id]
