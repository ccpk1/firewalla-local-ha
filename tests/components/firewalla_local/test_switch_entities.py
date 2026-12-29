"""Tests for live switch status attributes and Switch Health (Task 5).

Switch Status carries merged configured/live ports and live telemetry on its
existing anchor; Switch Health is one problem binary sensor per live switch,
never created before the first live match and pruned only when its switch is
retired.
"""

from __future__ import annotations

import logging
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.firewalla_local.const import (
    ATTR_PURPOSE,
    ATTR_SWITCH_AGENT_VERSION,
    ATTR_SWITCH_CPU_USAGE_PERCENT,
    ATTR_SWITCH_FREE_MEMORY_PERCENT,
    ATTR_SWITCH_HEALTH,
    ATTR_SWITCH_LIVE_FIRMWARE_VERSION,
    ATTR_SWITCH_MODEL,
    ATTR_SWITCH_POE_BUDGET_UTIL,
    ATTR_SWITCH_PORTS,
    ATTR_SWITCH_UPLINK_PORT,
    ATTR_SWITCH_UPSTREAM_MAC,
    ATTR_SWITCH_UPSTREAM_NAME,
    ATTR_SWITCH_UPSTREAM_PORT,
    ATTR_SWITCH_UPSTREAM_TYPE,
    ATTR_SWITCH_UPTIME_SECONDS,
    CONF_AID,
    CONF_EID,
    CONF_GID,
    CONF_HOST,
    CONF_LICENSE,
    CONF_SYMMETRIC_KEY,
    DOMAIN,
    ENTITY_SUFFIX_BINARY_SENSOR,
    TRANS_KEY_ENTITY_BINARY_SENSOR_SWITCH_STATUS,
    TRANS_KEY_PURPOSE_SWITCH_STATUS,
)
from custom_components.firewalla_local.helpers.device_registry import (
    async_get_entry_device,
)
from custom_components.firewalla_local.models import (
    FirewallaApplianceIdentityInput,
    FirewallaApplianceRuntimeInput,
    FirewallaHostRuntime,
    FirewallaRuntimeSnapshot,
)

_SWITCH_MAC = "02:00:00:00:02:01"
_AP_MAC = "02:00:00:00:01:01"
_UNMANAGED_SWITCH_MAC = "02:00:00:00:02:02"
_BOX_MAC = "aa:bb:cc:dd:ee:00"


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


def _snapshot() -> FirewallaRuntimeSnapshot:
    """Return a minimal runtime snapshot carrying the box host."""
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
        hosts=(_box_host(),),
    )


def _cpu_util() -> dict[str, int]:
    """Build a cpuUtil counter mapping with a 19% since-boot ratio."""
    return {
        "usr": 100,
        "nice": 10,
        "sys": 50,
        "iowait": 20,
        "irq": 5,
        "soft": 5,
        "steal": 0,
        "guest": 0,
        "idle": 810,
    }


def _switch_port_settings(*, ports: int = 10) -> dict[str, Any]:
    """Build configured VLAN port settings for the test switch."""
    settings: dict[str, Any] = {}
    for port in range(1, ports + 1):
        settings[str(port)] = {
            "pvid": 10 if port == 1 else 1,
            "untagged": [10] if port == 1 else [],
            "tagged": [20, 30],
            "app": {"lanUid": "lan-uuid-1"} if port == 1 else {},
        }
    return settings


def _live_ports(*, ports: int = 10) -> list[dict[str, Any]]:
    """Build live switch ports: 1-3 up with speeds, rest down without speed."""
    speeds = {"1": 2500, "2": 1000, "3": 100}
    live = [
        (
            {"port": str(port), "linkUp": True, "linkSpeed": speeds[str(port)]}
            if str(port) in speeds
            else {"port": str(port), "linkUp": False}
        )
        for port in range(1, ports + 1)
    ]
    return live


def _switch_live_record(**overrides: Any) -> dict[str, Any]:
    """Build a well-formed switchInfo record for the test switch."""
    record: dict[str, Any] = {
        "mac": _SWITCH_MAC,
        "healthy": "Healthy",
        "version": "1.12.0",
        "model": "fwsw-B",
        "sysUptime": 86400,
        "systemStatus": {
            "firmwareVersion": "1.12.0",
            "modelName": "fwsw-B",
            "uptime": 86000,
            "budgetUtil": 114,
            "cpuUtil": _cpu_util(),
            "memUtil": {"total": 512, "used": 384, "free": 128},
        },
        "ports": _live_ports(),
    }
    record.update(overrides)
    return record


