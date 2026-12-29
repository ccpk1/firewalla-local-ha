"""Tests for FirewallaWirelessManager switchInfo live parsing (Task 4).

Ports the entities-fork switch telemetry behavior into the attributes
fork: one runtime init carries both topology and switchInfo operations,
switch samples are retained with a two-poll grace, CPU percentages come
from counter deltas, and topology yields host attachments and uplinks.
"""

from __future__ import annotations

from typing import Any, cast
from unittest.mock import Mock

from custom_components.firewalla_local.api import FirewallaApiClient
from custom_components.firewalla_local.coordinator import (
    FirewallaConfigEntry,
    FirewallaDataUpdateCoordinator,
)
from custom_components.firewalla_local.managers.wireless_manager import (
    FirewallaWirelessManager,
    _raw_port_str,
    normalize_topology_port,
)

_SWITCH_MAC = "02:00:00:00:03:01"
_SWITCH_TWO_MAC = "02:00:00:00:03:02"
_AP_MAC = "02:00:00:00:03:03"
_UNKNOWN_MAC = "02:00:00:00:09:09"
_BOX_MAC = "aa:bb:cc:dd:ee:00"
_HOST_MAC = "aa:bb:cc:dd:ee:01"
_UPLINK_HOST_MAC = "aa:bb:cc:dd:ee:02"


def _make_manager() -> FirewallaWirelessManager:
    """Build a standalone FirewallaWirelessManager with stubbed dependencies."""
    coordinator = Mock(spec=FirewallaDataUpdateCoordinator)
    entry = Mock(spec=FirewallaConfigEntry)
    client = Mock(spec=FirewallaApiClient)
    return FirewallaWirelessManager(
        coordinator=cast(FirewallaDataUpdateCoordinator, coordinator),
        entry=cast(FirewallaConfigEntry, entry),
        client=cast(FirewallaApiClient, client),
    )


def _cpu_util(
    usr: int = 100,
    nice: int = 10,
    sys: int = 50,
    iowait: int = 20,
    irq: int = 5,
    soft: int = 5,
    steal: int = 0,
    guest: int = 0,
    idle: int = 810,
) -> dict[str, Any]:
    """Build a cpuUtil counter mapping."""
    return {
        "usr": usr,
        "nice": nice,
        "sys": sys,
        "iowait": iowait,
        "irq": irq,
        "soft": soft,
        "steal": steal,
        "guest": guest,
        "idle": idle,
    }


def _switch_record(**overrides: Any) -> dict[str, Any]:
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
            "powerDraw": 0,
            "fanStatus": "none",
            "temperature": 0,
            "cpuUtil": _cpu_util(),
            "memUtil": {"total": 512, "used": 384, "free": 128},
        },
        "ports": [
            {"port": "1", "linkUp": True, "linkSpeed": 2500},
            {"port": "2", "linkUp": True, "linkSpeed": 1000},
            {"port": "3", "linkUp": False},
        ],
    }
    record.update(overrides)
    return record


