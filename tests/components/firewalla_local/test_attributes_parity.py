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

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.firewalla_local.const import (
    ATTR_ALARM_BLOCKED_DESTINATIONS_TODAY,
    ATTR_ALARM_BLOCKED_INBOUND_TODAY,
    ATTR_ALARM_UPNP_MAPPINGS,
    ATTR_ALARM_WEAK_PASSWORDS,
    ATTR_AP_PORTS,
    ATTR_DETAILS_TRUNCATED,
    ATTR_SYSTEM_AUTO_UPGRADE,
    ATTR_SYSTEM_BOOTED_AT,
    ATTR_SYSTEM_BOOTED_AT_TIMESTAMP,
    ATTR_SYSTEM_CURRENT_WAN_USAGE,
    ATTR_SYSTEM_DISK_USAGE_PERCENT_BY_MOUNT,
    ATTR_SYSTEM_DOH_KILL_SWITCH,
    ATTR_SYSTEM_DOH_SERVERS,
    ATTR_SYSTEM_FAN_SPEED_RPM,
    ATTR_SYSTEM_FLOW_CONTROL,
    ATTR_SYSTEM_LLDP_ENABLED,
    ATTR_SYSTEM_NEW_HOSTS_7D,
    ATTR_SYSTEM_NEW_HOSTS_24H,
    ATTR_SYSTEM_PORTS,
    ATTR_SYSTEM_RELEASE_TYPE,
    ATTR_SYSTEM_REMOTE_SUPPORT,
    ATTR_SYSTEM_SAFE_SEARCH,
    ATTR_SYSTEM_STORM_CONTROL,
    ATTR_SYSTEM_STP_ENABLED,
    ATTR_SYSTEM_STP_PROTOCOL,
    ATTR_SYSTEM_WIFI_AUTO_OPTIMIZE,
    ATTR_SYSTEM_WIFI_AUTO_STEER,
    ATTR_SYSTEM_WIFI_DFS_CHANNELS,
    CONF_AID,
    CONF_DEVICE_TRACKERS,
    CONF_EID,
    CONF_GID,
    CONF_HOST,
    CONF_LICENSE,
    CONF_SYMMETRIC_KEY,
    CONF_WIFI_CLIENT_TRACKERS,
    CONF_WIRED_CLIENT_TRACKERS,
    DOMAIN,
)
from custom_components.firewalla_local.coordinator import (
    get_enabled_wifi_client_trackers,
    get_enabled_wired_client_trackers,
)
from custom_components.firewalla_local.helpers.attribute_budget import (
    ATTRIBUTE_BUDGET_BYTES,
    HA_STATE_BUDGET_BYTES,
    apply_budget,
    bound_text,
    cap_list,
    cap_vlan_lists,
    drop_gold_port_extensions,
    drop_trailing_records,
    measure_bytes,
    suppress_keys,
)
from custom_components.firewalla_local.models import (
    FirewallaApplianceIdentityInput,
    FirewallaApplianceRuntimeInput,
    FirewallaDiskUsageInput,
    FirewallaHostRuntime,
    FirewallaRuntimeSnapshot,
)

