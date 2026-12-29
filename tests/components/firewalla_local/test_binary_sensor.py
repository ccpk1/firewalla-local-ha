"""Tests for Firewalla Local binary sensors."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_component import async_update_entity
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.firewalla_local.const import (
    ATTR_ALARM_ACTIVE_COUNT,
    ATTR_ALARM_BLOCKED_DESTINATIONS_TODAY,
    ATTR_ALARM_BLOCKED_INBOUND_TODAY,
    ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT,
    ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT_TIMESTAMP,
    ATTR_ALARM_UPNP_MAPPINGS,
    ATTR_ALARM_WEAK_PASSWORDS,
    ATTR_AP_ACTIVE_CONNECTIONS,
    ATTR_AP_BACKHAUL_STATE,
    ATTR_AP_BOOTED_AT,
    ATTR_AP_BOOTED_AT_TIMESTAMP,
    ATTR_AP_CHANNEL_2G,
    ATTR_AP_CHANNEL_5G,
    ATTR_AP_CHANNEL_6G,
    ATTR_AP_CHANNEL_WIDTH_2G,
    ATTR_AP_CHANNEL_WIDTH_5G,
    ATTR_AP_CHANNEL_WIDTH_6G,
    ATTR_AP_CLIENT_COUNT,
    ATTR_AP_CLIENT_COUNT_2G,
    ATTR_AP_CLIENT_COUNT_5G,
    ATTR_AP_CLIENT_COUNT_6G,
    ATTR_AP_COUNTRY,
    ATTR_AP_CPU_USAGE_PERCENT,
    ATTR_AP_DISABLE_ACL,
    ATTR_AP_FIRMWARE_VERSION,
    ATTR_AP_FREE_MEMORY_PERCENT,
    ATTR_AP_FREE_STORAGE_PERCENT,
    ATTR_AP_HEALTHY,
    ATTR_AP_HEALTHY_SINCE_AT,
    ATTR_AP_HEALTHY_SINCE_AT_TIMESTAMP,
    ATTR_AP_LAST_CONFIG_APPLIED_AT,
    ATTR_AP_LAST_CONFIG_APPLIED_AT_TIMESTAMP,
    ATTR_AP_LAST_FIRMWARE_UPDATE_AT,
    ATTR_AP_LAST_FIRMWARE_UPDATE_AT_TIMESTAMP,
    ATTR_AP_LATENCY_MS,
    ATTR_AP_LED,
    ATTR_AP_LOAD_1M,
    ATTR_AP_LOAD_5M,
    ATTR_AP_LOAD_15M,
    ATTR_AP_MESH_MODE,
    ATTR_AP_MODEL,
    ATTR_AP_NAME,
    ATTR_AP_PAUSE_WIFI,
    ATTR_AP_PORTS,
    ATTR_AP_RADIO_TEMPERATURE_2G,
    ATTR_AP_RADIO_TEMPERATURE_5G,
    ATTR_AP_RADIO_TEMPERATURE_6G,
    ATTR_AP_TIMEZONE,
    ATTR_AP_TX_POWER,
    ATTR_AP_TX_POWER_2G,
    ATTR_AP_TX_POWER_5G,
    ATTR_AP_TX_POWER_6G,
    ATTR_AP_UPLINK_MAC,
    ATTR_AP_UPLINK_SPEED_MBPS,
    ATTR_AP_UPSTREAM_RSSI,
    ATTR_AP_UPSTREAM_RX_RATE,
    ATTR_AP_UPSTREAM_TX_RATE,
    ATTR_DETAILS_TRUNCATED,
    ATTR_INTEGRATION,
    ATTR_NETWORK_BLOCK_ICMP,
    ATTR_NETWORK_DHCP,
    ATTR_NETWORK_DNS_SERVERS,
    ATTR_NETWORK_ENABLED,
    ATTR_NETWORK_GATEWAY,
    ATTR_NETWORK_HOST_COUNT,
    ATTR_NETWORK_IPV4_ADDRESSES,
    ATTR_NETWORK_IPV4_SUBNETS,
    ATTR_NETWORK_KIND,
    ATTR_NETWORK_MDNS_RELAY,
    ATTR_NETWORK_PORTS,
    ATTR_NETWORK_SSDP_RELAY,
    ATTR_NETWORK_TOP_TALKERS,
    ATTR_NETWORK_USAGE,
    ATTR_NETWORK_VLAN_ID,
    ATTR_PURPOSE,
    ATTR_SSID_BAND,
    ATTR_SSID_CLIENT_COUNT,
    ATTR_SSID_ENCRYPTION,
    ATTR_SSID_INTERFACE,
    ATTR_SSID_NAME,
    ATTR_SSID_PAUSED,
    ATTR_SSID_RECEIVED_BYTES_2G,
    ATTR_SSID_RECEIVED_BYTES_5G,
    ATTR_SSID_RECEIVED_BYTES_6G,
    ATTR_SSID_TRANSMITTED_BYTES_2G,
    ATTR_SSID_TRANSMITTED_BYTES_5G,
    ATTR_SSID_TRANSMITTED_BYTES_6G,
    ATTR_SSID_VLAN_ID,
    ATTR_SSID_WPA3,
    ATTR_SWITCH_FIRMWARE_VERSION,
    ATTR_SWITCH_IP_ADDRESS,
    ATTR_SWITCH_MODEL,
    ATTR_SWITCH_NAME,
    ATTR_SWITCH_PORTS,
    ATTR_SYSTEM_AUTO_UPGRADE,
    ATTR_SYSTEM_BLUETOOTH_MAC,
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
    ATTR_SYSTEM_TIMEZONE,
    ATTR_SYSTEM_WAN_ROUTING,
    ATTR_SYSTEM_WIFI_AUTO_OPTIMIZE,
    ATTR_SYSTEM_WIFI_AUTO_STEER,
    ATTR_SYSTEM_WIFI_DFS_CHANNELS,
    ATTR_WAN_FAILOVER_ACTIVE_WAN,
    ATTR_WAN_FAILOVER_MODE,
    ATTR_WAN_FAILOVER_PRIMARY,
    ATTR_WAN_HEALTH,
    ATTR_WAN_IN_USE,
    ATTR_WAN_READY,
    ATTR_WAN_ROLE,
    ATTR_WATCHED_DEVICE_CONNECTION_TYPE,
    ATTR_WATCHED_DEVICE_DOWNLOAD_USAGE,
    ATTR_WATCHED_DEVICE_HOST_GROUP,
    ATTR_WATCHED_DEVICE_IP_ADDRESS,
    ATTR_WATCHED_DEVICE_LAST_ACTIVE,
    ATTR_WATCHED_DEVICE_LAST_ACTIVE_TIMESTAMP,
    ATTR_WATCHED_DEVICE_MONITORING,
    ATTR_WATCHED_DEVICE_NETWORK_NAME,
    ATTR_WATCHED_DEVICE_TOPOLOGY_CONNECTION_TYPE,
    ATTR_WATCHED_DEVICE_UPLOAD_USAGE,
    ATTR_WATCHED_DEVICE_WIFI_AP,
    ATTR_WATCHED_DEVICE_WIFI_BAND,
    ATTR_WATCHED_DEVICE_WIFI_CHANNEL,
    ATTR_WATCHED_DEVICE_WIFI_RSSI,
    ATTR_WATCHED_DEVICE_WIFI_RX_RATE,
    ATTR_WATCHED_DEVICE_WIFI_SNR,
    ATTR_WATCHED_DEVICE_WIFI_SSID,
    ATTR_WATCHED_DEVICE_WIFI_TX_RATE,
    CONF_AID,
    CONF_EID,
    CONF_ENABLE_NETWORK_ENTITIES,
    CONF_ENABLE_SSID_ENTITIES,
    CONF_GID,
    CONF_HOST,
    CONF_LICENSE,
    CONF_SYMMETRIC_KEY,
    CONF_WATCHED_DEVICES,
    DOMAIN,
    TRANS_KEY_PURPOSE_WATCHED_DEVICE_CONNECTIVITY,
)
from custom_components.firewalla_local.helpers.attribute_budget import (
    ATTRIBUTE_BUDGET_BYTES,
    measure_bytes,
)
from custom_components.firewalla_local.helpers.device_registry import (
    async_get_entry_device,
)
from custom_components.firewalla_local.models import (
    FirewallaAlarm,
    FirewallaApplianceIdentityInput,
    FirewallaApplianceRuntimeInput,
    FirewallaDiskUsageInput,
    FirewallaHostRuntime,
    FirewallaRuntimeSnapshot,
)
from custom_components.firewalla_local.utils.values import iso_instant


def _binary_sensor_state_for_unique_suffix(hass: HomeAssistant, unique_suffix: str):
    """Return the binary-sensor state matching one unique-ID suffix."""
    entity_entry = next(
        entry
        for entry in er.async_get(hass).entities.values()
        if entry.domain == "binary_sensor" and entry.unique_id.endswith(unique_suffix)
    )
    state = hass.states.get(entity_entry.entity_id)
    assert state is not None
    return state


def _runtime_payload() -> dict[str, object]:
    """Return a minimal init payload for setup tests."""
    return {"policyRules": []}


def _snapshot_with_hosts(*hosts: FirewallaHostRuntime) -> FirewallaRuntimeSnapshot:
    """Return a runtime snapshot with the requested watched hosts."""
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


async def test_watched_device_binary_sensor_exposes_state_and_attributes(
    hass: HomeAssistant,
) -> None:
    """Test a selected watched host becomes a connectivity binary sensor."""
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
        options={CONF_WATCHED_DEVICES: ["AA:BB:CC:DD:EE:FF"]},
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
            last_active=1774287984.272,
            download_bytes=1234,
            upload_bytes=5678,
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

    watched_state = _binary_sensor_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:FF_binary_sensor"
    )

    assert watched_state is not None
    assert watched_state.name is not None
    assert "Kaden Phone" in watched_state.name
    assert watched_state.state == STATE_ON
    assert (
        watched_state.attributes[ATTR_PURPOSE]
        == TRANS_KEY_PURPOSE_WATCHED_DEVICE_CONNECTIVITY
    )
    assert watched_state.attributes[ATTR_INTEGRATION] == DOMAIN
    assert watched_state.attributes[ATTR_WATCHED_DEVICE_IP_ADDRESS] == "192.168.200.25"
    assert watched_state.attributes[ATTR_WATCHED_DEVICE_HOST_GROUP] == "KADEN"
    assert watched_state.attributes[ATTR_WATCHED_DEVICE_NETWORK_NAME] == "VLAN10 CORE"
    assert watched_state.attributes[ATTR_WATCHED_DEVICE_CONNECTION_TYPE] == "phone"
    assert watched_state.attributes[ATTR_WATCHED_DEVICE_DOWNLOAD_USAGE] == 1234
    assert watched_state.attributes[ATTR_WATCHED_DEVICE_UPLOAD_USAGE] == 5678
    assert (
        watched_state.attributes[ATTR_WATCHED_DEVICE_LAST_ACTIVE]
        == datetime.fromtimestamp(1774287984.272, UTC).isoformat()
    )
    # The epoch twin carries the same instant, so a template can compare times
    # without parsing the date above.
    assert (
        watched_state.attributes[ATTR_WATCHED_DEVICE_LAST_ACTIVE_TIMESTAMP]
        == 1774287984.272
    )
    # Without AP7s there is no AP config, so topology/WiFi attributes are absent.
    assert ATTR_WATCHED_DEVICE_TOPOLOGY_CONNECTION_TYPE not in watched_state.attributes
    assert ATTR_WATCHED_DEVICE_WIFI_SSID not in watched_state.attributes
    assert ATTR_WATCHED_DEVICE_WIFI_BAND not in watched_state.attributes
    assert ATTR_WATCHED_DEVICE_WIFI_RSSI not in watched_state.attributes
    assert ATTR_WATCHED_DEVICE_WIFI_AP not in watched_state.attributes


async def test_watched_device_binary_sensor_exposes_monitoring_attribute(
    hass: HomeAssistant,
) -> None:
    """Test the watched-device sensor publishes the host's Monitoring toggle.

    Monitoring off means the box stops applying rules to the host and stops
    tracking it, so the attribute is the one place an automation can see that
    the host has left the box's control.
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
        options={CONF_WATCHED_DEVICES: ["AA:BB:CC:DD:EE:FF", "AA:BB:CC:DD:EE:01"]},
    )
    entry.add_to_hass(hass)

    snapshot = _snapshot_with_hosts(
        FirewallaHostRuntime(
            mac="AA:BB:CC:DD:EE:FF",
            host_name="Kaden Phone",
            ip_address="192.168.200.25",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774287984.272,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
            monitoring=False,
        ),
        FirewallaHostRuntime(
            mac="AA:BB:CC:DD:EE:01",
            host_name="Kaden Laptop",
            ip_address="192.168.200.26",
            group_name=None,
            network_name=None,
            connection_type=None,
            last_active=1774287984.272,
            download_bytes=None,
            upload_bytes=None,
            stale=False,
            monitoring=True,
        ),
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

    unmonitored_state = _binary_sensor_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:FF_binary_sensor"
    )
    monitored_state = _binary_sensor_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:01_binary_sensor"
    )

    assert unmonitored_state.attributes[ATTR_WATCHED_DEVICE_MONITORING] is False
    assert monitored_state.attributes[ATTR_WATCHED_DEVICE_MONITORING] is True