def _payload(
    switch_record: dict[str, Any] | None = _switch_record(),  # noqa: B008
    *,
    include_switch_info: bool = True,
    extra_info: dict[str, Any] | None = None,
    include_ap_asset: bool = False,
    second_switch_record: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a runtime payload with switch assets and optional switchInfo.

    An explicit ``None`` record means the switch is absent from switchInfo.
    """
    assets: dict[str, Any] = {
        _SWITCH_MAC: {"model": "fwsw-B", "sysConfig": {"name": "Test Switch"}}
    }
    if second_switch_record is not None:
        assets[_SWITCH_TWO_MAC] = {
            "model": "fwsw-B",
            "sysConfig": {"name": "Second Switch"},
        }
    if include_ap_asset:
        assets[_AP_MAC] = {
            "model": "fwap-C",
            "sysConfig": {"name": "Test AP"},
        }
    payload: dict[str, Any] = {
        "networkConfig": {"apc": {"assets": assets}},
        "assets": {},
    }
    if include_switch_info:
        info: dict[str, Any] = {}
        if switch_record is not None:
            info[_SWITCH_MAC] = switch_record
        if second_switch_record is not None:
            info[_SWITCH_TWO_MAC] = second_switch_record
        if extra_info:
            info.update(extra_info)
        payload["switchInfo"] = {"info": info, "errors": []}
    if include_ap_asset:
        payload["assets"] = {
            _AP_MAC: {
                "mac": _AP_MAC,
                "healthy": "Healthy",
                "cpu": 12.5,
                "freeMem": 0.5,
            }
        }
    return payload


def test_parse_good_switch_record() -> None:
    """Test a well-formed record parses into all live fields."""
    manager = _make_manager()
    manager.handle_refresh(_payload())

    live = manager.get_switch_live(_SWITCH_MAC)
    assert live is not None
    assert live.asset_id == _SWITCH_MAC
    assert live.mac == _SWITCH_MAC
    assert live.healthy == "Healthy"
    # First poll falls back to the since-boot ratio: (1000-810)/1000.
    assert live.cpu_percent == 19.0
    assert live.free_memory_percent == 25.0
    assert live.uptime_seconds == 86400
    assert live.firmware_version == "1.12.0"
    assert live.agent_version == "1.12.0"
    assert live.poe_budget_raw == 114
    assert live.ports_truncated is False
    assert set(live.ports) == {"1", "2", "3"}
    assert live.ports["1"].link_up is True
    assert live.ports["1"].link_speed_mbps == 2500
    assert live.ports["3"].link_up is False
    assert live.ports["3"].link_speed_mbps is None


def test_parse_missing_system_status_gives_none_fields() -> None:
    """Test a record without systemStatus yields None fields, not an error."""
    record = _switch_record()
    del record["systemStatus"]
    manager = _make_manager()
    manager.handle_refresh(_payload(switch_record=record))

    live = manager.get_switch_live(_SWITCH_MAC)
    assert live is not None
    assert live.cpu_percent is None
    assert live.free_memory_percent is None
    assert live.firmware_version is None
    assert live.poe_budget_raw is None
    assert live.healthy == "Healthy"
    assert live.agent_version == "1.12.0"


def test_parse_missing_link_speed_on_down_port() -> None:
    """Test a down port without linkSpeed parses with speed None."""
    manager = _make_manager()
    manager.handle_refresh(_payload())

    live = manager.get_switch_live(_SWITCH_MAC)
    assert live is not None
    assert live.ports["3"].link_up is False
    assert live.ports["3"].link_speed_mbps is None


def test_parse_non_dict_values_ignored() -> None:
    """Test non-dict switchInfo shapes are ignored without exceptions."""
    manager = _make_manager()
    manager.handle_refresh(_payload())
    assert manager.get_switch_live(_SWITCH_MAC) is not None

    manager.handle_refresh({"networkConfig": {"apc": {"assets": {}}}})
    # No switchInfo at all: last good data retained (bounded, see below).
    assert manager.get_switch_live(_SWITCH_MAC) is not None

    bad_payload: dict[str, Any] = {
        "networkConfig": {
            "apc": {
                "assets": {
                    _SWITCH_MAC: {
                        "model": "fwsw-B",
                        "sysConfig": {"name": "Test Switch"},
                    }
                }
            }
        },
        "switchInfo": {"info": {_SWITCH_MAC: "not-a-dict", 1: {"mac": 2}}},
    }
    manager.handle_refresh(bad_payload)
    # Malformed info parses to nothing, so the retained data stays for now.
    assert manager.get_switch_live(_SWITCH_MAC) is not None


def test_parse_unsupported_switch_response_keeps_no_live_data() -> None:
    """Test an error-only switchInfo response stays graceful without live data."""
    manager = _make_manager()
    manager.handle_refresh(
        {
            "networkConfig": {
                "apc": {
                    "assets": {
                        _SWITCH_MAC: {
                            "model": "fwsw-B",
                            "sysConfig": {"name": "Test Switch"},
                        }
                    }
                }
            },
            "switchInfo": {"errors": [{"code": "UNSUPPORTED"}]},
        }
    )

    assert manager.get_switch_live(_SWITCH_MAC) is None


def test_parse_unknown_mac_ignored() -> None:
    """Test a switchInfo entry for an unconfigured MAC is ignored."""
    manager = _make_manager()
    manager.handle_refresh(_payload(extra_info={_UNKNOWN_MAC: _switch_record()}))

    assert manager.get_switch_live(_UNKNOWN_MAC) is None
    assert manager.get_switch_live(_SWITCH_MAC) is not None


def test_parse_ap_asset_gets_no_switch_live() -> None:
    """Test an AP asset never produces switch live data."""
    record = _switch_record()
    record["mac"] = _AP_MAC
    manager = _make_manager()
    manager.handle_refresh(
        _payload(
            switch_record=None,
            extra_info={_AP_MAC: record},
            include_ap_asset=True,
        )
    )

    assert manager.get_switch_live(_AP_MAC) is None
    assert manager.get_switch_live(_SWITCH_MAC) is None
    # The AP7 live surface still works independently.
    assert manager.get_access_point_live(_AP_MAC) is not None


def test_cpu_delta_second_poll_and_reboot_fallback() -> None:
    """Test CPU % uses the counter delta, with reboot fallback."""
    manager = _make_manager()
    manager.handle_refresh(_payload())
    assert manager.get_switch_live(_SWITCH_MAC) is not None
    first = manager.get_switch_live(_SWITCH_MAC)
    assert first is not None and first.cpu_percent == 19.0

    # Second poll: every counter up by 10 except idle up by 90.
    grown = _switch_record()
    assert isinstance(grown["systemStatus"], dict)
    grown["systemStatus"]["cpuUtil"] = _cpu_util(
        usr=110,
        nice=20,
        sys=60,
        iowait=30,
        irq=15,
        soft=15,
        steal=10,
        guest=10,
        idle=900,
    )
    manager.handle_refresh(_payload(switch_record=grown))
    second = manager.get_switch_live(_SWITCH_MAC)
    assert second is not None
    # Busy counters up by 80 total, idle up by 90: 100 * 80 / 170.
    assert second.cpu_percent == 47.1

    # Reboot: counters went down, so the since-boot ratio is used instead.
    rebooted = _switch_record()
    assert isinstance(rebooted["systemStatus"], dict)
    rebooted["systemStatus"]["cpuUtil"] = _cpu_util(
        usr=10,
        nice=0,
        sys=5,
        iowait=5,
        irq=0,
        soft=0,
        steal=0,
        guest=0,
        idle=80,
    )
    manager.handle_refresh(_payload(switch_record=rebooted))
    third = manager.get_switch_live(_SWITCH_MAC)
    assert third is not None
    assert third.cpu_percent == 20.0


def test_cpu_small_counters_delta_and_hold() -> None:
    """Test the (100,80)/(150,110)/(150,110) sequence yields 20%/40%/40%."""
    manager = _make_manager()
    first_record = _switch_record()
    assert isinstance(first_record["systemStatus"], dict)
    first_record["systemStatus"]["cpuUtil"] = _cpu_util(
        usr=10,
        nice=0,
        sys=5,
        iowait=5,
        irq=0,
        soft=0,
        steal=0,
        guest=0,
        idle=80,
    )
    manager.handle_refresh(_payload(switch_record=first_record))
    first = manager.get_switch_live(_SWITCH_MAC)
    assert first is not None and first.cpu_percent == 20.0

    grown_record = _switch_record()
    assert isinstance(grown_record["systemStatus"], dict)
    grown_record["systemStatus"]["cpuUtil"] = _cpu_util(
        usr=20,
        nice=5,
        sys=10,
        iowait=5,
        irq=0,
        soft=0,
        steal=0,
        guest=0,
        idle=110,
    )
    manager.handle_refresh(_payload(switch_record=grown_record))
    second = manager.get_switch_live(_SWITCH_MAC)
    assert second is not None
    # Total 100->150, idle 80->110: 100 * (50-30) / 50.
    assert second.cpu_percent == 40.0

    manager.handle_refresh(_payload(switch_record=grown_record))
    third = manager.get_switch_live(_SWITCH_MAC)
    assert third is not None and third.cpu_percent == 40.0


def test_cpu_zero_sum_is_none() -> None:
    """Test all-zero cpuUtil counters yield None instead of dividing by zero."""
    record = _switch_record()
    assert isinstance(record["systemStatus"], dict)
    record["systemStatus"]["cpuUtil"] = _cpu_util(
        usr=0, nice=0, sys=0, iowait=0, irq=0, soft=0, steal=0, guest=0, idle=0
    )
    manager = _make_manager()
    manager.handle_refresh(_payload(switch_record=record))

    live = manager.get_switch_live(_SWITCH_MAC)
    assert live is not None
    assert live.cpu_percent is None


def test_cpu_zero_percent_holds_on_identical_counters() -> None:
    """Test an idle switch holds 0% instead of going unknown."""
    record = _switch_record()
    assert isinstance(record["systemStatus"], dict)
    record["systemStatus"]["cpuUtil"] = _cpu_util(
        usr=0,
        nice=0,
        sys=0,
        iowait=0,
        irq=0,
        soft=0,
        steal=0,
        guest=0,
        idle=100,
    )
    manager = _make_manager()
    manager.handle_refresh(_payload(switch_record=record))
    first = manager.get_switch_live(_SWITCH_MAC)
    assert first is not None and first.cpu_percent == 0.0

    manager.handle_refresh(_payload(switch_record=record))
    second = manager.get_switch_live(_SWITCH_MAC)
    assert second is not None and second.cpu_percent == 0.0


def test_cpu_invalid_sample_yields_none_without_overwriting_memory() -> None:
    """Test a malformed sample yields None while the baseline survives."""
    manager = _make_manager()
    manager.handle_refresh(_payload())
    first = manager.get_switch_live(_SWITCH_MAC)
    assert first is not None and first.cpu_percent == 19.0

    invalid = _switch_record()
    assert isinstance(invalid["systemStatus"], dict)
    invalid["systemStatus"]["cpuUtil"] = {"usr": 110, "idle": 900}
    manager.handle_refresh(_payload(switch_record=invalid))
    second = manager.get_switch_live(_SWITCH_MAC)
    assert second is not None and second.cpu_percent is None

    # The valid baseline survives: identical valid counters hold the last %.
    manager.handle_refresh(_payload())
    third = manager.get_switch_live(_SWITCH_MAC)
    assert third is not None and third.cpu_percent == 19.0


def test_cpu_fractional_counter_is_rejected() -> None:
    """Test a fractional cpuUtil counter yields None instead of truncating."""
    record = _switch_record()
    assert isinstance(record["systemStatus"], dict)
    counters = _cpu_util()
    counters["usr"] = 100.5
    record["systemStatus"]["cpuUtil"] = counters
    manager = _make_manager()
    manager.handle_refresh(_payload(switch_record=record))

    live = manager.get_switch_live(_SWITCH_MAC)
    assert live is not None
    assert live.cpu_percent is None


def test_memory_percent_and_zero_total() -> None:
    """Test free memory % and the zero-total guard."""
    manager = _make_manager()
    manager.handle_refresh(_payload())
    live = manager.get_switch_live(_SWITCH_MAC)
    assert live is not None
    assert live.free_memory_percent == 25.0

    record = _switch_record()
    assert isinstance(record["systemStatus"], dict)
    assert isinstance(record["systemStatus"]["memUtil"], dict)
    record["systemStatus"]["memUtil"]["total"] = 0
    manager.handle_refresh(_payload(switch_record=record))
    live = manager.get_switch_live(_SWITCH_MAC)
    assert live is not None
    assert live.free_memory_percent is None


def test_late_appearing_switch_gets_live_data() -> None:
    """Test a switch absent from the first poll appears on a later poll."""
    manager = _make_manager()
    manager.handle_refresh(_payload(switch_record=None))
    assert manager.get_switch_live(_SWITCH_MAC) is None

    manager.handle_refresh(_payload())
    live = manager.get_switch_live(_SWITCH_MAC)
    assert live is not None
    assert live.healthy == "Healthy"


def test_cpu_identical_counters_hold_last_percent() -> None:
    """Test unchanged cpuUtil counters hold the last % instead of None."""
    manager = _make_manager()
    manager.handle_refresh(_payload())
    first = manager.get_switch_live(_SWITCH_MAC)
    assert first is not None and first.cpu_percent == 19.0

    grown = _switch_record()
    assert isinstance(grown["systemStatus"], dict)
    grown["systemStatus"]["cpuUtil"] = _cpu_util(
        usr=110,
        nice=20,
        sys=60,
        iowait=30,
        irq=15,
        soft=15,
        steal=10,
        guest=10,
        idle=900,
    )
    manager.handle_refresh(_payload(switch_record=grown))
    second = manager.get_switch_live(_SWITCH_MAC)
    assert second is not None
    assert second.cpu_percent == 47.1

    # Same counters again: the switch has not refreshed them, so hold.
    manager.handle_refresh(_payload(switch_record=grown))
    third = manager.get_switch_live(_SWITCH_MAC)
    assert third is not None
    assert third.cpu_percent == 47.1


def test_cpu_identical_counters_after_drop_use_since_boot() -> None:
    """Test a dropped switch clears the held % and starts fresh."""
    manager = _make_manager()
    manager.handle_refresh(_payload())

    grown = _switch_record()
    assert isinstance(grown["systemStatus"], dict)
    grown["systemStatus"]["cpuUtil"] = _cpu_util(
        usr=110,
        nice=20,
        sys=60,
        iowait=30,
        irq=15,
        soft=15,
        steal=10,
        guest=10,
        idle=900,
    )
    manager.handle_refresh(_payload(switch_record=grown))
    assert manager.get_switch_live(_SWITCH_MAC) is not None

    payload_no_switch: dict[str, Any] = {
        "networkConfig": {
            "apc": {
                "assets": {
                    _SWITCH_MAC: {
                        "model": "fwsw-B",
                        "sysConfig": {"name": "Test Switch"},
                    }
                }
            }
        }
    }
    manager.handle_refresh(payload_no_switch)
    manager.handle_refresh(payload_no_switch)
    manager.handle_refresh(payload_no_switch)
    assert manager.get_switch_live(_SWITCH_MAC) is None

    # Returning with the same counters as before the drop: no held value
    # survives, so the since-boot ratio is used, not the held 47.1.
    manager.handle_refresh(_payload(switch_record=grown))
    live = manager.get_switch_live(_SWITCH_MAC)
    assert live is not None
    assert live.cpu_percent == 23.1


def test_cpu_advanced_counters_after_drop_use_since_boot() -> None:
    """Test a returning switch with advanced counters starts fresh."""
    manager = _make_manager()
    manager.handle_refresh(_payload())

    grown = _switch_record()
    assert isinstance(grown["systemStatus"], dict)
    grown["systemStatus"]["cpuUtil"] = _cpu_util(
        usr=110,
        nice=20,
        sys=60,
        iowait=30,
        irq=15,
        soft=15,
        steal=10,
        guest=10,
        idle=900,
    )
    manager.handle_refresh(_payload(switch_record=grown))
    assert manager.get_switch_live(_SWITCH_MAC) is not None

    payload_no_switch: dict[str, Any] = {
        "networkConfig": {
            "apc": {
                "assets": {
                    _SWITCH_MAC: {
                        "model": "fwsw-B",
                        "sysConfig": {"name": "Test Switch"},
                    }
                }
            }
        }
    }
    manager.handle_refresh(payload_no_switch)
    manager.handle_refresh(payload_no_switch)
    manager.handle_refresh(payload_no_switch)
    assert manager.get_switch_live(_SWITCH_MAC) is None

    # Returning with advanced counters: the stale baseline was pruned, so
    # the since-boot ratio is used, not a delta against the old counters.
    advanced = _switch_record()
    assert isinstance(advanced["systemStatus"], dict)
    advanced["systemStatus"]["cpuUtil"] = _cpu_util(
        usr=130,
        nice=30,
        sys=70,
        iowait=40,
        irq=25,
        soft=25,
        steal=20,
        guest=20,
        idle=990,
    )
    manager.handle_refresh(_payload(switch_record=advanced))
    live = manager.get_switch_live(_SWITCH_MAC)
    assert live is not None
    assert live.cpu_percent == 26.7


def test_two_interleaved_switches_track_cpu_independently() -> None:
    """Test two switches keep independent CPU baselines and held values."""
    second_record = _switch_record()
    second_record["mac"] = _SWITCH_TWO_MAC
    manager = _make_manager()
    manager.handle_refresh(
        _payload(switch_record=None, second_switch_record=second_record)
    )

    first = manager.get_switch_live(_SWITCH_MAC)
    assert first is None
    second = manager.get_switch_live(_SWITCH_TWO_MAC)
    assert second is not None and second.cpu_percent == 19.0

    grown = _switch_record()
    grown["mac"] = _SWITCH_TWO_MAC
    assert isinstance(grown["systemStatus"], dict)
    grown["systemStatus"]["cpuUtil"] = _cpu_util(
        usr=110,
        nice=20,
        sys=60,
        iowait=30,
        irq=15,
        soft=15,
        steal=10,
        guest=10,
        idle=900,
    )
    manager.handle_refresh(
        _payload(
            switch_record=_switch_record(),
            second_switch_record=grown,
        )
    )
    first = manager.get_switch_live(_SWITCH_MAC)
    assert first is not None and first.cpu_percent == 19.0
    second = manager.get_switch_live(_SWITCH_TWO_MAC)
    assert second is not None and second.cpu_percent == 47.1


def test_partial_replacement_prunes_absent_switch_cpu_memory() -> None:
    """Test a nonempty set replaces the cache and prunes the absent switch."""
    second_record = _switch_record()
    second_record["mac"] = _SWITCH_TWO_MAC
    manager = _make_manager()
    manager.handle_refresh(
        _payload(
            switch_record=_switch_record(),
            second_switch_record=second_record,
        )
    )
    assert manager.get_switch_live(_SWITCH_MAC) is not None
    assert manager.get_switch_live(_SWITCH_TWO_MAC) is not None

    # A nonempty set with only the first switch replaces the cache at once.
    # The absent switch loses both its CPU baseline and held percentage.
    grown = _switch_record()
    assert isinstance(grown["systemStatus"], dict)
    grown["systemStatus"]["cpuUtil"] = _cpu_util(
        usr=110,
        nice=20,
        sys=60,
        iowait=30,
        irq=15,
        soft=15,
        steal=10,
        guest=10,
        idle=900,
    )
    manager.handle_refresh(_payload(switch_record=grown))
    assert manager.get_switch_live(_SWITCH_MAC) is not None
    assert manager.get_switch_live(_SWITCH_TWO_MAC) is None
    assert manager._prev_switch_cpu_counters.get(_SWITCH_TWO_MAC) is None
    assert manager._last_switch_cpu_percent.get(_SWITCH_TWO_MAC) is None

    # Returning with the same counters as before starts fresh from since-boot.
    manager.handle_refresh(
        _payload(
            switch_record=grown,
            second_switch_record=second_record,
        )
    )
    live = manager.get_switch_live(_SWITCH_TWO_MAC)
    assert live is not None and live.cpu_percent == 19.0


def test_missing_switch_info_retained_then_dropped() -> None:
    """Test missing switchInfo keeps data for 2 polls, then drops it."""
    manager = _make_manager()
    manager.handle_refresh(_payload())
    assert manager.get_switch_live(_SWITCH_MAC) is not None

    payload_no_switch: dict[str, Any] = {
        "networkConfig": {
            "apc": {
                "assets": {
                    _SWITCH_MAC: {
                        "model": "fwsw-B",
                        "sysConfig": {"name": "Test Switch"},
                    }
                }
            }
        }
    }
    manager.handle_refresh(payload_no_switch)
    assert manager.get_switch_live(_SWITCH_MAC) is not None
    manager.handle_refresh(payload_no_switch)
    assert manager.get_switch_live(_SWITCH_MAC) is not None
    manager.handle_refresh(payload_no_switch)
    assert manager.get_switch_live(_SWITCH_MAC) is None
    # Both CPU maps are cleared with the cache.
    assert manager._prev_switch_cpu_counters == {}
    assert manager._last_switch_cpu_percent == {}


def test_missing_switch_info_fresh_return_starts_clean() -> None:
    """Test data returning after expiry computes the since-boot ratio."""
    manager = _make_manager()
    manager.handle_refresh(_payload())
    assert manager.get_switch_live(_SWITCH_MAC) is not None

    payload_no_switch: dict[str, Any] = {
        "networkConfig": {
            "apc": {
                "assets": {
                    _SWITCH_MAC: {
                        "model": "fwsw-B",
                        "sysConfig": {"name": "Test Switch"},
                    }
                }
            }
        }
    }
    manager.handle_refresh(payload_no_switch)
    manager.handle_refresh(payload_no_switch)
    manager.handle_refresh(payload_no_switch)
    assert manager.get_switch_live(_SWITCH_MAC) is None

    manager.handle_refresh(_payload())
    live = manager.get_switch_live(_SWITCH_MAC)
    assert live is not None and live.cpu_percent == 19.0


def test_live_port_labels_and_duplicates() -> None:
    """Test live ports keep distinct labels and the first duplicate wins."""
    record = _switch_record()
    assert isinstance(record["ports"], list)
    record["ports"] = [
        {"port": 1, "linkUp": True, "linkSpeed": 2500},
        {"port": " 2 ", "linkUp": False},
        {"port": "2", "linkUp": True, "linkSpeed": 100},
        {"port": "sfp+", "linkUp": True, "linkSpeed": 10000},
        {"port": True, "linkUp": True},
        "not-a-dict",
    ]
    manager = _make_manager()
    manager.handle_refresh(_payload(switch_record=record))

    live = manager.get_switch_live(_SWITCH_MAC)
    assert live is not None
    assert set(live.ports) == {"1", "2", "sfp+"}
    assert live.ports["1"].link_speed_mbps == 2500
    assert live.ports["2"].link_up is False
    assert live.ports["2"].link_speed_mbps is None
    assert live.ports_truncated is False


def test_live_overlong_port_key_skipped_and_flagged() -> None:
    """Test an overlong live port key is skipped and flags the record."""
    record = _switch_record()
    assert isinstance(record["ports"], list)
    record["ports"] = [
        {"port": "1", "linkUp": True, "linkSpeed": 2500},
        {"port": "1" * 129, "linkUp": True, "linkSpeed": 1000},
    ]
    manager = _make_manager()
    manager.handle_refresh(_payload(switch_record=record))

    live = manager.get_switch_live(_SWITCH_MAC)
    assert live is not None
    assert set(live.ports) == {"1"}
    assert live.ports_truncated is True


def test_topology_uplink_and_wired_attachment_parsing() -> None:
    """Test the tree parses into one uplink and one wired attachment."""
    tree = [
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
                    "children": [
                        {
                            "type": "device",
                            "connectionType": "wired",
                            "mac": _HOST_MAC,
                            "parent_port": "2",
                        },
                        {
                            "type": "device",
                            "connectionType": "wired",
                            "mac": _UPLINK_HOST_MAC,
                            # Same port as the switch uplink: not a host.
                            "parent_port": "1",
                        },
                    ],
                }
            ],
        }
    ]
    payload = _payload()
    payload["switchTopology"] = {"info": {"tree": tree}}
    manager = _make_manager()
    manager.handle_refresh(payload)

    uplink = manager.get_switch_uplink(_SWITCH_MAC)
    assert uplink is not None
    assert uplink.asset_id == _SWITCH_MAC
    assert uplink.switch_mac == _SWITCH_MAC
    assert uplink.uplink_port == 1
    assert uplink.upstream_type == "firewalla"
    assert uplink.upstream_mac == _BOX_MAC
    assert uplink.upstream_name == "Firewalla"
    assert uplink.upstream_port == 48

    attachment = manager.get_wired_attachment(_HOST_MAC)
    assert attachment is not None
    assert attachment.host_mac == _HOST_MAC
    assert attachment.switch_mac == _SWITCH_MAC
    assert attachment.switch_asset_id == _SWITCH_MAC
    assert attachment.switch_port == 2
    # The uplink host is excluded: its port matches the switch child port.
    assert manager.get_wired_attachment(_UPLINK_HOST_MAC) is None
    assert manager.get_switch_uplink(_UNKNOWN_MAC) is None


def test_topology_prefers_configured_asset_name() -> None:
    """Test uplink parents resolve the configured asset name first."""
    tree = [
        {
            "type": "switch",
            "mac": _SWITCH_MAC,
            "name": "Tree Switch",
            "child_port": "2",
            "parent_port": "1",
            "children": [
                {
                    "type": "device",
                    "connectionType": "wired",
                    "mac": _HOST_MAC,
                    "parent_port": "3",
                }
            ],
        }
    ]
    payload = _payload()
    payload["switchTopology"] = {"info": {"tree": tree}}
    payload["networkConfig"]["apc"]["assets"][_SWITCH_MAC]["sysConfig"]["name"] = (
        "Configured Switch"
    )
    manager = _make_manager()
    manager.handle_refresh(payload)

    attachment = manager.get_wired_attachment(_HOST_MAC)
    assert attachment is not None
    assert attachment.switch_name == "Configured Switch"


def test_normalize_topology_port() -> None:
    """Test topology port normalization for digits, labels and blanks."""
    assert normalize_topology_port("48") == 48
    assert normalize_topology_port(" 7 ") == 7
    assert normalize_topology_port(3) == 3
    assert normalize_topology_port("sfp+") == "sfp+"
    assert normalize_topology_port("") is None
    assert normalize_topology_port("   ") is None
    assert normalize_topology_port(None) is None
    assert normalize_topology_port(True) is None
    assert normalize_topology_port(-1) is None


def test_normalize_topology_port_rejects_overlong_digits() -> None:
    """Test overlong digit ports read as absent instead of raising."""
    assert normalize_topology_port("1" * 11) is None
    assert normalize_topology_port("1" * 4301) is None
    assert normalize_topology_port(10**11) is None
    assert normalize_topology_port(10**5000) is None
    assert _raw_port_str("1" * 11) is None
    assert _raw_port_str("1" * 4301) is None
    assert _raw_port_str(10**11) is None
    assert _raw_port_str(10**5000) is None
    assert _raw_port_str(-1) is None
    # Non-digit labels still pass through; the entity bounds them.
    assert normalize_topology_port("s" * 200) == "s" * 200


def test_topology_survives_switch_info_grace_with_non_mac_asset_id() -> None:
    """Test uplinks resolve through the grace window for non-MAC asset IDs.

    The switch is keyed by a non-MAC asset ID while its live record carries
    the MAC. When switchInfo drops out transiently, the retained live MAC
    re-seeds the lookup so the topology tree keeps resolving.
    """
    asset_id = "asset-sw-9"
    tree = [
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
                    "children": [
                        {
                            "type": "device",
                            "connectionType": "wired",
                            "mac": _HOST_MAC,
                            "parent_port": "2",
                        }
                    ],
                }
            ],
        }
    ]

    def _refresh_payload(*, with_switch_info: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "networkConfig": {
                "apc": {
                    "assets": {
                        asset_id: {
                            "model": "fwsw-B",
                            "sysConfig": {"name": "Non-MAC Switch"},
                        }
                    }
                }
            },
            "switchTopology": {"info": {"tree": tree}},
        }
        if with_switch_info:
            record = _switch_record()
            record["mac"] = _SWITCH_MAC
            payload["switchInfo"] = {"info": {asset_id: record}, "errors": []}
        return payload

    manager = _make_manager()
    manager.handle_refresh(_refresh_payload(with_switch_info=True))
    assert manager.get_switch_live(asset_id) is not None
    uplink = manager.get_switch_uplink(asset_id)
    assert uplink is not None and uplink.uplink_port == 1
    attachment = manager.get_wired_attachment(_HOST_MAC)
    assert attachment is not None and attachment.switch_asset_id == asset_id

    # Misses 1 and 2 keep the retained live MAC in the lookup.
    manager.handle_refresh(_refresh_payload(with_switch_info=False))
    assert manager.get_switch_live(asset_id) is not None
    uplink = manager.get_switch_uplink(asset_id)
    assert uplink is not None and uplink.uplink_port == 1
    attachment = manager.get_wired_attachment(_HOST_MAC)
    assert attachment is not None and attachment.switch_asset_id == asset_id
    manager.handle_refresh(_refresh_payload(with_switch_info=False))
    assert manager.get_switch_live(asset_id) is not None
    assert manager.get_switch_uplink(asset_id) is not None
    attachment = manager.get_wired_attachment(_HOST_MAC)
    assert attachment is not None and attachment.switch_asset_id == asset_id

    # The third miss expires the cache: the uplink drops, and the
    # attachment loses its asset resolution while keeping the switch MAC.
    manager.handle_refresh(_refresh_payload(with_switch_info=False))
    assert manager.get_switch_live(asset_id) is None
    assert manager.get_switch_uplink(asset_id) is None
    attachment = manager.get_wired_attachment(_HOST_MAC)
    assert attachment is not None
    assert attachment.switch_asset_id is None


def test_live_zero_padded_keys_canonicalize_before_dedup() -> None:
    """Test live "01" wins over a later "1" on the canonical port."""
    record = _switch_record()
    assert isinstance(record["ports"], list)
    record["ports"] = [
        {"port": "01", "linkUp": True, "linkSpeed": 2500},
        {"port": "1", "linkUp": False, "linkSpeed": 100},
    ]
    payload = _payload(switch_record=record)
    assert isinstance(payload["networkConfig"], dict)
    payload["networkConfig"]["apc"]["assets"][_SWITCH_MAC]["switchSysConfig"] = {
        "portSettings": {"1": {"pvid": 10, "untagged": [10], "tagged": []}}
    }
    manager = _make_manager()
    manager.handle_refresh(payload)

    live = manager.get_switch_live(_SWITCH_MAC)
    assert live is not None
    assert set(live.ports) == {"1"}
    assert live.ports["1"].link_up is True
    assert live.ports["1"].link_speed_mbps == 2500
