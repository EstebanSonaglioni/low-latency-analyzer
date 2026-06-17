import pytest
import asyncio
import json
from unittest.mock import AsyncMock, MagicMock
from app.websocket import WebSocketManager
from app.models import AnalysisResult, LatencyMetrics, JobStatus


class TestWebSocketManager:
    def test_register_new_job(self):
        """Test registering a websocket for a new job."""
        manager = WebSocketManager()
        ws = MagicMock()
        asyncio.get_event_loop().run_until_complete(manager.register("job-1", ws))
        assert "job-1" in manager._connections
        assert len(manager._connections["job-1"]) == 1

    def test_register_multiple_websockets(self):
        """Test registering multiple websockets for the same job."""
        manager = WebSocketManager()
        ws1 = MagicMock()
        ws2 = MagicMock()
        asyncio.get_event_loop().run_until_complete(manager.register("job-1", ws1))
        asyncio.get_event_loop().run_until_complete(manager.register("job-1", ws2))
        assert len(manager._connections["job-1"]) == 2

    def test_unregister_websocket(self):
        """Test unregistering a websocket."""
        manager = WebSocketManager()
        ws = MagicMock()
        asyncio.get_event_loop().run_until_complete(manager.register("job-1", ws))
        asyncio.get_event_loop().run_until_complete(manager.unregister("job-1", ws))
        assert "job-1" not in manager._connections

    def test_unregister_one_of_many(self):
        """Test unregistering one websocket when multiple exist."""
        manager = WebSocketManager()
        ws1 = MagicMock()
        ws2 = MagicMock()
        asyncio.get_event_loop().run_until_complete(manager.register("job-1", ws1))
        asyncio.get_event_loop().run_until_complete(manager.register("job-1", ws2))
        asyncio.get_event_loop().run_until_complete(manager.unregister("job-1", ws1))
        assert len(manager._connections["job-1"]) == 1
        assert ws2 in manager._connections["job-1"]

    def test_unregister_nonexistent_job(self):
        """Test unregistering from a job that doesn't exist."""
        manager = WebSocketManager()
        ws = MagicMock()
        # Should not raise
        asyncio.get_event_loop().run_until_complete(manager.unregister("job-1", ws))

    def test_unregister_websocket_not_in_list(self):
        """Test unregistering a websocket that was never registered."""
        manager = WebSocketManager()
        ws1 = MagicMock()
        ws2 = MagicMock()
        asyncio.get_event_loop().run_until_complete(manager.register("job-1", ws1))
        # Should not raise
        asyncio.get_event_loop().run_until_complete(manager.unregister("job-1", ws2))
        assert len(manager._connections["job-1"]) == 1

    @pytest.mark.asyncio
    async def test_notify_single_websocket(self):
        """Test notifying a single websocket."""
        manager = WebSocketManager()
        ws = AsyncMock()
        await manager.register("job-1", ws)
        result = AnalysisResult(
            job_id="job-1",
            md_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            order_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            incidents=[],
            status=JobStatus.COMPLETED,
        )
        await manager.notify("job-1", result)
        ws.send_text.assert_called_once()
        # Check that the message is valid JSON
        call_args = ws.send_text.call_args[0][0]
        data = json.loads(call_args)
        assert data["job_id"] == "job-1"

    @pytest.mark.asyncio
    async def test_notify_multiple_websockets(self):
        """Test notifying multiple websockets."""
        manager = WebSocketManager()
        ws1 = AsyncMock()
        ws2 = AsyncMock()
        await manager.register("job-1", ws1)
        await manager.register("job-1", ws2)
        result = AnalysisResult(
            job_id="job-1",
            md_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            order_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            incidents=[],
            status=JobStatus.COMPLETED,
        )
        await manager.notify("job-1", result)
        ws1.send_text.assert_called_once()
        ws2.send_text.assert_called_once()

    @pytest.mark.asyncio
    async def test_notify_no_connections(self):
        """Test notifying when no connections exist."""
        manager = WebSocketManager()
        result = AnalysisResult(
            job_id="job-1",
            md_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            order_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            incidents=[],
            status=JobStatus.COMPLETED,
        )
        # Should not raise
        await manager.notify("job-1", result)

    @pytest.mark.asyncio
    async def test_notify_disconnected_websocket(self):
        """Test that disconnected websockets are cleaned up."""
        manager = WebSocketManager()
        ws1 = AsyncMock()
        ws2 = AsyncMock()
        ws1.send_text.side_effect = Exception("Connection closed")
        await manager.register("job-1", ws1)
        await manager.register("job-1", ws2)
        result = AnalysisResult(
            job_id="job-1",
            md_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            order_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            incidents=[],
            status=JobStatus.COMPLETED,
        )
        await manager.notify("job-1", result)
        # ws1 should be removed, ws2 should still be there
        assert ws1 not in manager._connections.get("job-1", [])
        assert ws2 in manager._connections.get("job-1", [])

    @pytest.mark.asyncio
    async def test_notify_all_disconnected(self):
        """Test that job entry is removed when all websockets disconnect."""
        manager = WebSocketManager()
        ws1 = AsyncMock()
        ws2 = AsyncMock()
        ws1.send_text.side_effect = Exception("Connection closed")
        ws2.send_text.side_effect = Exception("Connection closed")
        await manager.register("job-1", ws1)
        await manager.register("job-1", ws2)
        result = AnalysisResult(
            job_id="job-1",
            md_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            order_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            incidents=[],
            status=JobStatus.COMPLETED,
        )
        await manager.notify("job-1", result)
        assert "job-1" not in manager._connections

    @pytest.mark.asyncio
    async def test_notify_different_job(self):
        """Test that notifications only go to the correct job."""
        manager = WebSocketManager()
        ws1 = AsyncMock()
        ws2 = AsyncMock()
        await manager.register("job-1", ws1)
        await manager.register("job-2", ws2)
        result = AnalysisResult(
            job_id="job-1",
            md_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            order_latency_metrics=LatencyMetrics(p50=1, p95=2, p99=3, max=4, jitter=5),
            incidents=[],
            status=JobStatus.COMPLETED,
        )
        await manager.notify("job-1", result)
        ws1.send_text.assert_called_once()
        ws2.send_text.assert_not_called()
