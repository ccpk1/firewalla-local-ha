"""Tests for the Firewalla Local device tracker platform."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_HOME, STATE_NOT_HOME, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_registry import (
    RegistryEntryDisabler,
    RegistryEntryHider,
)
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    mock_restore_cache_with_extra_data,
)

from custom_components.firewalla_local.const import (
    ATTR_DETAILS_TRUNCATED,
    ATTR_DEVICE_TRACKER_ACCESS_POINT,
    ATTR_DEVICE_TRACKER_AP_MAC,
    ATTR_DEVICE_TRACKER_BAND,
    ATTR_DEVICE_TRACKER_BSSID,
    ATTR_DEVICE_TRACKER_IS_WIRED,
    ATTR_DEVICE_TRACKER_SSID,
    ATTR_DEVICE_TRACKER_SWITCH_MAC,
    ATTR_DEVICE_TRACKER_SWITCH_PORT,
    ATTR_INTEGRATION,
    ATTR_PURPOSE,
    ATTR_SWITCH_NAME,
    ATTR_WATCHED_DEVICE_CONNECTION_TYPE,
    ATTR_WATCHED_DEVICE_HOST_GROUP,
    ATTR_WATCHED_DEVICE_IP_ADDRESS,
    ATTR_WATCHED_DEVICE_LAST_ACTIVE,
    ATTR_WATCHED_DEVICE_LAST_ACTIVE_TIMESTAMP,
    ATTR_WATCHED_DEVICE_NETWORK_NAME,
    CONF_AID,
    CONF_DEVICE_TRACKER_AWAY_WINDOW,
    CONF_DEVICE_TRACKERS,
    CONF_EID,
    CONF_GID,
    CONF_HOST,
    CONF_LICENSE,
    CONF_SYMMETRIC_KEY,
    CONF_WIFI_CLIENT_TRACKERS,
    CONF_WIRED_CLIENT_TRACKERS,
    DOMAIN,
    MANUFACTURER,
    TRANS_KEY_PURPOSE_DEVICE_TRACKER_PRESENCE,
)
from custom_components.firewalla_local.device_tracker import FirewallaDeviceTracker
from custom_components.firewalla_local.helpers.attribute_budget import measure_bytes
from custom_components.firewalla_local.helpers.device_registry import (
    async_get_entry_device,
)
from custom_components.firewalla_local.models import (
    FirewallaApplianceIdentityInput,
    FirewallaApplianceRuntimeInput,
    FirewallaHostRuntime,
    FirewallaRuntimeSnapshot,
)

_PATCHED_NOW = datetime(2026, 3, 22, 17, 10, tzinfo=UTC)


def _device_tracker_registry_entry(hass: HomeAssistant, entry_id: str):
    """Return the single device-tracker registry entry for one config entry."""
    return next(
        entity_entry
        for entity_entry in er.async_entries_for_config_entry(
            er.async_get(hass), entry_id
        )
        if entity_entry.domain == "device_tracker"
    )


def _tracked_client_device(
    hass: HomeAssistant, entry, mac: str
) -> dr.DeviceEntry | None:
    """Return the tracked-client device for one selected MAC."""
    return async_get_entry_device(
        dr.async_get(hass),
        entry.runtime_data.integration_manager.build_tracked_client_device_identifier(
            mac
        ),
        entry.entry_id,
    )


def _device_tracker_state_for_unique_suffix(hass: HomeAssistant, unique_suffix: str):
    """Return the device-tracker state matching one unique-ID suffix."""
    entity_entry = next(
        entry
        for entry in er.async_get(hass).entities.values()
        if entry.domain == "device_tracker" and entry.unique_id.endswith(unique_suffix)
    )
    state = hass.states.get(entity_entry.entity_id)
    assert state is not None
    return state


def _runtime_payload() -> dict[str, object]:
    """Return a minimal init payload for setup tests."""
    return {"policyRules": []}


def _snapshot_with_hosts(*hosts: FirewallaHostRuntime) -> FirewallaRuntimeSnapshot:
    """Return a runtime snapshot with the requested hosts."""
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
        policy_rules=(),
        exception_rule_count=0,
        hosts=hosts,
    )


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


async def test_device_tracker_exposes_state_and_attributes(
    hass: HomeAssistant,
) -> None:
    """Test a selected host becomes a router-backed device tracker."""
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

    snapshot = _snapshot_with_hosts(
        FirewallaHostRuntime(
            mac="AA:BB:CC:DD:EE:FF",
            host_name="Kaden Phone",
            dns_hostname="kaden-phone",
            ip_address="192.168.200.25",
            group_name="KADEN",
            network_name="VLAN10 CORE",
            connection_type="phone",
            last_active=1774285600.0,
            download_bytes=1234,
            upload_bytes=5678,
            stale=False,
        )
    )

    with (
        patch(
            "custom_components.firewalla_local.managers.host_manager.dt_util.utcnow",
            return_value=_PATCHED_NOW,
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    tracker_state = _device_tracker_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:FF_device_tracker"
    )
    tracker_entry = _device_tracker_registry_entry(hass, entry.entry_id)
    client_device = _tracked_client_device(hass, entry, "AA:BB:CC:DD:EE:FF")
    router_device = async_get_entry_device(
        dr.async_get(hass), (DOMAIN, "license-123"), entry.entry_id
    )

    assert client_device is not None
    assert router_device is not None
    assert tracker_entry.device_id == client_device.id
    assert client_device.name == "Kaden Phone"
    assert client_device.via_device_id == router_device.id
    assert tracker_state.name is not None
    # Assert the entity's own name: newer Core composes the device name into the
    # state name and 2025.10 does not, so the composed value is not portable.
    assert tracker_entry.original_name == "Presence"
    assert tracker_entry.entity_id == "device_tracker.presence"
    assert tracker_state.state == STATE_HOME
    assert (
        tracker_state.attributes[ATTR_PURPOSE]
        == TRANS_KEY_PURPOSE_DEVICE_TRACKER_PRESENCE
    )
    assert tracker_state.attributes[ATTR_INTEGRATION] == DOMAIN
    assert tracker_state.attributes[ATTR_WATCHED_DEVICE_IP_ADDRESS] == "192.168.200.25"
    assert tracker_state.attributes[ATTR_WATCHED_DEVICE_HOST_GROUP] == "KADEN"
    assert tracker_state.attributes[ATTR_WATCHED_DEVICE_NETWORK_NAME] == "VLAN10 CORE"
    assert tracker_state.attributes[ATTR_WATCHED_DEVICE_CONNECTION_TYPE] == "phone"
    assert (
        tracker_state.attributes[ATTR_WATCHED_DEVICE_LAST_ACTIVE]
        == datetime.fromtimestamp(1774285600.0, UTC).isoformat()
    )
    assert (
        tracker_state.attributes[ATTR_WATCHED_DEVICE_LAST_ACTIVE_TIMESTAMP]
        == 1774285600.0
    )
    assert tracker_state.attributes["source_type"] == "router"


async def test_device_tracker_group_attribute_shows_the_user_for_a_legacy_tag(
    hass: HomeAssistant,
) -> None:
    """A device in a legacy human-named backing tag reports the user's name.

    The device tracker reads the same `host.group_name` as the watched-device
    sensor, so it carries the same guarantee: a user created before Firewalla's
    current user model has a backing tag named with a human-readable label, and
    that label must never render. The name comes from the tag's `affiliatedTag`
    linkage, not the tag's name.
    """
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
            CONF_DEVICE_TRACKERS: ["0C:85:E1:B0:1D:1C"],
            CONF_DEVICE_TRACKER_AWAY_WINDOW: 15,
        },
    )
    entry.add_to_hass(hass)

    raw_payload: dict[str, object] = {
        "hosts": [
            {
                "mac": "0C:85:E1:B0:1D:1C",
                "name": "Kaden Phone",
                "ip": "192.168.200.25",
                "tags": ["31"],
            }
        ],
        "tags": {
            "31": {"name": "KADEN's Devices", "policy": {"userTags": ["32"]}},
        },
        "userTags": {"32": {"name": "KADENS_DEVICES", "affiliatedTag": "31"}},
        "policyRules": [],
    }

    with (
        patch(
            "custom_components.firewalla_local.managers.host_manager.dt_util.utcnow",
            return_value=_PATCHED_NOW,
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient."
            "async_get_runtime_init_payload",
            new=AsyncMock(return_value=raw_payload),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    tracker_state = _device_tracker_state_for_unique_suffix(
        hass, "_0C:85:E1:B0:1D:1C_device_tracker"
    )

    assert tracker_state.attributes[ATTR_WATCHED_DEVICE_HOST_GROUP] == "KADENS_DEVICES"
    assert tracker_state.attributes[ATTR_WATCHED_DEVICE_HOST_GROUP] != (
        "KADEN's Devices"
    )


async def test_device_tracker_is_unavailable_when_host_missing(
    hass: HomeAssistant,
) -> None:
    """Test a configured device tracker remains unavailable when its host is absent."""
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

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    tracker_state = _device_tracker_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:FF_device_tracker"
    )
    client_device = _tracked_client_device(hass, entry, "AA:BB:CC:DD:EE:FF")
    tracker_entry = _device_tracker_registry_entry(hass, entry.entry_id)

    assert client_device is not None
    assert client_device.name == "Client aa:bb:cc:dd:ee:ff"
    assert tracker_state.name is not None
    assert tracker_entry.original_name == "Presence"
    assert tracker_state.state == STATE_UNAVAILABLE


async def test_device_tracker_uses_recent_activity_window(
    hass: HomeAssistant,
) -> None:
    """Test device-tracker state uses its own away window from current time."""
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

    snapshot = _snapshot_with_hosts(
        FirewallaHostRuntime(
            mac="AA:BB:CC:DD:EE:FF",
            host_name="Older device",
            ip_address="192.168.200.25",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=9_000.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="AA:BB:CC:DD:EE:01",
            host_name="Recent device",
            ip_address="192.168.200.26",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=10_000.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
    )

    with (
        patch(
            "custom_components.firewalla_local.managers.host_manager.dt_util.utcnow",
            return_value=datetime.fromtimestamp(10_000.0, UTC),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    tracker_state = _device_tracker_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:FF_device_tracker"
    )

    assert tracker_state.state == STATE_NOT_HOME


async def test_device_tracker_device_name_follows_host_rename(
    hass: HomeAssistant,
) -> None:
    """Test the device name follows Firewalla renames while the entity stays stable."""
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

    initial_snapshot = _snapshot_with_hosts(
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
        )
    )
    renamed_snapshot = _snapshot_with_hosts(
        FirewallaHostRuntime(
            mac="AA:BB:CC:DD:EE:FF",
            host_name="Kaden Pixel",
            ip_address="192.168.200.25",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=None,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        )
    )

    with (
        patch(
            "custom_components.firewalla_local.managers.host_manager.dt_util.utcnow",
            return_value=_PATCHED_NOW,
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            side_effect=[initial_snapshot, renamed_snapshot],
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        tracker_entry = _device_tracker_registry_entry(hass, entry.entry_id)
        client_device = _tracked_client_device(hass, entry, "AA:BB:CC:DD:EE:FF")

        initial_state = hass.states.get(tracker_entry.entity_id)
        assert initial_state is not None
        assert initial_state.name is not None
        assert tracker_entry.original_name == "Presence"
        assert client_device is not None
        assert client_device.name == "Kaden Phone"

        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

    renamed_state = hass.states.get(tracker_entry.entity_id)
    renamed_device = _tracked_client_device(hass, entry, "AA:BB:CC:DD:EE:FF")
    assert renamed_state is not None
    assert renamed_state.name is not None
    # The device name follows Firewalla (source of record), but the entity
    # name and ID stay stable until the user manually regenerates them.
    assert tracker_entry.original_name == "Presence"
    assert renamed_device is not None
    assert renamed_device.name == "Kaden Pixel"


async def test_device_tracker_unique_ids_are_entry_scoped(
    hass: HomeAssistant,
) -> None:
    """Test two entries can track the same MAC without unique-ID collisions."""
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
        options={
            CONF_DEVICE_TRACKERS: ["AA:BB:CC:DD:EE:FF"],
            CONF_DEVICE_TRACKER_AWAY_WINDOW: 15,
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
        options={CONF_DEVICE_TRACKERS: ["AA:BB:CC:DD:EE:FF"]},
    )
    first_entry.add_to_hass(hass)
    second_entry.add_to_hass(hass)

    host = FirewallaHostRuntime(
        mac="AA:BB:CC:DD:EE:FF",
        host_name="Kaden Phone",
        ip_address="192.168.200.25",
        group_name=None,
        network_name=None,
        connection_type=None,
        last_active=None,
        download_bytes=None,
        upload_bytes=None,
        stale=True,
    )

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            side_effect=(_snapshot_with_hosts(host), _snapshot_with_hosts(host)),
        ),
    ):
        assert await hass.config_entries.async_setup(first_entry.entry_id)
        if second_entry.state is ConfigEntryState.NOT_LOADED:
            assert await hass.config_entries.async_setup(second_entry.entry_id)
        await hass.async_block_till_done()

    registry = er.async_get(hass)
    tracker_entries = [
        entity_entry
        for entity_entry in (
            er.async_entries_for_config_entry(registry, first_entry.entry_id)
            + er.async_entries_for_config_entry(registry, second_entry.entry_id)
        )
        if entity_entry.entity_id.startswith("device_tracker.")
    ]
    device_registry = dr.async_get(hass)
    first_client_device = _tracked_client_device(hass, first_entry, "AA:BB:CC:DD:EE:FF")
    second_client_device = _tracked_client_device(
        hass, second_entry, "AA:BB:CC:DD:EE:FF"
    )
    first_router_device = async_get_entry_device(
        device_registry, (DOMAIN, "license-123"), first_entry.entry_id
    )
    second_router_device = async_get_entry_device(
        device_registry, (DOMAIN, "license-456"), second_entry.entry_id
    )

    assert len(tracker_entries) == 2
    assert len({entity_entry.unique_id for entity_entry in tracker_entries}) == 2
    assert first_client_device is not None
    assert second_client_device is not None
    assert first_router_device is not None
    assert second_router_device is not None
    assert first_client_device.id != second_client_device.id
    assert first_client_device.via_device_id == first_router_device.id
    assert second_client_device.via_device_id == second_router_device.id
    assert {
        hass.states.get(entity_entry.entity_id).state
        for entity_entry in tracker_entries
    } == {STATE_NOT_HOME}


async def test_device_tracker_reenables_integration_disabled_entity(
    hass: HomeAssistant,
) -> None:
    """Test a previously integration-disabled tracker entity is re-enabled."""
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

    entity_registry = er.async_get(hass)
    entity_registry.async_get_or_create(
        "device_tracker",
        DOMAIN,
        f"{entry.entry_id}_AA:BB:CC:DD:EE:FF_device_tracker",
        config_entry=entry,
        disabled_by=RegistryEntryDisabler.INTEGRATION,
    )

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    tracker_entry = _device_tracker_registry_entry(hass, entry.entry_id)
    assert tracker_entry.disabled_by is None
    assert tracker_entry.entity_id.startswith("device_tracker.")


async def test_tracked_client_device_removed_when_tracker_deselected(
    hass: HomeAssistant,
) -> None:
    """Test the tracked-client device is removed when its MAC is deselected."""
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

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    integration_manager = entry.runtime_data.integration_manager
    primary_identifier = integration_manager.build_primary_device_identifier()
    entity_registry = er.async_get(hass)
    tracker_entry = _device_tracker_registry_entry(hass, entry.entry_id)
    assert _tracked_client_device(hass, entry, "AA:BB:CC:DD:EE:FF") is not None

    integration_manager.async_reconcile_tracked_client_devices((), ())
    await hass.async_block_till_done()

    assert _tracked_client_device(hass, entry, "AA:BB:CC:DD:EE:FF") is None
    assert (
        async_get_entry_device(dr.async_get(hass), primary_identifier, entry.entry_id)
        is not None
    )
    assert entity_registry.async_get(tracker_entry.entity_id) is None


async def test_device_tracker_declares_tracked_client_device_info(
    hass: HomeAssistant,
) -> None:
    """Test the tracker declares the tracked-client device info with its MAC."""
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

    host = FirewallaHostRuntime(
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
    )

    with (
        patch(
            "custom_components.firewalla_local.managers.host_manager.dt_util.utcnow",
            return_value=_PATCHED_NOW,
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(host),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    integration_manager = entry.runtime_data.integration_manager
    expected_device_info = dr.DeviceInfo(
        identifiers={
            integration_manager.build_tracked_client_device_identifier(
                "AA:BB:CC:DD:EE:FF"
            )
        },
        connections={(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:ff")},
        manufacturer=MANUFACTURER,
        model="Tracked client",
        name="Kaden Phone",
        serial_number="aa:bb:cc:dd:ee:ff",
    )
    assert (
        integration_manager.build_tracked_client_device_info("AA:BB:CC:DD:EE:FF", host)
        == expected_device_info
    )

    tracker = FirewallaDeviceTracker(entry, "AA:BB:CC:DD:EE:FF")
    assert tracker._attr_device_info == expected_device_info


async def test_mac_only_and_foreign_devices_survive_tracked_prune(
    hass: HomeAssistant,
) -> None:
    """Tracked-client pruning never touches MAC-only, AP or foreign devices."""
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
        },
    )
    entry.add_to_hass(hass)
    device_registry = dr.async_get(hass)
    mac_only = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, "02:00:00:00:aa:01")},
        name="MAC Only",
    )
    ap_device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "license-123_ap_02:00:00:00:01:01")},
        name="Lab AP",
    )
    foreign_entry = MockConfigEntry(domain="upnp", unique_id="foreign-upnp")
    foreign_entry.add_to_hass(hass)
    foreign_device = device_registry.async_get_or_create(
        config_entry_id=foreign_entry.entry_id,
        identifiers={("upnp", "wan-gateway")},
    )

    snapshot = _snapshot_with_hosts(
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
        _box_host(),
    )
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert _tracked_client_device(hass, entry, "AA:BB:CC:DD:EE:FF") is not None
    # Devices outside the tracked-client family survive its prune loop even
    # though none of them carry an expected tracked identifier.
    assert device_registry.async_get(mac_only.id) is not None
    assert device_registry.async_get(ap_device.id) is not None
    assert device_registry.async_get(foreign_device.id) is not None

    # The tracked device itself links to the primary via the parent helper.
    router_device = async_get_entry_device(
        dr.async_get(hass), (DOMAIN, "license-123"), entry.entry_id
    )
    tracked = _tracked_client_device(hass, entry, "AA:BB:CC:DD:EE:FF")
    assert router_device is not None
    assert tracked is not None
    assert tracked.via_device_id == router_device.id


async def test_selected_tracker_wifi_and_wired_topology_attributes(
    hass: HomeAssistant,
) -> None:
    """Picked trackers publish Wi-Fi or wired topology attributes with precedence."""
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
            CONF_DEVICE_TRACKERS: [
                "AA:BB:CC:DD:EE:01",
                "AA:BB:CC:DD:EE:02",
                "AA:BB:CC:DD:EE:03",
                "AA:BB:CC:DD:EE:04",
            ],
            CONF_DEVICE_TRACKER_AWAY_WINDOW: 15,
        },
    )
    entry.add_to_hass(hass)

    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Living Room AP"},
                    },
                    "02:00:00:00:02:01": {
                        "model": "fwsw-10",
                        "sysConfig": {"name": "Core Switch"},
                    },
                    "02:00:00:00:02:02": {
                        "model": "fwsw-10",
                    },
                }
            }
        },
        "hosts": [
            {
                "mac": "AA:BB:CC:DD:EE:01",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "bssid": "02:00:00:00:01:0a",
                    "ssid": "HomeWiFi",
                    "band": "5g",
                },
            },
            {
                # staInfo pointing at a switch is not a Wi-Fi match.
                "mac": "AA:BB:CC:DD:EE:04",
                "staInfo": {
                    "assetUID": "02:00:00:00:02:01",
                    "bssid": "02:00:00:00:02:0a",
                    "ssid": "Ignored",
                    "band": "5g",
                },
            },
        ],
        "switchTopology": {
            "info": {
                "tree": [
                    {
                        "type": "switch",
                        "mac": "02:00:00:00:02:01",
                        "name": "Core Switch",
                        "children": [
                            {
                                # Both Wi-Fi and wired present: Wi-Fi wins.
                                "type": "device",
                                "mac": "AA:BB:CC:DD:EE:01",
                                "connectionType": "wired",
                                "parent_port": "3",
                            },
                            {
                                "type": "device",
                                "mac": "AA:BB:CC:DD:EE:02",
                                "connectionType": "wired",
                                "parent_port": "5",
                            },
                        ],
                    },
                    {
                        "type": "switch",
                        "mac": "02:00:00:00:02:02",
                        "children": [
                            {
                                "type": "device",
                                "mac": "AA:BB:CC:DD:EE:03",
                                "connectionType": "wired",
                            }
                        ],
                    },
                ]
            }
        },
    }

    snapshot = _snapshot_with_hosts(
        FirewallaHostRuntime(
            mac="AA:BB:CC:DD:EE:01",
            host_name="Phone",
            ip_address="192.168.200.11",
            group_name=None,
            network_name=None,
            connection_type="phone",
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="AA:BB:CC:DD:EE:02",
            host_name="Desktop",
            ip_address="192.168.200.12",
            group_name=None,
            network_name=None,
            connection_type="desktop",
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="AA:BB:CC:DD:EE:03",
            host_name="Printer",
            ip_address="192.168.200.13",
            group_name=None,
            network_name=None,
            connection_type="printer",
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="AA:BB:CC:DD:EE:04",
            host_name="Unmatched",
            ip_address="192.168.200.14",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
    )

    with (
        patch(
            "custom_components.firewalla_local.managers.host_manager.dt_util.utcnow",
            return_value=_PATCHED_NOW,
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    wifi_state = _device_tracker_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:01_device_tracker"
    )
    assert wifi_state.attributes[ATTR_DEVICE_TRACKER_AP_MAC] == "02:00:00:00:01:01"
    assert wifi_state.attributes[ATTR_DEVICE_TRACKER_BSSID] == "02:00:00:00:01:0a"
    assert wifi_state.attributes[ATTR_DEVICE_TRACKER_ACCESS_POINT] == "Living Room AP"
    assert wifi_state.attributes[ATTR_DEVICE_TRACKER_SSID] == "HomeWiFi"
    assert wifi_state.attributes[ATTR_DEVICE_TRACKER_BAND] == "5g"
    assert wifi_state.attributes[ATTR_DEVICE_TRACKER_IS_WIRED] is False
    assert ATTR_DEVICE_TRACKER_SWITCH_MAC not in wifi_state.attributes
    assert measure_bytes(dict(wifi_state.attributes)) < 12288

    wired_state = _device_tracker_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:02_device_tracker"
    )
    assert wired_state.attributes[ATTR_DEVICE_TRACKER_SWITCH_MAC] == "02:00:00:00:02:01"
    assert wired_state.attributes[ATTR_SWITCH_NAME] == "Core Switch"
    assert wired_state.attributes[ATTR_DEVICE_TRACKER_SWITCH_PORT] == 5
    assert wired_state.attributes[ATTR_DEVICE_TRACKER_IS_WIRED] is True
    assert ATTR_DEVICE_TRACKER_AP_MAC not in wired_state.attributes

    wired_minimal = _device_tracker_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:03_device_tracker"
    )
    assert (
        wired_minimal.attributes[ATTR_DEVICE_TRACKER_SWITCH_MAC] == "02:00:00:00:02:02"
    )
    assert ATTR_SWITCH_NAME not in wired_minimal.attributes
    assert ATTR_DEVICE_TRACKER_SWITCH_PORT not in wired_minimal.attributes
    assert wired_minimal.attributes[ATTR_DEVICE_TRACKER_IS_WIRED] is True

    unmatched = _device_tracker_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:04_device_tracker"
    )
    assert ATTR_DEVICE_TRACKER_IS_WIRED not in unmatched.attributes
    assert ATTR_DEVICE_TRACKER_AP_MAC not in unmatched.attributes
    assert ATTR_DEVICE_TRACKER_SWITCH_MAC not in unmatched.attributes


async def test_selected_tracker_bounds_overlong_topology_text(
    hass: HomeAssistant,
) -> None:
    """Overlong AP/SSID display strings are bounded to 128 UTF-8 bytes."""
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
        options={CONF_DEVICE_TRACKERS: ["AA:BB:CC:DD:EE:01"]},
    )
    entry.add_to_hass(hass)
    long_ssid = "S" * 200
    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {"assets": {"02:00:00:00:01:01": {"model": "fwap-D"}}}
        },
        "hosts": [
            {
                "mac": "AA:BB:CC:DD:EE:01",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "ssid": long_ssid,
                    "band": "6g",
                },
            }
        ],
    }
    snapshot = _snapshot_with_hosts(
        FirewallaHostRuntime(
            mac="AA:BB:CC:DD:EE:01",
            host_name="Laptop",
            ip_address="192.168.200.15",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        )
    )
    with (
        patch(
            "custom_components.firewalla_local.managers.host_manager.dt_util.utcnow",
            return_value=_PATCHED_NOW,
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = _device_tracker_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:01_device_tracker"
    )
    assert len(state.attributes[ATTR_DEVICE_TRACKER_SSID].encode("utf-8")) <= 128
    assert state.attributes[ATTR_DETAILS_TRUNCATED] is True
    assert measure_bytes(dict(state.attributes)) < 12288


async def test_auto_trackers_wifi_and_wired_lifecycle_restore_and_d17(
    hass: HomeAssistant,
) -> None:
    """Auto trackers honor defaults, hidden state, restore, D17, and orphan cleanup."""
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
            CONF_WIFI_CLIENT_TRACKERS: True,
            CONF_WIRED_CLIENT_TRACKERS: True,
            CONF_DEVICE_TRACKER_AWAY_WINDOW: 15,
        },
    )
    entry.add_to_hass(hass)

    # Pre-seed restore data:
    # - 02:00:00:00:11:01 (wired auto): explicit is_wired_auto=True
    # - 02:00:00:00:11:02 (wired auto): explicit False beats last is_wired=True
    # - 02:00:00:00:11:03 (wired auto): missing extra data, legacy fallback
    entity_registry = er.async_get(hass)
    for idx, mac in enumerate(
        ("02:00:00:00:11:01", "02:00:00:00:11:02", "02:00:00:00:11:03"), start=1
    ):
        entity_registry.async_get_or_create(
            "device_tracker",
            DOMAIN,
            f"{entry.entry_id}_{mac}_device_tracker",
            config_entry=entry,
            suggested_object_id=f"restored_wired_{idx}",
        )
    mock_restore_cache_with_extra_data(
        hass,
        [
            (
                State(
                    "device_tracker.restored_wired_1",
                    STATE_HOME,
                    {ATTR_DEVICE_TRACKER_IS_WIRED: False},
                ),
                {"is_wired_auto": True},
            ),
            (
                State(
                    "device_tracker.restored_wired_2",
                    STATE_HOME,
                    {ATTR_DEVICE_TRACKER_IS_WIRED: True},
                ),
                {"is_wired_auto": False},
            ),
            (
                State(
                    "device_tracker.restored_wired_3",
                    STATE_HOME,
                    {ATTR_DEVICE_TRACKER_IS_WIRED: True},
                ),
                None,
            ),
        ],
    )

    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Living Room AP"},
                    },
                    "02:00:00:00:02:01": {
                        "model": "fwsw-10",
                        "sysConfig": {"name": "Core Switch"},
                    },
                }
            }
        },
        "hosts": [
            {
                # Alternate MAC spelling (lowercase with dashes), matched Wi-Fi.
                "mac": "02-00-00-00-10-01",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "bssid": "02:00:00:00:01:0a",
                    "ssid": "HomeWiFi",
                    "band": "5g",
                },
            },
            {
                # Unknown AP assetUID -> not matched as Wi-Fi auto tracker.
                "mac": "02:00:00:00:10:99",
                "staInfo": {
                    "assetUID": "02:00:00:00:99:99",
                    "ssid": "UnknownAP",
                },
            },
        ],
        "switchTopology": {
            "info": {
                "tree": [
                    {
                        "type": "switch",
                        "mac": "02:00:00:00:02:01",
                        "name": "Core Switch",
                        "children": [
                            {
                                "type": "device",
                                "mac": "02:00:00:00:11:04",
                                "connectionType": "wired",
                                "parent_port": "4",
                            },
                            {
                                "type": "switch",
                                "mac": "02:00:00:00:02:02",
                                "child_port": "1",
                                "parent_port": "2",
                                "children": [
                                    {
                                        # Nested switch child; uplink port excluded.
                                        "type": "device",
                                        "mac": "02:00:00:00:11:05",
                                        "connectionType": "wired",
                                        "parent_port": "8",
                                    }
                                ],
                            },
                        ],
                    }
                ]
            }
        },
    }

    snapshot = _snapshot_with_hosts(
        FirewallaHostRuntime(
            mac="02:00:00:00:10:01",
            host_name="Auto Phone",
            dns_hostname="Auto Phone",
            ip_address="192.168.200.51",
            group_name=None,
            network_name=None,
            connection_type="phone",
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="02:00:00:00:11:01",
            host_name="Restored Wired 1",
            ip_address="192.168.200.61",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="02:00:00:00:11:02",
            host_name="Restored Wired 2",
            ip_address="192.168.200.62",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="02:00:00:00:11:03",
            host_name="Restored Wired 3",
            ip_address="192.168.200.63",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="02:00:00:00:11:04",
            host_name="Wired Direct",
            ip_address="192.168.200.64",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="02:00:00:00:11:05",
            host_name="Wired Nested",
            ip_address="192.168.200.65",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
    )

    with (
        patch(
            "custom_components.firewalla_local.managers.host_manager.dt_util.utcnow",
            return_value=_PATCHED_NOW,
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        # Unknown AP staInfo does not create an auto tracker.
        assert not any(
            e.unique_id.endswith("_02:00:00:00:10:99_device_tracker")
            for e in entity_registry.entities.values()
        )

        # Auto Wi-Fi tracker is enabled, hidden by default, translation-named.
        wifi_entry = next(
            e
            for e in entity_registry.entities.values()
            if e.unique_id.endswith("_02:00:00:00:10:01_device_tracker")
        )
        assert wifi_entry.disabled_by is None
        assert wifi_entry.hidden_by == RegistryEntryHider.INTEGRATION
        assert wifi_entry.translation_key == "auto_presence"
        # MAC-associated without creating a picked-client device.
        assert _tracked_client_device(hass, entry, "02:00:00:00:10:01") is None

        # Restore: 1=home, 2=not_home (explicit False), 3=home (legacy).
        assert hass.states.get("device_tracker.restored_wired_1").state == STATE_HOME
        assert (
            hass.states.get("device_tracker.restored_wired_2").state == STATE_NOT_HOME
        )
        assert hass.states.get("device_tracker.restored_wired_3").state == STATE_HOME

        # Unhide auto trackers and reload to verify their live states and names.
        for mac_suffix in ("10:01", "11:04", "11:05"):
            auto_e = next(
                e
                for e in entity_registry.entities.values()
                if e.unique_id.endswith(f"_02:00:00:00:{mac_suffix}_device_tracker")
            )
            entity_registry.async_update_entity(auto_e.entity_id, hidden_by=None)

        # Reloading does not duplicate listeners or devices.
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

        wifi_state = _device_tracker_state_for_unique_suffix(
            hass, "_02:00:00:00:10:01_device_tracker"
        )
        assert wifi_state.state == STATE_HOME
        assert wifi_state.name == "Auto Phone"
        assert wifi_state.attributes[ATTR_DEVICE_TRACKER_IS_WIRED] is False

        # Direct & nested wired auto trackers are created and home.
        wired_direct = _device_tracker_state_for_unique_suffix(
            hass, "_02:00:00:00:11:04_device_tracker"
        )
        assert wired_direct.state == STATE_HOME
        assert wired_direct.attributes[ATTR_DEVICE_TRACKER_IS_WIRED] is True
        assert wired_direct.attributes[ATTR_DEVICE_TRACKER_SWITCH_PORT] == 4

        wired_nested = _device_tracker_state_for_unique_suffix(
            hass, "_02:00:00:00:11:05_device_tracker"
        )
        assert wired_nested.state == STATE_HOME
        assert wired_nested.attributes[ATTR_DEVICE_TRACKER_IS_WIRED] is True
        assert wired_nested.attributes[ATTR_DEVICE_TRACKER_SWITCH_PORT] == 8

        tracker_entries = [
            e
            for e in er.async_entries_for_config_entry(entity_registry, entry.entry_id)
            if e.domain == "device_tracker"
        ]
        assert len({e.unique_id for e in tracker_entries}) == len(tracker_entries)

        # D17: disabling both options prunes unpicked entries & MAC devices.
        hass.config_entries.async_update_entry(
            entry,
            options={
                CONF_WIFI_CLIENT_TRACKERS: False,
                CONF_WIRED_CLIENT_TRACKERS: False,
                CONF_DEVICE_TRACKER_AWAY_WINDOW: 15,
            },
        )
        await hass.async_block_till_done()
        remaining_trackers = [
            e
            for e in er.async_entries_for_config_entry(entity_registry, entry.entry_id)
            if e.domain == "device_tracker"
        ]
        assert remaining_trackers == []


async def test_picked_tracker_promotion_and_mac_collision(
    hass: HomeAssistant,
) -> None:
    """Promoting an auto tracker keeps user choices; MAC clash omits link."""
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
            CONF_DEVICE_TRACKERS: ["02:00:00:00:01:01"],
        },
    )
    entry.add_to_hass(hass)
    entity_registry = er.async_get(hass)
    promoted_entry = entity_registry.async_get_or_create(
        "device_tracker",
        DOMAIN,
        f"{entry.entry_id}_02:00:00:00:01:01_device_tracker",
        config_entry=entry,
        hidden_by=RegistryEntryHider.USER,
        disabled_by=RegistryEntryDisabler.USER,
    )
    assert promoted_entry is not None

    # AP claims MAC 02:00:00:00:01:01; user also picked 02:00:00:00:01:01.
    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Office AP"},
                    }
                }
            }
        },
    }
    snapshot = _snapshot_with_hosts(
        FirewallaHostRuntime(
            mac="02:00:00:00:01:01",
            host_name="Colliding Client",
            ip_address="192.168.200.99",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        )
    )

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
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    # User hidden/disabled choices are preserved on promotion.
    reloaded = entity_registry.async_get(promoted_entry.entity_id)
    assert reloaded is not None
    assert reloaded.hidden_by == RegistryEntryHider.USER
    assert reloaded.disabled_by == RegistryEntryDisabler.USER

    # build_tracked_client_device_info omits connections when contested by AP.
    device_info = (
        entry.runtime_data.integration_manager.build_tracked_client_device_info(
            "02:00:00:00:01:01", snapshot.hosts[0]
        )
    )
    assert "connections" not in device_info


async def test_promoted_integration_hidden_tracker_unhides_and_claims_mac(
    hass: HomeAssistant,
) -> None:
    """Promoting an integration-hidden auto tracker clears hidden_by and claims MAC."""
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
            CONF_DEVICE_TRACKERS: ["02:00:00:00:10:55"],
        },
    )
    entry.add_to_hass(hass)
    entity_registry = er.async_get(hass)
    promoted_entry = entity_registry.async_get_or_create(
        "device_tracker",
        DOMAIN,
        f"{entry.entry_id}_02:00:00:00:10:55_device_tracker",
        config_entry=entry,
        hidden_by=RegistryEntryHider.INTEGRATION,
    )
    snapshot = _snapshot_with_hosts(
        FirewallaHostRuntime(
            mac="02:00:00:00:10:55",
            host_name="Promoted Client",
            ip_address="192.168.200.55",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        )
    )
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    reloaded = entity_registry.async_get(promoted_entry.entity_id)
    assert reloaded is not None
    assert reloaded.hidden_by is None
    assert reloaded.disabled_by is None
    tracked_dev = _tracked_client_device(hass, entry, "02:00:00:00:10:55")
    assert tracked_dev is not None
    device_info = (
        entry.runtime_data.integration_manager.build_tracked_client_device_info(
            "02:00:00:00:10:55", snapshot.hosts[0]
        )
    )
    assert device_info["connections"] == {
        (dr.CONNECTION_NETWORK_MAC, "02:00:00:00:10:55")
    }


async def test_auto_tracker_no_double_name_and_no_unattached_device_creation(
    hass: HomeAssistant,
) -> None:
    """Auto trackers do not double names or link to unattached/AP devices."""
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
            CONF_WIFI_CLIENT_TRACKERS: True,
        },
    )
    entry.add_to_hass(hass)
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)

    # Pre-linked auto tracker on a named MAC-only device.
    linked_dev = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, "02:00:00:00:10:01")},
        name="Auto Phone",
    )
    linked_ent = entity_registry.async_get_or_create(
        "device_tracker",
        DOMAIN,
        f"{entry.entry_id}_02:00:00:00:10:01_device_tracker",
        config_entry=entry,
        device_id=linked_dev.id,
    )

    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Office AP"},
                    }
                }
            }
        },
        "hosts": [
            {
                "mac": "02:00:00:00:10:01",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "ssid": "HomeWiFi",
                    "band": "5g",
                },
            },
            {
                "mac": "02:00:00:00:10:02",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "ssid": "HomeWiFi",
                    "band": "5g",
                },
            },
            {
                # Auto tracker whose MAC matches the AP device itself.
                "mac": "02:00:00:00:01:01",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "ssid": "HomeWiFi",
                    "band": "5g",
                },
            },
        ],
    }
    snapshot = _snapshot_with_hosts(
        FirewallaHostRuntime(
            mac="02:00:00:00:10:01",
            host_name="Auto Phone",
            dns_hostname="Auto Phone",
            ip_address="192.168.200.51",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="02:00:00:00:10:02",
            host_name="Unattached Phone",
            ip_address="192.168.200.52",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="02:00:00:00:01:01",
            host_name="AP Client",
            ip_address="192.168.200.53",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
    )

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
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    # Pre-linked auto tracker keeps single non-doubled friendly_name.
    linked_state = hass.states.get(linked_ent.entity_id)
    assert linked_state is not None
    assert linked_state.name != "Auto Phone Auto Phone"
    if hasattr(dr.DeviceEntry, "config_entry_id"):
        assert linked_state.name == "Auto Phone"

    # Unattached auto tracker has DeviceInfo() and no device_id.
    im = entry.runtime_data.integration_manager
    assert im.build_auto_tracker_device_info("02:00:00:00:10:02") == DeviceInfo()
    unattached_ent = next(
        e
        for e in entity_registry.entities.values()
        if e.unique_id.endswith("_02:00:00:00:10:02_device_tracker")
    )
    assert unattached_ent.device_id is None
    entity_registry.async_update_entity(unattached_ent.entity_id, hidden_by=None)

    ap_mac_ent = next(
        e
        for e in entity_registry.entities.values()
        if e.unique_id.endswith("_02:00:00:00:01:01_device_tracker")
    )
    entity_registry.async_update_entity(ap_mac_ent.entity_id, hidden_by=None)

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
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

    unattached_state = _device_tracker_state_for_unique_suffix(
        hass, "_02:00:00:00:10:02_device_tracker"
    )
    assert unattached_state.name == "Unattached Phone"
    ap_mac_state = _device_tracker_state_for_unique_suffix(
        hass, "_02:00:00:00:01:01_device_tracker"
    )
    assert ap_mac_state.name != "Office AP AP Client"
    assert ap_mac_state.name in ("AP Client", "Office AP", "02:00:00:00:01:01")


async def test_d17_empty_inventory_suspends_auto_tracker_pruning(
    hass: HomeAssistant,
) -> None:
    """Empty inventory with auto trackers enabled suspends D17 pruning."""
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
        options={CONF_WIFI_CLIENT_TRACKERS: True},
    )
    entry.add_to_hass(hass)
    entity_registry = er.async_get(hass)
    snapshot = _snapshot_with_hosts(_box_host())
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    auto_entry = entity_registry.async_get_or_create(
        "device_tracker",
        DOMAIN,
        f"{entry.entry_id}_02:00:00:00:aa:bb_device_tracker",
        config_entry=entry,
    )
    # Manually invoke reconcile with empty inventory -> auto entry survives.
    await (
        entry.runtime_data.integration_manager.async_reconcile_device_tracker_entities(
            (),
            wifi_client_trackers_enabled=True,
            wired_client_trackers_enabled=False,
            known_host_macs=frozenset(),
            wifi_station_macs=frozenset(),
        )
    )
    assert entity_registry.async_get(auto_entry.entity_id) is not None


def test_auto_presence_and_presence_translations_match() -> None:
    """Auto-presence and presence share the exact same state_attributes labels."""
    en_path = (
        Path(__file__).resolve().parents[3]
        / "custom_components"
        / "firewalla_local"
        / "translations"
        / "en.json"
    )
    data = json.loads(en_path.read_text(encoding="utf-8"))
    dt_section = data["entity"]["device_tracker"]
    assert (
        dt_section["auto_presence"]["state_attributes"]
        == dt_section["presence"]["state_attributes"]
    )
    assert len(dt_section["auto_presence"]["state_attributes"]) == 23


async def test_duplicate_stainfo_consistency_and_edge_cases(
    hass: HomeAssistant,
) -> None:
    """Duplicate staInfo, uplink exclusion, blank names, alt MACs, Wi-Fi loss."""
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
            CONF_WIFI_CLIENT_TRACKERS: True,
            CONF_WIRED_CLIENT_TRACKERS: True,
        },
    )
    entry.add_to_hass(hass)
    entity_registry = er.async_get(hass)
    # Pre-register an entry with uppercase/dash MAC spelling in unique_id.
    alt_entry = entity_registry.async_get_or_create(
        "device_tracker",
        DOMAIN,
        f"{entry.entry_id}_02-00-00-00-10-AA_device_tracker",
        config_entry=entry,
    )

    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Living Room AP"},
                    },
                    "02:00:00:00:02:01": {
                        "model": "fwsw-10",
                        "sysConfig": {"name": "Core Switch"},
                    },
                }
            }
        },
        "hosts": [
            # Duplicate staInfo pair 1: first matched, second unmatched -> last-wins
            # means unmatched, so get_matched_wifi_sta_connections must NOT emit it.
            {
                "mac": "02:00:00:00:10:01",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "ssid": "HomeWiFi",
                    "band": "5g",
                },
            },
            {
                "mac": "02:00:00:00:10:01",
                "staInfo": {
                    "assetUID": "02:00:00:00:99:99",
                    "ssid": "Unknown",
                },
            },
            # Duplicate staInfo pair 2: first unmatched, second matched -> matched.
            {
                "mac": "02:00:00:00:10:02",
                "staInfo": {
                    "assetUID": "02:00:00:00:99:99",
                    "ssid": "Unknown",
                },
            },
            {
                "mac": "02:00:00:00:10:02",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "bssid": "02:00:00:00:01:0a",
                    "ssid": "HomeWiFi",
                    "band": "6g",
                },
            },
            # Blank host_name with alternate MAC spelling.
            {
                "mac": "02:00:00:00:10:aa",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "ssid": "HomeWiFi",
                    "band": "5g",
                },
            },
        ],
        "switchTopology": {
            "info": {
                "tree": [
                    {
                        "type": "switch",
                        "mac": "02:00:00:00:02:01",
                        "name": "Core Switch",
                        "child_port": "1",
                        "children": [
                            {
                                # Uplink-port host (raw parent_port == child_port).
                                "type": "device",
                                "mac": "02:00:00:00:11:99",
                                "connectionType": "wired",
                                "parent_port": "1",
                            }
                        ],
                    }
                ]
            }
        },
    }

    snapshot = _snapshot_with_hosts(
        FirewallaHostRuntime(
            mac="02:00:00:00:10:01",
            host_name="Dup Unmatched",
            ip_address="192.168.200.51",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="02:00:00:00:10:02",
            host_name="Dup Matched",
            ip_address="192.168.200.52",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="02:00:00:00:10:aa",
            host_name="",
            ip_address="192.168.200.53",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="02:00:00:00:11:99",
            host_name="Uplink Host",
            ip_address="192.168.200.54",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
    )

    with (
        patch(
            "custom_components.firewalla_local.managers.host_manager.dt_util.utcnow",
            return_value=_PATCHED_NOW,
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        wm = entry.runtime_data.wireless_manager
        matched_macs = {sta.mac for sta in wm.get_matched_wifi_sta_connections()}
        assert "02:00:00:00:10:01" not in matched_macs
        assert wm.get_matched_sta_connection("02:00:00:00:10:01") is None
        assert "02:00:00:00:10:02" in matched_macs
        assert wm.get_matched_sta_connection("02:00:00:00:10:02") is not None

        # Uplink-port host excluded from wired auto trackers.
        assert not any(
            e.unique_id.endswith("_02:00:00:00:11:99_device_tracker")
            for e in entity_registry.entities.values()
        )
        # Duplicate unmatched-last MAC did not create an auto tracker.
        assert not any(
            e.unique_id.endswith("_02:00:00:00:10:01_device_tracker")
            for e in entity_registry.entities.values()
        )

        # Alternate unique_id string is preserved and blank host_name falls back to MAC.
        reloaded_alt = entity_registry.async_get(alt_entry.entity_id)
        assert reloaded_alt is not None
        assert (
            reloaded_alt.unique_id
            == f"{entry.entry_id}_02-00-00-00-10-AA_device_tracker"
        )
        alt_state = hass.states.get(alt_entry.entity_id)
        assert alt_state is not None
        assert alt_state.name == "02:00:00:00:10:aa"
        assert alt_state.state == STATE_HOME

        # Wi-Fi loss -> away; Wi-Fi recovery -> home.
        loss_payload = {
            "policyRules": [],
            "networkConfig": payload["networkConfig"],
            "hosts": [],
        }
        with (
            patch(
                "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
                new=AsyncMock(return_value=loss_payload),
            ),
            patch(
                "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
                return_value=snapshot,
            ),
        ):
            await entry.runtime_data.coordinator.async_refresh()
            await hass.async_block_till_done()
        assert wm.get_matched_sta_connection("02-00-00-00-10-AA") is None
        assert hass.states.get(alt_entry.entity_id).state == STATE_NOT_HOME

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
            await entry.runtime_data.coordinator.async_refresh()
            await hass.async_block_till_done()
        assert hass.states.get(alt_entry.entity_id).state == STATE_HOME


@pytest.mark.parametrize(
    ("wifi_enabled", "wired_enabled", "expected_macs"),
    [
        (False, False, set()),
        (True, False, {"02:00:00:00:10:01"}),
        (False, True, {"02:00:00:00:11:01"}),
        (True, True, {"02:00:00:00:10:01", "02:00:00:00:11:01"}),
    ],
)
async def test_auto_tracker_all_four_option_combinations_and_d17_retention(
    hass: HomeAssistant,
    wifi_enabled: bool,
    wired_enabled: bool,
    expected_macs: set[str],
) -> None:
    """Each of the 4 option combinations creates and retains the exact D17 set."""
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
            CONF_WIFI_CLIENT_TRACKERS: wifi_enabled,
            CONF_WIRED_CLIENT_TRACKERS: wired_enabled,
        },
    )
    entry.add_to_hass(hass)
    entity_registry = er.async_get(hass)
    # Pre-seed an existing dormant wired-known MAC and a Wi-Fi-station MAC.
    dormant_wired = entity_registry.async_get_or_create(
        "device_tracker",
        DOMAIN,
        f"{entry.entry_id}_02:00:00:00:11:02_device_tracker",
        config_entry=entry,
    )
    former_wifi = entity_registry.async_get_or_create(
        "device_tracker",
        DOMAIN,
        f"{entry.entry_id}_02:00:00:00:10:01_device_tracker",
        config_entry=entry,
    )

    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {"model": "fwap-D"},
                    "02:00:00:00:02:01": {"model": "fwsw-10"},
                }
            }
        },
        "hosts": [
            {
                "mac": "02:00:00:00:10:01",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "ssid": "HomeWiFi",
                    "band": "5g",
                },
            }
        ],
        "switchTopology": {
            "info": {
                "tree": [
                    {
                        "type": "switch",
                        "mac": "02:00:00:00:02:01",
                        "children": [
                            {
                                "type": "device",
                                "mac": "02:00:00:00:11:01",
                                "connectionType": "wired",
                                "parent_port": "2",
                            }
                        ],
                    }
                ]
            }
        },
    }
    snapshot = _snapshot_with_hosts(
        FirewallaHostRuntime(
            mac="02:00:00:00:10:01",
            host_name="WiFi Client",
            ip_address="192.168.200.51",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="02:00:00:00:11:01",
            host_name="Wired Client",
            ip_address="192.168.200.52",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="02:00:00:00:11:02",
            host_name="Dormant Wired",
            ip_address="192.168.200.53",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
    )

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
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    created_suffixes = {
        e.unique_id.removeprefix(f"{entry.entry_id}_").removesuffix("_device_tracker")
        for e in er.async_entries_for_config_entry(entity_registry, entry.entry_id)
        if e.domain == "device_tracker"
    }
    expected_retained = set(expected_macs)
    if wifi_enabled or wired_enabled:
        expected_retained.add("02:00:00:00:11:02")
    assert created_suffixes == expected_retained
    assert (entity_registry.async_get(dormant_wired.entity_id) is not None) is (
        wifi_enabled or wired_enabled
    )
    assert (
        entity_registry.async_get(former_wifi.entity_id) is not None
    ) is wifi_enabled


async def test_dynamic_auto_tracker_addition_and_reload_listener_dedup(
    hass: HomeAssistant,
) -> None:
    """New Wi-Fi/wired hosts add dynamically; reload does not duplicate listeners."""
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
            CONF_WIFI_CLIENT_TRACKERS: True,
            CONF_WIRED_CLIENT_TRACKERS: True,
        },
    )
    entry.add_to_hass(hass)
    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)

    base_payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {"model": "fwap-D"},
                    "02:00:00:00:02:01": {"model": "fwsw-10"},
                }
            }
        },
    }
    base_snapshot = _snapshot_with_hosts(_box_host())

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=base_payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=base_snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        assert (
            sum(
                1
                for e in er.async_entries_for_config_entry(
                    entity_registry, entry.entry_id
                )
                if e.domain == "device_tracker"
            )
            == 0
        )

        # New Wi-Fi and wired hosts appear on a subsequent poll without reload.
        dynamic_payload: dict[str, object] = {
            **base_payload,
            "hosts": [
                {
                    "mac": "02:00:00:00:20:01",
                    "staInfo": {
                        "assetUID": "02:00:00:00:01:01",
                        "ssid": "HomeWiFi",
                        "band": "5g",
                    },
                }
            ],
            "switchTopology": {
                "info": {
                    "tree": [
                        {
                            "type": "switch",
                            "mac": "02:00:00:00:02:01",
                            "children": [
                                {
                                    "type": "device",
                                    "mac": "02:00:00:00:20:02",
                                    "connectionType": "wired",
                                    "parent_port": "4",
                                }
                            ],
                        }
                    ]
                }
            },
        }
        dynamic_snapshot = _snapshot_with_hosts(
            _box_host(),
            FirewallaHostRuntime(
                mac="02:00:00:00:20:01",
                host_name="Dynamic WiFi",
                ip_address="192.168.200.71",
                group_name=None,
                network_name=None,
                connection_type=None,
                last_active=1774285600.0,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
            ),
            FirewallaHostRuntime(
                mac="02:00:00:00:20:02",
                host_name="Dynamic Wired",
                ip_address="192.168.200.72",
                group_name=None,
                network_name=None,
                connection_type=None,
                last_active=1774285600.0,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
            ),
        )
        with (
            patch(
                "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
                new=AsyncMock(return_value=dynamic_payload),
            ),
            patch(
                "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
                return_value=dynamic_snapshot,
            ),
        ):
            await entry.runtime_data.coordinator.async_refresh()
            await hass.async_block_till_done()

            assert (
                sum(
                    1
                    for e in er.async_entries_for_config_entry(
                        entity_registry, entry.entry_id
                    )
                    if e.domain == "device_tracker"
                )
                == 2
            )
            listener_count_before = len(entry.runtime_data.coordinator._listeners)
            device_count_before = len(
                dr.async_entries_for_config_entry(device_registry, entry.entry_id)
            )

            # Reloading preserves listener count and device count (no dupes).
            assert await hass.config_entries.async_reload(entry.entry_id)
            await hass.async_block_till_done()
            assert (
                len(entry.runtime_data.coordinator._listeners) == listener_count_before
            )
            assert (
                len(dr.async_entries_for_config_entry(device_registry, entry.entry_id))
                == device_count_before
            )


async def test_orphaned_mac_only_device_release_and_protected_devices(
    hass: HomeAssistant,
) -> None:
    """Removed auto trackers release orphaned MAC devices but keep protected ones."""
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
        options={},
    )
    entry.add_to_hass(hass)
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)

    foreign_entry = MockConfigEntry(domain="upnp", unique_id="foreign-upnp")
    foreign_entry.add_to_hass(hass)
    foreign_device = device_registry.async_get_or_create(
        config_entry_id=foreign_entry.entry_id,
        identifiers={("upnp", "wan-gateway")},
    )

    snapshot = _snapshot_with_hosts(_box_host())
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    # (a) Orphaned MAC-only device with NO remaining same-entry entities.
    orphan_mac_dev = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, "02:00:00:00:aa:11")},
        name="Orphan MAC Only",
    )
    entity_registry.async_get_or_create(
        "device_tracker",
        DOMAIN,
        f"{entry.entry_id}_02:00:00:00:aa:11_device_tracker",
        config_entry=entry,
        device_id=orphan_mac_dev.id,
    )

    # (b) MAC-only device that STILL has another same-entry entity.
    shared_mac_dev = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        connections={(dr.CONNECTION_NETWORK_MAC, "02:00:00:00:aa:22")},
        name="Shared MAC Only",
    )
    entity_registry.async_get_or_create(
        "device_tracker",
        DOMAIN,
        f"{entry.entry_id}_02:00:00:00:aa:22_device_tracker",
        config_entry=entry,
        device_id=shared_mac_dev.id,
    )
    entity_registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{entry.entry_id}_extra_sensor",
        config_entry=entry,
        device_id=shared_mac_dev.id,
    )

    # (c) Protected AP device with an auto tracker attached.
    ap_dev = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "license-123_ap_02:00:00:00:01:01")},
        name="Protected AP",
    )
    entity_registry.async_get_or_create(
        "device_tracker",
        DOMAIN,
        f"{entry.entry_id}_02:00:00:00:01:01_device_tracker",
        config_entry=entry,
        device_id=ap_dev.id,
    )

    await (
        entry.runtime_data.integration_manager.async_reconcile_device_tracker_entities(
            (),
            wifi_client_trackers_enabled=False,
            wired_client_trackers_enabled=False,
        )
    )

    assert device_registry.async_get(orphan_mac_dev.id) is None
    assert device_registry.async_get(shared_mac_dev.id) is not None
    assert device_registry.async_get(ap_dev.id) is not None
    assert device_registry.async_get(foreign_device.id) is not None


async def test_network_map_reader_contract(hass: HomeAssistant) -> None:
    """Published is_wired and AP/switch fields satisfy the network-map contract."""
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
            CONF_DEVICE_TRACKERS: ["AA:BB:CC:DD:EE:01", "AA:BB:CC:DD:EE:02"],
        },
    )
    entry.add_to_hass(hass)
    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Office AP"},
                    },
                    "02:00:00:00:02:01": {
                        "model": "fwsw-10",
                        "sysConfig": {"name": "Rack Switch"},
                    },
                }
            }
        },
        "hosts": [
            {
                "mac": "AA:BB:CC:DD:EE:01",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "bssid": "02:00:00:00:01:0f",
                    "ssid": "CorpNet",
                    "band": "6g",
                },
            }
        ],
        "switchTopology": {
            "info": {
                "tree": [
                    {
                        "type": "switch",
                        "mac": "02:00:00:00:02:01",
                        "children": [
                            {
                                "type": "device",
                                "mac": "AA:BB:CC:DD:EE:02",
                                "connectionType": "wired",
                                "parent_port": "7",
                            }
                        ],
                    }
                ]
            }
        },
    }
    snapshot = _snapshot_with_hosts(
        FirewallaHostRuntime(
            mac="AA:BB:CC:DD:EE:01",
            host_name="WiFi Node",
            ip_address="192.168.200.81",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="AA:BB:CC:DD:EE:02",
            host_name="Wired Node",
            ip_address="192.168.200.82",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774285600.0,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
        ),
    )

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
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    wifi = _device_tracker_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:01_device_tracker"
    )
    assert wifi.attributes[ATTR_DEVICE_TRACKER_IS_WIRED] is False
    assert wifi.attributes[ATTR_DEVICE_TRACKER_AP_MAC] == "02:00:00:00:01:01"
    assert wifi.attributes[ATTR_DEVICE_TRACKER_BSSID] == "02:00:00:00:01:0f"
    assert wifi.attributes[ATTR_DEVICE_TRACKER_ACCESS_POINT] == "Office AP"
    assert wifi.attributes[ATTR_DEVICE_TRACKER_SSID] == "CorpNet"
    assert wifi.attributes[ATTR_DEVICE_TRACKER_BAND] == "6g"

    wired = _device_tracker_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:02_device_tracker"
    )
    assert wired.attributes[ATTR_DEVICE_TRACKER_IS_WIRED] is True
    assert wired.attributes[ATTR_DEVICE_TRACKER_SWITCH_MAC] == "02:00:00:00:02:01"
    assert wired.attributes[ATTR_SWITCH_NAME] == "Rack Switch"
    assert wired.attributes[ATTR_DEVICE_TRACKER_SWITCH_PORT] == 7
