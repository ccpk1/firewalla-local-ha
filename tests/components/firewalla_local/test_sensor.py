"""Tests for the Firewalla Local sensor platform."""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.const import (
    PERCENTAGE,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    EntityCategory,
    UnitOfDataRate,
    UnitOfInformation,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_registry import RegistryEntryDisabler
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.firewalla_local.const import (
    ATTR_INTEGRATION,
    ATTR_INTERNET_QUALITY_PING_LATENCY,
    ATTR_INTERNET_QUALITY_PING_LATENCY_MAX,
    ATTR_INTERNET_QUALITY_PING_LATENCY_MEDIAN,
    ATTR_INTERNET_QUALITY_PING_LATENCY_MIN,
    ATTR_INTERNET_QUALITY_PING_PACKET_LOSS,
    ATTR_INTERNET_QUALITY_PING_TARGET,
    ATTR_INTERNET_QUALITY_SAMPLED_AT,
    ATTR_INTERNET_QUALITY_SAMPLED_AT_TIMESTAMP,
    ATTR_INTERNET_QUALITY_WAN_NAME,
    ATTR_INTERNET_QUALITY_WAN_UUID,
    ATTR_PURPOSE,
    ATTR_SPEED_TEST_DOWNLOAD_MBYTES,
    ATTR_SPEED_TEST_ISP,
    ATTR_SPEED_TEST_JITTER,
    ATTR_SPEED_TEST_LATENCY,
    ATTR_SPEED_TEST_MANUAL,
    ATTR_SPEED_TEST_PACKET_LOSS,
    ATTR_SPEED_TEST_PUBLIC_IP,
    ATTR_SPEED_TEST_SERVER_COUNTRY,
    ATTR_SPEED_TEST_SERVER_HOST,
    ATTR_SPEED_TEST_SERVER_ID,
    ATTR_SPEED_TEST_SERVER_LOCATION,
    ATTR_SPEED_TEST_SERVER_SPONSOR,
    ATTR_SPEED_TEST_SUCCESS,
    ATTR_SPEED_TEST_TESTED_AT,
    ATTR_SPEED_TEST_TESTED_AT_TIMESTAMP,
    ATTR_SPEED_TEST_UPLOAD,
    ATTR_SPEED_TEST_UPLOAD_MBYTES,
    ATTR_SPEED_TEST_VENDOR,
    ATTR_SPEED_TEST_WAN_NAME,
    ATTR_SPEED_TEST_WAN_UUID,
    ATTR_SYSTEM_BOOT_COMPLETE,
    ATTR_SYSTEM_BOX_IMAGE_CODENAME,
    ATTR_SYSTEM_BOX_IMAGE_VERSION,
    ATTR_SYSTEM_CLOUD_CONNECTED,
    ATTR_SYSTEM_CPU_USAGE_1M,
    ATTR_SYSTEM_CURRENT_WAN_USAGE,
    ATTR_SYSTEM_DDNS,
    ATTR_SYSTEM_DISK_USAGE_PERCENT_BY_MOUNT,
    ATTR_SYSTEM_FIRMWARE_RELEASE_TYPE,
    ATTR_SYSTEM_HOSTS_OFFLINE,
    ATTR_SYSTEM_HOSTS_ONLINE,
    ATTR_SYSTEM_HOSTS_TOTAL,
    ATTR_SYSTEM_MEMORY_FREE_MB,
    ATTR_SYSTEM_MEMORY_USAGE_PERCENT,
    ATTR_SYSTEM_RUNTIME_DATA_UPDATED_AT,
    ATTR_SYSTEM_SOFTWARE_VERSION,
    ATTR_SYSTEM_UPTIME,
    ATTR_SYSTEM_UPTIME_SECONDS,
    ATTR_SYSTEM_WAN_IP,
    ATTR_SYSTEM_WAN_IPS,
    ATTR_WATCHED_USER_APP_USAGE_BY_APP,
    ATTR_WATCHED_USER_ASSOCIATED_HOST_COUNT,
    ATTR_WATCHED_USER_ASSOCIATED_HOST_GROUP,
    ATTR_WATCHED_USER_ASSOCIATED_HOSTS,
    ATTR_WATCHED_USER_LAST_ACTIVE,
    ATTR_WATCHED_USER_LAST_ACTIVE_TIMESTAMP,
    ATTR_WATCHED_USER_UNIQUE_USAGE_TODAY,
    CONF_AID,
    CONF_EID,
    CONF_ENABLE_SSID_ENTITIES,
    CONF_GID,
    CONF_HOST,
    CONF_LICENSE,
    CONF_SYMMETRIC_KEY,
    CONF_WATCHED_USERS,
    DOMAIN,
    TRANS_KEY_PURPOSE_INTERNET_QUALITY,
    TRANS_KEY_PURPOSE_SPEED_TEST,
    TRANS_KEY_PURPOSE_SYSTEM_BOOT_STATUS,
    TRANS_KEY_PURPOSE_WATCHED_USER_USAGE,
)
from custom_components.firewalla_local.models import (
    FirewallaApplianceIdentityInput,
    FirewallaApplianceRuntimeInput,
    FirewallaDiskUsageInput,
    FirewallaHostRuntime,
    FirewallaRuntimeSnapshot,
    FirewallaSpeedTestRecord,
    FirewallaUserAppUsage,
    FirewallaUserRuntime,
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


def _state_for_unique_suffix(hass: HomeAssistant, domain: str, unique_suffix: str):
    """Return the entity state matching one unique-ID suffix."""
    entity_entry = next(
        entry
        for entry in er.async_get(hass).entities.values()
        if entry.domain == domain and entry.unique_id.endswith(unique_suffix)
    )
    state = hass.states.get(entity_entry.entity_id)
    assert state is not None
    return state


def _runtime_payload() -> dict[str, object]:
    """Return a minimal raw init payload for coordinator setup tests."""
    return {
        "policyRules": [],
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {
                            "name": "WAN-ONE",
                            "type": "wan",
                            "uuid": "wan-1",
                        }
                    },
                    "eth1": {
                        "meta": {
                            "name": "WAN-TWO",
                            "type": "wan",
                            "uuid": "wan-2",
                        }
                    },
                }
            }
        },
        "networkProfiles": {
            "wan-1": {"intf": "eth0", "ipv4": "23.245.207.179"},
            "wan-2": {"intf": "eth1", "ipv4": "23.245.207.180"},
        },
        "monthlyDataUsageOnWans": {
            "wan-1": {
                "download": [[1_743_480_000, 1024]],
                "upload": [[1_743_480_000, 512]],
                "totalDownload": 3072,
                "totalUpload": 1280,
                "monthlyBeginTs": 1_743_292_800,
                "monthlyEndTs": 1_745_971_199,
            },
            "wan-2": {
                "download": [[1_743_480_000, 900]],
                "upload": [[1_743_480_000, 450]],
                "totalDownload": 900,
                "totalUpload": 450,
                "monthlyBeginTs": 1_743_292_800,
                "monthlyEndTs": 1_745_971_199,
            },
        },
        "networkMonitorData": {
            "overall_wan_state:overall_wan_state": {
                "labels": {
                    "wanStatus": {
                        "eth0": {
                            "wan_intf_name": "WAN-ONE",
                            "wan_intf_uuid": "wan-1",
                        },
                        "eth1": {
                            "wan_intf_name": "WAN-TWO",
                            "wan_intf_uuid": "wan-2",
                        },
                    }
                }
            }
        },
    }


