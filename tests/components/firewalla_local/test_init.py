"""Tests for Firewalla Local setup."""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import ATTR_DOMAIN, ATTR_SERVICE, EVENT_SERVICE_REGISTERED
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ServiceValidationError
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.firewalla_local.api.exceptions import (
    FirewallaApiError,
    FirewallaAuthError,
    FirewallaConnectionError,
    FirewallaLocalRuntimeNotReadyError,
)
from custom_components.firewalla_local.binary_sensor import (
    FirewallaAlarmActiveBinarySensor,
    FirewallaSystemStatusBinarySensor,
)
from custom_components.firewalla_local.const import (
    ATTR_INTEGRATION,
    ATTR_PURPOSE,
    ATTR_SYSTEM_BOOTED_AT,
    CONF_AID,
    CONF_DEVICE_TRACKER_AWAY_WINDOW,
    CONF_DEVICE_TRACKERS,
    CONF_EID,
    CONF_ENABLE_NETWORK_ENTITIES,
    CONF_GID,
    CONF_HOST,
    CONF_LICENSE,
    CONF_LOCAL_IP,
    CONF_SELECTED_RULE_IDS,
    CONF_SELECTED_RULE_TEMPLATES,
    CONF_SYMMETRIC_KEY,
    CONF_UPDATE_INTERVAL,
    CONF_WATCHED_DEVICE_ONLINE_WINDOW,
    CONF_WATCHED_DEVICES,
    DEFAULT_DEVICE_TRACKER_AWAY_WINDOW_MINUTES,
    DEFAULT_WATCHED_DEVICE_ONLINE_WINDOW_MINUTES,
    DOMAIN,
    SERVICE_ARCHIVE_ALARMS,
    SERVICE_CREATE_RULE,
    SERVICE_DELETE_ALARMS,
    SERVICE_DELETE_HOST,
    SERVICE_DELETE_RULE,
    SERVICE_FIELD_CONFIG_ENTRY_ID,
    SERVICE_FIELD_CONFIG_ENTRY_NAME,
    SERVICE_GET_ALARMS,
    SERVICE_GET_FLOW_REPORT,
    SERVICE_GET_HOSTS,
    SERVICE_GET_INTERNET_QUALITY,
    SERVICE_GET_LIVE_THROUGHPUT,
    SERVICE_GET_NETWORK_CONFIG,
    SERVICE_GET_NETWORK_USAGE,
    SERVICE_GET_RULES,
    SERVICE_GET_RUNTIME_INVENTORY,
    SERVICE_GET_SPEED_TESTS,
    SERVICE_GET_SYSTEM_OVERVIEW,
    SERVICE_GET_TIME_USAGE,
    SERVICE_GET_WAN_EVENTS,
    SERVICE_GET_WAN_USAGE,
    SERVICE_GET_WIRELESS_STATUS,
    SERVICE_MUTE_ALARM,
    SERVICE_PAUSE_RULE,
    SERVICE_RESUME_RULE,
    SERVICE_RUN_INTERNET_SPEED_TEST,
    SERVICE_SET_HOST_DEVICE_TYPE,
    SERVICE_SET_HOST_DHCP_RESERVATION,
    SERVICE_SET_HOST_DNS_HOSTNAME,
    SERVICE_SET_HOST_EMERGENCY_ACCESS,
    SERVICE_SET_HOST_MEMBERSHIP,
    SERVICE_SET_HOST_MONITORING,
    SERVICE_SET_HOST_NAME,
    SERVICE_SET_HOST_NOTIFY_WHEN_NEXT_OFFLINE,
    SERVICE_SET_HOST_NOTIFY_WHEN_NEXT_ONLINE,
    SERVICE_SET_SSID_PAUSED,
    SERVICE_SYNC_RUNTIME,
    SERVICE_UNMUTE_ALARM,
    SERVICE_WAKE_HOST,
    TRANS_KEY_PURPOSE_RUNTIME_SYNC_BUTTON,
)
from custom_components.firewalla_local.helpers.device_registry import (
    async_get_entry_device,
    async_get_entry_device_by_connection,
    async_remove_entry_device,
    device_belongs_to_entry,
    find_other_device_with_connection,
)
from custom_components.firewalla_local.models import (
    FirewallaAlarm,
    FirewallaApplianceIdentityInput,
    FirewallaApplianceRuntimeInput,
    FirewallaHostRuntime,
    FirewallaPolicyRule,
    FirewallaRuntimeSnapshot,
    FirewallaUserAppUsage,
    FirewallaUserRuntime,
)
from custom_components.firewalla_local.sensor import FirewallaAlarmCountSensor


def _mock_snapshot() -> FirewallaRuntimeSnapshot:
    """Return a representative runtime snapshot for setup and refresh tests."""
    return FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.168.200.1",
            group_name="Firewalla",
            device_name=None,
            model="gold",
            serial_number="serial-123",
            software_version="1.0.0",
        ),
        appliance_runtime=FirewallaApplianceRuntimeInput(),
        policy_rules=(
            FirewallaPolicyRule(
                rule_id="739",
                action="block",
                target="00:08:9B:FB:01:D9",
                target_type="mac",
                direction="bidirection",
                enabled=False,
                purpose="dap",
                scope=(),
                target_name="Living room speaker",
            ),
        ),
        exception_rule_count=12,
        hosts=(
            FirewallaHostRuntime(
                mac="wg_peer:test-peer",
                host_name="WireGuard Kaden",
                ip_address="10.42.0.2",
                group_name=None,
                network_name="VLAN10 CORE",
                connection_type="phone",
                last_active=1774287000.5,
                download_bytes=99,
                upload_bytes=100,
                stale=False,
                user_ids=("21",),
            ),
        ),
        users=(
            FirewallaUserRuntime(
                user_id="21",
                name="KADEN",
                affiliated_group_id="10",
                affiliated_group_name="KADEN",
                total_minutes_today=410,
                unique_minutes_today=381,
                app_usage_today=(
                    FirewallaUserAppUsage(
                        app_id="youtube",
                        category="av",
                        total_minutes=47,
                        unique_minutes=44,
                    ),
                ),
            ),
        ),
    )


def _mock_runtime_payload() -> dict[str, object]:
    """Return a representative raw init payload for setup and refresh tests."""
    return {"policyRules": []}


def _box_host() -> FirewallaHostRuntime:
    """Return the Firewalla box's own host record, always present in snapshots."""
    return FirewallaHostRuntime(
        mac="AA:BB:CC:DD:EE:00",
        host_name="Firewalla",
        ip_address="192.168.200.1",
        group_name=None,
        network_name=None,
        connection_type=None,
        last_active=None,
        download_bytes=None,
        upload_bytes=None,
        stale=False,
    )


async def test_setup_entry(hass: HomeAssistant) -> None:
    """Test setting up a provisioned Firewalla entry."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    runtime_data = entry.runtime_data
    assert runtime_data.client.host == "192.168.200.1"
    assert runtime_data.client.gid == "gid-123"
    assert runtime_data.coordinator.data is not None
    assert runtime_data.integration_manager.system_info.host == "192.168.200.1"
    assert len(runtime_data.coordinator.data.policy_rules) == 1
    assert runtime_data.coordinator.data.exception_rule_count == 12
    assert runtime_data.host_manager.get_host("wg_peer:test-peer") is not None
    watched_user = runtime_data.user_manager.get_user("21")
    assert watched_user is not None
    assert watched_user.total_minutes_today == 410
    assert watched_user.associated_host_names == ("WireGuard Kaden",)


async def test_alarm_entities_use_authoritative_count_and_bounded_attributes(
    hass: HomeAssistant,
) -> None:
    """Alarm entities use the box count and only the planned summary attributes."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)
    alarm = FirewallaAlarm(
        alarm_id="alarm-1",
        alarm_type="ALARM_VIDEO",
        device_name="phone",
        message="phone is watching video",
        state="active",
        is_archived=False,
        fired_at=1789047961.2,
        remote_category="av",
        remote_host="example.com",
        remote_ip="203.0.113.1",
        remote_app="video-app",
        remote_region="US",
        remote_latitude="40.1",
        remote_longitude="-73.9",
        interface_name="Home",
        protocol="tcp",
        severity="high",
    )
    snapshot = replace(
        _mock_snapshot(),
        alarms=(alarm,),
        active_alarm_count=12,
        archived_alarm_count=4,
        pending_alarm_count=2,
    )

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    binary_sensor = FirewallaAlarmActiveBinarySensor(entry)
    count_sensor = FirewallaAlarmCountSensor(entry)
    attributes = binary_sensor.extra_state_attributes
    assert binary_sensor.is_on
    assert count_sensor.native_value == 12
    assert attributes["active_count"] == 12
    assert attributes["archived_count"] == 4
    assert attributes["pending_count"] == 2
    assert attributes["active_by_category"] == {"av": 1}
    assert not attributes["active_by_category_complete"]
    assert attributes["alarm_id"] == "alarm-1"
    assert "remote_ip" not in attributes
    assert "severity" not in attributes