def _payload(
    *,
    include_switch_info: bool = True,
    switch_record: dict[str, Any] | None = None,
    extra_assets: dict[str, Any] | None = None,
    include_topology: bool = False,
) -> dict[str, object]:
    """Return a runtime payload with one AP and one 10-port switch."""
    if switch_record is None and include_switch_info:
        switch_record = _switch_live_record()
    assets: dict[str, Any] = {
        _AP_MAC: {
            "model": "fwap-F",
            "sysConfig": {"name": "Lab AP"},
        },
        _SWITCH_MAC: {
            "model": "fwsw-B",
            "ver": "1.11.0",
            "sysConfig": {"name": "Lab Switch"},
            "switchSysConfig": {"portSettings": _switch_port_settings()},
        },
    }
    if extra_assets:
        assets.update(extra_assets)
    payload: dict[str, Any] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {"assets": assets},
            "interface": {
                "vlan": {
                    "bond0.10": {
                        "meta": {
                            "name": "Office LAN",
                            "uuid": "lan-uuid-1",
                            "type": "lan",
                        },
                        "intf": "bond0",
                    }
                }
            },
        },
        "assets": {
            _AP_MAC: {
                "mac": _AP_MAC,
                "healthy": "Healthy",
                "cpu": 12.5,
                "freeMem": 0.5,
                "wifis": {"wifi0": {"band": "5g", "temp": 41}},
            },
        },
    }
    if include_switch_info:
        payload["switchInfo"] = {"info": {_SWITCH_MAC: switch_record}, "errors": []}
    if include_topology:
        payload["switchTopology"] = {
            "info": {
                "tree": [
                    {
                        "type": "firewalla",
                        "mac": _BOX_MAC,
                        "name": "Firewalla",
                        "child_port": "48",
                        "children": [
                            {
                                "type": "switch",
                                "mac": _SWITCH_MAC,
                                "name": "Tree Switch",
                                "child_port": "1",
                                "parent_port": "48",
                            }
                        ],
                    }
                ]
            }
        }
    return payload


def _make_entry() -> MockConfigEntry:
    """Build a config entry for the switch entity tests."""
    return MockConfigEntry(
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


async def _setup_entry(
    hass: HomeAssistant, payload: dict[str, object]
) -> MockConfigEntry:
    """Set up one entry with a patched init payload and snapshot."""
    entry = _make_entry()
    entry.add_to_hass(hass)
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


def _health_unique_id(entry: MockConfigEntry, asset_id: str) -> str:
    """Return the expected Switch Health unique ID for one asset."""
    return f"{entry.entry_id}_switch_{asset_id}_health_{ENTITY_SUFFIX_BINARY_SENSOR}"


def _status_unique_id(entry: MockConfigEntry, asset_id: str) -> str:
    """Return the expected Switch Status unique ID for one asset."""
    return f"{entry.entry_id}_ap_{asset_id}_system_status_{ENTITY_SUFFIX_BINARY_SENSOR}"


async def test_switch_health_created_for_live_switch_not_ap(
    hass: HomeAssistant,
) -> None:
    """Test health is created only for the live switch, never for the AP."""
    entry = await _setup_entry(hass, _payload())

    registry = er.async_get(hass)
    health_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _health_unique_id(entry, _SWITCH_MAC)
    )
    assert health_id is not None
    health_state = hass.states.get(health_id)
    assert health_state is not None
    assert health_state.state == STATE_OFF
    assert health_state.attributes[ATTR_SWITCH_HEALTH] == "Healthy"

    ap_health_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _health_unique_id(entry, _AP_MAC)
    )
    assert ap_health_id is None


async def test_switch_health_not_created_without_live_data(
    hass: HomeAssistant,
) -> None:
    """Test no health entity exists for a configured switch without live data."""
    entry = await _setup_entry(hass, _payload(include_switch_info=False))

    registry = er.async_get(hass)
    assert (
        registry.async_get_entity_id(
            "binary_sensor", DOMAIN, _health_unique_id(entry, _SWITCH_MAC)
        )
        is None
    )
    # The configured anchor still exists.
    assert (
        registry.async_get_entity_id(
            "binary_sensor", DOMAIN, _status_unique_id(entry, _SWITCH_MAC)
        )
        is not None
    )