def _snapshot_with_monitoring(*, with_speed_test: bool) -> FirewallaRuntimeSnapshot:
    """Return a runtime snapshot with system-monitoring data."""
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
            booting_complete=bool(with_speed_test),
            dist_codename="bionic",
            cloud_connected=bool(with_speed_test),
            ddns="box.example.firewalla.org" if with_speed_test else None,
            firmware_release_type="alpha" if with_speed_test else None,
            public_ip="23.245.207.179" if with_speed_test else None,
            public_ips={"eth0": "23.245.207.179"} if with_speed_test else None,
            cpu_usage_1m=42.1 if with_speed_test else 22.5,
            memory_usage_ratio=0.7638814708714687 if with_speed_test else 0.25,
            total_memory_mb=3861.65625 if with_speed_test else 1000.0,
            uptime_seconds=22690936 if with_speed_test else None,
            disk_usages=(
                FirewallaDiskUsageInput(
                    mount="/",
                    capacity_ratio=0.29,
                    used_bytes=None,
                    size_bytes=None,
                ),
                FirewallaDiskUsageInput(
                    mount="/boot",
                    capacity_ratio=0.18,
                    used_bytes=None,
                    size_bytes=None,
                ),
                FirewallaDiskUsageInput(
                    mount="/boot/efi",
                    capacity_ratio=0.01,
                    used_bytes=None,
                    size_bytes=None,
                ),
                FirewallaDiskUsageInput(
                    mount="/var/lib/docker",
                    capacity_ratio=0.03,
                    used_bytes=None,
                    size_bytes=None,
                ),
                FirewallaDiskUsageInput(
                    mount="/log",
                    capacity_ratio=0.8,
                    used_bytes=None,
                    size_bytes=None,
                ),
                FirewallaDiskUsageInput(
                    mount="/data",
                    capacity_ratio=0.06,
                    used_bytes=None,
                    size_bytes=None,
                ),
            ),
        ),
        policy_rules=(),
        exception_rule_count=0,
        hosts=(
            FirewallaHostRuntime(
                mac="AA:BB:CC:DD:EE:01",
                host_name="Online device 1",
                ip_address="192.168.200.11",
                group_name=None,
                network_name=None,
                connection_type=None,
                last_active=None,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
            ),
            FirewallaHostRuntime(
                mac="AA:BB:CC:DD:EE:02",
                host_name="Online device 2",
                ip_address="192.168.200.12",
                group_name=None,
                network_name=None,
                connection_type=None,
                last_active=None,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
            ),
            FirewallaHostRuntime(
                mac="AA:BB:CC:DD:EE:03",
                host_name="Offline device",
                ip_address="192.168.200.13",
                group_name=None,
                network_name=None,
                connection_type=None,
                last_active=None,
                download_bytes=None,
                upload_bytes=None,
                stale=True,
            ),
        ),
        speed_tests=(
            (
                FirewallaSpeedTestRecord(
                    tested_at_timestamp=1774293094.481,
                    download_mbps=507.17651748657227,
                    upload_mbps=49.001976013183594,
                    latency_ms=29.107863,
                    jitter_ms=1.703425,
                    packet_loss_percent=-1,
                    download_megabytes=276.21396827697754,
                    upload_megabytes=60.733930587768555,
                    isp="Atlantic Broadband",
                    public_ip="23.245.207.179",
                    server_country="United States",
                    server_host="speedtest-cmh.dish-wireless.com:8080",
                    server_id="53971",
                    server_location="Columbus, OH",
                    server_sponsor="Boost Mobile",
                    manual=True,
                    success=True,
                    vendor="ookla",
                    wan_uuid="wan-1",
                ),
                FirewallaSpeedTestRecord(
                    tested_at_timestamp=1774293000.0,
                    download_mbps=301.5,
                    upload_mbps=35.25,
                    latency_ms=18.75,
                    jitter_ms=0.95,
                    packet_loss_percent=0,
                    download_megabytes=180.0,
                    upload_megabytes=40.0,
                    isp="Atlantic Broadband",
                    public_ip="23.245.207.180",
                    server_country="United States",
                    server_host="speedtest-alt.example.com:8080",
                    server_id="53972",
                    server_location="Cleveland, OH",
                    server_sponsor="Alt Carrier",
                    manual=False,
                    success=True,
                    vendor="ookla",
                    wan_uuid="wan-2",
                ),
            )
            if with_speed_test
            else ()
        ),
    )