async def test_watched_device_group_attribute_shows_the_user_for_a_legacy_tag(
    hass: HomeAssistant,
) -> None:
    """A device in a legacy human-named backing tag reports the user's name.

    Before Firewalla's current user model a user *was* a group, so users created
    then still have a backing tag named with a human-readable label. That label
    must never render: the device's group attribute shows the user's name,
    resolved by the tag's `affiliatedTag` linkage rather than by the tag's name.

    This leaves the real normalization in place, so it covers the client through
    to the entity attribute rather than asserting on an injected snapshot.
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
        options={CONF_WATCHED_DEVICES: ["0C:85:E1:B0:1D:1C"]},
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

    with patch(
        "custom_components.firewalla_local.api.client.FirewallaApiClient."
        "async_get_runtime_init_payload",
        new=AsyncMock(return_value=raw_payload),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    watched_state = _binary_sensor_state_for_unique_suffix(
        hass, "_0C:85:E1:B0:1D:1C_binary_sensor"
    )

    assert watched_state is not None
    assert watched_state.attributes[ATTR_WATCHED_DEVICE_HOST_GROUP] == "KADENS_DEVICES"
    assert watched_state.attributes[ATTR_WATCHED_DEVICE_HOST_GROUP] != (
        "KADEN's Devices"
    )


async def test_watched_device_binary_sensor_exposes_wifi_attributes(
    hass: HomeAssistant,
) -> None:
    """Test the watched-device sensor surfaces wireless connection attributes."""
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
        options={CONF_WATCHED_DEVICES: ["AA:BB:CC:DD:EE:FF"]},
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
            last_active=1774287984.272,
            download_bytes=1234,
            upload_bytes=5678,
            stale=False,
        )
    )

    payload = _runtime_payload()
    payload["networkConfig"] = {
        "apc": {
            "assets": {
                "20:6D:31:71:1D:D0": {
                    "sysConfig": {"name": "Main Floor"},
                    "model": "fwap-D",
                }
            }
        }
    }
    payload["switchTopology"] = {
        "info": {
            "tree": [
                {
                    "mac": "AA:BB:CC:DD:EE:00",
                    "type": "box",
                    "children": [
                        {
                            "mac": "20:6D:31:71:1D:D0",
                            "name": "Main Floor",
                            "type": "ap",
                            "connectionType": "wired",
                            "children": [
                                {
                                    "mac": "AA:BB:CC:DD:EE:FF",
                                    "name": "Kaden Phone",
                                    "type": "device",
                                    "connectionType": "wireless",
                                    "ssid": "Universe",
                                    "band": "5g",
                                    "rssi": -51,
                                    "parent_port": "ath1",
                                }
                            ],
                        }
                    ],
                }
            ]
        },
        "errors": [],
    }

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

    watched_state = _binary_sensor_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:FF_binary_sensor"
    )

    assert watched_state is not None
    assert (
        watched_state.attributes[ATTR_WATCHED_DEVICE_TOPOLOGY_CONNECTION_TYPE]
        == "wireless"
    )
    assert watched_state.attributes[ATTR_WATCHED_DEVICE_WIFI_SSID] == "Universe"
    assert watched_state.attributes[ATTR_WATCHED_DEVICE_WIFI_BAND] == "5g"
    assert watched_state.attributes[ATTR_WATCHED_DEVICE_WIFI_RSSI] == -51
    assert watched_state.attributes[ATTR_WATCHED_DEVICE_WIFI_AP] == "Main Floor"


async def test_watched_device_binary_sensor_falls_back_to_stainfo_when_topology_missing(
    hass: HomeAssistant,
) -> None:
    """Test watched device falls back to staInfo when switchTopology is absent."""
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
        options={CONF_WATCHED_DEVICES: ["02:00:00:00:AA:01", "02:00:00:00:AA:02"]},
    )
    entry.add_to_hass(hass)

    snapshot = _snapshot_with_hosts(
        FirewallaHostRuntime(
            mac="02:00:00:00:AA:01",
            host_name="Phone",
            ip_address="192.0.2.10",
            group_name=None,
            network_name="LAN",
            connection_type="phone",
            last_active=1700003600.0,
            download_bytes=100,
            upload_bytes=200,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="02:00:00:00:AA:02",
            host_name="Sensor",
            ip_address="192.0.2.11",
            group_name=None,
            network_name="LAN",
            connection_type="iot",
            last_active=1700003600.0,
            download_bytes=10,
            upload_bytes=20,
            stale=False,
        ),
    )

    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Lab AP"},
                    }
                }
            }
        },
        "hosts": [
            {
                "mac": "02:00:00:00:AA:01",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "ssid": "TestNet",
                    "band": "6g",
                    "channel": 5,
                    "rssi": -53,
                    "snr": 40,
                    "txRate": 1440,
                    "rxRate": 1200,
                },
            },
            {
                "mac": "02:00:00:00:AA:02",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "ssid": "TestNet",
                    "rssi": -72,
                },
            },
        ],
    }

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

    phone = _binary_sensor_state_for_unique_suffix(
        hass, "_02:00:00:00:AA:01_binary_sensor"
    )
    assert phone.attributes[ATTR_WATCHED_DEVICE_TOPOLOGY_CONNECTION_TYPE] == "wireless"
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_SSID] == "TestNet"
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_BAND] == "6g"
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_RSSI] == -53
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_AP] == "Lab AP"
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_CHANNEL] == 5
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_SNR] == 40
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_TX_RATE] == 1440
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_RX_RATE] == 1200

    sensor = _binary_sensor_state_for_unique_suffix(
        hass, "_02:00:00:00:AA:02_binary_sensor"
    )
    assert sensor.attributes[ATTR_WATCHED_DEVICE_TOPOLOGY_CONNECTION_TYPE] == "wireless"
    assert sensor.attributes[ATTR_WATCHED_DEVICE_WIFI_SSID] == "TestNet"
    assert sensor.attributes[ATTR_WATCHED_DEVICE_WIFI_RSSI] == -72
    assert sensor.attributes[ATTR_WATCHED_DEVICE_WIFI_BAND] is None
    assert sensor.attributes[ATTR_WATCHED_DEVICE_WIFI_CHANNEL] is None
    assert sensor.attributes[ATTR_WATCHED_DEVICE_WIFI_SNR] is None
    assert sensor.attributes[ATTR_WATCHED_DEVICE_WIFI_TX_RATE] is None
    assert sensor.attributes[ATTR_WATCHED_DEVICE_WIFI_RX_RATE] is None


async def test_watched_device_binary_sensor_topology_wins_over_stainfo(
    hass: HomeAssistant,
) -> None:
    """Test switchTopology stays primary when both topology and staInfo exist."""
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
        options={CONF_WATCHED_DEVICES: ["02:00:00:00:AA:01", "02:00:00:00:AA:02"]},
    )
    entry.add_to_hass(hass)

    snapshot = _snapshot_with_hosts(
        FirewallaHostRuntime(
            mac="02:00:00:00:AA:01",
            host_name="Phone",
            ip_address="192.0.2.10",
            group_name=None,
            network_name="LAN",
            connection_type="phone",
            last_active=1700003600.0,
            download_bytes=100,
            upload_bytes=200,
            stale=False,
        ),
        FirewallaHostRuntime(
            mac="02:00:00:00:AA:02",
            host_name="Desktop",
            ip_address="192.0.2.12",
            group_name=None,
            network_name="LAN",
            connection_type="desktop",
            last_active=1700003600.0,
            download_bytes=100,
            upload_bytes=200,
            stale=False,
        ),
    )

    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Lab AP"},
                    }
                }
            }
        },
        "switchTopology": {
            "info": {
                "tree": [
                    {
                        "mac": "02:00:00:00:00:01",
                        "type": "box",
                        "children": [
                            {
                                "mac": "02:00:00:00:01:01",
                                "name": "Lab AP",
                                "type": "ap",
                                "children": [
                                    {
                                        "mac": "02:00:00:00:AA:01",
                                        "type": "device",
                                        "connectionType": "wireless",
                                        "ssid": "TopNet",
                                        "band": "5g",
                                        "rssi": -48,
                                    },
                                    {
                                        "mac": "02:00:00:00:AA:02",
                                        "type": "device",
                                        "connectionType": "wired",
                                    },
                                ],
                            }
                        ],
                    }
                ]
            }
        },
        "hosts": [
            {
                "mac": "02:00:00:00:AA:01",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "ssid": "StaNet",
                    "band": "6g",
                    "channel": 36,
                    "rssi": -70,
                    "snr": 38,
                    "txRate": 866,
                    "rxRate": 780,
                },
            },
            {
                "mac": "02:00:00:00:AA:02",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "ssid": "StaNet",
                    "snr": 30,
                },
            },
        ],
    }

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

    phone = _binary_sensor_state_for_unique_suffix(
        hass, "_02:00:00:00:AA:01_binary_sensor"
    )
    assert phone.attributes[ATTR_WATCHED_DEVICE_TOPOLOGY_CONNECTION_TYPE] == "wireless"
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_SSID] == "TopNet"
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_BAND] == "5g"
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_RSSI] == -48
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_AP] == "Lab AP"
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_CHANNEL] == 36
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_SNR] == 38
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_TX_RATE] == 866
    assert phone.attributes[ATTR_WATCHED_DEVICE_WIFI_RX_RATE] == 780

    wired = _binary_sensor_state_for_unique_suffix(
        hass, "_02:00:00:00:AA:02_binary_sensor"
    )
    assert wired.attributes[ATTR_WATCHED_DEVICE_TOPOLOGY_CONNECTION_TYPE] == "wired"
    assert ATTR_WATCHED_DEVICE_WIFI_SSID not in wired.attributes
    assert ATTR_WATCHED_DEVICE_WIFI_SNR not in wired.attributes


async def test_watched_device_binary_sensor_is_unavailable_when_host_missing(
    hass: HomeAssistant,
) -> None:
    """Test a configured watched MAC remains as an unavailable entity when absent."""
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
        options={CONF_WATCHED_DEVICES: ["AA:BB:CC:DD:EE:FF"]},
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

    watched_state = _binary_sensor_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:FF_binary_sensor"
    )

    assert watched_state is not None
    assert watched_state.name is not None
    assert "AA:BB:CC:DD:EE:FF" in watched_state.name
    assert watched_state.state == STATE_UNAVAILABLE


async def test_watched_device_binary_sensor_uses_recent_activity_window(
    hass: HomeAssistant,
) -> None:
    """Test watched-device connectivity matches recent-activity online logic."""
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
        options={CONF_WATCHED_DEVICES: ["AA:BB:CC:DD:EE:FF"]},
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
            new=AsyncMock(return_value={"policyRules": []}),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=snapshot,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    watched_state = _binary_sensor_state_for_unique_suffix(
        hass, "_AA:BB:CC:DD:EE:FF_binary_sensor"
    )

    assert watched_state is not None
    assert watched_state.state == STATE_OFF


async def test_watched_device_binary_sensor_name_updates_after_host_rename(
    hass: HomeAssistant,
) -> None:
    """Test watched-device friendly names track app-side renames after refresh."""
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
        options={CONF_WATCHED_DEVICES: ["AA:BB:CC:DD:EE:FF"]},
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

        watched_entry = next(
            entity_entry
            for entity_entry in er.async_entries_for_config_entry(
                er.async_get(hass), entry.entry_id
            )
            if entity_entry.unique_id.endswith("_AA:BB:CC:DD:EE:FF_binary_sensor")
        )

        initial_state = hass.states.get(watched_entry.entity_id)
        assert initial_state is not None
        assert initial_state.name is not None
        assert "Kaden Phone" in initial_state.name

        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

    renamed_state = hass.states.get(watched_entry.entity_id)
    assert renamed_state is not None
    assert renamed_state.name is not None
    assert "Kaden Pixel" in renamed_state.name


async def test_watched_device_binary_sensor_unique_ids_are_entry_scoped(
    hass: HomeAssistant,
) -> None:
    """Test two entries can watch the same MAC without unique-ID collisions."""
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
        options={CONF_WATCHED_DEVICES: ["AA:BB:CC:DD:EE:FF"]},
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
        options={CONF_WATCHED_DEVICES: ["AA:BB:CC:DD:EE:FF"]},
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
    watched_entries = [
        entity_entry
        for entity_entry in (
            er.async_entries_for_config_entry(registry, first_entry.entry_id)
            + er.async_entries_for_config_entry(registry, second_entry.entry_id)
        )
        if entity_entry.entity_id.startswith("binary_sensor.")
        and not entity_entry.unique_id.endswith(
            (
                "_system_status_binary_sensor",
                "_alarm_active_binary_sensor",
                "_wan_failover_binary_sensor",
            )
        )
    ]

    assert len(watched_entries) == 2
    assert len({entity_entry.unique_id for entity_entry in watched_entries}) == 2
    assert {
        hass.states.get(entity_entry.entity_id).state
        for entity_entry in watched_entries
    } == {STATE_OFF}


def _network_payload() -> dict[str, object]:
    """Return a raw init payload with one VLAN and one VPN network."""
    return {
        "policyRules": [],
        "btMac": "20:6D:31:FC:1C:56",
        "hosts": [
            {
                "mac": "AA:BB:CC:DD:EE:01",
                "intf": "95169e6a-a7c9-4d6a-8e83-6061b4812bf2",
                "macVendor": "Apple",
            },
            {
                "mac": "AA:BB:CC:DD:EE:02",
                "intf": "95169e6a-a7c9-4d6a-8e83-6061b4812bf2",
                "macVendor": "Samsung",
            },
            # The Firewalla box must be excluded from client counts.
            {
                "mac": "20:6D:31:01:5E:DD",
                "intf": "95169e6a-a7c9-4d6a-8e83-6061b4812bf2",
                "macVendor": "FIREWALLA INC",
            },
        ],
        "nicStates": {
            "eth0": {
                "carrier": "1",
                "speed": "1000",
                "address": "20:6D:31:01:5E:DD",
            },
            "eth1": {"carrier": "0", "speed": "-1"},
        },
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {
                            "name": "WAN-ONE",
                            "type": "wan",
                            "uuid": "8d5a7f20-2923-49a3-8e2b-338f9428a632",
                        },
                        "enabled": True,
                    }
                },
                "vlan": {
                    "bond0.10": {
                        "meta": {
                            "name": "VLAN10 CORE",
                            "type": "lan",
                            "uuid": "95169e6a-a7c9-4d6a-8e83-6061b4812bf2",
                        },
                        "vid": 10,
                        "enabled": True,
                    }
                },
                "amneziawg": {
                    "awg0": {
                        "meta": {
                            "name": "AmneziaWG",
                            "type": "lan",
                            "uuid": "876e3889-0199-45f3-aeb1-a49c3f38e96e",
                        },
                        "enabled": True,
                    }
                },
            },
            "dhcp": {
                "bond0.10": {
                    "gateway": "192.168.10.1",
                    "subnetMask": "255.255.255.0",
                    "lease": 86400,
                    "range": {"from": "192.168.10.110", "to": "192.168.10.126"},
                    "nameservers": ["192.168.10.1"],
                    "searchDomain": ["int.ccpk.us"],
                }
            },
            "mdns_reflector": {"bond0.10": {"enabled": True}},
            "icmp": {"bond0.10": {"echoRequest": False}},
        },
        "networkProfiles": {
            "95169e6a-a7c9-4d6a-8e83-6061b4812bf2": {
                "intf": "bond0.10",
                "ipv4": "192.168.10.1",
                "ipv4Subnet": "192.168.10.0/24",
                "ipv4Subnets": ["192.168.10.0/24"],
                "gateway": "192.168.10.1",
                "dns": ["192.168.10.1"],
            },
            "876e3889-0199-45f3-aeb1-a49c3f38e96e": {
                "intf": "awg0",
                "ipv4": "10.190.68.1",
            },
        },
        "monthlyDataUsageOnWans": {
            "8d5a7f20-2923-49a3-8e2b-338f9428a632": {
                "totalDownload": 2048,
                "totalUpload": 512,
            },
        },
    }


async def test_network_binary_sensor_exposes_state_and_attributes(
    hass: HomeAssistant,
) -> None:
    """Test each unified network becomes a connectivity binary sensor."""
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
            new=AsyncMock(return_value=_network_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_network_interface_payload",
            new=AsyncMock(
                side_effect=lambda **kwargs: {
                    "newLast24": {"totalDownload": 100, "totalUpload": 50},
                    "last30": {"totalDownload": 900, "totalUpload": 450},
                }
            ),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    vlan_state = _binary_sensor_state_for_unique_suffix(
        hass, "_network_95169e6a-a7c9-4d6a-8e83-6061b4812bf2_binary_sensor"
    )
    vpn_state = _binary_sensor_state_for_unique_suffix(
        hass, "_network_876e3889-0199-45f3-aeb1-a49c3f38e96e_binary_sensor"
    )
    wan_state = _binary_sensor_state_for_unique_suffix(
        hass, "_network_8d5a7f20-2923-49a3-8e2b-338f9428a632_binary_sensor"
    )

    assert vlan_state is not None
    assert vlan_state.state == STATE_ON
    assert vlan_state.attributes[ATTR_NETWORK_KIND] == "vlan"
    assert vlan_state.attributes[ATTR_NETWORK_VLAN_ID] == 10
    assert vlan_state.attributes[ATTR_NETWORK_ENABLED] is True
    assert vlan_state.attributes[ATTR_NETWORK_IPV4_ADDRESSES] == ["192.168.10.1"]
    assert vlan_state.attributes[ATTR_NETWORK_IPV4_SUBNETS] == ["192.168.10.0/24"]
    assert vlan_state.attributes[ATTR_NETWORK_GATEWAY] == "192.168.10.1"
    # DNS servers are exposed for WAN networks only; a VLAN omits the attribute.
    assert ATTR_NETWORK_DNS_SERVERS not in vlan_state.attributes
    assert vlan_state.attributes[ATTR_NETWORK_MDNS_RELAY] is True
    assert vlan_state.attributes[ATTR_NETWORK_SSDP_RELAY] is False
    assert vlan_state.attributes[ATTR_NETWORK_BLOCK_ICMP] is True
    assert vlan_state.attributes[ATTR_NETWORK_DHCP]["gateway"] == "192.168.10.1"
    assert vlan_state.attributes[ATTR_NETWORK_HOST_COUNT] == 2
    assert vlan_state.attributes[ATTR_NETWORK_USAGE] == {
        "last_24h": {"download_bytes": 100, "upload_bytes": 50},
        "last_60m": {"download_bytes": None, "upload_bytes": None},
        "last_30d": {"download_bytes": 900, "upload_bytes": 450},
        "last_12m": {"download_bytes": None, "upload_bytes": None},
        "monthly": {"download_bytes": None, "upload_bytes": None},
    }

    assert vpn_state is not None
    assert vpn_state.state == STATE_ON
    assert vpn_state.attributes[ATTR_NETWORK_KIND] == "vpn"
    assert vpn_state.attributes[ATTR_NETWORK_PORTS] == []
    # A network without a VLAN omits the vlan_id attribute (no "unknown").
    assert ATTR_NETWORK_VLAN_ID not in vpn_state.attributes

    assert wan_state is not None
    assert wan_state.state == STATE_ON
    assert wan_state.attributes[ATTR_NETWORK_KIND] == "wan"
    assert wan_state.attributes[ATTR_NETWORK_PORTS] == ["eth0"]
    # WAN keeps the dns_servers attribute (empty here as the fixture has none).
    assert wan_state.attributes[ATTR_NETWORK_DNS_SERVERS] == []
    # WAN has no host assignment, so no talkers can be ranked.
    assert wan_state.attributes[ATTR_NETWORK_TOP_TALKERS] == []
    assert vlan_state.attributes[ATTR_NETWORK_TOP_TALKERS] == []
    assert wan_state.attributes[ATTR_NETWORK_USAGE] == {
        "last_24h": {"download_bytes": None, "upload_bytes": None},
        "last_60m": {"download_bytes": None, "upload_bytes": None},
        "last_30d": {"download_bytes": None, "upload_bytes": None},
        "last_12m": {"download_bytes": None, "upload_bytes": None},
        "monthly": {"download_bytes": 2048, "upload_bytes": 512},
    }


async def test_network_binary_sensor_exposes_ranked_top_talkers(
    hass: HomeAssistant,
) -> None:
    """Test the network attribute ranks up/down talkers and skips idle hosts."""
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
    vlan_uuid = "95169e6a-a7c9-4d6a-8e83-6061b4812bf2"

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_network_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(
                _box_host(),
                FirewallaHostRuntime(
                    mac="AA:00:00:00:00:01",
                    host_name="nas1",
                    ip_address="192.168.10.5",
                    group_name=None,
                    network_name="VLAN10 CORE",
                    connection_type=None,
                    last_active=None,
                    download_bytes=7_600_000_000,
                    upload_bytes=563_000_000,
                    stale=False,
                    network_uuid=vlan_uuid,
                ),
                FirewallaHostRuntime(
                    mac="AA:00:00:00:00:02",
                    host_name="clsrazer",
                    ip_address="192.168.10.6",
                    group_name=None,
                    network_name="VLAN10 CORE",
                    connection_type=None,
                    last_active=None,
                    download_bytes=1_017_664_978,
                    upload_bytes=216_289_236,
                    stale=False,
                    network_uuid=vlan_uuid,
                ),
                # An idle host must never appear in the ranked list.
                FirewallaHostRuntime(
                    mac="AA:00:00:00:00:03",
                    host_name="idle-host",
                    ip_address="192.168.10.7",
                    group_name=None,
                    network_name="VLAN10 CORE",
                    connection_type=None,
                    last_active=None,
                    download_bytes=0,
                    upload_bytes=0,
                    stale=False,
                    network_uuid=vlan_uuid,
                ),
            ),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    vlan_state = _binary_sensor_state_for_unique_suffix(
        hass, f"_network_{vlan_uuid}_binary_sensor"
    )

    assert vlan_state is not None
    assert vlan_state.attributes[ATTR_NETWORK_TOP_TALKERS] == [
        {
            "host_name": "nas1",
            "download_bytes": 7_600_000_000,
            "upload_bytes": 563_000_000,
        },
        {
            "host_name": "clsrazer",
            "download_bytes": 1_017_664_978,
            "upload_bytes": 216_289_236,
        },
    ]


async def test_network_binary_sensor_name_uses_kind_and_name(
    hass: HomeAssistant,
) -> None:
    """Test the network binary sensor translation placeholders."""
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
            new=AsyncMock(return_value=_network_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_network_interface_payload",
            new=AsyncMock(return_value={}),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    vlan_state = _binary_sensor_state_for_unique_suffix(
        hass, "_network_95169e6a-a7c9-4d6a-8e83-6061b4812bf2_binary_sensor"
    )

    assert vlan_state.name is not None
    assert vlan_state.name == "Firewalla VLAN VLAN10 CORE Status"


async def test_system_status_exposes_ports_attribute(
    hass: HomeAssistant,
) -> None:
    """Test the System Status binary sensor reports per-port link state."""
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
            new=AsyncMock(return_value=_network_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    system_state = _binary_sensor_state_for_unique_suffix(
        hass, "_system_status_binary_sensor"
    )

    assert system_state is not None
    assert system_state.attributes[ATTR_SYSTEM_PORTS] == {
        "eth0": {
            "link": "up",
            "speed_mbps": 1000,
            "mac": "20:6D:31:01:5E:DD",
            "duplex": None,
            "link_drops": None,
            "errors": None,
        },
        "eth1": {
            "link": "down",
            "speed_mbps": None,
            "mac": None,
            "duplex": None,
            "link_drops": None,
            "errors": None,
        },
    }
    assert system_state.attributes[ATTR_SYSTEM_BLUETOOTH_MAC] == "20:6D:31:FC:1C:56"
    assert system_state.attributes[ATTR_SYSTEM_TIMEZONE] is None


async def test_system_status_exposes_the_failover_routing(
    hass: HomeAssistant,
) -> None:
    """Test the System Status sensor reports the failover mode and its settings."""
    await _setup_routing_entry(
        hass,
        routing={
            "type": "primary_standby",
            "viaIntf": "eth0",
            "viaIntf2": "eth1",
            "failback": True,
        },
    )

    system_state = _binary_sensor_state_for_unique_suffix(
        hass, "_system_status_binary_sensor"
    )

    assert system_state.attributes[ATTR_SYSTEM_WAN_ROUTING] == {
        "mode": "primary_standby",
        "primary": "WAN-ONE",
        "standby": "WAN-TWO",
        "failback": True,
    }


async def test_system_status_exposes_the_load_balance_share(
    hass: HomeAssistant,
) -> None:
    """Test load balance reports the declared share and no primary.

    Captured shape from a live box: ``nextHops`` replaces ``viaIntf``/``viaIntf2``
    entirely, so publishing a primary here would invent one.
    """
    await _setup_routing_entry(
        hass,
        routing={
            "type": "load_balance",
            "nextHops": [
                {"viaIntf": "eth0", "weight": 60},
                {"viaIntf": "eth1", "weight": 40},
            ],
        },
    )

    system_state = _binary_sensor_state_for_unique_suffix(
        hass, "_system_status_binary_sensor"
    )

    assert system_state.attributes[ATTR_SYSTEM_WAN_ROUTING] == {
        "mode": "load_balance",
        "traffic_share_percent": {"WAN-ONE": 60, "WAN-TWO": 40},
    }


async def test_system_status_reports_no_routing_when_the_box_states_no_preference(
    hass: HomeAssistant,
) -> None:
    """Test a box with no routing block reports ``None`` rather than a mode.

    ``None`` and not an invented ``single``: the box states no preference, and a
    guessed mode would be indistinguishable from a stated one.
    """
    await _setup_routing_entry(hass, routing=None)

    system_state = _binary_sensor_state_for_unique_suffix(
        hass, "_system_status_binary_sensor"
    )

    assert system_state.attributes[ATTR_SYSTEM_WAN_ROUTING] is None


async def test_wan_network_sensors_report_failover_roles(
    hass: HomeAssistant,
) -> None:
    """Test each WAN carries its role and link state in failover."""
    await _setup_routing_entry(
        hass,
        routing={
            "type": "primary_standby",
            "viaIntf": "eth0",
            "viaIntf2": "eth1",
            "failback": True,
        },
        wan_profiles={
            "8d5a7f20-2923-49a3-8e2b-338f9428a632": {"active": True, "ready": True},
            "wan-two": {"active": False, "ready": True},
        },
    )

    primary = _network_state_for_uuid(hass, "8d5a7f20-2923-49a3-8e2b-338f9428a632")
    standby = _network_state_for_uuid(hass, "wan-two")

    assert primary.attributes[ATTR_WAN_ROLE] == "primary"
    assert primary.attributes[ATTR_WAN_IN_USE] is True
    assert primary.attributes[ATTR_WAN_READY] is True
    # A standby is ready while idle, which is healthy rather than a fault.
    assert standby.attributes[ATTR_WAN_ROLE] == "standby"
    assert standby.attributes[ATTR_WAN_IN_USE] is False
    assert standby.attributes[ATTR_WAN_READY] is True


async def test_wan_network_sensors_report_no_role_in_load_balance(
    hass: HomeAssistant,
) -> None:
    """Test load balance leaves the role off rather than electing a primary.

    Both WANs are equal members of the routing set, so both report themselves in
    use and neither carries a role.
    """
    await _setup_routing_entry(
        hass,
        routing={
            "type": "load_balance",
            "nextHops": [
                {"viaIntf": "eth0", "weight": 60},
                {"viaIntf": "eth1", "weight": 40},
            ],
        },
        wan_profiles={
            "8d5a7f20-2923-49a3-8e2b-338f9428a632": {"active": True, "ready": True},
            "wan-two": {"active": True, "ready": True},
        },
    )

    first = _network_state_for_uuid(hass, "8d5a7f20-2923-49a3-8e2b-338f9428a632")
    second = _network_state_for_uuid(hass, "wan-two")

    # Load balance gives every member the same role rather than no role, so a
    # reader never has to consult the mode to learn how a WAN is being used.
    assert first.attributes[ATTR_WAN_ROLE] == "shared"
    assert second.attributes[ATTR_WAN_ROLE] == "shared"
    assert first.attributes[ATTR_WAN_IN_USE] is True
    assert second.attributes[ATTR_WAN_IN_USE] is True


async def test_lan_network_sensor_carries_no_wan_attributes(
    hass: HomeAssistant,
) -> None:
    """Test routing attributes stay off non-WAN networks."""
    await _setup_routing_entry(
        hass,
        routing={
            "type": "primary_standby",
            "viaIntf": "eth0",
            "viaIntf2": "eth1",
            "failback": True,
        },
    )

    vlan_state = _network_state_for_uuid(hass, "95169e6a-a7c9-4d6a-8e83-6061b4812bf2")

    assert ATTR_WAN_ROLE not in vlan_state.attributes
    assert ATTR_WAN_IN_USE not in vlan_state.attributes
    assert ATTR_WAN_READY not in vlan_state.attributes


async def test_wan_network_sensor_exposes_the_box_health_test(
    hass: HomeAssistant,
) -> None:
    """Test the WAN sensor carries the box's own link health test."""
    await _setup_routing_entry(
        hass,
        routing={
            "type": "primary_standby",
            "viaIntf": "eth0",
            "viaIntf2": "eth1",
            "failback": True,
        },
        wan_profiles={
            "8d5a7f20-2923-49a3-8e2b-338f9428a632": {"active": True, "ready": True},
            "wan-two": {"active": False, "ready": True},
        },
        wan_test_result={
            "ts": 1794159471,
            "wans": {
                "eth0": {
                    "active": True,
                    "carrier": True,
                    "dns": True,
                    "ping": True,
                    "http": {"statusCode": 200},
                    "failures": [],
                },
                "eth1": {
                    "active": True,
                    "carrier": True,
                    "dns": False,
                    "ping": True,
                    "http": {"statusCode": None},
                    "failures": ["dns"],
                    "recentDownTime": 1793248443,
                },
            },
        },
    )

    primary = _network_state_for_uuid(hass, "8d5a7f20-2923-49a3-8e2b-338f9428a632")
    standby = _network_state_for_uuid(hass, "wan-two")

    assert primary.attributes[ATTR_WAN_HEALTH]["carrier"] is True
    assert primary.attributes[ATTR_WAN_HEALTH]["http_status"] == 200
    assert primary.attributes[ATTR_WAN_HEALTH]["failures"] == []
    # A standby whose DNS probe fails still reports ready from the profile, which
    # is why the health block exists: readiness alone would hide the failure.
    assert standby.attributes[ATTR_WAN_READY] is True
    assert standby.attributes[ATTR_WAN_HEALTH]["dns"] is False
    assert standby.attributes[ATTR_WAN_HEALTH]["failures"] == ["dns"]
    assert standby.attributes[ATTR_WAN_HEALTH]["recent_down_at_timestamp"] == (
        1793248443
    )


