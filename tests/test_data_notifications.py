"""Missing-data delivery is optional; actual quota alerts remain active."""

import json
import sys
import unittest
from unittest.mock import AsyncMock, Mock, patch

import test_guard
import test_options_flow

guard = test_guard.guard


class DataNotificationTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = test_guard.RuntimeTests.asyncSetUp

    async def test_default_quiet_survives_recovery_failure_and_reload(self):
        metric = self.g.data["metrics"]["test"]
        metric["config"]["enforce"] = False
        pn = sys.modules["homeassistant.components.persistent_notification"]
        with patch.object(pn, "async_create") as create:
            for _ in range(2):
                metric["sample"]["timestamp"] = None
                await self.g.tick()
                self.assertEqual(metric["status"], "unknown")
                self.assertIsNone(metric["percent"])
                metric["sample"]["timestamp"] = guard.dt_util.utcnow().isoformat()
                await self.g.tick()
                self.assertEqual(metric["status"], "ok")
            self.g.data = json.loads(json.dumps(self.g.data))
            self.g.data["metrics"]["test"]["sample"]["timestamp"] = None
            await self.g.tick()
            create.assert_not_called()
            self.assertEqual(self.g.data["events"], [])
        self.entries.async_set_disabled_by.assert_not_awaited()

    async def test_turning_off_dismisses_only_data_alerts_and_keeps_thresholds(self):
        metric = self.g.data["metrics"]["test"]
        metric["config"]["enforce"] = False
        pn = sys.modules["homeassistant.components.persistent_notification"]
        with (
            patch.object(pn, "async_create") as create,
            patch.object(pn, "async_dismiss") as dismiss,
        ):
            await self.g.set_data_notifications(True)
            metric["sample"]["timestamp"] = None
            await self.g.tick()
            create.assert_called_once()
            await self.g.set_data_notifications(False)
            self.assertFalse(
                self.g.store.async_save.call_args.args[0]["notify_data_unavailable"]
            )
            dismiss.assert_called_with(self.g.hass, "quota_guard_test_data_unavailable")
            self.assertNotIn("data_alert_key", metric)
            create.reset_mock()
            self.g.data = json.loads(json.dumps(self.g.data))
            await self.g.tick()
            create.assert_not_called()
            metric = self.g.data["metrics"]["test"]
            metric["sample"].update(
                timestamp=guard.dt_util.utcnow().isoformat(), used=96
            )
            await self.g.tick()
            self.assertEqual(create.call_count, 2)
            self.assertEqual(
                [
                    e["threshold"]
                    for e in self.g.data["events"]
                    if e["kind"] == "threshold"
                ],
                [90, 95],
            )
        self.entries.async_set_disabled_by.assert_not_awaited()

    async def test_quiet_missing_data_event_does_not_reach_forwarding_automations(self):
        self.g.hass.bus.async_fire = Mock()
        pn = sys.modules["homeassistant.components.persistent_notification"]
        with patch.object(pn, "async_create") as create:
            await self.g.event("test", "data_unavailable", None, "Unavailable")
            self.g.hass.bus.async_fire.assert_not_called()
            create.assert_not_called()
            await self.g.event("test", "threshold", 95, "Critical")
            self.g.hass.bus.async_fire.assert_called_once()
            create.assert_called_once()


class DataNotificationFlowTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = test_options_flow.OptionsTests.asyncSetUp

    async def test_flow_defaults_off_and_saves_explicit_choice(self):
        menu = await self.flow.async_step_notifications()
        self.assertIn("data_notifications", menu["menu_options"])
        form = await self.flow.async_step_data_notifications()
        self.assertEqual(form["data_schema"]({}), {"enabled": False})
        self.manager.set_data_notifications = AsyncMock()
        result = await self.flow.async_step_data_notifications({"enabled": False})
        self.assertEqual(result["type"], "create_entry")
        self.manager.set_data_notifications.assert_awaited_once_with(False)
        self.manager.data["notify_data_unavailable"] = True
        form = await self.flow.async_step_data_notifications()
        self.assertEqual(form["data_schema"]({}), {"enabled": True})