async def test_setup_entry_reuses_cached_pairing_payload(hass: HomeAssistant) -> None:
    """Test setup consumes the cached pairing payload before polling again."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)
    hass.data[DOMAIN] = {
        "pending_pairing_init_payloads": {"license-123": _mock_runtime_payload()}
    }

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(),
        ) as mock_get_runtime_init_payload,
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert mock_get_runtime_init_payload.await_count == 0
    assert hass.data[DOMAIN] == {}


async def test_setup_entry_creates_runtime_sync_button(hass: HomeAssistant) -> None:
    """Test setup adds a runtime sync button on the main Firewalla device."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    entity_registry = er.async_get(hass)
    button_entity_id = entity_registry.async_get_entity_id(
        "button",
        DOMAIN,
        f"{entry.entry_id}_sync_runtime_button",
    )

    assert button_entity_id == "button.firewalla_sync_runtime"

    button_entry = entity_registry.async_get(button_entity_id)
    assert button_entry is not None
    button_state = hass.states.get(button_entity_id)
    assert button_state is not None
    assert (
        button_state.attributes[ATTR_PURPOSE] == TRANS_KEY_PURPOSE_RUNTIME_SYNC_BUTTON
    )
    assert button_state.attributes[ATTR_INTEGRATION] == DOMAIN

    device_registry = dr.async_get(hass)
    router_device = async_get_entry_device(
        device_registry, (DOMAIN, "license-123"), entry.entry_id
    )
    assert router_device is not None
    assert button_entry.device_id == router_device.id


async def test_runtime_sync_button_requests_refresh(hass: HomeAssistant) -> None:
    """Test pressing the runtime sync button requests a coordinator refresh."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    entity_registry = er.async_get(hass)
    button_entity_id = entity_registry.async_get_entity_id(
        "button",
        DOMAIN,
        f"{entry.entry_id}_sync_runtime_button",
    )
    assert button_entity_id is not None

    with patch.object(
        entry.runtime_data.coordinator,
        "async_request_refresh",
        new=AsyncMock(),
    ) as mock_refresh:
        await hass.services.async_call(
            "button",
            "press",
            {"entity_id": button_entity_id},
            blocking=True,
        )

    mock_refresh.assert_awaited_once()


async def test_runtime_sync_button_logs_manual_refresh(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Test pressing the runtime sync button logs the manual sync result."""
    refresh_timestamp = datetime(2026, 4, 2, 12, 1, tzinfo=UTC)
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        entity_registry = er.async_get(hass)
        button_entity_id = entity_registry.async_get_entity_id(
            "button",
            DOMAIN,
            f"{entry.entry_id}_sync_runtime_button",
        )
        assert button_entity_id is not None

        caplog.set_level(logging.INFO, logger="custom_components.firewalla_local.const")

        async def _mock_request_refresh() -> None:
            entry.runtime_data.coordinator.last_runtime_data_updated_at = (
                refresh_timestamp
            )

        with patch.object(
            entry.runtime_data.coordinator,
            "async_request_refresh",
            side_effect=_mock_request_refresh,
        ):
            await hass.services.async_call(
                "button",
                "press",
                {"entity_id": button_entity_id},
                blocking=True,
            )

    assert any(
        record.message == "Manual runtime sync requested for Firewalla (192.168.200.1)"
        for record in caplog.records
    )
    assert any(
        record.message
        == (
            "Manual runtime sync completed for Firewalla (192.168.200.1) at "
            f"{refresh_timestamp.isoformat()}"
        )
        for record in caplog.records
    )


async def test_setup_uses_entry_scoped_update_interval_options(
    hass: HomeAssistant,
) -> None:
    """Test each loaded entry uses its own configured polling interval."""
    first_entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="First Firewalla",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
        options={CONF_UPDATE_INTERVAL: 3},
    )
    second_entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-456",
        title="Second Firewalla",
        data={
            CONF_LICENSE: "license-456",
            CONF_HOST: "192.168.200.2",
            CONF_GID: "gid-456",
            CONF_EID: "eid-456",
            CONF_AID: "aid-456",
            CONF_SYMMETRIC_KEY: "symmetric-key-2",
        },
        options={CONF_UPDATE_INTERVAL: 7},
    )
    first_entry.add_to_hass(hass)
    second_entry.add_to_hass(hass)

    second_snapshot = FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.168.200.2",
            group_name="Firewalla Upstairs",
            device_name=None,
            model="gold",
            serial_number="serial-456",
            software_version="1.0.0",
        ),
        appliance_runtime=FirewallaApplianceRuntimeInput(),
        policy_rules=(),
        exception_rule_count=0,
        hosts=(
            FirewallaHostRuntime(
                mac="AA:BB:CC:DD:EE:00",
                host_name="Firewalla Upstairs",
                ip_address="192.168.200.2",
                group_name=None,
                network_name=None,
                connection_type=None,
                last_active=None,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
            ),
        ),
    )

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            side_effect=(_mock_snapshot(), second_snapshot),
        ),
    ):
        assert await hass.config_entries.async_setup(first_entry.entry_id)
        if second_entry.state is ConfigEntryState.NOT_LOADED:
            assert await hass.config_entries.async_setup(second_entry.entry_id)
        await hass.async_block_till_done()

    assert first_entry.runtime_data.coordinator.update_interval == timedelta(minutes=3)
    assert second_entry.runtime_data.coordinator.update_interval == timedelta(minutes=7)


async def test_options_update_changes_coordinator_interval_without_reload(
    hass: HomeAssistant,
) -> None:
    """Test live system-setting option changes update runtime state in place."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
        options={
            CONF_SELECTED_RULE_IDS: [],
            CONF_DEVICE_TRACKERS: [],
            CONF_DEVICE_TRACKER_AWAY_WINDOW: (
                DEFAULT_DEVICE_TRACKER_AWAY_WINDOW_MINUTES
            ),
            CONF_UPDATE_INTERVAL: 3,
            CONF_WATCHED_DEVICES: [],
            CONF_WATCHED_DEVICE_ONLINE_WINDOW: (
                DEFAULT_WATCHED_DEVICE_ONLINE_WINDOW_MINUTES
            ),
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    original_runtime_data = entry.runtime_data
    original_coordinator = entry.runtime_data.coordinator

    hass.config_entries.async_update_entry(
        entry,
        options={
            CONF_SELECTED_RULE_IDS: [],
            CONF_SELECTED_RULE_TEMPLATES: [],
            CONF_DEVICE_TRACKERS: [],
            CONF_DEVICE_TRACKER_AWAY_WINDOW: 21,
            CONF_UPDATE_INTERVAL: 6,
            CONF_WATCHED_DEVICES: [],
            CONF_WATCHED_DEVICE_ONLINE_WINDOW: 7,
        },
    )
    await hass.async_block_till_done()

    assert entry.runtime_data is original_runtime_data
    assert entry.runtime_data.coordinator is original_coordinator
    assert entry.runtime_data.coordinator.update_interval == timedelta(minutes=6)
    assert entry.runtime_data.host_manager.watched_device_online_window_seconds == 420
    assert entry.runtime_data.host_manager.device_tracker_away_window_seconds == 1260


async def test_options_update_reloads_entry_when_watched_devices_change(
    hass: HomeAssistant,
) -> None:
    """Test watched-device selection changes trigger a config-entry reload."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
        options={
            CONF_SELECTED_RULE_IDS: [],
            CONF_DEVICE_TRACKERS: [],
            CONF_UPDATE_INTERVAL: 3,
            CONF_WATCHED_DEVICES: [],
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    with patch.object(
        hass.config_entries,
        "async_reload",
        new=AsyncMock(),
    ) as mock_reload:
        hass.config_entries.async_update_entry(
            entry,
            options={
                CONF_SELECTED_RULE_IDS: [],
                CONF_SELECTED_RULE_TEMPLATES: [],
                CONF_DEVICE_TRACKERS: [],
                CONF_UPDATE_INTERVAL: 3,
                CONF_WATCHED_DEVICES: ["wg_peer:test-peer"],
            },
        )
        await hass.async_block_till_done()

    mock_reload.assert_awaited_once_with(entry.entry_id)


async def test_options_update_reloads_entry_when_network_entities_toggle_changes(
    hass: HomeAssistant,
) -> None:
    """Test toggling network-entities off/on triggers a config-entry reload."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
        options={
            CONF_SELECTED_RULE_IDS: [],
            CONF_DEVICE_TRACKERS: [],
            CONF_UPDATE_INTERVAL: 3,
            CONF_WATCHED_DEVICES: [],
            CONF_ENABLE_NETWORK_ENTITIES: False,
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    with patch.object(
        hass.config_entries,
        "async_reload",
        new=AsyncMock(),
    ) as mock_reload:
        hass.config_entries.async_update_entry(
            entry,
            options={
                CONF_SELECTED_RULE_IDS: [],
                CONF_SELECTED_RULE_TEMPLATES: [],
                CONF_DEVICE_TRACKERS: [],
                CONF_UPDATE_INTERVAL: 3,
                CONF_WATCHED_DEVICES: [],
                CONF_ENABLE_NETWORK_ENTITIES: True,
            },
        )
        await hass.async_block_till_done()

    mock_reload.assert_awaited_once_with(entry.entry_id)


async def test_options_update_reloads_entry_when_device_trackers_change(
    hass: HomeAssistant,
) -> None:
    """Test device-tracker selection changes trigger a config-entry reload."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
        options={
            CONF_SELECTED_RULE_IDS: [],
            CONF_DEVICE_TRACKERS: [],
            CONF_UPDATE_INTERVAL: 3,
            CONF_WATCHED_DEVICES: [],
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    with patch.object(
        hass.config_entries,
        "async_reload",
        new=AsyncMock(),
    ) as mock_reload:
        hass.config_entries.async_update_entry(
            entry,
            options={
                CONF_SELECTED_RULE_IDS: [],
                CONF_SELECTED_RULE_TEMPLATES: [],
                CONF_DEVICE_TRACKERS: ["00:AA:BB:CC:DD:26"],
                CONF_UPDATE_INTERVAL: 3,
                CONF_WATCHED_DEVICES: [],
            },
        )
        await hass.async_block_till_done()

    mock_reload.assert_awaited_once_with(entry.entry_id)


async def test_setup_multiple_entries_create_distinct_license_devices(
    hass: HomeAssistant,
) -> None:
    """Test two loaded entries create distinct license-anchored devices."""
    first_entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="First Firewalla",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    second_entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-456",
        title="Second Firewalla",
        data={
            CONF_LICENSE: "license-456",
            CONF_HOST: "192.168.200.2",
            CONF_GID: "gid-456",
            CONF_EID: "eid-456",
            CONF_AID: "aid-456",
            CONF_SYMMETRIC_KEY: "symmetric-key-2",
        },
    )
    first_entry.add_to_hass(hass)
    second_entry.add_to_hass(hass)

    second_snapshot = FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.168.200.2",
            group_name="Firewalla Upstairs",
            device_name=None,
            model="gold",
            serial_number="serial-456",
            software_version="1.0.0",
        ),
        appliance_runtime=FirewallaApplianceRuntimeInput(),
        policy_rules=(),
        exception_rule_count=0,
        hosts=(
            FirewallaHostRuntime(
                mac="AA:BB:CC:DD:EE:00",
                host_name="Firewalla Upstairs",
                ip_address="192.168.200.2",
                group_name=None,
                network_name=None,
                connection_type=None,
                last_active=None,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
            ),
        ),
    )

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            side_effect=(_mock_snapshot(), second_snapshot),
        ),
    ):
        assert await hass.config_entries.async_setup(first_entry.entry_id)
        if second_entry.state is ConfigEntryState.NOT_LOADED:
            assert await hass.config_entries.async_setup(second_entry.entry_id)
        await hass.async_block_till_done()

    device_registry = dr.async_get(hass)
    first_device = async_get_entry_device(
        device_registry, (DOMAIN, "license-123"), first_entry.entry_id
    )
    second_device = async_get_entry_device(
        device_registry, (DOMAIN, "license-456"), second_entry.entry_id
    )

    assert first_device is not None
    assert second_device is not None
    assert first_device.id != second_device.id
    assert first_device.model == "Gold"
    assert second_device.model == "Gold"
    assert (
        len(dr.async_entries_for_config_entry(device_registry, first_entry.entry_id))
        == 1
    )
    assert (
        len(dr.async_entries_for_config_entry(device_registry, second_entry.entry_id))
        == 1
    )


