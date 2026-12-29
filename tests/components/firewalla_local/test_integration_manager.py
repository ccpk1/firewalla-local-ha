"""Tests for the Firewalla Local integration manager."""

from __future__ import annotations

from dataclasses import replace
from types import MethodType, SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.firewalla_local.api.client import FirewallaApiClient
from custom_components.firewalla_local.api.exceptions import FirewallaConnectionError
from custom_components.firewalla_local.const import CONF_LICENSE, DOMAIN
from custom_components.firewalla_local.managers.host_manager import (
    FirewallaHostManager,
)
from custom_components.firewalla_local.managers.integration_manager import (
    FirewallaIntegrationManager,
)
from custom_components.firewalla_local.models import (
    FirewallaApplianceIdentityInput,
    FirewallaApplianceRuntimeInput,
    FirewallaDiskUsageInput,
    FirewallaHostRuntime,
    FirewallaInternetQualitySample,
    FirewallaNetworkKind,
    FirewallaRuntimeSnapshot,
    FirewallaSpeedTestRecord,
)


class _StubCoordinator(SimpleNamespace):
    """A coordinator stub whose update method republishes `data` like the real one.

    A plain `MagicMock` here would swallow the snapshot and leave `coordinator.data`
    at its old value, so a test asserting optimistic state would read the pre-write
    snapshot and fail — or worse, a test asserting the *call* would pass while the
    state it was supposed to publish went nowhere.
    """

    def async_set_updated_data(self, data: object) -> None:
        """Replace the held snapshot, as the coordinator does."""
        self.data = data


def _build_manager(
    snapshot: FirewallaRuntimeSnapshot,
    *,
    unique_id: str | None = None,
) -> FirewallaIntegrationManager:
    """Return an integration manager with minimal coordinator state."""
    coordinator = _StubCoordinator(data=snapshot, hass=None)
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=unique_id,
        data={CONF_LICENSE: "license-123"},
    )
    manager = FirewallaIntegrationManager(coordinator, entry, MagicMock())
    coordinator.last_init_payload = {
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
    return manager


def _talker_host(
    mac: str,
    *,
    host_name: str,
    network_uuid: str | None,
    download_bytes: int | None,
    upload_bytes: int | None,
) -> FirewallaHostRuntime:
    """Return one host with flowsummary totals and a network assignment."""
    return FirewallaHostRuntime(
        mac=mac,
        host_name=host_name,
        ip_address=None,
        group_name=None,
        network_name=None,
        connection_type=None,
        last_active=None,
        download_bytes=download_bytes,
        upload_bytes=upload_bytes,
        stale=False,
        network_uuid=network_uuid,
    )


def _talker_snapshot(*hosts: FirewallaHostRuntime) -> FirewallaRuntimeSnapshot:
    """Return a runtime snapshot carrying the requested host totals."""
    return FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.168.200.1",
            group_name=None,
            device_name=None,
            model=None,
            serial_number=None,
            software_version=None,
        ),
        appliance_runtime=FirewallaApplianceRuntimeInput(),
        policy_rules=(),
        exception_rule_count=0,
        hosts=hosts,
    )


def test_network_top_talkers_rank_by_combined_traffic_and_cap_at_five() -> None:
    """Talkers rank by download plus upload, cap at five, and skip empties."""
    vlan_uuid = "vlan-1"
    manager = _build_manager(
        _talker_snapshot(
            _talker_host(
                "AA:00:00:00:00:01",
                host_name="nas1",
                network_uuid=vlan_uuid,
                download_bytes=7_600_000_000,
                upload_bytes=563_000_000,
            ),
            _talker_host(
                "AA:00:00:00:00:02",
                host_name="gaming-pc",
                network_uuid=vlan_uuid,
                download_bytes=3_900_000_000,
                upload_bytes=1_500_000_000,
            ),
            _talker_host(
                "AA:00:00:00:00:03",
                host_name="clsrazer",
                network_uuid=vlan_uuid,
                download_bytes=1_017_664_978,
                upload_bytes=216_289_236,
            ),
            _talker_host(
                "AA:00:00:00:00:04",
                host_name="cvsrazer",
                network_uuid=vlan_uuid,
                download_bytes=822_337_690,
                upload_bytes=55_448_354,
            ),
            _talker_host(
                "AA:00:00:00:00:05",
                host_name="nas2",
                network_uuid=vlan_uuid,
                download_bytes=100,
                upload_bytes=0,
            ),
            _talker_host(
                "AA:00:00:00:00:06",
                host_name="printer",
                network_uuid=vlan_uuid,
                download_bytes=50,
                upload_bytes=0,
            ),
            _talker_host(
                "AA:00:00:00:00:07",
                host_name="idle-host",
                network_uuid=vlan_uuid,
                download_bytes=0,
                upload_bytes=0,
            ),
            _talker_host(
                "AA:00:00:00:00:08",
                host_name="unknown-network",
                network_uuid=None,
                download_bytes=9_000_000_000,
                upload_bytes=0,
            ),
        )
    )

    manager.handle_refresh(manager.coordinator.data)

    talkers = manager.get_network_top_talkers(vlan_uuid)

    assert [talker.device_name for talker in talkers] == [
        "nas1",
        "gaming-pc",
        "clsrazer",
        "cvsrazer",
        "nas2",
    ]
    assert talkers[0].download_bytes == 7_600_000_000
    assert talkers[0].upload_bytes == 563_000_000
    assert talkers[0].total_bytes == 8_163_000_000
    # gaming-pc has a larger combined total than gaming traffic alone suggests.
    assert talkers[1].total_bytes == 5_400_000_000
    # A zero-traffic host is never ranked, and a host with no network is skipped.
    assert "idle-host" not in {talker.device_name for talker in talkers}
    assert "unknown-network" not in {talker.device_name for talker in talkers}


def test_network_top_talkers_empty_for_network_without_hosts() -> None:
    """A network with no assigned hosts reports no talkers."""
    manager = _build_manager(_talker_snapshot())

    manager.handle_refresh(manager.coordinator.data)

    assert manager.get_network_top_talkers("wan-1") == ()


def test_handle_refresh_shapes_appliance_views() -> None:
    """Test the manager shapes appliance identity, status, and speed-test views."""
    snapshot = FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.168.200.1",
            group_name=None,
            device_name="Hallway Box",
            model="gold",
            serial_number="serial-123",
            software_version="1.0.0",
        ),
        appliance_runtime=FirewallaApplianceRuntimeInput(
            booting_complete=True,
            dist_codename="bionic",
            cloud_connected=False,
            ddns="box.example.firewalla.org",
            firmware_release_type="alpha",
            public_ip=None,
            public_ips={"wan": "23.245.207.179"},
            cpu_usage_1m=37.5,
            memory_usage_ratio=0.25,
            total_memory_mb=1000,
            disk_usages=(
                FirewallaDiskUsageInput(
                    mount="/",
                    capacity_ratio=0.29,
                    used_bytes=None,
                    size_bytes=None,
                ),
                FirewallaDiskUsageInput(
                    mount="/data",
                    capacity_ratio=None,
                    used_bytes=30,
                    size_bytes=500,
                ),
                FirewallaDiskUsageInput(
                    mount="/home",
                    capacity_ratio=0.9,
                    used_bytes=None,
                    size_bytes=None,
                ),
            ),
        ),
        policy_rules=(),
        exception_rule_count=0,
        speed_tests=(
            FirewallaSpeedTestRecord(
                tested_at_timestamp=1000,
                download_mbps=100,
                upload_mbps=20,
                latency_ms=10,
                jitter_ms=1,
                packet_loss_percent=0,
                download_megabytes=50,
                upload_megabytes=10,
                isp="ISP",
                public_ip="23.245.207.179",
                server_country="United States",
                server_host="server-a",
                server_id="1",
                server_location="Columbus, OH",
                server_sponsor="Boost Mobile",
                manual=False,
                success=True,
                vendor="ookla",
                wan_uuid="wan-1",
            ),
            FirewallaSpeedTestRecord(
                tested_at_timestamp=2000,
                download_mbps=200,
                upload_mbps=30,
                latency_ms=11,
                jitter_ms=2,
                packet_loss_percent=0,
                download_megabytes=60,
                upload_megabytes=11,
                isp="ISP",
                public_ip="23.245.207.180",
                server_country="United States",
                server_host="server-b",
                server_id="2",
                server_location="Chicago, IL",
                server_sponsor="Carrier",
                manual=True,
                success=False,
                vendor="ookla",
                wan_uuid="wan-2",
            ),
            FirewallaSpeedTestRecord(
                tested_at_timestamp=1500,
                download_mbps=150,
                upload_mbps=25,
                latency_ms=9,
                jitter_ms=1.5,
                packet_loss_percent=0,
                download_megabytes=55,
                upload_megabytes=10.5,
                isp="ISP",
                public_ip="23.245.207.181",
                server_country="United States",
                server_host="server-c",
                server_id="3",
                server_location="Cleveland, OH",
                server_sponsor="Carrier",
                manual=True,
                success=True,
                vendor="ookla",
                wan_uuid="wan-1",
            ),
        ),
    )

    manager = _build_manager(snapshot)

    manager.handle_refresh(snapshot)

    assert manager.system_info.name == "Hallway Box"
    assert manager.system_info.host == "192.168.200.1"
    assert manager.system_status is not None
    assert manager.system_status.wan_ip == "23.245.207.179"
    assert manager.system_status.box_image_codename == "bionic"
    assert manager.system_status.box_image_version == "Ubuntu 18.04 LTS (Bionic Beaver)"
    assert manager.system_status.cpu_usage_1m == 37.5
    assert manager.system_status.memory_usage_percent == 25.0
    assert manager.system_status.memory_free_mb == 750.0
    assert manager.system_status.disk_usage_percent_by_mount == {
        "/": 29,
        "/data": 6,
    }
    assert manager.latest_speed_test is not None
    assert manager.latest_speed_test.tested_at_timestamp == 1500
    assert manager.latest_speed_test.download_mbps == 150
    assert manager.latest_speed_test.success is True
    assert manager.latest_speed_test.wan_uuid == "wan-1"
    assert manager.latest_speed_test.wan_name == "WAN-ONE"
    assert manager.system_info.model == "Gold"


def test_handle_refresh_uses_raw_codename_when_release_map_is_missing() -> None:
    """Test the box image version falls back to the raw codename."""
    snapshot = FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.168.200.1",
            group_name=None,
            device_name="Hallway Box",
            model="gold",
            serial_number="serial-123",
            software_version="1.0.0",
        ),
        appliance_runtime=FirewallaApplianceRuntimeInput(
            dist_codename="plucky",
        ),
        policy_rules=(),
        exception_rule_count=0,
    )

    manager = _build_manager(snapshot)

    manager.handle_refresh(snapshot)

    assert manager.system_status is not None
    assert manager.system_status.box_image_codename == "plucky"
    assert manager.system_status.box_image_version == "plucky"


