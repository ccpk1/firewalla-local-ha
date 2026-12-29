"""Tests for the best-effort runtime init payload redaction."""

from __future__ import annotations

import json

from custom_components.firewalla_local.helpers.init_payload_redaction import (
    redact_runtime_init_payload,
    redact_scalar,
)


def test_redact_top_level_sensitive_fields() -> None:
    """Test top-level sensitive fields are redacted."""
    payload = {
        "jwt": "eyJhbGciOiJSUzI1NiJ9.eyJpZCI6ImFiYyJ9.signature",
        "ddnsToken": "87f9e379-1e1b-4fed-8af8-f8e3034783ea",
        "btMac": "20:6D:31:FC:1C:56",
        "cpuid": "20:6D:31:01:5E:DF",
        "publicIp": "23.245.207.179",
        "ddns": "drl6jun7zg.d.firewalla.org",
        "localDomainSuffix": "int.ccpk.us",
        "license": "license-123",
        "groupName": "Firewalla",
        "model": "gold",
    }

    redacted = redact_runtime_init_payload(payload)

    assert redacted["jwt"] == "**REDACTED**"
    assert redacted["ddnsToken"] == "**REDACTED**"
    assert redacted["btMac"] == "**REDACTED_MAC_1**"
    assert redacted["cpuid"] == "**REDACTED_MAC_2**"
    assert redacted["publicIp"] == "**REDACTED**"
    assert redacted["ddns"] == "**REDACTED**"
    assert redacted["localDomainSuffix"] == "**REDACTED**"
    assert redacted["license"] == "**REDACTED**"
    # Non-sensitive fields are preserved.
    assert redacted["groupName"] == "Firewalla"
    assert redacted["model"] == "gold"


def test_redact_host_sensitive_fields() -> None:
    """Test host records redact identifying fields but keep structure."""
    payload = {
        "hosts": [
            {
                "mac": "0C:85:E1:B0:1D:1C",
                "ip": "192.168.202.226",
                "name": "kadens-phone",
                "bname": "FBISurvlanceVan",
                "dhcpName": "FBISurvlanceVan",
                "localDomain": "kadens-phone",
                "macVendor": "Apple, Inc.",
                "devId": "hosts:0C:85:E1:B0:1D:1C",
                "stale": False,
                "policy": {"monitor": True},
            }
        ]
    }

    redacted = redact_runtime_init_payload(payload)
    host = redacted["hosts"][0]

    assert host["mac"] == "**REDACTED_MAC_1**"
    assert host["ip"] == "**REDACTED**"
    assert host["name"] == "**REDACTED**"
    assert host["bname"] == "**REDACTED**"
    assert host["dhcpName"] == "**REDACTED**"
    assert host["localDomain"] == "**REDACTED**"
    assert host["macVendor"] == "**REDACTED**"
    assert host["devId"] == "**REDACTED**"
    # Non-sensitive host fields are preserved.
    assert host["stale"] is False
    assert host["policy"] == {"monitor": True}


def test_redact_wg_peer_sensitive_fields() -> None:
    """Test WireGuard peer records redact keys and names."""
    payload = {
        "wgPeers": [
            {
                "publicKey": "1Jit10BZ8PFUYHIRFYQSHbdKVYoMdz9803pmITpJGjw=",
                "name": "kadens-chromebook-wgvpn",
                "allowedIPs": ["192.168.250.79/32"],
                "uid": "peer-1",
                "devId": "wg:peer-1",
                "rxBytes": 100,
            }
        ]
    }

    redacted = redact_runtime_init_payload(payload)
    peer = redacted["wgPeers"][0]

    assert peer["publicKey"] == "**REDACTED**"
    assert peer["name"] == "**REDACTED**"
    assert peer["allowedIPs"] == "**REDACTED**"
    assert peer["uid"] == "**REDACTED**"
    assert peer["devId"] == "**REDACTED**"
    assert peer["rxBytes"] == 100


def test_redact_awg_peer_sensitive_fields() -> None:
    """Test Amnezia WG peer records redact keys and names."""
    payload = {
        "awgPeers": [
            {
                "publicKey": "cQpHszs0f0pYLeXZz2Bx4H/vddz55sqQBA1TpZsNnUU=",
                "name": "chads-phone-amvpn",
                "allowedIPs": ["10.190.68.226/32"],
                "uid": "peer-1",
                "devId": "awg:peer-1",
                "rxBytes": 100,
            }
        ]
    }

    redacted = redact_runtime_init_payload(payload)
    peer = redacted["awgPeers"][0]

    assert peer["publicKey"] == "**REDACTED**"
    assert peer["name"] == "**REDACTED**"
    assert peer["allowedIPs"] == "**REDACTED**"
    assert peer["uid"] == "**REDACTED**"
    assert peer["devId"] == "**REDACTED**"
    assert peer["rxBytes"] == 100


def test_redact_wireless_mesh_key() -> None:
    """Test the AP controller mesh key and SSID are redacted."""
    payload = {
        "networkConfig": {
            "apc": {
                "assets_template": {
                    "ap_default": {
                        "mesh": {
                            "key": "K6wXvSUw",
                            "encryption": "psk2+ccmp",
                            "ssid": "FWAP-UbWBK",
                        }
                    }
                }
            }
        }
    }

    redacted = redact_runtime_init_payload(payload)
    mesh = redacted["networkConfig"]["apc"]["assets_template"]["ap_default"]["mesh"]

    assert mesh["key"] == "**REDACTED**"
    assert mesh["ssid"] == "**REDACTED**"
    assert mesh["encryption"] == "psk2+ccmp"