async def test_failover_sensor_is_off_while_the_primary_carries_traffic(
    hass: HomeAssistant,
) -> None:
    """Test the failover sensor is off while the configured primary is in use."""
    await _setup_routing_entry(
        hass,
        routing={
            "type": "primary_standby",
            "viaIntf": "eth0",
            "viaIntf2": "eth1",
            "failback": True,
        },
        active_interface="eth0",
    )

    state = _binary_sensor_state_for_unique_suffix(hass, "_wan_failover_binary_sensor")

    assert state.state == STATE_OFF
    assert state.attributes[ATTR_WAN_FAILOVER_PRIMARY] == "WAN-ONE"
    assert state.attributes[ATTR_WAN_FAILOVER_ACTIVE_WAN] == "WAN-ONE"
    assert state.attributes[ATTR_WAN_FAILOVER_MODE] == "primary_standby"


async def test_failover_sensor_is_on_while_the_standby_carries_traffic(
    hass: HomeAssistant,
) -> None:
    """Test the failover sensor reports a failover when the standby is in use."""
    await _setup_routing_entry(
        hass,
        routing={
            "type": "primary_standby",
            "viaIntf": "eth0",
            "viaIntf2": "eth1",
            "failback": True,
        },
        active_interface="eth1",
    )

    state = _binary_sensor_state_for_unique_suffix(hass, "_wan_failover_binary_sensor")

    assert state.state == STATE_ON
    assert state.attributes[ATTR_WAN_FAILOVER_PRIMARY] == "WAN-ONE"
    assert state.attributes[ATTR_WAN_FAILOVER_ACTIVE_WAN] == "WAN-TWO"