async def test_deselecting_device_tracker_removes_client_device_and_entity(
    hass: HomeAssistant,
) -> None:
    """Test deselecting a tracked client removes its device and entity entries."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
        options={
            CONF_DEVICE_TRACKERS: ["AA:BB:CC:DD:EE:FF"],
            CONF_DEVICE_TRACKER_AWAY_WINDOW: 15,
        },
    )
    entry.add_to_hass(hass)

    snapshot = FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.168.200.1",
            group_name="Firewalla",
            device_name=None,
            model="gold",
            serial_number="serial-123",
            software_version="1.0.0",
        ),
        appliance_runtime=FirewallaApplianceRuntimeInput(),
        policy_rules=(),
        exception_rule_count=0,
        hosts=(
            FirewallaHostRuntime(
                mac="AA:BB:CC:DD:EE:FF",
                host_name="Kaden Phone",
                ip_address="192.168.200.25",
                group_name=None,
                network_name=None,
                connection_type=None,
                last_active=None,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
            ),
        ),
    )

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    tracker_unique_id = entry.runtime_data.integration_manager.build_entity_unique_id(
        object_id="AA:BB:CC:DD:EE:FF",
        suffix="device_tracker",
    )
    client_identifier = (
        entry.runtime_data.integration_manager.build_tracked_client_device_identifier(
            "AA:BB:CC:DD:EE:FF"
        )
    )
    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)

    assert entity_registry.async_get_entity_id(
        "device_tracker", DOMAIN, tracker_unique_id
    )
    assert (
        async_get_entry_device(device_registry, client_identifier, entry.entry_id)
        is not None
    )

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        hass.config_entries.async_update_entry(
            entry,
            options={
                CONF_DEVICE_TRACKERS: [],
                CONF_DEVICE_TRACKER_AWAY_WINDOW: 15,
            },
        )
        await hass.async_block_till_done()

    assert (
        entity_registry.async_get_entity_id("device_tracker", DOMAIN, tracker_unique_id)
        is None
    )
    assert (
        async_get_entry_device(device_registry, client_identifier, entry.entry_id)
        is None
    )


async def test_unloading_device_tracker_entry_preserves_registry_for_reload(
    hass: HomeAssistant,
) -> None:
    """Test unload removes live tracker state but preserves registry identity."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
        options={
            CONF_DEVICE_TRACKERS: ["AA:BB:CC:DD:EE:FF"],
            CONF_DEVICE_TRACKER_AWAY_WINDOW: 15,
        },
    )
    entry.add_to_hass(hass)

    snapshot = FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.168.200.1",
            group_name="Firewalla",
            device_name=None,
            model="gold",
            serial_number="serial-123",
            software_version="1.0.0",
        ),
        appliance_runtime=FirewallaApplianceRuntimeInput(),
        policy_rules=(),
        exception_rule_count=0,
        hosts=(
            FirewallaHostRuntime(
                mac="AA:BB:CC:DD:EE:FF",
                host_name="Kaden Phone",
                ip_address="192.168.200.25",
                group_name=None,
                network_name=None,
                connection_type=None,
                last_active=None,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
            ),
        ),
    )

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    tracker_unique_id = entry.runtime_data.integration_manager.build_entity_unique_id(
        object_id="AA:BB:CC:DD:EE:FF",
        suffix="device_tracker",
    )
    client_identifier = (
        entry.runtime_data.integration_manager.build_tracked_client_device_identifier(
            "AA:BB:CC:DD:EE:FF"
        )
    )
    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)
    entity_id = entity_registry.async_get_entity_id(
        "device_tracker", DOMAIN, tracker_unique_id
    )
    assert entity_id is not None
    entity_entry = entity_registry.async_get(entity_id)
    assert entity_entry is not None
    client_device = async_get_entry_device(
        device_registry, client_identifier, entry.entry_id
    )
    assert client_device is not None
    assert entity_entry.device_id == client_device.id
    assert hass.states.get(entity_id) is not None

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.NOT_LOADED
    unloaded_state = hass.states.get(entity_id)
    assert unloaded_state is not None
    assert unloaded_state.state == "unavailable"
    assert unloaded_state.attributes["restored"] is True

    unloaded_entry = entity_registry.async_get(entity_id)
    assert unloaded_entry is not None
    assert unloaded_entry.device_id == client_device.id

    unloaded_device = async_get_entry_device(
        device_registry, client_identifier, entry.entry_id
    )
    assert unloaded_device is not None

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    reloaded_entity_id = entity_registry.async_get_entity_id(
        "device_tracker", DOMAIN, tracker_unique_id
    )
    assert reloaded_entity_id == entity_id
    assert hass.states.get(reloaded_entity_id) is not None