def test_redact_patterns_in_scalars_and_keys() -> None:
    """Test MAC/IP/email/JWT patterns are redacted in values and dict keys."""
    payload = {
        "appConfs": {
            "youtube": {
                "devices": {
                    "4C:1D:96:E3:3A:96": {"totalMins": 33},
                    "E4:5E:37:00:D6:74": {"totalMins": 2},
                }
            }
        },
        "countryMapping": {
            "162.253.220.213": ["US"],
            "104.22.62.28": ["US"],
        },
        "eMembers": [{"name": "chadandcaren@gmail.com"}],
        "note": "contact chad.shilling@outlook.com for details",
    }

    redacted = redact_runtime_init_payload(payload)

    # MAC keys keep distinct numbered tokens (no longer collapse in a dict).
    devices = redacted["appConfs"]["youtube"]["devices"]
    assert list(devices.keys()) == ["**REDACTED_MAC_1**", "**REDACTED_MAC_2**"]
    assert devices["**REDACTED_MAC_1**"] == {"totalMins": 33}
    assert devices["**REDACTED_MAC_2**"] == {"totalMins": 2}
    # IP keys keep distinct numbered tokens (no longer collapse in a dict).
    mapping = redacted["countryMapping"]
    assert list(mapping.keys()) == ["**REDACTED_IP_1**", "**REDACTED_IP_2**"]
    # Email redacted in values with numbered tokens.
    assert redacted["eMembers"][0]["name"] == "**REDACTED_EMAIL_1**"
    assert redacted["note"] == "contact **REDACTED_EMAIL_2** for details"


def test_redact_preserves_non_sensitive_structure() -> None:
    """Test non-sensitive data is preserved."""
    payload = {
        "policyRuleNumber": 292,
        "activeAlarmCount": 0,
        "bootingComplete": True,
        "versionStr": "1.983",
        "network": {"name": "eth0"},
    }

    redacted = redact_runtime_init_payload(payload)

    assert redacted["policyRuleNumber"] == 292
    assert redacted["activeAlarmCount"] == 0
    assert redacted["bootingComplete"] is True
    assert redacted["versionStr"] == "1.983"
    assert redacted["network"] == {"name": "eth0"}


def test_exclude_non_wireless_sections() -> None:
    """Test large non-wireless sections are dropped from the export."""
    payload = {
        "userTags": {"30": {"name": "KADENS_PHONE"}},
        "internetSpeedtestResults": [{"client": {"publicIp": "1.2.3.4"}}],
        "systemFlows": {"flows": ["imap.gmail.com"]},
        "last60": {"data": "usage"},
        "customizedCategories": {"dap_1": {"name": "DAP - 00:11:22:33:44:55"}},
        "tags": {"17": {"name": "SVR_PVE"}},
        "networkConfig": {"apc": {"assets_template": {}}},
        "hosts": [{"mac": "0C:85:E1:B0:1D:1C", "name": "kadens-phone"}],
    }

    redacted = redact_runtime_init_payload(payload)

    # Excluded sections are dropped entirely.
    for key in (
        "userTags",
        "internetSpeedtestResults",
        "systemFlows",
        "last60",
        "customizedCategories",
        "tags",
    ):
        assert key not in redacted
    # Kept sections remain.
    assert "networkConfig" in redacted
    assert "hosts" in redacted


def test_redact_alarm_records_preserving_diagnostic_identity() -> None:
    """Alarm ID/type/state remain while personal and destination data are redacted."""
    payload = {
        "newAlarms": [
            {
                "aid": "alarm-123",
                "type": "ALARM_VIDEO",
                "state": "active",
                "device": "kadens-phone",
                "message": "kadens-phone watched example.com",
                "p.device.name": "kadens-phone",
                "p.device.mac": "00:11:22:33:44:55",
                "p.device.ip": "192.0.2.5",
                "p.device.real.ip": "192.0.2.6",
                "p.device.guid": "device-guid",
                "p.dest.domain": "example.com",
                "p.dest.ip": "198.51.100.7",
                "p.dest.latitude": "40.1",
                "p.dest.longitude": "-73.9",
            }
        ]
    }

    redacted_alarm = redact_runtime_init_payload(payload)["newAlarms"][0]

    assert redacted_alarm["aid"] == "alarm-123"
    assert redacted_alarm["type"] == "ALARM_VIDEO"
    assert redacted_alarm["state"] == "active"
    expected_by_key = {
        "device": "**REDACTED**",
        "message": "**REDACTED**",
        "p.device.name": "**REDACTED**",
        "p.device.mac": "**REDACTED_MAC_1**",
        "p.device.ip": "**REDACTED**",
        "p.device.real.ip": "**REDACTED**",
        "p.device.guid": "**REDACTED**",
        "p.dest.domain": "**REDACTED**",
        "p.dest.ip": "**REDACTED**",
        "p.dest.latitude": "**REDACTED**",
        "p.dest.longitude": "**REDACTED**",
    }
    for key, expected in expected_by_key.items():
        assert redacted_alarm[key] == expected