async def test_sensor_setup_exposes_system_status_and_wan_speed_test_entities(
    hass: HomeAssistant,
) -> None:
    """Test the sensor platform exposes WAN-scoped speed-test entities."""
    refresh_timestamp = datetime(2026, 4, 2, 12, 0, tzinfo=UTC)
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
            "custom_components.firewalla_local.coordinator.dt_util.utcnow",
            return_value=refresh_timestamp,
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_monitoring(with_speed_test=True),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    registry = er.async_get(hass)
    system_state = _state_for_unique_suffix(
        hass, "binary_sensor", "_system_status_binary_sensor"
    )
    download_state = _state_for_unique_suffix(
        hass, "sensor", "_speed_test_download_wan-1_sensor"
    )
    upload_state = _state_for_unique_suffix(
        hass, "sensor", "_speed_test_upload_wan-1_sensor"
    )
    latency_state = _state_for_unique_suffix(
        hass, "sensor", "_speed_test_latency_wan-1_sensor"
    )
    secondary_download_state = _state_for_unique_suffix(
        hass, "sensor", "_speed_test_download_wan-2_sensor"
    )

    assert system_state is not None
    assert system_state.name == "Firewalla System Status"
    assert system_state.state == STATE_ON
    attribute_keys = list(system_state.attributes)
    assert system_state.attributes[ATTR_PURPOSE] == TRANS_KEY_PURPOSE_SYSTEM_BOOT_STATUS
    assert system_state.attributes[ATTR_INTEGRATION] == DOMAIN
    assert system_state.attributes[ATTR_SYSTEM_BOOT_COMPLETE] is True
    assert attribute_keys.index(
        ATTR_SYSTEM_BOX_IMAGE_VERSION
    ) + 1 == attribute_keys.index(ATTR_SYSTEM_SOFTWARE_VERSION)
    assert system_state.attributes[ATTR_SYSTEM_BOX_IMAGE_CODENAME] == "bionic"
    assert (
        system_state.attributes[ATTR_SYSTEM_BOX_IMAGE_VERSION]
        == "Ubuntu 18.04 LTS (Bionic Beaver)"
    )
    assert system_state.attributes[ATTR_SYSTEM_WAN_IP] == "23.245.207.179"
    assert system_state.attributes[ATTR_SYSTEM_WAN_IPS] == {
        "eth0": "23.245.207.179",
        "eth1": "23.245.207.180",
    }
    assert system_state.attributes[ATTR_SYSTEM_CURRENT_WAN_USAGE] == {
        "WAN-ONE": {"download_bytes": 3072, "upload_bytes": 1280},
        "WAN-TWO": {"download_bytes": 900, "upload_bytes": 450},
    }
    assert system_state.attributes[ATTR_SYSTEM_CPU_USAGE_1M] == 42.1
    assert system_state.attributes[ATTR_SYSTEM_MEMORY_USAGE_PERCENT] == 76.4
    assert system_state.attributes[ATTR_SYSTEM_MEMORY_FREE_MB] == 911.8
    assert (
        system_state.attributes[ATTR_SYSTEM_RUNTIME_DATA_UPDATED_AT]
        == refresh_timestamp.isoformat()
    )
    assert system_state.attributes[ATTR_SYSTEM_UPTIME] == "262d 15h 02m"
    assert system_state.attributes[ATTR_SYSTEM_UPTIME_SECONDS] == 22690936
    assert system_state.attributes[ATTR_SYSTEM_DISK_USAGE_PERCENT_BY_MOUNT] == {
        "/": 29,
        "/boot": 18,
        "/boot/efi": 1,
        "/var/lib/docker": 3,
        "/log": 80,
        "/data": 6,
    }
    assert system_state.attributes[ATTR_SYSTEM_CLOUD_CONNECTED] is True
    assert system_state.attributes[ATTR_SYSTEM_HOSTS_TOTAL] == 3
    assert system_state.attributes[ATTR_SYSTEM_HOSTS_ONLINE] == 2
    assert system_state.attributes[ATTR_SYSTEM_HOSTS_OFFLINE] == 1
    assert system_state.attributes[ATTR_SYSTEM_DDNS] == "box.example.firewalla.org"
    assert system_state.attributes[ATTR_SYSTEM_FIRMWARE_RELEASE_TYPE] == "alpha"
    assert system_state.attributes[ATTR_SYSTEM_SOFTWARE_VERSION] == "1.0.0"

    system_entry = next(
        entry
        for entry in registry.entities.values()
        if entry.unique_id.endswith("_system_status_binary_sensor")
    )
    assert system_entry is not None
    assert system_entry.unique_id.endswith("_system_status_binary_sensor")

    assert download_state is not None
    assert download_state.name == "Firewalla WAN-ONE Speed test download"
    assert float(download_state.state) == pytest.approx(507.17651748657227)
    assert download_state.attributes[ATTR_PURPOSE] == TRANS_KEY_PURPOSE_SPEED_TEST
    assert download_state.attributes[ATTR_INTEGRATION] == DOMAIN
    assert download_state.attributes[ATTR_SPEED_TEST_ISP] == "Atlantic Broadband"
    assert download_state.attributes[ATTR_SPEED_TEST_PUBLIC_IP] == "23.245.207.179"
    assert download_state.attributes[ATTR_SPEED_TEST_UPLOAD] == 49.001976013183594
    assert download_state.attributes[ATTR_SPEED_TEST_LATENCY] == 29.107863
    assert download_state.attributes[ATTR_SPEED_TEST_JITTER] == 1.703425
    assert download_state.attributes[ATTR_SPEED_TEST_PACKET_LOSS] == -1
    assert (
        download_state.attributes[ATTR_SPEED_TEST_DOWNLOAD_MBYTES] == 276.21396827697754
    )
    assert (
        download_state.attributes[ATTR_SPEED_TEST_UPLOAD_MBYTES] == 60.733930587768555
    )
    assert download_state.attributes[ATTR_SPEED_TEST_SERVER_COUNTRY] == "United States"
    assert (
        download_state.attributes[ATTR_SPEED_TEST_SERVER_HOST]
        == "speedtest-cmh.dish-wireless.com:8080"
    )
    assert download_state.attributes[ATTR_SPEED_TEST_SERVER_ID] == "53971"
    assert download_state.attributes[ATTR_SPEED_TEST_SERVER_LOCATION] == "Columbus, OH"
    assert download_state.attributes[ATTR_SPEED_TEST_SERVER_SPONSOR] == "Boost Mobile"
    assert download_state.attributes[ATTR_SPEED_TEST_MANUAL] is True
    assert download_state.attributes[ATTR_SPEED_TEST_SUCCESS] is True
    assert download_state.attributes[ATTR_SPEED_TEST_VENDOR] == "ookla"
    assert download_state.attributes[ATTR_SPEED_TEST_WAN_NAME] == "WAN-ONE"
    assert download_state.attributes[ATTR_SPEED_TEST_WAN_UUID] == "wan-1"
    assert (
        download_state.attributes[ATTR_SPEED_TEST_TESTED_AT]
        == datetime.fromtimestamp(1774293094.481, UTC).isoformat()
    )
    assert (
        download_state.attributes[ATTR_SPEED_TEST_TESTED_AT_TIMESTAMP] == 1774293094.481
    )

    assert upload_state.name == "Firewalla WAN-ONE Speed test upload"
    assert float(upload_state.state) == pytest.approx(49.001976013183594)
    assert upload_state.attributes[ATTR_SPEED_TEST_WAN_NAME] == "WAN-ONE"

    assert latency_state.name == "Firewalla WAN-ONE Speed test latency"
    assert float(latency_state.state) == pytest.approx(29.107863)
    assert latency_state.attributes[ATTR_SPEED_TEST_WAN_UUID] == "wan-1"

    assert secondary_download_state.name == "Firewalla WAN-TWO Speed test download"
    assert float(secondary_download_state.state) == pytest.approx(301.5)
    assert secondary_download_state.attributes[ATTR_SPEED_TEST_WAN_NAME] == "WAN-TWO"
    assert secondary_download_state.attributes[ATTR_SPEED_TEST_WAN_UUID] == "wan-2"

    speed_test_entries = [
        entry
        for entry in registry.entities.values()
        if entry.domain == "sensor" and "_speed_test_" in entry.unique_id
    ]
    assert len(speed_test_entries) == 6
    assert all(
        "latest_speed_test_download" not in entry.unique_id
        for entry in speed_test_entries
    )