async def test_setup_multiple_entries_registers_domain_services_once(
    hass: HomeAssistant,
) -> None:
    """Test domain services re-register when two entries load."""
    first_entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="First Firewalla",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    second_entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-456",
        title="Second Firewalla",
        data={
            CONF_LICENSE: "license-456",
            CONF_HOST: "192.168.200.2",
            CONF_GID: "gid-456",
            CONF_EID: "eid-456",
            CONF_AID: "aid-456",
            CONF_SYMMETRIC_KEY: "symmetric-key-2",
        },
    )
    first_entry.add_to_hass(hass)
    second_entry.add_to_hass(hass)

    second_snapshot = FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.168.200.2",
            group_name="Firewalla Upstairs",
            device_name=None,
            model="gold",
            serial_number="serial-456",
            software_version="1.0.0",
        ),
        appliance_runtime=FirewallaApplianceRuntimeInput(),
        policy_rules=(),
        exception_rule_count=0,
        hosts=(
            FirewallaHostRuntime(
                mac="AA:BB:CC:DD:EE:00",
                host_name="Firewalla Upstairs",
                ip_address="192.168.200.2",
                group_name=None,
                network_name=None,
                connection_type=None,
                last_active=None,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
            ),
        ),
    )
    registered_events: list[dict[str, str]] = []

    def _capture_service_registered(event) -> None:
        if event.data[ATTR_DOMAIN] == DOMAIN:
            registered_events.append(event.data)

    hass.bus.async_listen(EVENT_SERVICE_REGISTERED, _capture_service_registered)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            side_effect=(_mock_snapshot(), second_snapshot),
        ),
    ):
        assert await hass.config_entries.async_setup(first_entry.entry_id)
        if second_entry.state is ConfigEntryState.NOT_LOADED:
            assert await hass.config_entries.async_setup(second_entry.entry_id)
        await hass.async_block_till_done()

    assert sorted(
        (event[ATTR_DOMAIN], event[ATTR_SERVICE]) for event in registered_events
    ) == sorted(
        [
            (DOMAIN, SERVICE_ARCHIVE_ALARMS),
            (DOMAIN, SERVICE_DELETE_ALARMS),
            (DOMAIN, SERVICE_GET_FLOW_REPORT),
            (DOMAIN, SERVICE_GET_HOSTS),
            (DOMAIN, SERVICE_GET_ALARMS),
            (DOMAIN, SERVICE_GET_INTERNET_QUALITY),
            (DOMAIN, SERVICE_GET_LIVE_THROUGHPUT),
            (DOMAIN, SERVICE_GET_NETWORK_CONFIG),
            (DOMAIN, SERVICE_GET_NETWORK_USAGE),
            (DOMAIN, SERVICE_GET_RULES),
            (DOMAIN, SERVICE_GET_RUNTIME_INVENTORY),
            (DOMAIN, SERVICE_GET_SPEED_TESTS),
            (DOMAIN, SERVICE_GET_SYSTEM_OVERVIEW),
            (DOMAIN, SERVICE_GET_TIME_USAGE),
            (DOMAIN, SERVICE_GET_WAN_EVENTS),
            (DOMAIN, SERVICE_GET_WAN_USAGE),
            (DOMAIN, SERVICE_GET_WIRELESS_STATUS),
            (DOMAIN, SERVICE_SYNC_RUNTIME),
            (DOMAIN, SERVICE_CREATE_RULE),
            (DOMAIN, SERVICE_DELETE_RULE),
            (DOMAIN, SERVICE_MUTE_ALARM),
            (DOMAIN, SERVICE_PAUSE_RULE),
            (DOMAIN, SERVICE_RESUME_RULE),
            (DOMAIN, SERVICE_RUN_INTERNET_SPEED_TEST),
            (DOMAIN, SERVICE_SET_HOST_DEVICE_TYPE),
            (DOMAIN, SERVICE_SET_HOST_DNS_HOSTNAME),
            (DOMAIN, SERVICE_SET_HOST_NAME),
            (DOMAIN, SERVICE_SET_HOST_DHCP_RESERVATION),
            (DOMAIN, SERVICE_SET_HOST_MEMBERSHIP),
            (DOMAIN, SERVICE_SET_HOST_MONITORING),
            (DOMAIN, SERVICE_SET_HOST_EMERGENCY_ACCESS),
            (DOMAIN, SERVICE_SET_HOST_NOTIFY_WHEN_NEXT_OFFLINE),
            (DOMAIN, SERVICE_SET_HOST_NOTIFY_WHEN_NEXT_ONLINE),
            (DOMAIN, SERVICE_SET_SSID_PAUSED),
            (DOMAIN, SERVICE_WAKE_HOST),
            (DOMAIN, SERVICE_UNMUTE_ALARM),
            (DOMAIN, SERVICE_DELETE_HOST),
        ]
        * 3
    )
    assert set(hass.services.async_services()[DOMAIN]) == {
        SERVICE_ARCHIVE_ALARMS,
        SERVICE_DELETE_ALARMS,
        SERVICE_GET_FLOW_REPORT,
        SERVICE_GET_HOSTS,
        SERVICE_GET_ALARMS,
        SERVICE_GET_INTERNET_QUALITY,
        SERVICE_GET_LIVE_THROUGHPUT,
        SERVICE_GET_NETWORK_CONFIG,
        SERVICE_GET_NETWORK_USAGE,
        SERVICE_GET_RULES,
        SERVICE_GET_RUNTIME_INVENTORY,
        SERVICE_CREATE_RULE,
        SERVICE_GET_SPEED_TESTS,
        SERVICE_GET_SYSTEM_OVERVIEW,
        SERVICE_GET_TIME_USAGE,
        SERVICE_GET_WAN_EVENTS,
        SERVICE_GET_WAN_USAGE,
        SERVICE_GET_WIRELESS_STATUS,
        SERVICE_SYNC_RUNTIME,
        SERVICE_DELETE_RULE,
        SERVICE_MUTE_ALARM,
        SERVICE_PAUSE_RULE,
        SERVICE_RESUME_RULE,
        SERVICE_RUN_INTERNET_SPEED_TEST,
        SERVICE_SET_HOST_DEVICE_TYPE,
        SERVICE_SET_HOST_DNS_HOSTNAME,
        SERVICE_SET_HOST_NAME,
        SERVICE_SET_HOST_DHCP_RESERVATION,
        SERVICE_SET_HOST_MEMBERSHIP,
        SERVICE_SET_HOST_MONITORING,
        SERVICE_SET_HOST_EMERGENCY_ACCESS,
        SERVICE_SET_HOST_NOTIFY_WHEN_NEXT_OFFLINE,
        SERVICE_SET_HOST_NOTIFY_WHEN_NEXT_ONLINE,
        SERVICE_SET_SSID_PAUSED,
        SERVICE_WAKE_HOST,
        SERVICE_UNMUTE_ALARM,
        SERVICE_DELETE_HOST,
    }


async def test_setup_entry_normalizes_local_ip_to_host(hass: HomeAssistant) -> None:
    """Test setup normalizes local_ip connection data to host."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_LOCAL_IP: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.data[CONF_HOST] == "192.168.200.1"
    assert CONF_LOCAL_IP not in entry.data


async def test_setup_entry_raises_auth_failed(hass: HomeAssistant) -> None:
    """Test auth failures during first refresh fail setup cleanly."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    with patch(
        "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
        new=AsyncMock(side_effect=FirewallaAuthError("unauthorized")),
    ):
        assert not await hass.config_entries.async_setup(entry.entry_id)

    assert entry.state is ConfigEntryState.SETUP_ERROR


async def test_setup_entry_fails_on_empty_host_inventory(
    hass: HomeAssistant,
) -> None:
    """Test a degraded payload with an empty host inventory fails setup."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    empty_snapshot = replace(_mock_snapshot(), hosts=())

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=empty_snapshot,
        ),
    ):
        assert not await hass.config_entries.async_setup(entry.entry_id)

    # UpdateFailed during first refresh maps to ConfigEntryNotReady, so the
    # entry remains retryable rather than failing setup permanently.
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_coordinator_logs_unavailability_once_and_recovery(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Test the coordinator logs one outage and one recovery event."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    runtime_data = entry.runtime_data
    caplog.set_level(logging.INFO, logger="custom_components.firewalla_local.const")

    with (
        patch.object(
            runtime_data.client,
            "async_get_runtime_init_payload",
            AsyncMock(
                side_effect=[
                    FirewallaConnectionError("offline"),
                    FirewallaConnectionError("offline"),
                    _mock_runtime_payload(),
                ]
            ),
        ),
        patch.object(
            runtime_data.client,
            "build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        await runtime_data.coordinator.async_refresh()
        await runtime_data.coordinator.async_refresh()
        await runtime_data.coordinator.async_refresh()

    unavailable_messages = [
        record.message
        for record in caplog.records
        if "The Firewalla box is unavailable" in record.message
    ]
    recovery_messages = [
        record.message
        for record in caplog.records
        if record.message == "The Firewalla box is back online"
    ]

    assert len(unavailable_messages) == 1
    assert len(recovery_messages) == 1


async def test_coordinator_requests_reauth_after_sustained_http_412(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Test a sustained local pairing rejection hands off to reauthentication."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    coordinator = entry.runtime_data.coordinator
    rejection = FirewallaLocalRuntimeNotReadyError(
        "Firewalla local runtime did not accept the pairing credentials: "
        'HTTP 412: {"error":{}}'
    )
    rejection_started = datetime(2026, 12, 1, tzinfo=UTC)
    clock = {"now": rejection_started}
    caplog.set_level(logging.WARNING, logger="custom_components.firewalla_local.const")

    with (
        patch.object(
            coordinator.client,
            "async_get_runtime_init_payload",
            AsyncMock(side_effect=rejection),
        ),
        patch.object(
            coordinator.client,
            "build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
        patch(
            "custom_components.firewalla_local.coordinator.dt_util.utcnow",
            side_effect=lambda: clock["now"],
        ),
    ):
        await coordinator.async_refresh()
        assert not coordinator.last_update_success
        assert hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []

        clock["now"] = rejection_started + timedelta(minutes=14)
        await coordinator.async_refresh()
        assert hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []

        clock["now"] = rejection_started + timedelta(minutes=15)
        await coordinator.async_refresh()
        await hass.async_block_till_done()

    assert isinstance(coordinator.last_exception, ConfigEntryAuthFailed)
    reauth_flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"]["source"] for flow in reauth_flows] == [SOURCE_REAUTH]
    assert "reauthentication will be requested" in caplog.text
    assert "starting reauthentication" in caplog.text


async def test_coordinator_clears_412_rejection_after_recovery(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Test a successful refresh clears the pairing rejection deadline."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    coordinator = entry.runtime_data.coordinator
    rejection = FirewallaLocalRuntimeNotReadyError(
        "Firewalla local runtime did not accept the pairing credentials: "
        'HTTP 412: {"error":{}}'
    )
    rejection_started = datetime(2026, 12, 1, tzinfo=UTC)
    clock = {"now": rejection_started}
    caplog.set_level(logging.INFO, logger="custom_components.firewalla_local.const")

    with (
        patch.object(
            coordinator.client,
            "async_get_runtime_init_payload",
            AsyncMock(side_effect=[rejection, _mock_runtime_payload(), rejection]),
        ),
        patch.object(
            coordinator.client,
            "build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
        patch(
            "custom_components.firewalla_local.coordinator.dt_util.utcnow",
            side_effect=lambda: clock["now"],
        ),
    ):
        await coordinator.async_refresh()
        clock["now"] = rejection_started + timedelta(minutes=1)
        await coordinator.async_refresh()
        clock["now"] = rejection_started + timedelta(minutes=16)
        await coordinator.async_refresh()
        clock["now"] = rejection_started + timedelta(minutes=30)
        await coordinator.async_refresh()

    assert hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []
    assert "accepted the stored pairing credentials" in caplog.text


async def test_setup_retry_escalates_sustained_http_412_to_reauth(
    hass: HomeAssistant,
) -> None:
    """Test a retried setup escalates a sustained 412 instead of retrying forever."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    rejection = FirewallaLocalRuntimeNotReadyError(
        "Firewalla local runtime did not accept the pairing credentials: "
        'HTTP 412: {"error":{}}'
    )
    rejection_started = datetime(2026, 12, 1, tzinfo=UTC)
    clock = {"now": rejection_started}

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(side_effect=rejection),
        ),
        patch(
            "custom_components.firewalla_local.coordinator.dt_util.utcnow",
            side_effect=lambda: clock["now"],
        ),
    ):
        assert not await hass.config_entries.async_setup(entry.entry_id)
        assert entry.state is ConfigEntryState.SETUP_RETRY

        clock["now"] = rejection_started + timedelta(minutes=15)
        await entry.async_setup_locked(hass)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    reauth_flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"]["source"] for flow in reauth_flows] == [SOURCE_REAUTH]