def test_build_device_info_uses_default_name_and_entry_unique_id() -> None:
    """Test device info uses the shaped appliance name and config entry identity."""
    snapshot = FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.168.200.1",
            group_name=None,
            device_name=None,
            model="purple",
            serial_number="serial-999",
            software_version="2.0.0",
        ),
        appliance_runtime=FirewallaApplianceRuntimeInput(),
        policy_rules=(),
        exception_rule_count=0,
    )

    manager = _build_manager(snapshot, unique_id="entry-123")

    device_info = manager.build_device_info()

    assert device_info["name"] == "Firewalla"
    assert device_info["model"] == "Purple"
    assert device_info["serial_number"] == "serial-999"
    assert device_info["sw_version"] == "2.0.0"
    assert device_info["identifiers"] == {(DOMAIN, "entry-123")}


def test_latest_speed_test_is_none_without_successful_records() -> None:
    """Test unsuccessful speed tests do not produce a latest-speed-test view."""
    snapshot = FirewallaRuntimeSnapshot(
        appliance_identity=FirewallaApplianceIdentityInput(
            host="192.168.200.1",
            group_name="Firewalla",
            device_name=None,
            model=None,
            serial_number=None,
            software_version=None,
        ),
        appliance_runtime=FirewallaApplianceRuntimeInput(),
        policy_rules=(),
        exception_rule_count=0,
        speed_tests=(
            FirewallaSpeedTestRecord(
                tested_at_timestamp=1000,
                download_mbps=None,
                upload_mbps=None,
                latency_ms=None,
                jitter_ms=None,
                packet_loss_percent=None,
                download_megabytes=None,
                upload_megabytes=None,
                isp=None,
                public_ip=None,
                server_country=None,
                server_host=None,
                server_id=None,
                server_location=None,
                server_sponsor=None,
                manual=False,
                success=False,
                vendor=None,
            ),
        ),
    )

    manager = _build_manager(snapshot)

    manager.handle_refresh(snapshot)

    assert manager.latest_speed_test is None


def test_get_speed_tests_reuses_shaped_speed_test_path() -> None:
    """Test speed-test result lists reuse the same shaping logic as the sensor view."""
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
        speed_tests=(
            FirewallaSpeedTestRecord(
                tested_at_timestamp=1000,
                download_mbps=100,
                upload_mbps=20,
                latency_ms=10,
                jitter_ms=1,
                packet_loss_percent=0,
                download_megabytes=50,
                upload_megabytes=10,
                isp="ISP",
                public_ip="23.245.207.179",
                server_country="United States",
                server_host="server-a",
                server_id="1",
                server_location="Columbus, OH",
                server_sponsor="Boost Mobile",
                manual=False,
                success=True,
                vendor="ookla",
                wan_uuid="wan-1",
            ),
            FirewallaSpeedTestRecord(
                tested_at_timestamp=2000,
                download_mbps=200,
                upload_mbps=30,
                latency_ms=11,
                jitter_ms=2,
                packet_loss_percent=1,
                download_megabytes=60,
                upload_megabytes=11,
                isp="ISP",
                public_ip="23.245.207.180",
                server_country="United States",
                server_host="server-b",
                server_id="2",
                server_location="Chicago, IL",
                server_sponsor="Carrier",
                manual=True,
                success=False,
                vendor="ookla",
                wan_uuid="wan-2",
            ),
        ),
    )
    manager = _build_manager(snapshot)

    results = manager.get_speed_tests(limit=2)
    wan_filtered_results = manager.get_speed_tests(wan_uuid="wan-1", limit=2)

    assert [result.tested_at_timestamp for result in results] == [2000, 1000]
    assert results[0].wan_name == "WAN-TWO"
    assert len(wan_filtered_results) == 1
    assert wan_filtered_results[0].wan_uuid == "wan-1"


def test_get_internet_quality_samples_filters_sorts_and_limits() -> None:
    """Test quality samples are filtered by WAN, sorted newest-first, and limited."""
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
    )
    manager = _build_manager(snapshot)
    manager._internet_quality_samples = (
        FirewallaInternetQualitySample(
            timestamp=1000,
            target="1.1.1.1",
            ping_latency_ms=22.2,
            ping_packet_loss_percent=0.0,
            wan_uuid="wan-1",
        ),
        FirewallaInternetQualitySample(
            timestamp=2000,
            target="1.1.1.1",
            ping_latency_ms=21.4,
            ping_packet_loss_percent=0.17,
            wan_uuid="wan-2",
        ),
        FirewallaInternetQualitySample(
            timestamp=3000,
            target="1.1.1.1",
            ping_latency_ms=20.0,
            ping_packet_loss_percent=0.0,
            wan_uuid="wan-1",
        ),
    )

    results = manager.get_internet_quality_samples(limit=2)
    wan_filtered_results = manager.get_internet_quality_samples(
        wan_uuid="wan-1", limit=2
    )

    assert [sample.timestamp for sample in results] == [3000, 2000]
    assert results[0].wan_name == "WAN-ONE"
    assert [sample.timestamp for sample in wan_filtered_results] == [3000, 1000]
    assert wan_filtered_results[0].wan_uuid == "wan-1"


@pytest.mark.asyncio
async def test_async_refresh_internet_quality_caches_samples() -> None:
    """Test the quality refresh fetches once and caches the extracted samples."""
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {
                            "name": "WAN-ONE",
                            "type": "wan",
                            "uuid": "wan-1",
                        }
                    }
                }
            }
        }
    }
    raw_payload = {
        "metric:monitor:raw:ping:1.1.1.1:wan-1": {
            "1788961500": {
                "stat": {
                    "lossrate": 0,
                    "max": 73.7,
                    "mean": 22.2,
                    "median": 21,
                    "min": 19.2,
                }
            }
        }
    }
    manager.client.async_get_internet_quality_payload = AsyncMock(
        return_value=raw_payload
    )
    manager.client._extract_internet_quality_samples = MethodType(
        FirewallaApiClient._extract_internet_quality_samples, manager.client
    )
    manager.client._coerce_float = MethodType(
        FirewallaApiClient._coerce_float, manager.client
    )

    await manager.async_refresh_internet_quality()

    samples = manager.get_internet_quality_samples()
    assert len(samples) == 1
    assert samples[0].wan_uuid == "wan-1"
    assert samples[0].ping_latency_ms == 22.2
    assert samples[0].ping_packet_loss_percent == 0.0


@pytest.mark.asyncio
async def test_async_refresh_internet_quality_keeps_cache_on_failure() -> None:
    """Test a failing quality fetch keeps the previous cached samples."""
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {
                            "name": "WAN-ONE",
                            "type": "wan",
                            "uuid": "wan-1",
                        }
                    }
                }
            }
        }
    }
    manager._internet_quality_samples = (
        FirewallaInternetQualitySample(
            timestamp=1000,
            target="1.1.1.1",
            ping_latency_ms=22.2,
            ping_packet_loss_percent=0.0,
            wan_uuid="wan-1",
        ),
    )
    manager.client.async_get_internet_quality_payload = AsyncMock(
        side_effect=FirewallaConnectionError("unavailable")
    )

    await manager.async_refresh_internet_quality()

    assert len(manager.get_internet_quality_samples()) == 1


def test_get_available_wans_ignores_speed_test_uuid_fallback() -> None:
    """Test WAN discovery does not fall back to speed-test-only UUIDs."""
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
        speed_tests=(
            FirewallaSpeedTestRecord(
                tested_at_timestamp=1000,
                download_mbps=100,
                upload_mbps=20,
                latency_ms=10,
                jitter_ms=1,
                packet_loss_percent=0,
                download_megabytes=50,
                upload_megabytes=10,
                isp="ISP",
                public_ip="23.245.207.179",
                server_country="United States",
                server_host="server-a",
                server_id="1",
                server_location="Columbus, OH",
                server_sponsor="Boost Mobile",
                manual=False,
                success=True,
                vendor="ookla",
                wan_uuid="wan-extra",
            ),
        ),
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {}

    available_wans = manager.get_available_wans()

    assert available_wans == ()


def test_wan_ip_follows_the_address_the_box_reports() -> None:
    """Test `wan_ip` is the address the box states, not one derived from sorting.

    The top-level ``network`` block is the box's own answer for the WAN it is
    routing through, and it is what the app shows. Recomputing it would let the
    integration disagree with the appliance.
    """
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {"name": "STANDBY", "type": "wan", "uuid": "wan-s"}
                    },
                    "eth1": {
                        "meta": {"name": "PRIMARY", "type": "wan", "uuid": "wan-p"}
                    },
                }
            },
            "routing": {
                "global": {
                    "default": {
                        "type": "primary_standby",
                        "viaIntf": "eth1",
                        "viaIntf2": "eth0",
                    }
                }
            },
        },
        "networkProfiles": {
            "wan-s": {"intf": "eth0", "ipv4": "192.168.12.237"},
            "wan-p": {"intf": "eth1", "ipv4": "23.245.207.179"},
        },
        # The box is failed over: it reports eth0, not the configured primary.
        "network": {
            "uuid": "wan-s",
            "name": "eth0",
            "desc": "STANDBY",
            "type": "wan",
            "ip_address": "192.168.12.237",
        },
    }

    wan_ip, wan_ips = manager._build_wan_ips()

    assert wan_ip == "192.168.12.237"
    assert wan_ips == {"eth0": "192.168.12.237", "eth1": "23.245.207.179"}


def test_wan_ip_falls_back_to_the_configured_primary_without_a_network_block() -> None:
    """Test the primary's address is used when the box states no active WAN."""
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {"name": "STANDBY", "type": "wan", "uuid": "wan-s"}
                    },
                    "eth1": {
                        "meta": {"name": "PRIMARY", "type": "wan", "uuid": "wan-p"}
                    },
                }
            },
            "routing": {
                "global": {
                    "default": {
                        "type": "primary_standby",
                        "viaIntf": "eth1",
                        "viaIntf2": "eth0",
                    }
                }
            },
        },
        "networkProfiles": {
            "wan-s": {"intf": "eth0", "ipv4": "192.168.12.237"},
            "wan-p": {"intf": "eth1", "ipv4": "23.245.207.179"},
        },
    }

    wan_ip, _wan_ips = manager._build_wan_ips()

    assert wan_ip == "23.245.207.179"


def test_wan_ip_follows_the_configured_primary_not_the_port_order() -> None:
    """Test the box's WAN preference decides which WAN IP is reported.

    ``networkConfig.routing.global.default`` is a deliberate setting, so a
    standby ``eth0`` must not outrank the primary ``eth1`` merely because its
    interface name sorts first.
    """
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {"name": "STANDBY", "type": "wan", "uuid": "wan-s"}
                    },
                    "eth1": {
                        "meta": {"name": "PRIMARY", "type": "wan", "uuid": "wan-p"}
                    },
                }
            },
            "routing": {
                "global": {
                    "default": {
                        "type": "primary_standby",
                        "viaIntf": "eth1",
                        "viaIntf2": "eth0",
                    }
                }
            },
        },
        "networkProfiles": {
            "wan-s": {"intf": "eth0", "ipv4": "192.168.12.237"},
            "wan-p": {"intf": "eth1", "ipv4": "23.245.207.179"},
        },
    }

    wan_ip, wan_ips = manager._build_wan_ips()

    assert wan_ip == "23.245.207.179"
    assert wan_ips == {"eth1": "23.245.207.179", "eth0": "192.168.12.237"}


