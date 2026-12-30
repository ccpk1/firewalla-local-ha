"""Redaction for the normalized runtime snapshot published in diagnostics.

Diagnostics are pasted into public issues, and the normalized snapshot carries
the same personal data as the raw init payload in a friendlier shape: who lives
in the house (user, group and host names), what their devices are called, their
MAC and IP addresses, the appliance serial number and DDNS name, and the public
IP and ISP from the last speed tests. ``async_redact_data`` cannot do this on its
own, because it matches the config-entry keys it is given rather than the shape
of this payload.

Two passes run over every value:

- key names are matched against the sets below, so a field keeps being redacted
  if it moves within the snapshot
- scalars are scrubbed for MAC addresses, IPv4 addresses, emails, JWTs and known
  domain suffixes, so a field nobody listed still loses its identifying content

Counts, identifiers of the box's own objects (``rule_id``, ``alarm_id``) and
network UUIDs are kept on purpose: they are what makes a report diagnosable, and
they name nothing on their own. Treat the result as reduced sensitivity rather
than as a guarantee -- the payload shape is not a published contract.

Raw protocol records are the one exception to "redact, do not drop": they are
omitted, because they duplicate the normalized fields beside them and are large.
See ``_OMITTED_RECORD_KEYS``.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from .init_payload_redaction import redact_scalar

_REDACTED: Final = "**REDACTED**"
_OMITTED: Final = "**OMITTED**"

# Keys that name a person, a device, or an address wherever they appear.
_IDENTIFYING_KEYS: Final = frozenset(
    {
        "affiliated_group_name",
        "associated_host_macs",
        "associated_host_names",
        "ddns",
        "dhcp_name",
        "device_id",
        "device_ip",
        "device_name",
        # Selected DoH endpoints name the household's resolvers. No scalar
        # pattern catches a public resolver domain, so they are masked by key
        # in both snake_case and camelCase forms.
        "doh_servers",
        "dohservers",
        # A rule hit's `destination` is the same class of value as the `target`
        # it matched: a domain, or an address. Measured on a live rule hit, it
        # repeats the domain the rule names.
        "destination",
        "dns_domain",
        "dns_fqdn",
        "dns_hostname",
        # Host-discovery timestamps fingerprint when each device was first seen.
        # Numeric, so only a key set catches them; kept in both forms.
        "first_found",
        "firstfound",
        "group_name",
        "host",
        "host_id",
        "host_ip",
        "host_name",
        "ip_address",
        "isp",
        "mac",
        # An alarm's message names the host it is about, e.g. "kadens-phone
        # watched example.com", which is why the raw-payload pass already treats
        # it as sensitive (`_ALARM_SENSITIVE_KEYS`).
        "message",
        "name",
        "network_name",
        "peer_id",
        "public_ip",
        "public_ips",
        "remote_host",
        "remote_ip",
        "remote_latitude",
        "remote_longitude",
        "serial_number",
        "selected_servers",
        "selectedservers",
        "server_host",
        "server_id",
        "server_location",
        "server_sponsor",
        "target",
        "target_name",
        "wan_ip",
        "wan_ips",
    }
)

# Keys holding a list of identifiers rather than a name: redacted as a whole so
# the count survives without publishing the values.
_IDENTIFIER_LIST_KEYS: Final = frozenset(
    {
        "applies_to",
        "scope",
        "tag_refs",
        "user_ids",
        "group_ids",
    }
)

# Raw protocol records are omitted rather than redacted. They duplicate the
# normalized fields beside them -- a 193-rule capture carried 57.7 KB of rule
# records whose `action`, `target`, `type`, `scope` and counters are all already
# published in normalized form -- so publishing them adds noise to a report
# without adding an answer. They were added to investigate fields the model does
# not surface yet, which is a local task, not a public-issue one.
#
# The marker keeps the fact that they existed, because a reader triaging a report
# needs to know something was withheld rather than absent.
_OMITTED_RECORD_KEYS: Final = frozenset(
    {
        "raw_payload",
        "raw_update_payload",
    }
)


def _redact_value(key: str, value: Any) -> Any:
    """Redact one key/value pair, recursing into containers."""
    key_lower = key.lower()

    if key_lower in _OMITTED_RECORD_KEYS:
        if isinstance(value, Mapping):
            return f"{_OMITTED} ({len(value)} raw protocol keys)"
        return _OMITTED

    # The key name is checked before recursing, so a listed field that happens to
    # hold a mapping is redacted as a whole. `appliance_runtime.public_ips` is one:
    # recursing first left it to the scalar patterns, which cover IPv4 but not
    # IPv6, so an IPv6-only public address survived.
    if key_lower in _IDENTIFYING_KEYS or key_lower in _IDENTIFIER_LIST_KEYS:
        if value is None or value == [] or value == {}:
            return value
        return _REDACTED

    if isinstance(value, Mapping):
        return redact_runtime_snapshot(value)

    if isinstance(value, list | tuple):
        return [_redact_value(key, item) for item in value]

    return redact_scalar(value)


def redact_runtime_snapshot(snapshot: Mapping[str, Any]) -> dict[str, Any]:
    """Return a redacted copy of the normalized runtime snapshot."""
    return {key: _redact_value(key, value) for key, value in snapshot.items()}