async def test_sensor_setup_exposes_wan_internet_quality_entities(
    hass: HomeAssistant,
) -> None:
    """Test the sensor platform exposes WAN-scoped internet-quality entities."""
    refresh_timestamp = datetime(2026, 4, 2, 12, 0, tzinfo=UTC)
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
            "custom_components.firewalla_local.coordinator.dt_util.utcnow",
            return_value=refresh_timestamp,
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_monitoring(with_speed_test=True),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_internet_quality_payload",
            new=AsyncMock(
                return_value={
                    "metric:monitor:raw:ping:1.1.1.1:wan-1": {
                        "1774293094": {
                            "stat": {
                                "lossrate": 0.0017,
                                "max": 73.7,
                                "mean": 22.2,
                                "median": 21,
                                "min": 19.2,
                            }
                        }
                    },
                    "metric:monitor:raw:ping:1.1.1.1:wan-2": {
                        "1774293000": {
                            "stat": {
                                "lossrate": 0,
                                "max": 45,
                                "mean": 18.75,
                                "median": 18,
                                "min": 15,
                            }
                        }
                    },
                }
            ),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

    registry = er.async_get(hass)
    latency_state = _state_for_unique_suffix(
        hass, "sensor", "_internet_quality_ping_latency_wan-1_sensor"
    )
    loss_state = _state_for_unique_suffix(
        hass, "sensor", "_internet_quality_ping_packet_loss_wan-1_sensor"
    )
    secondary_latency_state = _state_for_unique_suffix(
        hass, "sensor", "_internet_quality_ping_latency_wan-2_sensor"
    )

    assert latency_state.name == "Firewalla WAN-ONE Ping latency"
    assert float(latency_state.state) == pytest.approx(22.2)
    assert latency_state.attributes[ATTR_PURPOSE] == TRANS_KEY_PURPOSE_INTERNET_QUALITY
    assert latency_state.attributes[ATTR_INTERNET_QUALITY_PING_TARGET] == "1.1.1.1"
    assert latency_state.attributes[ATTR_INTERNET_QUALITY_PING_LATENCY] == 22.2
    assert latency_state.attributes[ATTR_INTERNET_QUALITY_PING_LATENCY_MAX] == 73.7
    assert latency_state.attributes[ATTR_INTERNET_QUALITY_PING_LATENCY_MEDIAN] == 21
    assert latency_state.attributes[ATTR_INTERNET_QUALITY_PING_LATENCY_MIN] == 19.2
    assert latency_state.attributes[ATTR_INTERNET_QUALITY_PING_PACKET_LOSS] == 0.17
    assert latency_state.attributes[ATTR_INTERNET_QUALITY_WAN_NAME] == "WAN-ONE"
    assert latency_state.attributes[ATTR_INTERNET_QUALITY_WAN_UUID] == "wan-1"
    assert latency_state.attributes[ATTR_INTERNET_QUALITY_SAMPLED_AT] == (
        datetime.fromtimestamp(1774293094, UTC).isoformat()
    )
    assert (
        latency_state.attributes[ATTR_INTERNET_QUALITY_SAMPLED_AT_TIMESTAMP]
        == 1774293094
    )

    assert loss_state.name == "Firewalla WAN-ONE Ping packet loss"
    assert float(loss_state.state) == pytest.approx(0.17)
    assert loss_state.attributes[ATTR_INTERNET_QUALITY_WAN_UUID] == "wan-1"

    assert secondary_latency_state.name == "Firewalla WAN-TWO Ping latency"
    assert float(secondary_latency_state.state) == pytest.approx(18.75)
    assert (
        secondary_latency_state.attributes[ATTR_INTERNET_QUALITY_WAN_NAME] == "WAN-TWO"
    )

    quality_entries = [
        entry
        for entry in registry.entities.values()
        if entry.domain == "sensor" and "_internet_quality_" in entry.unique_id
    ]
    assert len(quality_entries) == 4


async def test_sensor_setup_handles_missing_wan_speed_test_history(
    hass: HomeAssistant,
) -> None:
    """Test WAN-scoped speed-test sensors stay present with no data history."""
    refresh_timestamp = datetime(2026, 4, 2, 12, 5, tzinfo=UTC)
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
            "custom_components.firewalla_local.coordinator.dt_util.utcnow",
            return_value=refresh_timestamp,
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.async_get_runtime_init_payload",
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_monitoring(with_speed_test=False),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    system_state = _state_for_unique_suffix(
        hass, "binary_sensor", "_system_status_binary_sensor"
    )
    download_state = _state_for_unique_suffix(
        hass, "sensor", "_speed_test_download_wan-1_sensor"
    )
    upload_state = _state_for_unique_suffix(
        hass, "sensor", "_speed_test_upload_wan-1_sensor"
    )
    latency_state = _state_for_unique_suffix(
        hass, "sensor", "_speed_test_latency_wan-1_sensor"
    )

    assert system_state is not None
    assert system_state.state == STATE_ON
    assert system_state.attributes[ATTR_PURPOSE] == TRANS_KEY_PURPOSE_SYSTEM_BOOT_STATUS
    assert system_state.attributes[ATTR_INTEGRATION] == DOMAIN
    assert system_state.attributes[ATTR_SYSTEM_BOOT_COMPLETE] is False
    assert system_state.attributes[ATTR_SYSTEM_BOX_IMAGE_CODENAME] == "bionic"
    assert (
        system_state.attributes[ATTR_SYSTEM_BOX_IMAGE_VERSION]
        == "Ubuntu 18.04 LTS (Bionic Beaver)"
    )
    assert system_state.attributes[ATTR_SYSTEM_WAN_IP] == "23.245.207.179"
    assert system_state.attributes[ATTR_SYSTEM_WAN_IPS] == {
        "eth0": "23.245.207.179",
        "eth1": "23.245.207.180",
    }
    assert system_state.attributes[ATTR_SYSTEM_CURRENT_WAN_USAGE] == {
        "WAN-ONE": {"download_bytes": 3072, "upload_bytes": 1280},
        "WAN-TWO": {"download_bytes": 900, "upload_bytes": 450},
    }
    assert system_state.attributes[ATTR_SYSTEM_CPU_USAGE_1M] == 22.5
    assert system_state.attributes[ATTR_SYSTEM_MEMORY_USAGE_PERCENT] == 25.0
    assert system_state.attributes[ATTR_SYSTEM_MEMORY_FREE_MB] == 750.0
    assert (
        system_state.attributes[ATTR_SYSTEM_RUNTIME_DATA_UPDATED_AT]
        == refresh_timestamp.isoformat()
    )
    assert system_state.attributes[ATTR_SYSTEM_UPTIME] is None
    assert system_state.attributes[ATTR_SYSTEM_UPTIME_SECONDS] is None
    assert system_state.attributes[ATTR_SYSTEM_DISK_USAGE_PERCENT_BY_MOUNT] == {
        "/": 29,
        "/boot": 18,
        "/boot/efi": 1,
        "/var/lib/docker": 3,
        "/log": 80,
        "/data": 6,
    }
    assert system_state.attributes[ATTR_SYSTEM_CLOUD_CONNECTED] is False
    assert system_state.attributes[ATTR_SYSTEM_HOSTS_TOTAL] == 3
    assert system_state.attributes[ATTR_SYSTEM_HOSTS_ONLINE] == 2
    assert system_state.attributes[ATTR_SYSTEM_HOSTS_OFFLINE] == 1
    assert system_state.attributes[ATTR_SYSTEM_DDNS] is None
    assert system_state.attributes[ATTR_SYSTEM_FIRMWARE_RELEASE_TYPE] is None
    assert system_state.attributes[ATTR_SYSTEM_SOFTWARE_VERSION] == "1.0.0"

    assert download_state.state == "unknown"
    assert download_state.name == "Firewalla WAN-ONE Speed test download"
    assert download_state.attributes[ATTR_PURPOSE] == TRANS_KEY_PURPOSE_SPEED_TEST
    assert download_state.attributes[ATTR_INTEGRATION] == DOMAIN
    assert download_state.attributes[ATTR_SPEED_TEST_WAN_NAME] == "WAN-ONE"
    assert download_state.attributes[ATTR_SPEED_TEST_WAN_UUID] == "wan-1"
    assert upload_state.state == "unknown"
    assert latency_state.state == "unknown"