async def test_switch_health_on_when_unhealthy(hass: HomeAssistant) -> None:
    """Test health turns on for any non-Healthy string and stays raw."""
    record = _switch_live_record(healthy="Degraded")
    entry = await _setup_entry(hass, _payload(switch_record=record))

    registry = er.async_get(hass)
    health_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _health_unique_id(entry, _SWITCH_MAC)
    )
    assert health_id is not None
    health_state = hass.states.get(health_id)
    assert health_state is not None
    assert health_state.state == STATE_ON
    assert health_state.attributes[ATTR_SWITCH_HEALTH] == "Degraded"

    # No duplicate health field leaks onto Switch Status.
    status_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _status_unique_id(entry, _SWITCH_MAC)
    )
    assert status_id is not None
    status_state = hass.states.get(status_id)
    assert status_state is not None
    assert "healthy" not in status_state.attributes


async def test_switch_status_live_attributes(hass: HomeAssistant) -> None:
    """Test Switch Status carries live telemetry beside configured sources."""
    entry = await _setup_entry(hass, _payload())

    registry = er.async_get(hass)
    status_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _status_unique_id(entry, _SWITCH_MAC)
    )
    assert status_id is not None
    status_state = hass.states.get(status_id)
    assert status_state is not None
    assert status_state.state == STATE_ON
    attributes = status_state.attributes
    assert attributes[ATTR_SWITCH_CPU_USAGE_PERCENT] == 19.0
    assert attributes[ATTR_SWITCH_FREE_MEMORY_PERCENT] == 25.0
    assert attributes[ATTR_SWITCH_UPTIME_SECONDS] == 86400
    assert attributes[ATTR_SWITCH_AGENT_VERSION] == "1.12.0"
    assert attributes[ATTR_SWITCH_LIVE_FIRMWARE_VERSION] == "1.12.0"
    assert attributes[ATTR_SWITCH_POE_BUDGET_UTIL] == 114
    # firmware_version keeps its configured (ver) source.
    assert attributes["firmware_version"] == "1.11.0"


async def test_switch_status_merged_ports(hass: HomeAssistant) -> None:
    """Test configured and live port keys union into one record per port."""
    payload = _payload()
    assert isinstance(payload["networkConfig"], dict)
    port_settings = payload["networkConfig"]["apc"]["assets"][_SWITCH_MAC][
        "switchSysConfig"
    ]["portSettings"]
    assert isinstance(port_settings, dict)
    port_settings["12"] = {"pvid": 1, "untagged": [], "tagged": []}
    entry = await _setup_entry(hass, payload)

    registry = er.async_get(hass)
    status_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _status_unique_id(entry, _SWITCH_MAC)
    )
    assert status_id is not None
    status_state = hass.states.get(status_id)
    assert status_state is not None
    ports = status_state.attributes["ports"]

    # Merged record: live link/speed plus configured VLAN fields.
    assert ports["1"]["link"] == "up"
    assert ports["1"]["speed_mbps"] == 2500
    assert ports["1"]["pvid"] == 10
    assert ports["1"]["untagged"] == [10]
    assert ports["1"]["tagged"] == [20, 30]
    assert ports["1"]["network"] == "Office LAN"
    # Live down record: link down, null speed, VLAN fields kept.
    assert ports["4"]["link"] == "down"
    assert ports["4"]["speed_mbps"] is None
    assert ports["4"]["pvid"] == 1
    # Config-only record: unknown link and speed, VLAN fields kept.
    assert ports["12"]["link"] is None
    assert ports["12"]["speed_mbps"] is None
    assert ports["12"]["pvid"] == 1
    assert ports["12"]["untagged"] == []
    assert ports["12"]["tagged"] == []
    # Numeric-then-lexical order keeps 10 after 9.
    assert list(ports) == [str(port) for port in range(1, 13) if port != 11]