async def test_failover_sensor_is_unavailable_outside_failover_mode(
    hass: HomeAssistant,
) -> None:
    """Test load balance has no failover to report, so the entity is unavailable."""
    await _setup_routing_entry(
        hass,
        routing={
            "type": "load_balance",
            "nextHops": [
                {"viaIntf": "eth0", "weight": 50},
                {"viaIntf": "eth1", "weight": 50},
            ],
        },
    )

    state = _binary_sensor_state_for_unique_suffix(hass, "_wan_failover_binary_sensor")

    assert state.state == STATE_UNAVAILABLE


def _network_state_for_uuid(hass: HomeAssistant, network_uuid: str):
    """Return the per-network binary sensor for one network uuid."""
    return _binary_sensor_state_for_unique_suffix(
        hass, f"_network_{network_uuid}_binary_sensor"
    )


async def _setup_routing_entry(
    hass: HomeAssistant,
    *,
    routing: dict[str, object] | None,
    wan_profiles: dict[str, dict[str, object]] | None = None,
    wan_test_result: dict[str, object] | None = None,
    active_interface: str | None = None,
) -> MockConfigEntry:
    """Set up one entry whose payload declares two WANs and the given routing."""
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

    payload = _network_payload()
    network_config = payload["networkConfig"]
    assert isinstance(network_config, dict)
    network_config["interface"]["phy"]["eth1"] = {
        "meta": {"name": "WAN-TWO", "type": "wan", "uuid": "wan-two"},
        "enabled": True,
    }
    profiles = payload["networkProfiles"]
    assert isinstance(profiles, dict)
    profiles["wan-two"] = {"intf": "eth1", "ipv4": "192.168.12.237", "type": "wan"}
    for profile_uuid, wan_state in (wan_profiles or {}).items():
        profiles[profile_uuid] = {
            **profiles.get(profile_uuid, {}),
            "type": "wan",
            **wan_state,
        }
    if routing is not None:
        network_config["routing"] = {"global": {"default": routing}}
    if wan_test_result is not None:
        payload["wanTestResult"] = wan_test_result
    if active_interface is not None:
        payload["network"] = {
            "uuid": "8d5a7f20-2923-49a3-8e2b-338f9428a632"
            if active_interface == "eth0"
            else "wan-two",
            "name": active_interface,
            "desc": "WAN-ONE" if active_interface == "eth0" else "WAN-TWO",
            "type": "wan",
            "active": True,
            "ready": True,
            "ip_address": "23.245.207.179",
        }

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    return entry


def _count_network_binary_sensors(hass: HomeAssistant) -> int:
    """Return the number of per-network binary-sensor registry entries."""
    return sum(
        1
        for entity_entry in er.async_get(hass).entities.values()
        if entity_entry.platform == DOMAIN
        and entity_entry.domain == "binary_sensor"
        and "_network_" in entity_entry.unique_id
    )


async def _setup_network_entities_entry(
    hass: HomeAssistant,
    *,
    enable_network_entities: bool,
) -> MockConfigEntry:
    """Set up one entry with the network-entities toggle set accordingly."""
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
        options={CONF_ENABLE_NETWORK_ENTITIES: enable_network_entities},
    )
    entry.add_to_hass(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_network_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_network_interface_payload",
            new=AsyncMock(return_value={}),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    return entry


async def test_network_entities_created_when_toggle_enabled(
    hass: HomeAssistant,
) -> None:
    """Test network binary sensors are created when the toggle is on."""
    await _setup_network_entities_entry(hass, enable_network_entities=True)

    assert _count_network_binary_sensors(hass) == 3


async def test_network_entities_not_created_when_toggle_disabled(
    hass: HomeAssistant,
) -> None:
    """Test network binary sensors are not created when the toggle is off."""
    await _setup_network_entities_entry(hass, enable_network_entities=False)

    assert _count_network_binary_sensors(hass) == 0


async def test_reconcile_network_entities_removes_stale_entries(
    hass: HomeAssistant,
) -> None:
    """Test reconcile removes network entities no longer expected (toggle off)."""
    entry = await _setup_network_entities_entry(hass, enable_network_entities=True)

    assert _count_network_binary_sensors(hass) == 3

    # Simulate the toggle being switched off: reconcile with no expected networks.
    await entry.runtime_data.integration_manager.async_reconcile_network_entities(())

    assert _count_network_binary_sensors(hass) == 0


def _ssid_runtime_payload() -> dict[str, object]:
    """Return a raw init payload with an AP7 wireless config."""
    return {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "20:6D:31:71:1D:D0": {
                        "sysConfig": {"name": "Main Floor"},
                        "model": "fwap-D",
                    }
                },
                "assets_template": {
                    "ap_default": {
                        "wifiNetworks": [
                            {
                                "intf": "br1",
                                "vlan": 100,
                                "ssidProfiles": [
                                    "f185dc47-2730-48a8-844c-b57aa31af4ba"
                                ],
                            }
                        ]
                    }
                },
                "profile": {
                    "f185dc47-2730-48a8-844c-b57aa31af4ba": {
                        "ssid": "Castle Guest",
                        "band": "2.4g+5g+6g",
                        "encryption": "psk2+ccmp",
                        "wpa3": False,
                    },
                },
            }
        },
    }


async def test_ssid_binary_sensor_exposes_state_and_attributes(
    hass: HomeAssistant,
) -> None:
    """Test the SSID binary sensor surfaces wireless network state."""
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

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_ssid_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = hass.states.get("binary_sensor.firewalla_ssid_castle_guest_status")
    assert state is not None
    assert state.state == STATE_ON
    assert state.attributes[ATTR_SSID_NAME] == "Castle Guest"
    assert state.attributes[ATTR_SSID_BAND] == "2.4g+5g+6g"
    assert state.attributes[ATTR_SSID_ENCRYPTION] == "psk2+ccmp"
    assert state.attributes[ATTR_SSID_WPA3] is False
    assert state.attributes[ATTR_SSID_VLAN_ID] == 100
    assert state.attributes[ATTR_SSID_INTERFACE] == "br1"
    assert state.attributes[ATTR_SSID_PAUSED] is False
    assert state.attributes[ATTR_SSID_CLIENT_COUNT] is None
    assert state.attributes[ATTR_SSID_TRANSMITTED_BYTES_2G] is None
    assert state.attributes[ATTR_SSID_RECEIVED_BYTES_2G] is None


async def test_ssid_binary_sensor_reflects_paused_state(
    hass: HomeAssistant,
) -> None:
    """Test the SSID binary sensor is off when the SSID is paused."""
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

    payload = _ssid_runtime_payload()
    payload["networkConfig"]["apc"]["profile"]["f185dc47-2730-48a8-844c-b57aa31af4ba"][
        "paused"
    ] = True

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = hass.states.get("binary_sensor.firewalla_ssid_castle_guest_status")
    assert state is not None
    assert state.state == STATE_OFF
    assert state.attributes[ATTR_SSID_PAUSED] is True


def _ap_runtime_payload() -> dict[str, object]:
    """Return a raw init payload with an AP7 access point."""
    return {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "20:6D:31:71:1D:D0": {
                        "sysConfig": {
                            "name": "Main Floor",
                            "channel": {"5g": "149", "2g": "1"},
                            "led": "off",
                            "txPower": "auto",
                            "country": "US",
                            "meshMode": "mesh",
                            "timezone": "America/New_York",
                            "pauseWifi": False,
                            "disableAcl": False,
                        },
                        "model": "fwap-D",
                    }
                },
            }
        },
        "switchTopology": {
            "info": {
                "tree": [
                    {
                        "mac": "AA:BB:CC:DD:EE:00",
                        "type": "box",
                        "children": [
                            {
                                "mac": "20:6D:31:71:1D:D0",
                                "name": "Main Floor",
                                "type": "ap",
                                "children": [
                                    {
                                        "mac": "AA:BB:CC:DD:EE:FF",
                                        "type": "device",
                                        "connectionType": "wireless",
                                    },
                                    {
                                        "mac": "AA:BB:CC:DD:EE:01",
                                        "type": "device",
                                        "connectionType": "wireless",
                                    },
                                ],
                            }
                        ],
                    }
                ]
            }
        },
    }


async def test_ap_status_binary_sensor_exposes_state_and_attributes(
    hass: HomeAssistant,
) -> None:
    """Test the AP status binary sensor surfaces access-point state."""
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

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_ap_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = hass.states.get("binary_sensor.main_floor_ap_status")
    assert state is not None
    assert state.state == STATE_ON
    assert state.attributes[ATTR_AP_NAME] == "Main Floor"
    assert state.attributes[ATTR_AP_MODEL] == "fwap-D"
    assert state.attributes[ATTR_AP_CHANNEL_5G] == "149"
    assert state.attributes[ATTR_AP_CHANNEL_2G] == "1"
    assert state.attributes[ATTR_AP_LED] == "off"
    assert state.attributes[ATTR_AP_TX_POWER] == "auto"
    assert state.attributes[ATTR_AP_COUNTRY] == "US"
    assert state.attributes[ATTR_AP_MESH_MODE] == "mesh"
    assert state.attributes[ATTR_AP_TIMEZONE] == "America/New_York"
    assert state.attributes[ATTR_AP_PAUSE_WIFI] is False
    assert state.attributes[ATTR_AP_DISABLE_ACL] is False
    assert state.attributes[ATTR_AP_CLIENT_COUNT] == 2

    ap_device = async_get_entry_device(
        dr.async_get(hass), (DOMAIN, "license-123_ap_20:6d:31:71:1d:d0"), entry.entry_id
    )
    router_device = async_get_entry_device(
        dr.async_get(hass), (DOMAIN, "license-123"), entry.entry_id
    )
    assert ap_device is not None
    assert router_device is not None
    assert ap_device.name == "Main Floor"
    assert ap_device.model == "fwap-D"
    assert ap_device.via_device_id == router_device.id


async def test_ap_status_binary_sensor_removed_when_ap_disappears(
    hass: HomeAssistant,
) -> None:
    """Test the AP entity is removed when the AP disappears from the payload."""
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

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_ap_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    entity_id = "binary_sensor.main_floor_ap_status"
    state = hass.states.get(entity_id)
    assert state is not None

    entity_registry = er.async_get(hass)
    assert entity_registry.async_get(entity_id) is not None

    await entry.runtime_data.integration_manager.async_reconcile_ap_entities(())

    assert entity_registry.async_get(entity_id) is None


async def test_ap_device_removed_when_ap_disappears(
    hass: HomeAssistant,
) -> None:
    """Test the AP device is removed when the AP disappears from the payload."""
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

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_ap_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)
    integration_manager = entry.runtime_data.integration_manager
    ap_identifier = integration_manager.build_ap_device_identifier("20:6D:31:71:1D:D0")
    primary_identifier = integration_manager.build_primary_device_identifier()
    entity_id = "binary_sensor.main_floor_ap_status"
    assert (
        async_get_entry_device(device_registry, ap_identifier, entry.entry_id)
        is not None
    )
    assert entity_registry.async_get(entity_id) is not None

    integration_manager.async_reconcile_ap_devices(())
    await hass.async_block_till_done()

    assert (
        async_get_entry_device(device_registry, ap_identifier, entry.entry_id) is None
    )
    assert (
        async_get_entry_device(device_registry, primary_identifier, entry.entry_id)
        is not None
    )
    assert entity_registry.async_get(entity_id) is None


async def test_ap_status_binary_sensor_exposes_live_attributes_and_stainfo_count(
    hass: HomeAssistant,
) -> None:
    """Test AP status exposes new 6 GHz, txPower, width, and live attributes."""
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

    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {
                        "model": "fwap-D",
                        "sysConfig": {
                            "name": "Lab AP",
                            "channel": {"2g": "1", "5g": "36", "6g": "5"},
                            "txPower": {"2g": 12, "5g": 16, "6g": 20},
                            "led": "on",
                            "country": "US",
                            "meshMode": "mesh",
                            "timezone": "UTC",
                            "pauseWifi": False,
                            "disableAcl": False,
                        },
                    }
                }
            }
        },
        "assets": {
            "02:00:00:00:01:01": {
                "mac": "02:00:00:00:01:01",
                "version": "1.2.3",
                "healthy": "Healthy",
                "healthySince": 1700000100,
                "cpu": 30.04,
                "freeMem": 0.4248,
                "ts": 1700003642,
                "sysUptime": 3600,
                "latencyToController": 1.214,
                "activeUplink": "eth1.32",
                "eths": {"eth1": {"connected": True, "linkSpeed": 2500}},
                "wifis": {
                    "wifi0": {"band": "2g", "temp": 42},
                    "wifi1": {"band": "5g", "temp": 46},
                    "wifi2": {"band": "6g", "temp": 49},
                },
                "backhaulState": "wired",
                "upstreamRSSIs": [-58],
                "upstreamRxRates": [866],
                "upstreamTxRates": [780],
                "aps": {
                    "ath0": {
                        "ssid": "TestNet",
                        "band": "2g",
                        "width": 20,
                        "txBytes": 100,
                        "rxBytes": 200,
                    },
                    "ath1": {
                        "ssid": "TestNet",
                        "band": "5g",
                        "width": 80,
                        "txBytes": 500,
                        "rxBytes": 600,
                    },
                    "ath2": {
                        "ssid": "TestNet",
                        "band": "6g",
                        "width": 160,
                        "txBytes": 900,
                        "rxBytes": 1000,
                    },
                },
            }
        },
        "hosts": [
            {
                "mac": "02:00:00:00:AA:01",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "band": "6g",
                    "ssid": "TestNet",
                },
            },
            {
                "mac": "02:00:00:00:AA:02",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "band": "5g",
                    "ssid": "TestNet",
                },
            },
        ],
    }

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = hass.states.get("binary_sensor.lab_ap_ap_status")
    assert state is not None
    assert state.state == STATE_ON
    assert state.attributes[ATTR_AP_CHANNEL_2G] == "1"
    assert state.attributes[ATTR_AP_CHANNEL_5G] == "36"
    assert state.attributes[ATTR_AP_CHANNEL_6G] == "5"
    assert state.attributes[ATTR_AP_TX_POWER] is None
    assert state.attributes[ATTR_AP_TX_POWER_2G] == 12
    assert state.attributes[ATTR_AP_TX_POWER_5G] == 16
    assert state.attributes[ATTR_AP_TX_POWER_6G] == 20
    assert state.attributes[ATTR_AP_CHANNEL_WIDTH_2G] == 20
    assert state.attributes[ATTR_AP_CHANNEL_WIDTH_5G] == 80
    assert state.attributes[ATTR_AP_CHANNEL_WIDTH_6G] == 160
    assert state.attributes[ATTR_AP_FIRMWARE_VERSION] == "1.2.3"
    assert state.attributes[ATTR_AP_BACKHAUL_STATE] == "wired"
    assert state.attributes[ATTR_AP_UPSTREAM_RSSI] == [-58]
    assert state.attributes[ATTR_AP_UPSTREAM_RX_RATE] == [866]
    assert state.attributes[ATTR_AP_UPSTREAM_TX_RATE] == [780]
    assert state.attributes[ATTR_AP_CLIENT_COUNT] == 2
    assert state.attributes[ATTR_AP_CLIENT_COUNT_2G] == 0
    assert state.attributes[ATTR_AP_CLIENT_COUNT_5G] == 1
    assert state.attributes[ATTR_AP_CLIENT_COUNT_6G] == 1
    assert state.attributes[ATTR_AP_RADIO_TEMPERATURE_2G] == 42
    assert state.attributes[ATTR_AP_RADIO_TEMPERATURE_5G] == 46
    assert state.attributes[ATTR_AP_RADIO_TEMPERATURE_6G] == 49
    assert state.attributes[ATTR_AP_CPU_USAGE_PERCENT] == 30.04
    assert state.attributes[ATTR_AP_FREE_MEMORY_PERCENT] == 42.5
    assert state.attributes[ATTR_AP_LATENCY_MS] == 1.214
    assert state.attributes[ATTR_AP_UPLINK_SPEED_MBPS] == 2500
    assert state.attributes[ATTR_AP_BOOTED_AT] == "2023-11-14T22:14:00+00:00"
    assert state.attributes[ATTR_AP_BOOTED_AT_TIMESTAMP] == 1700000040.0

    entity_entry = er.async_get(hass).async_get("binary_sensor.lab_ap_ap_status")
    assert entity_entry is not None
    assert (
        entity_entry.unique_id
        == f"{entry.entry_id}_ap_02:00:00:00:01:01_system_status_binary_sensor"
    )