#: New Task 2/3 and Task 6/7 System Status additions shed as one atomic group,
#: timestamp pairs never split.
_SUPPRESSED_ADDITION_KEYS: Final = (
    ATTR_SYSTEM_STP_ENABLED,
    ATTR_SYSTEM_STP_PROTOCOL,
    ATTR_SYSTEM_STORM_CONTROL,
    ATTR_SYSTEM_FLOW_CONTROL,
    ATTR_SYSTEM_LLDP_ENABLED,
    ATTR_SYSTEM_WIFI_AUTO_STEER,
    ATTR_SYSTEM_WIFI_AUTO_OPTIMIZE,
    ATTR_SYSTEM_WIFI_DFS_CHANNELS,
    ATTR_SYSTEM_FAN_SPEED_RPM,
    ATTR_SYSTEM_BOOTED_AT,
    ATTR_SYSTEM_BOOTED_AT_TIMESTAMP,
    ATTR_SYSTEM_DOH_SERVERS,
    ATTR_SYSTEM_DOH_KILL_SWITCH,
    ATTR_SYSTEM_SAFE_SEARCH,
    ATTR_SYSTEM_REMOTE_SUPPORT,
    ATTR_SYSTEM_RELEASE_TYPE,
    ATTR_SYSTEM_AUTO_UPGRADE,
    ATTR_SYSTEM_NEW_HOSTS_24H,
    ATTR_SYSTEM_NEW_HOSTS_7D,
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
    assert first == len('{"a":[1,2],"b":"é"}'.encode())


def test_measure_bytes_matches_home_assistant_encoder() -> None:
    """Test our byte counts match the HA encoder on ASCII and multibyte text.

    The state machine serializes with the HA encoder, so a mismatch here
    would shed records HA would have kept, or keep records HA would shed.
    Key order may differ; the byte length must not.
    """
    from homeassistant.helpers.json import json_bytes

    samples = [
        {"a": [1, 2], "b": "plain"},
        {"ports": {"1": {"network": "é" * 45, "tagged": [20, 21, 22]}}},
        {"x": "plain ascii", "n": 5, "f": 1.5, "t": True, "z": None},
    ]
    for sample in samples:
        assert measure_bytes(sample) == len(json_bytes(sample))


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


def _parity_payload(
    *,
    switch_ports: int = 0,
    tagged_vlans: int = 3,
    ap_live: bool = True,
    switch_live: bool = False,
    switch_topology: bool = False,
    wan_count: int = 0,
    with_settings: bool = False,
    with_security: bool = False,
) -> dict[str, Any]:
    """Return a parity payload with an AP, a switch and one LAN.

    ``switch_live`` adds a switchInfo record with all live fields and one
    live port per configured port (first three up with speeds); the AP live
    surface and ``switch_topology`` uplink tree are opt-in the same way.
    ``wan_count`` adds that many WANs with usage rows and data plans,
    ``with_settings`` adds the box-wide settings branches, and
    ``with_security`` adds over-cap security and UPnP lists (25 entries each
    with 8 inbound regions) so the caps engage.
    """
    port_settings: dict[str, Any] = {}
    for port in range(1, switch_ports + 1):
        port_settings[str(port)] = {
            "pvid": 10 if port == 1 else 1,
            "untagged": [10] if port == 1 else [],
            "tagged": list(range(20, 20 + tagged_vlans)),
            "app": {"lanUid": "lan-uuid-1"},
        }
    assets: dict[str, Any] = {
        "asset-ap-1": {
            "model": "fwap-D",
            "sysConfig": {"name": "Main Floor"},
        },
        "asset-sw-1": {
            "model": "FWSW-B",
            "sysConfig": {"name": "Core Switch"},
            "ver": "0.6.35",
            "ip": "192.0.2.2",
            "switchSysConfig": {"portSettings": port_settings},
        },
    }
    live: dict[str, Any] = {}
    if ap_live:
        live["asset-ap-1"] = {
            "mac": "02:00:00:00:01:01",
            "healthy": "Healthy",
            "activeUplink": "eth1",
            "lldp": {"entries": [{"port": "eth1", "chassis_id": "7C:10:C9:11:22:33"}]},
            "eths": {
                "eth0": {"connected": False, "linkState": "down"},
                "eth1": {
                    "connected": True,
                    "linkState": "up",
                    "linkSpeed": 2500,
                    "txBytes": 1000,
                    "rxBytes": 2000,
                },
            },
            "ecmConnCount": 7,
            "loadAvg": "0.10 0.20 0.30",
            "freeOverlayfs": 0.42,
            "imageLastUpdateTs": 1774285600000,
            "lastConfigApplyTs": 1774285600,
        }
    phy_wans: dict[str, Any] = {}
    wan_profiles: dict[str, Any] = {}
    wan_usage: dict[str, Any] = {}
    wan_confs: dict[str, Any] = {}
    for wan_index in range(1, wan_count + 1):
        wan_uuid = f"wan-uuid-{wan_index}"
        phy_wans[f"eth{wan_index}"] = {
            "meta": {
                "name": f"WAN-{wan_index}",
                "type": "wan",
                "uuid": wan_uuid,
            }
        }
        wan_profiles[wan_uuid] = {"intf": f"eth{wan_index}"}
        wan_usage[wan_uuid] = {
            "totalDownload": 1_000_000 * wan_index,
            "totalUpload": 500_000 * wan_index,
        }
        wan_confs[wan_uuid] = {
            "enable": True,
            "total": 10_000_000 * wan_index,
            "date": (wan_index % 28) + 1,
        }
    result: dict[str, Any] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": assets,
                "globalSysConfig": {
                    "stp": {"enable": True, "protocol": "rstp"},
                    "stormControl": False,
                    "flowControl": True,
                    "lldpd": {"enabled": True},
                    "autoSteer": True,
                    "autoOptimizeWifi": {"enabled": False},
                    "useDfsChannels": True,
                },
            },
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
        "assets": live,
    }
    if wan_count:
        network_config = result["networkConfig"]
        assert isinstance(network_config, dict)
        network_config.setdefault("interface", {})["phy"] = phy_wans
        result["networkProfiles"] = wan_profiles
        result["monthlyDataUsageOnWans"] = wan_usage
        result["dataUsagePlan"] = {"wanConfs": wan_confs}
    if with_settings:
        result["dohConfig"] = {
            "selectedServers": ["https://dns.example/dns-query"],
            "killSwitch": False,
        }
        result["safeSearchConfig"] = {"youtube": "on"}
        result["remoteSupport"] = False
        result["releaseType"] = "beta"
        result["no_auto_upgrade"] = False
    if with_security:
        result["weakPasswordScanResult"] = {
            "lastCompletedScanTs": 1774287000,
            "tasks": {
                "task-1": {
                    "state": "complete",
                    "ets": 100,
                    "results": [
                        {
                            "host": f"weak-host-{index:02d}",
                            "result": [{"user": "root"}],
                        }
                        for index in range(25)
                    ],
                }
            },
        }
        result["recentBlockStatsAggr"] = [
            {
                "ts": 1774285600,
                "blockStats": [
                    {
                        "key": f"cat-{index:02d}",
                        "destCnt": 1000 - index,
                        "deviceCnt": index,
                    }
                    for index in range(25)
                ],
            }
        ]
        result["dailyInboundBlockStats"] = [
            {
                "ts": 1774285600,
                "countryCnt": 8,
                "records": [
                    {"country": country, "cnt": count}
                    for country, count in (
                        ("US", 80),
                        ("DE", 70),
                        ("FR", 60),
                        ("JP", 50),
                        ("BR", 40),
                        ("NL", 30),
                        ("SE", 20),
                        ("NO", 10),
                    )
                ],
            }
        ]
        result["scan"] = {
            "upnp": [
                {
                    "enabled": True,
                    "protocol": "TCP",
                    "public": {"port": 8000 + index},
                    "private": {
                        "host": f"device-{index:02d}",
                        "port": 80,
                    },
                    "description": f"Mapping {index:02d}",
                }
                for index in range(25)
            ]
        }
    if switch_live:
        speeds = {"1": 2500, "2": 1000, "3": 100}
        result["switchInfo"] = {
            "info": {
                "asset-sw-1": {
                    "mac": "02:00:00:00:02:01",
                    "healthy": "Healthy",
                    "version": "1.12.0",
                    "model": "fwsw-B",
                    "sysUptime": 86400,
                    "systemStatus": {
                        "firmwareVersion": "1.12.0",
                        "modelName": "fwsw-B",
                        "uptime": 86000,
                        "budgetUtil": 114,
                        "cpuUtil": {
                            "usr": 100,
                            "nice": 10,
                            "sys": 50,
                            "iowait": 20,
                            "irq": 5,
                            "soft": 5,
                            "steal": 0,
                            "guest": 0,
                            "idle": 810,
                        },
                        "memUtil": {"total": 512, "used": 384, "free": 128},
                    },
                    "ports": [
                        (
                            {
                                "port": str(port),
                                "linkUp": True,
                                "linkSpeed": speeds[str(port)],
                            }
                            if str(port) in speeds
                            else {"port": str(port), "linkUp": False}
                        )
                        for port in range(1, switch_ports + 1)
                    ],
                }
            },
            "errors": [],
        }
    if switch_topology:
        result["switchTopology"] = {
            "info": {
                "tree": [
                    {
                        "type": "firewalla",
                        "mac": "aa:bb:cc:dd:ee:00",
                        "name": "Firewalla",
                        "child_port": "48",
                        "children": [
                            {
                                "type": "switch",
                                "mac": "02:00:00:00:02:01",
                                "name": "Core Switch",
                                "child_port": "1",
                                "parent_port": "48",
                            }
                        ],
                    }
                ]
            }
        }
    return result


async def _setup_parity_entry(
    hass: HomeAssistant, payload: dict[str, Any]
) -> MockConfigEntry:
    """Set up the parity entry with one patched init payload."""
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


def _parity_state_attributes(hass: HomeAssistant, entity_id: str) -> dict[Any, Any]:
    """Return integration attributes for one parity entity."""
    state = hass.states.get(entity_id)
    assert state is not None
    return _integration_attributes(dict(state.attributes))