def test_redact_internal_domain_suffix() -> None:
    """Test internal domain suffixes and their subdomains are redacted."""
    payload = {
        "networkConfig": {
            "dhcp": {
                "bond0": {"searchDomain": ["int.ccpk.us"]},
            }
        },
        "policyRules": [
            {
                "appHosts": ["ha.ccpk.us"],
                "domain": "www.googleapis.com.int.ccpk.us",
            }
        ],
        "countryMapping": {"auth.ccpk.us": ["US"]},
    }

    redacted = redact_runtime_init_payload(payload)

    assert redacted["networkConfig"]["dhcp"]["bond0"]["searchDomain"] == [
        "**REDACTED_DOMAIN_1**"
    ]
    assert redacted["policyRules"][0]["appHosts"] == ["**REDACTED_DOMAIN_2**"]
    assert redacted["policyRules"][0]["domain"] == "**REDACTED_DOMAIN_3**"
    assert list(redacted["countryMapping"].keys()) == ["**REDACTED_DOMAIN_4**"]


def test_redact_stainfo_and_ap_live_sensitive_fields() -> None:
    """Test staInfo MACs, bssid, and ssid are redacted while radio metrics stay."""
    payload = {
        "assets": {
            "02:00:00:00:01:01": {
                "mac": "02:00:00:00:01:01",
                "cpu": 30.04,
                "freeMem": 0.4248,
                "aps": {
                    "ath0": {
                        "ssid": "HouseholdWifi",
                        "bssid": "02-00-00-00-01-02",
                        "band": "5g",
                        "channel": 36,
                        "txBytes": 1200,
                        "rxBytes": 2400,
                    }
                },
            }
        },
        "hosts": [
            {
                "mac": "02:00:00:00:AA:01",
                "name": "Phone",
                "staInfo": {
                    "mac": "02-00-00-00-AA-01",
                    "apMac": "02-00-00-00-01-01",
                    "staMac": "02-00-00-00-AA-01",
                    "assetUID": "02:00:00:00:01:01",
                    "bssid": "02:00:00:00:01:02",
                    "ssid": "HouseholdWifi",
                    "band": "6g",
                    "channel": 5,
                    "rssi": -53,
                    "snr": 40,
                    "txRate": 1440,
                    "rxRate": 1200,
                },
            }
        ],
    }

    redacted = redact_runtime_init_payload(payload)

    assert list(redacted["assets"].keys()) == ["**REDACTED_MAC_1**"]
    ap_live = redacted["assets"]["**REDACTED_MAC_1**"]
    assert ap_live["mac"] == "**REDACTED_MAC_1**"
    assert ap_live["cpu"] == 30.04
    assert ap_live["freeMem"] == 0.4248
    ath0 = ap_live["aps"]["ath0"]
    assert ath0["ssid"] == "**REDACTED**"
    assert ath0["bssid"] == "**REDACTED_MAC_2**"
    assert ath0["band"] == "5g"
    assert ath0["channel"] == 36
    assert ath0["txBytes"] == 1200
    assert ath0["rxBytes"] == 2400

    host = redacted["hosts"][0]
    assert host["mac"] == "**REDACTED_MAC_3**"
    assert host["name"] == "**REDACTED**"
    sta = host["staInfo"]
    assert sta["mac"] == "**REDACTED_MAC_3**"
    assert sta["apMac"] == "**REDACTED_MAC_1**"
    assert sta["staMac"] == "**REDACTED_MAC_3**"
    assert sta["assetUID"] == "**REDACTED_MAC_1**"
    assert sta["bssid"] == "**REDACTED_MAC_2**"
    assert sta["ssid"] == "**REDACTED**"
    assert sta["band"] == "6g"
    assert sta["channel"] == 5
    assert sta["rssi"] == -53
    assert sta["snr"] == 40
    assert sta["txRate"] == 1440
    assert sta["rxRate"] == 1200


def test_redact_three_mac_assets_keeps_distinct_keys_and_ties_mac_forms() -> None:
    """Test 3 MAC-keyed assets keep 3 keys, tie across forms, and leak no originals."""
    payload = {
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
                }
            }
        },
        "assets": {
            "02:00:00:00:01:01": {
                "mac": "02-00-00-00-01-01",
                "cpu": 15.0,
            }
        },
        "hosts": [
            {
                "mac": "02:00:00:00:aa:01",
                "ip": "192.0.2.44",
                "name": "Synthetic Client",
                "staInfo": {
                    "assetUID": "02-00-00-00-01-01",
                    "mac": "02:00:00:00:AA:01",
                    "apMac": "02:00:00:00:01:01",
                },
            }
        ],
        "contact": "operator@example.com",
        "tokenNote": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.c2lnbmF0dXJl",
        "alertIp": "203.0.113.88",
    }

    redacted = redact_runtime_init_payload(payload)

    apc_assets = redacted["networkConfig"]["apc"]["assets"]
    assert list(apc_assets.keys()) == [
        "**REDACTED_MAC_1**",
        "**REDACTED_MAC_2**",
        "**REDACTED_MAC_3**",
    ]
    assert apc_assets["**REDACTED_MAC_1**"]["model"] == "fwap-F"
    assert apc_assets["**REDACTED_MAC_2**"]["model"] == "fwsw-B"
    assert apc_assets["**REDACTED_MAC_3**"]["model"] == "fwsw-B"

    # Live asset key, its mac field, staInfo.assetUID, and staInfo.apMac share MAC_1
    # regardless of case or '-' vs ':' separator.
    assert list(redacted["assets"].keys()) == ["**REDACTED_MAC_1**"]
    assert redacted["assets"]["**REDACTED_MAC_1**"]["mac"] == "**REDACTED_MAC_1**"
    host = redacted["hosts"][0]
    assert host["mac"] == "**REDACTED_MAC_4**"
    assert host["staInfo"]["mac"] == "**REDACTED_MAC_4**"
    assert host["staInfo"]["assetUID"] == "**REDACTED_MAC_1**"
    assert host["staInfo"]["apMac"] == "**REDACTED_MAC_1**"

    assert redacted["contact"] == "**REDACTED_EMAIL_1**"
    assert redacted["tokenNote"] == "**REDACTED_JWT_1**"
    assert redacted["alertIp"] == "**REDACTED_IP_1**"

    serialized = json.dumps(redacted)
    for original in (
        "02:00:00:00:01:01",
        "02-00-00-00-01-01",
        "02:00:00:00:02:01",
        "02:00:00:00:03:01",
        "02:00:00:00:aa:01",
        "02:00:00:00:AA:01",
        "192.0.2.44",
        "203.0.113.88",
        "operator@example.com",
        "eyJhbGciOiJIUzI1NiJ9",
    ):
        assert original not in serialized