async def test_switch_status_down_port_speed_is_none(
    hass: HomeAssistant,
) -> None:
    """Test a down live port with a reported speed still publishes null."""
    record = _switch_live_record()
    assert isinstance(record["ports"], list)
    record["ports"].append({"port": "5", "linkUp": False, "linkSpeed": 1000})
    entry = await _setup_entry(hass, _payload(switch_record=record))

    registry = er.async_get(hass)
    status_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _status_unique_id(entry, _SWITCH_MAC)
    )
    assert status_id is not None
    status_state = hass.states.get(status_id)
    assert status_state is not None
    assert status_state.attributes["ports"]["5"]["link"] == "down"
    assert status_state.attributes["ports"]["5"]["speed_mbps"] is None


async def test_switch_status_live_only_port_omits_vlan_fields(
    hass: HomeAssistant,
) -> None:
    """Test a live-only port publishes link/speed without VLAN fields."""
    record = _switch_live_record()
    assert isinstance(record["ports"], list)
    record["ports"].append({"port": "11", "linkUp": True, "linkSpeed": 1000})
    entry = await _setup_entry(hass, _payload(switch_record=record))

    registry = er.async_get(hass)
    status_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _status_unique_id(entry, _SWITCH_MAC)
    )
    assert status_id is not None
    status_state = hass.states.get(status_id)
    assert status_state is not None
    live_only = status_state.attributes["ports"]["11"]
    assert live_only["link"] == "up"
    assert live_only["speed_mbps"] == 1000
    assert "pvid" not in live_only
    assert "untagged" not in live_only
    assert "tagged" not in live_only
    assert "network" not in live_only


async def test_switch_status_uplink_conditional(hass: HomeAssistant) -> None:
    """Test uplink attributes appear only with topology, omitted otherwise."""
    entry = await _setup_entry(hass, _payload())

    registry = er.async_get(hass)
    status_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _status_unique_id(entry, _SWITCH_MAC)
    )
    assert status_id is not None
    plain = hass.states.get(status_id)
    assert plain is not None
    for key in (
        ATTR_SWITCH_UPLINK_PORT,
        ATTR_SWITCH_UPSTREAM_TYPE,
        ATTR_SWITCH_UPSTREAM_MAC,
        ATTR_SWITCH_UPSTREAM_NAME,
        ATTR_SWITCH_UPSTREAM_PORT,
    ):
        assert key not in plain.attributes

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_payload(include_topology=True)),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot(),
        ),
    ):
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

    uplinked = hass.states.get(status_id)
    assert uplinked is not None
    assert uplinked.attributes[ATTR_SWITCH_UPLINK_PORT] == 1
    assert uplinked.attributes[ATTR_SWITCH_UPSTREAM_TYPE] == "firewalla"
    assert uplinked.attributes[ATTR_SWITCH_UPSTREAM_MAC] == _BOX_MAC
    assert uplinked.attributes[ATTR_SWITCH_UPSTREAM_NAME] == "Firewalla"
    assert uplinked.attributes[ATTR_SWITCH_UPSTREAM_PORT] == 48


async def test_late_switch_and_health_discovery(hass: HomeAssistant) -> None:
    """Test a late switch anchor and health appear on a later refresh."""
    entry = await _setup_entry(hass, _payload(include_switch_info=False))

    registry = er.async_get(hass)
    assert (
        registry.async_get_entity_id(
            "binary_sensor", DOMAIN, _health_unique_id(entry, _SWITCH_MAC)
        )
        is None
    )

    late_assets = {
        _UNMANAGED_SWITCH_MAC: {
            "model": "fwsw-B",
            "sysConfig": {"name": "Late Switch"},
        }
    }
    late_payload = _payload(extra_assets=late_assets)
    assert isinstance(late_payload["networkConfig"], dict)
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=late_payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot(),
        ),
    ):
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

    # The first switch gains health once live data arrives; the brand-new
    # switch gains its anchor but no health without live data.
    assert (
        registry.async_get_entity_id(
            "binary_sensor", DOMAIN, _health_unique_id(entry, _SWITCH_MAC)
        )
        is not None
    )
    assert (
        registry.async_get_entity_id(
            "binary_sensor", DOMAIN, _status_unique_id(entry, _UNMANAGED_SWITCH_MAC)
        )
        is not None
    )
    assert (
        registry.async_get_entity_id(
            "binary_sensor", DOMAIN, _health_unique_id(entry, _UNMANAGED_SWITCH_MAC)
        )
        is None
    )