async def test_ap_status_binary_sensor_old_firmware_leaves_new_attributes_none(
    hass: HomeAssistant,
) -> None:
    """Test old-firmware payload keeps tx_power string and None for live attrs."""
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

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_ap_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = hass.states.get("binary_sensor.main_floor_ap_status")
    assert state is not None
    assert state.attributes[ATTR_AP_TX_POWER] == "auto"
    assert state.attributes[ATTR_AP_CHANNEL_6G] is None
    assert state.attributes[ATTR_AP_TX_POWER_2G] is None
    assert state.attributes[ATTR_AP_TX_POWER_5G] is None
    assert state.attributes[ATTR_AP_TX_POWER_6G] is None
    assert state.attributes[ATTR_AP_CHANNEL_WIDTH_2G] is None
    assert state.attributes[ATTR_AP_CHANNEL_WIDTH_5G] is None
    assert state.attributes[ATTR_AP_CHANNEL_WIDTH_6G] is None
    assert state.attributes[ATTR_AP_FIRMWARE_VERSION] is None
    assert state.attributes[ATTR_AP_BACKHAUL_STATE] is None
    assert state.attributes[ATTR_AP_CLIENT_COUNT_2G] is None
    assert state.attributes[ATTR_AP_CLIENT_COUNT_5G] is None
    assert state.attributes[ATTR_AP_CLIENT_COUNT_6G] is None
    assert state.attributes[ATTR_AP_RADIO_TEMPERATURE_2G] is None
    assert state.attributes[ATTR_AP_CPU_USAGE_PERCENT] is None
    assert state.attributes[ATTR_AP_FREE_MEMORY_PERCENT] is None
    assert state.attributes[ATTR_AP_LATENCY_MS] is None
    assert state.attributes[ATTR_AP_UPLINK_SPEED_MBPS] is None
    assert state.attributes[ATTR_AP_BOOTED_AT] is None
    assert state.attributes[ATTR_AP_BOOTED_AT_TIMESTAMP] is None
    assert state.attributes[ATTR_AP_UPSTREAM_RSSI] is None
    assert state.attributes[ATTR_AP_UPSTREAM_RX_RATE] is None
    assert state.attributes[ATTR_AP_UPSTREAM_TX_RATE] is None


async def test_ap_status_binary_sensor_two_band_wired(
    hass: HomeAssistant,
) -> None:
    """Test 2-band wired AP leaves 6 GHz attrs None and upstream lists empty."""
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

    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:02:01": {
                        "model": "fwap-C",
                        "sysConfig": {
                            "name": "Office AP",
                            "channel": {"2g": "11", "5g": "149"},
                            "txPower": {"2g": 14, "5g": 18},
                        },
                    }
                }
            }
        },
        "assets": {
            "02:00:00:00:02:01": {
                "version": "1.2.2",
                "healthy": "Healthy",
                "healthySince": 1700000200,
                "backhaulState": "wired",
                "upstreamRSSIs": [],
                "upstreamRxRates": [],
                "upstreamTxRates": [],
                "aps": {
                    "ath0": {
                        "ssid": "TestNet",
                        "band": "2g",
                        "width": 20,
                        "txBytes": 100,
                        "rxBytes": 200,
                    },
                    "ath1": {
                        "ssid": "TestNet",
                        "band": "5g",
                        "width": 80,
                        "txBytes": 500,
                        "rxBytes": 600,
                    },
                },
            }
        },
    }

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = hass.states.get("binary_sensor.office_ap_ap_status")
    assert state is not None
    assert state.attributes[ATTR_AP_CHANNEL_2G] == "11"
    assert state.attributes[ATTR_AP_CHANNEL_5G] == "149"
    assert state.attributes[ATTR_AP_CHANNEL_6G] is None
    assert state.attributes[ATTR_AP_TX_POWER_2G] == 14
    assert state.attributes[ATTR_AP_TX_POWER_5G] == 18
    assert state.attributes[ATTR_AP_TX_POWER_6G] is None
    assert state.attributes[ATTR_AP_CHANNEL_WIDTH_2G] == 20
    assert state.attributes[ATTR_AP_CHANNEL_WIDTH_5G] == 80
    assert state.attributes[ATTR_AP_CHANNEL_WIDTH_6G] is None
    assert state.attributes[ATTR_AP_UPSTREAM_RSSI] == []
    assert state.attributes[ATTR_AP_UPSTREAM_RX_RATE] == []
    assert state.attributes[ATTR_AP_UPSTREAM_TX_RATE] == []
    assert state.attributes[ATTR_AP_CLIENT_COUNT] == 0


async def test_ap_status_binary_sensor_absent_when_no_aps(
    hass: HomeAssistant,
) -> None:
    """Test no AP status binary sensor is created when apc.assets is empty."""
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

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value={"policyRules": [], "networkConfig": {}}),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert [
        entity_id
        for entity_id in hass.states.async_entity_ids("binary_sensor")
        if entity_id.endswith("_ap_status")
    ] == []
    assert [
        entity_id
        for entity_id in hass.states.async_entity_ids("binary_sensor")
        if entity_id.endswith("_health")
    ] == []


async def test_ap_health_binary_sensor_states_and_reconcile(
    hass: HomeAssistant,
) -> None:
    """Test AP Health binary sensor problem states, missing data, and reconcile."""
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

    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Healthy AP"},
                    },
                    "02:00:00:00:01:02": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Degraded AP"},
                    },
                    "02:00:00:00:01:03": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Unknown AP"},
                    },
                    "02:00:00:00:01:04": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Offline Live AP"},
                    },
                }
            }
        },
        "assets": {
            "02:00:00:00:01:01": {"healthy": "Healthy", "healthySince": 1700000100},
            "02:00:00:00:01:02": {"healthy": "Degraded"},
            "02:00:00:00:01:03": {"cpu": 10.0},
        },
    }

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    healthy_state = hass.states.get("binary_sensor.healthy_ap_health")
    degraded_state = hass.states.get("binary_sensor.degraded_ap_health")
    unknown_state = hass.states.get("binary_sensor.unknown_ap_health")
    offline_state = hass.states.get("binary_sensor.offline_live_ap_health")

    assert healthy_state is not None
    assert healthy_state.state == STATE_OFF
    assert healthy_state.attributes["device_class"] == "problem"
    assert healthy_state.attributes[ATTR_AP_HEALTHY] == "Healthy"
    assert healthy_state.attributes[ATTR_AP_HEALTHY_SINCE_AT] == (
        "2023-11-14T22:15:00+00:00"
    )
    assert healthy_state.attributes[ATTR_AP_HEALTHY_SINCE_AT_TIMESTAMP] == 1700000100.0
    assert degraded_state is not None
    assert degraded_state.state == STATE_ON
    assert degraded_state.attributes[ATTR_AP_HEALTHY] == "Degraded"
    assert degraded_state.attributes[ATTR_AP_HEALTHY_SINCE_AT] is None
    assert unknown_state is not None
    assert unknown_state.state == STATE_UNKNOWN
    assert unknown_state.attributes[ATTR_AP_HEALTHY] is None
    assert offline_state is not None
    assert offline_state.state == STATE_UNAVAILABLE

    # D12 reconcile: keeping 02:00:00:00:01:01 keeps both status and health,
    # while removing 02:00:00:00:01:02 removes both its status and health.
    await entry.runtime_data.integration_manager.async_reconcile_ap_entities(
        ("02:00:00:00:01:01",)
    )
    registry = er.async_get(hass)
    assert registry.async_get("binary_sensor.healthy_ap_ap_status") is not None
    assert registry.async_get("binary_sensor.healthy_ap_health") is not None
    assert registry.async_get("binary_sensor.degraded_ap_ap_status") is None
    assert registry.async_get("binary_sensor.degraded_ap_health") is None


async def test_ap_health_binary_sensor_skips_switches_keeps_status_and_reconciles(
    hass: HomeAssistant,
) -> None:
    """Test switches keep Switch status, get no Health, and stale Health is pruned."""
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

    registry = er.async_get(hass)
    stale_switch_health = registry.async_get_or_create(
        "binary_sensor",
        DOMAIN,
        f"{entry.entry_id}_ap_02:00:00:00:02:01_health_binary_sensor",
        config_entry=entry,
    )

    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {
                        "model": "fwap-F",
                        "sysConfig": {"name": "Lab AP"},
                    },
                    "02:00:00:00:02:01": {
                        "model": "fwsw-B",
                        "sysConfig": {"name": "Core Switch"},
                    },
                    "02:00:00:00:03:01": {
                        "model": "fwsw-B",
                        "sysConfig": {"name": "Desk Switch"},
                    },
                    "02:00:00:00:04:01": {
                        "sysConfig": {"name": "Modelless Live"},
                    },
                    "02:00:00:00:05:01": {
                        "sysConfig": {"name": "Modelless Offline"},
                    },
                }
            }
        },
        "assets": {
            "02:00:00:00:01:01": {"healthy": "Healthy"},
            "02:00:00:00:04:01": {"healthy": "Healthy"},
        },
    }

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    # Stale switch Health entity removed during setup reconcile.
    assert registry.async_get(stale_switch_health.entity_id) is None

    ap_uids = {
        e.unique_id
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
        if e.domain == "binary_sensor" and "_ap_" in e.unique_id
    }
    # Every asset keeps system_status.
    for asset_id in (
        "02:00:00:00:01:01",
        "02:00:00:00:02:01",
        "02:00:00:00:03:01",
        "02:00:00:00:04:01",
        "02:00:00:00:05:01",
    ):
        assert f"{entry.entry_id}_ap_{asset_id}_system_status_binary_sensor" in ap_uids

    # Only AP and model-less-with-live get health.
    assert f"{entry.entry_id}_ap_02:00:00:00:01:01_health_binary_sensor" in ap_uids
    assert f"{entry.entry_id}_ap_02:00:00:00:04:01_health_binary_sensor" in ap_uids
    for non_ap_id in (
        "02:00:00:00:02:01",
        "02:00:00:00:03:01",
        "02:00:00:00:05:01",
    ):
        assert f"{entry.entry_id}_ap_{non_ap_id}_health_binary_sensor" not in ap_uids

    # Removing one switch from assets removes its system_status too.
    await entry.runtime_data.integration_manager.async_reconcile_ap_entities(
        ("02:00:00:00:01:01", "02:00:00:00:02:01")
    )
    remaining_uids = {
        e.unique_id
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
        if e.domain == "binary_sensor" and "_ap_" in e.unique_id
    }
    assert (
        f"{entry.entry_id}_ap_02:00:00:00:01:01_system_status_binary_sensor"
        in remaining_uids
    )
    assert (
        f"{entry.entry_id}_ap_02:00:00:00:01:01_health_binary_sensor" in remaining_uids
    )
    assert (
        f"{entry.entry_id}_ap_02:00:00:00:02:01_system_status_binary_sensor"
        in remaining_uids
    )
    assert (
        f"{entry.entry_id}_ap_02:00:00:00:03:01_system_status_binary_sensor"
        not in remaining_uids
    )


async def test_ssid_binary_sensor_exposes_live_traffic_attributes(
    hass: HomeAssistant,
) -> None:
    """Test SSID status carries client count and per-band traffic attributes."""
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

    payload = _ssid_runtime_payload()
    payload["assets"] = {
        "20:6D:31:71:1D:D0": {
            "mac": "20:6D:31:71:1D:D0",
            "aps": {
                "ath0": {
                    "ssid": "Castle Guest",
                    "band": "2g",
                    "txBytes": 400,
                    "rxBytes": 900,
                },
                "ath1": {
                    "ssid": "Castle Guest",
                    "band": "5g",
                    "txBytes": 1200,
                    "rxBytes": 3400,
                },
            },
        }
    }
    payload["hosts"] = [
        {
            "mac": "02:00:00:00:AA:01",
            "staInfo": {
                "assetUID": "20:6D:31:71:1D:D0",
                "ssid": "Castle Guest",
                "band": "5g",
            },
        },
        {
            "mac": "02:00:00:00:AA:02",
            "staInfo": {
                "assetUID": "20:6D:31:71:1D:D0",
                "ssid": "Castle Guest",
                "band": "2g",
            },
        },
    ]

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = hass.states.get("binary_sensor.firewalla_ssid_castle_guest_status")
    assert state is not None
    assert state.attributes[ATTR_SSID_CLIENT_COUNT] == 2
    assert state.attributes[ATTR_SSID_TRANSMITTED_BYTES_2G] == 400
    assert state.attributes[ATTR_SSID_RECEIVED_BYTES_2G] == 900
    assert state.attributes[ATTR_SSID_TRANSMITTED_BYTES_5G] == 1200
    assert state.attributes[ATTR_SSID_RECEIVED_BYTES_5G] == 3400
    assert state.attributes[ATTR_SSID_TRANSMITTED_BYTES_6G] is None
    assert state.attributes[ATTR_SSID_RECEIVED_BYTES_6G] is None