async def test_get_runtime_inventory_service_returns_markdown(
    hass: HomeAssistant,
) -> None:
    """Test the runtime inventory service returns markdown from a loaded entry."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    runtime_payload = {
        "hosts": [],
        "networkProfiles": {},
        "tags": {"10": {"name": "KADEN's Devices", "policy": {}}},
        "userTags": {"21": {"name": "KADEN", "affiliatedTag": "10"}},
        "policyRules": [{"pid": "739", "target": "00:08:9B:FB:01:D9", "type": "mac"}],
    }

    with patch.object(
        entry.runtime_data.client,
        "async_get_runtime_init_payload",
        AsyncMock(return_value=runtime_payload),
    ):
        response = await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_RUNTIME_INVENTORY,
            {SERVICE_FIELD_CONFIG_ENTRY_ID: entry.entry_id},
            blocking=True,
            return_response=True,
        )

    assert response is not None
    assert "# Firewalla runtime inventory" in response["markdown"]
    # Tag 10 is a user's affiliated backing tag, so it is not a plain group.
    assert response["inventory"]["summary"]["group_count"] == 0
    assert response["inventory"]["summary"]["user_count"] == 1


async def test_get_runtime_inventory_service_uses_single_loaded_entry(
    hass: HomeAssistant,
) -> None:
    """Test the runtime inventory service defaults to the only loaded entry."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    runtime_payload = {
        "hosts": [],
        "networkProfiles": {},
        "tags": {},
        "userTags": {},
        "policyRules": [],
    }

    with patch.object(
        entry.runtime_data.client,
        "async_get_runtime_init_payload",
        AsyncMock(return_value=runtime_payload),
    ):
        response = await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_RUNTIME_INVENTORY,
            {},
            blocking=True,
            return_response=True,
        )

    assert response is not None


async def test_get_runtime_inventory_service_accepts_entry_name(
    hass: HomeAssistant,
) -> None:
    """Test the runtime inventory service can target a loaded entry by title."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Office Firewalla",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    runtime_payload = {
        "hosts": [],
        "networkProfiles": {},
        "tags": {},
        "userTags": {},
        "policyRules": [],
    }

    with patch.object(
        entry.runtime_data.client,
        "async_get_runtime_init_payload",
        AsyncMock(return_value=runtime_payload),
    ):
        response = await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_RUNTIME_INVENTORY,
            {SERVICE_FIELD_CONFIG_ENTRY_NAME: "Office Firewalla"},
            blocking=True,
            return_response=True,
        )

    assert response is not None


async def test_setup_populates_raw_payload_for_live_rule_filtering(
    hass: HomeAssistant,
) -> None:
    """Test setup stores the raw payload used by live rule selection."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    runtime_payload = {
        "policyRules": [
            {
                "pid": "639",
                "action": "allow",
                "target": "chrome.cloudflare-dns.com",
                "target_name": "chrome.cloudflare-dns.com",
                "type": "dns",
                "direction": "outbound",
                "disabled": 0,
            },
            {
                "pid": "650",
                "action": "block",
                "target": "vin15.pbs.ovhnextmillmedia.com",
                "target_name": "vin15.pbs.ovhnextmillmedia.com",
                "type": "dns",
                "direction": "bidirection",
                "disabled": 0,
                "method": "auto",
                "alarm_type": "ALARM_INTEL",
                "blockby": "fastdns",
                "category": "intel",
                "reason": "ALARM_INTEL",
            },
        ]
    }
    runtime_snapshot = FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.168.200.1",
            group_name="Firewalla",
            device_name=None,
            model="gold",
            serial_number="serial-123",
            software_version="1.0.0",
        ),
        appliance_runtime=FirewallaApplianceRuntimeInput(),
        policy_rules=(
            FirewallaPolicyRule(
                rule_id="639",
                action="allow",
                target="chrome.cloudflare-dns.com",
                target_type="dns",
                direction="outbound",
                enabled=True,
                purpose=None,
                scope=(),
                target_name="chrome.cloudflare-dns.com",
                raw_update_payload=dict(runtime_payload["policyRules"][0]),
            ),
            FirewallaPolicyRule(
                rule_id="650",
                action="block",
                target="vin15.pbs.ovhnextmillmedia.com",
                target_type="dns",
                direction="bidirection",
                enabled=True,
                purpose=None,
                scope=(),
                target_name="vin15.pbs.ovhnextmillmedia.com",
                raw_update_payload=dict(runtime_payload["policyRules"][1]),
            ),
        ),
        exception_rule_count=0,
        hosts=(_box_host(),),
    )

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=runtime_payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=runtime_snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.runtime_data.coordinator.last_init_payload == runtime_payload
    assert entry.runtime_data.rule_manager.get_switch_candidate_choices() == {
        "639": "[639] allow dns chrome.cloudflare-dns.com (enabled)"
    }


async def test_get_runtime_inventory_service_rejects_unknown_entry(
    hass: HomeAssistant,
) -> None:
    """Test the runtime inventory service validates the requested config entry."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    with pytest.raises(
        ServiceValidationError,
        match="requested Firewalla config entry was not found",
    ):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_RUNTIME_INVENTORY,
            {SERVICE_FIELD_CONFIG_ENTRY_ID: "missing-entry"},
            blocking=True,
            return_response=True,
        )


async def test_get_runtime_inventory_service_requires_selector_with_multiple_entries(
    hass: HomeAssistant,
) -> None:
    """Test the runtime inventory service requires a selector with multiple entries."""
    first_entry = MockConfigEntry(
        domain=DOMAIN,
        title="First Firewalla",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    second_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Second Firewalla",
        data={
            CONF_LICENSE: "license-456",
            CONF_HOST: "192.168.200.2",
            CONF_GID: "gid-456",
            CONF_EID: "eid-456",
            CONF_AID: "aid-456",
            CONF_SYMMETRIC_KEY: "symmetric-key-2",
        },
    )
    first_entry.add_to_hass(hass)
    second_entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(first_entry.entry_id)
        if second_entry.state is ConfigEntryState.NOT_LOADED:
            assert await hass.config_entries.async_setup(second_entry.entry_id)
        await hass.async_block_till_done()

    with pytest.raises(
        ServiceValidationError,
        match="Multiple Firewalla entries are loaded",
    ):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_GET_RUNTIME_INVENTORY,
            {},
            blocking=True,
            return_response=True,
        )


async def test_coordinator_finalizes_booted_at_from_completed_refresh(
    hass: HomeAssistant, freezer
) -> None:
    """Test a spanning refresh publishes boot from the completed timestamp.

    The refresh starts at 01:33:29 and completes at 01:33:31 with 3,600s
    uptime, so the stabilized instant must be 00:34 (completed refresh), not
    00:33 (shaping start). Entity reads stay pure across a missing-uptime
    refresh in between.
    """
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)

    uptime_snapshot = replace(
        _mock_snapshot(),
        appliance_runtime=FirewallaApplianceRuntimeInput(uptime_seconds=3600),
    )

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=uptime_snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    coordinator = entry.runtime_data.coordinator
    manager = entry.runtime_data.integration_manager
    sensor = FirewallaSystemStatusBinarySensor(entry)

    freezer.move_to("2026-06-22 01:33:29")
    real_network_usage = manager.async_refresh_network_usage

    async def _advance_and_refresh() -> None:
        freezer.move_to("2026-06-22 01:33:31")
        await real_network_usage()

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=uptime_snapshot,
        ),
        patch.object(manager, "async_refresh_network_usage", new=_advance_and_refresh),
    ):
        await coordinator.async_refresh()
        await hass.async_block_till_done()

    assert coordinator.last_runtime_data_updated_at == datetime(
        2026, 6, 22, 1, 33, 31, tzinfo=UTC
    )
    assert manager.system_status is not None
    assert manager.system_status.booted_at == datetime(2026, 6, 22, 0, 34, tzinfo=UTC)

    baseline = manager._booted_at
    attributes = sensor.extra_state_attributes
    assert attributes[ATTR_SYSTEM_BOOTED_AT] == "2026-06-22T00:34:00+00:00"
    assert manager._booted_at == baseline

    freezer.move_to("2026-06-22 01:33:50")
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        await coordinator.async_refresh()
        await hass.async_block_till_done()

    assert manager.system_status is not None
    assert manager.system_status.booted_at is None
    assert sensor.extra_state_attributes[ATTR_SYSTEM_BOOTED_AT] is None
    assert manager._booted_at is None

    freezer.move_to("2026-06-22 01:34:10")
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=uptime_snapshot,
        ),
    ):
        await coordinator.async_refresh()
        await hass.async_block_till_done()

    assert manager.system_status is not None
    assert manager.system_status.booted_at == datetime(2026, 6, 22, 0, 34, tzinfo=UTC)


def _device_setup_entry(
    hass: HomeAssistant,
    snapshot,
    options: dict | None = None,
) -> MockConfigEntry:
    """Set up one entry with a controlled init payload for device tests."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="Firewalla (192.0.2.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.0.2.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
        options=options or {},
    )
    entry.add_to_hass(hass)
    return entry