def _ha_envelope(entity_id: str, attributes: dict[Any, Any]) -> dict[str, Any]:
    """Return the complete HA state dictionary the recorder sees."""
    return {
        "entity_id": entity_id,
        "state": "on",
        "attributes": {
            **attributes,
            "device_class": "connectivity",
            "friendly_name": "Parity Entity",
        },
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


async def test_system_status_many_wans_with_plans_fit_unmarked(
    hass: HomeAssistant,
) -> None:
    """Test many WAN usage rows with plans and settings fit both budgets."""
    await _setup_parity_entry(hass, _parity_payload(wan_count=12, with_settings=True))

    entity_id = "binary_sensor.firewalla_system_status"
    attributes = _parity_state_attributes(hass, entity_id)
    usage = attributes["current_wan_usage"]

    assert ATTR_DETAILS_TRUNCATED not in attributes
    assert len(usage) == 12
    for wan_index in range(1, 13):
        record = usage[f"WAN-{wan_index}"]
        assert record["total_bytes"] == 1_500_000 * wan_index
        assert record["data_plan"] is not None
        assert record["data_plan"]["used_percent"] == 15.0
    assert attributes["doh_servers"] == ["https://dns.example/dns-query"]
    assert attributes["safe_search"] == {"youtube": True}
    assert measure_bytes(attributes) <= ATTRIBUTE_BUDGET_BYTES
    assert measure_bytes(_ha_envelope(entity_id, attributes)) < HA_STATE_BUDGET_BYTES


async def test_alarm_active_capped_security_lists_fit_marked(
    hass: HomeAssistant,
) -> None:
    """Test simultaneous capped security lists fit both budgets with a marker.

    Counts stay full while the detail lists cap (20 weak hosts, mappings and
    categories; 5 regions), and any engaged cap sets ``details_truncated``.
    """
    await _setup_parity_entry(hass, _parity_payload(with_security=True))

    entity_id = "binary_sensor.firewalla_alarm_active"
    attributes = _parity_state_attributes(hass, entity_id)

    assert attributes[ATTR_DETAILS_TRUNCATED] is True
    weak_passwords = attributes[ATTR_ALARM_WEAK_PASSWORDS]
    assert weak_passwords["count"] == 25
    assert weak_passwords["hosts_scanned"] == 25
    assert weak_passwords["weak_hosts"] == [
        f"weak-host-{index:02d}" for index in range(20)
    ]
    blocked = attributes[ATTR_ALARM_BLOCKED_DESTINATIONS_TODAY]
    assert blocked["count"] == 24700
    assert blocked["host_count"] == 24
    assert list(blocked["by_category"]) == [f"cat-{index:02d}" for index in range(20)]
    inbound = attributes[ATTR_ALARM_BLOCKED_INBOUND_TODAY]
    assert inbound["count"] == 360
    assert inbound["region_count"] == 8
    assert [region["region"] for region in inbound["top_regions"]] == [
        "US",
        "DE",
        "FR",
        "JP",
        "BR",
    ]
    upnp = attributes[ATTR_ALARM_UPNP_MAPPINGS]
    assert upnp["count"] == 25
    assert len(upnp["mappings"]) == 20
    assert upnp["mappings"][0]["public_port"] == 8000
    assert upnp["mappings"][-1]["public_port"] == 8019
    assert measure_bytes(attributes) <= ATTRIBUTE_BUDGET_BYTES
    assert measure_bytes(_ha_envelope(entity_id, attributes)) < HA_STATE_BUDGET_BYTES


def test_wan_plan_additions_shed_before_suppressing_additions() -> None:
    """Test WAN plan additions shed before the atomic addition group."""
    from custom_components.firewalla_local.binary_sensor import (
        _drop_wan_plan_additions,
    )

    full_usage = {
        "WAN-1": {
            "download_bytes": 100,
            "upload_bytes": 50,
            "total_bytes": 150,
            "data_plan": {
                "total_bytes": 1000,
                "reset_day": 1,
                "used_percent": 15.0,
            },
        }
    }
    stripped_usage = {"WAN-1": {"download_bytes": 100, "upload_bytes": 50}}
    servers = ["https://dns.example/dns-query"]
    # An exact fit once the stripped form carries the marker, so the
    # plan-addition step alone brings the over-budget full form back under.
    room = ATTRIBUTE_BUDGET_BYTES - measure_bytes(
        {
            "current_wan_usage": stripped_usage,
            "doh_servers": servers,
            "pad": "",
            ATTR_DETAILS_TRUNCATED: True,
        }
    )
    attributes: dict[str, Any] = {
        "current_wan_usage": full_usage,
        "doh_servers": servers,
        "pad": "x" * room,
    }
    assert measure_bytes(attributes) > ATTRIBUTE_BUDGET_BYTES

    fitted = apply_budget(
        attributes,
        (_drop_wan_plan_additions(), suppress_keys("doh_servers")),
    )

    assert fitted["current_wan_usage"] == stripped_usage
    assert fitted["doh_servers"] == servers
    assert fitted[ATTR_DETAILS_TRUNCATED] is True
    assert measure_bytes(fitted) <= ATTRIBUTE_BUDGET_BYTES


def test_wan_plan_additions_remove_plan_only_rows_without_phantoms() -> None:
    """Test shedding drops plan-only rows instead of null-usage phantoms."""
    from custom_components.firewalla_local.binary_sensor import (
        _drop_wan_plan_additions,
    )

    attributes: dict[str, Any] = {
        "current_wan_usage": {
            "WAN-1": {
                "download_bytes": 100,
                "upload_bytes": 50,
                "total_bytes": 150,
                "data_plan": {
                    "total_bytes": 1000,
                    "reset_day": 1,
                    "used_percent": 15.0,
                },
            },
            "WAN-plan-only": {
                "download_bytes": None,
                "upload_bytes": None,
                "total_bytes": None,
                "data_plan": {
                    "total_bytes": 100,
                    "reset_day": 2,
                    "used_percent": None,
                },
            },
        }
    }

    # An exact fit once the plan-only row is gone and the usage row is
    # stripped, so the step alone brings the over-budget form back under.
    room = ATTRIBUTE_BUDGET_BYTES - measure_bytes(
        {
            "current_wan_usage": {"WAN-1": {"download_bytes": 100, "upload_bytes": 50}},
            "pad": "",
            ATTR_DETAILS_TRUNCATED: True,
        }
    )
    attributes["pad"] = "x" * room
    assert measure_bytes(attributes) > ATTRIBUTE_BUDGET_BYTES

    shed = apply_budget(
        attributes,
        (_drop_wan_plan_additions(frozenset({"WAN-plan-only"})),),
    )

    assert shed["current_wan_usage"] == {
        "WAN-1": {"download_bytes": 100, "upload_bytes": 50}
    }
    assert shed[ATTR_DETAILS_TRUNCATED] is True
    assert measure_bytes(shed) <= ATTRIBUTE_BUDGET_BYTES


def test_system_detail_lists_shrink_before_atomic_suppress() -> None:
    """Test host labels and DoH servers shed before the addition group."""
    from custom_components.firewalla_local.binary_sensor import (
        _shrink_detail_list,
    )

    hosts = [f"new-host-{index:02d}" for index in range(25)]
    servers = [f"https://doh-{index:02d}.example.net/dns-query" for index in range(25)]
    attributes: dict[str, Any] = {
        "new_hosts_24h": {
            "count": 25,
            "window_seconds": 86400,
            "hosts": list(hosts),
        },
        "new_hosts_7d": {
            "count": 25,
            "window_seconds": 604800,
            "hosts": list(hosts),
        },
        "doh_servers": list(servers),
        "safe_search": {"youtube": True},
    }
    # An exact fit once all three lists shed fully, so the prefix steps
    # (not the atomic suppress) converge the over-budget form back under.
    room = ATTRIBUTE_BUDGET_BYTES - measure_bytes(
        {
            "new_hosts_24h": {"count": 25, "window_seconds": 86400, "hosts": []},
            "new_hosts_7d": {"count": 25, "window_seconds": 604800, "hosts": []},
            "doh_servers": [],
            "safe_search": {"youtube": True},
            "pad": "",
            ATTR_DETAILS_TRUNCATED: True,
        }
    )
    attributes["pad"] = "x" * room
    assert measure_bytes(attributes) > ATTRIBUTE_BUDGET_BYTES

    fitted = apply_budget(
        attributes,
        (
            _shrink_detail_list("new_hosts_7d", "hosts"),
            _shrink_detail_list("new_hosts_24h", "hosts"),
            _shrink_detail_list("doh_servers"),
            suppress_keys("safe_search", "new_hosts_24h", "new_hosts_7d"),
        ),
    )

    assert fitted["new_hosts_24h"]["count"] == 25
    assert fitted["new_hosts_7d"]["count"] == 25
    assert fitted["safe_search"] == {"youtube": True}
    assert len(fitted["new_hosts_24h"]["hosts"]) + len(
        fitted["new_hosts_7d"]["hosts"]
    ) + len(fitted["doh_servers"]) < len(hosts) * 2 + len(servers)
    assert fitted[ATTR_DETAILS_TRUNCATED] is True
    assert measure_bytes(fitted) <= ATTRIBUTE_BUDGET_BYTES


async def test_oversized_port_map_sheds_with_marker(
    hass: HomeAssistant,
) -> None:
    """Test an oversized original-only port map keeps its contract.

    Shedding strips the extension keys first, then suppresses the new
    additions, but never the original Gold rows. A pre-existing payload that
    alone exceeds the budget is reported with the marker set.
    """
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
    assert len(attributes[ATTR_SYSTEM_PORTS]) == 200
    for record in attributes[ATTR_SYSTEM_PORTS].values():
        assert set(record) == {"link", "speed_mbps", "mac"}
    for addition in _SUPPRESSED_ADDITION_KEYS:
        assert addition not in attributes


async def test_ap_status_fits_both_budgets_unmarked(
    hass: HomeAssistant,
) -> None:
    """Test the extended AP Status dictionary fits both budgets unmarked."""
    await _setup_parity_entry(hass, _parity_payload(switch_ports=2))

    entity_id = "binary_sensor.main_floor_ap_status"
    attributes = _parity_state_attributes(hass, entity_id)

    assert ATTR_DETAILS_TRUNCATED not in attributes
    assert measure_bytes(attributes) <= ATTRIBUTE_BUDGET_BYTES
    assert measure_bytes(_ha_envelope(entity_id, attributes)) < HA_STATE_BUDGET_BYTES


async def test_ap_and_system_status_serialize_deterministically(
    hass: HomeAssistant,
) -> None:
    """Test repeated polls of the same AP content measure identically."""
    await _setup_parity_entry(hass, _parity_payload(switch_ports=2))

    first = _parity_state_attributes(hass, "binary_sensor.main_floor_ap_status")
    second = _parity_state_attributes(hass, "binary_sensor.main_floor_ap_status")

    assert first == second
    assert measure_bytes(first) == measure_bytes(second)


@pytest.mark.parametrize("switch_ports", [10, 48])
async def test_switch_status_port_counts_fit_unmarked(
    hass: HomeAssistant, switch_ports: int
) -> None:
    """Test 10-port and 48-port switch maps fit both budgets unmarked."""
    await _setup_parity_entry(
        hass, _parity_payload(switch_ports=switch_ports, tagged_vlans=3)
    )

    entity_id = "binary_sensor.core_switch_switch_status"
    attributes = _parity_state_attributes(hass, entity_id)

    assert ATTR_DETAILS_TRUNCATED not in attributes
    assert len(attributes["ports"]) == switch_ports
    assert attributes["ports"]["1"]["network"] == "Office LAN"
    assert measure_bytes(attributes) <= ATTRIBUTE_BUDGET_BYTES
    assert measure_bytes(_ha_envelope(entity_id, attributes)) < HA_STATE_BUDGET_BYTES


async def test_switch_multibyte_vlan_names_fit_unmarked(
    hass: HomeAssistant,
) -> None:
    """Test 48 ports sharing a 90-byte multibyte VLAN name fit unmarked.

    The budget measures UTF-8 bytes like the HA encoder: 45 ``é`` characters
    count 90 bytes, not 270. ASCII-escaped measurement would shed ports HA
    itself would have kept.
    """
    payload = _parity_payload(switch_ports=48, tagged_vlans=3)
    network_config = payload["networkConfig"]
    assert isinstance(network_config, dict)
    interface = network_config["interface"]
    assert isinstance(interface, dict)
    vlan = interface["vlan"]
    assert isinstance(vlan, dict)
    bond = vlan["bond0.10"]
    assert isinstance(bond, dict)
    meta = bond["meta"]
    assert isinstance(meta, dict)
    meta["name"] = "é" * 45
    assert len(("é" * 45).encode("utf-8")) == 90
    await _setup_parity_entry(hass, payload)

    entity_id = "binary_sensor.core_switch_switch_status"
    attributes = _parity_state_attributes(hass, entity_id)

    assert ATTR_DETAILS_TRUNCATED not in attributes
    assert len(attributes["ports"]) == 48
    assert attributes["ports"]["1"]["network"] == "é" * 45
    assert measure_bytes(attributes) <= ATTRIBUTE_BUDGET_BYTES
    assert measure_bytes(_ha_envelope(entity_id, attributes)) < HA_STATE_BUDGET_BYTES


async def test_switch_status_large_vlan_lists_shed_with_marker(
    hass: HomeAssistant,
) -> None:
    """Test oversized tagged VLAN lists trim to the mapping cap and mark."""
    await _setup_parity_entry(hass, _parity_payload(switch_ports=4, tagged_vlans=3000))

    entity_id = "binary_sensor.core_switch_switch_status"
    attributes = _parity_state_attributes(hass, entity_id)

    assert attributes[ATTR_DETAILS_TRUNCATED] is True
    assert len(attributes["ports"]["1"]["tagged"]) == 20
    assert set(attributes["ports"]) == {"1", "2", "3", "4"}
    assert attributes["ports"]["1"]["network"] == "Office LAN"
    assert measure_bytes(attributes) <= ATTRIBUTE_BUDGET_BYTES
    assert measure_bytes(_ha_envelope(entity_id, attributes)) < HA_STATE_BUDGET_BYTES


async def test_switch_status_serializes_deterministically(
    hass: HomeAssistant,
) -> None:
    """Test repeated polls of the same switch content measure identically."""
    await _setup_parity_entry(hass, _parity_payload(switch_ports=10, tagged_vlans=3))

    entity_id = "binary_sensor.core_switch_switch_status"
    first = _parity_state_attributes(hass, entity_id)
    second = _parity_state_attributes(hass, entity_id)

    assert first == second
    assert measure_bytes(first) == measure_bytes(second)


def _full_gold_record(port: str) -> dict[str, Any]:
    """Return one Gold port record with real extension values."""
    return {
        "link": "up",
        "speed_mbps": 1000,
        "mac": "20:6D:31:01:5E:DD",
        "duplex": "full",
        "link_drops": 3,
        "errors": 6,
    }


def test_gold_port_extensions_shed_as_group() -> None:
    """Test Gold extensions shed together while original rows survive.

    A moderately oversized map fits once the extension fields drop, so the
    new additions (flags, fan, boot pair) stay published and marked only by
    the extension shed.
    """
    ports = {f"eth{i}": _full_gold_record(f"eth{i}") for i in range(120)}
    attributes: dict[str, Any] = {
        "ports": ports,
        "stp_enabled": True,
        "fan_speed_rpm": 2500,
        "booted_at": "2026-06-22T01:33:00+00:00",
        "booted_at_timestamp": 1774285600,
    }
    assert measure_bytes(attributes) > ATTRIBUTE_BUDGET_BYTES

    fitted = apply_budget(
        attributes,
        (
            drop_gold_port_extensions("ports"),
            suppress_keys(
                "stp_enabled",
                "fan_speed_rpm",
                "booted_at",
                "booted_at_timestamp",
            ),
        ),
    )

    assert fitted[ATTR_DETAILS_TRUNCATED] is True
    assert len(fitted["ports"]) == 120
    for record in fitted["ports"].values():
        assert set(record) == {"link", "speed_mbps", "mac"}
    assert fitted["stp_enabled"] is True
    assert fitted["fan_speed_rpm"] == 2500
    assert fitted["booted_at_timestamp"] == 1774285600
    assert measure_bytes(fitted) <= ATTRIBUTE_BUDGET_BYTES


def test_drop_trailing_records_pops_numerically_last() -> None:
    """Test digit port keys shed in numeric order, not lexical order.

    Lexicographic order would shed ``"9"`` before ``"10"``. The order key
    sorts digits by value, and prefix selection keeps a 1-based numeric
    prefix while the numerically-last records shed first.
    """
    from custom_components.firewalla_local.helpers.attribute_budget import (
        _record_order_key,
    )

    assert sorted(["1", "9", "10", "11", "12", "eth0"], key=_record_order_key) == [
        "1",
        "9",
        "10",
        "11",
        "12",
        "eth0",
    ]

    ports = {str(port): {"link": "up", "note": "x" * 1090} for port in range(1, 13)}
    attributes: dict[str, Any] = {"ports": ports}
    assert measure_bytes(attributes) > ATTRIBUTE_BUDGET_BYTES

    fitted = apply_budget(attributes, (drop_trailing_records("ports"),))
    survivors = list(fitted["ports"])

    assert fitted[ATTR_DETAILS_TRUNCATED] is True
    assert len(survivors) < 12
    assert survivors == [str(port) for port in range(1, len(survivors) + 1)]
    assert "12" not in fitted["ports"]
    shed_next = str(len(survivors) + 1)
    assert (
        measure_bytes(
            {
                **fitted,
                "ports": {
                    **fitted["ports"],
                    shed_next: {"link": "up", "note": "x" * 1090},
                },
            }
        )
        > ATTRIBUTE_BUDGET_BYTES
    )
    assert measure_bytes(fitted) <= ATTRIBUTE_BUDGET_BYTES


def test_prefix_selection_bounds_measurements() -> None:
    """Test shedding a 150-port map converges in a bounded measurement count.

    Bounded prefix selection binary-searches the largest fitting prefix, so
    one call converges in ``ceil(log2(N + 1))`` measurements instead of
    re-serializing per dropped record — and the prefix is exact to the byte.
    """
    import custom_components.firewalla_local.helpers.attribute_budget as budget

    ports = {f"eth{i}": {"link": "up", "note": "x" * 100} for i in range(150)}
    attributes: dict[str, Any] = {"ports": ports}
    assert measure_bytes(attributes) > ATTRIBUTE_BUDGET_BYTES

    calls = 0
    real_measure = budget.measure_bytes

    def _counting_measure(candidate: Mapping[str, Any]) -> int:
        nonlocal calls
        calls += 1
        return real_measure(candidate)

    budget.measure_bytes = _counting_measure
    try:
        fitted = apply_budget(attributes, (drop_trailing_records("ports"),))
    finally:
        budget.measure_bytes = real_measure

    assert calls <= 12
    assert fitted[ATTR_DETAILS_TRUNCATED] is True
    assert measure_bytes(fitted) <= ATTRIBUTE_BUDGET_BYTES
    next_record = {"link": "up", "note": "x" * 100}
    assert (
        real_measure({**fitted, "ports": {**fitted["ports"], "eth150": next_record}})
        > ATTRIBUTE_BUDGET_BYTES
    )


async def test_ap_status_sheds_ports_with_marker(
    hass: HomeAssistant,
) -> None:
    """Test an oversized AP port map sheds trailing ports and marks."""
    payload = _parity_payload(switch_ports=0)
    assert isinstance(payload["assets"], dict)
    assert isinstance(payload["assets"]["asset-ap-1"], dict)
    payload["assets"]["asset-ap-1"]["eths"] = {
        f"eth{i}": {
            "connected": True,
            "linkState": "up",
            "linkSpeed": 2500,
            "txBytes": 1000,
            "rxBytes": 2000,
        }
        for i in range(150)
    }
    await _setup_parity_entry(hass, payload)

    entity_id = "binary_sensor.main_floor_ap_status"
    attributes = _parity_state_attributes(hass, entity_id)

    assert attributes[ATTR_DETAILS_TRUNCATED] is True
    assert attributes[ATTR_AP_PORTS]
    assert len(attributes[ATTR_AP_PORTS]) < 150
    assert attributes["uplink_mac"] == "7c:10:c9:11:22:33"
    assert measure_bytes(attributes) <= ATTRIBUTE_BUDGET_BYTES
    assert measure_bytes(_ha_envelope(entity_id, attributes)) < HA_STATE_BUDGET_BYTES


async def test_system_status_bounds_overlong_gold_duplex_with_marker(
    hass: HomeAssistant,
) -> None:
    """Test a 150-byte Gold duplex is bounded and marks the dictionary."""
    payload = _parity_payload(switch_ports=0)
    payload["nicStates"] = {
        "eth0": {
            "carrier": "1",
            "speed": 1000,
            "address": "20:6D:31:01:5E:DD",
            "duplex": "x" * 150,
            "linkDown": 0,
            "rxError": 0,
            "txError": 0,
            "crcError": 0,
        }
    }
    await _setup_parity_entry(hass, payload)

    entity_id = "binary_sensor.firewalla_system_status"
    attributes = _parity_state_attributes(hass, entity_id)

    duplex = attributes[ATTR_SYSTEM_PORTS]["eth0"]["duplex"]
    assert isinstance(duplex, str)
    assert len(duplex.encode("utf-8")) <= 128
    assert attributes[ATTR_DETAILS_TRUNCATED] is True
    assert measure_bytes(attributes) <= ATTRIBUTE_BUDGET_BYTES
    assert measure_bytes(_ha_envelope(entity_id, attributes)) < HA_STATE_BUDGET_BYTES


async def test_switch_status_skips_overlong_port_key_with_marker(
    hass: HomeAssistant,
) -> None:
    """Test a 129-digit configured switch port key is skipped and marked."""
    payload = _parity_payload(switch_ports=4, tagged_vlans=3)
    network_config = payload["networkConfig"]
    assert isinstance(network_config, dict)
    port_settings = network_config["apc"]["assets"]["asset-sw-1"]["switchSysConfig"][
        "portSettings"
    ]
    assert isinstance(port_settings, dict)
    port_settings["1" * 129] = {"pvid": 1, "untagged": [], "tagged": []}
    await _setup_parity_entry(hass, payload)

    entity_id = "binary_sensor.core_switch_switch_status"
    attributes = _parity_state_attributes(hass, entity_id)

    assert attributes[ATTR_DETAILS_TRUNCATED] is True
    assert set(attributes["ports"]) == {"1", "2", "3", "4"}
    assert attributes["ports"]["1"]["network"] == "Office LAN"
    assert measure_bytes(attributes) <= ATTRIBUTE_BUDGET_BYTES
    assert measure_bytes(_ha_envelope(entity_id, attributes)) < HA_STATE_BUDGET_BYTES


def _switch_health_attributes(
    hass: HomeAssistant, entry: MockConfigEntry
) -> dict[Any, Any]:
    """Return integration attributes for the parity Switch Health entity."""
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(
        "binary_sensor",
        DOMAIN,
        f"{entry.entry_id}_switch_asset-sw-1_health_binary_sensor",
    )
    assert entity_id is not None
    state = hass.states.get(entity_id)
    assert state is not None
    return _integration_attributes(dict(state.attributes))


@pytest.mark.parametrize("switch_ports", [10, 48])
async def test_switch_status_live_ports_fit_unmarked(
    hass: HomeAssistant, switch_ports: int
) -> None:
    """Test live 10-port and 48-port switch maps fit both budgets unmarked."""
    await _setup_parity_entry(
        hass,
        _parity_payload(
            switch_ports=switch_ports,
            tagged_vlans=3,
            switch_live=True,
            switch_topology=True,
        ),
    )

    entity_id = "binary_sensor.core_switch_switch_status"
    attributes = _parity_state_attributes(hass, entity_id)

    assert ATTR_DETAILS_TRUNCATED not in attributes
    assert len(attributes["ports"]) == switch_ports
    assert attributes["ports"]["1"]["link"] == "up"
    assert attributes["ports"]["1"]["speed_mbps"] == 2500
    assert attributes["ports"]["1"]["network"] == "Office LAN"
    assert attributes["cpu_usage_percent"] == 19.0
    assert attributes["free_memory_percent"] == 25.0
    assert attributes["uptime_seconds"] == 86400
    assert attributes["switch_agent_version"] == "1.12.0"
    assert attributes["switch_live_firmware_version"] == "1.12.0"
    assert attributes["poe_budget_util"] == 114
    assert attributes["uplink_port"] == 1
    assert attributes["upstream_type"] == "firewalla"
    assert attributes["upstream_mac"] == "aa:bb:cc:dd:ee:00"
    assert attributes["upstream_name"] == "Firewalla"
    assert attributes["upstream_port"] == 48
    assert measure_bytes(attributes) <= ATTRIBUTE_BUDGET_BYTES
    assert measure_bytes(_ha_envelope(entity_id, attributes)) < HA_STATE_BUDGET_BYTES


async def test_switch_health_fits_unmarked(hass: HomeAssistant) -> None:
    """Test the Switch Health dictionary fits both budgets unmarked."""
    entry = await _setup_parity_entry(
        hass, _parity_payload(switch_ports=10, tagged_vlans=3, switch_live=True)
    )

    attributes = _switch_health_attributes(hass, entry)
    assert attributes["healthy"] == "Healthy"
    assert ATTR_DETAILS_TRUNCATED not in attributes
    assert measure_bytes(attributes) <= ATTRIBUTE_BUDGET_BYTES


async def test_switch_status_live_oversized_sheds_with_marker(
    hass: HomeAssistant,
) -> None:
    """Test an oversized live switch map sheds trailing ports and marks."""
    await _setup_parity_entry(
        hass, _parity_payload(switch_ports=150, tagged_vlans=3, switch_live=True)
    )

    entity_id = "binary_sensor.core_switch_switch_status"
    attributes = _parity_state_attributes(hass, entity_id)

    assert attributes[ATTR_DETAILS_TRUNCATED] is True
    assert 0 < len(attributes["ports"]) < 150
    assert attributes["cpu_usage_percent"] == 19.0
    assert measure_bytes(attributes) <= ATTRIBUTE_BUDGET_BYTES
    assert measure_bytes(_ha_envelope(entity_id, attributes)) < HA_STATE_BUDGET_BYTES


async def test_alarm_active_out_of_range_epochs_read_as_absent(
    hass: HomeAssistant,
) -> None:
    """Epochs outside datetime range surface as nulls, never ValueError."""
    huge = 10**18
    payload = _parity_payload(with_security=True)
    payload["recentBlockStatsAggr"] = [
        {"ts": huge, "blockStats": [{"key": "ads", "destCnt": 9, "deviceCnt": 1}]}
    ]
    payload["dailyInboundBlockStats"] = [
        {
            "ts": huge,
            "countryCnt": 1,
            "records": [{"country": "US", "cnt": 9}],
        }
    ]
    scan_result = payload["weakPasswordScanResult"]
    assert isinstance(scan_result, dict)
    scan_result["lastCompletedScanTs"] = huge
    await _setup_parity_entry(hass, payload)

    entity_id = "binary_sensor.firewalla_alarm_active"
    attributes = _parity_state_attributes(hass, entity_id)

    assert attributes[ATTR_ALARM_BLOCKED_DESTINATIONS_TODAY] is None
    assert attributes[ATTR_ALARM_BLOCKED_INBOUND_TODAY] is None
    assert measure_bytes(attributes) <= ATTRIBUTE_BUDGET_BYTES
    assert measure_bytes(_ha_envelope(entity_id, attributes)) < HA_STATE_BUDGET_BYTES


def _worked_parity_snapshot(
    *, fan_speed_rpm: int = 1850, disk_mounts: int = 2
) -> FirewallaRuntimeSnapshot:
    """Return a FirewallaRuntimeSnapshot with D mounts and F=1 fan speed."""
    base = _snapshot()
    mounts = tuple(
        FirewallaDiskUsageInput(
            mount="/" if i == 0 else f"/data{'' if i == 1 else i}",
            capacity_ratio=0.42 + i * 0.05,
            used_bytes=420_000_000.0,
            size_bytes=1_000_000_000.0,
        )
        for i in range(disk_mounts)
    )
    return FirewallaRuntimeSnapshot(
        appliance_identity=base.appliance_identity,
        appliance_runtime=FirewallaApplianceRuntimeInput(
            uptime_seconds=86400,
            fan_speed_rpm=fan_speed_rpm,
            disk_usages=mounts,
        ),
        policy_rules=base.policy_rules,
        exception_rule_count=base.exception_rule_count,
        hosts=base.hosts,
    )


def _worked_parity_payload(
    *,
    switch_ports: int = 10,
    tagged_vlans: int = 2,
    wan_count: int = 2,
    wan_plans: int = 1,
    oversized: bool = False,
) -> dict[str, Any]:
    """Return synthetic payload for A=2,B=6,P=4,Q=3,D=2,F=1,G=4,W=2,L=1,K=1,R=10."""
    base = _parity_payload(
        switch_ports=switch_ports,
        tagged_vlans=tagged_vlans,
        with_security=True,
        with_settings=True,
        switch_live=True,
        switch_topology=True,
        wan_count=wan_count,
    )
    # L=1 (or wan_plans) enabled positive data plan
    if "dataUsagePlan" in base and isinstance(base["dataUsagePlan"], dict):
        wan_confs = base["dataUsagePlan"].get("wanConfs", {})
        for idx in range(wan_plans + 1, wan_count + 1):
            wan_confs.pop(f"wan-uuid-{idx}", None)

    # G=4 Gold physical ports
    base["nicStates"] = {
        f"eth{i}": {
            "carrier": "1",
            "speed": 1000,
            "address": f"02:00:00:00:40:0{i}",
            "duplex": "full",
            "linkDown": 0,
            "rxError": 0,
            "txError": 0,
            "crcError": 0,
        }
        for i in range(4)
    }

    # A=2 real APs (B=6 live bands, P=4 AP eths), K=1 switch (R=switch_ports)
    apc = base["networkConfig"]["apc"]
    apc["assets"]["asset-ap-2"] = {
        "mac": "02:00:00:00:01:02",
        "model": "fwap-D",
        "sysConfig": {"name": "AP Two"},
    }
    # Q=3 enabled SSID profiles
    apc["profile"] = {
        f"ssid-{i}": {
            "ssid": f"TestNet-{i}",
            "enabled": True,
            "band": ["2g", "5g"],
            "encryption": "wpa2",
            "wpa3": True,
        }
        for i in range(1, 4)
    }
    for ap_id, ap_mac in (
        ("asset-ap-1", "02:00:00:00:01:01"),
        ("asset-ap-2", "02:00:00:00:01:02"),
    ):
        base["assets"][ap_id] = {
            "mac": ap_mac,
            "healthy": "Healthy",
            "activeUplink": "eth1",
            "eths": {
                "eth0": {"connected": True, "linkState": "up", "linkSpeed": 2500},
                "eth1": {"connected": False, "linkState": "down", "linkSpeed": 0},
            },
            "wifis": {
                "wifi0": {"band": "2g", "temp": 41},
                "wifi1": {"band": "5g", "temp": 44},
                "wifi2": {"band": "6g", "temp": 46},
            },
            "ecmConnCount": 7,
        }

    if oversized:
        # Combined oversized D9 pressure: multibyte labels, escaping, malformed rows
        apc["assets"]["asset-ap-1"]["sysConfig"]["name"] = 'AP-"é"' * 30
        apc["assets"]["asset-sw-1"]["sysConfig"]["name"] = 'SW-\\"é\\"' * 30
        apc["profile"]["ssid-1"]["ssid"] = 'SSID-"é"' * 30
        base["assets"]["asset-ap-1"]["bad_row"] = [None, {"broken": True}]
        base["weakPasswordScanResult"]["tasks"]["task-1"]["results"] = [
            {"host": f'weak-"é"-{index:03d}', "result": [{"user": "root"}]}
            for index in range(60)
        ]
        base["recentBlockStatsAggr"][0]["blockStats"] = [
            {"key": f'cat-"é"-{index:03d}', "destCnt": 1000 - index, "deviceCnt": index}
            for index in range(60)
        ]
        base["dailyInboundBlockStats"][0]["records"] = [
            {"country": f"C{index:02d}", "cnt": 100 - index} for index in range(40)
        ]
        base["scan"]["upnp"] = [
            {
                "enabled": True,
                "protocol": "TCP",
                "public": {"port": 8000 + index},
                "private": {"host": f'dev-"é"-{index:03d}', "port": 80},
                "description": f'Map \\"é\\" {index:03d}',
            }
            for index in range(60)
        ]

    return base


async def test_worked_parity_fixture_entity_counts_and_lifecycle(
    hass: HomeAssistant,
) -> None:
    """Reconcile worked fixture counts, attributes, and full lifecycle."""
    # Plan formula: 10 + D + F + 4G + 12A + 3B + 4P + 7Q + 3W + 2L + 2K + 2R
    # with A=2, B=6, P=4, Q=3, D=2, F=1, G=4, W=2, L=1, K=1, R=10:
    sensors_saved = (
        10 + 2 + 1 + 3 * 4 + 12 * 2 + 3 * 6 + 3 * 4 + 7 * 3 + 3 * 2 + 2 * 1 + 2 * 1 + 10
    )
    binary_saved = 4 + 4 + 10
    assert sensors_saved == 120
    assert binary_saved == 18
    assert sensors_saved + binary_saved == 138

    payload = _worked_parity_payload()
    snapshot = _worked_parity_snapshot()
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="Firewalla (192.0.2.1)",
        data=_entry_data(),
        options={},
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            side_effect=lambda *args, **kwargs: snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        entity_registry = er.async_get(hass)
        entries = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
        by_domain: dict[str, list[str]] = {}
        by_uid: dict[str, er.RegistryEntry] = {}
        for item in entries:
            by_domain.setdefault(item.domain, []).append(item.unique_id)
            by_uid[item.unique_id] = item

        # 15 binary_sensor (3 core, 3 net [1 LAN + 2 WAN], 3 SSID, 4 AP, 2 Switch)
        # + 11 sensor (1 alarm_count + 5 per WAN * 2) + 3 switch + 1 button = 30.
        assert len(by_domain["binary_sensor"]) == 15
        assert len(by_domain["sensor"]) == 11
        assert len(by_domain["switch"]) == 3
        assert len(by_domain["button"]) == 1
        assert by_domain.get("device_tracker", []) == []
        assert len(entries) == 30
        initial_uids = set(by_uid)

        # Incremental vs destination ba289e3 (K=1, Tdst=0): only switch health is new.
        sw_health_uid = f"{entry.entry_id}_switch_asset-sw-1_health_binary_sensor"
        sw_status_uid = f"{entry.entry_id}_ap_asset-sw-1_system_status_binary_sensor"
        assert sw_health_uid in by_uid
        assert sw_status_uid in by_uid

        # Verify every parameter landed in live entity states/attributes.
        sys_attrs = _parity_state_attributes(
            hass, "binary_sensor.firewalla_system_status"
        )
        assert len(sys_attrs[ATTR_SYSTEM_PORTS]) == 4
        assert sys_attrs[ATTR_SYSTEM_FAN_SPEED_RPM] == 1850
        assert len(sys_attrs[ATTR_SYSTEM_DISK_USAGE_PERCENT_BY_MOUNT]) == 2
        wan_usage = sys_attrs[ATTR_SYSTEM_CURRENT_WAN_USAGE]
        assert len(wan_usage) == 2
        assert (
            sum(
                1
                for item in wan_usage.values()
                if isinstance(item.get("data_plan"), dict)
            )
            == 1
        )

        ap1_uid = f"{entry.entry_id}_ap_asset-ap-1_system_status_binary_sensor"
        ap2_uid = f"{entry.entry_id}_ap_asset-ap-2_system_status_binary_sensor"
        ap1_attrs = _parity_state_attributes(hass, by_uid[ap1_uid].entity_id)
        ap2_attrs = _parity_state_attributes(hass, by_uid[ap2_uid].entity_id)
        assert (
            sum(
                1
                for band in ("2g", "5g", "6g")
                if f"radio_temperature_{band}" in ap1_attrs
            )
            + sum(
                1
                for band in ("2g", "5g", "6g")
                if f"radio_temperature_{band}" in ap2_attrs
            )
            == 6
        )
        assert len(ap1_attrs[ATTR_AP_PORTS]) + len(ap2_attrs[ATTR_AP_PORTS]) == 4

        ap1_health_state = hass.states.get(
            by_uid[f"{entry.entry_id}_ap_asset-ap-1_health_binary_sensor"].entity_id
        )
        ap2_health_state = hass.states.get(
            by_uid[f"{entry.entry_id}_ap_asset-ap-2_health_binary_sensor"].entity_id
        )
        assert ap1_health_state is not None and ap1_health_state.state == "off"
        assert ap2_health_state is not None and ap2_health_state.state == "off"

        sw_status_attrs = _parity_state_attributes(
            hass, by_uid[sw_status_uid].entity_id
        )
        assert len(sw_status_attrs["ports"]) == 10
        assert sw_status_attrs["poe_budget_util"] == 114
        sw_health_state = hass.states.get(by_uid[sw_health_uid].entity_id)
        assert sw_health_state is not None and sw_health_state.state == "off"

        states_before_reload: dict[str, str] = {}
        for item in entries:
            state = hass.states.get(item.entity_id)
            assert state is not None
            states_before_reload[item.entity_id] = state.state

        # Refresh: mutate payload & snapshot and verify live state updates.
        payload["assets"]["asset-ap-1"]["ecmConnCount"] = 19
        snapshot = _worked_parity_snapshot(fan_speed_rpm=2100)
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        assert (
            _parity_state_attributes(hass, "binary_sensor.firewalla_system_status")[
                ATTR_SYSTEM_FAN_SPEED_RPM
            ]
            == 2100
        )
        assert (
            _parity_state_attributes(hass, by_uid[ap1_uid].entity_id)[
                "active_connections"
            ]
            == 19
        )

        # Reload: verify exact unique_id set & available states match.
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        reloaded_entries = er.async_entries_for_config_entry(
            entity_registry, entry.entry_id
        )
        assert {item.unique_id for item in reloaded_entries} == initial_uids
        for item in reloaded_entries:
            state = hass.states.get(item.entity_id)
            assert state is not None
            assert state.state == states_before_reload[item.entity_id]

        # Unload: verify entry unloads cleanly and entity states become unavailable.
        assert await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.NOT_LOADED
        for item in reloaded_entries:
            state = hass.states.get(item.entity_id)
            assert state is not None and state.state == "unavailable"


async def test_minimal_box_fixture_no_wireless_no_plans_no_fan_no_trackers(
    hass: HomeAssistant,
) -> None:
    """A minimal box with no wireless, plans, fan, or trackers stays clean."""
    payload: dict[str, Any] = {
        "policyRules": [],
        "hosts": [],
        "nicStates": {
            "eth0": {"carrier": "1", "speed": 1000, "address": "02:00:00:00:40:00"}
        },
    }
    entry = await _setup_parity_entry(hass, payload)
    entity_registry = er.async_get(hass)
    entries = er.async_entries_for_config_entry(entity_registry, entry.entry_id)

    assert len(entries) == 5
    sys_attrs = _parity_state_attributes(hass, "binary_sensor.firewalla_system_status")
    assert sys_attrs.get(ATTR_SYSTEM_FAN_SPEED_RPM) is None
    assert sys_attrs.get("current_wan_usage", {}) == {}
    assert measure_bytes(sys_attrs) <= ATTRIBUTE_BUDGET_BYTES


async def test_combined_recorder_and_d9_budget_across_all_anchors(
    hass: HomeAssistant,
) -> None:
    """All anchors stay within D9 12,288 B / 16,384 B across typical & oversized."""
    for label, payload, snapshot in (
        ("typical", _worked_parity_payload(), _worked_parity_snapshot()),
        (
            "oversized",
            _worked_parity_payload(
                switch_ports=48,
                tagged_vlans=80,
                wan_count=6,
                wan_plans=6,
                oversized=True,
            ),
            _worked_parity_snapshot(fan_speed_rpm=2400, disk_mounts=8),
        ),
    ):
        entry = MockConfigEntry(
            domain=DOMAIN,
            unique_id=f"license-{label}",
            title=f"Firewalla ({label})",
            data=_entry_data(),
            options={CONF_DEVICE_TRACKERS: ["AA:BB:CC:DD:EE:00"]},
        )
        entry.add_to_hass(hass)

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

            entity_registry = er.async_get(hass)
            first_poll: dict[str, dict[Any, Any]] = {}
            domains_seen: set[str] = set()
            for item in er.async_entries_for_config_entry(
                entity_registry, entry.entry_id
            ):
                if item.domain not in ("binary_sensor", "device_tracker"):
                    continue
                domains_seen.add(item.domain)
                attrs = _parity_state_attributes(hass, item.entity_id)
                raw_bytes = measure_bytes(attrs)
                ha_bytes = measure_bytes(_ha_envelope(item.entity_id, attrs))
                truncated = bool(attrs.get(ATTR_DETAILS_TRUNCATED))
                print(
                    f"D9_ANCHOR {label} {item.entity_id} "
                    f"raw={raw_bytes} ha={ha_bytes} truncated={truncated}"
                )
                assert raw_bytes <= ATTRIBUTE_BUDGET_BYTES, (
                    label,
                    item.entity_id,
                    raw_bytes,
                )
                assert ha_bytes < HA_STATE_BUDGET_BYTES, (
                    label,
                    item.entity_id,
                    ha_bytes,
                )
                first_poll[item.entity_id] = attrs

            assert "device_tracker" in domains_seen
            assert "binary_sensor" in domains_seen
            assert len(first_poll) >= 12
            if label == "oversized":
                assert any(
                    bool(attrs.get(ATTR_DETAILS_TRUNCATED))
                    for attrs in first_poll.values()
                )

            await entry.runtime_data.coordinator.async_refresh()
            await hass.async_block_till_done()
            for entity_id, prev_attrs in first_poll.items():
                cur = {
                    k: v
                    for k, v in _parity_state_attributes(hass, entity_id).items()
                    if not k.startswith("runtime_data_updated_at")
                }
                prev = {
                    k: v
                    for k, v in prev_attrs.items()
                    if not k.startswith("runtime_data_updated_at")
                }
                assert cur == prev

            assert await hass.config_entries.async_unload(entry.entry_id)
            await hass.async_block_till_done()


async def test_upgrade_compatibility_from_ba289e3_preserves_ids_and_defaults(
    hass: HomeAssistant,
) -> None:
    """Upgrading from ba289e3 defaults auto trackers off and keeps Switch Status ID."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        title="Firewalla (192.0.2.1)",
        data=_entry_data(),
        options={},
    )
    entry.add_to_hass(hass)
    assert CONF_WIFI_CLIENT_TRACKERS not in entry.options
    assert CONF_WIRED_CLIENT_TRACKERS not in entry.options
    assert get_enabled_wifi_client_trackers(entry.options) is False
    assert get_enabled_wired_client_trackers(entry.options) is False

    entity_registry = er.async_get(hass)
    switch_uid = f"{entry.entry_id}_ap_asset-sw-1_system_status_binary_sensor"
    existing_switch_status = entity_registry.async_get_or_create(
        "binary_sensor",
        DOMAIN,
        switch_uid,
        config_entry=entry,
    )

    payload = _worked_parity_payload()
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_worked_parity_snapshot(),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    entries = er.async_entries_for_config_entry(entity_registry, entry.entry_id)
    matching_switch = [item for item in entries if item.unique_id == switch_uid]
    assert len(matching_switch) == 1
    assert matching_switch[0].entity_id == existing_switch_status.entity_id

    switch_state = hass.states.get(existing_switch_status.entity_id)
    assert switch_state is not None and switch_state.state != "unavailable"
    assert switch_state.attributes.get("switch_name") == "Core Switch"
    assert len(switch_state.attributes.get("ports", {})) == 10
    assert CONF_WIFI_CLIENT_TRACKERS not in entry.options
    assert CONF_WIRED_CLIENT_TRACKERS not in entry.options
    assert not any(item.domain == "device_tracker" for item in entries)
