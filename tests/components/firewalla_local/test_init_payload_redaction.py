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


def test_redact_runtime_init_payload_redacts_switch_topology_and_errors() -> None:
    """Topology nodes use host rules and free-text errors are fully redacted."""
    payload = {
        "switchTopology": {
            "info": {
                "tree": [
                    {
                        "type": "box",
                        "name": "Living Room Box",
                        "ip": "192.168.1.1",
                        "mac": "02:00:00:00:00:01",
                        "children": [],
                    }
                ]
            },
            "errors": ["failed to reach Living Room Box at 192.168.1.1", 5],
        }
    }

    redacted = redact_runtime_init_payload(payload)

    serialized = json.dumps(redacted)
    assert "Living Room Box" not in serialized
    assert "192.168.1.1" not in serialized
    assert "failed to reach" not in serialized
    assert redacted["switchTopology"]["errors"] == ["**REDACTED**", 5]


def test_non_topology_errors_keep_pattern_redaction() -> None:
    """Only topology and switchInfo errors get wholesale redaction."""
    payload = {
        "other": {
            "errors": ["failed to reach host at 192.168.1.1"],
        }
    }

    redacted = redact_runtime_init_payload(payload)

    assert redacted["other"]["errors"] == ["failed to reach host at **REDACTED_IP_1**"]


def test_redact_runtime_init_payload_redacts_switch_info_secrets() -> None:
    """switchInfo keys with credentials or device identity are redacted."""
    payload = {
        "switchInfo": {
            "info": {
                "02:00:00:00:03:01": {
                    "wgPubKey": "wg-secret-key",
                    "lastConfigHash": "hash-value",
                    "snosMd5": "md5-value",
                    "lldps": [
                        {
                            "port": "1",
                            "chassis_id": "02:00:00:00:00:01",
                            "sys_name": "Living Room Box",
                            "remote_id": "02:00:00:00:00:01",
                            "sys_description": "Firewalla Gold",
                        }
                    ],
                    "systemStatus": {
                        "modelName": "fwsw-B",
                        "deviceName": "Switch 1",
                        "macAddress": "02:00:00:00:03:01",
                    },
                }
            },
            "errors": ["failed to read switch"],
        }
    }

    redacted = redact_runtime_init_payload(payload)

    serialized = json.dumps(redacted)
    for secret in (
        "wg-secret-key",
        "hash-value",
        "md5-value",
        "Living Room Box",
        "Firewalla Gold",
        "Switch 1",
        "failed to read switch",
    ):
        assert secret not in serialized
    record = next(iter(redacted["switchInfo"]["info"].values()))
    assert record["systemStatus"]["modelName"] == "fwsw-B"
    assert redacted["switchInfo"]["errors"] == ["**REDACTED**"]