async def _async_setup_device_entry(hass, entry, get_payload, snapshot) -> None:
    """Set up an entry with patched client payload and snapshot builders."""
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=get_payload,
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()


def test_device_registry_helpers_across_models(hass: HomeAssistant) -> None:
    """Ownership, collision, lookup and removal helpers honor both models."""
    single_entry_model = hasattr(dr.DeviceEntry, "config_entry_id")

    assert device_belongs_to_entry(
        SimpleNamespace(config_entry_id="entry-1"), "entry-1"
    )
    assert not device_belongs_to_entry(
        SimpleNamespace(config_entry_id="entry-2"), "entry-1"
    )
    assert device_belongs_to_entry(
        SimpleNamespace(config_entries={"entry-1", "entry-9"}), "entry-1"
    )
    assert not device_belongs_to_entry(
        SimpleNamespace(config_entries={"entry-9"}), "entry-1"
    )
    assert not device_belongs_to_entry(SimpleNamespace(), "entry-1")

    single_entry_model = hasattr(dr.DeviceEntry, "config_entry_id")
    entry = MockConfigEntry(domain=DOMAIN, unique_id="license-123")
    entry.add_to_hass(hass)
    device_registry = dr.async_get(hass)
    connection = (dr.CONNECTION_NETWORK_MAC, "02:00:00:00:aa:01")
    other_connection = (dr.CONNECTION_NETWORK_MAC, "02:00:00:00:aa:02")
    device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "license-123_tracked_client_02:00:00:00:aa:01")},
        connections={connection},
    )
    other = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "license-123_ap_02:00:00:00:aa:02")},
    )

    found = async_get_entry_device_by_connection(
        device_registry, connection, entry.entry_id
    )
    assert found is not None
    assert found.id == device.id
    assert (
        async_get_entry_device_by_connection(
            device_registry,
            (dr.CONNECTION_NETWORK_MAC, "02:00:00:00:ff:ff"),
            entry.entry_id,
        )
        is None
    )

    foreign_lookup_entry = MockConfigEntry(domain="upnp", unique_id="foreign-lookup")
    foreign_lookup_entry.add_to_hass(hass)
    foreign_connection = (dr.CONNECTION_NETWORK_MAC, "02:00:00:00:aa:99")
    foreign_identifier = ("upnp", "foreign-only-device")
    device_registry.async_get_or_create(
        config_entry_id=foreign_lookup_entry.entry_id,
        identifiers={foreign_identifier},
        connections={foreign_connection},
    )
    assert (
        async_get_entry_device(device_registry, foreign_identifier, entry.entry_id)
        is None
    )
    assert (
        async_get_entry_device_by_connection(
            device_registry, foreign_connection, entry.entry_id
        )
        is None
    )

    assert (
        find_other_device_with_connection(
            device_registry, connection, other.id, config_entry_id=entry.entry_id
        ).id
        == device.id
    )
    assert (
        find_other_device_with_connection(
            device_registry, connection, device.id, config_entry_id=entry.entry_id
        )
        is None
    )

    async_remove_entry_device(device_registry, other.id, entry.entry_id)
    assert device_registry.async_get(other.id) is None

    # A sole-entry device is gone on both models: single-entry deletes it,
    # and legacy deletes it once its last entry is unlinked.
    async_remove_entry_device(device_registry, device.id, entry.entry_id)
    assert device_registry.async_get(device.id) is None

    if not single_entry_model:
        # On the shared model a device with another entry is only unlinked,
        # never deleted; other entries stay intact.
        shared_entry = MockConfigEntry(domain="upnp", unique_id="foreign-upnp")
        shared_entry.add_to_hass(hass)
        shared = device_registry.async_get_or_create(
            config_entry_id=shared_entry.entry_id,
            identifiers={(DOMAIN, "license-123_shared")},
            connections={other_connection},
        )
        device_registry.async_update_device(
            shared.id, add_config_entry_id=entry.entry_id
        )
        async_remove_entry_device(device_registry, shared.id, entry.entry_id)
        reloaded_shared = device_registry.async_get(shared.id)
        assert reloaded_shared is not None
        assert entry.entry_id not in reloaded_shared.config_entries
        assert shared_entry.entry_id in reloaded_shared.config_entries
        assert other_connection in reloaded_shared.connections


async def test_primary_device_port_macs_setup_refresh_and_metadata(
    hass: HomeAssistant,
) -> None:
    """Primary port MACs union on setup/refresh; customizations survive."""
    single_entry_model = hasattr(dr.DeviceEntry, "config_entry_id")
    foreign_entry = MockConfigEntry(domain="upnp", unique_id="foreign-upnp")
    foreign_entry.add_to_hass(hass)
    device_registry = dr.async_get(hass)
    foreign_device = device_registry.async_get_or_create(
        config_entry_id=foreign_entry.entry_id,
        identifiers={("upnp", "wan-gateway")},
        connections={(dr.CONNECTION_NETWORK_MAC, "02:00:00:00:10:01")},
        name="Firewalla UPnP",
    )
    area = ar.async_get(hass).async_get_or_create("Network Closet")

    entry = _device_setup_entry(hass, _mock_snapshot())
    existing_primary = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "license-123")},
        name="Custom Primary Box",
    )
    device_registry.async_update_device(
        existing_primary.id,
        name_by_user="My Gateway",
        area_id=area.id,
    )

    initial_payload: dict[str, object] = {
        "policyRules": [],
        "nicStates": {
            "eth0": {"carrier": "1", "address": "02-00-00-00-10-01"},
            "eth1": {"carrier": "1", "address": " 02:00:00:00:10:02 "},
            "eth2": {"carrier": "0", "address": ""},
            "eth3": {"carrier": "0", "address": "not-a-mac"},
            "eth4": {"carrier": "0"},
        },
    }
    later_payload: dict[str, object] = {
        "policyRules": [],
        "nicStates": {
            "eth1": {"carrier": "1", "address": "02:00:00:00:10:02"},
            "eth5": {"carrier": "1", "address": "02:00:00:00:10:05"},
        },
    }
    get_payload = AsyncMock(return_value=initial_payload)
    await _async_setup_device_entry(hass, entry, get_payload, _mock_snapshot())

    gold_device = async_get_entry_device(
        device_registry, (DOMAIN, "license-123"), entry.entry_id
    )
    reloaded_foreign = device_registry.async_get(foreign_device.id)
    assert gold_device is not None
    assert gold_device.id == existing_primary.id
    assert gold_device.name_by_user == "My Gateway"
    assert gold_device.area_id == area.id
    assert gold_device.identifiers == {(DOMAIN, "license-123")}
    assert reloaded_foreign is not None
    assert reloaded_foreign.connections == {
        (dr.CONNECTION_NETWORK_MAC, "02:00:00:00:10:01")
    }
    if single_entry_model:
        # Connections are unique per config entry on this model, so the
        # foreign device's MAC never collides: both valid MACs join while
        # invalid and blank addresses never do.
        assert gold_device.connections == {
            (dr.CONNECTION_NETWORK_MAC, "02:00:00:00:10:01"),
            (dr.CONNECTION_NETWORK_MAC, "02:00:00:00:10:02"),
        }
    else:
        assert gold_device.connections == set()

    refresh_payload_patch = patch(
        "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
        new=get_payload,
    )
    refresh_snapshot_patch = patch(
        "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
        return_value=_mock_snapshot(),
    )
    with (
        refresh_payload_patch,
        refresh_snapshot_patch,
        patch.object(
            device_registry,
            "async_update_device",
            wraps=device_registry.async_update_device,
        ) as update_spy,
    ):
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        assert update_spy.call_count == 0

    get_payload.return_value = later_payload
    with refresh_payload_patch, refresh_snapshot_patch:
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
    gold_device = async_get_entry_device(
        device_registry, (DOMAIN, "license-123"), entry.entry_id
    )
    assert gold_device is not None
    assert gold_device.name_by_user == "My Gateway"
    assert gold_device.area_id == area.id
    if single_entry_model:
        # eth0 vanished from the payload but its MAC is never subtracted;
        # the late eth5 MAC unions in.
        assert gold_device.connections == {
            (dr.CONNECTION_NETWORK_MAC, "02:00:00:00:10:01"),
            (dr.CONNECTION_NETWORK_MAC, "02:00:00:00:10:02"),
            (dr.CONNECTION_NETWORK_MAC, "02:00:00:00:10:05"),
        }
    else:
        assert gold_device.connections == set()

    # A direct call preserves custom names, areas and identifiers.
    device_registry.async_update_device(gold_device.id, name="Preserved Box Name")
    entry.runtime_data.integration_manager.async_reconcile_primary_device_macs(
        device_registry.async_get(gold_device.id)
    )
    gold_device = async_get_entry_device(
        device_registry, (DOMAIN, "license-123"), entry.entry_id
    )
    assert gold_device is not None
    assert gold_device.name == "Preserved Box Name"
    assert gold_device.name_by_user == "My Gateway"
    assert gold_device.area_id == area.id
    assert gold_device.identifiers == {(DOMAIN, "license-123")}