def test_redact_token_map_is_isolated_per_call() -> None:
    """Test two separate redaction calls do not share token state."""
    first = redact_runtime_init_payload({"note": "02:00:00:00:01:01"})
    second = redact_runtime_init_payload({"note": "02:00:00:00:02:01"})

    assert first["note"] == "**REDACTED_MAC_1**"
    assert second["note"] == "**REDACTED_MAC_1**"


def test_redact_scalar_returns_plain_placeholder_across_calls() -> None:
    """Test public redact_scalar uses plain **REDACTED** rather than numbered tokens."""
    assert redact_scalar("02:00:00:00:01:01") == "**REDACTED**"
    assert redact_scalar("02:00:00:00:02:01") == "**REDACTED**"
    assert redact_scalar("192.0.2.10") == "**REDACTED**"
    assert redact_scalar("203.0.113.20") == "**REDACTED**"


def test_redact_runtime_init_payload_boundary_macs() -> None:
    """Test MAC redaction with prefix/suffix delimiters on the numbered path."""
    mac = "02:00:00:00:01:01"
    dash_mac = "02-00-00-00-01-01"
    payload = {
        "bare": mac,
        "macPrefix": f"mac:{mac}",
        "ifacePrefix": f"br0:{mac}",
        "hexPrefix": f"e:{mac}",
        "digitPrefix": f"1:{mac}",
        "dashPrefix": f"x1-{mac}",
        "dashMacPrefix": f"x1-{dash_mac}",
        "colonSuffix": f"{mac}:1",
        "dashSuffix": f"{mac}-a",
        "extraGroups": f"{mac}:22:33:44",
        "underscorePrefix": f"ap_{mac}",
    }

    redacted = redact_runtime_init_payload(payload)

    token = "**REDACTED_MAC_1**"
    assert redacted["bare"] == token
    assert redacted["macPrefix"] == f"mac:{token}"
    assert redacted["ifacePrefix"] == f"br0:{token}"
    assert redacted["hexPrefix"] == f"e:{token}"
    assert redacted["digitPrefix"] == f"1:{token}"
    assert redacted["dashPrefix"] == f"x1-{token}"
    assert redacted["dashMacPrefix"] == f"x1-{token}"
    assert redacted["colonSuffix"] == f"{token}:1"
    assert redacted["dashSuffix"] == f"{token}-a"
    assert redacted["extraGroups"] == f"{token}:22:33:44"
    assert redacted["underscorePrefix"] == f"ap_{token}"

    serialized = json.dumps(redacted)
    assert mac not in serialized
    assert dash_mac not in serialized


def test_redact_scalar_boundary_macs() -> None:
    """Test MAC redaction with prefix/suffix delimiters on public redact_scalar."""
    mac = "02:00:00:00:01:01"
    dash_mac = "02-00-00-00-01-01"
    cases = [
        (f"mac:{mac}", "mac:**REDACTED**"),
        (f"br0:{mac}", "br0:**REDACTED**"),
        (f"e:{mac}", "e:**REDACTED**"),
        (f"1:{mac}", "1:**REDACTED**"),
        (f"x1-{mac}", "x1-**REDACTED**"),
        (f"x1-{dash_mac}", "x1-**REDACTED**"),
        (f"{mac}:1", "**REDACTED**:1"),
        (f"{mac}-a", "**REDACTED**-a"),
        (f"{mac}:22:33:44", "**REDACTED**:22:33:44"),
        (f"ap_{mac}", "ap_**REDACTED**"),
    ]

    for raw, expected in cases:
        result = redact_scalar(raw)
        assert result == expected
        assert mac not in result
        assert dash_mac not in result