def test_get_networks_discovers_all_kinds_from_interface_registry() -> None:
    """Test the unified collector classifies LAN, VLAN, VPN, and WAN networks."""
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkProfiles": {
            "95169e6a-a7c9-4d6a-8e83-6061b4812bf2": {"intf": "bond0.10"},
            "aff1d681-981f-4ae4-ba0c-d1620947097b": {"intf": "bond0"},
            "876e3889-0199-45f3-aeb1-a49c3f38e96e": {"intf": "awg0"},
        },
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {
                            "name": "WAN-ONE",
                            "type": "wan",
                            "uuid": "8d5a7f20-2923-49a3-8e2b-338f9428a632",
                        }
                    }
                },
                "bond": {
                    "bond0": {
                        "meta": {
                            "name": "LAN-MGMT",
                            "type": "lan",
                            "uuid": "aff1d681-981f-4ae4-ba0c-d1620947097b",
                        }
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
                    }
                },
                "amneziawg": {
                    "awg0": {
                        "meta": {
                            "name": "AmneziaWG",
                            "type": "lan",
                            "uuid": "876e3889-0199-45f3-aeb1-a49c3f38e96e",
                        }
                    }
                },
            }
        },
    }

    networks = manager.get_networks()
    by_uuid = {network.uuid: network for network in networks}

    assert (
        by_uuid["8d5a7f20-2923-49a3-8e2b-338f9428a632"].kind is FirewallaNetworkKind.WAN
    )
    assert by_uuid["8d5a7f20-2923-49a3-8e2b-338f9428a632"].name == "WAN-ONE"
    assert by_uuid["aff1d681-981f-4ae4-ba0c-d1620947097b"].kind is (
        FirewallaNetworkKind.LAN
    )
    assert by_uuid["aff1d681-981f-4ae4-ba0c-d1620947097b"].name == "LAN-MGMT"
    assert by_uuid["95169e6a-a7c9-4d6a-8e83-6061b4812bf2"].kind is (
        FirewallaNetworkKind.VLAN
    )
    assert by_uuid["95169e6a-a7c9-4d6a-8e83-6061b4812bf2"].name == "VLAN10 CORE"
    assert by_uuid["876e3889-0199-45f3-aeb1-a49c3f38e96e"].kind is (
        FirewallaNetworkKind.VPN
    )
    assert by_uuid["876e3889-0199-45f3-aeb1-a49c3f38e96e"].name == "AmneziaWG"


def test_get_networks_excludes_unnamed_physical_ports() -> None:
    """Test unnamed phy ports (eth1/2/3) are not surfaced as WAN networks."""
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {
                            "name": "WAN-ONE",
                            "type": "wan",
                            "uuid": "8d5a7f20-2923-49a3-8e2b-338f9428a632",
                        }
                    },
                    "eth1": {"meta": {"uuid": "d2a5b1c5-31ca-4d42-8906-09b24e68c5d2"}},
                    "eth2": {"meta": {"uuid": "27aa9b20-e679-4f78-8c76-791e02a7c2ca"}},
                    "eth3": {"meta": {"uuid": "47f86e7a-c673-4374-a8a4-0c7b445f5c8d"}},
                }
            }
        }
    }

    networks = manager.get_networks()

    assert {network.uuid for network in networks} == {
        "8d5a7f20-2923-49a3-8e2b-338f9428a632"
    }


def test_get_networks_addresses_are_bare_and_subnets_are_cidr() -> None:
    """Test ipv4_addresses stay bare, ipv4_subnets hold CIDRs, and dhcp gateway."""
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkProfiles": {
            "95169e6a-a7c9-4d6a-8e83-6061b4812bf2": {
                "intf": "bond0.10",
                "ipv4": "192.168.10.1",
                "ipv4Subnet": "192.168.10.0/24",
                "ipv4Subnets": ["192.168.10.0/24"],
            }
        },
        "networkConfig": {
            "interface": {
                "vlan": {
                    "bond0.10": {
                        "meta": {
                            "name": "VLAN10 CORE",
                            "type": "lan",
                            "uuid": "95169e6a-a7c9-4d6a-8e83-6061b4812bf2",
                        },
                        "ipv4": "192.168.10.1/24",
                    }
                }
            },
            "dhcp": {
                "bond0.10": {
                    "gateway": "192.168.10.1",
                    "subnetMask": "255.255.255.0",
                }
            },
        },
    }

    network = next(network for network in manager.get_networks())

    assert network.ipv4_addresses == ("192.168.10.1",)
    assert network.ipv4_subnets == ("192.168.10.0/24",)
    assert network.gateway == "192.168.10.1"


def test_get_networks_resolves_physical_ports() -> None:
    """Test ports resolve: WAN=own phy port, bond/VLAN=bond members, VPN=none."""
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {
                            "name": "WAN-ONE",
                            "type": "wan",
                            "uuid": "8d5a7f20-2923-49a3-8e2b-338f9428a632",
                        }
                    }
                },
                "bond": {
                    "bond0": {
                        "meta": {
                            "name": "LAN-MGMT",
                            "type": "lan",
                            "uuid": "aff1d681-981f-4ae4-ba0c-d1620947097b",
                        },
                        "intf": ["eth2", "eth3"],
                    }
                },
                "vlan": {
                    "bond0.10": {
                        "meta": {
                            "name": "VLAN10 CORE",
                            "type": "lan",
                            "uuid": "95169e6a-a7c9-4d6a-8e83-6061b4812bf2",
                        },
                        "intf": "bond0",
                    }
                },
                "amneziawg": {
                    "awg0": {
                        "meta": {
                            "name": "AmneziaWG",
                            "type": "lan",
                            "uuid": "876e3889-0199-45f3-aeb1-a49c3f38e96e",
                        }
                    }
                },
            }
        }
    }

    by_uuid = {network.uuid: network for network in manager.get_networks()}

    assert by_uuid["8d5a7f20-2923-49a3-8e2b-338f9428a632"].ports == ("eth0",)
    assert by_uuid["aff1d681-981f-4ae4-ba0c-d1620947097b"].ports == (
        "eth2",
        "eth3",
    )
    assert by_uuid["95169e6a-a7c9-4d6a-8e83-6061b4812bf2"].ports == (
        "eth2",
        "eth3",
    )
    assert by_uuid["876e3889-0199-45f3-aeb1-a49c3f38e96e"].ports == ()


def test_get_networks_discovers_bridge_and_wlan_categories() -> None:
    """Test bridge LANs and wireless WAN uplinks are classified correctly.

    Router-Mode boxes segment LANs as ``bridge`` interfaces (carrying direct
    ports and/or tagged VLAN members), and a ``wlan`` entry is a wireless WAN
    uplink only when ``meta.type == "wan"``.
    """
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {
                            "name": "2degrees",
                            "type": "wan",
                            "uuid": "8d5a7f20-2923-49a3-8e2b-338f9428a632",
                        }
                    },
                    "eth1": {"meta": {"uuid": "d2a5b1c5-31ca-4d42-8906-09b24e68c5d2"}},
                    "eth2": {"meta": {"uuid": "27aa9b20-e679-4f78-8c76-791e02a7c2ca"}},
                    "eth3": {"meta": {"uuid": "47f86e7a-c673-4374-a8a4-0c7b445f5c8d"}},
                },
                "wlan": {
                    "wlan0": {
                        "meta": {
                            "name": "Wireless",
                            "type": "wan",
                            "uuid": "deadbeef-1111-4222-8333-444455556666",
                        }
                    }
                },
                "bridge": {
                    "br1": {
                        "meta": {
                            "name": "Guest",
                            "type": "lan",
                            "uuid": "aff1d681-981f-4ae4-ba0c-d1620947097b",
                        },
                        "intf": ["eth3.101"],
                    }
                },
                "vlan": {
                    "eth3.101": {
                        "meta": {
                            "uuid": "95169e6a-a7c9-4d6a-8e83-6061b4812bf2",
                        },
                        "vid": 101,
                        "intf": "eth3",
                    }
                },
            }
        }
    }

    by_uuid = {network.uuid: network for network in manager.get_networks()}

    # The wlan uplink is a WAN, distinct from the phy WAN.
    assert by_uuid["deadbeef-1111-4222-8333-444455556666"].kind is (
        FirewallaNetworkKind.WAN
    )
    assert by_uuid["deadbeef-1111-4222-8333-444455556666"].name == "Wireless"
    assert by_uuid["deadbeef-1111-4222-8333-444455556666"].ports == ("wlan0",)
    # The bridge is a LAN and its tagged VLAN member is transport, so the VLAN
    # is not surfaced as a separate network. The bridge surfaces the member's
    # vid (100) as its own vlan_id.
    assert by_uuid["aff1d681-981f-4ae4-ba0c-d1620947097b"].kind is (
        FirewallaNetworkKind.LAN
    )
    assert by_uuid["aff1d681-981f-4ae4-ba0c-d1620947097b"].name == "Guest"
    assert by_uuid["aff1d681-981f-4ae4-ba0c-d1620947097b"].ports == ("eth3",)
    assert by_uuid["aff1d681-981f-4ae4-ba0c-d1620947097b"].vlan_id == 101
    assert "95169e6a-a7c9-4d6a-8e83-6061b4812bf2" not in by_uuid


def test_get_networks_untagged_bridge_keeps_vlan_none() -> None:
    """Test a bridge with only untagged physical ports keeps vlan_id None."""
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkConfig": {
            "interface": {
                "bridge": {
                    "br0": {
                        "meta": {
                            "name": "Mgmt",
                            "type": "lan",
                            "uuid": "aff1d681-981f-4ae4-ba0c-d1620947097b",
                        },
                        "intf": ["eth2", "eth3"],
                    }
                }
            }
        }
    }

    by_uuid = {network.uuid: network for network in manager.get_networks()}

    assert by_uuid["aff1d681-981f-4ae4-ba0c-d1620947097b"].vlan_id is None
    assert by_uuid["aff1d681-981f-4ae4-ba0c-d1620947097b"].ports == (
        "eth2",
        "eth3",
    )