async def test_sensor_setup_exposes_watched_user_usage_sensor(
    hass: HomeAssistant,
) -> None:
    """Test a selected watched user becomes a today-usage sensor."""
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
        options={CONF_WATCHED_USERS: ["21"]},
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
                mac="AA:BB:CC:DD:EE:01",
                host_name="Kaden Phone",
                ip_address="192.168.200.25",
                group_name="KADEN's Devices",
                network_name=None,
                connection_type=None,
                last_active=1774287984.272,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
                user_ids=("21",),
            ),
            FirewallaHostRuntime(
                mac="AA:BB:CC:DD:EE:02",
                host_name="Kaden Chromebook",
                ip_address="192.168.200.26",
                group_name="KADEN's Devices",
                network_name=None,
                connection_type=None,
                last_active=1774287000.1,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
                user_ids=("21",),
            ),
        ),
        users=(
            FirewallaUserRuntime(
                user_id="21",
                name="KADEN",
                affiliated_group_id="10",
                affiliated_group_name="KADEN's Devices",
                total_minutes_today=410,
                unique_minutes_today=381,
                app_usage_today=(
                    FirewallaUserAppUsage(
                        app_id="youtube",
                        category="av",
                        total_minutes=47,
                        unique_minutes=44,
                    ),
                    FirewallaUserAppUsage(
                        app_id="roblox",
                        category="games",
                        total_minutes=23,
                        unique_minutes=20,
                    ),
                ),
            ),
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

    registry = er.async_get(hass)
    watched_user_entry = next(
        entity_entry
        for entity_entry in er.async_entries_for_config_entry(registry, entry.entry_id)
        if entity_entry.unique_id.endswith("_21_sensor")
    )
    watched_user_state = hass.states.get(watched_user_entry.entity_id)
    assert watched_user_state is not None
    assert watched_user_state.name is not None
    assert "KADEN" in watched_user_state.name
    assert watched_user_state.state == "410"
    assert (
        watched_user_state.attributes[ATTR_PURPOSE]
        == TRANS_KEY_PURPOSE_WATCHED_USER_USAGE
    )
    assert watched_user_state.attributes[ATTR_INTEGRATION] == DOMAIN
    assert (
        watched_user_state.attributes[ATTR_WATCHED_USER_ASSOCIATED_HOST_GROUP]
        == "KADEN"
    )
    assert watched_user_state.attributes[ATTR_WATCHED_USER_ASSOCIATED_HOSTS] == [
        "Kaden Chromebook",
        "Kaden Phone",
    ]
    assert watched_user_state.attributes[ATTR_WATCHED_USER_ASSOCIATED_HOST_COUNT] == 2
    assert watched_user_state.attributes[ATTR_WATCHED_USER_UNIQUE_USAGE_TODAY] == 381
    assert watched_user_state.attributes[ATTR_WATCHED_USER_APP_USAGE_BY_APP] == {
        "youtube": 47,
        "roblox": 23,
    }
    assert (
        watched_user_state.attributes[ATTR_WATCHED_USER_LAST_ACTIVE]
        == datetime.fromtimestamp(1774287984.272, UTC).isoformat()
    )
    assert (
        watched_user_state.attributes[ATTR_WATCHED_USER_LAST_ACTIVE_TIMESTAMP]
        == 1774287984.272
    )


async def test_watched_user_sensor_name_updates_after_user_rename(
    hass: HomeAssistant,
) -> None:
    """Test watched-user friendly names track app-side renames after refresh."""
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
        options={CONF_WATCHED_USERS: ["21"]},
    )
    entry.add_to_hass(hass)

    initial_snapshot = FirewallaRuntimeSnapshot(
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
        users=(
            FirewallaUserRuntime(
                user_id="21",
                name="KADEN",
                affiliated_group_id="10",
                affiliated_group_name="KADEN's Devices",
                total_minutes_today=410,
                unique_minutes_today=381,
            ),
        ),
    )
    renamed_snapshot = FirewallaRuntimeSnapshot(
        appliance_identity=initial_snapshot.appliance_identity,
        appliance_runtime=initial_snapshot.appliance_runtime,
        policy_rules=(),
        exception_rule_count=0,
        hosts=(_box_host(),),
        users=(
            FirewallaUserRuntime(
                user_id="21",
                name="KADEN JR",
                affiliated_group_id="10",
                affiliated_group_name="KADEN's Devices",
                total_minutes_today=410,
                unique_minutes_today=381,
            ),
        ),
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

        registry = er.async_get(hass)
        watched_user_entry = next(
            entity_entry
            for entity_entry in er.async_entries_for_config_entry(
                registry, entry.entry_id
            )
            if entity_entry.unique_id.endswith("_21_sensor")
        )

        initial_state = hass.states.get(watched_user_entry.entity_id)
        assert initial_state is not None
        assert initial_state.name is not None
        assert "KADEN" in initial_state.name

        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()

    renamed_state = hass.states.get(watched_user_entry.entity_id)
    assert renamed_state is not None
    assert renamed_state.name is not None
    assert "KADEN JR" in renamed_state.name


async def test_sensor_setup_derives_watched_user_totals_and_group_associations(
    hass: HomeAssistant,
) -> None:
    """Test watched-user sensors derive missing totals and group-linked hosts."""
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
        options={CONF_WATCHED_USERS: ["23"]},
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
                mac="AA:BB:CC:DD:EE:23",
                host_name="Payton iPad",
                ip_address="192.168.200.27",
                group_name="PAYTON's Devices",
                network_name=None,
                connection_type=None,
                last_active=1774288123.5,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
                group_ids=("11",),
            ),
        ),
        users=(
            FirewallaUserRuntime(
                user_id="23",
                name="PAYTON",
                affiliated_group_id="11",
                affiliated_group_name="PAYTON's Devices",
                total_minutes_today=None,
                unique_minutes_today=None,
                app_usage_today=(
                    FirewallaUserAppUsage(
                        app_id="instagram",
                        category="social",
                        total_minutes=42,
                        unique_minutes=40,
                    ),
                    FirewallaUserAppUsage(
                        app_id="facebook",
                        category="social",
                        total_minutes=2,
                        unique_minutes=2,
                    ),
                    FirewallaUserAppUsage(
                        app_id="youtube",
                        category="av",
                        total_minutes=0,
                        unique_minutes=0,
                    ),
                ),
            ),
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

    registry = er.async_get(hass)
    watched_user_entry = next(
        entity_entry
        for entity_entry in er.async_entries_for_config_entry(registry, entry.entry_id)
        if entity_entry.unique_id.endswith("_23_sensor")
    )
    watched_user_state = hass.states.get(watched_user_entry.entity_id)

    assert watched_user_state is not None
    assert watched_user_state.state == "44"
    assert (
        watched_user_state.attributes[ATTR_WATCHED_USER_ASSOCIATED_HOST_GROUP]
        == "PAYTON"
    )
    assert watched_user_state.attributes[ATTR_WATCHED_USER_ASSOCIATED_HOSTS] == [
        "Payton iPad"
    ]
    assert watched_user_state.attributes[ATTR_WATCHED_USER_ASSOCIATED_HOST_COUNT] == 1
    assert watched_user_state.attributes[ATTR_WATCHED_USER_UNIQUE_USAGE_TODAY] == 42
    assert watched_user_state.attributes[ATTR_WATCHED_USER_APP_USAGE_BY_APP] == {
        "instagram": 42,
        "facebook": 2,
    }
    assert (
        watched_user_state.attributes[ATTR_WATCHED_USER_LAST_ACTIVE]
        == datetime.fromtimestamp(1774288123.5, UTC).isoformat()
    )


async def test_system_status_device_counts_use_recent_activity_not_stale_only(
    hass: HomeAssistant,
) -> None:
    """Test device summary uses host recency when stale is not informative."""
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
                mac="AA:BB:CC:DD:EE:01",
                host_name="Recent 1",
                ip_address="192.168.200.11",
                group_name=None,
                network_name=None,
                connection_type=None,
                last_active=10_000.0,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
            ),
            FirewallaHostRuntime(
                mac="AA:BB:CC:DD:EE:02",
                host_name="Recent 2",
                ip_address="192.168.200.12",
                group_name=None,
                network_name=None,
                connection_type=None,
                last_active=9_760.0,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
            ),
            FirewallaHostRuntime(
                mac="AA:BB:CC:DD:EE:03",
                host_name="Older 1",
                ip_address="192.168.200.13",
                group_name=None,
                network_name=None,
                connection_type=None,
                last_active=9_000.0,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
            ),
            FirewallaHostRuntime(
                mac="AA:BB:CC:DD:EE:04",
                host_name="Older 2",
                ip_address="192.168.200.14",
                group_name=None,
                network_name=None,
                connection_type=None,
                last_active=8_000.0,
                download_bytes=None,
                upload_bytes=None,
                stale=False,
            ),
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

    system_state = _state_for_unique_suffix(
        hass, "binary_sensor", "_system_status_binary_sensor"
    )

    assert system_state is not None
    assert system_state.attributes[ATTR_SYSTEM_HOSTS_TOTAL] == 4
    assert system_state.attributes[ATTR_SYSTEM_HOSTS_ONLINE] == 2
    assert system_state.attributes[ATTR_SYSTEM_HOSTS_OFFLINE] == 2