async def test_ap_and_ssid_reconcile_retire_old_sensor_entities(
    hass: HomeAssistant,
) -> None:
    """Test setup reconcile drops retired AP and SSID sensor registry entries."""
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
        options={CONF_ENABLE_SSID_ENTITIES: True},
    )
    entry.add_to_hass(hass)

    registry = er.async_get(hass)
    old_ap_sensor = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{entry.entry_id}_ap_20:6D:31:71:1D:D0_clients_sensor",
        config_entry=entry,
    )
    old_ssid_sensor = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{entry.entry_id}_ssid_f185dc47-2730-48a8-844c-b57aa31af4ba_clients_sensor",
        config_entry=entry,
    )

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_ssid_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert registry.async_get(old_ap_sensor.entity_id) is None
    assert registry.async_get(old_ssid_sensor.entity_id) is None
    assert (
        registry.async_get("binary_sensor.firewalla_ssid_castle_guest_status")
        is not None
    )
    assert registry.async_get("switch.firewalla_ssid_castle_guest") is not None
    assert registry.async_get("binary_sensor.main_floor_ap_status") is not None
    assert registry.async_get("binary_sensor.main_floor_health") is not None


def _gold_ports_payload() -> dict[str, object]:
    """Return a raw init payload with extended Gold port telemetry."""
    return {
        "policyRules": [],
        "fanSpeed": 2500,
        "nicStates": {
            "eth0": {
                "carrier": "1",
                "speed": "1000",
                "address": "20:6D:31:01:5E:DD",
                "duplex": "full",
                "linkDown": 3,
                "rxError": 1,
                "txError": 2,
                "crcError": 3,
            },
            "eth1": {
                "carrier": "0",
                "speed": "-1",
                "address": "20:6D:31:01:5E:DE",
                "duplex": "half",
                "linkDown": 0,
                "rxError": 0,
                "txError": "bad",
                "crcError": 0,
            },
        },
    }


def _snapshot_with_runtime(
    runtime: FirewallaApplianceRuntimeInput,
) -> FirewallaRuntimeSnapshot:
    """Return a runtime snapshot carrying the requested appliance runtime."""
    return FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.168.200.1",
            group_name="Firewalla",
            device_name=None,
            model="gold",
            serial_number="serial-123",
            software_version="1.0.0",
        ),
        appliance_runtime=runtime,
        policy_rules=(),
        exception_rule_count=0,
        hosts=(_box_host(),),
    )