def test_redact_switch_topology_and_switch_info_preserves_shape() -> None:
    """Test switchTopology and switchInfo redact identity fields while keeping shape."""
    payload = {
        "networkConfig": {
            "apc": {
                "assets": {
                    "02:00:00:00:02:01": {
                        "model": "fwsw-B",
                        "sysConfig": {"name": "Core Switch"},
                    },
                    "02:00:00:00:01:01": {
                        "model": "fwap-D",
                        "sysConfig": {"name": "Lab AP"},
                    },
                }
            }
        },
        "hosts": [
            {
                "mac": "02:00:00:00:AA:01",
                "ip": "192.0.2.51",
                "name": "Workstation",
            },
            {
                "mac": "02:00:00:00:AA:02",
                "ip": "192.0.2.52",
                "name": "Tablet",
            },
        ],
        "switchTopology": {
            "info": {
                "tree": [
                    {
                        "type": "box",
                        "name": "Synthetic Router",
                        "mac": "02:00:00:00:00:01",
                        "ip": "192.0.2.1",
                        "children": [
                            {
                                "type": "switch",
                                "name": "Core Switch",
                                "mac": "02:00:00:00:02:01",
                                "ip": "192.0.2.20",
                                "connectionType": "wired",
                                "child_port": 1,
                                "parent_port": 2,
                                "children": [
                                    {
                                        "type": "device",
                                        "name": "Workstation",
                                        "mac": "02:00:00:00:AA:01",
                                        "ip": "192.0.2.51",
                                        "connectionType": "wired",
                                        "parent_port": 3,
                                    }
                                ],
                            },
                            {
                                "type": "ap",
                                "name": "Lab AP",
                                "mac": "02:00:00:00:01:01",
                                "ip": "192.0.2.10",
                                "connectionType": "wired",
                                "child_port": 1,
                                "parent_port": 4,
                                "children": [
                                    {
                                        "type": "device",
                                        "name": "Tablet",
                                        "mac": "02:00:00:00:AA:02",
                                        "ip": "192.0.2.52",
                                        "connectionType": "wireless",
                                        "ssid": "GuestNet",
                                        "band": "5g",
                                        "rssi": -52,
                                        "parent_port": "ath1",
                                    }
                                ],
                            },
                        ],
                    }
                ]
            }
        },
        "switchInfo": {
            "info": {
                "02:00:00:00:02:01": {
                    "name": "Core Switch",
                    "ip": "192.0.2.20",
                    "mac": "02:00:00:00:02:01",
                    "ports": [
                        {
                            "port": "1",
                            "linkUp": True,
                            "linkSpeed": 1000,
                            "txBytes": 1200,
                        }
                    ],
                },
                "sw-opaque-1": {
                    "name": "Desk Switch",
                    "ip": "192.0.2.21",
                    "mac": "02:00:00:00:03:01",
                },
            }
        },
    }

    redacted = redact_runtime_init_payload(payload)

    apc_assets = redacted["networkConfig"]["apc"]["assets"]
    switch_token, ap_token = list(apc_assets.keys())
    wired_host_token = redacted["hosts"][0]["mac"]
    wireless_host_token = redacted["hosts"][1]["mac"]

    box_node = redacted["switchTopology"]["info"]["tree"][0]
    assert box_node["type"] == "box"
    assert box_node["name"] == "**REDACTED**"
    assert box_node["ip"] == "**REDACTED**"

    switch_node, ap_node = box_node["children"]
    assert switch_node["type"] == "switch"
    assert switch_node["name"] == "**REDACTED**"
    assert switch_node["ip"] == "**REDACTED**"
    assert switch_node["mac"] == switch_token
    assert switch_node["connectionType"] == "wired"
    assert switch_node["child_port"] == 1
    assert switch_node["parent_port"] == 2

    wired_node = switch_node["children"][0]
    assert wired_node["type"] == "device"
    assert wired_node["name"] == "**REDACTED**"
    assert wired_node["ip"] == "**REDACTED**"
    assert wired_node["mac"] == wired_host_token
    assert wired_node["connectionType"] == "wired"
    assert wired_node["parent_port"] == 3

    assert ap_node["type"] == "ap"
    assert ap_node["mac"] == ap_token
    wireless_node = ap_node["children"][0]
    assert wireless_node["type"] == "device"
    assert wireless_node["name"] == "**REDACTED**"
    assert wireless_node["ip"] == "**REDACTED**"
    assert wireless_node["mac"] == wireless_host_token
    assert wireless_node["connectionType"] == "wireless"
    assert wireless_node["ssid"] == "**REDACTED**"
    assert wireless_node["band"] == "5g"
    assert wireless_node["rssi"] == -52
    assert wireless_node["parent_port"] == "ath1"

    switch_info = redacted["switchInfo"]["info"]
    assert switch_token in switch_info
    assert "sw-opaque-1" in switch_info
    assert switch_info[switch_token]["name"] == "**REDACTED**"
    assert switch_info[switch_token]["ip"] == "**REDACTED**"
    assert switch_info[switch_token]["mac"] == switch_token
    assert switch_info[switch_token]["ports"] == [
        {
            "port": "1",
            "linkUp": True,
            "linkSpeed": 1000,
            "txBytes": 1200,
        }
    ]
    assert switch_info["sw-opaque-1"]["name"] == "**REDACTED**"
    assert switch_info["sw-opaque-1"]["ip"] == "**REDACTED**"

    topology_and_hosts_serialized = json.dumps(
        {
            "hosts": redacted["hosts"],
            "switchTopology": redacted["switchTopology"],
            "switchInfo": redacted["switchInfo"],
        }
    )
    for sensitive in (
        "Synthetic Router",
        "Core Switch",
        "Desk Switch",
        "Lab AP",
        "Workstation",
        "Tablet",
        "GuestNet",
        "02:00:00:00:00:01",
        "02:00:00:00:01:01",
        "02:00:00:00:02:01",
        "02:00:00:00:03:01",
        "02:00:00:00:AA:01",
        "02:00:00:00:AA:02",
        "192.0.2.1",
        "192.0.2.10",
        "192.0.2.20",
        "192.0.2.21",
        "192.0.2.51",
        "192.0.2.52",
    ):
        assert sensitive not in topology_and_hosts_serialized

    full_serialized = json.dumps(redacted)
    for global_sensitive in (
        "GuestNet",
        "02:00:00:00:00:01",
        "02:00:00:00:01:01",
        "02:00:00:00:02:01",
        "02:00:00:00:03:01",
        "02:00:00:00:AA:01",
        "02:00:00:00:AA:02",
        "192.0.2.1",
        "192.0.2.10",
        "192.0.2.20",
        "192.0.2.21",
        "192.0.2.51",
        "192.0.2.52",
    ):
        assert global_sensitive not in full_serialized


