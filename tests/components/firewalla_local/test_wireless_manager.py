"""Tests for FirewallaWirelessManager AP7 live, health, and staInfo parsing."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import cast
from unittest.mock import Mock

from custom_components.firewalla_local.api import FirewallaApiClient
from custom_components.firewalla_local.coordinator import (
    FirewallaConfigEntry,
    FirewallaDataUpdateCoordinator,
)
from custom_components.firewalla_local.managers.wireless_manager import (
    FirewallaWirelessManager,
)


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


def test_parse_three_band_and_two_band_aps_with_tx_power_object_and_string() -> None:
    """Test 3-band and 2-band APs, txPower object vs string, and live AP fields."""
    manager = _make_manager()
    payload: dict[str, object] = {
        "networkConfig": {
            "apc": {
                "assets": {
                    "ap-uid-1": {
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
                    },
                    "02:00:00:00:02:01": {
                        "model": "fwap-C",
                        "sysConfig": {
                            "name": "Office AP",
                            "channel": {"2g": "11", "5g": "149"},
                            "txPower": "auto",
                        },
                    },
                }
            }
        },
        "assets": {
            "ap-uid-1": {
                "mac": "02:00:00:00:01:01",
                "version": "1.2.3",
                "healthy": "Healthy",
                "healthySince": 1700000100,
                "cpu": 30.04,
                "freeMem": 0.4248,
                "ts": 1700003642,
                "sysUptime": 3600,
                "backhaulState": "wired",
                "activeUplink": "eth1.32",
                "eths": {
                    "eth0": {"connected": False},
                    "eth1": {"connected": True, "linkSpeed": 2500, "linkState": "up"},
                },
                "latencyToController": 1.214,
                "upstreamRSSIs": [],
                "upstreamRxRates": [],
                "upstreamTxRates": [],
                "channelUtilization": {"2g": 67, "5g": 77, "6g": 100},
                "wifis": {
                    "wifi0": {"band": "2g", "temp": 42},
                    "wifi1": {"band": "5g", "temp": 46},
                    "wifi2": {"band": "6g", "temp": 49},
                },
                "aps": {
                    "ath0": {
                        "ssid": "TestGuest",
                        "channel": 6,
                        "band": "2g",
                        "width": 20,
                        "intf": "ath0",
                        "txBytes": 0,
                        "rxBytes": 0,
                        "txPower": 10,
                    },
                    "ath01": {
                        "ssid": "TestNet",
                        "channel": 1,
                        "band": "2g",
                        "width": 40,
                        "intf": "ath01",
                        "txBytes": 1200,
                        "rxBytes": 800,
                        "txPower": 12,
                    },
                    "ath1": {
                        "ssid": "TestNet",
                        "channel": 36,
                        "band": "5g",
                        "width": 80,
                        "intf": "ath1",
                        "txBytes": 0,
                        "rxBytes": 0,
                        "txPower": 16,
                    },
                    "ath2": {
                        "ssid": "TestNet",
                        "channel": 5,
                        "band": "6g",
                        "width": 160,
                        "intf": "ath2",
                        "txBytes": 5000,
                        "rxBytes": 7000,
                        "txPower": 20,
                    },
                },
            },
            "02:00:00:00:02:01": {
                "mac": "02:00:00:00:02:01",
                "version": "1.2.2",
                "healthy": "Degraded",
                "healthySince": 1700000200,
                "cpu": 18,
                "freeMem": 0.5,
                "ts": 1700003600,
                "sysUptime": 1800,
                "backhaulState": "wireless",
                "eths": {"eth0": {"connected": False}},
                "latencyToController": 4.5,
                "upstreamRSSIs": [-58],
                "upstreamRxRates": [866],
                "upstreamTxRates": [780],
                "channelUtilization": {"2g": 25, "5g": 40},
                "wifis": {
                    "wifi0": {"band": "2g", "temp": 39},
                    "wifi1": {"band": "5g", "temp": 43},
                },
                "aps": {
                    "ath0": {
                        "ssid": "TestNet",
                        "channel": 11,
                        "band": "2g",
                        "width": 20,
                        "intf": "ath0",
                        "txBytes": 300,
                        "rxBytes": 400,
                        "txPower": 14,
                    },
                    "ath1": {
                        "ssid": "TestNet",
                        "channel": 149,
                        "band": "5g",
                        "width": 80,
                        "intf": "ath1",
                        "txBytes": 1000,
                        "rxBytes": 2000,
                        "txPower": 18,
                    },
                },
            },
        },
        "hosts": [
            {
                "mac": "02:00:00:00:AA:01",
                "staInfo": {
                    "assetUID": "ap-uid-1",
                    "band": "6g",
                    "channel": 5,
                    "ssid": "TestNet",
                    "rssi": -52,
                    "snr": 41,
                    "txRate": 1440,
                    "rxRate": 1200,
                },
            },
            {
                "mac": "02:00:00:00:AA:02",
                "staInfo": {
                    # Matches ap-uid-1 by its live MAC rather than key.
                    "assetUID": "02:00:00:00:01:01",
                    "band": "5g",
                    "ssid": "TestNet",
                    "rssi": -61,
                    # Optional keys (curTxRate, snr, txRate, etc.) absent.
                },
            },
            {
                "mac": "02:00:00:00:AA:03",
                "staInfo": {
                    # Lowercase MAC match against 02:00:00:00:02:01.
                    "assetUID": "02:00:00:00:02:01".lower(),
                    "band": "2g",
                    "channel": 11,
                    "ssid": "TestGuest",
                    "rssi": -68,
                    "snr": 24,
                    "txRate": 144,
                    "rxRate": 130,
                },
            },
        ],
    }

    manager.handle_refresh(payload)

    ap1 = manager.get_access_point("ap-uid-1")
    ap2 = manager.get_access_point("02:00:00:00:02:01")
    assert ap1 is not None
    assert ap2 is not None

    # txPower object vs string (D11)
    assert ap1.tx_power is None
    assert ap1.tx_power_by_band == {"2g": 12, "5g": 16, "6g": 20}
    assert ap1.channel_6g == "5"
    assert ap1.client_count == 2

    assert ap2.tx_power == "auto"
    assert ap2.tx_power_by_band == {}
    assert ap2.channel_6g is None
    assert ap2.client_count == 1

    # Live AP 1 (3-band, wired)
    live1 = manager.get_access_point_live("ap-uid-1")
    assert live1 is not None
    assert live1.bands == ("2g", "5g", "6g")
    # 2g picked ath01 (non-zero traffic) over ath0 (zero traffic); 5g fell back to ath1.
    assert live1.channel_by_band == {"2g": 1, "5g": 36, "6g": 5}
    assert live1.width_by_band == {"2g": 40, "5g": 80, "6g": 160}
    assert live1.tx_power_by_band == {"2g": 12, "5g": 16, "6g": 20}
    assert live1.temperature_by_band == {"2g": 42, "5g": 46, "6g": 49}
    assert live1.healthy == "Healthy"
    assert live1.healthy_since == 1700000100.0
    assert live1.cpu_percent == 30.04
    assert live1.free_memory_percent == 42.5
    # ts(1700003642) - sysUptime(3600) = 1700000042 -> nearest minute = 1700000040
    assert live1.boot_time == datetime.fromtimestamp(1700000040, tz=UTC)
    assert live1.firmware_version == "1.2.3"
    assert live1.backhaul_state == "wired"
    assert live1.uplink_speed_mbps == 2500
    assert live1.latency_ms == 1.214
    assert live1.upstream_rssis == ()
    assert live1.upstream_rx_rates == ()
    assert live1.upstream_tx_rates == ()

    # Live AP 2 (2-band, mesh)
    live2 = manager.get_access_point_live("02:00:00:00:02:01")
    assert live2 is not None
    assert live2.bands == ("2g", "5g")
    assert isinstance(live2.cpu_percent, float)
    assert live2.cpu_percent == 18.0
    assert live2.uplink_speed_mbps is None
    assert live2.upstream_rssis == (-58,)
    assert live2.upstream_rx_rates == (866,)
    assert live2.upstream_tx_rates == (780,)

    # Status projection
    status1 = manager.build_ap_status("ap-uid-1")
    assert status1 is not None
    assert status1.channel_6g == "5"
    assert status1.tx_power_by_band == {"2g": 12, "5g": 16, "6g": 20}
    assert status1.channel_width_by_band == {"2g": 40, "5g": 80, "6g": 160}
    assert status1.firmware_version == "1.2.3"
    assert status1.backhaul_state == "wired"
    assert status1.upstream_rssi == ()
    assert status1.upstream_rx_rate == ()
    assert status1.upstream_tx_rate == ()
    assert status1.client_count == 2

    # Per-band and per-SSID aggregations across both APs
    assert manager.get_ap_band_client_count("ap-uid-1", "6g") == 1
    assert manager.get_ap_band_client_count("ap-uid-1", "5g") == 1
    assert manager.get_ap_band_client_count("ap-uid-1", "2g") == 0
    assert manager.get_ssid_client_count("TestNet") == 2
    assert manager.get_ssid_client_count("TestGuest") == 1
    # Per-band SSID traffic sums across both APs.
    assert manager.get_ssid_band_tx_bytes("TestNet", "2g") == 1500
    assert manager.get_ssid_band_rx_bytes("TestNet", "2g") == 1200
    assert manager.get_ssid_band_tx_bytes("TestNet", "5g") == 1000
    assert manager.get_ssid_band_rx_bytes("TestNet", "5g") == 2000
    assert manager.get_ssid_band_tx_bytes("TestNet", "6g") == 5000
    assert manager.get_ssid_band_rx_bytes("TestNet", "6g") == 7000
    assert manager.get_ssid_band_tx_bytes("TestGuest", "2g") == 0
    assert manager.get_ssid_band_rx_bytes("TestGuest", "2g") == 0
    assert manager.get_ssid_band_tx_bytes("TestGuest", "5g") is None
    assert manager.get_ssid_band_rx_bytes("TestGuest", "5g") is None

    # staInfo lookup with missing optional keys
    sta_partial = manager.get_sta_connection("02:00:00:00:AA:02")
    assert sta_partial is not None
    assert sta_partial.ap_asset_id == "ap-uid-1"
    assert sta_partial.ap_name == "Lab AP"
    assert sta_partial.band == "5g"
    assert sta_partial.channel is None
    assert sta_partial.rssi == -61
    assert sta_partial.snr is None
    assert sta_partial.tx_rate is None
    assert sta_partial.rx_rate is None


def test_stainfo_wins_over_switch_topology_for_ap_client_counts() -> None:
    """Test staInfo takes precedence over switchTopology when both are present."""
    manager = _make_manager()
    payload: dict[str, object] = {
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
                                "type": "ap",
                                "children": [
                                    {"mac": "02:00:00:00:AA:01", "type": "device"},
                                    {"mac": "02:00:00:00:AA:02", "type": "device"},
                                    {"mac": "02:00:00:00:AA:03", "type": "device"},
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
                "staInfo": {"assetUID": "02:00:00:00:01:01", "ssid": "TestNet"},
            }
        ],
    }

    manager.handle_refresh(payload)

    ap = manager.get_access_point("02:00:00:00:01:01")
    assert ap is not None
    assert ap.client_count == 1

    # Without any staInfo, the retained topology tree supplies the count.
    payload["hosts"] = []
    manager.handle_refresh(payload)
    ap = manager.get_access_point("02:00:00:00:01:01")
    assert ap is not None
    assert ap.client_count == 3

    # The last good tree survives two missing topology polls, then drops.
    payload_no_topology: dict[str, object] = {
        "networkConfig": payload["networkConfig"],
        "hosts": [],
    }
    manager.handle_refresh(payload_no_topology)
    manager.handle_refresh(payload_no_topology)
    ap = manager.get_access_point("02:00:00:00:01:01")
    assert ap is not None
    assert ap.client_count == 3
    manager.handle_refresh(payload_no_topology)
    ap = manager.get_access_point("02:00:00:00:01:01")
    assert ap is not None
    assert ap.client_count is None


def test_live_ap_matching_by_mac_when_key_differs_and_never_by_position() -> None:
    """Test live assets match by MAC and unmatched assets are ignored."""
    manager = _make_manager()
    payload: dict[str, object] = {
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
        "assets": {
            "unmatched-first": {
                "mac": "02:00:00:00:99:99",
                "healthy": "Unmatched",
            },
            "opaque-live-key": {
                "mac": "02-00-00-00-01-01",
                "healthy": "Healthy",
                "eths": {
                    "eth0": {"connected": True, "linkSpeed": 1000},
                },
            },
        },
    }

    manager.handle_refresh(payload)

    live = manager.get_access_point_live("02:00:00:00:01:01")
    assert live is not None
    assert live.healthy == "Healthy"
    assert live.uplink_speed_mbps == 1000
    assert len(manager.get_access_points_live()) == 1


def test_malformed_and_bool_values_return_none_without_raising() -> None:
    """Test bools, non-finite floats, and wrong types yield None safely."""
    manager = _make_manager()
    payload: dict[str, object] = {
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:01:01": {
                        "model": "fwap-D",
                        "sysConfig": {
                            "name": "Lab AP",
                            "channel": {"6g": 5},
                            "txPower": {"2g": True, "5g": "high", "6g": 18},
                        },
                    }
                }
            }
        },
        "assets": {
            "02:00:00:00:01:01": {
                "healthy": 123,
                "healthySince": True,
                "cpu": float("nan"),
                "freeMem": 2.5,
                "ts": "bad",
                "sysUptime": True,
                "version": "",
                "backhaulState": None,
                "activeUplink": "eth1.32",
                "eths": {
                    "eth1": {"connected": True, "linkSpeed": True},
                },
                "latencyToController": float("inf"),
                "upstreamRSSIs": ["bad"],
                "upstreamRxRates": "bad",
                "upstreamTxRates": [True],
                "channelUtilization": {"2g": True, "5g": 150, "6g": "bad"},
                "wifis": {
                    "wifi0": {"band": "2g", "temp": True},
                    "wifi1": "bad",
                },
                "aps": {
                    "ath0": {
                        "ssid": "TestNet",
                        "band": "2g",
                        "channel": True,
                        "width": "not-a-width",
                        "txPower": False,
                        "txBytes": True,
                        "rxBytes": -5,
                    }
                },
            }
        },
        "hosts": [
            "bad-host",
            {"mac": "02:00:00:00:AA:01", "staInfo": "bad"},
            {
                "mac": "02:00:00:00:AA:02",
                "staInfo": {
                    "assetUID": "02:00:00:00:01:01",
                    "band": 5,
                    "channel": True,
                    "rssi": "bad",
                    "snr": False,
                    "txRate": -1,
                    "rxRate": True,
                },
            },
        ],
    }

    manager.handle_refresh(payload)

    ap = manager.get_access_point("02:00:00:00:01:01")
    assert ap is not None
    assert ap.channel_6g is None
    assert ap.tx_power is None
    assert ap.tx_power_by_band == {"6g": 18}
    assert ap.client_count == 1

    live = manager.get_access_point_live("02:00:00:00:01:01")
    assert live is not None
    assert live.healthy is None
    assert live.healthy_since is None
    assert live.cpu_percent is None
    assert live.free_memory_percent is None
    assert live.boot_time is None
    assert live.firmware_version is None
    assert live.backhaul_state is None
    assert live.uplink_speed_mbps is None
    assert live.latency_ms is None
    assert live.upstream_rssis is None
    assert live.upstream_rx_rates is None
    assert live.upstream_tx_rates is None
    assert live.channel_by_band == {}
    assert live.width_by_band == {}
    assert live.tx_power_by_band == {}
    assert live.temperature_by_band == {}

    assert manager.get_ssid_band_tx_bytes("TestNet", "2g") is None
    assert manager.get_ssid_band_rx_bytes("TestNet", "2g") is None

    sta = manager.get_sta_connection("02:00:00:00:AA:02")
    assert sta is not None
    assert sta.band is None
    assert sta.channel is None
    assert sta.rssi is None
    assert sta.snr is None
    assert sta.tx_rate is None
    assert sta.rx_rate is None


def test_no_aps_returns_empty_views() -> None:
    """Test empty apc.assets leaves AP and live views empty."""
    manager = _make_manager()
    manager.handle_refresh({"networkConfig": {}, "assets": {"x": {}}, "hosts": []})

    assert manager.get_access_points() == ()
    assert manager.get_access_points_live() == ()
    assert manager.get_sta_connections() == ()
    assert manager.get_ssid_client_count("TestNet") is None
    assert manager.get_ssid_band_tx_bytes("TestNet", "2g") is None


def test_unmatched_stainfo_asset_uid_returns_none_not_zero() -> None:
    """Test staInfo with no matching AP assetUID yields None, not false 0."""
    manager = _make_manager()
    payload: dict[str, object] = {
        "networkConfig": {
            "apc": {
                "assets": {
                    "ap-1": {"model": "fwap-D", "sysConfig": {"name": "AP 1"}},
                    "ap-2": {"model": "fwap-D", "sysConfig": {"name": "AP 2"}},
                }
            }
        },
        "assets": {
            "ap-1": {"wifis": {"wifi0": {"band": "5g", "temp": 42}}},
            "ap-2": {"wifis": {"wifi0": {"band": "5g", "temp": 43}}},
        },
        "hosts": [
            {
                "mac": "02:00:00:00:AA:01",
                "staInfo": {
                    "assetUID": "unknown-ap-uid",
                    "band": "5g",
                    "ssid": "TestNet",
                },
            }
        ],
    }

    manager.handle_refresh(payload)
    ap1 = manager.get_access_point("ap-1")
    ap2 = manager.get_access_point("ap-2")
    assert ap1 is not None
    assert ap2 is not None
    assert ap1.client_count is None
    assert ap2.client_count is None
    assert manager.get_ap_band_client_count("ap-1", "5g") is None
    assert manager.get_ap_band_client_count("ap-2", "5g") is None

    # Once at least one staInfo matches an AP, another live AP gets 0.
    payload["hosts"].append(  # type: ignore[attr-defined]
        {
            "mac": "02:00:00:00:AA:02",
            "staInfo": {"assetUID": "ap-1", "band": "5g", "ssid": "TestNet"},
        }
    )
    manager.handle_refresh(payload)
    ap1 = manager.get_access_point("ap-1")
    ap2 = manager.get_access_point("ap-2")
    assert ap1 is not None
    assert ap2 is not None
    assert ap1.client_count == 1
    assert ap2.client_count == 0
    assert manager.get_ap_band_client_count("ap-1", "5g") == 1
    assert manager.get_ap_band_client_count("ap-2", "5g") == 0


def test_is_access_point_rules() -> None:
    """Test D2 access-point classification by model and live data, never name."""
    manager = _make_manager()
    payload: dict[str, object] = {
        "networkConfig": {
            "apc": {
                "assets": {
                    # AP model, even if named "Core Switch" and without live data.
                    "02:00:00:00:01:01": {
                        "model": "fwap-F",
                        "sysConfig": {"name": "Core Switch"},
                    },
                    # Switch model, even if named "Hall AP" and even if live existed.
                    "02:00:00:00:02:01": {
                        "model": "fwsw-B",
                        "sysConfig": {"name": "Hall AP"},
                    },
                    # Model-less with live data -> AP.
                    "02:00:00:00:03:01": {
                        "sysConfig": {"name": "Unknown With Live"},
                    },
                    # Model-less without live data -> not AP.
                    "02:00:00:00:04:01": {
                        "sysConfig": {"name": "Unknown Offline"},
                    },
                    # Unrecognized model without live data -> not AP.
                    "02:00:00:00:05:01": {
                        "model": "custom-other",
                        "sysConfig": {"name": "Other Offline"},
                    },
                }
            }
        },
        "assets": {
            "02:00:00:00:02:01": {"cpu": 12.0},
            "02:00:00:00:03:01": {"healthy": "Healthy"},
        },
    }

    manager.handle_refresh(payload)

    assert manager.is_access_point("02:00:00:00:01:01") is True
    assert manager.is_access_point("02:00:00:00:02:01") is False
    assert manager.is_access_point("02:00:00:00:03:01") is True
    assert manager.is_access_point("02:00:00:00:04:01") is False
    assert manager.is_access_point("02:00:00:00:05:01") is False
    assert manager.is_access_point("02:00:00:00:99:99") is False

    ap_fwap = manager.get_access_point("02:00:00:00:01:01")
    ap_fwsw = manager.get_access_point("02:00:00:00:02:01")
    ap_none = manager.get_access_point("02:00:00:00:04:01")
    assert ap_fwap is not None and ap_fwap.is_access_point(has_live=False) is True
    assert ap_fwsw is not None and ap_fwsw.is_access_point(has_live=True) is False
    assert ap_none is not None and ap_none.is_access_point(has_live=True) is True
    assert ap_none is not None and ap_none.is_access_point(has_live=False) is False


def test_client_counts_return_none_without_stainfo_even_when_ap_is_live() -> None:
    """Test band and SSID client counts return None when staInfo is absent."""
    manager = _make_manager()
    payload: dict[str, object] = {
        "networkConfig": {
            "apc": {
                "assets": {
                    "ap-1": {"model": "fwap-D", "sysConfig": {"name": "AP 1"}},
                },
                "profile": {
                    "ssid-uuid-1": {"ssid": "TestNet", "band": "2.4g+5g"},
                },
            }
        },
        "assets": {
            "ap-1": {
                "wifis": {"wifi0": {"band": "5g", "temp": 42}},
                "aps": {
                    "ath0": {
                        "ssid": "TestNet",
                        "band": "5g",
                        "txBytes": 100,
                        "rxBytes": 200,
                    }
                },
            }
        },
        "hosts": [
            {"mac": "02:00:00:00:AA:01"},
            {"mac": "02:00:00:00:AA:02", "staInfo": {}},
        ],
    }

    manager.handle_refresh(payload)
    assert manager.get_ap_band_client_count("ap-1", "5g") is None
    assert manager.get_ap_band_client_count("ap-1", "2g") is None
    assert manager.get_ssid_client_count("TestNet") is None
    # AP total client_count rules (D14) remain unchanged.
    ap1 = manager.get_access_point("ap-1")
    assert ap1 is not None
    assert ap1.client_count == 0

    # Once any host carries staInfo, unused bands/SSIDs report 0.
    payload["hosts"] = [
        {
            "mac": "02:00:00:00:AA:01",
            "staInfo": {"assetUID": "ap-1", "band": "5g", "ssid": "TestNet"},
        }
    ]
    manager.handle_refresh(payload)
    assert manager.get_ap_band_client_count("ap-1", "5g") == 1
    assert manager.get_ap_band_client_count("ap-1", "2g") == 0
    assert manager.get_ssid_client_count("TestNet") == 1
    assert manager.get_ssid_client_count("OtherNet") == 0


def test_malformed_topology_children_are_ignored() -> None:
    """Test malformed children lists neither raise nor yield connections."""
    manager = _make_manager()
    payload: dict[str, object] = {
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
                    {"type": "box", "children": "not-a-list"},
                    {
                        "type": "ap",
                        "mac": "02:00:00:00:01:01",
                        "children": None,
                    },
                ]
            }
        },
    }

    manager.handle_refresh(payload)

    assert manager.get_wireless_connections() == ()


def test_wireless_connections_survive_missing_topology_polls() -> None:
    """Retained topology keeps connections through failed polls, then drops."""
    manager = _make_manager()
    payload: dict[str, object] = {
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
                        "type": "box",
                        "children": [
                            {
                                "type": "ap",
                                "mac": "02:00:00:00:01:01",
                                "name": "Lab AP",
                                "children": [
                                    {
                                        "type": "device",
                                        "mac": "02:00:00:00:AA:01",
                                        "connectionType": "wireless",
                                        "ssid": "TestNet",
                                        "band": "5g",
                                        "rssi": -55,
                                    }
                                ],
                            }
                        ],
                    }
                ]
            }
        },
    }

    manager.handle_refresh(payload)
    connections = manager.get_wireless_connections()
    assert len(connections) == 1
    assert connections[0].mac == "02:00:00:00:AA:01"
    assert connections[0].ssid == "TestNet"

    payload_no_topology: dict[str, object] = {
        "networkConfig": payload["networkConfig"],
    }
    manager.handle_refresh(payload_no_topology)
    manager.handle_refresh(payload_no_topology)
    assert len(manager.get_wireless_connections()) == 1
    manager.handle_refresh(payload_no_topology)
    assert manager.get_wireless_connections() == ()


def test_global_sys_config_parses_controller_flags() -> None:
    """Test globalSysConfig parses controller-wide switch and Wi-Fi flags."""
    manager = _make_manager()
    manager.handle_refresh(
        {
            "networkConfig": {
                "apc": {
                    "globalSysConfig": {
                        "stp": {"enable": True, "protocol": "rstp"},
                        "stormControl": True,
                        "flowControl": False,
                        "lldpd": {"enabled": True},
                        "autoSteer": True,
                        "autoOptimizeWifi": {"enabled": False},
                        "useDfsChannels": True,
                    }
                }
            }
        }
    )

    config = manager.get_global_sys_config()

    assert config is not None
    assert config.stp_enabled is True
    assert config.stp_protocol == "rstp"
    assert config.storm_control is True
    assert config.flow_control is False
    assert config.lldp_enabled is True
    assert config.wifi_auto_steer is True
    assert config.wifi_auto_optimize is False
    assert config.wifi_dfs_channels is True


def test_global_sys_config_malformed_values_are_absent() -> None:
    """Test shared-policy coercion on controller flags and missing sections.

    The shared boolean policy accepts ``1``/``"true"`` as True; only values
    outside that policy are absent, and a missing apc section means no flags.
    """
    manager = _make_manager()
    manager.handle_refresh(
        {
            "networkConfig": {
                "apc": {
                    "globalSysConfig": {
                        "stp": {"enable": "yes", "protocol": 5},
                        "stormControl": 1,
                        "flowControl": "off",
                        "lldpd": "bad",
                        "autoSteer": None,
                        "autoOptimizeWifi": {"enabled": "true"},
                        "useDfsChannels": 0,
                    }
                }
            }
        }
    )

    config = manager.get_global_sys_config()

    assert config is not None
    assert config.stp_enabled is True
    assert config.stp_protocol is None
    assert config.storm_control is True
    assert config.flow_control is None
    assert config.lldp_enabled is None
    assert config.wifi_auto_steer is None
    assert config.wifi_auto_optimize is True
    assert config.wifi_dfs_channels is False

    manager.handle_refresh({"networkConfig": {}})
    assert manager.get_global_sys_config() is None


def test_switch_fields_and_port_settings_parsing() -> None:
    """Test switch config parses identity, firmware and VLAN port settings."""
    manager = _make_manager()
    payload: dict[str, object] = {
        "networkConfig": {
            "apc": {
                "assets": {
                    "asset-1": {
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
                                    "pvid": "20",
                                    "untagged": [1, True, "bad", 2.5],
                                    "tagged": [False, 10, 20],
                                },
                                "bad-port": {"pvid": 10, "untagged": [1], "tagged": []},
                                "-1": {"pvid": 1, "untagged": [], "tagged": []},
                                "3": "not-a-dict",
                                "4": {
                                    "pvid": True,
                                    "untagged": "not-a-list",
                                    "tagged": None,
                                },
                            }
                        },
                    }
                }
            }
        }
    }
    manager.handle_refresh(payload)

    (switch,) = manager.get_access_points()
    assert manager.is_switch("asset-1") is True
    assert manager.is_access_point("asset-1") is False
    assert switch.name == "Core Switch"
    assert switch.model == "FWSW-B"
    assert switch.firmware_version == "0.6.35"
    assert switch.ip_address == "192.0.2.2"
    assert [setting.port for setting in switch.port_settings] == [1, 2, 4]

    by_port = {setting.port: setting for setting in switch.port_settings}
    assert by_port[1].pvid == 10
    assert by_port[1].untagged == (10,)
    assert by_port[1].tagged == (20, 30)
    assert by_port[1].lan_uid == "lan-uuid-1"
    assert by_port[2].pvid == 20
    assert by_port[2].untagged == (1,)
    assert by_port[2].tagged == (10, 20)
    assert by_port[4].pvid is None
    assert by_port[4].untagged == ()
    assert by_port[4].tagged == ()
    assert by_port[4].lan_uid is None
    assert switch.ports_truncated is False


def test_switch_port_keys_canonicalize_digit_aliases() -> None:
    """Test zero-padded port keys merge with their canonical decimal key."""
    manager = _make_manager()
    manager.handle_refresh(
        {
            "networkConfig": {
                "apc": {
                    "assets": {
                        "asset-1": {
                            "model": "FWSW-B",
                            "sysConfig": {"name": "Core Switch"},
                            "switchSysConfig": {
                                "portSettings": {
                                    "01": {"pvid": 99, "untagged": [], "tagged": []},
                                    "1": {"pvid": 10, "untagged": [10], "tagged": []},
                                }
                            },
                        }
                    }
                }
            }
        }
    )

    (switch,) = manager.get_access_points()
    assert [setting.port for setting in switch.port_settings] == [1]
    assert switch.port_settings[0].pvid == 10


def test_switch_overlong_port_key_skips_and_flags_truncation() -> None:
    """Test an overlong configured port key is skipped and flagged."""
    manager = _make_manager()
    manager.handle_refresh(
        {
            "networkConfig": {
                "apc": {
                    "assets": {
                        "asset-1": {
                            "model": "FWSW-B",
                            "sysConfig": {"name": "Core Switch"},
                            "switchSysConfig": {
                                "portSettings": {
                                    "1": {"pvid": 10, "untagged": [10], "tagged": []},
                                    "1" * 129: {
                                        "pvid": 1,
                                        "untagged": [],
                                        "tagged": [],
                                    },
                                }
                            },
                        }
                    }
                }
            }
        }
    )

    (switch,) = manager.get_access_points()
    assert [setting.port for setting in switch.port_settings] == [1]
    assert switch.ports_truncated is True


def test_access_point_live_extensions_parse_telemetry() -> None:
    """Test live AP parsing for uplink MAC, loads, storage, dates and ports."""
    manager = _make_manager()
    payload: dict[str, object] = {
        "networkConfig": {
            "apc": {
                "assets": {
                    "ap-uid-1": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Lab AP"},
                    }
                }
            }
        },
        "assets": {
            "ap-uid-1": {
                "mac": "02:00:00:00:01:01",
                "activeUplink": "eth1.32",
                "lldp": {
                    "entries": [
                        {
                            "port": "eth0",
                            "chassis_id": "02:00:00:00:99:01",
                        },
                        {
                            "port": "eth1",
                            "chassis_id": "7C:10:C9:11:22:33",
                        },
                        {
                            "port": "eth1",
                            "chassis_id": "not-a-mac",
                        },
                    ]
                },
                "eths": {
                    "eth0": {
                        "connected": False,
                        "linkState": "down",
                        "linkSpeed": -1,
                    },
                    "eth1": {
                        "connected": True,
                        "linkState": "up",
                        "linkSpeed": 2500,
                        "txBytes": 1000,
                        "rxBytes": 2000,
                    },
                    "eth2": "bad",
                },
                "ecmConnCount": 7,
                "loadAvg": "0.10 0.20 0.30",
                "freeOverlayfs": 0.42,
                "imageLastUpdateTs": 1774285600000,
                "lastConfigApplyTs": "1774285600",
            }
        },
    }
    manager.handle_refresh(payload)

    live = manager.get_access_point_live("ap-uid-1")
    assert live is not None
    assert live.uplink_mac == "7c:10:c9:11:22:33"
    assert live.ecm_conn_count == 7
    assert live.load_1m == 0.10
    assert live.load_5m == 0.20
    assert live.load_15m == 0.30
    assert live.free_storage_percent == 42.0
    assert live.last_firmware_update == datetime.fromtimestamp(1774285600, tz=UTC)
    assert live.last_config_applied == datetime.fromtimestamp(1774285600, tz=UTC)
    assert set(live.ports) == {"eth0", "eth1"}
    eth0 = live.ports["eth0"]
    assert eth0.connected is False
    assert eth0.link_state == "down"
    assert eth0.link_speed_mbps is None
    assert eth0.tx_bytes is None
    eth1 = live.ports["eth1"]
    assert eth1.connected is True
    assert eth1.link_state == "up"
    assert eth1.link_speed_mbps == 2500
    assert eth1.tx_bytes == 1000
    assert eth1.rx_bytes == 2000


def test_access_point_live_extensions_reject_malformed_values() -> None:
    """Test live AP extension parsing rejects invalid telemetry without raising."""
    manager = _make_manager()
    manager.handle_refresh(
        {
            "networkConfig": {
                "apc": {
                    "assets": {
                        "ap-uid-1": {
                            "model": "fwap-D",
                            "sysConfig": {"name": "Lab AP"},
                        }
                    }
                }
            },
            "assets": {
                "ap-uid-1": {
                    "mac": "02:00:00:00:01:01",
                    "activeUplink": "eth9",
                    "lldp": {"entries": [{"port": "eth1", "chassis_id": "x"}]},
                    "ecmConnCount": -1,
                    "loadAvg": "bad data here",
                    "freeOverlayfs": 1.5,
                    "imageLastUpdateTs": 0,
                    "lastConfigApplyTs": "bad",
                    "eths": {"eth0": {"connected": "yes", "linkSpeed": 2.5}},
                }
            },
        }
    )

    live = manager.get_access_point_live("ap-uid-1")
    assert live is not None
    assert live.uplink_mac is None
    assert live.ecm_conn_count is None
    assert (live.load_1m, live.load_5m, live.load_15m) == (None, None, None)
    assert live.free_storage_percent is None
    assert live.last_firmware_update is None
    assert live.last_config_applied is None
    assert live.ports["eth0"].connected is True
    assert live.ports["eth0"].link_speed_mbps is None


def test_switch_oversized_digit_port_key_skipped_without_error() -> None:
    """Test a 4,301-digit port key is skipped instead of raising in int().

    Python refuses converting thousands of digits outright; the parser must
    skip the absurd key as unknown and keep the valid ports.
    """
    manager = _make_manager()
    manager.handle_refresh(
        {
            "networkConfig": {
                "apc": {
                    "assets": {
                        "asset-1": {
                            "model": "FWSW-B",
                            "sysConfig": {"name": "Core Switch"},
                            "switchSysConfig": {
                                "portSettings": {
                                    "4" * 4301: {
                                        "pvid": 10,
                                        "untagged": [],
                                        "tagged": [],
                                    },
                                    "1": {"pvid": 10, "untagged": [10], "tagged": []},
                                }
                            },
                        }
                    }
                }
            }
        }
    )

    (switch,) = manager.get_access_points()
    assert [setting.port for setting in switch.port_settings] == [1]


def test_switch_live_getter_is_singular() -> None:
    """Test live switch data exposes only the singular per-asset getter."""
    assert not hasattr(FirewallaWirelessManager, "get_switches_live")
    assert callable(FirewallaWirelessManager.get_switch_live)

    manager = _make_manager()
    manager.handle_refresh(
        {
            "networkConfig": {
                "apc": {
                    "assets": {
                        "asset-1": {
                            "model": "FWSW-B",
                            "sysConfig": {"name": "Core Switch"},
                        }
                    }
                }
            },
            "switchInfo": {
                "info": {
                    "asset-1": {
                        "mac": "02:00:00:00:02:01",
                        "healthy": "Healthy",
                    }
                }
            },
        }
    )

    live = manager.get_switch_live("asset-1")
    assert live is not None
    assert live.asset_id == "asset-1"
    assert live.healthy == "Healthy"
    assert manager.get_switch_live("asset-unknown") is None