def _snapshot_with_hosts(*hosts: FirewallaHostRuntime) -> FirewallaRuntimeSnapshot:
    """Return a minimal runtime snapshot carrying the given hosts."""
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


async def test_ap_sensors_three_band_and_two_band_and_reconcile(
    hass: HomeAssistant,
) -> None:
    """Test per-AP sensors across 3-band and 2-band APs and D12 reconcile."""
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
                        "sysConfig": {"name": "Lab AP"},
                    },
                    "02:00:00:00:02:01": {
                        "model": "fwap-C",
                        "sysConfig": {"name": "Office AP"},
                    },
                }
            }
        },
        "assets": {
            "02:00:00:00:01:01": {
                "cpu": 30.04,
                "freeMem": 0.4248,
                "ts": 1700003642,
                "sysUptime": 3600,
                "latencyToController": 1.214,
                "activeUplink": "eth1.32",
                "eths": {
                    "eth1": {"connected": True, "linkSpeed": 2500},
                },
                "channelUtilization": {"2g": 67, "5g": 77, "6g": 100},
                "wifis": {
                    "wifi0": {"band": "2g", "temp": 42},
                    "wifi1": {"band": "5g", "temp": 46},
                    "wifi2": {"band": "6g", "temp": 49},
                },
            },
            "02:00:00:00:02:01": {
                "cpu": 18,
                "freeMem": 0.5,
                "ts": 1700003600,
                "sysUptime": 1800,
                "latencyToController": 4.5,
                "eths": {"eth0": {"connected": False}},
                "channelUtilization": {"2g": 25, "5g": 40},
                "wifis": {
                    "wifi0": {"band": "2g", "temp": 39},
                    "wifi1": {"band": "5g", "temp": 43},
                },
            },
        },
        "hosts": [
            {
                "mac": "02:00:00:00:AA:01",
                "staInfo": {"assetUID": "02:00:00:00:01:01", "band": "6g"},
            },
            {
                "mac": "02:00:00:00:AA:02",
                "staInfo": {"assetUID": "02:00:00:00:01:01", "band": "5g"},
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

    registry = er.async_get(hass)

    # 3-band AP (Lab AP) enabled sensors
    clients = _state_for_unique_suffix(
        hass, "sensor", "_ap_02:00:00:00:01:01_clients_sensor"
    )
    assert clients.name == "Lab AP Clients"
    assert clients.state == "2"

    temp_2g = _state_for_unique_suffix(
        hass, "sensor", "_ap_02:00:00:00:01:01_radio_temperature_2g_sensor"
    )
    assert temp_2g.name == "Lab AP Radio temperature 2.4 GHz"
    assert temp_2g.state == "42"
    assert temp_2g.attributes["device_class"] == "temperature"
    assert temp_2g.attributes["unit_of_measurement"] == UnitOfTemperature.CELSIUS

    cpu = _state_for_unique_suffix(
        hass, "sensor", "_ap_02:00:00:00:01:01_cpu_usage_sensor"
    )
    assert cpu.name == "Lab AP CPU usage"
    assert float(cpu.state) == pytest.approx(30.04)
    assert cpu.attributes["unit_of_measurement"] == PERCENTAGE

    free_mem = _state_for_unique_suffix(
        hass, "sensor", "_ap_02:00:00:00:01:01_free_memory_sensor"
    )
    assert free_mem.name == "Lab AP Free memory"
    assert float(free_mem.state) == pytest.approx(42.5)

    uptime = _state_for_unique_suffix(
        hass, "sensor", "_ap_02:00:00:00:01:01_uptime_sensor"
    )
    assert uptime.name == "Lab AP Uptime"
    assert uptime.state == datetime.fromtimestamp(1700000040, UTC).isoformat()
    assert uptime.attributes["device_class"] == "timestamp"

    latency = _state_for_unique_suffix(
        hass, "sensor", "_ap_02:00:00:00:01:01_latency_sensor"
    )
    assert latency.name == "Lab AP Latency to Firewalla"
    assert float(latency.state) == pytest.approx(1.214)
    assert latency.attributes["device_class"] == "duration"
    assert latency.attributes["unit_of_measurement"] == UnitOfTime.MILLISECONDS

    uplink = _state_for_unique_suffix(
        hass, "sensor", "_ap_02:00:00:00:01:01_uplink_speed_sensor"
    )
    assert uplink.name == "Lab AP Uplink speed"
    assert uplink.state == "2500"
    assert uplink.attributes["device_class"] == "data_rate"
    assert (
        uplink.attributes["unit_of_measurement"] == UnitOfDataRate.MEGABITS_PER_SECOND
    )

    # Categories & disabled-by-default check
    clients_entry = registry.async_get(clients.entity_id)
    temp_entry = registry.async_get(temp_2g.entity_id)
    cpu_entry = registry.async_get(cpu.entity_id)
    assert clients_entry is not None and clients_entry.entity_category is None
    assert (
        temp_entry is not None
        and temp_entry.entity_category == EntityCategory.DIAGNOSTIC
    )
    assert (
        cpu_entry is not None and cpu_entry.entity_category == EntityCategory.DIAGNOSTIC
    )

    band_clients_6g_entry = next(
        e
        for e in registry.entities.values()
        if e.unique_id.endswith("_ap_02:00:00:00:01:01_clients_6g_sensor")
    )
    assert band_clients_6g_entry.disabled_by == RegistryEntryDisabler.INTEGRATION
    assert band_clients_6g_entry.entity_category is None

    # Enable per-band clients sensor and reload to verify its value
    registry.async_update_entity(band_clients_6g_entry.entity_id, disabled_by=None)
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
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

    band_clients_6g_state = hass.states.get(band_clients_6g_entry.entity_id)
    assert band_clients_6g_state is not None
    assert band_clients_6g_state.state == "1"

    # 2-band AP (Office AP) has no 6 GHz entities at all
    assert not any(
        e.unique_id.startswith(f"{entry.entry_id}_ap_02:00:00:00:02:01_")
        and "_6g_" in e.unique_id
        for e in registry.entities.values()
    )
    office_clients = _state_for_unique_suffix(
        hass, "sensor", "_ap_02:00:00:00:02:01_clients_sensor"
    )
    assert office_clients.state == "0"

    # D12 reconcile: keep Lab AP, remove Office AP
    await entry.runtime_data.integration_manager.async_reconcile_ap_entities(
        ("02:00:00:00:01:01",)
    )
    assert registry.async_get(clients.entity_id) is not None
    assert registry.async_get(cpu.entity_id) is not None
    assert registry.async_get(band_clients_6g_entry.entity_id) is not None
    assert registry.async_get(office_clients.entity_id) is None


async def test_ap_sensors_missing_live_data_and_missing_values(
    hass: HomeAssistant,
) -> None:
    """Test D14 Clients availability and unavailable/unknown for missing live data."""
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

    # Case 1: AP present with no live assets, staInfo unmatched -> Clients available
    # (unknown), live sensors unavailable, no per-band sensors.
    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Lab AP"},
                    },
                    "02:00:00:00:01:02": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Partial AP"},
                    },
                }
            }
        },
        "assets": {
            "02:00:00:00:01:02": {
                "wifis": {"wifi0": {"band": "2g"}},
            }
        },
        "hosts": [
            {
                "mac": "02:00:00:00:AA:01",
                "staInfo": {"assetUID": "unmatched-uid", "band": "2g"},
            }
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

    lab_clients = _state_for_unique_suffix(
        hass, "sensor", "_ap_02:00:00:00:01:01_clients_sensor"
    )
    assert lab_clients.state == STATE_UNKNOWN
    lab_cpu = _state_for_unique_suffix(
        hass, "sensor", "_ap_02:00:00:00:01:01_cpu_usage_sensor"
    )
    assert lab_cpu.state == STATE_UNAVAILABLE

    partial_cpu = _state_for_unique_suffix(
        hass, "sensor", "_ap_02:00:00:00:01:02_cpu_usage_sensor"
    )
    assert partial_cpu.state == STATE_UNKNOWN
    partial_temp = _state_for_unique_suffix(
        hass, "sensor", "_ap_02:00:00:00:01:02_radio_temperature_2g_sensor"
    )
    assert partial_temp.state == STATE_UNKNOWN


async def test_ap_sensors_absent_when_no_aps(hass: HomeAssistant) -> None:
    """Test no AP sensors are created when apc.assets is empty."""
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
            new=AsyncMock(return_value=_runtime_payload()),
        ),
        patch(
            "custom_components.firewalla_local.api.client.FirewallaApiClient.build_runtime_snapshot",
            return_value=_snapshot_with_hosts(_box_host()),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert [
        e
        for e in er.async_get(hass).entities.values()
        if e.domain == "sensor" and "_ap_" in e.unique_id
    ] == []


async def test_ssid_sensors_disabled_by_default_summed_and_reconciled(
    hass: HomeAssistant,
) -> None:
    """Test per-SSID sensors are gated, disabled, summed, and reconciled."""
    payload: dict[str, object] = {
        "policyRules": [],
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "AP1"},
                    },
                    "02:00:00:00:02:01": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "AP2"},
                    },
                },
                "profile": {
                    "ssid-uuid-1": {"ssid": "TestNet", "band": "2.4g+5g+6g"},
                    "ssid-uuid-2": {"ssid": "TestGuest", "band": "2.4g"},
                },
            }
        },
        "assets": {
            "02:00:00:00:01:01": {
                "aps": {
                    "ath0": {
                        "ssid": "TestNet",
                        "band": "2g",
                        "txBytes": 1200,
                        "rxBytes": 800,
                    },
                    "ath2": {
                        "ssid": "TestNet",
                        "band": "6g",
                        "txBytes": 5000,
                        "rxBytes": 7000,
                    },
                }
            },
            "02:00:00:00:02:01": {
                "aps": {
                    "ath0": {
                        "ssid": "TestNet",
                        "band": "2g",
                        "txBytes": 300,
                        "rxBytes": 400,
                    },
                    "ath1": {
                        "ssid": "TestGuest",
                        "band": "2g",
                        "txBytes": 50,
                        "rxBytes": 90,
                    },
                }
            },
        },
        "hosts": [
            {
                "mac": "02:00:00:00:AA:01",
                "staInfo": {"assetUID": "02:00:00:00:01:01", "ssid": "TestNet"},
            },
            {
                "mac": "02:00:00:00:AA:02",
                "staInfo": {"assetUID": "02:00:00:00:02:01", "ssid": "TestNet"},
            },
        ],
    }

    # Gate off: no SSID sensors created.
    disabled_entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-disabled",
        title="Firewalla Disabled",
        data={
            CONF_LICENSE: "license-disabled",
            CONF_HOST: "192.168.200.2",
            CONF_GID: "gid-2",
            CONF_EID: "eid-2",
            CONF_AID: "aid-2",
            CONF_SYMMETRIC_KEY: "symmetric-key",
        },
        options={CONF_ENABLE_SSID_ENTITIES: False},
    )
    disabled_entry.add_to_hass(hass)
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
        assert await hass.config_entries.async_setup(disabled_entry.entry_id)
        await hass.async_block_till_done()

    registry = er.async_get(hass)
    assert not any(
        e.unique_id.startswith(f"{disabled_entry.entry_id}_ssid_")
        for e in registry.entities.values()
    )

    # Gate on: created on router device, disabled by default.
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

    system_entry = next(
        e
        for e in registry.entities.values()
        if e.unique_id == f"{entry.entry_id}_system_status_binary_sensor"
    )
    clients_entry = next(
        e
        for e in registry.entities.values()
        if e.unique_id == f"{entry.entry_id}_ssid_ssid-uuid-1_clients_sensor"
    )
    tx_2g_entry = next(
        e
        for e in registry.entities.values()
        if e.unique_id == f"{entry.entry_id}_ssid_ssid-uuid-1_2g_tx_bytes_sensor"
    )
    rx_2g_entry = next(
        e
        for e in registry.entities.values()
        if e.unique_id == f"{entry.entry_id}_ssid_ssid-uuid-1_2g_rx_bytes_sensor"
    )
    tx_6g_entry = next(
        e
        for e in registry.entities.values()
        if e.unique_id == f"{entry.entry_id}_ssid_ssid-uuid-1_6g_tx_bytes_sensor"
    )
    rx_6g_entry = next(
        e
        for e in registry.entities.values()
        if e.unique_id == f"{entry.entry_id}_ssid_ssid-uuid-1_6g_rx_bytes_sensor"
    )
    tx_5g_entry = next(
        e
        for e in registry.entities.values()
        if e.unique_id == f"{entry.entry_id}_ssid_ssid-uuid-1_5g_tx_bytes_sensor"
    )
    guest_clients_entry = next(
        e
        for e in registry.entities.values()
        if e.unique_id == f"{entry.entry_id}_ssid_ssid-uuid-2_clients_sensor"
    )
    guest_tx_2g_entry = next(
        e
        for e in registry.entities.values()
        if e.unique_id == f"{entry.entry_id}_ssid_ssid-uuid-2_2g_tx_bytes_sensor"
    )
    guest_tx_5g_entry = next(
        e
        for e in registry.entities.values()
        if e.unique_id == f"{entry.entry_id}_ssid_ssid-uuid-2_5g_tx_bytes_sensor"
    )

    for ssid_entry in (clients_entry, guest_clients_entry):
        assert ssid_entry.disabled_by == RegistryEntryDisabler.INTEGRATION
        assert ssid_entry.entity_category is None
        assert ssid_entry.device_id == system_entry.device_id

    # Per-band traffic sensors are enabled only on bands with a live interface.
    for enabled_entry in (
        tx_2g_entry,
        rx_2g_entry,
        tx_6g_entry,
        rx_6g_entry,
        guest_tx_2g_entry,
    ):
        assert enabled_entry.disabled_by is None
        assert enabled_entry.entity_category is None
        assert enabled_entry.device_id == system_entry.device_id
    for disabled_entry in (tx_5g_entry, guest_tx_5g_entry):
        assert disabled_entry.disabled_by == RegistryEntryDisabler.INTEGRATION

    # Enable the SSID client sensors and reload to verify values and metadata.
    for ssid_entry in (clients_entry, guest_clients_entry):
        registry.async_update_entity(ssid_entry.entity_id, disabled_by=None)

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
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()

    clients_state = hass.states.get(clients_entry.entity_id)
    assert clients_state is not None
    assert clients_state.name == "Firewalla TestNet clients"
    assert clients_state.state == "2"
    assert clients_state.attributes["state_class"] == "measurement"

    for band_entry, expected_name, expected_state in (
        (tx_2g_entry, "Firewalla TestNet transmitted 2.4 GHz", "1500"),
        (rx_2g_entry, "Firewalla TestNet received 2.4 GHz", "1200"),
        (tx_6g_entry, "Firewalla TestNet transmitted 6 GHz", "5000"),
        (rx_6g_entry, "Firewalla TestNet received 6 GHz", "7000"),
    ):
        state = hass.states.get(band_entry.entity_id)
        assert state is not None
        assert state.name == expected_name
        assert state.state == expected_state
        assert state.attributes["device_class"] == "data_size"
        assert state.attributes["unit_of_measurement"] == UnitOfInformation.BYTES
        assert state.attributes["state_class"] == "total_increasing"

    # D12 reconcile: keep ssid-uuid-1, remove ssid-uuid-2, and retire the old
    # aggregate SSID traffic sensor unique IDs.
    retired = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{entry.entry_id}_ssid_ssid-uuid-1_tx_bytes_sensor",
        config_entry=entry,
    )
    await entry.runtime_data.integration_manager.async_reconcile_ssid_entities(
        ("ssid-uuid-1",)
    )
    assert registry.async_get(retired.entity_id) is None
    assert registry.async_get(clients_entry.entity_id) is not None
    assert registry.async_get(tx_2g_entry.entity_id) is not None
    assert registry.async_get(rx_2g_entry.entity_id) is not None
    assert registry.async_get(tx_6g_entry.entity_id) is not None
    assert registry.async_get(rx_6g_entry.entity_id) is not None
    assert registry.async_get("binary_sensor.firewalla_ssid_testnet_status") is not None
    assert registry.async_get("switch.firewalla_ssid_testnet") is not None
    assert registry.async_get(guest_clients_entry.entity_id) is None
    assert registry.async_get(guest_tx_2g_entry.entity_id) is None
    assert registry.async_get("binary_sensor.firewalla_ssid_testguest_status") is None
    assert registry.async_get("switch.firewalla_ssid_testguest") is None

    # Reconciling empty tuple removes all SSID entities.
    await entry.runtime_data.integration_manager.async_reconcile_ssid_entities(())
    assert registry.async_get(clients_entry.entity_id) is None
    assert registry.async_get(tx_2g_entry.entity_id) is None
    assert registry.async_get(rx_2g_entry.entity_id) is None


