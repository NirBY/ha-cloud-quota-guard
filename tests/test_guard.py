"""Exercise real orchestration against an in-memory HA service boundary."""

import asyncio
import importlib.util
import json
import sys
import types
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch


def module(name):
    m = types.ModuleType(name)
    sys.modules[name] = m
    return m


for name in (
    "homeassistant",
    "homeassistant.components",
    "homeassistant.helpers",
    "homeassistant.util",
):
    module(name)
ws = module("homeassistant.components.websocket_api")
ws.websocket_command = lambda _: lambda f: f
ws.require_admin = ws.async_response = lambda f: f
module("homeassistant.components.persistent_notification").async_create = (
    lambda *a, **kw: None
)
sys.modules["homeassistant.components.persistent_notification"].async_dismiss = (
    lambda *a, **kw: None
)
module("homeassistant.config_entries").ConfigEntryDisabler = types.SimpleNamespace(
    USER="user"
)
cv = module("homeassistant.helpers.config_validation")
cv.string = str
cv.entity_id = str
cv.boolean = bool
module("homeassistant.helpers.event").async_track_time_interval = lambda *a: None
module("homeassistant.helpers.service").async_register_admin_service = (
    lambda *a, **kw: None
)


class Store:
    def __init__(self, *a):
        self.async_save = AsyncMock()
        self.async_load = AsyncMock(return_value=None)


module("homeassistant.helpers.storage").Store = Store
module("homeassistant.helpers.aiohttp_client").async_get_clientsession = lambda _: None
module("homeassistant.loader").async_get_integration = AsyncMock()
dt = module("homeassistant.util.dt")
dt.utcnow = lambda: datetime.now(UTC)
dt.parse_datetime = datetime.fromisoformat
path = Path(__file__).resolve().parents[1] / "custom_components/quota_guard"
spec = importlib.util.spec_from_file_location(
    "quota_guard", path / "__init__.py", submodule_search_locations=[str(path)]
)
guard = importlib.util.module_from_spec(spec)
sys.modules["quota_guard"] = guard
spec.loader.exec_module(guard)


class RuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_disconnect_source_preserves_history_and_rejects_managed_sources(
        self,
    ):
        metric = self.g.data["metrics"]["test"]
        metric["points"] = [{"used": 7}]
        metric["config"]["automatic_counter"] = True
        with self.assertRaises(guard.vol.Invalid):
            await self.g.remove_source("test")
        metric["config"].pop("automatic_counter")
        metric["config"]["provider_id"] = "own"
        with self.assertRaises(guard.vol.Invalid):
            await self.g.remove_source("test")
        metric["config"].pop("provider_id")
        await self.g.remove_source("test")
        self.assertNotIn("test", self.g.data["metrics"])
        retired = self.g.data["retired_metrics"]["test"]
        self.assertEqual(retired["points"], [{"used": 7}])
        self.assertTrue(retired["acknowledged"])
        self.assertFalse(retired["config"]["enforce"])
        self.entries.async_set_disabled_by.assert_not_awaited()

    async def test_slow_provider_does_not_block_other_results_or_local_refresh(self):
        started, release = asyncio.Event(), asyncio.Event()

        async def slow_oracle():
            started.set()
            await release.wait()

        self.g.oracle_samples = slow_oracle
        self.g.ai_samples = AsyncMock()
        original_evaluate = self.g.evaluate_metrics
        self.g.evaluate_metrics = AsyncMock(wraps=original_evaluate)
        task = asyncio.create_task(self.g.tick())
        try:
            await asyncio.wait_for(started.wait(), 1)
            self.g.github_samples.assert_awaited_once()
            self.g.google_samples.assert_awaited_once()
            self.g.ai_samples.assert_awaited_once()
            self.assertEqual(self.g.data["metrics"]["test"]["status"], "ok")
            before = self.g.evaluate_metrics.await_count
            await asyncio.wait_for(self.g.tick(), 1)
            self.assertGreater(self.g.evaluate_metrics.await_count, before)
            self.g.github_samples.assert_awaited_once()  # no overlapping cloud poll
        finally:
            release.set()
            await task

    async def test_unexpected_provider_error_is_isolated_and_cancellation_propagates(
        self,
    ):
        self.g.entry = types.SimpleNamespace(
            data={"providers": {"own": {"type": "oracle"}}}
        )
        metric = self.g.data["metrics"]["test"]
        metric["config"]["provider_id"] = "own"
        self.g.oracle_samples = AsyncMock(side_effect=ValueError("secret response"))
        self.g.ai_samples = AsyncMock()
        with self.assertLogs("quota_guard", level="WARNING") as logs:
            await self.g.tick()
        self.assertNotIn("secret response", str(logs.output))
        self.assertNotIn("sample", metric)
        self.assertEqual(metric["provider_error_code"], "provider_unavailable")
        self.g.ai_samples.assert_awaited_once()
        self.g.oracle_samples.side_effect = asyncio.CancelledError()
        with self.assertRaises(asyncio.CancelledError):
            await self.g.tick()

    async def test_successful_empty_report_is_not_zero_quota_or_cutoff(self):
        self.g.data["notify_data_unavailable"] = True
        pn = sys.modules["homeassistant.components.persistent_notification"]
        create, dismiss = pn.async_create, pn.async_dismiss
        pn.async_create = Mock()
        pn.async_dismiss = Mock()
        try:
            metric = self.g.data["metrics"]["test"]
            metric.pop("sample")
            metric["status"] = "ok"
            metric["reporting"] = {
                "state": "no_activity_reported",
                "reported_used": 0,
                "checked_at": dt.utcnow().isoformat(),
                "period": "today",
            }
            await self.g.tick()
            self.assertEqual(metric["status"], "no_activity_reported")
            self.assertIsNone(metric["percent"])
            self.assertNotIn("used", metric)
            self.assertNotIn("sample", metric)
            self.assertEqual(metric.get("points", []), [])
            self.entries.async_set_disabled_by.assert_not_awaited()
            pn.async_create.assert_not_called()
            pn.async_dismiss.assert_called_with(
                self.g.hass, "quota_guard_test_data_unavailable"
            )
            metric["reporting"]["checked_at"] = "2020-01-01T00:00:00+00:00"
            await self.g.tick()
            self.assertEqual(metric["status"], "unknown")
            pn.async_create.assert_called()
        finally:
            pn.async_create, pn.async_dismiss = create, dismiss

    async def asyncSetUp(self):
        self.entry = types.SimpleNamespace(
            domain="test_provider",
            state=types.SimpleNamespace(value="loaded"),
            disabled_by=None,
        )

        async def disable(eid, by):
            self.entry.disabled_by = by
            self.entry.state.value = "not_loaded"
            return True

        self.entries = types.SimpleNamespace(
            async_get_entry=lambda _: self.entry,
            async_entries=lambda: [],
            async_set_disabled_by=AsyncMock(side_effect=disable),
        )
        hass = types.SimpleNamespace(
            config_entries=self.entries,
            bus=types.SimpleNamespace(async_fire=lambda *a: None),
            services=types.SimpleNamespace(has_service=lambda *a: False),
        )
        self.g = guard.Guard(hass)
        self.g.inventory_refresh = AsyncMock()
        self.g.github_samples = AsyncMock()
        self.g.google_samples = AsyncMock()
        self.g.data["metrics"]["test"] = {
            "cutoff_authorized": True,
            "config": {
                "id": "test",
                "name": "Test",
                "entry_ids": ["entry"],
                "max_age": 300,
                "enforce": True,
            },
            "sample": {
                "used": 89,
                "limit": 100,
                "period": "p1",
                "timestamp": dt.utcnow().isoformat(),
            },
        }

    async def test_usage_without_limit_is_recorded_without_alert_or_cutoff(self):
        m = self.g.data["metrics"]["test"]
        m["sample"].pop("limit")
        await self.g.tick()
        self.assertEqual(m["status"], "usage_only")
        self.assertEqual(m["used"], 89)
        self.assertIsNone(m["percent"])
        self.assertNotIn("remaining", m)
        self.assertEqual(m["points"][0]["used"], 89)
        self.assertEqual(self.g.data["events"], [])
        self.entries.async_set_disabled_by.assert_not_awaited()
        call = types.SimpleNamespace(
            data={
                "id": "test",
                "used": 91,
                "period": "p1",
                "timestamp": dt.utcnow().isoformat(),
            }
        )
        await self.g.report(call)
        self.assertEqual(m["used"], 91)
        self.assertIsNone(m["percent"])

    async def test_one_final_notice_survives_polls_and_restart(self):
        from quota_guard.provider_signals import IMOU_QUOTA_KEY, signals_for

        self.entry.domain, self.entry.entry_id, self.entry.title = (
            "imou_life",
            "entry",
            "IMOU",
        )
        now = datetime(2026, 11, 4, tzinfo=UTC)
        self.entry.state.value = "not_loaded"
        issue = types.SimpleNamespace(
            active=True,
            translation_key=IMOU_QUOTA_KEY,
            created=now,
            learn_more_url=None,
        )
        issues = {("imou_life", IMOU_QUOTA_KEY + "_entry"): issue}

        def collect(hass, previous):
            return signals_for(issues, [self.entry], previous)

        self.g.data["metrics"]["test"].pop("sample")
        self.g.inventory = [{"entry_id": "entry"}]
        pn = sys.modules["homeassistant.components.persistent_notification"]
        self.g.hass.bus.async_fire = Mock()
        with (
            patch.object(guard, "collect_signals", collect),
            patch.object(pn, "async_create") as create,
        ):
            issue.active = False
            await self.g.provider_signals_refresh()
            self.assertFalse(self.g.inventory[0]["provider_signal"]["confirmed"])
            create.assert_not_called()
            issue.active = True
            await self.g.tick()
            self.assertIn("2026-12-01", create.call_args.args[1])
            self.assertIn("paused", create.call_args.args[1])
            self.assertTrue(self.g.inventory[0]["provider_signal"]["confirmed"])
            self.g.data = json.loads(json.dumps(self.g.data))
            issue.active = (
                False  # HA restores non-persistent repairs inactive at startup.
            )
            await self.g.tick()
            self.assertFalse(self.g.inventory[0]["provider_signal"]["confirmed"])
            issue.active = True
            await self.g.tick()
            await self.g.tick()
            self.assertEqual(create.call_count, 1)
            self.assertEqual(self.g.hass.bus.async_fire.call_count, 1)
            self.assertFalse(self.g.provider_alerts_paused({"entry_ids": ["other"]}))
            issues.clear()
            self.entry.state.value = "loaded"
            await self.g.provider_signals_refresh()
            self.assertNotIn("provider_signal", self.g.inventory[0])
            self.assertFalse(self.g.provider_alerts_paused({"entry_ids": ["entry"]}))
            issues[("imou_life", IMOU_QUOTA_KEY + "_entry")] = issue
            await self.g.provider_signals_refresh()
            create.assert_called_once()
            issue.created = datetime(2026, 12, 3, tzinfo=UTC)
            await self.g.provider_signals_refresh()
            self.assertEqual(create.call_count, 2)
            self.assertIn("2027-01-01", create.call_args.args[1])

    async def test_standalone_sensor_monitoring_does_not_require_cutoff_target(self):
        config = guard.SCHEMA(
            {
                "id": "external",
                "name": "External service",
                "entry_ids": [],
                "kind": "free_allowance",
                "source": "sensor.usage",
                "unit": "requests",
                "usage_entity": "sensor.usage",
                "limit": 100,
                "enforce": False,
            }
        )
        self.g.hass.states = {
            "sensor.usage": types.SimpleNamespace(
                state="96",
                attributes={"period": "2026-11", "sampled_at": dt.utcnow().isoformat()},
            )
        }
        await self.g.configure(types.SimpleNamespace(data=config))
        self.assertEqual(self.g.data["metrics"]["external"]["percent"], 96)
        self.entries.async_set_disabled_by.assert_not_awaited()
        config["enforce"] = True
        with self.assertRaises(guard.vol.Invalid):
            await self.g.configure(types.SimpleNamespace(data=config))

    async def test_reconfigured_sensor_cannot_enforce_old_sample(self):
        self.g.hass.states = {}
        config = guard.SCHEMA(
            {
                "id": "test",
                "name": "New source",
                "entry_ids": ["entry"],
                "kind": "free_allowance",
                "source": "New provider",
                "unit": "requests",
                "usage_entity": "sensor.missing",
                "limit": 100,
            }
        )
        self.g.data["metrics"]["test"]["sample"]["used"] = 99
        await self.g.configure(types.SimpleNamespace(data=config))
        self.assertIsNone(self.g.data["metrics"]["test"]["percent"])
        self.entries.async_set_disabled_by.assert_not_awaited()

    async def test_configuration_and_sensor_evaluation_do_not_wait_for_cloud_poll(self):
        started, release = asyncio.Event(), asyncio.Event()

        async def slow_provider():
            started.set()
            await release.wait()

        self.g.google_samples = AsyncMock(side_effect=slow_provider)
        self.g.hass.states = {
            "sensor.usage": types.SimpleNamespace(
                state="12",
                attributes={"period": "current", "sampled_at": dt.utcnow().isoformat()},
            )
        }
        task = asyncio.create_task(self.g.tick())
        try:
            await asyncio.wait_for(started.wait(), 1)
            config = guard.SCHEMA(
                {
                    "id": "external",
                    "name": "External",
                    "entry_ids": [],
                    "kind": "free_allowance",
                    "source": "sensor.usage",
                    "unit": "requests",
                    "usage_entity": "sensor.usage",
                    "limit": 100,
                    "enforce": False,
                }
            )
            await asyncio.wait_for(
                self.g.configure(types.SimpleNamespace(data=config)), 1
            )
            self.assertEqual(self.g.data["metrics"]["external"]["percent"], 12)
            await asyncio.wait_for(self.g.tick(), 1)
            self.g.google_samples.assert_awaited_once()
        finally:
            release.set()
            await task

    async def test_warn_disable_latch_restart(self):
        await self.g.tick()
        self.entries.async_set_disabled_by.assert_not_awaited()
        m = self.g.data["metrics"]["test"]
        m["sample"]["used"] = 96
        await self.g.tick()
        self.assertEqual(
            [e["threshold"] for e in self.g.data["events"] if e["kind"] == "threshold"],
            [90, 95],
        )
        self.entries.async_set_disabled_by.assert_awaited_once_with("entry", "user")
        count = len(self.g.data["events"])
        await self.g.tick()
        self.assertEqual(count, len(self.g.data["events"]))
        m["sample"].update(used=1, period="p2")
        await self.g.tick()
        self.assertEqual(self.entry.disabled_by, "user")

    async def test_failed_unload_not_success(self):
        self.entries.async_set_disabled_by = AsyncMock(return_value=False)
        self.g.data["metrics"]["test"]["sample"]["used"] = 95
        await self.g.tick()
        self.assertEqual(
            self.g.data["metrics"]["test"]["cutoff_result"]["entry"], "restart_required"
        )

    async def test_unknown_does_not_disable(self):
        self.g.data["metrics"]["test"]["sample"]["timestamp"] = None
        await self.g.tick()
        self.entries.async_set_disabled_by.assert_not_awaited()
        self.assertIsNone(self.g.data["metrics"]["test"]["percent"])

    async def test_missing_alert_identifies_service_and_recovery_dismisses(self):
        self.g.data["notify_data_unavailable"] = True
        pn = sys.modules["homeassistant.components.persistent_notification"]
        create, dismiss = pn.async_create, pn.async_dismiss
        pn.async_create = Mock()
        pn.async_dismiss = Mock()
        try:
            await self.g.tick()
            m = self.g.data["metrics"]["test"]
            m["sample"]["timestamp"] = None
            await self.g.tick()
            self.assertIn("Test:", pn.async_create.call_args.args[1])
            self.assertEqual(pn.async_create.call_count, 1)
            self.assertNotIn("remaining", m)
            count = len(self.g.data["events"])
            await self.g.tick()
            self.assertEqual(count, len(self.g.data["events"]))
            self.assertEqual(pn.async_create.call_count, 1)
            # Profile/system language changes must not recreate an active alert.
            self.g.hass.config = types.SimpleNamespace(language="he")
            await self.g.tick()
            self.assertEqual(pn.async_create.call_count, 1)
            # Older versions only stored the message; migrate without alerting.
            m.pop("data_alert_key")
            await self.g.tick()
            self.assertEqual(pn.async_create.call_count, 1)
            # The latch lives in persisted metric data, not transient manager state.
            self.g.data = json.loads(json.dumps(self.g.data))
            await self.g.tick()
            self.assertEqual(pn.async_create.call_count, 1)
            m = self.g.data["metrics"]["test"]
            m["sample"]["timestamp"] = dt.utcnow().isoformat()
            await self.g.tick()
            pn.async_dismiss.assert_called_with(
                self.g.hass, "quota_guard_test_data_unavailable"
            )
            self.assertNotIn("data_alert_message", m)
            m["sample"]["timestamp"] = None
            await self.g.tick()
            self.assertEqual(pn.async_create.call_count, 2)
        finally:
            pn.async_create, pn.async_dismiss = create, dismiss


if __name__ == "__main__":
    unittest.main()
