"""Combined attribute-budget and registration checks (Direction 2 parity).

Each status anchor publishes one attribute dictionary that must fit the D9
per-entity budget (12,288 UTF-8 bytes of compact JSON), and the complete Home
Assistant state dictionary for the entity must stay below 16,384 bytes. These
tests pin both budgets with a combined HA fixture, prove the shedding path
with exact-fit and one-byte-over cases, and record the measured maxima.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.firewalla_local.const import (
    ATTR_DETAILS_TRUNCATED,
    ATTR_SYSTEM_PORTS,
    CONF_AID,
    CONF_EID,
    CONF_GID,
    CONF_HOST,
    CONF_LICENSE,
    CONF_SYMMETRIC_KEY,
    DOMAIN,
)
from custom_components.firewalla_local.helpers.attribute_budget import (
    ATTRIBUTE_BUDGET_BYTES,
    HA_STATE_BUDGET_BYTES,
    apply_budget,
    bound_text,
    cap_list,
    cap_vlan_lists,
    drop_trailing_records,
    measure_bytes,
)
from custom_components.firewalla_local.models import (
    FirewallaApplianceIdentityInput,
    FirewallaApplianceRuntimeInput,
    FirewallaHostRuntime,
    FirewallaRuntimeSnapshot,
)


def _box_host() -> FirewallaHostRuntime:
    """Return the Firewalla box's own host record."""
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
    """Return a minimal runtime snapshot for the parity fixture."""
    return FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.168.200.1",
            group_name="Firewalla",
            device_name=None,
            model="gold",
            serial_number="serial-123",
            software_version="1.0.0",
        ),
        appliance_runtime=FirewallaApplianceRuntimeInput(uptime_seconds=3600),
        policy_rules=(),
        exception_rule_count=0,
        hosts=(_box_host(),),
    )


def _entry_data() -> dict[str, str]:
    """Return config-entry data for the parity fixture."""
    return {
        CONF_LICENSE: "license-123",
        CONF_HOST: "192.168.200.1",
        CONF_GID: "gid-123",
        CONF_EID: "eid-123",
        CONF_AID: "aid-123",
        CONF_SYMMETRIC_KEY: "symmetric-key",
    }


def test_measure_bytes_uses_compact_json_with_sorted_keys() -> None:
    """Test measurement is compact, deterministic and UTF-8 based."""
    attributes = {"b": "é", "a": [1, 2]}
    first = measure_bytes(attributes)
    second = measure_bytes({"a": [1, 2], "b": "é"})
    assert first == second
    assert first == len(b'{"a":[1,2],"b":"\\u00e9"}')


def test_cap_list_bounds_detail_lists() -> None:
    """Test list caps keep the head and report shedding."""
    capped, truncated = cap_list([1, 2, 3], 2)
    assert capped == [1, 2]
    assert truncated is True
    kept, kept_truncated = cap_list([1, 2], 2)
    assert kept == [1, 2]
    assert kept_truncated is False


def test_bound_text_cuts_at_a_character_boundary() -> None:
    """Test display-text bounds never split a multibyte character."""
    bounded, truncated = bound_text("é" * 100, 128)
    assert truncated is True
    assert len(bounded.encode("utf-8")) <= 128
    bounded.encode("utf-8").decode("utf-8")
    kept, kept_truncated = bound_text("short", 128)
    assert (kept, kept_truncated) == ("short", False)


def test_apply_budget_exact_fit_keeps_everything() -> None:
    """Test a dictionary exactly at budget keeps every record, unmarked."""
    ports = {f"eth{i}": {"link": "up"} for i in range(10)}
    attributes = {"ports": ports}
    padding = "x" * (ATTRIBUTE_BUDGET_BYTES - measure_bytes({**attributes, "pad": ""}))
    exact = {**attributes, "pad": padding}
    assert measure_bytes(exact) == ATTRIBUTE_BUDGET_BYTES

    fitted = apply_budget(exact, (drop_trailing_records("ports"),))

    assert fitted == exact
    assert ATTR_DETAILS_TRUNCATED not in fitted


def test_apply_budget_one_byte_over_sheds_one_port_and_marks() -> None:
    """Test one byte over budget sheds one trailing record and marks it."""
    ports = {f"eth{i:02d}": {"link": "up"} for i in range(10)}
    attributes: dict[str, Any] = {"ports": ports}
    padding = "x" * (
        ATTRIBUTE_BUDGET_BYTES - measure_bytes({**attributes, "pad": ""}) + 1
    )
    over = {**attributes, "pad": padding}
    assert measure_bytes(over) == ATTRIBUTE_BUDGET_BYTES + 1

    fitted = apply_budget(over, (drop_trailing_records("ports"),))

    # The marker's own bytes can force more than one record to shed.
    assert fitted[ATTR_DETAILS_TRUNCATED] is True
    assert len(fitted["ports"]) < len(ports)
    assert "eth09" not in fitted["ports"]
    assert measure_bytes(fitted) <= ATTRIBUTE_BUDGET_BYTES


