"""Cloud polling must not hold Home Assistant bootstrap open."""

import asyncio
import types
import unittest
from unittest.mock import AsyncMock, Mock, patch

from test_guard import guard


class StartupTests(unittest.IsolatedAsyncioTestCase):
    async def test_setup_returns_while_cloud_poll_is_pending(self):
        started, release = asyncio.Event(), asyncio.Event()
        tasks = []

        async def slow_tick():
            started.set()
            await release.wait()

        manager = Mock()
        manager.load = AsyncMock()
        manager.refresh_request_counters = AsyncMock()
        manager.evaluate_metrics = AsyncMock()
        manager.tick = slow_tick
        hass = types.SimpleNamespace(
            data={},
            bus=types.SimpleNamespace(async_listen_once=Mock()),
            config_entries=types.SimpleNamespace(
                async_forward_entry_setups=AsyncMock()
            ),
        )

        def background(hass, coro, name):
            task = asyncio.create_task(coro, name=name)
            tasks.append(task)
            return task

        entry = types.SimpleNamespace(
            async_on_unload=Mock(),
            async_create_background_task=Mock(side_effect=background),
        )
        try:
            with (
                patch.object(guard, "Guard", return_value=manager),
                patch.object(guard, "subscribe", return_value=lambda: None),
            ):
                self.assertTrue(
                    await asyncio.wait_for(guard.async_setup_entry(hass, entry), 1)
                )
            await asyncio.wait_for(started.wait(), 1)
            self.assertFalse(tasks[0].done())
            manager.evaluate_metrics.assert_awaited_once()
            entry.async_create_background_task.assert_called_once()
            # HA owns this background task and cancels it when the entry unloads.
            tasks[0].cancel()
            with self.assertRaises(asyncio.CancelledError):
                await tasks[0]
        finally:
            release.set()
            await asyncio.gather(*tasks, return_exceptions=True)