async def test_switch_health_unavailable_after_grace(hass: HomeAssistant) -> None:
    """Test health goes unavailable once live data expires past the grace."""
    payload = _payload()
    entry = await _setup_entry(hass, payload)

    registry = er.async_get(hass)
    health_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _health_unique_id(entry, _SWITCH_MAC)
    )
    assert health_id is not None
    assert hass.states.get(health_id) is not None

    missing = _payload(include_switch_info=False)
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=missing),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot(),
        ),
    ):
        for _ in range(3):
            await entry.runtime_data.coordinator.async_refresh()
            await hass.async_block_till_done()

    expired = hass.states.get(health_id)
    assert expired is not None
    assert expired.state == STATE_UNAVAILABLE
    # The configured status anchor survives without live data.
    status_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _status_unique_id(entry, _SWITCH_MAC)
    )
    assert status_id is not None
    assert hass.states.get(status_id) is not None


async def test_switch_health_retained_within_grace(hass: HomeAssistant) -> None:
    """Test one missing poll keeps health available with retained values."""
    entry = await _setup_entry(hass, _payload())

    registry = er.async_get(hass)
    health_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _health_unique_id(entry, _SWITCH_MAC)
    )
    assert health_id is not None

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_payload(include_switch_info=False)),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot(),
        ),
    ):
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

    retained = hass.states.get(health_id)
    assert retained is not None
    assert retained.state == STATE_OFF
    assert retained.attributes[ATTR_SWITCH_HEALTH] == "Healthy"


async def test_switch_health_pruning_scope(hass: HomeAssistant) -> None:
    """Test pruning removes only retired switch health, never other rows."""
    entry = await _setup_entry(hass, _payload())
    manager = entry.runtime_data.integration_manager
    registry = er.async_get(hass)

    retired_unique_id = _health_unique_id(entry, "retired-switch")
    rule_switch_unique_id = f"{entry.entry_id}_rule_739_{ENTITY_SUFFIX_BINARY_SENSOR}"
    ssid_switch_unique_id = (
        f"{entry.entry_id}_ssid_profile-1_{ENTITY_SUFFIX_BINARY_SENSOR}"
    )
    for unique_id in (
        retired_unique_id,
        rule_switch_unique_id,
        ssid_switch_unique_id,
    ):
        registry.async_get_or_create(
            "switch" if unique_id != retired_unique_id else "binary_sensor",
            DOMAIN,
            unique_id,
            config_entry=entry,
        )

    # Retiring the switch removes the stale health row but keeps the
    # rule and SSID switch rows, which live under another domain.
    retired_payload = _payload(include_switch_info=False)
    assert isinstance(retired_payload["networkConfig"], dict)
    del retired_payload["networkConfig"]["apc"]["assets"][_SWITCH_MAC]
    entry.runtime_data.wireless_manager.handle_refresh(retired_payload)
    await manager.async_reconcile_switch_health_entities()
    assert (
        registry.async_get_entity_id("binary_sensor", DOMAIN, retired_unique_id) is None
    )
    assert (
        registry.async_get_entity_id("switch", DOMAIN, rule_switch_unique_id)
        is not None
    )
    assert (
        registry.async_get_entity_id("switch", DOMAIN, ssid_switch_unique_id)
        is not None
    )

    # A configured switch keeps its registered health without live data.
    entry.runtime_data.wireless_manager.handle_refresh(
        _payload(include_switch_info=False)
    )
    registry.async_get_or_create(
        "binary_sensor",
        DOMAIN,
        _health_unique_id(entry, _SWITCH_MAC),
        config_entry=entry,
    )
    await manager.async_reconcile_switch_health_entities()
    assert (
        registry.async_get_entity_id(
            "binary_sensor", DOMAIN, _health_unique_id(entry, _SWITCH_MAC)
        )
        is not None
    )


async def test_switch_status_overlong_live_port_key_marks(
    hass: HomeAssistant,
) -> None:
    """Test a skipped overlong live port key marks the status dictionary."""
    record = _switch_live_record()
    assert isinstance(record["ports"], list)
    record["ports"].append({"port": "9" * 129, "linkUp": True, "linkSpeed": 1000})
    entry = await _setup_entry(hass, _payload(switch_record=record))

    registry = er.async_get(hass)
    status_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _status_unique_id(entry, _SWITCH_MAC)
    )
    assert status_id is not None
    status_state = hass.states.get(status_id)
    assert status_state is not None
    assert status_state.attributes["details_truncated"] is True
    assert "9" * 129 not in status_state.attributes["ports"]