def test_get_networks_keeps_standalone_vlan_not_referenced_by_bridge() -> None:
    """Test a standalone VLAN not referenced by any bridge stays a VLAN."""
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {
                            "name": "WAN-ONE",
                            "type": "wan",
                            "uuid": "8d5a7f20-2923-49a3-8e2b-338f9428a632",
                        }
                    }
                },
                "bridge": {
                    "br1": {
                        "meta": {
                            "name": "Guest",
                            "type": "lan",
                            "uuid": "aff1d681-981f-4ae4-ba0c-d1620947097b",
                        },
                        "intf": ["eth3.101"],
                    }
                },
                "vlan": {
                    "eth3.101": {
                        "meta": {
                            "uuid": "95169e6a-a7c9-4d6a-8e83-6061b4812bf2",
                        },
                        "vid": 101,
                        "intf": "eth3",
                    },
                    "eth1.9": {
                        "meta": {
                            "name": "DMZ",
                            "type": "lan",
                            "uuid": "deadbeef-2222-4222-8333-444455556666",
                        },
                        "vid": 9,
                        "intf": "eth1",
                    },
                },
            }
        }
    }

    by_uuid = {network.uuid: network for network in manager.get_networks()}

    # The bridge-referenced VLAN is transport and filtered.
    assert "95169e6a-a7c9-4d6a-8e83-6061b4812bf2" not in by_uuid
    # The standalone VLAN is surfaced.
    assert by_uuid["deadbeef-2222-4222-8333-444455556666"].kind is (
        FirewallaNetworkKind.VLAN
    )
    assert by_uuid["deadbeef-2222-4222-8333-444455556666"].name == "DMZ"
    assert by_uuid["deadbeef-2222-4222-8333-444455556666"].ports == ("eth1",)


def test_get_networks_wan_requires_meta_type_wan() -> None:
    """Test a wlan entry with a non-wan meta.type is not surfaced as WAN."""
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkConfig": {
            "interface": {
                "wlan": {
                    "wlan0": {
                        "meta": {
                            "name": "Wireless LAN AP",
                            "type": "lan",
                            "uuid": "deadbeef-3333-4222-8333-444455556666",
                        }
                    }
                }
            }
        }
    }

    networks = manager.get_networks()

    assert {network.uuid for network in networks} == set()


@pytest.mark.asyncio
async def test_async_refresh_network_usage_attaches_totals() -> None:
    """Test usage refresh fetches item=intf and merges totals into networks."""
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkConfig": {
            "interface": {
                "vlan": {
                    "bond0.10": {
                        "meta": {
                            "name": "VLAN10 CORE",
                            "type": "lan",
                            "uuid": "95169e6a-a7c9-4d6a-8e83-6061b4812bf2",
                        }
                    }
                },
                "amneziawg": {
                    "awg0": {
                        "meta": {
                            "name": "AmneziaWG",
                            "type": "lan",
                            "uuid": "876e3889-0199-45f3-aeb1-a49c3f38e96e",
                        }
                    }
                },
            }
        }
    }

    usage_payloads = {
        "95169e6a-a7c9-4d6a-8e83-6061b4812bf2": {
            "newLast24": {
                "totalDownload": 100,
                "totalUpload": 50,
            },
            "last30": {
                "totalDownload": 900,
                "totalUpload": 450,
            },
        },
        "876e3889-0199-45f3-aeb1-a49c3f38e96e": {
            "newLast24": {
                "totalDownload": 10,
                "totalUpload": 5,
            },
        },
    }

    async def _fake_fetch(**kwargs):
        payload = usage_payloads[kwargs["network_uuid"]]
        return dict(payload)

    manager.client.async_get_network_interface_payload = AsyncMock(
        side_effect=_fake_fetch
    )

    await manager.async_refresh_network_usage()

    by_uuid = {network.uuid: network for network in manager.get_networks()}
    vlan_usage = by_uuid["95169e6a-a7c9-4d6a-8e83-6061b4812bf2"].usage
    vpn_usage = by_uuid["876e3889-0199-45f3-aeb1-a49c3f38e96e"].usage

    assert vlan_usage is not None
    assert vlan_usage.last_24h is not None
    assert vlan_usage.last_24h.download_bytes == 100
    assert vlan_usage.last_24h.upload_bytes == 50
    assert vlan_usage.last_30d is not None
    assert vlan_usage.last_30d.download_bytes == 900
    assert vpn_usage is not None
    assert vpn_usage.last_24h is not None
    assert vpn_usage.last_24h.download_bytes == 10


@pytest.mark.asyncio
async def test_async_refresh_network_usage_survives_per_network_failure() -> None:
    """Test one failing network fetch does not drop the others' usage."""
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkConfig": {
            "interface": {
                "vlan": {
                    "bond0.10": {
                        "meta": {
                            "name": "VLAN10 CORE",
                            "type": "lan",
                            "uuid": "95169e6a-a7c9-4d6a-8e83-6061b4812bf2",
                        }
                    }
                }
            }
        }
    }

    async def _fake_fetch(**kwargs):
        raise RuntimeError("intf unavailable")

    manager.client.async_get_network_interface_payload = AsyncMock(
        side_effect=_fake_fetch
    )

    await manager.async_refresh_network_usage()

    network = next(iter(manager.get_networks()))
    assert network.usage is None


@pytest.mark.asyncio
async def test_async_refresh_network_usage_excludes_wan() -> None:
    """Test WAN networks get no windowed usage (no per-WAN windowed source)."""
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {
                            "name": "WAN-ONE",
                            "type": "wan",
                            "uuid": "8d5a7f20-2923-49a3-8e2b-338f9428a632",
                        }
                    }
                },
                "vlan": {
                    "bond0.10": {
                        "meta": {
                            "name": "VLAN10 CORE",
                            "type": "lan",
                            "uuid": "95169e6a-a7c9-4d6a-8e83-6061b4812bf2",
                        }
                    }
                },
            }
        },
        "newLast24": {"totalDownload": 1000, "totalUpload": 500},
    }

    async def _fake_fetch(**kwargs):  # only non-WAN networks are fetched
        return {"newLast24": {"totalDownload": 1000, "totalUpload": 500}}

    manager.client.async_get_network_interface_payload = AsyncMock(
        side_effect=_fake_fetch
    )

    await manager.async_refresh_network_usage()

    by_uuid = {network.uuid: network for network in manager.get_networks()}
    assert by_uuid["8d5a7f20-2923-49a3-8e2b-338f9428a632"].usage is None
    vlan_usage = by_uuid["95169e6a-a7c9-4d6a-8e83-6061b4812bf2"].usage
    assert vlan_usage is not None
    assert vlan_usage.last_24h is not None
    assert vlan_usage.last_24h.download_bytes == 1000


def test_get_available_networks_filters_lan_and_vlan_kinds() -> None:
    """Test LAN/VLAN subset wraps the unified collector without regressions."""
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkProfiles": {
            "95169e6a-a7c9-4d6a-8e83-6061b4812bf2": {"intf": "bond0.10"},
            "876e3889-0199-45f3-aeb1-a49c3f38e96e": {"intf": "awg0"},
        },
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {
                            "name": "WAN-ONE",
                            "type": "wan",
                            "uuid": "8d5a7f20-2923-49a3-8e2b-338f9428a632",
                        }
                    }
                },
                "vlan": {
                    "bond0.10": {
                        "meta": {
                            "name": "VLAN10 CORE",
                            "type": "lan",
                            "uuid": "95169e6a-a7c9-4d6a-8e83-6061b4812bf2",
                        }
                    }
                },
                "amneziawg": {
                    "awg0": {
                        "meta": {
                            "name": "AmneziaWG",
                            "type": "lan",
                            "uuid": "876e3889-0199-45f3-aeb1-a49c3f38e96e",
                        }
                    }
                },
            }
        },
    }

    networks = manager.get_available_networks()
    by_uuid = {network.uuid: network for network in networks}

    assert set(by_uuid) == {"95169e6a-a7c9-4d6a-8e83-6061b4812bf2"}
    assert by_uuid["95169e6a-a7c9-4d6a-8e83-6061b4812bf2"].name == "VLAN10 CORE"


def test_get_available_wans_filters_wan_kind_without_speed_test_fallback() -> None:
    """Test WAN subset wraps the unified collector without speed-test fallback."""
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
        speed_tests=(
            FirewallaSpeedTestRecord(
                tested_at_timestamp=1000,
                download_mbps=100,
                upload_mbps=20,
                latency_ms=10,
                jitter_ms=1,
                packet_loss_percent=0,
                download_megabytes=50,
                upload_megabytes=10,
                isp="ISP",
                public_ip="23.245.207.179",
                server_country="United States",
                server_host="server-a",
                server_id="1",
                server_location="Columbus, OH",
                server_sponsor="Boost Mobile",
                manual=False,
                success=True,
                vendor="ookla",
                wan_uuid="wan-extra",
            ),
        ),
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkConfig": {
            "interface": {
                "phy": {
                    "eth0": {
                        "meta": {
                            "name": "WAN-ONE",
                            "type": "wan",
                            "uuid": "8d5a7f20-2923-49a3-8e2b-338f9428a632",
                        }
                    }
                },
                "vlan": {
                    "bond0.10": {
                        "meta": {
                            "name": "VLAN10 CORE",
                            "type": "lan",
                            "uuid": "95169e6a-a7c9-4d6a-8e83-6061b4812bf2",
                        }
                    }
                },
            }
        }
    }

    available_wans = manager.get_available_wans()

    assert [wan.uuid for wan in available_wans] == [
        "8d5a7f20-2923-49a3-8e2b-338f9428a632"
    ]


def test_get_available_wans_includes_an_uplink_the_registry_omits() -> None:
    """Test an uplink the interface registry omits is still published as a WAN.

    This is the issue #61 shape as a live box produces it: the PPPoE uplink
    appears only in ``networkProfiles``, where ``type: "wan"`` is the box's own
    declaration, and the friendly name comes from the monitor-event labels.
    """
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        "networkProfiles": {
            "d564a8c7-a323-473a-9f9f-d7f0a5b1af7d": {
                "intf": "pppoe0",
                "type": "wan",
                "active": True,
                "ready": True,
                "ipv4": "86.10.20.30",
            },
            "f165924c-5854-4cd7-9041-ef7b8f1170f0": {
                "intf": "wlan0",
                "type": "wan",
                "active": False,
                "ready": True,
                "ipv4": "192.168.50.20",
            },
        },
        "networkConfig": {
            "interface": {
                "wlan": {
                    "wlan0": {
                        "meta": {
                            "name": "Wireless",
                            "type": "wan",
                            "uuid": "f165924c-5854-4cd7-9041-ef7b8f1170f0",
                        }
                    }
                }
            }
        },
        "latestAllStateEvents": {
            "ping:pppoe0-1.1.1.1": {
                "labels": {
                    "wan_intf_name": "EE",
                    "wan_intf_uuid": "d564a8c7-a323-473a-9f9f-d7f0a5b1af7d",
                }
            },
        },
    }

    assert [
        (wan.uuid, wan.name, wan.interface_name) for wan in manager.get_available_wans()
    ] == [
        (
            "d564a8c7-a323-473a-9f9f-d7f0a5b1af7d",
            "EE",
            "pppoe0",
        ),
        (
            "f165924c-5854-4cd7-9041-ef7b8f1170f0",
            "Wireless",
            "wlan0",
        ),
    ]
    # The PPPoE uplink is a WAN, so it must not be offered as a LAN segment.
    assert manager.get_available_networks() == ()