async def test_ap_device_mac_collision_skipped_and_logged_once(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """A same-entry MAC clash skips the AP connection and logs once."""
    single_entry_model = hasattr(dr.DeviceEntry, "config_entry_id")
    entry = _device_setup_entry(hass, _mock_snapshot())
    device_registry = dr.async_get(hass)
    clashing_ap = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "license-123_other_02:00:00:00:10:01")},
        connections={(dr.CONNECTION_NETWORK_MAC, "02:00:00:00:10:01")},
        name="Same Entry Other Device",
    )
    payload: dict[str, object] = {
        "policyRules": [],
        "nicStates": {
            "eth0": {"carrier": "1", "address": "02:00:00:00:10:01"},
            "eth1": {"carrier": "1", "address": "02:00:00:00:10:02"},
        },
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Clashing AP"},
                    }
                }
            }
        },
    }
    caplog.set_level(logging.DEBUG, logger="custom_components.firewalla_local.const")
    refresh_mock = AsyncMock(return_value=payload)
    await _async_setup_device_entry(hass, entry, refresh_mock, _mock_snapshot())

    manager = entry.runtime_data.integration_manager
    ap_device = async_get_entry_device(
        device_registry,
        manager.build_ap_device_identifier("02:00:00:00:01:01"),
        entry.entry_id,
    )
    assert ap_device is not None
    if single_entry_model:
        # The AP asset MAC is itself; the clashing primary port MAC is
        # skipped without stealing the pre-existing device's connection.
        assert ap_device.connections == {
            (dr.CONNECTION_NETWORK_MAC, "02:00:00:00:01:01")
        }
        skip_records = [
            record
            for record in caplog.records
            if "Skipping MAC connection" in record.message
        ]
        assert len(skip_records) == 1
        assert "primary Firewalla device" in skip_records[0].message
        assert "02:00:00:00:10:01" not in skip_records[0].message
        assert "02:00:00:00:01:01" not in skip_records[0].message
        assert clashing_ap.id not in skip_records[0].message
        caplog.clear()
        with (
            patch(
                "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
                new=AsyncMock(return_value=payload),
            ),
            patch(
                "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
                return_value=_mock_snapshot(),
            ),
            patch.object(
                device_registry,
                "async_update_device",
                wraps=device_registry.async_update_device,
            ) as update_spy,
        ):
            await entry.runtime_data.coordinator.async_refresh()
            await hass.async_block_till_done()
            assert update_spy.call_count == 0
        assert "Skipping MAC connection" not in caplog.text

        # If the collision resolves for a refresh and later recurs, it logs again.
        resolved_payload: dict[str, object] = {
            "policyRules": [],
            "nicStates": {
                "eth1": {"carrier": "1", "address": "02:00:00:00:10:02"},
            },
            "networkConfig": payload["networkConfig"],
        }
        with (
            patch(
                "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
                new=AsyncMock(return_value=resolved_payload),
            ),
            patch(
                "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
                return_value=_mock_snapshot(),
            ),
        ):
            await entry.runtime_data.coordinator.async_refresh()
            await hass.async_block_till_done()
        assert "Skipping MAC connection" not in caplog.text

        with (
            patch(
                "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
                new=AsyncMock(return_value=payload),
            ),
            patch(
                "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
                return_value=_mock_snapshot(),
            ),
        ):
            await entry.runtime_data.coordinator.async_refresh()
            await hass.async_block_till_done()
        recur_records = [
            record
            for record in caplog.records
            if "Skipping MAC connection" in record.message
        ]
        assert len(recur_records) == 1
        assert "primary Firewalla device" in recur_records[0].message
        assert "02:00:00:00:10:01" not in recur_records[0].message
        assert clashing_ap.id not in recur_records[0].message
    else:
        # The primary port reconcile is a no-op on the shared model, but
        # the AP's own asset MAC still joins through its guarded path.
        assert ap_device.connections == {
            (dr.CONNECTION_NETWORK_MAC, "02:00:00:00:01:01")
        }
        assert "for primary Firewalla device" not in caplog.text


def _ap_asset_payload(assets: dict[str, object], **extra: object) -> dict[str, object]:
    """Return an init payload with authoritative APC assets plus extras."""
    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {"apc": {"assets": assets}},
    }
    payload.update(extra)
    return payload


async def test_ap_devices_prune_only_ap_family(
    hass: HomeAssistant,
) -> None:
    """Setup prune removes only retired AP devices, never other families."""
    foreign_entry = MockConfigEntry(domain="upnp", unique_id="foreign-upnp")
    foreign_entry.add_to_hass(hass)
    device_registry = dr.async_get(hass)
    foreign_device = device_registry.async_get_or_create(
        config_entry_id=foreign_entry.entry_id,
        identifiers={("upnp", "wan-gateway")},
        connections={(dr.CONNECTION_NETWORK_MAC, "02:00:00:00:cc:01")},
    )
    entry = _device_setup_entry(
        hass,
        _mock_snapshot(),
        options={CONF_DEVICE_TRACKERS: ["AA:BB:CC:DD:EE:FF"]},
    )
    stale_ap = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "license-123_ap_02:00:00:00:09:09")},
        name="Retired AP",
    )
    payload = _ap_asset_payload(
        {
            "02:00:00:00:01:01": {
                "model": "fwap-D",
                "sysConfig": {"name": "Lab AP"},
            }
        }
    )
    await _async_setup_device_entry(
        hass, entry, AsyncMock(return_value=payload), _mock_snapshot()
    )

    manager = entry.runtime_data.integration_manager
    assert (
        async_get_entry_device(
            device_registry,
            manager.build_ap_device_identifier("02:00:00:00:01:01"),
            entry.entry_id,
        )
        is not None
    )
    # The stale AP device was sole-entry, so it is gone on both models:
    # single-entry deletes it, legacy deletes it with its last entry.
    assert device_registry.async_get(stale_ap.id) is None
    # The selected tracked-client device is created by its own reconciler
    # and survives the AP prune loop.
    tracked_device = async_get_entry_device(
        device_registry,
        manager.build_tracked_client_device_identifier("AA:BB:CC:DD:EE:FF"),
        entry.entry_id,
    )
    assert tracked_device is not None
    assert device_registry.async_get(foreign_device.id) is not None
    # The surviving AP device carries its asset MAC on the single-entry
    # model without touching any other device.
    ap_device = async_get_entry_device(
        device_registry,
        manager.build_ap_device_identifier("02:00:00:00:01:01"),
        entry.entry_id,
    )
    assert ap_device is not None
    # The AP's own asset MAC joins through the guarded path on both models;
    # only primary port MACs are single-entry-gated.
    assert ap_device.connections == {(dr.CONNECTION_NETWORK_MAC, "02:00:00:00:01:01")}


async def test_tracked_client_prune_keeps_ap_and_foreign_devices(
    hass: HomeAssistant,
) -> None:
    """Deselecting a tracker removes only its client device, linked to parent."""
    foreign_entry = MockConfigEntry(domain="upnp", unique_id="foreign-upnp")
    foreign_entry.add_to_hass(hass)
    device_registry = dr.async_get(hass)
    foreign_device = device_registry.async_get_or_create(
        config_entry_id=foreign_entry.entry_id,
        identifiers={("upnp", "wan-gateway")},
    )
    tracked_mac = "AA:BB:CC:DD:EE:FF"
    snapshot = FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.0.2.1",
            group_name="Firewalla",
            device_name=None,
            model="gold",
            serial_number="serial-123",
            software_version="1.0.0",
        ),
        appliance_runtime=FirewallaApplianceRuntimeInput(),
        policy_rules=(),
        exception_rule_count=0,
        hosts=(
            FirewallaHostRuntime(
                mac=tracked_mac,
                host_name="Kaden Phone",
                ip_address="192.0.2.25",
                group_name=None,
                network_name=None,
                connection_type=None,
                last_active=None,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
            ),
        ),
    )
    entry = _device_setup_entry(
        hass,
        snapshot,
        options={CONF_DEVICE_TRACKERS: [tracked_mac]},
    )
    payload = _ap_asset_payload(
        {
            "02:00:00:00:01:01": {
                "model": "fwap-D",
                "sysConfig": {"name": "Lab AP"},
            }
        }
    )
    await _async_setup_device_entry(
        hass, entry, AsyncMock(return_value=payload), snapshot
    )

    manager = entry.runtime_data.integration_manager
    router_device = async_get_entry_device(
        device_registry, (DOMAIN, "license-123"), entry.entry_id
    )
    assert router_device is not None
    client_identifier = manager.build_tracked_client_device_identifier(tracked_mac)
    tracked_device = async_get_entry_device(
        device_registry, client_identifier, entry.entry_id
    )
    assert tracked_device is not None
    # The tracked device stays parented through the versioned helper kwargs
    # (HA resolves the legacy via_device input to a via_device_id link).
    assert tracked_device.via_device_id == router_device.id
    ap_device = async_get_entry_device(
        device_registry,
        manager.build_ap_device_identifier("02:00:00:00:01:01"),
        entry.entry_id,
    )
    assert ap_device is not None

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        hass.config_entries.async_update_entry(
            entry, options={CONF_DEVICE_TRACKERS: []}
        )
        await hass.async_block_till_done()

    # The deselected tracked device was sole-entry, so it is gone on both
    # models; the AP, primary and foreign devices all survive.
    assert device_registry.async_get(tracked_device.id) is None
    assert device_registry.async_get(ap_device.id) is not None
    assert device_registry.async_get(router_device.id) is not None
    assert device_registry.async_get(foreign_device.id) is not None