async def _reload_entry(
    hass: HomeAssistant, entry: MockConfigEntry, payload: dict[str, object]
) -> None:
    """Reload one entry with a patched init payload."""
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot(),
        ),
    ):
        await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()


async def test_switch_health_survives_missing_apc_assets(
    hass: HomeAssistant,
) -> None:
    """Test a reload without APC assets keeps the registered Switch Health."""
    entry = await _setup_entry(hass, _payload())
    manager = entry.runtime_data.integration_manager

    missing_assets: dict[str, Any] = {"policyRules": [], "assets": {}}
    entry.runtime_data.wireless_manager.handle_refresh(missing_assets)
    assert entry.runtime_data.wireless_manager.has_authoritative_apc_assets is False
    await manager.async_reconcile_switch_health_entities()

    registry = er.async_get(hass)
    assert (
        registry.async_get_entity_id(
            "binary_sensor", DOMAIN, _health_unique_id(entry, _SWITCH_MAC)
        )
        is not None
    )

    await _reload_entry(hass, entry, missing_assets)
    assert (
        registry.async_get_entity_id(
            "binary_sensor", DOMAIN, _health_unique_id(entry, _SWITCH_MAC)
        )
        is not None
    )
    # The Switch Status anchor survives the same reload.
    assert (
        registry.async_get_entity_id(
            "binary_sensor", DOMAIN, _status_unique_id(entry, _SWITCH_MAC)
        )
        is not None
    )


async def test_switch_health_survives_missing_model(
    hass: HomeAssistant,
) -> None:
    """Test a configured switch without a model keeps its Switch Health."""
    entry = await _setup_entry(hass, _payload())

    unmodeled = _payload(include_switch_info=False)
    assert isinstance(unmodeled["networkConfig"], dict)
    del unmodeled["networkConfig"]["apc"]["assets"][_SWITCH_MAC]["model"]
    await _reload_entry(hass, entry, unmodeled)

    registry = er.async_get(hass)
    assert (
        registry.async_get_entity_id(
            "binary_sensor", DOMAIN, _health_unique_id(entry, _SWITCH_MAC)
        )
        is not None
    )


async def test_switch_health_pruned_when_switch_retired(
    hass: HomeAssistant,
) -> None:
    """Test a confirmed-removed switch loses its Switch Health on reload."""
    entry = await _setup_entry(hass, _payload())

    retired = _payload(include_switch_info=False)
    assert isinstance(retired["networkConfig"], dict)
    del retired["networkConfig"]["apc"]["assets"][_SWITCH_MAC]
    await _reload_entry(hass, entry, retired)

    registry = er.async_get(hass)
    assert (
        registry.async_get_entity_id(
            "binary_sensor", DOMAIN, _health_unique_id(entry, _SWITCH_MAC)
        )
        is None
    )


async def test_rack_prefixed_switches_keep_health(hass: HomeAssistant) -> None:
    """Test reconcilers never match switch health rows by substring."""
    asset_ids = ("rack_ap_1", "rack_ssid_1", "rack_network_1")
    assets: dict[str, Any] = {}
    for asset_id in asset_ids:
        assets[asset_id] = {
            "model": "fwsw-B",
            "sysConfig": {"name": f"Rack {asset_id}"},
        }
    payload = _payload(include_switch_info=False)
    assert isinstance(payload["networkConfig"], dict)
    payload["networkConfig"]["apc"]["assets"] = assets
    entry = await _setup_entry(hass, payload)

    registry = er.async_get(hass)
    for asset_id in asset_ids:
        registry.async_get_or_create(
            "binary_sensor",
            DOMAIN,
            _health_unique_id(entry, asset_id),
            config_entry=entry,
        )
    await _reload_entry(hass, entry, payload)

    for asset_id in asset_ids:
        assert (
            registry.async_get_entity_id(
                "binary_sensor", DOMAIN, _health_unique_id(entry, asset_id)
            )
            is not None
        )