@pytest.mark.asyncio
async def test_async_delete_host_forwards_to_client_and_evicts_index() -> None:
    """Test host delete forwards the MAC and drops it from the host index."""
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
                mac="12:A9:78:EB:EA:02",
                host_name="Test Device",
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
    manager = _build_manager(snapshot)
    host_manager = FirewallaHostManager(
        manager.coordinator, manager.entry, manager.client
    )
    host_manager.handle_refresh(snapshot)
    manager.coordinator.host_manager = host_manager
    manager.client.async_delete_host = AsyncMock(return_value={"ok": True})

    response = await manager.async_delete_host("12:A9:78:EB:EA:02")

    assert response == {"deleted": "12:A9:78:EB:EA:02"}
    manager.client.async_delete_host.assert_awaited_once_with("12:A9:78:EB:EA:02")
    assert host_manager.get_host("12:A9:78:EB:EA:02") is None


def _host_snapshot(**overrides: object) -> FirewallaRuntimeSnapshot:
    """Return a one-host snapshot for the optimistic-update tests."""
    host = FirewallaHostRuntime(
        mac="12:A9:78:EB:EA:02",
        host_name="Test Device",
        ip_address="192.168.200.25",
        group_name=None,
        network_name=None,
        connection_type=None,
        last_active=None,
        download_bytes=None,
        upload_bytes=None,
        stale=False,
        dns_hostname="test-host",
        dns_domain="int.example",
        dns_fqdn="test-host.int.example",
        host_device_type="tablet",
        **overrides,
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
        hosts=(host,),
    )


def _manager_with_hosts(
    snapshot: FirewallaRuntimeSnapshot,
) -> tuple[FirewallaIntegrationManager, FirewallaHostManager, MagicMock]:
    """Return a manager whose host manager has been refreshed from `snapshot`."""
    manager = _build_manager(snapshot)
    host_manager = FirewallaHostManager(
        manager.coordinator, manager.entry, manager.client
    )
    host_manager.handle_refresh(snapshot)
    manager.coordinator.host_manager = host_manager
    republished = MagicMock(wraps=manager.coordinator.async_set_updated_data)
    manager.coordinator.async_set_updated_data = republished
    return manager, host_manager, republished


@pytest.mark.parametrize(
    ("method", "value", "field", "expected"),
    [
        pytest.param(
            "async_set_host_name", "Renamed", "host_name", "Renamed", id="name"
        ),
        pytest.param(
            "async_set_host_device_type",
            "phone",
            "host_device_type",
            "phone",
            id="device_type",
        ),
    ],
)
@pytest.mark.asyncio
async def test_host_mutation_updates_the_snapshot_optimistically(
    method: str, value: str, field: str, expected: str
) -> None:
    """A successful host write is visible to the next read, without a poll.

    `ARCHITECTURE.md` requires a successful command to update runtime state so the
    next read agrees with it. These services did not, so the write was invisible for
    up to the update interval and the only way to make it visible was to force a
    poll — which is why `refresh` defaulted to true on them.
    """
    manager, host_manager, set_updated = _manager_with_hosts(_host_snapshot())
    called = AsyncMock(return_value={"ok": True})
    setattr(manager.client, method, called)

    await getattr(manager, method)("12:A9:78:EB:EA:02", value)

    assert called.await_count == 1
    # the snapshot the next read uses
    assert getattr(manager.coordinator.data.hosts[0], field) == expected
    # and the index, rebuilt from the same tuple
    host = host_manager.get_host("12:A9:78:EB:EA:02")
    assert host is not None
    assert getattr(host, field) == expected
    assert set_updated.call_count == 1


@pytest.mark.asyncio
async def test_set_host_dns_hostname_updates_the_derived_fqdn_too() -> None:
    """The FQDN is republished with the override, so the pair stays coherent.

    The box derives the FQDN from the override, so updating only `dns_hostname`
    would publish a hostname and an FQDN that never coexisted on the box.
    """
    manager, host_manager, _ = _manager_with_hosts(_host_snapshot())
    manager.client.async_set_host_dns_hostname = AsyncMock(return_value={"ok": True})

    await manager.async_set_host_dns_hostname("12:A9:78:EB:EA:02", "living-room")

    host = host_manager.get_host("12:A9:78:EB:EA:02")
    assert host is not None
    assert host.dns_hostname == "living-room"
    assert host.dns_fqdn == "living-room.int.example"


@pytest.mark.asyncio
async def test_delete_host_removes_it_from_both_views_at_once() -> None:
    """Deletion leaves no host that one view can see and another cannot.

    This is the defect the optimistic update fixed rather than introduced: deletion
    popped the host out of the manager's index while `coordinator.data.hosts` still
    carried it, so `get_host(mac)` returned nothing while `get_hosts` — which reads
    the snapshot — still listed the deleted host. The test asserts both views
    together, because asserting either alone is what let them disagree.
    """
    manager, host_manager, set_updated = _manager_with_hosts(_host_snapshot())
    manager.client.async_delete_host = AsyncMock(return_value={"ok": True})

    await manager.async_delete_host("12:A9:78:EB:EA:02")

    assert host_manager.get_host("12:A9:78:EB:EA:02") is None
    assert manager.coordinator.data.hosts == ()
    assert set_updated.call_count == 1


@pytest.mark.asyncio
async def test_optimistic_host_update_ignores_an_unknown_mac() -> None:
    """A selector that matches no host leaves the snapshot untouched.

    Without this the manager would publish a rebuilt-but-identical snapshot, which
    is a coordinator update that reports no change — noise an entity would still be
    woken for.
    """
    manager, _, set_updated = _manager_with_hosts(_host_snapshot())

    manager._apply_optimistic_host(
        "AA:BB:CC:DD:EE:FF", transform=lambda host: replace(host, host_name="x")
    )

    assert manager.coordinator.data.hosts[0].host_name == "Test Device"
    assert set_updated.call_count == 0


@pytest.mark.asyncio
async def test_async_delete_host_skips_eviction_without_host_manager() -> None:
    """Test delete still forwards the client when no host manager is attached."""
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
    )
    manager = _build_manager(snapshot)
    manager.client.async_delete_host = AsyncMock(return_value={"ok": True})

    response = await manager.async_delete_host("12:A9:78:EB:EA:02")

    assert response == {"deleted": "12:A9:78:EB:EA:02"}
    manager.client.async_delete_host.assert_awaited_once_with("12:A9:78:EB:EA:02")


def test_get_networks_keep_the_transport_behind_each_lossy_kind() -> None:
    """Test the vendor's interface category survives beside the coarse kind.

    `kind` collapses eight vendor categories into four: both `bond` and `bridge`
    become LAN, all three of `wireguard`/`amneziawg`/`openvpn` become VPN, and
    both `phy` and `wlan` become WAN. The collapse is deliberate -- it is what
    lets a caller filter on "VPN" without knowing the three ways a VPN is built
    -- but it was previously the only thing published, so AmneziaWG and WireGuard
    were indistinguishable in the output.

    The category is kept verbatim because it is exact as the wire spells it,
    which is the same reason the `tag`/`utag`/`intf` reference prefixes are.
    """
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
    )
    manager = _build_manager(snapshot)
    manager.coordinator.last_init_payload = {
        # A profile for the WireGuard network, so the merge path that rebuilds a
        # network from `networkProfiles` is the one under test. That rebuild is
        # where a field can be silently dropped, and it was: the category had to
        # be carried through five reconstruction sites.
        "networkProfiles": {
            "00000000-0000-0000-0000-000000000002": {
                "intf": "wg0",
                "ipv4": "192.168.250.1",
                "ipv4Subnets": ["192.168.250.0/24"],
            }
        },
        "networkConfig": {
            "interface": {
                "bond": {
                    "bond0": {
                        "meta": {
                            "name": "Bonded LAN",
                            "type": "lan",
                            "uuid": "00000000-0000-0000-0000-000000000001",
                        }
                    }
                },
                "wireguard": {
                    "wg0": {
                        "meta": {
                            "name": "WireGuard",
                            "type": "vpn",
                            "uuid": "00000000-0000-0000-0000-000000000002",
                        }
                    }
                },
                "amneziawg": {
                    "awg0": {
                        "meta": {
                            "name": "AmneziaWG",
                            "type": "vpn",
                            "uuid": "00000000-0000-0000-0000-000000000003",
                        }
                    }
                },
                "phy": {
                    "eth0": {
                        "meta": {
                            "name": "WAN-ONE",
                            "type": "wan",
                            "uuid": "00000000-0000-0000-0000-000000000004",
                        }
                    }
                },
            }
        },
    }

    by_uuid = {network.uuid: network for network in manager.get_networks()}

    # Two VPNs, one kind -- and now distinguishable.
    wireguard = by_uuid["00000000-0000-0000-0000-000000000002"]
    amneziawg = by_uuid["00000000-0000-0000-0000-000000000003"]
    assert wireguard.kind is FirewallaNetworkKind.VPN
    assert amneziawg.kind is FirewallaNetworkKind.VPN
    assert wireguard.interface_category == "wireguard"
    assert amneziawg.interface_category == "amneziawg"

    assert by_uuid["00000000-0000-0000-0000-000000000001"].interface_category == (
        "bond"
    )
    assert by_uuid["00000000-0000-0000-0000-000000000004"].interface_category == "phy"


def _system_ports_manager(
    nic_states: dict[str, object],
) -> FirewallaIntegrationManager:
    """Return an integration manager holding the given nicStates payload."""
    manager = _build_manager(_talker_snapshot())
    manager.coordinator.last_init_payload = dict(
        manager.coordinator.last_init_payload, nicStates=nic_states
    )
    return manager


def test_get_system_ports_parses_link_and_error_counters() -> None:
    """Test nicStates parses link, speed, MAC, duplex, drops and errors."""
    manager = _system_ports_manager(
        {
            "eth0": {
                "carrier": "1",
                "speed": "1000",
                "address": "20:6D:31:01:5E:DD",
                "duplex": "full",
                "linkDown": "3",
                "rxError": 1,
                "txError": 2,
                "crcError": 3,
            },
            "eth1": {"carrier": "0", "speed": "-1"},
            "": {"carrier": "1"},
            "eth2": "bad",
        }
    )

    ports = manager.get_system_ports()

    assert list(ports) == ["eth0", "eth1"]
    eth0 = ports["eth0"]
    assert eth0.connected is True
    assert eth0.speed_mbps == 1000
    assert eth0.mac == "20:6D:31:01:5E:DD"
    assert eth0.duplex == "full"
    assert eth0.link_drops == 3
    assert eth0.errors == 6
    eth1 = ports["eth1"]
    assert eth1.connected is False
    assert eth1.speed_mbps is None
    assert eth1.duplex is None
    assert eth1.errors is None