def test_redact_switch_topology_and_switch_info_allowlist() -> None:
    """Test the scoped allowlist redacts switchInfo secrets and keeps metrics."""
    payload = {
        "hosts": [
            {
                "mac": "02:00:00:00:AA:01",
                "ip": "192.0.2.51",
                "name": "Workstation",
            }
        ],
        "switchTopology": {
            "info": {
                "tree": [
                    {
                        "type": "box",
                        "name": "Synthetic Router",
                        "mac": "02:00:00:00:00:01",
                        "ip": "192.0.2.1",
                        "parent_port": None,
                        "child_port": "",
                        "unexpectedNote": "Leak free text",
                        "children": [
                            {
                                "type": "switch",
                                "name": "Core Switch",
                                "mac": "02:00:00:00:02:01",
                                "ip": "192.0.2.20",
                                "connectionType": "wired",
                                "parent_port": "eth3",
                                "child_port": "1",
                                "children": [
                                    {
                                        "type": "device",
                                        "name": "Workstation",
                                        "mac": "02:00:00:00:AA:01",
                                        "ip": "192.0.2.51",
                                        "connectionType": "wired",
                                        "parent_port": "2",
                                        "child_port": "",
                                        "futureKey": "Private label",
                                    }
                                ],
                            }
                        ],
                    }
                ]
            },
            "errors": [],
        },
        "switchInfo": {
            "info": {
                "02:00:00:00:02:01": {
                    "ts": 1700000000,
                    "mac": "02:00:00:00:02:01",
                    "wgPubKey": "fake-wg-public-key-material",
                    "sysUptime": 12345,
                    "procUptime": 12300,
                    "version": "0.6.35",
                    "model": "fwsw-B",
                    "fwswitchLastUpdated": 1699999990,
                    "epoch": 1700000000,
                    "lastConfigHash": "deadbeef1234567890",
                    "lastConfigTs": 1699999000,
                    "lastConfigApplyTs": 1699999010,
                    "activeBranch": "main",
                    "buildTime": 1690000000,
                    "aclCount": 4,
                    "maxAclCount": 256,
                    "aclNecessaryCount": 4,
                    "aclAccountingCount": 2,
                    "dhcpsnp": True,
                    "license": "secret-license-id",
                    "systemLED": "on",
                    "faultLED": "off",
                    "snosMd5": "0123456789abcdef0123456789abcdef",
                    "snosBspVersion": "1.0.0",
                    "healthy": "Healthy",
                    "unknownFutureField": "Sensitive vendor string",
                    "mac_addresses": [
                        {
                            "mac": "02:00:00:00:AA:01",
                            "vlanId": 10,
                            "portId": "2",
                            "extraMacNote": "secret",
                        }
                    ],
                    "lldps": [
                        {
                            "port": "1",
                            "chassis_type": "mac_address",
                            "chassis_id": "02:00:00:00:00:01",
                            "remote_id": "eth3-private-id",
                            "remote_type": "interface_name",
                            "sys_name": "router.example.lan",
                            "sys_description": "Private router description",
                            "capability_enabled": {
                                "bridge": True,
                                "wlan_access_point": False,
                                "router": True,
                                "customCap": "leak",
                            },
                        }
                    ],
                    "ports": [
                        {
                            "port": "2",
                            "linkUp": True,
                            "linkSpeed": 2500,
                            "poeStatus": "delivering",
                            "stp": {
                                "portRole": "designated",
                                "portState": "forwarding",
                                "stpNote": "leak",
                            },
                            "txBytes": 500000,
                            "rxBytes": 900000,
                            "txDiscardFrames": 0,
                            "rxDiscardFrames": 1,
                            "txErrorFrames": 0,
                            "rxErrorFrames": 0,
                            "txUnicastFrames": 100,
                            "rxUnicastFrames": 200,
                            "txMulticastFrames": 10,
                            "rxMulticastFrames": 20,
                            "txBroadcastFrames": 5,
                            "rxBroadcastFrames": 6,
                            "statsSinceTs": 1699990000,
                            "mtu": 1500,
                            "connectorType": "RJ45",
                            "nominalBitRate": 2500,
                            "vendorOui": "00:00:00",
                            "unknownPortKey": "leak",
                        }
                    ],
                    "systemStatus": {
                        "firmwareVersion": "0.6.35",
                        "modelName": "FWSW-B",
                        "deviceName": "Firewalla Switch",
                        "serialNumber": "SN-SECRET-1234",
                        "macAddress": "02:00:00:00:02:01",
                        "uptime": 12345,
                        "systemDateTime": "2026-12-23T00:00:00Z",
                        "budgetUtil": 12.5,
                        "powerDraw": 8.4,
                        "hardwareVersion": "1.0",
                        "fanStatus": "ok",
                        "temperature": 42,
                        "protocolVersion": "1",
                        "cpuUtil": {
                            "usr": 5,
                            "nice": 0,
                            "sys": 3,
                            "iowait": 0,
                            "irq": 0,
                            "soft": 1,
                            "steal": 0,
                            "guest": 0,
                            "idle": 91,
                        },
                        "memUtil": {
                            "total": 1024,
                            "used": 256,
                            "free": 512,
                            "shared": 16,
                            "buffers": 64,
                        },
                    },
                    "firmwareInfo": {
                        "active": {
                            "version": "0.6.35",
                            "size": 10485760,
                            "created": 1690000000,
                            "md5": "secret-image-hash",
                        }
                    },
                }
            },
            "errors": [],
        },
    }

    redacted = redact_runtime_init_payload(payload)

    host_mac_token = redacted["hosts"][0]["mac"]
    box_node = redacted["switchTopology"]["info"]["tree"][0]
    assert box_node["unexpectedNote"] == "**REDACTED**"
    assert box_node["parent_port"] is None
    assert box_node["child_port"] == ""
    switch_node = box_node["children"][0]
    switch_mac_token = switch_node["mac"]
    assert switch_node["parent_port"] == "eth3"
    assert switch_node["child_port"] == "1"
    host_node = switch_node["children"][0]
    assert host_node["mac"] == host_mac_token
    assert host_node["parent_port"] == "2"
    assert host_node["futureKey"] == "**REDACTED**"

    sw = redacted["switchInfo"]["info"][switch_mac_token]
    assert sw["mac"] == switch_mac_token
    assert sw["wgPubKey"] == "**REDACTED**"
    assert sw["lastConfigHash"] == "**REDACTED**"
    assert sw["snosMd5"] == "**REDACTED**"
    assert sw["license"] == "**REDACTED**"
    assert sw["unknownFutureField"] == "**REDACTED**"
    assert sw["ts"] == 1700000000
    assert sw["aclCount"] == 4
    assert sw["healthy"] == "Healthy"

    mac_entry = sw["mac_addresses"][0]
    assert mac_entry["mac"] == host_mac_token
    assert mac_entry["vlanId"] == 10
    assert mac_entry["portId"] == "2"
    assert mac_entry["extraMacNote"] == "**REDACTED**"

    lldp_entry = sw["lldps"][0]
    assert lldp_entry["port"] == "1"
    assert lldp_entry["chassis_type"] == "mac_address"
    assert lldp_entry["chassis_id"] == box_node["mac"]
    assert lldp_entry["remote_id"] == "**REDACTED**"
    assert lldp_entry["sys_name"] == "**REDACTED**"
    assert lldp_entry["sys_description"] == "**REDACTED**"
    assert lldp_entry["capability_enabled"] == {
        "bridge": True,
        "wlan_access_point": False,
        "router": True,
        "customCap": "**REDACTED**",
    }

    port_entry = sw["ports"][0]
    assert port_entry["port"] == "2"
    assert port_entry["linkUp"] is True
    assert port_entry["linkSpeed"] == 2500
    assert port_entry["txBytes"] == 500000
    assert port_entry["rxBytes"] == 900000
    assert port_entry["rxDiscardFrames"] == 1
    assert port_entry["mtu"] == 1500
    assert port_entry["stp"] == {
        "portRole": "designated",
        "portState": "forwarding",
        "stpNote": "**REDACTED**",
    }
    assert port_entry["unknownPortKey"] == "**REDACTED**"

    sys_status = sw["systemStatus"]
    assert sys_status["deviceName"] == "**REDACTED**"
    assert sys_status["serialNumber"] == "**REDACTED**"
    assert sys_status["macAddress"] == switch_mac_token
    assert sys_status["temperature"] == 42
    assert sys_status["cpuUtil"]["idle"] == 91
    assert sys_status["memUtil"]["total"] == 1024

    assert sw["firmwareInfo"] == {
        "active": {
            "version": "0.6.35",
            "size": 10485760,
            "created": 1690000000,
            "md5": "**REDACTED**",
        }
    }

    serialized = json.dumps(redacted)
    for secret in (
        "fake-wg-public-key-material",
        "deadbeef1234567890",
        "0123456789abcdef0123456789abcdef",
        "secret-license-id",
        "Sensitive vendor string",
        "eth3-private-id",
        "router.example.lan",
        "Private router description",
        "SN-SECRET-1234",
        "Firewalla Switch",
        "secret-image-hash",
        "Leak free text",
        "Private label",
    ):
        assert secret not in serialized