async def test_ap_anchor_morphs_to_switch(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Test an unknown-model anchor morphs instead of duplicating."""
    payload = _payload(include_switch_info=False)
    assert isinstance(payload["networkConfig"], dict)
    morph_assets = payload["networkConfig"]["apc"]["assets"]
    morph_assets["asset-morph-1"] = {"sysConfig": {"name": "Morph Switch"}}
    entry = await _setup_entry(hass, payload)

    registry = er.async_get(hass)
    anchor_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _status_unique_id(entry, "asset-morph-1")
    )
    assert anchor_id is not None
    plain = hass.states.get(anchor_id)
    assert plain is not None
    assert plain.attributes[ATTR_PURPOSE] == "purpose_ap_status"

    morphed = _payload(include_switch_info=False)
    assert isinstance(morphed["networkConfig"], dict)
    morphed["networkConfig"]["apc"]["assets"]["asset-morph-1"] = {
        "model": "fwsw-B",
        "sysConfig": {"name": "Morph Switch"},
        "switchSysConfig": {
            "portSettings": {
                "1": {"pvid": 10, "untagged": [10], "tagged": []},
            }
        },
    }
    morphed["switchInfo"] = {
        "info": {
            "asset-morph-1": {
                "mac": "02:00:00:00:07:01",
                "healthy": "Healthy",
                "version": "1.12.0",
                "sysUptime": 3600,
                "systemStatus": {
                    "firmwareVersion": "1.12.0",
                    "cpuUtil": _cpu_util(),
                    "memUtil": {"total": 512, "used": 256, "free": 256},
                },
                "ports": [{"port": "1", "linkUp": True, "linkSpeed": 1000}],
            }
        },
        "errors": [],
    }
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=morphed),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot(),
        ),
    ):
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

    duplicates = [
        record
        for record in caplog.records
        if record.levelno >= logging.ERROR
        and (
            "already used by" in record.getMessage()
            or "already exists" in record.getMessage()
        )
    ]
    assert duplicates == []

    entities = hass.data["domain_entities"]["binary_sensor"]
    assert anchor_id in entities
    anchor = entities[anchor_id]
    assert anchor.translation_key == TRANS_KEY_ENTITY_BINARY_SENSOR_SWITCH_STATUS

    morphed_state = hass.states.get(anchor_id)
    assert morphed_state is not None
    attributes = morphed_state.attributes
    assert attributes[ATTR_PURPOSE] == TRANS_KEY_PURPOSE_SWITCH_STATUS
    assert attributes[ATTR_SWITCH_MODEL] == "fwsw-B"
    assert attributes[ATTR_SWITCH_CPU_USAGE_PERCENT] == 19.0
    assert attributes[ATTR_SWITCH_PORTS]["1"]["link"] == "up"
    assert attributes[ATTR_SWITCH_PORTS]["1"]["pvid"] == 10

    # The registry presentation follows the morph: translation key and
    # original name switch over and the friendly name refreshes.
    morphed_entry = registry.async_get(anchor_id)
    assert morphed_entry is not None
    assert morphed_entry.translation_key == TRANS_KEY_ENTITY_BINARY_SENSOR_SWITCH_STATUS
    assert morphed_entry.original_name == "Switch Status"
    assert morphed_state.attributes["friendly_name"] == "Morph Switch Switch Status"

    # Switch Health arrives on the same refresh without a duplicate anchor.
    health_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _health_unique_id(entry, "asset-morph-1")
    )
    assert health_id is not None
    assert hass.states.get(health_id) is not None


async def test_switch_status_canonicalizes_zero_padded_live_ports(
    hass: HomeAssistant,
) -> None:
    """Test live "01" joins configured port "1" instead of doubling it."""
    record = _switch_live_record()
    assert isinstance(record["ports"], list)
    record["ports"] = [
        {"port": "01", "linkUp": True, "linkSpeed": 2500},
        {"port": "1", "linkUp": False, "linkSpeed": 100},
    ]
    entry = await _setup_entry(hass, _payload(switch_record=record))

    registry = er.async_get(hass)
    status_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _status_unique_id(entry, _SWITCH_MAC)
    )
    assert status_id is not None
    status_state = hass.states.get(status_id)
    assert status_state is not None
    ports = status_state.attributes["ports"]

    # The first valid live record wins: "01" up joins the configured VLANs.
    assert set(ports) == {str(port) for port in range(1, 11)}
    assert ports["1"]["link"] == "up"
    assert ports["1"]["speed_mbps"] == 2500
    assert ports["1"]["pvid"] == 10
    assert ports["1"]["network"] == "Office LAN"


async def test_switch_registrations_survive_malformed_apc_assets(
    hass: HomeAssistant,
) -> None:
    """Test a null asset row keeps Status, Health and device registrations."""
    entry = await _setup_entry(hass, _payload())

    malformed = _payload(include_switch_info=False)
    assert isinstance(malformed["networkConfig"], dict)
    malformed["networkConfig"]["apc"]["assets"][_SWITCH_MAC] = None
    assert entry.runtime_data.wireless_manager.has_authoritative_apc_assets is True
    entry.runtime_data.wireless_manager.handle_refresh(malformed)
    assert entry.runtime_data.wireless_manager.has_authoritative_apc_assets is False
    manager = entry.runtime_data.integration_manager
    await manager.async_reconcile_switch_health_entities()
    await _reload_entry(hass, entry, malformed)

    registry = er.async_get(hass)
    assert (
        registry.async_get_entity_id(
            "binary_sensor", DOMAIN, _status_unique_id(entry, _SWITCH_MAC)
        )
        is not None
    )
    assert (
        registry.async_get_entity_id(
            "binary_sensor", DOMAIN, _health_unique_id(entry, _SWITCH_MAC)
        )
        is not None
    )
    device_registry = dr.async_get(hass)
    assert (
        async_get_entry_device(
            device_registry,
            entry.runtime_data.integration_manager.build_ap_device_identifier(
                _SWITCH_MAC
            ),
            entry.entry_id,
        )
        is not None
    )


async def test_morph_preserves_user_custom_name(
    hass: HomeAssistant, caplog: pytest.LogCaptureFixture
) -> None:
    """Test a user-assigned entity name survives the AP-to-switch morph."""
    payload = _payload(include_switch_info=False)
    assert isinstance(payload["networkConfig"], dict)
    payload["networkConfig"]["apc"]["assets"]["asset-custom-1"] = {
        "sysConfig": {"name": "Custom Switch"}
    }
    entry = await _setup_entry(hass, payload)

    registry = er.async_get(hass)
    anchor_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, _status_unique_id(entry, "asset-custom-1")
    )
    assert anchor_id is not None
    registry.async_update_entity(anchor_id, name="Custom")

    morphed = _payload(include_switch_info=False)
    assert isinstance(morphed["networkConfig"], dict)
    morphed["networkConfig"]["apc"]["assets"]["asset-custom-1"] = {
        "model": "fwsw-B",
        "sysConfig": {"name": "Custom Switch"},
        "switchSysConfig": {
            "portSettings": {
                "1": {"pvid": 10, "untagged": [10], "tagged": []},
            }
        },
    }
    morphed["switchInfo"] = {
        "info": {
            "asset-custom-1": {
                "mac": "02:00:00:00:08:01",
                "healthy": "Healthy",
                "version": "1.12.0",
                "sysUptime": 3600,
                "systemStatus": {"firmwareVersion": "1.12.0"},
                "ports": [{"port": "1", "linkUp": True, "linkSpeed": 1000}],
            }
        },
        "errors": [],
    }
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=morphed),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot(),
        ),
    ):
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

    assert [
        record
        for record in caplog.records
        if record.levelno >= logging.ERROR
        and (
            "already used by" in record.getMessage()
            or "already exists" in record.getMessage()
        )
    ] == []

    custom_entry = registry.async_get(anchor_id)
    assert custom_entry is not None
    assert custom_entry.name == "Custom"
    assert custom_entry.translation_key == TRANS_KEY_ENTITY_BINARY_SENSOR_SWITCH_STATUS
    assert custom_entry.original_name == "Switch Status"

    custom_state = hass.states.get(anchor_id)
    assert custom_state is not None
    friendly_name = custom_state.attributes["friendly_name"]
    assert "Custom" in friendly_name
    assert "AP Status" not in friendly_name
    assert custom_state.attributes[ATTR_SWITCH_MODEL] == "fwsw-B"