async def test_per_poll_refresh_updates_ap_devices_without_prune(
    hass: HomeAssistant,
) -> None:
    """Successful polls add and rename AP devices but never prune them."""
    entry = _device_setup_entry(hass, _mock_snapshot())
    setup_payload = _ap_asset_payload(
        {
            "02:00:00:00:01:01": {
                "model": "fwap-D",
                "sysConfig": {"name": "Lab AP"},
            }
        }
    )
    await _async_setup_device_entry(
        hass, entry, AsyncMock(return_value=setup_payload), _mock_snapshot()
    )
    manager = entry.runtime_data.integration_manager
    device_registry = dr.async_get(hass)
    lab_device = async_get_entry_device(
        device_registry,
        manager.build_ap_device_identifier("02:00:00:00:01:01"),
        entry.entry_id,
    )
    assert lab_device is not None
    assert lab_device.name == "Lab AP"

    renamed_payload = _ap_asset_payload(
        {
            "02:00:00:00:01:01": {
                "model": "fwap-D",
                "sysConfig": {"name": "Lab AP Renamed"},
            },
            "02:00:00:00:02:02": {
                "model": "fwap-D",
                "sysConfig": {"name": "Garage AP"},
            },
        }
    )
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=renamed_payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        await manager.coordinator.async_refresh()
        await hass.async_block_till_done()
        assert manager.coordinator.last_update_success is True

    lab_device = async_get_entry_device(
        device_registry,
        manager.build_ap_device_identifier("02:00:00:00:01:01"),
        entry.entry_id,
    )
    assert lab_device is not None
    assert lab_device.name == "Lab AP Renamed"
    assert (
        async_get_entry_device(
            device_registry,
            manager.build_ap_device_identifier("02:00:00:00:02:02"),
            entry.entry_id,
        )
        is not None
    )

    retired_payload = _ap_asset_payload(
        {
            "02:00:00:00:02:02": {
                "model": "fwap-D",
                "sysConfig": {"name": "Garage AP"},
            }
        }
    )
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=retired_payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        await manager.coordinator.async_refresh()
        await hass.async_block_till_done()
        assert manager.coordinator.last_update_success is True

    # The retired AP is authoritative-absent but per-poll cleanup never
    # prunes: the device survives until a setup-time reconcile runs.
    assert (
        async_get_entry_device(
            device_registry,
            manager.build_ap_device_identifier("02:00:00:00:01:01"),
            entry.entry_id,
        )
        is not None
    )


async def _setup_entry_for_reconcile_tests(hass: HomeAssistant) -> MockConfigEntry:
    """Set up one entry with a representative payload for reconcile tests."""
    entry = _device_setup_entry(hass, _mock_snapshot())
    await _async_setup_device_entry(
        hass,
        entry,
        AsyncMock(return_value=_mock_runtime_payload()),
        _mock_snapshot(),
    )
    return entry


async def test_coordinator_reconcile_failure_warns_once_then_recovers(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """One registry fault warns once; recovery logs cleanly and resets."""
    entry = await _setup_entry_for_reconcile_tests(hass)
    runtime_data = entry.runtime_data
    caplog.set_level(logging.DEBUG, logger="custom_components.firewalla_local.const")
    refresh = AsyncMock(return_value=_mock_runtime_payload())

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=refresh,
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
        patch.object(
            runtime_data.integration_manager,
            "async_reconcile_ap_devices",
            side_effect=RuntimeError("registry boom"),
        ),
    ):
        await runtime_data.coordinator.async_refresh()
        assert runtime_data.coordinator.last_update_success is True
        await runtime_data.coordinator.async_refresh()
        assert runtime_data.coordinator.last_update_success is True

    streak = [
        record
        for record in caplog.records
        if "reconciling Firewalla devices" in record.message
    ]
    assert len(streak) == 2
    assert streak[0].levelno == logging.WARNING
    assert streak[0].exc_info is None
    assert "RuntimeError" in streak[0].message
    assert "registry boom" not in streak[0].message
    assert streak[1].levelno == logging.DEBUG
    assert streak[1].exc_info is None
    for record in streak:
        assert "02:00" not in record.message
        assert "192.168" not in record.message
        assert "Kaden" not in record.message
        assert entry.entry_id not in record.message

    # A successful reconcile resets the streak and logs recovery once.
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        await runtime_data.coordinator.async_refresh()
        assert runtime_data.coordinator.last_update_success is True
    assert "device reconciliation recovered" in caplog.text

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_mock_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
        patch.object(
            runtime_data.integration_manager,
            "async_reconcile_ap_devices",
            side_effect=RuntimeError("registry boom again"),
        ),
    ):
        await runtime_data.coordinator.async_refresh()
        assert runtime_data.coordinator.last_update_success is True

    warnings = [
        record
        for record in caplog.records
        if "reconciling Firewalla devices" in record.message
        and record.levelno == logging.WARNING
    ]
    assert len(warnings) == 2


async def test_coordinator_reconcile_does_not_swallow_transport_errors(
    hass: HomeAssistant,
) -> None:
    """Transport and auth errors propagate out of the reconcile wrapper."""
    entry = await _setup_entry_for_reconcile_tests(hass)
    coordinator = entry.runtime_data.coordinator
    errors = [
        FirewallaAuthError("bad credentials"),
        FirewallaLocalRuntimeNotReadyError("HTTP 412"),
        FirewallaApiError("boom"),
        ConfigEntryAuthFailed("reauth"),
        UpdateFailed("failed"),
    ]
    for error in errors:
        with pytest.raises(type(error)):
            coordinator._reconcile_devices_safely(Mock(side_effect=error))
    assert coordinator._reconcile_error_logged is False


async def test_coordinator_reconcile_without_managers_succeeds(
    hass: HomeAssistant,
) -> None:
    """A refresh with detached managers skips reconciliation cleanly."""
    entry = await _setup_entry_for_reconcile_tests(hass)
    coordinator = entry.runtime_data.coordinator
    wireless_manager = coordinator.wireless_manager
    integration_manager = coordinator.integration_manager
    coordinator.wireless_manager = None
    coordinator.integration_manager = None
    try:
        with (
            patch(
                "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
                new=AsyncMock(return_value=_mock_runtime_payload()),
            ),
            patch(
                "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
                return_value=_mock_snapshot(),
            ),
        ):
            await coordinator.async_refresh()
            assert coordinator.last_update_success is True
    finally:
        coordinator.wireless_manager = wireless_manager
        coordinator.integration_manager = integration_manager


async def test_coordinator_primary_macs_path_without_wireless_manager(
    hass: HomeAssistant,
) -> None:
    """Without a wireless manager the primary-MAC path is contained too."""
    entry = await _setup_entry_for_reconcile_tests(hass)
    runtime_data = entry.runtime_data
    wireless_manager = runtime_data.coordinator.wireless_manager
    runtime_data.coordinator.wireless_manager = None
    try:
        with (
            patch(
                "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
                new=AsyncMock(return_value=_mock_runtime_payload()),
            ),
            patch(
                "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
                return_value=_mock_snapshot(),
            ),
            patch.object(
                runtime_data.integration_manager,
                "async_reconcile_primary_device_macs",
                side_effect=RuntimeError("registry boom"),
            ),
        ):
            await runtime_data.coordinator.async_refresh()
            assert runtime_data.coordinator.last_update_success is True
            assert runtime_data.coordinator.data is not None
    finally:
        runtime_data.coordinator.wireless_manager = wireless_manager


async def test_reconcile_after_unload_does_not_raise(
    hass: HomeAssistant,
) -> None:
    """Direct reconciles stay safe after the entry unloads."""
    entry = await _setup_entry_for_reconcile_tests(hass)
    manager = entry.runtime_data.integration_manager
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    manager.async_reconcile_primary_device_macs()
    manager.async_reconcile_ap_devices((), prune=False)
    manager.async_reconcile_ap_devices((), prune=True)


async def test_coordinator_refresh_auth_error_reauths_immediately(
    hass: HomeAssistant,
) -> None:
    """An ordinary auth error during refresh reauthenticates at once."""
    entry = await _setup_entry_for_reconcile_tests(hass)
    coordinator = entry.runtime_data.coordinator
    with (
        patch.object(
            coordinator.client,
            "async_get_runtime_init_payload",
            AsyncMock(side_effect=FirewallaAuthError("bad credentials")),
        ),
        patch.object(
            coordinator.client,
            "build_runtime_snapshot",
            return_value=_mock_snapshot(),
        ),
    ):
        await coordinator.async_refresh()
        await hass.async_block_till_done()

    assert isinstance(coordinator.last_exception, ConfigEntryAuthFailed)
    reauth_flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"]["source"] for flow in reauth_flows] == [SOURCE_REAUTH]


async def test_setup_retries_stay_retry_until_rejection_threshold(
    hass: HomeAssistant,
) -> None:
    """Repeated 412 setup retries wait for the 15-minute reauth threshold."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Firewalla (192.168.200.1)",
        data={
            CONF_LICENSE: "license-123",
            CONF_HOST: "192.168.200.1",
            CONF_GID: "gid-123",
            CONF_EID: "eid-123",
            CONF_AID: "aid-123",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
    )
    entry.add_to_hass(hass)
    rejection = FirewallaLocalRuntimeNotReadyError(
        "Firewalla local runtime did not accept the pairing credentials: "
        'HTTP 412: {"error":{}}'
    )
    rejection_started = datetime(2026, 12, 1, tzinfo=UTC)
    clock = {"now": rejection_started}

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(side_effect=rejection),
        ),
        patch(
            "custom_components.firewalla_local.coordinator.dt_util.utcnow",
            side_effect=lambda: clock["now"],
        ),
    ):
        assert not await hass.config_entries.async_setup(entry.entry_id)
        assert entry.state is ConfigEntryState.SETUP_RETRY

        for minutes in (5, 10, 14):
            clock["now"] = rejection_started + timedelta(minutes=minutes)
            await entry.async_setup_locked(hass)
            await hass.async_block_till_done()
            assert entry.state is ConfigEntryState.SETUP_RETRY
        assert hass.config_entries.flow.async_progress_by_handler(DOMAIN) == []

        clock["now"] = rejection_started + timedelta(minutes=15)
        await entry.async_setup_locked(hass)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.SETUP_ERROR
    reauth_flows = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    assert [flow["context"]["source"] for flow in reauth_flows] == [SOURCE_REAUTH]