def test_apply_budget_reports_unfittable_payload() -> None:
    """Test shedding exhaustion still marks instead of silently emptying."""
    ports = {"eth0": {"link": "up"}}
    huge = "x" * (ATTRIBUTE_BUDGET_BYTES + 100)
    attributes = {"ports": ports, "pad": huge}

    fitted = apply_budget(attributes, (drop_trailing_records("ports"),))

    assert fitted[ATTR_DETAILS_TRUNCATED] is True
    assert fitted["ports"] == {}
    assert measure_bytes(fitted) > ATTRIBUTE_BUDGET_BYTES


def test_cap_vlan_lists_sheds_before_port_records() -> None:
    """Test oversized VLAN lists trim before any port record is dropped."""
    ports = {
        "eth0": {"tagged": list(range(3000)), "untagged": [10]},
        "eth1": {"tagged": [20], "untagged": []},
    }
    attributes: dict[str, Any] = {"ports": ports}
    assert measure_bytes(attributes) > ATTRIBUTE_BUDGET_BYTES

    fitted = apply_budget(
        attributes, (cap_vlan_lists("ports", 20), drop_trailing_records("ports"))
    )

    assert fitted[ATTR_DETAILS_TRUNCATED] is True
    assert fitted["ports"]["eth0"]["tagged"] == list(range(20))
    assert fitted["ports"]["eth0"]["untagged"] == [10]
    assert set(fitted["ports"]) == {"eth0", "eth1"}
    assert measure_bytes(fitted) <= ATTRIBUTE_BUDGET_BYTES


# Fields the state machine adds around the integration attribute dictionary:
# the per-entity budget covers the integration dictionary, while the HA
# envelope budget covers the complete state including these.
_HA_ADDED_ATTRIBUTE_KEYS: Final = frozenset({"device_class", "friendly_name"})


def _integration_attributes(state_attributes: Mapping[str, Any]) -> dict[Any, Any]:
    """Return the integration attribute dictionary without HA-added fields."""
    return {
        key: value
        for key, value in state_attributes.items()
        if str(key) not in _HA_ADDED_ATTRIBUTE_KEYS
    }


async def _system_status_attributes(hass: HomeAssistant) -> dict[Any, Any]:
    """Set up the entry and return the live System Status attributes."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="Firewalla (192.168.200.1)",
        data=_entry_data(),
        options={},
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value={"policyRules": []}),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = hass.states.get("binary_sensor.firewalla_system_status")
    assert state is not None
    return _integration_attributes(dict(state.attributes))


async def test_system_status_fits_both_budgets_unmarked(
    hass: HomeAssistant,
) -> None:
    """Test the complete System Status dictionary fits both budgets unmarked.

    The per-entity budget covers the integration attribute dictionary; the
    recorder-facing budget covers the complete HA state dictionary including
    the entity id and state the state machine adds around it.
    """
    attributes = await _system_status_attributes(hass)

    assert ATTR_DETAILS_TRUNCATED not in attributes
    attribute_bytes = measure_bytes(attributes)
    assert attribute_bytes <= ATTRIBUTE_BUDGET_BYTES

    ha_state = {
        "entity_id": "binary_sensor.firewalla_system_status",
        "state": "on",
        "attributes": {
            **attributes,
            "device_class": "connectivity",
            "friendly_name": "Firewalla System Status",
        },
    }
    assert measure_bytes(ha_state) < HA_STATE_BUDGET_BYTES


async def test_system_status_serializes_deterministically(
    hass: HomeAssistant,
) -> None:
    """Test repeated polls of the same content measure identically."""
    first = await _system_status_attributes(hass)
    second = await _system_status_attributes(hass)

    assert measure_bytes(first) == measure_bytes(second)
    assert first == second


async def test_oversized_port_map_sheds_with_marker(
    hass: HomeAssistant,
) -> None:
    """Test an oversized port map sheds trailing records, never silently."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="Firewalla (192.168.200.1)",
        data=_entry_data(),
        options={},
    )
    entry.add_to_hass(hass)
    nic_states = {
        f"eth{i}": {
            "carrier": "1",
            "speed": "1000",
            "address": "20:6D:31:01:5E:DD",
        }
        for i in range(200)
    }

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value={"policyRules": [], "nicStates": nic_states}),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = hass.states.get("binary_sensor.firewalla_system_status")
    assert state is not None
    attributes = _integration_attributes(dict(state.attributes))

    assert attributes[ATTR_DETAILS_TRUNCATED] is True
    assert attributes[ATTR_SYSTEM_PORTS]
    assert measure_bytes(attributes) <= ATTRIBUTE_BUDGET_BYTES
    ha_state = {
        "entity_id": "binary_sensor.firewalla_system_status",
        "state": "on",
        "attributes": {
            **attributes,
            "device_class": "connectivity",
            "friendly_name": "Firewalla System Status",
        },
    }
    assert measure_bytes(ha_state) < HA_STATE_BUDGET_BYTES