async def test_ap_sensors_skip_switches_and_reconcile_stale_switch_entities(
    hass: HomeAssistant,
) -> None:
    """Test AP + switches only create AP sensors for APs and clean switch sensors."""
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

    # Pre-populate registry with stale 2.6.0 switch AP-only sensors and status.
    registry = er.async_get(hass)
    stale_switch_sensor = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{entry.entry_id}_ap_02:00:00:00:02:01_cpu_usage_sensor",
        config_entry=entry,
    )
    stale_switch_clients = registry.async_get_or_create(
        "sensor",
        DOMAIN,
        f"{entry.entry_id}_ap_02:00:00:00:02:01_clients_sensor",
        config_entry=entry,
    )
    kept_switch_status = registry.async_get_or_create(
        "binary_sensor",
        DOMAIN,
        f"{entry.entry_id}_ap_02:00:00:00:02:01_system_status_binary_sensor",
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
            "02:00:00:00:01:01": {
                "cpu": 12.5,
                "wifis": {"wifi0": {"band": "5g", "temp": 41}},
            },
            # Even if a switch has a live entry, D2 still excludes it.
            "02:00:00:00:03:01": {
                "cpu": 9.0,
                "wifis": {"wifi0": {"band": "5g", "temp": 35}},
            },
            "02:00:00:00:04:01": {
                "cpu": 21.0,
            },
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

    # Stale switch AP-only sensors were removed during setup reconcile; status stayed.
    assert registry.async_get(stale_switch_sensor.entity_id) is None
    assert registry.async_get(stale_switch_clients.entity_id) is None
    assert registry.async_get(kept_switch_status.entity_id) is not None

    # AP (fwap-F) and model-less-with-live got AP sensors.
    ap_sensor_uids = {
        e.unique_id
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
        if e.domain == "sensor" and "_ap_" in e.unique_id
    }
    assert f"{entry.entry_id}_ap_02:00:00:00:01:01_clients_sensor" in ap_sensor_uids
    assert f"{entry.entry_id}_ap_02:00:00:00:01:01_cpu_usage_sensor" in ap_sensor_uids
    assert f"{entry.entry_id}_ap_02:00:00:00:04:01_clients_sensor" in ap_sensor_uids
    assert f"{entry.entry_id}_ap_02:00:00:00:04:01_cpu_usage_sensor" in ap_sensor_uids

    # Switches (fwsw-B) and model-less-without-live got NO AP sensors.
    for non_ap_id in (
        "02:00:00:00:02:01",
        "02:00:00:00:03:01",
        "02:00:00:00:05:01",
    ):
        assert not any(
            uid.startswith(f"{entry.entry_id}_ap_{non_ap_id}_")
            for uid in ap_sensor_uids
        )