def test_get_system_ports_requires_all_three_error_parts() -> None:
    """Test the error sum is absent unless all three counters parse."""
    manager = _system_ports_manager(
        {
            "eth0": {"carrier": "1", "rxError": 1, "txError": "bad", "crcError": 0},
            "eth1": {"carrier": "1", "rxError": -1, "txError": 0, "crcError": 0},
        }
    )

    ports = manager.get_system_ports()

    assert ports["eth0"].errors is None
    assert ports["eth1"].errors is None


def test_get_system_ports_rejects_fractional_floats() -> None:
    """Test fractional floats are absent rather than silently floored."""
    manager = _system_ports_manager(
        {
            "eth0": {
                "carrier": "1",
                "speed": 1000.9,
                "linkDown": 3.9,
                "rxError": 1.5,
                "txError": 0,
                "crcError": 0,
            },
            "eth1": {
                "carrier": "1",
                "speed": "1000",
                "linkDown": 3.0,
                "rxError": 1,
                "txError": 2.0,
                "crcError": 3,
            },
        }
    )

    ports = manager.get_system_ports()

    assert ports["eth0"].speed_mbps is None
    assert ports["eth0"].link_drops is None
    assert ports["eth0"].errors is None
    assert ports["eth1"].speed_mbps == 1000
    assert ports["eth1"].link_drops == 3
    assert ports["eth1"].errors == 6


def test_system_status_fan_fallback_rejects_fractional_payload() -> None:
    """Test a fractional payload fanSpeed stays absent instead of truncating.

    The client already rejects ``2500.7`` from the runtime input; the init
    payload fallback must apply the same integral policy rather than
    silently flooring it back to ``2500``.
    """
    manager = _build_manager(_talker_snapshot())
    manager.coordinator.last_init_payload = {"fanSpeed": 2500.7}

    assert (
        manager._build_system_status(FirewallaApplianceRuntimeInput()).fan_speed_rpm
        is None
    )


def test_system_status_prefers_runtime_fan_speed_then_payload() -> None:
    """Test fanSpeed falls back to the init payload and rejects negatives."""
    manager = _build_manager(_talker_snapshot())

    with_runtime = manager._build_system_status(
        FirewallaApplianceRuntimeInput(fan_speed_rpm=2200)
    )
    assert with_runtime.fan_speed_rpm == 2200

    manager.coordinator.last_init_payload = {"fanSpeed": 2500}
    assert (
        manager._build_system_status(FirewallaApplianceRuntimeInput()).fan_speed_rpm
        == 2500
    )

    assert (
        manager._build_system_status(
            FirewallaApplianceRuntimeInput(fan_speed_rpm=-1)
        ).fan_speed_rpm
        is None
    )


def test_get_network_names_by_uuid_resolves_display_names() -> None:
    """Test LAN UUIDs resolve to display names without Network entities."""
    manager = _build_manager(_talker_snapshot())
    manager.coordinator.last_init_payload = {
        "networkConfig": {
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
            }
        }
    }

    names = manager.get_network_names_by_uuid()

    assert names["lan-uuid-1"] == "Office LAN"
    assert manager.get_network_names_by_uuid() is names


def test_booted_at_computed_at_refresh_regardless_of_reads(freezer) -> None:
    """Test refresh-time boot stabilization never depends on entity reads.

    The stabilized instant is computed once per successful refresh in the
    manager, so skipping extra_state_attributes on an intervening
    missing-uptime refresh cannot change the next published value. Entity
    properties only read the result.
    """
    from datetime import UTC, datetime

    freezer.move_to("2026-06-22 01:33:00")
    manager = _build_manager(_talker_snapshot())
    first = manager._build_system_status(
        FirewallaApplianceRuntimeInput(uptime_seconds=3600)
    )
    assert first.booted_at == datetime(2026, 6, 22, 0, 33, tzinfo=UTC)

    # Intervening missing-uptime refresh with no entity reads in between.
    freezer.move_to("2026-06-22 01:33:30")
    assert (
        manager._build_system_status(FirewallaApplianceRuntimeInput()).booted_at is None
    )

    freezer.move_to("2026-06-22 01:34:10")
    second = manager._build_system_status(
        FirewallaApplianceRuntimeInput(uptime_seconds=3600)
    )
    assert second.booted_at == datetime(2026, 6, 22, 0, 34, tzinfo=UTC)
    assert second.booted_at != first.booted_at


def _wan_plan_manager(
    raw_usage: object, raw_plan: object
) -> FirewallaIntegrationManager:
    """Return a manager whose init payload carries usage and plan branches."""
    manager = _build_manager(_talker_snapshot())
    payload = dict(manager.coordinator.last_init_payload)
    payload["monthlyDataUsageOnWans"] = raw_usage
    payload["dataUsagePlan"] = raw_plan
    manager.coordinator.last_init_payload = payload
    return manager


def test_get_wan_data_plans_keeps_enabled_positive_plans() -> None:
    """Test plans keep enabled positive rows and normalize reset days."""
    manager = _wan_plan_manager(
        {},
        {
            "total": 9_999_999,
            "date": 99,
            "wanConfs": {
                "wan-1": {"enable": True, "total": 1_000_000_000, "date": 12},
                "wan-2": {"enable": False, "total": 500, "date": 1},
                "wan-3": {"enable": True, "total": 0, "date": 5},
                "wan-4": {"enable": True, "total": "garbage", "date": 5},
                "wan-5": {"enable": True, "total": "750", "date": 99},
                "wan-6": {"enable": "yes", "total": 100, "date": "3"},
                "": {"enable": True, "total": 100, "date": 1},
                "wan-9": "not-a-mapping",
            },
        },
    )

    plans = manager.get_wan_data_plans()

    assert [(plan.wan_uuid, plan.total_bytes, plan.reset_day) for plan in plans] == [
        ("wan-5", 750, None),
        ("wan-6", 100, 3),
        ("wan-1", 1_000_000_000, 12),
    ]
    assert plans[2].wan_name == "WAN-ONE"


def test_get_wan_data_plans_ignores_missing_and_malformed_branches() -> None:
    """Test absent or malformed plan branches yield no plans."""
    assert _wan_plan_manager({}, None).get_wan_data_plans() == ()
    assert _wan_plan_manager({}, []).get_wan_data_plans() == ()
    assert _wan_plan_manager({}, {}).get_wan_data_plans() == ()
    assert _wan_plan_manager({}, {"wanConfs": []}).get_wan_data_plans() == ()
    assert _wan_plan_manager({}, {"total": 10, "date": 1}).get_wan_data_plans() == ()


def test_get_system_settings_absent_branches_are_unknown() -> None:
    """Test a payload without settings branches reports every setting unknown."""
    manager = _build_manager(_talker_snapshot())
    manager.coordinator.last_init_payload = {}

    settings = manager.get_system_settings()

    assert settings.doh_servers is None
    assert settings.doh_kill_switch is None
    assert settings.safe_search is None
    assert settings.remote_support is None
    assert settings.release_type is None
    assert settings.auto_upgrade is None


def test_get_system_settings_parses_all_branches() -> None:
    """Test every settings branch normalizes its own encoding."""
    manager = _build_manager(_talker_snapshot())
    manager.coordinator.last_init_payload = {
        "dohConfig": {
            "selectedServers": ["https://dns.example/dns-query", "", "   ", 5],
            "killSwitch": "true",
        },
        "safeSearchConfig": {
            "google": "ON",
            "bing": False,
            "duckduckgo": "off",
            "dropped": "maybe",
            "  ": True,
        },
        "remoteSupport": 1,
        "releaseType": " beta ",
        "no_auto_upgrade": True,
    }

    settings = manager.get_system_settings()

    assert settings.doh_servers == ("https://dns.example/dns-query",)
    assert settings.doh_kill_switch is True
    assert settings.safe_search == {"google": True, "bing": False, "duckduckgo": False}
    assert settings.remote_support is True
    assert settings.release_type == "beta"
    assert settings.auto_upgrade is False


def test_get_system_settings_empty_safe_search_stays_empty() -> None:
    """Test an empty safe-search map is a known empty policy, not unknown."""
    manager = _build_manager(_talker_snapshot())
    manager.coordinator.last_init_payload = {
        "safeSearchConfig": {},
        "no_auto_upgrade": False,
    }

    settings = manager.get_system_settings()

    assert settings.safe_search == {}
    assert settings.auto_upgrade is True


def test_get_system_settings_unusable_safe_search_is_unknown() -> None:
    """Test all-invalid safe-search entries read as unknown, not empty."""
    manager = _build_manager(_talker_snapshot())
    manager.coordinator.last_init_payload = {
        "safeSearchConfig": {"google": "maybe", "bing": 7},
        "dohConfig": {"selectedServers": "not-a-list"},
        "no_auto_upgrade": "garbage",
    }

    settings = manager.get_system_settings()

    assert settings.safe_search is None
    assert settings.doh_servers is None
    assert settings.auto_upgrade is None


def _security_manager(payload: dict[str, object]) -> FirewallaIntegrationManager:
    """Return a manager whose init payload carries security branches."""
    manager = _build_manager(_talker_snapshot())
    base = dict(manager.coordinator.last_init_payload)
    base.update(payload)
    manager.coordinator.last_init_payload = base
    return manager


def test_weak_password_selects_newest_complete_task() -> None:
    """Test scan selection prefers end time, then start, then task ID."""
    manager = _security_manager(
        {
            "weakPasswordScanResult": {
                "lastCompletedScanTs": 1774287000000,
                "tasks": {
                    "task-1": {
                        "state": "complete",
                        "ets": 1000,
                        "results": [
                            {"host": "old-host", "result": [{"user": "root"}]},
                        ],
                    },
                    "task-2": {"state": "running", "ets": 9999, "results": []},
                    "task-3": {
                        "state": "complete",
                        "ts": 2000,
                        "results": [
                            {"host": "aa:bb:cc:dd:ee:01", "result": [{"u": "a"}]},
                            {"host": "aa:bb:cc:dd:ee:02", "result": []},
                            {"host": None, "result": [{"u": "b"}]},
                            "not-a-mapping",
                            {"host": "192.0.2.9", "result": [{"u": "c"}]},
                        ],
                    },
                    "task-9": {
                        "state": "complete",
                        "ts": 2000,
                        "results": [{"host": "tie-host", "result": [{"u": "d"}]}],
                    },
                },
            }
        }
    )

    summary = manager.get_weak_password_summary()

    assert summary is not None
    # task-9 wins the epoch tie on the higher task ID.
    assert summary.count == 1
    assert summary.hosts_scanned == 1
    assert summary.weak_hosts == ("tie-host",)
    assert manager.get_last_weak_password_scan_at() == 1774287000.0


def test_weak_password_returns_none_without_complete_results() -> None:
    """Test missing tasks, no completions or bad results read as unknown."""
    assert _security_manager({}).get_weak_password_summary() is None
    assert (
        _security_manager({"weakPasswordScanResult": []}).get_weak_password_summary()
        is None
    )
    assert (
        _security_manager(
            {"weakPasswordScanResult": {"tasks": {"t": {"state": "failed"}}}}
        ).get_weak_password_summary()
        is None
    )
    assert (
        _security_manager(
            {
                "weakPasswordScanResult": {
                    "tasks": {"t": {"state": "complete", "results": {}}}
                }
            }
        ).get_weak_password_summary()
        is None
    )
    assert _security_manager({}).get_last_weak_password_scan_at() is None
    assert (
        _security_manager(
            {"weakPasswordScanResult": {"lastCompletedScanTs": "garbage"}}
        ).get_last_weak_password_scan_at()
        is None
    )