async def test_system_status_exposes_ports_with_error_counters(
    hass: HomeAssistant,
) -> None:
    """Test Gold ports publish duplex, link drops and summed errors."""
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
            new=AsyncMock(return_value=_gold_ports_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    system_state = _binary_sensor_state_for_unique_suffix(
        hass, "_system_status_binary_sensor"
    )
    assert system_state is not None

    # Original fields render byte-for-byte; extensions ride alongside.
    assert system_state.attributes[ATTR_SYSTEM_PORTS] == {
        "eth0": {
            "link": "up",
            "speed_mbps": 1000,
            "mac": "20:6D:31:01:5E:DD",
            "duplex": "full",
            "link_drops": 3,
            "errors": 6,
        },
        # One malformed error counter voids the whole sum, not the record.
        "eth1": {
            "link": "down",
            "speed_mbps": None,
            "mac": "20:6D:31:01:5E:DE",
            "duplex": "half",
            "link_drops": 0,
            "errors": None,
        },
    }
    # Zero counters are data, not absence.
    assert system_state.attributes[ATTR_SYSTEM_PORTS]["eth1"]["link_drops"] == 0
    assert system_state.attributes[ATTR_SYSTEM_FAN_SPEED_RPM] == 2500
    assert ATTR_DETAILS_TRUNCATED not in system_state.attributes


async def test_system_status_exposes_booted_at_and_holds_jitter(
    hass: HomeAssistant,
) -> None:
    """Test booted_at pairs with its epoch twin and holds 60s jitter.

    The boot instant derives from the completed refresh timestamp minus valid
    uptime, rounded to the minute. A later poll whose candidate moves by at
    most a minute keeps the previous instant; a larger move republishes.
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
    )
    entry.add_to_hass(hass)
    current = {
        "snapshot": _snapshot_with_runtime(
            FirewallaApplianceRuntimeInput(uptime_seconds=3600)
        )
    }

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            side_effect=lambda *args, **kwargs: current["snapshot"],
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        def _booted_attributes() -> tuple[object, object]:
            state = _binary_sensor_state_for_unique_suffix(
                hass, "_system_status_binary_sensor"
            )
            assert state is not None
            return (
                state.attributes[ATTR_SYSTEM_BOOTED_AT],
                state.attributes[ATTR_SYSTEM_BOOTED_AT_TIMESTAMP],
            )

        updated_at = entry.runtime_data.coordinator.last_runtime_data_updated_at
        assert updated_at is not None
        expected_epoch = round((updated_at.timestamp() - 3600) / 60) * 60
        booted_at, booted_at_timestamp = _booted_attributes()
        assert booted_at_timestamp == expected_epoch
        assert booted_at == datetime.fromtimestamp(expected_epoch, tz=UTC).isoformat()

        # A 60-second candidate move holds the previous instant.
        current["snapshot"] = _snapshot_with_runtime(
            FirewallaApplianceRuntimeInput(uptime_seconds=3660)
        )
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        assert _booted_attributes() == (booted_at, booted_at_timestamp)

        # A larger move republishes the new rounded instant.
        current["snapshot"] = _snapshot_with_runtime(
            FirewallaApplianceRuntimeInput(uptime_seconds=7200)
        )
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        moved_at, moved_at_timestamp = _booted_attributes()
        assert moved_at_timestamp != booted_at_timestamp
        assert moved_at_timestamp is not None
        assert (
            moved_at == datetime.fromtimestamp(moved_at_timestamp, tz=UTC).isoformat()
        )

        # Missing uptime publishes a missing boot time, never a guess.
        current["snapshot"] = _snapshot_with_runtime(FirewallaApplianceRuntimeInput())
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        assert _booted_attributes() == (None, None)


def _ap_live_payload() -> dict[str, object]:
    """Return a raw init payload with a live AP7 access point."""
    payload = _ap_runtime_payload()
    assert isinstance(payload["networkConfig"], dict)
    payload["assets"] = {
        "20:6D:31:71:1D:D0": {
            "mac": "02:00:00:00:01:01",
            "healthy": "Healthy",
            "activeUplink": "eth1.32",
            "lldp": {
                "entries": [
                    {"port": "eth0", "chassis_id": "02:00:00:00:99:01"},
                    {"port": "eth1", "chassis_id": "7C:10:C9:11:22:33"},
                ]
            },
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
    }
    return payload


def _setup_entry(hass: HomeAssistant) -> MockConfigEntry:
    """Add one config entry; the caller patches the init payload."""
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
    return entry


async def test_ap_status_exposes_live_telemetry_extensions(
    hass: HomeAssistant,
) -> None:
    """Test AP Status publishes uplink MAC, loads, storage, dates and ports."""
    entry = _setup_entry(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_ap_live_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = _binary_sensor_state_for_unique_suffix(
        hass, "_ap_20:6D:31:71:1D:D0_system_status_binary_sensor"
    )
    assert state is not None
    assert state.attributes[ATTR_AP_UPLINK_MAC] == "7c:10:c9:11:22:33"
    assert state.attributes[ATTR_AP_ACTIVE_CONNECTIONS] == 7
    assert state.attributes[ATTR_AP_LOAD_1M] == 0.10
    assert state.attributes[ATTR_AP_LOAD_5M] == 0.20
    assert state.attributes[ATTR_AP_LOAD_15M] == 0.30
    assert state.attributes[ATTR_AP_FREE_STORAGE_PERCENT] == 42.0
    assert state.attributes[ATTR_AP_PORTS] == {
        "eth0": {
            "link": "down",
            "link_state": "down",
            "speed_mbps": None,
            "transmitted_bytes": None,
            "received_bytes": None,
        },
        "eth1": {
            "link": "up",
            "link_state": "up",
            "speed_mbps": 2500,
            "transmitted_bytes": 1000,
            "received_bytes": 2000,
        },
    }
    expected_firmware_at = datetime.fromtimestamp(1774285600, tz=UTC).isoformat()
    assert state.attributes[ATTR_AP_LAST_FIRMWARE_UPDATE_AT] == expected_firmware_at
    assert state.attributes[ATTR_AP_LAST_FIRMWARE_UPDATE_AT_TIMESTAMP] == 1774285600
    assert state.attributes[ATTR_AP_LAST_CONFIG_APPLIED_AT] == expected_firmware_at
    assert state.attributes[ATTR_AP_LAST_CONFIG_APPLIED_AT_TIMESTAMP] == 1774285600
    assert ATTR_DETAILS_TRUNCATED not in state.attributes


async def test_system_status_exposes_controller_flags(
    hass: HomeAssistant,
) -> None:
    """Test System Status publishes controller-wide switch and Wi-Fi flags."""
    payload = _runtime_payload()
    network_config = payload.setdefault("networkConfig", {})
    assert isinstance(network_config, dict)
    network_config["apc"] = {
        "globalSysConfig": {
            "stp": {"enable": True, "protocol": "rstp"},
            "stormControl": False,
            "flowControl": True,
            "lldpd": {"enabled": True},
            "autoSteer": True,
            "autoOptimizeWifi": {"enabled": False},
            "useDfsChannels": True,
        }
    }
    entry = _setup_entry(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = _binary_sensor_state_for_unique_suffix(hass, "_system_status_binary_sensor")
    assert state is not None
    assert state.attributes[ATTR_SYSTEM_STP_ENABLED] is True
    assert state.attributes[ATTR_SYSTEM_STP_PROTOCOL] == "rstp"
    assert state.attributes[ATTR_SYSTEM_STORM_CONTROL] is False
    assert state.attributes[ATTR_SYSTEM_FLOW_CONTROL] is True
    assert state.attributes[ATTR_SYSTEM_LLDP_ENABLED] is True
    assert state.attributes[ATTR_SYSTEM_WIFI_AUTO_STEER] is True
    assert state.attributes[ATTR_SYSTEM_WIFI_AUTO_OPTIMIZE] is False
    assert state.attributes[ATTR_SYSTEM_WIFI_DFS_CHANNELS] is True


def _wan_usage_payload() -> dict[str, object]:
    """Return an init payload with WAN usage, duplicate labels and plans."""
    return {
        "policyRules": [],
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {
                            "name": "WAN",
                            "type": "wan",
                            "uuid": "wan-dup-a",
                        }
                    },
                    "eth1": {
                        "meta": {
                            "name": "WAN",
                            "type": "wan",
                            "uuid": "wan-dup-b",
                        }
                    },
                }
            }
        },
        "networkProfiles": {
            "wan-dup-a": {"intf": "eth0"},
            "wan-dup-b": {"intf": "eth1"},
        },
        "monthlyDataUsageOnWans": {
            "wan-dup-a": {"totalDownload": 1_500_000_000, "totalUpload": 500_000_000},
            "wan-dup-b": {"totalDownload": 333, "totalUpload": None},
            "wan-zero": {"totalDownload": 0, "totalUpload": 0},
        },
        "dataUsagePlan": {
            "total": 9_999_999,
            "date": 99,
            "wanConfs": {
                "wan-dup-a": {"enable": True, "total": 1_000_000_000, "date": 12},
                "wan-plan-only": {"enable": True, "total": 100_000, "date": 40},
            },
        },
    }


async def test_system_status_joins_wan_usage_with_data_plans(
    hass: HomeAssistant,
) -> None:
    """Test usage labels allocate first and plans join by UUID."""
    entry = _setup_entry(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_wan_usage_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = _binary_sensor_state_for_unique_suffix(hass, "_system_status_binary_sensor")
    assert state is not None
    usage = state.attributes[ATTR_SYSTEM_CURRENT_WAN_USAGE]
    # First duplicate claimant keeps the label; the second falls back to UUID.
    assert usage["WAN"] == {
        "download_bytes": 1_500_000_000,
        "upload_bytes": 500_000_000,
        "total_bytes": 2_000_000_000,
        "data_plan": {
            "total_bytes": 1_000_000_000,
            "reset_day": 12,
            "used_percent": 200.0,
        },
    }
    assert usage["wan-dup-b"] == {
        "download_bytes": 333,
        "upload_bytes": None,
        "total_bytes": 333,
    }
    assert "data_plan" not in usage["wan-dup-b"]
    # Zero usage still publishes totals; the plan-only row has null usage.
    assert usage["wan-zero"]["total_bytes"] == 0
    assert "data_plan" not in usage["wan-zero"]
    assert usage["wan-plan-only"] == {
        "download_bytes": None,
        "upload_bytes": None,
        "total_bytes": None,
        "data_plan": {
            "total_bytes": 100_000,
            "reset_day": None,
            "used_percent": None,
        },
    }
    assert ATTR_DETAILS_TRUNCATED not in state.attributes


async def test_system_status_exposes_settings_attributes(
    hass: HomeAssistant,
) -> None:
    """Test System Status publishes box-wide settings branches."""
    payload = _runtime_payload()
    payload["dohConfig"] = {
        "selectedServers": ["https://dns.example/dns-query", ""],
        "killSwitch": True,
    }
    payload["safeSearchConfig"] = {"youtube": "on", "google": "off"}
    payload["remoteSupport"] = False
    payload["releaseType"] = "beta"
    payload["no_auto_upgrade"] = True
    entry = _setup_entry(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = _binary_sensor_state_for_unique_suffix(hass, "_system_status_binary_sensor")
    assert state is not None
    assert state.attributes[ATTR_SYSTEM_DOH_SERVERS] == [
        "https://dns.example/dns-query"
    ]
    assert state.attributes[ATTR_SYSTEM_DOH_KILL_SWITCH] is True
    assert state.attributes[ATTR_SYSTEM_SAFE_SEARCH] == {
        "youtube": True,
        "google": False,
    }
    assert state.attributes[ATTR_SYSTEM_REMOTE_SUPPORT] is False
    assert state.attributes[ATTR_SYSTEM_RELEASE_TYPE] == "beta"
    assert state.attributes[ATTR_SYSTEM_AUTO_UPGRADE] is False
    assert ATTR_DETAILS_TRUNCATED not in state.attributes


async def test_system_status_settings_absent_read_unknown(
    hass: HomeAssistant,
) -> None:
    """Test missing settings branches publish unknown rather than defaults."""
    entry = _setup_entry(hass)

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

    state = _binary_sensor_state_for_unique_suffix(hass, "_system_status_binary_sensor")
    assert state is not None
    assert state.attributes[ATTR_SYSTEM_DOH_SERVERS] is None
    assert state.attributes[ATTR_SYSTEM_DOH_KILL_SWITCH] is None
    assert state.attributes[ATTR_SYSTEM_SAFE_SEARCH] is None
    assert state.attributes[ATTR_SYSTEM_REMOTE_SUPPORT] is None
    assert state.attributes[ATTR_SYSTEM_RELEASE_TYPE] is None
    assert state.attributes[ATTR_SYSTEM_AUTO_UPGRADE] is None


def _inventory_host(
    mac: str,
    name: str,
    *,
    first_found: float | None,
    last_active: float | None = 5000.0,
) -> FirewallaHostRuntime:
    """Return one inventory host with discovery and activity timestamps."""
    return FirewallaHostRuntime(
        mac=mac,
        host_name=name,
        ip_address=None,
        group_name=None,
        network_name=None,
        connection_type=None,
        last_active=last_active,
        download_bytes=None,
        upload_bytes=None,
        stale=False,
        first_found=first_found,
    )


def _security_payload() -> dict[str, object]:
    """Return an init payload with populated security and UPnP branches."""
    return {
        "policyRules": [],
        "weakPasswordScanResult": {
            "lastCompletedScanTs": 1774287000,
            "tasks": {
                "task-1": {
                    "state": "complete",
                    "ets": 100,
                    "results": [
                        {"host": "AA:BB:CC:DD:EE:01", "result": [{"user": "root"}]},
                        {"host": "unknown-box", "result": [{"user": "admin"}]},
                        {"host": "AA:BB:CC:DD:EE:02", "result": []},
                    ],
                }
            },
        },
        "recentBlockStatsAggr": [
            {
                "ts": 1774285600,
                "blockStats": [
                    {"key": "ads", "destCnt": 10, "deviceCnt": 2},
                    {"key": "ads", "destCnt": 5, "deviceCnt": 1},
                ],
            }
        ],
        "dailyInboundBlockStats": [
            {
                "ts": 1774285600,
                "countryCnt": 2,
                "records": [
                    {"country": "US", "cnt": 9},
                    {"country": "DE", "cnt": 4},
                ],
            }
        ],
        "scan": {
            "upnp": [
                {
                    "enabled": True,
                    "protocol": "TCP",
                    "public": {"port": 8080},
                    "private": {"host": "cam", "port": 80},
                    "description": "Cam",
                }
            ]
        },
    }


def _snapshot_with_inventory(
    *hosts: FirewallaHostRuntime, active_alarms: int = 0
) -> FirewallaRuntimeSnapshot:
    """Return a snapshot with inventory hosts and an optional active alarm."""
    alarms = (
        (
            FirewallaAlarm(
                alarm_id="1728",
                alarm_type="ALARM_INTEL",
                device_name="new-laptop",
                message="test alarm",
                state="active",
                is_archived=False,
                fired_at=4999.0,
                remote_category=None,
                remote_host=None,
                remote_ip=None,
                remote_app=None,
                remote_region=None,
                remote_latitude=None,
                remote_longitude=None,
                interface_name=None,
                protocol=None,
                severity=None,
            ),
        )
        if active_alarms
        else ()
    )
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
        alarms=alarms,
        active_alarm_count=active_alarms,
    )


async def test_alarm_active_exposes_security_summaries(
    hass: HomeAssistant,
) -> None:
    """Test Alarm Active publishes security summaries without changing is_on."""
    entry = _setup_entry(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_security_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_inventory(
                _inventory_host("AA:BB:CC:DD:EE:01", "new-laptop", first_found=4990.0),
                _inventory_host(
                    "AA:BB:CC:DD:EE:02", "old-server", first_found=-95000.0
                ),
                _inventory_host("AA:BB:CC:DD:EE:03", "no-discovery", first_found=None),
                active_alarms=1,
            ),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    alarm_state = _binary_sensor_state_for_unique_suffix(
        hass, "_alarm_active_binary_sensor"
    )
    assert alarm_state is not None
    assert alarm_state.state == STATE_ON
    assert alarm_state.attributes[ATTR_ALARM_ACTIVE_COUNT] == 1
    # The inventory MAC resolves to the host label; unknown raw values stay.
    assert alarm_state.attributes[ATTR_ALARM_WEAK_PASSWORDS] == {
        "count": 2,
        "hosts_scanned": 3,
        "weak_hosts": ["new-laptop", "unknown-box"],
    }
    assert alarm_state.attributes[ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT] == iso_instant(
        1774287000.0
    )
    assert (
        alarm_state.attributes[ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT_TIMESTAMP]
        == 1774287000.0
    )
    assert alarm_state.attributes[ATTR_ALARM_BLOCKED_DESTINATIONS_TODAY] == {
        "count": 15,
        "host_count": 2,
        "by_category": {"ads": {"destinations": 15, "host_count": 2}},
        "window_start": iso_instant(1774285600.0),
        "window_start_timestamp": 1774285600.0,
    }
    assert alarm_state.attributes[ATTR_ALARM_BLOCKED_INBOUND_TODAY] == {
        "count": 13,
        "region_count": 2,
        "top_regions": [
            {"region": "US", "count": 9},
            {"region": "DE", "count": 4},
        ],
        "window_start": iso_instant(1774285600.0),
        "window_start_timestamp": 1774285600.0,
    }
    assert alarm_state.attributes[ATTR_ALARM_UPNP_MAPPINGS] == {
        "count": 1,
        "mappings": [
            {
                "protocol": "TCP",
                "public_port": 8080,
                "private_ip": "cam",
                "private_port": 80,
                "description": "Cam",
            }
        ],
    }
    assert ATTR_DETAILS_TRUNCATED not in alarm_state.attributes

    system_state = _binary_sensor_state_for_unique_suffix(
        hass, "_system_status_binary_sensor"
    )
    assert system_state is not None
    assert system_state.attributes[ATTR_SYSTEM_NEW_HOSTS_24H] == {
        "count": 1,
        "window_seconds": 86400,
        "hosts": ["new-laptop"],
    }
    assert system_state.attributes[ATTR_SYSTEM_NEW_HOSTS_7D] == {
        "count": 2,
        "window_seconds": 604800,
        "hosts": ["new-laptop", "old-server"],
    }
    assert ATTR_DETAILS_TRUNCATED not in system_state.attributes


async def test_alarm_active_is_off_with_security_but_no_alarms(
    hass: HomeAssistant,
) -> None:
    """Test security summaries never drive the alarm predicate."""
    entry = _setup_entry(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_security_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_inventory(
                _inventory_host("AA:BB:CC:DD:EE:01", "new-laptop", first_found=4990.0),
            ),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    alarm_state = _binary_sensor_state_for_unique_suffix(
        hass, "_alarm_active_binary_sensor"
    )
    assert alarm_state is not None
    assert alarm_state.state == STATE_OFF
    assert alarm_state.attributes[ATTR_ALARM_ACTIVE_COUNT] == 0
    assert alarm_state.attributes[ATTR_ALARM_WEAK_PASSWORDS] is not None


async def test_alarm_active_missing_branches_are_unknown(
    hass: HomeAssistant,
) -> None:
    """Test absent security branches publish unknown rather than empty."""
    entry = _setup_entry(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_inventory(
                _inventory_host(
                    "AA:BB:CC:DD:EE:01",
                    "host",
                    first_found=None,
                    last_active=None,
                ),
            ),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    alarm_state = _binary_sensor_state_for_unique_suffix(
        hass, "_alarm_active_binary_sensor"
    )
    assert alarm_state is not None
    assert alarm_state.attributes[ATTR_ALARM_WEAK_PASSWORDS] is None
    assert alarm_state.attributes[ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT] is None
    assert (
        alarm_state.attributes[ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT_TIMESTAMP] is None
    )
    assert alarm_state.attributes[ATTR_ALARM_BLOCKED_DESTINATIONS_TODAY] is None
    assert alarm_state.attributes[ATTR_ALARM_BLOCKED_INBOUND_TODAY] is None
    assert alarm_state.attributes[ATTR_ALARM_UPNP_MAPPINGS] is None

    system_state = _binary_sensor_state_for_unique_suffix(
        hass, "_system_status_binary_sensor"
    )
    assert system_state is not None
    # No host was ever active, so the windows are unknown rather than empty.
    assert system_state.attributes[ATTR_SYSTEM_NEW_HOSTS_24H] is None
    assert system_state.attributes[ATTR_SYSTEM_NEW_HOSTS_7D] is None


async def test_system_status_new_hosts_cap_marks_truncation(
    hass: HomeAssistant,
) -> None:
    """Test a >20-host window keeps the full count with a truncation marker."""
    entry = _setup_entry(hass)
    hosts = [
        _inventory_host(
            f"AA:BB:CC:DD:EE:{index:02d}",
            f"new-host-{index:02d}",
            first_found=4990.0,
        )
        for index in range(25)
    ]

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_inventory(*hosts),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    system_state = _binary_sensor_state_for_unique_suffix(
        hass, "_system_status_binary_sensor"
    )
    assert system_state is not None
    window_24h = system_state.attributes[ATTR_SYSTEM_NEW_HOSTS_24H]
    assert window_24h["count"] == 25
    assert len(window_24h["hosts"]) == 20
    assert system_state.attributes[ATTR_DETAILS_TRUNCATED] is True


async def test_system_status_plan_only_wan_labels_bound_and_skip(
    hass: HomeAssistant,
) -> None:
    """Test overlong plan-only WAN labels bound or skip with a marker."""
    entry = _setup_entry(hass)
    payload = _runtime_payload()
    payload["networkConfig"] = {
        "interface": {
            "phy": {
                # The inventory names this plan-only WAN with 129 bytes.
                "eth0": {
                    "meta": {
                        "name": "n" * 129,
                        "type": "wan",
                        "uuid": "wan-uuid-long",
                    }
                }
            }
        }
    }
    payload["networkProfiles"] = {"wan-uuid-long": {"intf": "eth0"}}
    payload["dataUsagePlan"] = {
        "wanConfs": {
            "wan-uuid-long": {"enable": True, "total": 1000, "date": 1},
            # A 200-byte UUID cannot be keyed safely, so it skips entirely.
            "u" * 200: {"enable": True, "total": 1000, "date": 1},
        }
    }

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_inventory(
                _inventory_host("AA:BB:CC:DD:EE:01", "host", first_found=4990.0),
            ),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    system_state = _binary_sensor_state_for_unique_suffix(
        hass, "_system_status_binary_sensor"
    )
    assert system_state is not None
    usage = system_state.attributes[ATTR_SYSTEM_CURRENT_WAN_USAGE]
    # The 129-byte inventory name bounds to the display limit; the 200-byte
    # UUID row is gone entirely instead of leaving a phantom.
    assert set(usage) == {"n" * 128}
    assert usage["n" * 128]["data_plan"] is not None
    assert "u" * 200 not in usage
    assert system_state.attributes[ATTR_DETAILS_TRUNCATED] is True


def _switch_payload() -> dict[str, object]:
    """Return a raw init payload with a Firewalla switch and one LAN."""
    return {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:02:01": {
                        "model": "FWSW-B",
                        "sysConfig": {"name": "Core Switch"},
                        "ver": "0.6.35",
                        "ip": "192.0.2.2",
                        "switchSysConfig": {
                            "portSettings": {
                                "1": {
                                    "pvid": 10,
                                    "untagged": [10],
                                    "tagged": [20, 30],
                                    "app": {"lanUid": "lan-uuid-1"},
                                },
                                "2": {
                                    "pvid": 1,
                                    "untagged": [],
                                    "tagged": [],
                                },
                            }
                        },
                    }
                }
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
    }


async def test_switch_status_replaces_ap_status_for_switches(
    hass: HomeAssistant,
) -> None:
    """Test switches publish Switch Status with VLAN ports and no AP fields.

    The sensor reuses the existing entry-scoped unique ID, so user entity
    IDs survive the relabel; only the purpose and switch attributes change.
    """
    entry = _setup_entry(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_switch_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = _binary_sensor_state_for_unique_suffix(
        hass, "_ap_02:00:00:00:02:01_system_status_binary_sensor"
    )
    assert state is not None
    assert state.attributes[ATTR_PURPOSE] == "purpose_switch_status"
    assert state.attributes[ATTR_SWITCH_NAME] == "Core Switch"
    assert state.attributes[ATTR_SWITCH_MODEL] == "FWSW-B"
    assert state.attributes[ATTR_SWITCH_FIRMWARE_VERSION] == "0.6.35"
    assert state.attributes[ATTR_SWITCH_IP_ADDRESS] == "192.0.2.2"
    assert state.attributes[ATTR_SWITCH_PORTS] == {
        "1": {
            "link": None,
            "speed_mbps": None,
            "pvid": 10,
            "untagged": [10],
            "tagged": [20, 30],
            "network": "Office LAN",
        },
        "2": {
            "link": None,
            "speed_mbps": None,
            "pvid": 1,
            "untagged": [],
            "tagged": [],
            "network": None,
        },
    }
    for ap_radio_key in (
        "channel_5g",
        "tx_power",
        "client_count",
        "uplink_speed_mbps",
        "healthy",
    ):
        assert ap_radio_key not in state.attributes
    assert ATTR_DETAILS_TRUNCATED not in state.attributes


def _disk_snapshot(*mounts: str) -> FirewallaRuntimeSnapshot:
    """Return a snapshot carrying disk usage for the requested mounts."""
    return FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.168.200.1",
            group_name="Firewalla",
            device_name=None,
            model="gold",
            serial_number="serial-123",
            software_version="1.0.0",
        ),
        appliance_runtime=FirewallaApplianceRuntimeInput(
            disk_usages=tuple(
                FirewallaDiskUsageInput(
                    mount=mount, capacity_ratio=0.29, used_bytes=None, size_bytes=None
                )
                for mount in mounts
            ),
        ),
        policy_rules=(),
        exception_rule_count=0,
        hosts=(_box_host(),),
    )


async def test_system_status_picks_up_later_mounts_and_ports(
    hass: HomeAssistant,
) -> None:
    """Test a later refresh publishes a new mount and a new Gold port."""
    entry = _setup_entry(hass)
    current: dict[str, object] = {
        "payload": {
            "policyRules": [],
            "nicStates": {"eth0": {"carrier": "1", "speed": "1000"}},
        },
        "snapshot": _disk_snapshot("/"),
    }

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            side_effect=lambda *args, **kwargs: current["payload"],
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            side_effect=lambda *args, **kwargs: current["snapshot"],
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        def _system_attributes() -> dict[str, object]:
            state = _binary_sensor_state_for_unique_suffix(
                hass, "_system_status_binary_sensor"
            )
            assert state is not None
            return dict(state.attributes)

        assert _system_attributes()[ATTR_SYSTEM_DISK_USAGE_PERCENT_BY_MOUNT] == {
            "/": 29
        }
        assert set(_system_attributes()[ATTR_SYSTEM_PORTS]) == {"eth0"}

        current["payload"] = {
            "policyRules": [],
            "nicStates": {
                "eth0": {"carrier": "1", "speed": "1000"},
                "eth1": {"carrier": "1", "speed": "2500"},
            },
        }
        current["snapshot"] = _disk_snapshot("/", "/data")
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

        assert _system_attributes()[ATTR_SYSTEM_DISK_USAGE_PERCENT_BY_MOUNT] == {
            "/": 29,
            "/data": 29,
        }
        assert set(_system_attributes()[ATTR_SYSTEM_PORTS]) == {"eth0", "eth1"}


async def test_ap_and_switch_pick_up_later_ports(
    hass: HomeAssistant,
) -> None:
    """Test a later refresh publishes a new AP eth and a new switch port."""
    entry = _setup_entry(hass)

    def _wireless_payload(
        extra_eth: bool, extra_switch_port: bool
    ) -> dict[str, object]:
        eths: dict[str, object] = {
            "eth0": {"connected": True, "linkState": "up", "linkSpeed": 1000}
        }
        if extra_eth:
            eths["eth1"] = {
                "connected": True,
                "linkState": "up",
                "linkSpeed": 2500,
            }
        port_settings: dict[str, object] = {
            "1": {"pvid": 10, "untagged": [10], "tagged": []}
        }
        if extra_switch_port:
            port_settings["2"] = {"pvid": 1, "untagged": [], "tagged": []}
        return {
            "policyRules": [],
            "networkConfig": {
                "apc": {
                    "assets": {
                        "asset-ap-1": {
                            "model": "fwap-D",
                            "sysConfig": {"name": "Main Floor"},
                        },
                        "asset-sw-1": {
                            "model": "FWSW-B",
                            "sysConfig": {"name": "Core Switch"},
                            "switchSysConfig": {"portSettings": port_settings},
                        },
                    }
                }
            },
            "assets": {
                "asset-ap-1": {
                    "mac": "02:00:00:00:01:01",
                    "healthy": "Healthy",
                    "eths": eths,
                }
            },
        }

    current: dict[str, object] = {"payload": _wireless_payload(False, False)}

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            side_effect=lambda *args, **kwargs: current["payload"],
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        def _ap_attributes() -> dict[str, object]:
            state = _binary_sensor_state_for_unique_suffix(
                hass, "_ap_asset-ap-1_system_status_binary_sensor"
            )
            assert state is not None
            return dict(state.attributes)

        def _switch_attributes() -> dict[str, object]:
            state = _binary_sensor_state_for_unique_suffix(
                hass, "_ap_asset-sw-1_system_status_binary_sensor"
            )
            assert state is not None
            return dict(state.attributes)

        assert set(_ap_attributes()[ATTR_AP_PORTS]) == {"eth0"}
        assert set(_switch_attributes()[ATTR_SWITCH_PORTS]) == {"1"}

        current["payload"] = _wireless_payload(True, True)
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

        assert set(_ap_attributes()[ATTR_AP_PORTS]) == {"eth0", "eth1"}
        assert set(_switch_attributes()[ATTR_SWITCH_PORTS]) == {"1", "2"}


async def test_switch_port_without_network_uuid_resolves_no_network(
    hass: HomeAssistant,
) -> None:
    """Test a switch port with an unknown LAN UUID publishes a null network."""
    entry = _setup_entry(hass)
    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "asset-sw-1": {
                        "model": "FWSW-B",
                        "sysConfig": {"name": "Core Switch"},
                        "switchSysConfig": {
                            "portSettings": {
                                "1": {
                                    "pvid": 10,
                                    "untagged": [10],
                                    "tagged": [],
                                    "app": {"lanUid": "missing-lan-uuid"},
                                }
                            }
                        },
                    }
                }
            }
        },
    }

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = _binary_sensor_state_for_unique_suffix(
        hass, "_ap_asset-sw-1_system_status_binary_sensor"
    )
    assert state is not None
    assert state.attributes[ATTR_SWITCH_PORTS] == {
        "1": {
            "link": None,
            "speed_mbps": None,
            "pvid": 10,
            "untagged": [10],
            "tagged": [],
            "network": None,
        }
    }


async def test_system_status_zero_fan_speed_is_data(
    hass: HomeAssistant,
) -> None:
    """Test a zero fan reading publishes 0 RPM, not absence."""
    entry = _setup_entry(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value={"policyRules": [], "fanSpeed": 0}),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = _binary_sensor_state_for_unique_suffix(hass, "_system_status_binary_sensor")
    assert state is not None
    assert state.attributes[ATTR_SYSTEM_FAN_SPEED_RPM] == 0


async def test_switch_long_network_label_truncates_with_marker(
    hass: HomeAssistant,
) -> None:
    """Test a 129-byte network label truncates to the bound and marks."""
    entry = _setup_entry(hass)
    payload = _switch_payload()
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
    meta["name"] = "y" * 129

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = _binary_sensor_state_for_unique_suffix(
        hass, "_ap_02:00:00:00:02:01_system_status_binary_sensor"
    )
    assert state is not None
    network = state.attributes[ATTR_SWITCH_PORTS]["1"]["network"]
    assert isinstance(network, str)
    assert len(network.encode("utf-8")) <= 128
    assert len("y" * 129) > 128
    assert state.attributes[ATTR_DETAILS_TRUNCATED] is True


async def test_ap_long_interface_identifier_skips_with_marker(
    hass: HomeAssistant,
) -> None:
    """Test a 129-byte AP interface identifier is skipped, not shortened."""
    entry = _setup_entry(hass)
    payload = _ap_live_payload()
    assets = payload["assets"]
    assert isinstance(assets, dict)
    live = assets["20:6D:31:71:1D:D0"]
    assert isinstance(live, dict)
    eths = live["eths"]
    assert isinstance(eths, dict)
    eths["e" * 129] = {"connected": True, "linkState": "up", "linkSpeed": 2500}

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = _binary_sensor_state_for_unique_suffix(
        hass, "_ap_20:6D:31:71:1D:D0_system_status_binary_sensor"
    )
    assert state is not None
    assert "e" * 129 not in state.attributes[ATTR_AP_PORTS]
    assert set(state.attributes[ATTR_AP_PORTS]) == {"eth0", "eth1"}
    assert state.attributes[ATTR_DETAILS_TRUNCATED] is True


async def test_ap_pre_existing_attributes_survive_oversized_payload(
    hass: HomeAssistant,
) -> None:
    """Test shedding keeps original AP attributes when additions overflow.

    Roughly 11.9 kB of pre-existing telemetry fits once the new additions
    suppress as one group; original rows publish intact with the marker set.
    """
    entry = _setup_entry(hass)
    payload = _ap_live_payload()
    assets = payload["assets"]
    assert isinstance(assets, dict)
    live = assets["20:6D:31:71:1D:D0"]
    assert isinstance(live, dict)
    live["upstreamRSSIs"] = [-55] * 935
    live["upstreamRxRates"] = [100] * 935
    live["upstreamTxRates"] = [100] * 935
    live.pop("eths", None)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    state = _binary_sensor_state_for_unique_suffix(
        hass, "_ap_20:6D:31:71:1D:D0_system_status_binary_sensor"
    )
    assert state is not None
    assert state.attributes[ATTR_DETAILS_TRUNCATED] is True
    assert state.attributes[ATTR_AP_UPSTREAM_RSSI] == [-55] * 935
    assert state.attributes[ATTR_AP_UPSTREAM_RX_RATE] == [100] * 935
    assert state.attributes[ATTR_AP_UPSTREAM_TX_RATE] == [100] * 935
    for addition in (
        ATTR_AP_UPLINK_MAC,
        ATTR_AP_ACTIVE_CONNECTIONS,
        ATTR_AP_LOAD_1M,
        ATTR_AP_PORTS,
    ):
        assert addition not in state.attributes
    assert measure_bytes(dict(state.attributes)) <= ATTRIBUTE_BUDGET_BYTES


async def test_switch_status_merges_configured_and_live_ports(
    hass: HomeAssistant,
) -> None:
    """Test Switch Status unions config and live keys with numeric order."""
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

    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "asset-sw-9": {
                        "model": "FWSW-B",
                        "sysConfig": {"name": "Merge Switch"},
                        "switchSysConfig": {
                            "portSettings": {
                                "1": {
                                    "pvid": 10,
                                    "untagged": [10],
                                    "tagged": [20],
                                    "app": {"lanUid": "lan-uuid-9"},
                                },
                                "2": {"pvid": 1, "untagged": [], "tagged": []},
                            }
                        },
                    }
                }
            },
            "interface": {
                "vlan": {
                    "bond0.10": {
                        "meta": {
                            "name": "Office LAN",
                            "uuid": "lan-uuid-9",
                            "type": "lan",
                        },
                        "intf": "bond0",
                    }
                }
            },
        },
        "switchInfo": {
            "info": {
                "asset-sw-9": {
                    "mac": "02:00:00:00:09:01",
                    "healthy": "Healthy",
                    "version": "1.12.0",
                    "systemStatus": {
                        "firmwareVersion": "1.12.0",
                        "budgetUtil": 60,
                    },
                    "ports": [
                        {"port": "1", "linkUp": True, "linkSpeed": 2500},
                        {"port": "2", "linkUp": False, "linkSpeed": 1000},
                        {"port": "sfp+", "linkUp": True, "linkSpeed": 10000},
                    ],
                }
            },
            "errors": [],
        },
    }
    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    status_state = _binary_sensor_state_for_unique_suffix(
        hass, "_ap_asset-sw-9_system_status_binary_sensor"
    )

    assert status_state is not None
    ports = status_state.attributes[ATTR_SWITCH_PORTS]
    # Merged record: live link/speed plus configured VLAN fields.
    assert ports["1"] == {
        "link": "up",
        "speed_mbps": 2500,
        "pvid": 10,
        "untagged": [10],
        "tagged": [20],
        "network": "Office LAN",
    }
    # Down live link forces the reported speed to null.
    assert ports["2"]["link"] == "down"
    assert ports["2"]["speed_mbps"] is None
    assert ports["2"]["pvid"] == 1
    # Live-only labels sort after digit keys and omit VLAN fields.
    assert ports["sfp+"] == {"link": "up", "speed_mbps": 10000}
    assert list(ports) == ["1", "2", "sfp+"]


async def test_overlong_category_and_engine_keys_skip_cleanly(
    hass: HomeAssistant,
) -> None:
    """Overlong identity keys skip with a marker instead of colliding."""
    prefix = "c" * 128
    entry = _setup_entry(hass)
    payload = _security_payload()
    payload["recentBlockStatsAggr"] = [
        {
            "ts": 1774285600,
            "blockStats": [
                {"key": prefix, "destCnt": 8, "deviceCnt": 1},
                {"key": prefix + "x", "destCnt": 3, "deviceCnt": 1},
            ],
        }
    ]
    payload["safeSearchConfig"] = {"y" * 129: True, "google": False}

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_inventory(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    alarm_state = _binary_sensor_state_for_unique_suffix(
        hass, "_alarm_active_binary_sensor"
    )
    destinations = alarm_state.attributes[ATTR_ALARM_BLOCKED_DESTINATIONS_TODAY]
    assert destinations["count"] == 11
    assert destinations["by_category"] == {prefix: {"destinations": 8, "host_count": 1}}
    assert alarm_state.attributes[ATTR_DETAILS_TRUNCATED] is True

    system_state = _binary_sensor_state_for_unique_suffix(
        hass, "_system_status_binary_sensor"
    )
    assert system_state.attributes[ATTR_SYSTEM_SAFE_SEARCH] == {"google": False}
    assert system_state.attributes[ATTR_DETAILS_TRUNCATED] is True


async def test_out_of_range_epochs_read_as_absent(hass: HomeAssistant) -> None:
    """Epochs outside datetime range surface as nulls, never ValueError."""
    huge = 10**18
    entry = _setup_entry(hass)
    payload = _security_payload()
    payload["recentBlockStatsAggr"] = [
        {"ts": huge, "stats": [{"dest": "x.example", "destCnt": 5}]}
    ]
    payload["dailyInboundBlockStats"] = [
        {"ts": huge, "topCountry": [{"country": "US", "cnt": 3}]}
    ]
    payload["weakPasswordScanResult"]["lastCompletedScanTs"] = huge

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_inventory(_box_host(), active_alarms=1),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    alarm_state = _binary_sensor_state_for_unique_suffix(
        hass, "_alarm_active_binary_sensor"
    )
    assert alarm_state.attributes[ATTR_ALARM_BLOCKED_DESTINATIONS_TODAY] is None
    assert alarm_state.attributes[ATTR_ALARM_BLOCKED_INBOUND_TODAY] is None
    assert alarm_state.attributes[ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT] is None
    assert (
        alarm_state.attributes[ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT_TIMESTAMP] is None
    )


async def test_repeated_reads_share_derived_indexes(hass: HomeAssistant) -> None:
    """Entity refreshes reuse warm derived indexes instead of rebuilding them."""
    entry = _setup_entry(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_security_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_inventory(
                _inventory_host("AA:BB:CC:DD:EE:01", "new-laptop", first_found=4990.0),
                active_alarms=1,
            ),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    manager = entry.runtime_data.integration_manager
    system_state = _binary_sensor_state_for_unique_suffix(
        hass, "_system_status_binary_sensor"
    )
    alarm_state = _binary_sensor_state_for_unique_suffix(
        hass, "_alarm_active_binary_sensor"
    )
    with (
        patch.object(
            manager, "_collect_networks", wraps=manager._collect_networks
        ) as collect_spy,
        patch.object(
            manager,
            "_build_weak_password_summary",
            wraps=manager._build_weak_password_summary,
        ) as weak_spy,
    ):
        await async_update_entity(hass, system_state.entity_id)
        await async_update_entity(hass, alarm_state.entity_id)
    assert collect_spy.call_count == 0
    assert weak_spy.call_count == 0


async def test_invalid_only_block_windows_publish_unknown_counts(
    hass: HomeAssistant,
) -> None:
    """Windows without a valid counter publish null counts, not zero."""
    entry = _setup_entry(hass)
    payload = _security_payload()
    payload["recentBlockStatsAggr"] = [
        {
            "ts": 1774285600,
            "blockStats": [{"key": "ads", "deviceCnt": 3}],
        }
    ]
    payload["dailyInboundBlockStats"] = [
        {
            "ts": 1774285600,
            "countryCnt": 1,
            "records": [{"country": "US"}],
        }
    ]

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_inventory(_box_host(), active_alarms=1),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    alarm_state = _binary_sensor_state_for_unique_suffix(
        hass, "_alarm_active_binary_sensor"
    )
    destinations = alarm_state.attributes[ATTR_ALARM_BLOCKED_DESTINATIONS_TODAY]
    assert destinations["count"] is None
    assert destinations["by_category"] == {
        "ads": {"destinations": None, "host_count": 3}
    }
    inbound = alarm_state.attributes[ATTR_ALARM_BLOCKED_INBOUND_TODAY]
    assert inbound["count"] is None


def _ap_status_entity(hass: HomeAssistant, asset_id: str):
    """Return the AP/switch status entity object for one asset."""
    entity_comp = hass.data["entity_components"]["binary_sensor"]
    for entity in entity_comp.entities:
        if entity.unique_id.endswith(f"_ap_{asset_id}_system_status_binary_sensor"):
            return entity
    raise AssertionError(f"no status entity for asset {asset_id}")


async def test_ap_and_switch_device_info_has_no_connections(
    hass: HomeAssistant,
) -> None:
    """Status anchors identify by device ID only; MACs never bypass checks."""
    payload = _ap_live_payload()
    network_config = payload["networkConfig"]
    assert isinstance(network_config, dict)
    network_config["apc"] = {
        "assets": {
            "02:00:00:00:01:01": {
                "model": "fwap-D",
                "sysConfig": {"name": "Main Floor"},
            }
        }
    }
    entry = _setup_entry(hass)

    with (
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=payload),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    manager = entry.runtime_data.integration_manager
    entity = _ap_status_entity(hass, "02:00:00:00:01:01")
    info = dict(entity.device_info)
    assert info["identifiers"] == {
        manager.build_ap_device_identifier("02:00:00:00:01:01")
    }
    # The live MAC (02:00:00:00:01:01 asset, live 02:00:00:00:01:01) joins
    # through guarded reconciliation, never through device_info.
    assert "connections" not in info