def test_redact_errors_strings_fully_redacted() -> None:
    """Test diagnostics errors strings are fully redacted, count kept."""
    payload = {
        "switchTopology": {
            "info": {"tree": []},
            "errors": [
                "timeout calling wired_station for host Main Box",
                "poll failed",
            ],
        },
        "switchInfo": {
            "info": {
                "02:00:00:00:02:01": {
                    "activeBranch": "main",
                    "systemStatus": {"systemDateTime": "2026-12-23T00:00:00Z"},
                }
            },
            "errors": [
                "switch poll failed for branch office",
                500,
                False,
                None,
                {"unexpected": "object"},
            ],
        },
    }

    redacted = redact_runtime_init_payload(payload)

    # A timestamp and a firmware branch name identify nothing, so they stay.
    info = redacted["switchInfo"]["info"]
    record = next(iter(info.values()))
    assert record["activeBranch"] == "main"
    assert record["systemStatus"]["systemDateTime"] == "2026-12-23T00:00:00Z"

    topology_errors = redacted["switchTopology"]["errors"]
    assert topology_errors == ["**REDACTED**", "**REDACTED**"]

    info_errors = redacted["switchInfo"]["errors"]
    assert len(info_errors) == 5
    assert info_errors[0] == "**REDACTED**"
    assert info_errors[1] == 500
    assert info_errors[2] is False
    assert info_errors[3] is None
    assert info_errors[4] == "**REDACTED**"

    serialized = json.dumps(redacted)
    for secret in (
        "timeout calling wired_station for host Main Box",
        "poll failed",
        "switch poll failed for branch office",
    ):
        assert secret not in serialized