def test_blocked_destinations_merges_categories_in_newest_window() -> None:
    """Test the newest window wins, categories merge and invalid rows skip."""
    manager = _security_manager(
        {
            "recentBlockStatsAggr": [
                {
                    "ts": 1000,
                    "blockStats": [{"key": "old", "destCnt": 999, "deviceCnt": 9}],
                },
                "not-a-mapping",
                {"ts": "bad-ts", "blockStats": []},
                {
                    "ts": 2000,
                    "blockStats": [
                        {"key": "ads", "destCnt": 10, "deviceCnt": 2},
                        {"key": "ads", "destCnt": 5, "deviceCnt": 4},
                        {"key": "trackers", "destCnt": 7},
                        {"destCnt": 3, "deviceCnt": 1},
                        {"key": "bad", "destCnt": -1, "deviceCnt": 6},
                        {"key": "fraction", "destCnt": 2.5, "deviceCnt": 1.5},
                        "not-a-mapping",
                    ],
                },
            ]
        }
    )

    summary = manager.get_blocked_destinations_summary()

    assert summary is not None
    # Unkeyed rows feed the totals; keyless and invalid rows skip categories.
    assert summary.count == 10 + 5 + 7 + 3
    assert summary.host_count == 6
    assert set(summary.by_category) == {"ads", "trackers", "bad", "fraction"}
    assert summary.by_category["ads"].destinations == 15
    assert summary.by_category["ads"].host_count == 4
    assert summary.by_category["bad"].destinations is None
    assert summary.by_category["bad"].host_count == 6
    assert summary.by_category["trackers"].destinations == 7
    assert summary.by_category["trackers"].host_count is None
    # Fractional counters read as absent, not truncated.
    assert summary.by_category["fraction"].destinations is None
    assert summary.by_category["fraction"].host_count is None
    assert summary.window_start == 2000.0


def test_newest_epoch_entry_prefers_later_index_on_tie() -> None:
    """Test equal timestamps resolve to the later list entry."""
    manager = _security_manager({})

    assert manager._select_newest_epoch_entry([]) is None
    assert manager._select_newest_epoch_entry({}) is None
    assert manager._select_newest_epoch_entry(
        [
            {"ts": 2000, "blockStats": [{"key": "old"}]},
            "not-a-mapping",
            {"ts": "bad", "blockStats": []},
            {"ts": 2000, "blockStats": [{"key": "new"}]},
        ]
    ) == (2000.0, {"ts": 2000, "blockStats": [{"key": "new"}]})


def test_blocked_destinations_empty_window_counts_zero() -> None:
    """Test an empty newest window is a measured zero, not unknown."""
    manager = _security_manager(
        {"recentBlockStatsAggr": [{"ts": 3000, "blockStats": []}]}
    )

    summary = manager.get_blocked_destinations_summary()

    assert summary is not None
    assert summary.count == 0
    assert summary.host_count == 0
    assert summary.by_category == {}


def test_blocked_destinations_none_without_valid_window() -> None:
    """Test missing or malformed block branches read as unknown."""
    assert _security_manager({}).get_blocked_destinations_summary() is None
    assert (
        _security_manager(
            {"recentBlockStatsAggr": []}
        ).get_blocked_destinations_summary()
        is None
    )
    assert (
        _security_manager(
            {"recentBlockStatsAggr": [{"ts": 100, "blockStats": {}}]}
        ).get_blocked_destinations_summary()
        is None
    )


def test_blocked_inbound_orders_top_regions() -> None:
    """Test regions group by country, sort by count then name, cap at five."""
    records = [
        {"country": "US", "cnt": 10},
        {"country": "DE", "cnt": 10},
        {"country": "FR", "cnt": 7},
        {"country": "US", "cnt": 5},
        {"country": "JP", "cnt": 3},
        {"country": "BR", "cnt": 2},
        {"country": "NL", "cnt": 1},
        {"country": "XX", "cnt": 3.9},
        {"country": "YY", "cnt": -2},
        {"cnt": 4},
        "not-a-mapping",
    ]
    manager = _security_manager(
        {
            "dailyInboundBlockStats": [
                {"ts": 4000, "countryCnt": "garbage", "records": records}
            ]
        }
    )

    summary = manager.get_blocked_inbound_summary()

    assert summary is not None
    assert summary.count == 10 + 10 + 7 + 5 + 3 + 2 + 1 + 4
    # Reported country count is used; garbage reads as unknown, not derived.
    assert summary.region_count is None
    # The manager returns every region sorted; the entity caps at five.
    assert [(region.region, region.count) for region in summary.top_regions] == [
        ("US", 15),
        ("DE", 10),
        ("FR", 7),
        ("JP", 3),
        ("BR", 2),
        ("NL", 1),
    ]
    assert summary.window_start == 4000.0


def test_upnp_reports_enabled_mappings_only() -> None:
    """Test disabled entries skip while enabled ones keep partial fields."""
    manager = _security_manager(
        {
            "scan": {
                "upnp": [
                    {
                        "enabled": True,
                        "protocol": "TCP",
                        "public": {"port": 8080},
                        "private": {"host": "cam-one", "ip": "192.0.2.9", "port": 80},
                        "description": "camera",
                    },
                    {"enabled": False, "protocol": "UDP"},
                    {"enabled": "false", "protocol": "TCP"},
                    {
                        "enabled": "1",
                        "protocol": "UDP",
                        "public": {"port": 9000.5},
                        "private": {"ip": "192.0.2.10", "port": "53"},
                    },
                    "not-a-mapping",
                ]
            }
        }
    )

    summary = manager.get_upnp_summary()

    assert summary is not None
    assert summary.count == 2
    first, second = summary.mappings
    assert first.protocol == "TCP"
    assert first.public_port == 8080
    # Host is preferred over the raw IP for the private endpoint.
    assert first.private_ip == "cam-one"
    assert first.private_port == 80
    assert first.description == "camera"
    assert second.protocol == "UDP"
    assert second.public_port is None
    assert second.private_ip == "192.0.2.10"
    assert second.private_port == 53


def test_upnp_none_without_scan_branch() -> None:
    """Test absent or malformed UPnP branches read as unknown."""
    assert _security_manager({}).get_upnp_summary() is None
    assert _security_manager({"scan": []}).get_upnp_summary() is None
    assert _security_manager({"scan": {"upnp": {}}}).get_upnp_summary() is None


def test_select_new_hosts_orders_and_caps_labels() -> None:
    """Test new-host windows count fully, order newest first and cap at 20."""
    from custom_components.firewalla_local.utils.host_activity import select_new_hosts

    def _host(
        mac: str,
        name: str,
        first_found: float | None,
        last_active: float | None = 5000.0,
    ) -> FirewallaHostRuntime:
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

    hosts = [
        _host("AA:BB:CC:DD:EE:02", "bravo", 4900.0),
        _host("AA:BB:CC:DD:EE:01", "Alpha", 4990.0),
        _host("AA:BB:CC:DD:EE:03", "alpha", 4990.0),
        _host("AA:BB:CC:DD:EE:04", "future", 6000.0),
        _host("AA:BB:CC:DD:EE:05", "old", 100.0),
        _host("AA:BB:CC:DD:EE:06", "missing", None),
    ]

    assert select_new_hosts(hosts, reference_at=None, window_seconds=86_400) is None

    result = select_new_hosts(hosts, reference_at=5000.0, window_seconds=86_400)
    assert result is not None
    count, labels = result
    # Future-skewed observations count and sort first; ties break case-folded.
    assert count == 5
    assert labels == ["future", "Alpha", "alpha", "bravo", "old"]

    day_ago = select_new_hosts(hosts, reference_at=5000.0, window_seconds=100)
    assert day_ago == (4, ["future", "Alpha", "alpha", "bravo"])

    # A future-skewed observation still counts at a zero-second window.
    assert select_new_hosts(hosts, reference_at=5000.0, window_seconds=0) == (
        1,
        ["future"],
    )

    many = [
        _host(f"AA:BB:CC:DD:EE:{index:02d}", f"host-{index:02d}", 4999.0)
        for index in range(25)
    ]
    capped = select_new_hosts(many, reference_at=5000.0, window_seconds=86_400)
    assert capped is not None
    assert capped[0] == 25
    assert len(capped[1]) == 20


def test_out_of_range_epochs_read_as_absent() -> None:
    """Epochs outside datetime range select nothing and store nothing."""
    huge = 10**18
    manager = _security_manager(
        {
            "recentBlockStatsAggr": [
                {
                    "ts": huge,
                    "blockStats": [{"key": "ads", "destCnt": 5, "deviceCnt": 1}],
                }
            ],
            "dailyInboundBlockStats": [
                {
                    "ts": huge,
                    "countryCnt": 1,
                    "records": [{"country": "US", "cnt": 3}],
                }
            ],
            "weakPasswordScanResult": {
                "lastCompletedScanTs": huge,
                "tasks": {
                    "task-1": {
                        "state": "complete",
                        "ets": 100,
                        "results": [
                            {
                                "host": "AA:BB:CC:DD:EE:01",
                                "result": [{"user": "root"}],
                            }
                        ],
                    }
                },
            },
        }
    )
    assert manager.get_blocked_destinations_summary() is None
    assert manager.get_blocked_inbound_summary() is None
    assert manager.get_last_weak_password_scan_at() is None

    mixed = _security_manager(
        {
            "recentBlockStatsAggr": [
                {
                    "ts": huge,
                    "blockStats": [{"key": "ads", "destCnt": 5, "deviceCnt": 1}],
                },
                {
                    "ts": 1700000000,
                    "blockStats": [{"key": "ads", "destCnt": 7, "deviceCnt": 2}],
                },
            ],
        }
    )
    summary = mixed.get_blocked_destinations_summary()
    assert summary is not None
    assert summary.count == 7


