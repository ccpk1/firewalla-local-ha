"""Best-effort redaction for the raw Firewalla runtime init payload.

The raw init payload is a large, unnormalized blob that contains far more
sensitive data than the normalized runtime snapshot. The generic
``async_redact_data`` helper only redacts exact config-entry keys, which do not
match the raw payload's field names. This module walks the raw payload and
redacts known sensitive keys plus common sensitive value patterns (JWTs, MAC
addresses, IPv4 addresses, and the embedded license/JWT material).

This is a best-effort pass: the payload shape is not a published contract, so
new fields may appear that are not covered here. Treat the output as
"reduced sensitivity", not a guarantee of full sanitization.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from functools import partial
from typing import Any, Final

_REDACTED: Final = "**REDACTED**"

# Keys whose values are always sensitive regardless of location.
_SENSITIVE_KEYS: Final = frozenset(
    {
        "jwt",
        "ddnstoken",
        "btmac",
        "cpuid",
        "publicip",
        "publicips",
        "ddns",
        "firstbinding",
        "sshts",
        "localdomainsuffix",
        "license",
        "serial",
        "serialnumber",
        "mac",
        "mac_address",
        "apmac",
        "stamac",
        "bssid",
        "gatewaymac",
        "publickey",
        "privatekey",
        "psk",
        "key",
        "secret",
        "password",
        "token",
        "stamp",
        "email",
        "uuid",
        "eid",
        "gid",
        "aid",
        "devid",
        "ssid",
        "url",
    }
)

# Keys that are sensitive only when they appear under a host record.
_HOST_SENSITIVE_KEYS: Final = frozenset(
    {
        "ip",
        "ipv6",
        "name",
        "bname",
        "dhcpname",
        "bonjourname",
        "localdomain",
        "userlocaldomain",
        "macvendor",
        "recentactivity",
        "openports",
        "names",
        "detect",
    }
)


@dataclass(frozen=True, slots=True)
class _AllowlistSpec:
    """Declarative allowlist schema for redacting switchTopology and switchInfo."""

    scalar_keys: frozenset[str] = frozenset()
    mac_keys: frozenset[str] = frozenset()
    nested_specs: dict[str, _AllowlistSpec] = field(default_factory=dict)
    list_specs: dict[str, _AllowlistSpec] = field(default_factory=dict)
    scalar_list_keys: frozenset[str] = frozenset()
    custom_handlers: dict[str, Callable[[Any, _RedactionContext], Any]] = field(
        default_factory=dict
    )


_TOPOLOGY_NODE_SPEC: Final = _AllowlistSpec(
    scalar_keys=frozenset(
        {
            "type",
            "connectiontype",
            "parent_port",
            "child_port",
            "band",
            "rssi",
        }
    ),
    mac_keys=frozenset({"mac"}),
)
_TOPOLOGY_NODE_SPEC.list_specs["children"] = _TOPOLOGY_NODE_SPEC

_SWITCH_TOPOLOGY_INFO_SPEC: Final = _AllowlistSpec(
    list_specs={"tree": _TOPOLOGY_NODE_SPEC},
)
_SWITCH_TOPOLOGY_SPEC: Final = _AllowlistSpec(
    nested_specs={"info": _SWITCH_TOPOLOGY_INFO_SPEC},
    scalar_list_keys=frozenset({"errors"}),
)

_SWITCH_FIRMWARE_PARTITION_SPEC: Final = _AllowlistSpec(
    scalar_keys=frozenset(
        {
            "version",
            "firmwareversion",
            "fwversion",
            "size",
            "imagesize",
            "created",
            "createdat",
            "createdtime",
            "createtime",
            "buildtime",
            "timestamp",
            "ts",
            "active",
            "partition",
            "slot",
        }
    ),
)


def _redact_firmware_info(value: Any, context: _RedactionContext) -> Any:
    """Redact switchInfo.firmwareInfo partitions while keeping version/size/times."""
    if value is None:
        return None
    if isinstance(value, list):
        return [
            _redact_allowlisted_mapping(item, _SWITCH_FIRMWARE_PARTITION_SPEC, context)
            if isinstance(item, Mapping)
            else _REDACTED
            for item in value
        ]
    if not isinstance(value, Mapping):
        return _REDACTED

    redacted: dict[str, Any] = {}
    for key, item in value.items():
        redacted_key = _redact_key(key, context)
        key_lower = key.lower() if isinstance(key, str) else ""
        if isinstance(item, (Mapping, list)):
            redacted[redacted_key] = _redact_firmware_info(item, context)
        elif key_lower in _SWITCH_FIRMWARE_PARTITION_SPEC.scalar_keys:
            redacted[redacted_key] = _redact_scalar(item, context)
        else:
            redacted[redacted_key] = _REDACTED
    return redacted


# Keys that are sensitive only when they appear under a WireGuard peer record.
_WG_PEER_SENSITIVE_KEYS: Final = frozenset(
    {
        "name",
        "allowedips",
        "publickey",
        "uid",
        "devid",
    }
)

# Keys that are sensitive only when they appear under a speed-test record.
_SPEEDTEST_SENSITIVE_KEYS: Final = frozenset(
    {
        "publicip",
        "host",
        "ip",
        "name",
    }
)

_ALARM_SENSITIVE_KEYS: Final = frozenset(
    {
        "device",
        "message",
        "p.device.name",
        "p.device.mac",
        "p.device.ip",
        "p.device.real.ip",
        "p.device.guid",
        "p.device.macvendor",
        "p.dest.domain",
        "p.dest.name",
        "p.dest.app",
        "p.dest.ip",
        "p.dest.latitude",
        "p.dest.longitude",
    }
)

_SWITCH_INFO_RECORD_SPEC: Final = _AllowlistSpec(
    scalar_keys=frozenset(
        {
            "ts",
            "sysuptime",
            "procuptime",
            "version",
            "model",
            "fwswitchlastupdated",
            "epoch",
            "lastconfigts",
            "lastconfigapplyts",
            "activebranch",
            "buildtime",
            "aclcount",
            "maxaclcount",
            "aclnecessarycount",
            "aclaccountingcount",
            "dhcpsnp",
            "systemled",
            "faultled",
            "snosbspversion",
            "healthy",
        }
    ),
    mac_keys=frozenset({"mac"}),
    nested_specs={
        "systemstatus": _AllowlistSpec(
            scalar_keys=frozenset(
                {
                    "firmwareversion",
                    "modelname",
                    "uptime",
                    "systemdatetime",
                    "budgetutil",
                    "powerdraw",
                    "hardwareversion",
                    "fanstatus",
                    "temperature",
                    "protocolversion",
                }
            ),
            mac_keys=frozenset({"macaddress"}),
            nested_specs={
                "cpuutil": _AllowlistSpec(
                    scalar_keys=frozenset(
                        {
                            "usr",
                            "nice",
                            "sys",
                            "iowait",
                            "irq",
                            "soft",
                            "steal",
                            "guest",
                            "idle",
                        }
                    )
                ),
                "memutil": _AllowlistSpec(
                    scalar_keys=frozenset(
                        {"total", "used", "free", "shared", "buffers"}
                    )
                ),
            },
        ),
    },
    list_specs={
        "mac_addresses": _AllowlistSpec(
            scalar_keys=frozenset({"vlanid", "portid"}),
            mac_keys=frozenset({"mac"}),
        ),
        "lldps": _AllowlistSpec(
            scalar_keys=frozenset({"port", "chassis_type", "remote_type"}),
            mac_keys=frozenset({"chassis_id"}),
            nested_specs={
                "capability_enabled": _AllowlistSpec(
                    scalar_keys=frozenset({"bridge", "wlan_access_point", "router"})
                )
            },
        ),
        "ports": _AllowlistSpec(
            scalar_keys=frozenset(
                {
                    "port",
                    "linkup",
                    "linkspeed",
                    "poestatus",
                    "txbytes",
                    "rxbytes",
                    "txdiscardframes",
                    "rxdiscardframes",
                    "txerrorframes",
                    "rxerrorframes",
                    "txunicastframes",
                    "rxunicastframes",
                    "txmulticastframes",
                    "rxmulticastframes",
                    "txbroadcastframes",
                    "rxbroadcastframes",
                    "statssincets",
                    "mtu",
                    "connectortype",
                    "nominalbitrate",
                    "vendoroui",
                }
            ),
            nested_specs={
                "stp": _AllowlistSpec(scalar_keys=frozenset({"portrole", "portstate"}))
            },
        ),
    },
    custom_handlers={"firmwareinfo": _redact_firmware_info},
)

# Top-level sections that are not relevant to the wireless/AP7 investigation
# and carry a large amount of sensitive data (personal names, traffic flows,
# usage history, metrics). These are dropped entirely from the export rather
# than redacted, which preserves traceability in the retained sections while
# removing the bulk of the sensitive data.
_EXCLUDED_TOP_LEVEL_KEYS: Final = frozenset(
    {
        "usertags",
        "internetspeedtestresults",
        "systemflows",
        "last60",
        "last30",
        "newlast24",
        "last12months",
        "latestallstateevents",
        "lateststateeventserror",
        "networkmonitorevents",
        "customizedcategories",
        "devicetags",
        "tags",
        "sysmetrics",
        "monthlydatausage",
        "monthlydatausageonwans",
        "networkmetrics",
        # Direction 2 privacy gate (CP1): raw scan findings, usage plans, block
        # summaries and UPnP/host detail never enter init diagnostics. Summaries
        # are published on HA state instead, bounded by the D9 byte budget.
        "weakpasswordscanresult",
        "datausageplan",
        "recentblockstatsaggr",
        "dailyinboundblockstats",
    }
)

# Keys masked wherever they appear, in either camelCase or snake_case form.
# Selected DoH endpoints name the household's resolvers, and host-discovery
# timestamps fingerprint when each device was first seen. Neither is caught by
# the scalar patterns (public DoH domains, numeric timestamps), so they are
# masked by key instead of by pattern.
_MASKED_VALUE_KEYS: Final = frozenset(
    {
        "selectedservers",
        "doh_servers",
        "dohservers",
        "firstfound",
        "first_found",
    }
)

# Alphanumeric guards instead of \b so `ap_<MAC>` matches after `_`, while
# keeping prefixes like `mac:<MAC>` from matching mid-prefix (`ac:...`).
_MAC_RE: Final = re.compile(
    r"(?i)(?<![0-9a-z])"
    r"(?:(?:[0-9a-f]{2}:){5}|(?:[0-9a-f]{2}-){5})[0-9a-f]{2}"
    r"(?![0-9a-z])"
)
_IPV4_RE: Final = re.compile(r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b")
# A compressed or full IPv6 address: at least three colon-separated groups, so it
# cannot be confused with a MAC (six byte groups) or with a `host:port` pair.
# An embedded IPv4 tail is allowed because a mapped address carries one.
_IPV6_RE: Final = re.compile(
    r"(?i)(?<![0-9a-f:])"
    r"(?:"
    # An IPv6-mapped IPv4 address ends in a dotted quad. Ordered first because the
    # hex-group alternatives below would otherwise stop before the dots and match
    # only a prefix of the address.
    r"(?:[0-9a-f]{1,4}:)+(?:[0-9]{1,3}\.){3}[0-9]{1,3}"
    r"|::(?:[0-9a-f]{1,4}:)*(?:[0-9]{1,3}\.){3}[0-9]{1,3}"
    r"|(?:[0-9a-f]{1,4}:){7}[0-9a-f]{1,4}"
    r"|(?:[0-9a-f]{1,4}:){1,7}:"
    r"|(?:[0-9a-f]{1,4}:){1,6}:[0-9a-f]{1,4}"
    r"|(?:[0-9a-f]{1,4}:){1,5}(?::[0-9a-f]{1,4}){1,2}"
    r"|(?:[0-9a-f]{1,4}:){1,4}(?::[0-9a-f]{1,4}){1,3}"
    r"|(?:[0-9a-f]{1,4}:){1,3}(?::[0-9a-f]{1,4}){1,4}"
    r"|(?:[0-9a-f]{1,4}:){1,2}(?::[0-9a-f]{1,4}){1,5}"
    r"|[0-9a-f]{1,4}:(?::[0-9a-f]{1,4}){1,6}"
    r"|::(?:[0-9a-f]{1,4}:){0,6}[0-9a-f]{1,4}"
    r"|::"
    r")"
    # A trailing `.` would mean the match stopped inside a mapped address, and a
    # trailing hex digit or colon would mean it stopped inside a group.
    r"(?![0-9a-f:.])"
)
_JWT_RE: Final = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")
_EMAIL_RE: Final = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
# Matches a private/internal domain suffix (e.g. "int.ccpk.us", "ha.ccpk.us")
# and any subdomains of it (e.g. "www.googleapis.com.int.ccpk.us").
_DOMAIN_SUFFIX_RE: Final = re.compile(
    r"(?i)(?:[a-z0-9-]+\.)*[a-z0-9-]+\.(?:ccpk\.us|local|lan|internal|home)"
)

_REDACTION_PATTERNS: Final[tuple[tuple[str, re.Pattern[str]], ...]] = (
    ("JWT", _JWT_RE),
    ("MAC", _MAC_RE),
    # IPv6 before IPv4: an IPv6-mapped IPv4 address (`::ffff:203.0.113.7`) is one
    # address, and matching the IPv4 tail first would leave the prefix standing.
    ("IP", _IPV6_RE),
    ("IP", _IPV4_RE),
    ("EMAIL", _EMAIL_RE),
    ("DOMAIN", _DOMAIN_SUFFIX_RE),
)


class _RedactionContext:
    """Per-call token registry keeping distinct sensitive identities consistent."""

    def __init__(self) -> None:
        self._tokens: dict[tuple[str, str], str] = {}
        self._counters: dict[str, int] = {}

    def token_for(self, kind: str, raw_value: str) -> str:
        """Return a deterministic numbered placeholder for one matched value."""
        normalized = raw_value.replace("-", ":").lower() if kind == "MAC" else raw_value
        cache_key = (kind, normalized)
        if (existing := self._tokens.get(cache_key)) is not None:
            return existing
        next_index = self._counters.get(kind, 0) + 1
        self._counters[kind] = next_index
        token = f"**REDACTED_{kind}_{next_index}**"
        self._tokens[cache_key] = token
        return token

    def _replace_match(self, kind: str, match: re.Match[str]) -> str:
        return self.token_for(kind, match.group(0))

    def redact_text(self, text: str) -> str:
        """Replace pattern matches in text with deterministic numbered tokens."""
        redacted = text
        for kind, pattern in _REDACTION_PATTERNS:
            redacted = pattern.sub(partial(self._replace_match, kind), redacted)
        return redacted

    def redact_sensitive_value(self, value: Any) -> Any:
        """Redact a sensitive-key value, keeping MAC identity across references."""
        if isinstance(value, str):
            stripped = value.strip()
            if _MAC_RE.fullmatch(stripped) is not None:
                return self.token_for("MAC", stripped)
        return _REDACTED


def _redact_scalar(value: Any, context: _RedactionContext | None = None) -> Any:
    """Redact sensitive value patterns from a scalar string."""
    if not isinstance(value, str):
        return value
    if context is not None:
        return context.redact_text(value)
    redacted = value
    for _, pattern in _REDACTION_PATTERNS:
        redacted = pattern.sub(_REDACTED, redacted)
    return redacted


def redact_scalar(value: Any) -> Any:
    """Redact sensitive value patterns from one scalar.

    Public so the normalized-snapshot redaction can reuse the same patterns
    instead of keeping a second, drifting copy.
    """
    return _redact_scalar(value)


def _redact_host(host: Mapping[str, Any], context: _RedactionContext) -> dict[str, Any]:
    """Redact one host record."""
    return {
        _redact_key(key, context): (
            _REDACTED
            if key.lower() in _MASKED_VALUE_KEYS
            else context.redact_sensitive_value(value)
            if key.lower() in _SENSITIVE_KEYS or key.lower() in _HOST_SENSITIVE_KEYS
            else _redact_payload(value, context, _is_host=key.lower() == "policy")
        )
        for key, value in host.items()
    }


def _redact_wg_peer(
    peer: Mapping[str, Any], context: _RedactionContext
) -> dict[str, Any]:
    """Redact one WireGuard peer record."""
    return {
        _redact_key(key, context): (
            context.redact_sensitive_value(value)
            if key.lower() in _WG_PEER_SENSITIVE_KEYS
            else _redact_payload(value, context, _is_wg_peer=True)
        )
        for key, value in peer.items()
    }


def _redact_speedtest(
    record: Mapping[str, Any], context: _RedactionContext
) -> dict[str, Any]:
    """Redact one speed-test record."""
    return {
        _redact_key(key, context): (
            context.redact_sensitive_value(value)
            if key.lower() in _SPEEDTEST_SENSITIVE_KEYS
            else _redact_payload(value, context, _is_speedtest=True)
        )
        for key, value in record.items()
    }


def _redact_alarm(
    record: Mapping[str, Any], context: _RedactionContext
) -> dict[str, Any]:
    """Redact sensitive alarm values while retaining useful identifiers."""
    return {
        _redact_key(key, context): (
            value
            if key.lower() in {"aid", "type", "state"}
            else context.redact_sensitive_value(value)
            if key.lower() in _ALARM_SENSITIVE_KEYS
            else _redact_payload(value, context)
        )
        for key, value in record.items()
    }


def _redact_payload(
    value: Any,
    context: _RedactionContext,
    *,
    _is_host: bool = False,
    _is_wg_peer: bool = False,
    _is_speedtest: bool = False,
) -> Any:
    """Recursively redact a portion of the init payload."""
    if isinstance(value, Mapping):
        return {
            _redact_key(key, context): _redact_value(
                key,
                value,
                context,
                _is_host=_is_host,
                _is_wg_peer=_is_wg_peer,
                _is_speedtest=_is_speedtest,
            )
            for key, value in value.items()
        }
    if isinstance(value, list):
        return [
            _redact_payload(
                item,
                context,
                _is_host=_is_host,
                _is_wg_peer=_is_wg_peer,
                _is_speedtest=_is_speedtest,
            )
            for item in value
        ]
    return _redact_scalar(value, context)


def _redact_key(key: Any, context: _RedactionContext) -> Any:
    """Redact sensitive value patterns from a dict key."""
    if not isinstance(key, str):
        return key
    return context.redact_text(key)


def _redact_value(
    key: str,
    value: Any,
    context: _RedactionContext,
    *,
    _is_host: bool,
    _is_wg_peer: bool,
    _is_speedtest: bool,
) -> Any:
    """Redact one key/value pair based on its context."""
    key_lower = key.lower()

    if key_lower in _SENSITIVE_KEYS:
        return context.redact_sensitive_value(value)

    if key_lower in _MASKED_VALUE_KEYS:
        return _REDACTED

    if _is_host and key_lower in _HOST_SENSITIVE_KEYS:
        return context.redact_sensitive_value(value)
    if _is_wg_peer and key_lower in _WG_PEER_SENSITIVE_KEYS:
        return context.redact_sensitive_value(value)
    if _is_speedtest and key_lower in _SPEEDTEST_SENSITIVE_KEYS:
        return context.redact_sensitive_value(value)

    # Recurse into nested structures, propagating context.
    if isinstance(value, Mapping):
        return {
            _redact_key(nested_key, context): _redact_value(
                nested_key,
                nested_value,
                context,
                _is_host=_is_host,
                _is_wg_peer=_is_wg_peer,
                _is_speedtest=_is_speedtest,
            )
            for nested_key, nested_value in value.items()
        }
    if isinstance(value, list):
        return [
            _redact_payload(
                item,
                context,
                _is_host=_is_host,
                _is_wg_peer=_is_wg_peer,
                _is_speedtest=_is_speedtest,
            )
            for item in value
        ]
    return _redact_scalar(value, context)


def _redact_error_item(item: Any, context: _RedactionContext) -> Any:
    """Redact one diagnostics ``errors`` entry while keeping the error count.

    Free-text strings may carry names or addresses, so every string becomes
    ``**REDACTED**``. Non-string scalars (numbers, bools, None) keep the
    standard scalar handling.
    """
    if isinstance(item, str):
        return _REDACTED
    if isinstance(item, (Mapping, list)):
        return _REDACTED
    return _redact_scalar(item, context)


def _redact_allowlisted_mapping(
    mapping: Mapping[str, Any],
    spec: _AllowlistSpec,
    context: _RedactionContext,
) -> dict[str, Any]:
    """Redact one mapping using a strict key allowlist.

    Keys outside the allowlist retain their key name (with pattern redaction)
    while their values become ``**REDACTED**``.
    """
    redacted: dict[str, Any] = {}
    for key, value in mapping.items():
        redacted_key = _redact_key(key, context)
        key_lower = key.lower() if isinstance(key, str) else ""

        if key_lower in spec.mac_keys:
            redacted[redacted_key] = context.redact_sensitive_value(value)
        elif key_lower in spec.custom_handlers:
            redacted[redacted_key] = spec.custom_handlers[key_lower](value, context)
        elif key_lower in spec.nested_specs:
            if value is None:
                redacted[redacted_key] = None
            elif isinstance(value, Mapping):
                redacted[redacted_key] = _redact_allowlisted_mapping(
                    value, spec.nested_specs[key_lower], context
                )
            else:
                redacted[redacted_key] = _REDACTED
        elif key_lower in spec.list_specs:
            if value is None:
                redacted[redacted_key] = None
            elif isinstance(value, list):
                item_spec = spec.list_specs[key_lower]
                redacted[redacted_key] = [
                    _redact_allowlisted_mapping(item, item_spec, context)
                    if isinstance(item, Mapping)
                    else _REDACTED
                    for item in value
                ]
            else:
                redacted[redacted_key] = _REDACTED
        elif key_lower in spec.scalar_list_keys:
            if value is None:
                redacted[redacted_key] = None
            elif isinstance(value, list):
                redacted[redacted_key] = [
                    _redact_error_item(item, context) for item in value
                ]
            else:
                redacted[redacted_key] = _REDACTED
        elif key_lower in spec.scalar_keys:
            if isinstance(value, (Mapping, list)):
                redacted[redacted_key] = _REDACTED
            else:
                redacted[redacted_key] = _redact_scalar(value, context)
        else:
            redacted[redacted_key] = _REDACTED
    return redacted


def _redact_switch_topology(value: Any, context: _RedactionContext) -> Any:
    """Redact switchTopology using a strict allowlist."""
    if value is None:
        return None
    if not isinstance(value, Mapping):
        return _REDACTED
    return _redact_allowlisted_mapping(value, _SWITCH_TOPOLOGY_SPEC, context)


def _redact_switch_info(value: Any, context: _RedactionContext) -> Any:
    """Redact switchInfo using a strict allowlist."""
    if value is None:
        return None
    if not isinstance(value, Mapping):
        return _REDACTED

    redacted: dict[str, Any] = {}
    for key, item in value.items():
        redacted_key = _redact_key(key, context)
        key_lower = key.lower() if isinstance(key, str) else ""
        if key_lower == "info":
            if item is None:
                redacted[redacted_key] = None
            elif isinstance(item, Mapping):
                redacted[redacted_key] = {
                    _redact_key(switch_key, context): (
                        _redact_allowlisted_mapping(
                            switch_record, _SWITCH_INFO_RECORD_SPEC, context
                        )
                        if isinstance(switch_record, Mapping)
                        else _REDACTED
                    )
                    for switch_key, switch_record in item.items()
                }
            else:
                redacted[redacted_key] = _REDACTED
        elif key_lower == "errors":
            if item is None:
                redacted[redacted_key] = None
            elif isinstance(item, list):
                redacted[redacted_key] = [
                    _redact_error_item(err, context) for err in item
                ]
            else:
                redacted[redacted_key] = _REDACTED
        else:
            redacted[redacted_key] = _REDACTED
    return redacted


def redact_runtime_init_payload(payload: Mapping[str, Any]) -> dict[str, Any]:
    """Return a best-effort redacted copy of the raw runtime init payload."""
    context = _RedactionContext()
    redacted: dict[str, Any] = {}
    for key, value in payload.items():
        key_lower = key.lower()

        if key_lower in _EXCLUDED_TOP_LEVEL_KEYS:
            continue

        if key_lower == "hosts":
            redacted[key] = [
                _redact_host(host, context) if isinstance(host, Mapping) else host
                for host in value
            ]
            continue
        if key_lower == "wgpeers":
            redacted[key] = [
                _redact_wg_peer(peer, context) if isinstance(peer, Mapping) else peer
                for peer in value
            ]
            continue
        if key_lower == "awgpeers":
            redacted[key] = [
                _redact_wg_peer(peer, context) if isinstance(peer, Mapping) else peer
                for peer in value
            ]
            continue
        if key_lower == "internetspeedtestresults":
            redacted[key] = [
                _redact_speedtest(record, context)
                if isinstance(record, Mapping)
                else record
                for record in value
            ]
            continue
        if key_lower == "newalarms":
            redacted[key] = [
                _redact_alarm(alarm, context) if isinstance(alarm, Mapping) else alarm
                for alarm in value
            ]
            continue
        if key_lower == "switchtopology":
            redacted[_redact_key(key, context)] = _redact_switch_topology(
                value, context
            )
            continue
        if key_lower == "switchinfo":
            redacted[_redact_key(key, context)] = _redact_switch_info(value, context)
            continue
        if key_lower == "scan" and isinstance(value, Mapping):
            # The UPnP subtree carries private IPs, ports and descriptions.
            # Drop only that subtree; the rest of the scan section keeps the
            # standard redaction. `_EXCLUDED_TOP_LEVEL_KEYS` only matches
            # top-level keys, so the nested drop happens here.
            redacted[key] = _redact_payload(
                {
                    sub_key: sub_value
                    for sub_key, sub_value in value.items()
                    if not (isinstance(sub_key, str) and sub_key.lower() == "upnp")
                },
                context,
            )
            continue

        redacted[_redact_key(key, context)] = _redact_value(
            key,
            value,
            context,
            _is_host=False,
            _is_wg_peer=False,
            _is_speedtest=False,
        )
    return redacted