def test_exclude_privacy_gate_branches() -> None:
    """Test raw scans, usage plans and block summaries stay out of diagnostics."""
    payload = {
        "weakPasswordScanResult": {"tasks": [{"findings": ["secret"]}]},
        "dataUsagePlan": {"wanConfs": [{"plan": "secret"}]},
        "recentBlockStatsAggr": {"windows": ["secret"]},
        "dailyInboundBlockStats": {"windows": ["secret"]},
        "scan": {
            "upnp": {
                "enabled": True,
                "mappings": [
                    {
                        "protocol": "tcp",
                        "private_ip": "192.168.1.50",
                        "description": "Bedroom Console",
                    }
                ],
            },
            "otherScan": {"checkedAt": 1700000000},
        },
        "hosts": [],
    }

    redacted = redact_runtime_init_payload(payload)

    for key in (
        "weakPasswordScanResult",
        "dataUsagePlan",
        "recentBlockStatsAggr",
        "dailyInboundBlockStats",
    ):
        assert key not in redacted
    assert "upnp" not in redacted["scan"]
    assert redacted["scan"]["otherScan"] == {"checkedAt": 1700000000}

    serialized = json.dumps(redacted)
    for secret in ("secret", "Bedroom Console", "192.168.1.50"):
        assert secret not in serialized


def test_mask_doh_endpoints_and_first_found() -> None:
    """Test DoH endpoints and discovery timestamps are masked in either form."""
    payload = {
        "dohConfig": {
            "selectedServers": ["dns.quad9.net", "dns10.quad9.net"],
            "killSwitch": False,
        },
        "doh_servers": ["dns.quad9.net"],
        "hosts": [
            {
                "mac": "02:00:00:00:AA:01",
                "name": "Workstation",
                "firstFound": 1774285600.0,
                "first_found": 1774285600.0,
            }
        ],
    }

    redacted = redact_runtime_init_payload(payload)

    assert redacted["dohConfig"]["selectedServers"] == "**REDACTED**"
    assert redacted["dohConfig"]["killSwitch"] is False
    assert redacted["doh_servers"] == "**REDACTED**"
    host = redacted["hosts"][0]
    assert host["firstFound"] == "**REDACTED**"
    assert host["first_found"] == "**REDACTED**"

    serialized = json.dumps(redacted)
    for secret in ("dns.quad9.net", "dns10.quad9.net", "1774285600.0"):
        assert secret not in serialized


def test_sentinels_survive_neither_init_path() -> None:
    """Test recognizable synthetic sentinels never survive init diagnostics."""
    payload = {
        # Email-shaped so the generic scalar pattern pass catches it; free text
        # without a pattern is preserved by design outside the scoped branches.
        "note": "sentinel-7f3a@example.com",
        "hosts": [
            {
                "mac": "02:00:00:00:AA:01",
                "name": "SENTINEL-HOST-NAME-7f3a",
            }
        ],
        "switchTopology": {
            "info": {
                "tree": [
                    {
                        "type": "box",
                        "name": "SENTINEL-TREE-NODE-7f3a",
                        "children": [],
                    }
                ]
            },
            "errors": ["SENTINEL-TOPOLOGY-ERROR-7f3a"],
        },
        "switchInfo": {
            "info": {
                "02:00:00:00:02:01": {"name": "SENTINEL-SWITCH-NAME-7f3a"},
            },
            "errors": ["SENTINEL-SWITCH-ERROR-7f3a"],
        },
        "dohConfig": {"selectedServers": ["SENTINEL-DOH-7f3a.example.net"]},
        "scan": {"upnp": {"mappings": ["SENTINEL-UPNP-7f3a"]}},
        "weakPasswordScanResult": {"tasks": ["SENTINEL-WEAK-7f3a"]},
    }

    serialized = json.dumps(redact_runtime_init_payload(payload))

    for sentinel in (
        "sentinel-7f3a@example.com",
        "SENTINEL-HOST-NAME-7f3a",
        "SENTINEL-TREE-NODE-7f3a",
        "SENTINEL-TOPOLOGY-ERROR-7f3a",
        "SENTINEL-SWITCH-NAME-7f3a",
        "SENTINEL-SWITCH-ERROR-7f3a",
        "SENTINEL-DOH-7f3a",
        "SENTINEL-UPNP-7f3a",
        "SENTINEL-WEAK-7f3a",
    ):
        assert sentinel not in serialized