def test_block_counts_distinguish_empty_zero_and_unknown() -> None:
    """Genuine zeros read as zero; invalid-only windows read as unknown."""
    empty = _security_manager(
        {
            "recentBlockStatsAggr": [{"ts": 1700000000, "blockStats": []}],
            "dailyInboundBlockStats": [
                {"ts": 1700000000, "countryCnt": 0, "records": []}
            ],
        }
    )
    destinations = empty.get_blocked_destinations_summary()
    assert destinations is not None
    assert destinations.count == 0
    assert destinations.window_start == 1700000000.0
    inbound = empty.get_blocked_inbound_summary()
    assert inbound is not None
    assert inbound.count == 0
    assert inbound.window_start == 1700000000.0

    assert (
        _security_manager(
            {"recentBlockStatsAggr": []}
        ).get_blocked_destinations_summary()
        is None
    )
    assert (
        _security_manager({"dailyInboundBlockStats": []}).get_blocked_inbound_summary()
        is None
    )

    explicit_zero = _security_manager(
        {
            "recentBlockStatsAggr": [
                {
                    "ts": 1700000000,
                    "blockStats": [{"key": "ads", "destCnt": 0, "deviceCnt": 0}],
                }
            ],
            "dailyInboundBlockStats": [
                {
                    "ts": 1700000000,
                    "countryCnt": 1,
                    "records": [{"country": "US", "cnt": 0}],
                }
            ],
        }
    )
    destinations = explicit_zero.get_blocked_destinations_summary()
    assert destinations is not None
    assert destinations.count == 0
    inbound = explicit_zero.get_blocked_inbound_summary()
    assert inbound is not None
    assert inbound.count == 0

    invalid_only = _security_manager(
        {
            "recentBlockStatsAggr": [
                {
                    "ts": 1700000000,
                    "blockStats": [{"key": "ads"}],
                },
                {
                    "ts": 1700000100,
                    "blockStats": [{"key": "ads", "deviceCnt": 3}],
                },
            ],
            "dailyInboundBlockStats": [
                {
                    "ts": 1700000000,
                    "countryCnt": 1,
                    "records": [{"country": "US"}],
                },
            ],
        }
    )
    destinations = invalid_only.get_blocked_destinations_summary()
    assert destinations is not None
    assert destinations.count is None
    assert set(destinations.by_category) == {"ads"}
    assert destinations.by_category["ads"].destinations is None
    assert destinations.by_category["ads"].host_count == 3
    inbound = invalid_only.get_blocked_inbound_summary()
    assert inbound is not None
    assert inbound.count is None


def test_wan_plans_reject_fractional_totals_and_days() -> None:
    """Fractional plan totals drop the plan; fractional days clear reset_day."""
    wan_uuid = "5fcf7c2e-6b3a-4a03-9f2d-cd6d0cd38433"
    manager = _build_manager(_talker_snapshot())
    manager.coordinator.last_init_payload = {
        "dataUsagePlan": {
            "wanConfs": {
                wan_uuid: {"enable": True, "total": 100.9, "date": 1},
            }
        },
    }
    assert manager.get_wan_data_plans() == ()

    manager.coordinator.last_init_payload = {
        "dataUsagePlan": {
            "wanConfs": {
                wan_uuid: {"enable": True, "total": 100, "date": 31.5},
            }
        },
    }
    plans = manager.get_wan_data_plans()
    assert len(plans) == 1
    assert plans[0].reset_day is None

    manager.coordinator.last_init_payload = {
        "dataUsagePlan": {
            "wanConfs": {
                wan_uuid: {"enable": True, "total": 100, "date": 31},
            }
        },
    }
    plans = manager.get_wan_data_plans()
    assert len(plans) == 1
    assert plans[0].reset_day == 31


def test_wan_derived_index_builds_once_per_payload() -> None:
    """Repeated WAN reads share one inventory lookup until payload identity changes."""
    manager = _build_manager(_talker_snapshot())
    manager.coordinator.last_init_payload = {
        "monthlyDataUsageOnWans": {
            "wan-1": {"totalDownload": 100, "totalUpload": 50},
        },
        "dataUsagePlan": {
            "wanConfs": {
                "wan-1": {"enable": True, "total": 100, "date": 1},
            }
        },
    }
    with (
        patch.object(
            manager, "_collect_networks", wraps=manager._collect_networks
        ) as collect_spy,
        patch.object(
            manager, "_build_wan_name_index", wraps=manager._build_wan_name_index
        ) as index_spy,
        patch.object(
            manager, "_build_wan_data_plans", wraps=manager._build_wan_data_plans
        ) as plans_spy,
    ):
        # Two consecutive System Status reads' worth of WAN derivations.
        manager.get_current_wan_usage_summaries()
        manager.get_wan_data_plans()
        manager.get_current_wan_usage_summaries()
        manager.get_wan_data_plans()
        assert collect_spy.call_count == 1
        assert index_spy.call_count == 1
        assert plans_spy.call_count == 1

        manager.coordinator.last_init_payload = dict(
            manager.coordinator.last_init_payload
        )
        manager.get_wan_data_plans()
        manager.get_current_wan_usage_summaries()
        assert collect_spy.call_count == 2
        assert index_spy.call_count == 2
        assert plans_spy.call_count == 2


def test_security_summaries_share_one_build_per_payload() -> None:
    """Repeated security reads share one builder pass per payload identity."""
    manager = _security_manager(
        {
            "recentBlockStatsAggr": [
                {"ts": 1700000000, "stats": [{"dest": "x.example", "destCnt": 5}]}
            ],
        }
    )
    with patch.object(
        manager,
        "_build_weak_password_summary",
        wraps=manager._build_weak_password_summary,
    ) as weak_spy:
        for _ in range(2):
            manager.get_weak_password_summary()
            manager.get_last_weak_password_scan_at()
            manager.get_blocked_destinations_summary()
            manager.get_blocked_inbound_summary()
            manager.get_upnp_summary()
        assert weak_spy.call_count == 1

        manager.coordinator.last_init_payload = dict(
            manager.coordinator.last_init_payload
        )
        manager.get_weak_password_summary()
        assert weak_spy.call_count == 2


def _device_test_manager(
    hass,
    payload: dict,
    *,
    authoritative_apc: bool = True,
) -> FirewallaIntegrationManager:
    """Return an integration manager wired to the real device registry."""
    from homeassistant.core import HomeAssistant

    assert isinstance(hass, HomeAssistant)
    coordinator = _StubCoordinator(data=_talker_snapshot(), hass=hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="license-123",
        data={CONF_LICENSE: "license-123"},
    )
    entry.add_to_hass(hass)
    manager = FirewallaIntegrationManager(coordinator, entry, MagicMock())
    coordinator.last_init_payload = dict(payload)
    coordinator.wireless_manager = SimpleNamespace(
        has_authoritative_apc_assets=authoritative_apc,
        get_access_point_live=lambda _asset_id: None,
    )
    return manager


def test_ap_reconcile_prune_flag_controls_deletion(hass) -> None:
    """Prune removes only retired AP devices; prune=False never deletes."""
    from homeassistant.helpers import device_registry as dr

    manager = _device_test_manager(
        hass,
        {"networkConfig": {"apc": {"assets": {"02:00:00:00:01:01": {}}}}},
    )
    device_registry = dr.async_get(hass)
    stale = device_registry.async_get_or_create(
        config_entry_id=manager.entry.entry_id,
        identifiers={(DOMAIN, "license-123_ap_02:00:00:00:09:09")},
        name="Retired AP",
    )
    ap = SimpleNamespace(asset_id="02:00:00:00:01:01", name="Lab AP", model="fwap-D")

    manager.async_reconcile_ap_devices((ap,), prune=False)
    assert device_registry.async_get(stale.id) is not None

    manager.async_reconcile_ap_devices((ap,), prune=True)
    assert device_registry.async_get(stale.id) is None
    kept = device_registry.async_get(
        next(
            device.id
            for device in dr.async_entries_for_config_entry(
                device_registry, manager.entry.entry_id
            )
            if manager.build_ap_device_identifier(ap.asset_id) in device.identifiers
        )
    )
    assert kept is not None


def test_ap_reconcile_skips_prune_without_authoritative_inventory(hass) -> None:
    """Missing APC inventory blocks all pruning, even when requested."""
    from homeassistant.helpers import device_registry as dr

    manager = _device_test_manager(hass, {}, authoritative_apc=False)
    device_registry = dr.async_get(hass)
    stale = device_registry.async_get_or_create(
        config_entry_id=manager.entry.entry_id,
        identifiers={(DOMAIN, "license-123_ap_02:00:00:00:09:09")},
        name="Retired AP",
    )

    ap = SimpleNamespace(asset_id="02:00:00:00:01:01", name="Lab AP", model="fwap-D")
    manager.async_reconcile_ap_devices((ap,), prune=True)
    assert device_registry.async_get(stale.id) is not None


def test_primary_device_macs_additive_and_collision_safe(hass) -> None:
    """Port MACs union in; collisions and invalid values never join."""
    from homeassistant.helpers import device_registry as dr

    single_entry_model = hasattr(dr.DeviceEntry, "config_entry_id")
    manager = _device_test_manager(
        hass,
        {
            "nicStates": {
                "eth0": {"address": "02:00:00:00:10:01"},
                "eth1": {"address": "not-a-mac"},
                "eth2": {},
            }
        },
    )
    device_registry = dr.async_get(hass)
    other = device_registry.async_get_or_create(
        config_entry_id=manager.entry.entry_id,
        identifiers={(DOMAIN, "other-device")},
        connections={(dr.CONNECTION_NETWORK_MAC, "02:00:00:00:10:01")},
    )
    router = manager.async_ensure_primary_device()

    manager.async_reconcile_primary_device_macs(router)
    reloaded = device_registry.async_get(router.id)
    assert reloaded is not None
    if not single_entry_model:
        # The shared model leaves existing behavior untouched: no port
        # MACs ever join the primary device.
        assert reloaded.connections == set()
        assert device_registry.async_get(other.id) is not None
        return
    # Same-entry clash: the MAC stays with the other device only.
    assert reloaded.connections == set()
    assert device_registry.async_get(other.id) is not None

    device_registry.async_update_device(
        other.id,
        new_connections=set(other.connections)
        - {(dr.CONNECTION_NETWORK_MAC, "02:00:00:00:10:01")},
    )
    manager.async_reconcile_primary_device_macs()
    reloaded = device_registry.async_get(router.id)
    assert reloaded is not None
    assert reloaded.connections == {(dr.CONNECTION_NETWORK_MAC, "02:00:00:00:10:01")}


def test_ap_reconcile_preserves_user_customized_names(hass) -> None:
    """A user-renamed AP device keeps its name while MACs still join."""
    from homeassistant.helpers import device_registry as dr

    manager = _device_test_manager(
        hass,
        {"networkConfig": {"apc": {"assets": {"02:00:00:00:01:01": {}}}}},
    )
    device_registry = dr.async_get(hass)
    device = device_registry.async_get_or_create(
        config_entry_id=manager.entry.entry_id,
        identifiers={manager.build_ap_device_identifier("02:00:00:00:01:01")},
        name="Lab AP",
    )
    device_registry.async_update_device(device.id, name_by_user="My AP")

    ap = SimpleNamespace(
        asset_id="02:00:00:00:01:01", name="Renamed AP", model="fwap-D"
    )
    manager.async_reconcile_ap_devices((ap,), prune=False)

    reloaded = device_registry.async_get(device.id)
    assert reloaded is not None
    # The user override wins for display even though the reconcile pass ran.
    assert reloaded.name_by_user == "My AP"
    assert reloaded.connections == {(dr.CONNECTION_NETWORK_MAC, "02:00:00:00:01:01")}
