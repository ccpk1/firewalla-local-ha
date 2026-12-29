"""Typed models for Firewalla Local."""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta, tzinfo
from enum import StrEnum
from typing import Final, NotRequired, TypedDict

from cronsim import CronSim, CronSimError

from .const import (
    RULE_ACTION_ALLOW,
    RULE_ACTION_BLOCK,
    RULE_ACTION_DISTURB,
    RULE_ACTION_QOS,
    RULE_ACTION_ROUTE,
    RULE_PURPOSE_DAP,
    RULE_PURPOSE_FAMILY,
    RULE_PURPOSE_FIREWALL,
    RULE_PURPOSE_PORT_FORWARDING,
    RULE_STATE_REASON_DISABLED,
    RULE_STATE_REASON_ENABLED,
    RULE_STATE_REASON_OFF_SCHEDULE,
    RULE_STATE_REASON_ON_SCHEDULE,
    RULE_STATE_REASON_PAUSED,
    RULE_STATE_REASON_TIME_LIMIT_ACTIVE,
    RULE_STATE_REASON_TIME_LIMIT_REACHED,
    RULE_TARGET_TAG,
    RULE_TARGET_TYPE_CATEGORY,
    RULE_TARGET_TYPE_DNS,
    RULE_TARGET_TYPE_IP,
    RULE_TARGET_TYPE_MAC,
    RULE_TARGET_TYPE_NETWORK,
    MembershipKind,
)
from .utils.mac import normalize_mac_address
from .utils.values import iso_instant, normalized_bool

_RAW_UPDATE_IDLE_TS_KEY: Final = "idleTs"
_RAW_UPDATE_NOTES_KEY: Final = "notes"
_RAW_UPDATE_CUSTOM_NAME_KEY: Final = "_name"
_RAW_UPDATE_CRON_TIME_KEY: Final = "cronTime"
_RAW_UPDATE_APP_TIME_USAGE_KEY: Final = "appTimeUsage"
_RAW_UPDATE_APP_TIME_USED_KEY: Final = "appTimeUsed"
_RAW_UPDATE_LOCAL_PORT_KEY: Final = "localPort"
_RAW_UPDATE_PROTOCOL_KEY: Final = "protocol"
_RAW_UPDATE_TRUST_KEY: Final = "trust"
_RAW_UPDATE_USE_BF_KEY: Final = "useBf"
_RAW_UPDATE_UPNP_KEY: Final = "upnp"
_RAW_UPDATE_QDISC_KEY: Final = "qdisc"
_RAW_UPDATE_RATE_LIMIT_KEY: Final = "rateLimit"
_RAW_UPDATE_TRAFFIC_DIRECTION_KEY: Final = "trafficDirection"
_RAW_UPDATE_APP_NAME_KEY: Final = "app_name"
_RAW_ALARM_DEVICE_MAC_KEY: Final = "p.device.mac"
_RAW_UPDATE_APP_UID_KEY: Final = "app_uid"
_RAW_UPDATE_DISTURB_LEVEL_KEY: Final = "disturbLevel"
_RAW_UPDATE_DISTURB_METHOD_KEY: Final = "disturbMethod"
_RAW_UPDATE_DURATION_KEY: Final = "duration"
_RAW_UPDATE_AUTO_DELETE_WHEN_EXPIRES_KEY: Final = "autoDeleteWhenExpires"
_RAW_UPDATE_ALARM_ID_KEY: Final = "aid"
_STATUS_DISABLED: Final = "disabled"
_STATUS_ENABLED: Final = "enabled"
# `ltype` is the box's own discriminator between a record it stopped and one it
# let through: "audit" is blocked, "flow" is regular.
_FLOW_LTYPE_BLOCKED: Final = "audit"
_TEMPLATE_DATA_ACTION_KEY: Final = "action"
_TEMPLATE_DATA_DNSMASQ_ONLY_KEY: Final = "dnsmasq_only"
_TEMPLATE_DATA_NAME_KEY: Final = "name"
_TEMPLATE_DATA_SCOPE_KEY: Final = "scope"
_TEMPLATE_DATA_SOURCE_RULE_ID_KEY: Final = "source_rule_id"
_TEMPLATE_DATA_TAG_REFS_KEY: Final = "tag_refs"
_TEMPLATE_DATA_TARGET_KEY: Final = "target"
_TEMPLATE_DATA_TARGET_TYPE_KEY: Final = "target_type"
_TEMPLATE_DATA_USE_BF_KEY: Final = "use_bf"
_TEMPLATE_DATA_ALARM_ID_KEY: Final = "alarm_id"
_CREATE_PAYLOAD_ACTION_KEY: Final = "action"
_CREATE_PAYLOAD_APP_TIME_USAGE_KEY: Final = "appTimeUsage"
_CREATE_PAYLOAD_DISTURB_LEVEL_KEY: Final = "disturbLevel"
_CREATE_PAYLOAD_DISTURB_METHOD_KEY: Final = "disturbMethod"
_CREATE_PAYLOAD_DNSMASQ_ONLY_KEY: Final = "dnsmasq_only"
_CREATE_PAYLOAD_DURATION_KEY: Final = "duration"
_CREATE_PAYLOAD_SCOPE_KEY: Final = "scope"
_CREATE_PAYLOAD_TAG_KEY: Final = "tag"
_CREATE_PAYLOAD_TARGET_KEY: Final = "target"
_CREATE_PAYLOAD_TRUST_KEY: Final = "trust"
_CREATE_PAYLOAD_TYPE_KEY: Final = "type"
_CREATE_PAYLOAD_UPDATED_TIME_KEY: Final = "updatedTime"
_CREATE_PAYLOAD_USE_BF_KEY: Final = "useBf"
_CREATE_PAYLOAD_ALARM_ID_KEY: Final = "aid"
_INTERNAL_IDENTIFIER_SEPARATOR: Final = "-"
_PRETTIFIED_TARGET_SEPARATOR: Final = "_"
_PRETTIFIED_TARGET_REPLACEMENT: Final = " "
_TARGET_LIST_PREFIX: Final = "TL-"
_APP_CATEGORY_TARGET_PREFIX: Final = "TLX-"
_WEEKDAY_LABELS: Final = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_WEEKDAY_ORDER: Final = {
    weekday: index for index, weekday in enumerate(_WEEKDAY_LABELS)
}
_SUPPORTED_SWITCH_RULE_ACTIONS: Final = frozenset(
    {
        RULE_ACTION_ALLOW,
        RULE_ACTION_BLOCK,
        RULE_ACTION_DISTURB,
        RULE_ACTION_QOS,
        RULE_ACTION_ROUTE,
    }
)
_SUPPORTED_SWITCH_RULE_PURPOSES: Final = frozenset({None, RULE_PURPOSE_PORT_FORWARDING})
_EXCLUDED_SWITCH_RULE_PURPOSES: Final = frozenset(
    {RULE_PURPOSE_DAP, RULE_PURPOSE_FAMILY, RULE_PURPOSE_FIREWALL}
)


class FirewallaRuleTemplateDict(TypedDict):
    """Serialized config-entry storage shape for a rule template.

    ``alarm_id`` is present only for templates created from an alarm.
    """

    source_rule_id: str
    name: str
    action: str
    target: str
    target_type: str
    scope: list[str]
    tag_refs: list[str]
    dnsmasq_only: bool | None
    use_bf: bool
    alarm_id: NotRequired[str]


class FirewallaRuleCreatePayload(TypedDict, total=False):
    """Confirmed create payload shape for a Firewalla rule template."""

    action: str
    appTimeUsage: dict[str, object]
    disturbLevel: str
    disturbMethod: dict[str, object]
    duration: str
    scope: list[str]
    target: str
    trust: str
    type: str
    updatedTime: float
    useBf: bool
    tag: list[str]
    dnsmasq_only: bool
    aid: str


def _looks_like_internal_identifier(value: str) -> bool:
    """Return whether a target value looks like an internal Firewalla identifier."""
    segments = value.split(_INTERNAL_IDENTIFIER_SEPARATOR)
    if len(segments) == 5 and all(segments):
        expected_lengths = (8, 4, 4, 4, 12)
        segment_lengths_match = all(
            len(segment) == length
            for segment, length in zip(segments, expected_lengths, strict=True)
        )
        if segment_lengths_match:
            return all(
                character in "0123456789abcdefABCDEF"
                for segment in segments
                for character in segment
            )
    return False


def _normalize_ref_values(values: tuple[str, ...]) -> tuple[str, ...]:
    """Return a stable tuple for scope and tag matching."""
    return tuple(sorted(dict.fromkeys(values)))


def _normalized_optional_string(value: object) -> str | None:
    """Return a stripped string when one is present."""
    if not isinstance(value, str):
        return None
    stripped_value = value.strip()
    return stripped_value or None


def _normalized_optional_bool(value: object) -> bool | None:
    """Return a normalized boolean when Firewalla exposes one.

    Delegates to the shared boolean policy, which accepts all four encodings the
    box uses (``bool``, ``0``/``1``, ``"1"``/``"0"``, ``"true"``/``"false"``).
    The previous local version accepted only real booleans and
    ``"true"``/``"false"``, so any field the box sent as ``"0"``/``"1"`` read
    as absent. ``autoDeleteWhenExpires`` is such a field: it has no caller today,
    which is why this was a trap rather than a live defect.
    """
    return normalized_bool(value)


def _normalized_metadata_value(value: object) -> object | None:
    """Return a JSON-like metadata value when it is safe to expose."""
    if isinstance(value, str):
        return _normalized_optional_string(value)
    if isinstance(value, (bool, int, float, dict, list)):
        return value
    return None


def _normalized_optional_dict(value: object) -> dict[str, object] | None:
    """Return a dictionary payload when the value is a mapping-like dict."""
    if not isinstance(value, dict):
        return None

    normalized: dict[str, object] = {}
    for key, nested_value in value.items():
        if not isinstance(key, str):
            continue
        if (normalized_value := _normalized_metadata_value(nested_value)) is None:
            continue
        normalized[key] = normalized_value

    return normalized or None


def _build_cron_sim(
    expression: str,
    reference_time: datetime,
    *,
    reverse: bool = False,
) -> CronSim | None:
    """Return a cron iterator for one Firewalla schedule expression."""
    try:
        return CronSim(expression, reference_time, reverse=reverse)
    except CronSimError:
        return None


def _reference_datetime(
    reference_ts: float | None,
    time_zone: tzinfo | None,
) -> datetime:
    """Return the schedule reference time in the requested timezone."""
    seed_ts = time.time() if reference_ts is None else reference_ts
    return datetime.fromtimestamp(seed_ts, time_zone or UTC)


@dataclass(slots=True)
class FirewallaSystemInfo:
    """Basic system information for a Firewalla appliance."""

    host: str
    name: str
    model: str | None
    serial_number: str | None
    software_version: str | None


@dataclass(slots=True, frozen=True)
class FirewallaApplianceIdentityInput:
    """Protocol-facing appliance identity input extracted from one payload."""

    host: str
    group_name: str | None
    device_name: str | None
    model: str | None
    serial_number: str | None
    software_version: str | None


@dataclass(slots=True, frozen=True)
class FirewallaDiskUsageInput:
    """Protocol-facing disk usage input for one system mount."""

    mount: str
    capacity_ratio: float | None
    used_bytes: float | None
    size_bytes: float | None


@dataclass(slots=True, frozen=True)
class FirewallaApplianceRuntimeInput:
    """Protocol-facing appliance runtime input extracted from one payload."""

    booting_complete: bool | None = None
    dist_codename: str | None = None
    cloud_connected: bool | None = None
    ddns: str | None = None
    firmware_release_type: str | None = None
    timezone_name: str | None = None
    public_ip: str | None = None
    public_ips: dict[str, str] | None = None
    cpu_usage_1m: float | None = None
    memory_usage_ratio: float | None = None
    total_memory_mb: float | None = None
    uptime_seconds: int | None = None
    fan_speed_rpm: int | None = None
    disk_usages: tuple[FirewallaDiskUsageInput, ...] = ()


@dataclass(slots=True, frozen=True)
class FirewallaWanRouting:
    """How the box distributes traffic across its WAN uplinks.

    The mode is a configuration point rather than something derivable, and it
    decides which of the remaining fields are meaningful: ``primary`` and
    ``standby`` exist only in failover, ``traffic_share_percent`` only in load
    balance. A field the active mode does not use is ``None`` rather than
    invented, so a consumer can tell "not applicable" from "not reported".

    Interfaces are the raw identities (``eth0``, ``pppoe0``); naming them is the
    publish layer's job, as it is everywhere else.
    """

    mode: str
    primary: str | None = None
    standby: str | None = None
    # The app's "auto fallback": return to the primary once it recovers.
    failback: bool | None = None
    # Load-balance share per interface, as the box states it. It is a configured
    # split, not a measurement — nothing in the payload reports observed traffic
    # per WAN.
    traffic_share_percent: dict[str, int] | None = None


@dataclass(slots=True, frozen=True)
class FirewallaSystemPortState:
    """Normalized physical Ethernet port state from nicStates."""

    port: str
    connected: bool
    speed_mbps: int | None = None
    duplex: str | None = None
    mac: str | None = None
    link_drops: int | None = None
    errors: int | None = None


@dataclass(slots=True)
class FirewallaSystemStatus:
    """Normalized system-status state for the Firewalla appliance."""

    booting_complete: bool | None = None
    box_image_codename: str | None = None
    box_image_version: str | None = None
    cloud_connected: bool | None = None
    ddns: str | None = None
    firmware_release_type: str | None = None
    timezone_name: str | None = None
    wan_ip: str | None = None
    wan_ips: dict[str, str] | None = None
    wan_routing: FirewallaWanRouting | None = None
    cpu_usage_1m: float | None = None
    memory_usage_percent: float | None = None
    memory_free_mb: float | None = None
    uptime_seconds: int | None = None
    fan_speed_rpm: int | None = None
    booted_at: datetime | None = None
    disk_usage_percent_by_mount: dict[str, int] | None = None


@dataclass(slots=True)
class FirewallaAccessPointStatus:
    """Normalized system-status state for one AP7 access point."""

    asset_id: str
    name: str | None = None
    model: str | None = None
    channel_5g: str | None = None
    channel_2g: str | None = None
    channel_6g: str | None = None
    led: str | None = None
    tx_power: str | None = None
    tx_power_by_band: dict[str, int] = field(default_factory=dict)
    channel_width_by_band: dict[str, int] = field(default_factory=dict)
    country: str | None = None
    mesh_mode: str | None = None
    timezone: str | None = None
    pause_wifi: bool | None = None
    disable_acl: bool | None = None
    client_count: int | None = None
    firmware_version: str | None = None
    backhaul_state: str | None = None
    upstream_rssi: tuple[int | float, ...] | None = None
    upstream_rx_rate: tuple[int | float, ...] | None = None
    upstream_tx_rate: tuple[int | float, ...] | None = None


@dataclass(slots=True)
class FirewallaSpeedTestResult:
    """Normalized latest internet speed-test result."""

    tested_at_timestamp: float
    download_mbps: float | None
    upload_mbps: float | None
    latency_ms: float | None
    jitter_ms: float | None
    packet_loss_percent: float | None
    download_megabytes: float | None
    upload_megabytes: float | None
    isp: str | None
    public_ip: str | None
    server_country: str | None
    server_host: str | None
    server_id: str | None
    server_location: str | None
    server_sponsor: str | None
    manual: bool | None
    success: bool
    vendor: str | None
    wan_uuid: str | None = None
    wan_name: str | None = None


@dataclass(slots=True, frozen=True)
class FirewallaSpeedTestRecord:
    """Protocol-facing speed-test record extracted from one payload item."""

    tested_at_timestamp: float | None
    download_mbps: float | None
    upload_mbps: float | None
    latency_ms: float | None
    jitter_ms: float | None
    packet_loss_percent: float | None
    download_megabytes: float | None
    upload_megabytes: float | None
    isp: str | None
    public_ip: str | None
    server_country: str | None
    server_host: str | None
    server_id: str | None
    server_location: str | None
    server_sponsor: str | None
    manual: bool | None
    success: bool | None
    vendor: str | None
    wan_uuid: str | None = None


@dataclass(slots=True, frozen=True)
class FirewallaInternetQualitySample:
    """Protocol-facing internet-quality sample extracted from one payload bucket."""

    timestamp: float | None
    target: str | None
    ping_latency_ms: float | None
    ping_latency_max_ms: float | None = None
    ping_latency_median_ms: float | None = None
    ping_latency_min_ms: float | None = None
    ping_packet_loss_percent: float | None = None
    wan_uuid: str | None = None
    wan_name: str | None = None


@dataclass(slots=True, frozen=True)
class FirewallaWanInterface:
    """Normalized WAN interface metadata available in the runtime payload."""

    uuid: str
    name: str
    # The box's own interface name (``eth0``, ``pppoe0``, ``wlan0``). It is a
    # second way to name the WAN for a user looking at the Firewalla app, and
    # it is absent when the identity came from a source that does not state it.
    interface_name: str | None = None


@dataclass(slots=True, frozen=True)
class FirewallaReportTarget:
    """One normalized report target identity."""

    kind: str
    id: str | None = None
    name: str | None = None
    # Only set for a network target. The kind says "a network"; this says which
    # kind of network, which the box distinguishes and the kind must not lose.
    network_kind: str | None = None


@dataclass(slots=True, frozen=True)
class FirewallaReportTimeBasis:
    """One normalized time-basis object used by report services."""

    kind: str
    label: str | None = None
    begin_timestamp: int | None = None
    end_timestamp: int | None = None
    anchor_timestamp: int | None = None
    is_partial: bool | None = None
    boundary_source: str | None = None
    time_zone: str | None = None


@dataclass(slots=True, frozen=True)
class FirewallaReportProvenance:
    """One provenance entry describing how a report section was produced."""

    section: str
    source: str
    source_field: str | None = None
    note: str | None = None


@dataclass(slots=True, frozen=True)
class FirewallaReportWarning:
    """One report warning exposed in response metadata."""

    code: str
    message: str


@dataclass(slots=True, frozen=True)
class FirewallaFlowReportTarget:
    """One resolved flow-report scope, carrying **two** identities on purpose.

    ``kind`` / ``identity_id`` / ``identity_name`` are the caller-facing identity,
    and they follow the integration's identity contract: a device is keyed by MAC, a
    group by its group id, and a **user by its user id** -- the same key the
    watched-user entities use in their unique ids and the same value
    ``get_time_usage`` reports as ``target_id``. ``kind`` is the same machine
    vocabulary every other published target uses, because it is read from
    :data:`SCOPE_SELECTOR_FIELDS`' kind rather than from a request enum.

    ``request_type`` / ``request_target`` are what the flow queries are actually
    asked, which is not always the identity. The box keys flow data by the
    protocol pair ``host`` / ``tag``, and for a user that means the **affiliated
    tag**, not the user id: measured on all 10 users, the affiliated tag returned
    398-578 rollup rows where the user id returned **zero**, and
    ``item=appTimeUsage`` accepts both, so the two endpoints disagree.

    Keeping them apart is what stops a protocol implementation detail from
    becoming the published identity. The affiliated tag is still reported, as a
    *resolution* rather than as the target, so the report remains explicable
    without anyone having to treat it as the answer to "who is this?".
    """

    kind: str
    identity_id: str
    identity_name: str | None
    request_type: str
    request_target: str

    @property
    def is_identity_remapped(self) -> bool:
        """Return whether the protocol target differs from the published identity."""
        return self.request_target != self.identity_id


@dataclass(slots=True, frozen=True)
class FirewallaScopeIdentity:
    """One resolved scope, in the machine vocabulary, before any wire translation.

    The two services that take a scope need the same resolution and different wire
    forms, so the shared part stops here: `kind` is `host` / `group` / `user` /
    `network`, or `all` for the wide case, and `identifier` is the value the *box*
    addresses that scope by -- which for a user is its affiliated tag, not its user id.

    Keeping the affiliated-tag substitution in one place is deliberate. It is the
    easiest thing in this area to get wrong, and a second copy of the rule is how two
    services would come to scope the same request differently.
    """

    kind: str
    identifier: str | None = None


@dataclass(slots=True, frozen=True)
class FirewallaRuleScope:
    """What a created rule applies to, in the two shapes the wire uses.

    They are separate lists because the box keys them separately: `scope` holds host
    MACs, and `tag_refs` holds prefixed references naming a group, a user or a
    network. Both empty is the wide scope -- every host.
    """

    scope: tuple[str, ...] = ()
    tag_refs: tuple[str, ...] = ()


@dataclass(slots=True, frozen=True)
class FirewallaWanDataUsageSample:
    """One normalized WAN data-usage sample point."""

    timestamp: int
    value: int


@dataclass(slots=True, frozen=True)
class FirewallaWanDataUsagePeriod:
    """One normalized WAN data-usage time period."""

    kind: str
    begin_timestamp: int | None = None
    end_timestamp: int | None = None
    anchor_timestamp: int | None = None
    is_partial: bool = False
    boundary_source: str | None = None


@dataclass(slots=True, frozen=True)
class FirewallaWanDataUsage:
    """Normalized WAN data-usage totals for one time period."""

    download_bytes: int | None = None
    upload_bytes: int | None = None

    @property
    def total_bytes(self) -> int | None:
        """Return the combined transfer total when both directions are known."""
        if self.download_bytes is None and self.upload_bytes is None:
            return None
        return (self.download_bytes or 0) + (self.upload_bytes or 0)


@dataclass(slots=True, frozen=True)
class FirewallaWanDataUsageRow:
    """One normalized WAN data-usage row."""

    time_period: FirewallaWanDataUsagePeriod
    usage: FirewallaWanDataUsage
    detail: str = "summary"
    weeks: tuple[FirewallaWanDataUsageRow, ...] = ()
    days: tuple[FirewallaWanDataUsageRow, ...] = ()


@dataclass(slots=True, frozen=True)
class FirewallaWanDataUsageReport:
    """Normalized WAN data-usage report returned for one WAN interface."""

    wan_uuid: str
    wan_name: str | None
    current_month: FirewallaWanDataUsageRow | None = None
    current_week: FirewallaWanDataUsageRow | None = None
    current_day: FirewallaWanDataUsageRow | None = None
    history_months: tuple[FirewallaWanDataUsageRow, ...] = ()
    history_weeks: tuple[FirewallaWanDataUsageRow, ...] = ()
    history_days: tuple[FirewallaWanDataUsageRow, ...] = ()


@dataclass(slots=True, frozen=True)
class FirewallaWanDataPlan:
    """Normalized data-plan cap for one WAN, joined onto usage by UUID."""

    wan_uuid: str
    wan_name: str | None
    total_bytes: int | None = None
    reset_day: int | None = None


@dataclass(slots=True, frozen=True)
class FirewallaBlockedCategorySummary:
    """One blocked-destination category with its host count."""

    destinations: int | None
    host_count: int | None = None


@dataclass(slots=True, frozen=True)
class FirewallaBlockedDestinationsSummary:
    """Newest-window blocked-destination summary for Alarm Active."""

    count: int | None = None
    host_count: int | None = None
    by_category: dict[str, FirewallaBlockedCategorySummary] = field(
        default_factory=dict
    )
    window_start: float | None = None


@dataclass(slots=True, frozen=True)
class FirewallaInboundRegion:
    """One inbound-block region with its blocked count."""

    region: str
    count: int


@dataclass(slots=True, frozen=True)
class FirewallaBlockedInboundSummary:
    """Newest-window blocked-inbound summary for Alarm Active."""

    count: int | None = None
    region_count: int | None = None
    top_regions: tuple[FirewallaInboundRegion, ...] = ()
    window_start: float | None = None


@dataclass(slots=True, frozen=True)
class FirewallaUpnpMapping:
    """One enabled UPnP mapping published on Alarm Active."""

    protocol: str | None = None
    public_port: int | None = None
    private_ip: str | None = None
    private_port: int | None = None
    description: str | None = None


@dataclass(slots=True, frozen=True)
class FirewallaUpnpSummary:
    """Enabled UPnP mapping summary for Alarm Active."""

    count: int = 0
    mappings: tuple[FirewallaUpnpMapping, ...] = ()


@dataclass(slots=True, frozen=True)
class FirewallaWeakPasswordSummary:
    """Newest complete weak-password scan summary for Alarm Active."""

    count: int = 0
    hosts_scanned: int = 0
    weak_hosts: tuple[str, ...] = ()


@dataclass(slots=True, frozen=True)
class FirewallaWanUsageSummary:
    """Compact WAN usage summary used by current appliance attributes."""

    wan_uuid: str
    wan_name: str | None
    download_bytes: int | None = None
    upload_bytes: int | None = None


@dataclass(slots=True, frozen=True)
class FirewallaSystemSettings:
    """Normalized box-wide settings published on System Status.

    Every field is ``None`` when its branch is absent, so a missing branch
    reads as unknown rather than as a disabled setting.
    """

    doh_servers: tuple[str, ...] | None = None
    doh_kill_switch: bool | None = None
    safe_search: dict[str, bool] | None = None
    remote_support: bool | None = None
    release_type: str | None = None
    auto_upgrade: bool | None = None


@dataclass(slots=True, frozen=True)
class FirewallaWanEventFailure:
    """One normalized WAN-event failure target."""

    type: str
    target: str | None = None


@dataclass(slots=True, frozen=True)
class FirewallaWanEventStatus:
    """One normalized WAN interface status nested under a WAN event."""

    interface_key: str
    wan_uuid: str | None = None
    wan_name: str | None = None
    active: bool | None = None
    ready: bool | None = None
    ip4_addresses: tuple[str, ...] = ()
    seq: int | None = None


@dataclass(slots=True, frozen=True)
class FirewallaWanEvent:
    """One normalized WAN health event from the Firewalla timeline."""

    family: str
    event_type: str
    timestamp: float
    value: int | float | None = None
    previous_value: int | float | None = None
    ok_value: int | float | None = None
    state_key: str | None = None
    wan_uuid: str | None = None
    wan_name: str | None = None
    active: bool | None = None
    ready: bool | None = None
    changed_interface: str | None = None
    primary_interface: str | None = None
    wan_type: str | None = None
    wan_switched: bool | None = None
    target: str | None = None
    name_server: str | None = None
    dns_test_domain: str | None = None
    wan_interface_address: str | None = None
    measurement_kind: str | None = None
    measurement_value: float | None = None
    threshold_value: float | None = None
    failures: tuple[FirewallaWanEventFailure, ...] = ()
    wan_statuses: tuple[FirewallaWanEventStatus, ...] = ()


@dataclass(slots=True, frozen=True)
class FirewallaNetworkSegment:
    """Resolved network-segment selector metadata."""

    uuid: str
    name: str


class FirewallaNetworkKind(StrEnum):
    """Discriminator for the Firewalla unified Network concept."""

    LAN = "lan"
    VLAN = "vlan"
    VPN = "vpn"
    WAN = "wan"

    @property
    def display_name(self) -> str:
        """Return the display-acronym form of the network kind."""
        return self.name


@dataclass(slots=True, frozen=True)
class FirewallaNetwork:
    """Normalized identity and geometry for one Firewalla unified network."""

    uuid: str
    name: str
    kind: FirewallaNetworkKind
    interface_name: str | None = None
    # The box's own ``networkConfig.interface`` category (``bond``, ``bridge``,
    # ``phy``, ``wlan``, ``wireguard``, ``amneziawg``, ``openvpn``, ``vlan``).
    # ``kind`` is lossy on purpose -- three categories map to LAN, three to VPN
    # and two to WAN -- so this is the only place the specific transport
    # survives. It is exact as the wire spells it, which is why it is kept
    # verbatim rather than renamed.
    interface_category: str | None = None
    vlan_id: int | None = None
    ports: tuple[str, ...] = ()
    ipv4_addresses: tuple[str, ...] = ()
    ipv4_subnets: tuple[str, ...] = ()
    ipv6_addresses: tuple[str, ...] = ()
    ipv6_subnets: tuple[str, ...] = ()
    gateway: str | None = None
    dns_servers: tuple[str, ...] = ()
    dhcp: FirewallaNetworkDhcpConfig | None = None
    device_host_count: int | None = None
    enabled: bool | None = None
    # WAN link state, as ``networkProfiles[uuid]`` states it. ``active`` means the
    # WAN is in the box's active routing set, which in load balance is true for
    # every participating WAN; ``ready`` means the link itself is usable, and a
    # healthy standby is ready while idle. Both are absent for non-WAN networks,
    # whose profiles carry neither key.
    active: bool | None = None
    ready: bool | None = None
    mdns_relay: bool | None = None
    ssdp_relay: bool | None = None
    block_icmp: bool | None = None
    usage: FirewallaNetworkUsageSummary | None = None


@dataclass(slots=True, frozen=True)
class FirewallaNetworkUsageWindow:
    """One normalized per-network usage window (download/upload bytes)."""

    download_bytes: int | None = None
    upload_bytes: int | None = None


@dataclass(slots=True, frozen=True)
class FirewallaNetworkUsageSummary:
    """Normalized per-network data-usage totals across time windows.

    ``monthly`` is the current calendar-month total (from the WAN monthly
    usage source) and is distinct from the rolling ``last_30d`` window; the two
    are never conflated.

    ``flow_families`` records which ``flows`` families the payload actually
    carried. The box returns two **disjoint** sets depending on the request -- the
    app and category families (``appDetails``, ``categoryDetails``) or the eleven
    traffic families (``download``, ``upload``, ``dnsB``, ``ipB:*``, ``local:*``)
    -- so a caller can tell a network with no traffic from a network whose ranking
    families were never returned. Without it, an empty ``top_download_hosts`` reads
    as "nothing is using bandwidth", which is a statement the payload does not
    support.
    """

    last_24h: FirewallaNetworkUsageWindow | None = None
    last_60m: FirewallaNetworkUsageWindow | None = None
    last_30d: FirewallaNetworkUsageWindow | None = None
    last_12m: FirewallaNetworkUsageWindow | None = None
    monthly: FirewallaNetworkUsageWindow | None = None
    flow_families: tuple[str, ...] = ()


@dataclass(slots=True, frozen=True)
class FirewallaNetworkMetricSample:
    """One normalized network metric sample."""

    timestamp: int
    value: int | float


@dataclass(slots=True, frozen=True)
class FirewallaNetworkMetricSeries:
    """One named metric series in a network summary window."""

    metric: str
    samples: tuple[FirewallaNetworkMetricSample, ...] = ()


@dataclass(slots=True, frozen=True)
class FirewallaNetworkHostTotals:
    """One per-host totals row exposed by a network summary payload."""

    host_id: str
    host_name: str | None = None
    ip_address: str | None = None
    conn: int | None = None
    dns: int | None = None
    dns_blocked: int | None = None
    ip_blocked: int | None = None
    ip_denied: int | None = None
    ntp: int | None = None
    download_bytes: int | None = None
    upload_bytes: int | None = None


@dataclass(slots=True, frozen=True)
class FirewallaNetworkUsageBucket:
    """One aggregated activity bucket for apps or categories."""

    key: str
    download_bytes: int = 0
    upload_bytes: int = 0
    duration_seconds: float = 0.0
    session_count: int = 0
    active_device_count: int = 0
    latest_timestamp: int | None = None


@dataclass(slots=True, frozen=True)
class FirewallaNetworkHostRanking:
    """One ranked host summary derived from per-host totals."""

    host_id: str
    host_name: str | None = None
    ip_address: str | None = None
    remote_host: str | None = None
    remote_ip: str | None = None
    value: int = 0


@dataclass(slots=True, frozen=True)
class FirewallaNetworkTopTalker:
    """One ranked per-network talker combining both traffic directions."""

    host_id: str
    device_name: str
    download_bytes: int = 0
    upload_bytes: int = 0

    @property
    def total_bytes(self) -> int:
        """Return combined upstream and downstream bytes for ranking."""
        return self.download_bytes + self.upload_bytes


@dataclass(slots=True, frozen=True)
class FirewallaNetworkHostIpAssignment:
    """One normalized host IP assignment for `get_network_config`."""

    mode: str | None = None
    network_uuid: str | None = None
    reserved_ipv4: str | None = None


@dataclass(slots=True, frozen=True)
class FirewallaNetworkHostNotifications:
    """One normalized host notification settings view."""

    notify_when_next_online: bool = False
    notify_when_next_offline: bool = False


@dataclass(slots=True, frozen=True)
class FirewallaNetworkHostActions:
    """One normalized host action-affordance view."""

    wake_on_lan_supported: bool = False


@dataclass(slots=True, frozen=True)
class FirewallaNetworkHostDetail:
    """One configuration-oriented host detail row for `get_network_config`."""

    host_id: str
    host_name: str | None = None
    dns_hostname: str | None = None
    dns_domain: str | None = None
    dns_fqdn: str | None = None
    ip_address: str | None = None
    dhcp_name: str | None = None
    host_device_type: str | None = None
    ip_assignment: FirewallaNetworkHostIpAssignment | None = None
    notifications: FirewallaNetworkHostNotifications | None = None
    actions: FirewallaNetworkHostActions | None = None


@dataclass(slots=True, frozen=True)
class FirewallaNetworkDhcpConfig:
    """One normalized DHCP configuration section for `get_network_config`."""

    gateway: str | None = None
    subnet_mask: str | None = None
    lease_seconds: int | None = None
    range_start: str | None = None
    range_end: str | None = None
    name_servers: tuple[str, ...] = ()
    search_domains: tuple[str, ...] = ()
    extra_options: dict[str, object] | None = None


@dataclass(slots=True, frozen=True)
class FirewallaNetworkSegmentView:
    """Normalized interface summary for one Firewalla network segment."""

    target: FirewallaNetworkSegment
    interface_name: str | None = None
    interface_type: str | None = None
    monitoring: bool | None = None
    active: bool | None = None
    ready: bool | None = None
    pending_test: bool | None = None
    gateway: str | None = None
    gateway6: str | None = None
    route_id: str | None = None
    dns_servers: tuple[str, ...] = ()
    dns6_servers: tuple[str, ...] = ()
    original_dns_servers: tuple[str, ...] = ()
    original_dns6_servers: tuple[str, ...] = ()
    ipv4_addresses: tuple[str, ...] = ()
    ipv4_subnets: tuple[str, ...] = ()
    ipv6_addresses: tuple[str, ...] = ()
    ipv6_subnets: tuple[str, ...] = ()
    route4_subnets: tuple[str, ...] = ()
    route6_subnets: tuple[str, ...] = ()
    policy: dict[str, object] | None = None
    hosts: tuple[FirewallaNetworkHostTotals, ...] = ()
    top_download_hosts: tuple[FirewallaNetworkHostRanking, ...] = ()
    top_upload_hosts: tuple[FirewallaNetworkHostRanking, ...] = ()
    activity_hosts: tuple[FirewallaNetworkHostTotals, ...] = ()
    top_apps: tuple[FirewallaNetworkUsageBucket, ...] = ()
    top_categories: tuple[FirewallaNetworkUsageBucket, ...] = ()
    new_last24: tuple[FirewallaNetworkMetricSeries, ...] = ()
    last60: tuple[FirewallaNetworkMetricSeries, ...] = ()
    last30: tuple[FirewallaNetworkMetricSeries, ...] = ()
    last12_months: tuple[FirewallaNetworkMetricSeries, ...] = ()
    flow_families: tuple[str, ...] = ()

    @property
    def has_ranking_families(self) -> bool:
        """Return whether the payload carried the per-device ranking families.

        An empty ``top_download_hosts`` means "nothing transferred" only when this
        is true. When it is false the ranking was never measured, which is a
        different statement a caller must be able to distinguish.
        """
        return "download" in self.flow_families or "upload" in self.flow_families

    @property
    def host_count(self) -> int:
        """Return the number of host totals rows exposed for this segment."""
        return len(self.hosts)


@dataclass(slots=True, frozen=True)
class FirewallaActivityBasis:
    """The frame every connectivity boolean on a surface is measured in.

    ``reference_at`` is the instant host activity is compared against and
    ``window_seconds`` is the tolerance. Publishing both beside a boolean makes
    it reproducible: without them a caller can only compare the boolean against
    wall clock, which yields a different answer whenever the reference is not
    now — an inventory older than the window, or a freshly polled snapshot whose
    newest device has been quiet since yesterday.

    A ``None`` reference means no activity has ever been observed, so nothing
    can be measured and every boolean in this frame is ``None``.
    """

    reference_at: float | None
    window_seconds: int


@dataclass(slots=True, frozen=True)
class FirewallaHostVpnClient:
    """Minimal VPN client reference carried on one normalized host."""

    profile_id: str | None = None
    state: bool | None = None


@dataclass(slots=True, frozen=True)
class FirewallaHostRuntime:
    """Minimal normalized host inventory used for watched-device surfaces."""

    mac: str
    host_name: str
    ip_address: str | None
    group_name: str | None
    network_name: str | None
    connection_type: str | None
    last_active: float | None
    download_bytes: int | None
    upload_bytes: int | None
    stale: bool | None
    dns_hostname: str | None = None
    dns_domain: str | None = None
    dns_fqdn: str | None = None
    dhcp_name: str | None = None
    host_device_type: str | None = None
    # Which kind `group_name` names, using the tag collection's own vocabulary. A
    # host carries no such discriminator in the payload — a group and a user are the
    # same tag — so without this a reader has to resolve the label against both
    # collections and hope it matches one.
    membership_kind: MembershipKind | None = None
    vpn_client: FirewallaHostVpnClient | None = None
    group_ids: tuple[str, ...] = ()
    user_ids: tuple[str, ...] = ()
    network_uuid: str | None = None
    # The app's per-host Monitoring toggle (`policy.monitor`). False means the box
    # stops applying rules to the host and stops tracking it. None when the record
    # is not one the toggle addresses, such as a standalone VPN peer.
    monitoring: bool | None = None
    # The app's per-host Emergency Access (`policy.acl` false). While it is on,
    # the box applies none of the host's rules. `emergency_access_until` is the
    # epoch second the box ends it on its own (`policy.aclTimer`), or None when it
    # lasts until someone turns it off. None for a standalone VPN peer.
    emergency_access: bool | None = None
    emergency_access_until: int | None = None
    # The box's `firstFound` epoch for this host, used by the new-host
    # inventory windows. None when never reported (including VPN peers,
    # which carry no discovery timestamp).
    first_found: float | None = None


@dataclass(slots=True, frozen=True)
class FirewallaGroupRuntime:
    """One entry from the Firewalla host-tag collection.

    Firewalla models a plain group and a user assignment as the same protocol
    object — a host tag — so both live in one collection. ``kind`` is the
    discriminator; ``user_id`` is set only on ``"user"`` entries.
    """

    group_id: str
    name: str
    kind: MembershipKind
    user_id: str | None = None


@dataclass(slots=True, frozen=True)
class FirewallaUserAppUsage:
    """Normalized per-app usage bucket for one Firewalla user."""

    app_id: str
    category: str | None
    total_minutes: int
    unique_minutes: int


@dataclass(slots=True, frozen=True)
class FirewallaUserRuntime:
    """Normalized user usage extracted from the local runtime payload."""

    user_id: str
    name: str
    affiliated_group_id: str | None
    affiliated_group_name: str | None
    total_minutes_today: int | None
    unique_minutes_today: int | None
    app_usage_today: tuple[FirewallaUserAppUsage, ...] = ()


@dataclass(slots=True, frozen=True)
class FirewallaWatchedUser:
    """Manager-owned watched-user view with resolved associations."""

    user_id: str
    name: str
    affiliated_group_name: str | None
    total_minutes_today: int | None
    unique_minutes_today: int | None
    app_usage_today: tuple[FirewallaUserAppUsage, ...]
    associated_host_names: tuple[str, ...]
    associated_host_macs: tuple[str, ...]
    last_active: float | None


@dataclass(slots=True, frozen=True)
class FirewallaUsageHistoryTarget:
    """Resolved usage-history target metadata for one scoped query.

    ``kind`` and ``selector_field`` are the machine vocabulary values: the resolved
    scope's kind, and the selector field the caller actually wrote (``host_mac``,
    ``group_name``, ...). The field is carried because a caller who asked by name
    and got a MAC back benefits from reading which of their inputs was used.
    """

    kind: str
    selector_field: str
    target_id: str
    target_name: str | None
    request_scope_type: str


@dataclass(slots=True, frozen=True)
class FirewallaUsageHistorySlot:
    """One normalized slot bucket in a usage-history response."""

    timestamp: int
    total_minutes: int | None = None
    unique_minutes: int | None = None


@dataclass(slots=True, frozen=True)
class FirewallaUsageHistoryInterval:
    """One normalized interval in a usage-history response."""

    begin_timestamp: int
    end_timestamp: int

    @property
    def duration_seconds(self) -> int:
        """Return the interval span in seconds."""
        return max(0, self.end_timestamp - self.begin_timestamp)

    @property
    def duration_minutes(self) -> int:
        """Return the inclusive interval span in whole minutes."""
        return (self.duration_seconds // 60) + 1


@dataclass(slots=True, frozen=True)
class FirewallaUsageHistoryDeviceUsage:
    """One device-scoped interval breakdown nested under a usage metric."""

    device_id: str
    device_name: str | None = None
    total_minutes: int | None = None
    unique_minutes: int | None = None
    intervals: tuple[FirewallaUsageHistoryInterval, ...] = ()


@dataclass(slots=True, frozen=True)
class FirewallaUsageHistoryMetric:
    """One normalized usage-history metric section."""

    category: str | None = None
    total_minutes: int | None = None
    unique_minutes: int | None = None
    slots: tuple[FirewallaUsageHistorySlot, ...] = ()
    intervals: tuple[FirewallaUsageHistoryInterval, ...] = ()
    devices: tuple[FirewallaUsageHistoryDeviceUsage, ...] = ()


@dataclass(slots=True, frozen=True)
class FirewallaUsageHistoryEntry:
    """One named metric entry in a usage-history response."""

    key: str
    metric: FirewallaUsageHistoryMetric


@dataclass(slots=True, frozen=True)
class FirewallaUsageHistoryView:
    """One normalized usage-history response for a resolved target."""

    target: FirewallaUsageHistoryTarget
    begin_timestamp: int
    end_timestamp: int
    granularity: str
    app_ids: tuple[str, ...] | None = None
    internet: FirewallaUsageHistoryMetric | None = None
    app_totals: FirewallaUsageHistoryMetric | None = None
    apps: tuple[FirewallaUsageHistoryEntry, ...] = ()
    categories: tuple[FirewallaUsageHistoryEntry, ...] = ()


@dataclass(slots=True, frozen=True)
class FirewallaFlowRecord:
    """One flow record, exactly as the box stores it.

    The same shape is returned by the flow log, the block log, and a rule's
    ``lastHitFlow``. Measured live: of the 32 fields a flow-log record carried,
    **all 32** appear identically in ``lastHitFlow``, and the per-``ltype`` field
    sets match too. So one model and one reader serve all three surfaces rather
    than each keeping its own hand-picked subset.

    Blocked and regular records differ in which fields are populated, not in
    structure:

    - **blocked** (``ltype == "audit"``) names the rule that stopped it
      (``blocked_by_rule_id``) and the match kind (``block_type``), and carries
      **no byte fields at all** -- Firewalla intercepts it before it travels.
    - **regular** (``ltype == "flow"``) carries ``download_bytes``,
      ``upload_bytes``, ``duration_seconds`` and the resolved destination.

    Three states for a byte total, and all three occur:

    - a **number** -- measured up to 488 MB on one destination
    - an **explicit ``0``** -- the box sends it: 188 of one 5,000-record page
      carried ``download: 0``. A measured empty transfer, not an absence.
    - **absent** -- a blocked record, which never transferred anything.
      ``None`` is kept rather than defaulting to ``0`` so those two are not
      conflated.

    ``ltype`` was ``"audit"`` or ``"flow"`` on all 12,315 records measured, so
    ``is_blocked``'s third state is a guard rather than a live case.

    **A rule hit can describe traffic the record logs never return.** Measured,
    21 of 48 hits carried ``dstMac`` and ``local: true`` -- LAN-to-LAN traffic --
    while **0 of 20,000** live flow-log or block-log records carried either. So
    this model serves both sources, and a consumer must not assume the population
    is the same: a rule can last have matched a LAN flow that the flow report's
    record families will never show.

    Three rare fields the box sometimes puts on a rule hit -- ``appHosts``,
    ``rl`` and ``drl`` -- are deliberately not modelled: they appeared on at most
    5 of 48 records, their meaning is not established, and a modelled field we
    cannot interpret is worse than an absent one.

    ``device_id`` is a Firewalla device id, not necessarily a MAC: measured, 3 of
    48 hits carried a ``wg_peer:`` / ``awg_peer:`` / ``if:`` prefixed id, and an
    ``if:`` device names an interface with no host-inventory entry at all.
    ``device_id`` and ``destination_mac`` are **both device ids** and either can
    hold the peer, so the field a MAC appears in does not identify the side.
    """

    timestamp: float | None = None
    ltype: str | None = None
    device_id: str | None = None
    device_ip: str | None = None
    destination: str | None = None
    destination_kind: str | None = None
    destination_ip: str | None = None
    destination_mac: str | None = None
    port: int | None = None
    device_port: int | None = None
    protocol: str | None = None
    blocked_by_rule_id: int | None = None
    block_type: str | None = None
    download_bytes: int | None = None
    upload_bytes: int | None = None
    duration_seconds: float | None = None
    event_count: int | None = None
    network_id: str | None = None
    remote_network_id: str | None = None
    apid: int | None = None
    category: str | None = None
    app: str | None = None
    region: str | None = None
    tags: tuple[str, ...] = ()
    user_tags: tuple[str, ...] = ()
    membership_tags: tuple[str, ...] = ()
    destination_tags: tuple[str, ...] = ()
    flow_tags: tuple[str, ...] = ()

    @property
    def is_blocked(self) -> bool | None:
        """Return whether the box stopped this flow before it travelled.

        ``None`` when the record carries no ``ltype``, rather than ``False``. The
        box reported ``ltype`` on every record measured, so the unknown case is
        not expected -- but ``False`` would be a positive claim that a record we
        could not classify was allowed through, and a wrong answer is worse than
        an absent one.
        """
        if self.ltype is None:
            return None
        return self.ltype == _FLOW_LTYPE_BLOCKED

    @property
    def total_bytes(self) -> int | None:
        """Return the combined transfer total, or ``None`` when there is none.

        Absent rather than zero for a blocked record: an intercepted flow has no
        bytes to report, and ``0`` would read as a measured empty transfer.
        """
        if self.download_bytes is None and self.upload_bytes is None:
            return None
        return (self.download_bytes or 0) + (self.upload_bytes or 0)


@dataclass(slots=True, frozen=True)
class FirewallaFlowWindow:
    """The time window a flow response **actually** covered.

    Separate from the window that was requested, because the box silently clamps
    rather than rejecting: measured, requests for 1h, 24h, 25h, 48h and 168h
    windows all returned identical data spanning 24.00h. Reporting the requested
    window would describe data the caller does not have.
    """

    requested_hours: int
    begin_timestamp: int | None = None
    end_timestamp: int | None = None

    @property
    def served_hours(self) -> float | None:
        """Return how many hours the response actually covered."""
        if self.begin_timestamp is None or self.end_timestamp is None:
            return None
        return (self.end_timestamp - self.begin_timestamp) / 3600

    @property
    def is_clamped(self) -> bool:
        """Return whether the box served a shorter window than was asked for.

        A small tolerance absorbs the second-level rounding in the row bounds, so
        an exactly-24h answer to a 24h request is not reported as clamped.
        """
        served = self.served_hours
        if served is None:
            return False
        return served < self.requested_hours - 0.05


@dataclass(slots=True, frozen=True)
class FirewallaLiveInterfaceThroughput:
    """Live rates for one interface, in bytes per second, as the box counts them.

    ``rx``/``tx`` are the box interface's own counters, so they mean opposite
    things at each edge: on a WAN ``rx`` is the download, while on a LAN it is
    what the LAN *sent* toward the box, making ``tx`` the download. ``network_kind``
    is what tells the two apart, and a row that reaches a caller always states the
    direction as ``download``/``upload`` instead of leaking these two names.

    Raw counters are kept here rather than pre-converted because the conversion
    needs the kind, and the kind is resolved from the network model rather than
    from this payload.
    """

    interface_name: str
    network_uuid: str | None
    rx_bytes_per_second: float
    tx_bytes_per_second: float
    network_kind: FirewallaNetworkKind | None = None


@dataclass(slots=True, frozen=True)
class FirewallaLiveHostThroughput:
    """Live rates for one host on one network, in bytes per second.

    ``host_id`` is a MAC address, or ``wg_peer:<public key>`` for a WireGuard
    peer. The box's per-host ``rx`` is the host's download.
    """

    host_id: str
    network_uuid: str
    download_bytes_per_second: float
    upload_bytes_per_second: float


@dataclass(slots=True, frozen=True)
class FirewallaLiveThroughput:
    """One live throughput sample from the box.

    ``warming_up`` means the box's sampler had only just started: at least one
    interface carried traffic while no host was listed at all, so the interface
    rates are real but there is no per-host attribution yet.

    Rates are averaged over ``sample_count`` back-to-back readings spanning about
    ``sample_seconds``. One 2 s reading misses bursty traffic: a streaming player
    fetches a few seconds of video at a time and is idle in between. Readings that
    listed no host are excluded from that average, because an idle host is left out
    of a reading rather than listed at zero, and counting an empty reading would
    scale every host down.
    """

    sampled_at_timestamp: int
    warming_up: bool
    sample_seconds: int = 0
    sample_count: int = 1
    interfaces: tuple[FirewallaLiveInterfaceThroughput, ...] = ()
    devices: tuple[FirewallaLiveHostThroughput, ...] = ()


@dataclass(slots=True, frozen=True)
class FirewallaFlowRollup:
    """One windowed flow rollup, with the window it really covered.

    ``families`` maps a family name (``download``, ``dnsB``, ``local:upload``,
    ...) to its rows. Rows stay raw mappings: their fields vary by family, and the
    ``count`` field means **bytes** on the byte families but a **block count** on
    the blocked ones, so a single typed row would misreport one of them.
    """

    target_type: str
    target: str
    window: FirewallaFlowWindow
    families: Mapping[str, tuple[Mapping[str, object], ...]] = field(
        default_factory=dict
    )
    hosts: Mapping[str, Mapping[str, object]] = field(default_factory=dict)

    @property
    def total_rows(self) -> int:
        """Return how many destination rows the rollup carried."""
        return sum(len(rows) for rows in self.families.values())


@dataclass(slots=True, frozen=True)
class FirewallaFlowRecordSet:
    """One collected set of flow-log or block-log records.

    ``rows_returned`` and ``rows_available`` are kept apart deliberately: the box
    caps a requested page silently and reports a count that can exceed the rows it
    sent, so a caller needs both to tell a truncated result from a quiet target.

    ``records_dropped_as_duplicates`` makes the page-boundary dedupe visible. If
    two genuinely distinct records ever serialise identically they would be
    merged, and that has to be observable rather than silent.
    """

    records: tuple[Mapping[str, object], ...]
    rows_available: int | None = None
    next_cursor: float | None = None
    truncated: bool = False
    pages_fetched: int = 1
    records_dropped_as_duplicates: int = 0

    @property
    def rows_returned(self) -> int:
        """Return how many records this set actually carries."""
        return len(self.records)


@dataclass(slots=True, frozen=True)
class FirewallaFlowTotals:
    """Whole-window totals for one flow rollup.

    Byte and count totals are separate fields rather than one number, because the
    box overloads ``count`` per family and the units are not interchangeable.
    """

    download_bytes: int = 0
    upload_bytes: int = 0
    local_download_bytes: int = 0
    local_upload_bytes: int = 0
    blocked_dns_count: int = 0
    blocked_ip_count: int = 0
    denied_ip_count: int = 0
    connection_count: int = 0

    @property
    def total_bytes(self) -> int:
        """Return the combined WAN-facing transfer total."""
        return self.download_bytes + self.upload_bytes

    @property
    def blocked_total(self) -> int:
        """Return how many blocks the box reported across all blocked families."""
        return self.blocked_dns_count + self.blocked_ip_count + self.denied_ip_count


@dataclass(slots=True, frozen=True)
class FirewallaFlowDestination:
    """One destination's WAN-facing traffic, merged across both byte families.

    The rollup lists ``download`` and ``upload`` separately and names the same
    destinations in both, so one row here carries both directions. Ranking by
    either is therefore a choice the caller makes over one set of rows rather than
    a second request.

    ``destination`` is whatever the box resolved, which is subdomain-granular
    (``catalog.gamepass.com`` rather than ``gamepass.com``). Rolling up to a
    registrable domain would need a public suffix list to be correct for the likes
    of ``co.uk``, so it is deliberately not attempted here rather than being
    approximated wrongly.

    ``destination_ips`` is a tuple because one hostname resolves to many
    addresses -- measured, 43 of 116 hosts in a single window had more than one.
    Aggregating per address would list ``speed.cloudflare.com`` several times over
    and understate each entry, so the hostname is the key and its addresses are
    reported alongside it.
    """

    destination: str | None = None
    destination_kind: str | None = None
    destination_ips: tuple[str, ...] = ()
    download_bytes: int = 0
    upload_bytes: int = 0
    rollup_rows: int = 0
    device_ids: tuple[str, ...] = ()

    @property
    def total_bytes(self) -> int:
        """Return this destination's combined transfer total."""
        return self.download_bytes + self.upload_bytes


@dataclass(slots=True, frozen=True)
class FirewallaBlockedDestination:
    """One destination the box stopped, and what it stopped.

    A blocked record never travelled, so it carries a **count of blocks** rather
    than bytes. That is a different measurement from
    :class:`FirewallaFlowDestination` and is kept in a different model so the two
    cannot be read as one another.

    ``destination_ips`` is a tuple for the same reason as on
    :class:`FirewallaFlowDestination`: a hostname can resolve to several
    addresses, and keying per address would split one destination into a
    confusing run of near-identical rows.

    ``direction`` is ``None`` when the family name does not carry one, which is
    the case for ``dnsB``.
    """

    destination: str | None = None
    destination_kind: str | None = None
    destination_ips: tuple[str, ...] = ()
    block_type: str | None = None
    direction: str | None = None
    block_count: int = 0
    rollup_rows: int = 0
    device_ids: tuple[str, ...] = ()


@dataclass(slots=True, frozen=True)
class FirewallaLocalPeer:
    """One LAN peer a device talked to, which never left the network.

    Identified by MAC because a peer inside the LAN has no hostname to resolve to,
    and counted in connections rather than bytes.
    """

    peer_id: str
    connection_count: int = 0
    rollup_rows: int = 0


@dataclass(slots=True, frozen=True)
class FirewallaFlowMember:
    """One device's totals, from the rollup's per-member block.

    Only populated on a ``tag`` request: a device report has no members to rank,
    so an empty member list means "not applicable" rather than "no members".

    ``device_name`` is resolved from the host inventory when the device is known.
    VPN peers **are** in that inventory -- the box synthesizes them from its
    ``wgPeers`` / ``awgPeers`` blocks -- so a ``wg_peer:`` or ``awg_peer:`` member
    normally does resolve. A member whose id has no entry keeps ``None``, which is
    the honest answer for an id that is not a host: an ``if:`` device names a
    network interface, which has no inventory entry at all.
    """

    device_id: str
    device_name: str | None = None
    device_ip: str | None = None
    download_bytes: int = 0
    upload_bytes: int = 0
    connection_count: int = 0
    dns_count: int = 0
    blocked_dns_count: int = 0
    blocked_ip_count: int = 0
    denied_ip_count: int = 0
    ntp_count: int = 0
    local_download_bytes: int = 0
    local_upload_bytes: int = 0

    @property
    def total_bytes(self) -> int:
        """Return this device's combined WAN-facing transfer total."""
        return self.download_bytes + self.upload_bytes

    @property
    def blocked_total(self) -> int:
        """Return how many of this device's flows the box stopped."""
        return self.blocked_dns_count + self.blocked_ip_count + self.denied_ip_count


@dataclass(slots=True, frozen=True)
class FirewallaFlowSummary:
    """The summarized view of one flow rollup.

    Every section is derived from the **same single response** -- the rollup
    already carries totals, per-destination rows, the blocked breakdown and the
    per-member ranking -- so this is one fetch presented several ways rather than
    several fetches.
    """

    window: FirewallaFlowWindow
    totals: FirewallaFlowTotals = field(default_factory=FirewallaFlowTotals)
    top_download: tuple[FirewallaFlowDestination, ...] = ()
    top_upload: tuple[FirewallaFlowDestination, ...] = ()
    blocked: tuple[FirewallaBlockedDestination, ...] = ()
    local_peers: tuple[FirewallaLocalPeer, ...] = ()
    top_members: tuple[FirewallaFlowMember, ...] = ()
    family_row_counts: Mapping[str, int] = field(default_factory=dict)

    @property
    def rollup_rows(self) -> int:
        """Return how many destination rows the rollup carried in total."""
        return sum(self.family_row_counts.values())


@dataclass(slots=True, frozen=True)
class FirewallaFlowRecordView:
    """One normalized record family, with the block-to-rule join applied.

    ``rule_names`` maps each blocking rule id found in these records to its
    current name. A rule id is **not durable** across a delete and re-create, so a
    record can name a rule that no longer exists; those records are kept and
    counted in ``unattributed_blocks`` rather than dropped, because an
    unattributable block is exactly the signal worth surfacing.

    ``network_names`` and ``membership_names`` do the same for the interfaces and
    tags a record mentions, so a consumer reads "VLAN10 CORE" rather than a uuid.
    Only the ids these records actually reference are resolved, since a record
    carries these as lists and resolving the whole inventory would be wasted work.
    """

    records: tuple[FirewallaFlowRecord, ...] = ()
    rows_available: int | None = None
    next_cursor: float | None = None
    truncated: bool = False
    pages_fetched: int = 1
    records_dropped_as_duplicates: int = 0
    unattributed_blocks: int = 0
    rule_names: Mapping[int, str] = field(default_factory=dict)
    network_names: Mapping[str, str] = field(default_factory=dict)
    membership_names: Mapping[str, str] = field(default_factory=dict)

    @property
    def rows_returned(self) -> int:
        """Return how many records this family carries."""
        return len(self.records)

    @property
    def blocked_count(self) -> int:
        """Return how many of these records the box stopped."""
        return sum(1 for record in self.records if record.is_blocked is True)


@dataclass(slots=True, frozen=True)
class FirewallaFlowReportView:
    """Everything one flow report contains, before it is shaped for a response.

    ``records`` is ``None`` when the record families were not requested, which is
    the common case: a summary is a single rollup and needs no log read at all.
    """

    target_type: str
    target: str
    summary: FirewallaFlowSummary | None = None
    blocked_records: FirewallaFlowRecordView | None = None
    flow_records: FirewallaFlowRecordView | None = None


@dataclass(slots=True, frozen=True)
class FirewallaPolicyRule:
    """Normalized local policy rule data from the Firewalla init payload."""

    rule_id: str
    action: str
    target: str
    target_type: str
    direction: str | None
    enabled: bool
    purpose: str | None
    scope: tuple[str, ...]
    tag_refs: tuple[str, ...] = ()
    target_name: str | None = None
    applies_to: tuple[str, ...] = ()
    applies_to_kind: tuple[str, ...] = ()
    activated_time: float | None = None
    updated_time: float | None = None
    last_activated_time: float | None = None
    expire_seconds: int | None = None
    expires_at: float | None = None
    auto_delete_when_expires: bool | None = None
    dnsmasq_only: bool | None = None
    category: str | None = None
    hit_count: int = 0
    last_hit: FirewallaFlowRecord | None = None
    raw_update_payload: dict[str, object] = field(default_factory=dict, compare=False)

    @property
    def is_temporary(self) -> bool:
        """Return whether this rule currently behaves like a temporary rule."""
        return self.expire_seconds is not None and self.auto_delete_when_expires is True

    @property
    def notes(self) -> str | None:
        """Return user-visible notes carried on the live rule payload."""
        raw_notes = self.raw_update_payload.get(_RAW_UPDATE_NOTES_KEY)
        if not isinstance(raw_notes, str):
            return None
        stripped_notes = raw_notes.strip()
        return stripped_notes or None

    @property
    def is_tag_scoped(self) -> bool:
        """Return whether this rule's scope is a group or user rather than a target.

        The box signals this by putting the literal ``TAG`` in ``target`` with a
        ``mac`` target type, so the field holds either a real target or the
        protocol's own sentinel word. Keeping the test in one place matters
        because it was written three times in two different forms, and the
        published payload has to distinguish the two cases rather than pass the
        sentinel through as if it were a target.
        """
        return (
            self.target_type == RULE_TARGET_TYPE_MAC and self.target == RULE_TARGET_TAG
        )

    @property
    def alarm_id(self) -> str | None:
        """Return the alarm that created this rule, if it was created from one.

        Firewalla records the originating alarm id on block rules created from an
        alarm; ordinary rules carry no value.
        """
        return _normalized_optional_string(
            self.raw_update_payload.get(_RAW_UPDATE_ALARM_ID_KEY)
        )

    @property
    def custom_name(self) -> str | None:
        """Return the user-defined custom name carried on the live rule payload."""
        return _normalized_optional_string(
            self.raw_update_payload.get(_RAW_UPDATE_CUSTOM_NAME_KEY)
        )

    @property
    def pause_until(self) -> float | None:
        """Return the pause boundary timestamp carried by Firewalla, if any."""
        raw_idle_ts = self.raw_update_payload.get(_RAW_UPDATE_IDLE_TS_KEY)
        if isinstance(raw_idle_ts, (int, float)):
            return float(raw_idle_ts)
        if isinstance(raw_idle_ts, str) and raw_idle_ts:
            try:
                return float(raw_idle_ts)
            except ValueError:
                return None
        return None

    @property
    def is_paused(self) -> bool:
        """Return whether the rule is paused, whether for a set time or indefinitely.

        Firewalla keeps one underlying pair of states: a rule is enabled or it is
        disabled, and ``idleTs`` carries the boundary at which a disabled rule
        should resume. A timed pause sets that boundary; an indefinite pause
        carries none, which is also the shape the app's plain "off" sends -- so a
        rule turned off in the app and a rule paused indefinitely are the same
        state and cannot be told apart afterwards.

        So a disabled rule is paused, and :attr:`pause_until` is what separates
        "resumes on its own" from "stays off until resumed".
        """
        return not self.enabled

    @property
    def pause_remaining_seconds(self) -> int | None:
        """Return seconds until an automatic resume, or ``None`` when none is set.

        ``None`` covers the enabled case and the indefinite pause, where there is
        no boundary to count down to.
        """
        pause_until = self.pause_until
        if not self.is_paused or pause_until is None:
            return None
        return max(0, int(pause_until - time.time()))

    @property
    def active_time_schedule(self) -> str | None:
        """Return the active-time schedule expression, if the rule carries one."""
        return _normalized_optional_string(
            self.raw_update_payload.get(_RAW_UPDATE_CRON_TIME_KEY)
        )

    @property
    def schedule_start_cron(self) -> str | None:
        """Return the user-facing schedule start cron expression."""
        return self.active_time_schedule

    @property
    def app_time_period(self) -> str | None:
        """Return the app-time period expression, if the rule carries one."""
        raw_usage = self.raw_update_payload.get(_RAW_UPDATE_APP_TIME_USAGE_KEY)
        if not isinstance(raw_usage, dict):
            return None
        raw_period = raw_usage.get("period")
        if not isinstance(raw_period, str):
            return None
        stripped_period = raw_period.strip()
        return stripped_period or None

    @property
    def local_port(self) -> str | None:
        """Return the local port carried on the live rule payload, if any."""
        return _normalized_optional_string(
            self.raw_update_payload.get(_RAW_UPDATE_LOCAL_PORT_KEY)
        )

    @property
    def protocol(self) -> str | None:
        """Return the protocol carried on the live rule payload, if any."""
        return _normalized_optional_string(
            self.raw_update_payload.get(_RAW_UPDATE_PROTOCOL_KEY)
        )

    @property
    def trust(self) -> bool | None:
        """Return the normalized trust flag carried on the live rule payload."""
        return _normalized_optional_bool(
            self.raw_update_payload.get(_RAW_UPDATE_TRUST_KEY)
        )

    @property
    def use_bf(self) -> bool | None:
        """Return the normalized useBf flag carried on the live rule payload."""
        return _normalized_optional_bool(
            self.raw_update_payload.get(_RAW_UPDATE_USE_BF_KEY)
        )

    @property
    def upnp(self) -> bool | None:
        """Return the normalized UPnP flag carried on the live rule payload."""
        return _normalized_optional_bool(
            self.raw_update_payload.get(_RAW_UPDATE_UPNP_KEY)
        )

    @property
    def qdisc(self) -> str | None:
        """Return the QoS queueing discipline carried on the live rule payload."""
        return _normalized_optional_string(
            self.raw_update_payload.get(_RAW_UPDATE_QDISC_KEY)
        )

    @property
    def rate_limit(self) -> object | None:
        """Return the rate-limit metadata carried on the live rule payload."""
        return _normalized_metadata_value(
            self.raw_update_payload.get(_RAW_UPDATE_RATE_LIMIT_KEY)
        )

    @property
    def traffic_direction(self) -> str | None:
        """Return the traffic-direction metadata carried on the live rule payload."""
        return _normalized_optional_string(
            self.raw_update_payload.get(_RAW_UPDATE_TRAFFIC_DIRECTION_KEY)
        )

    @property
    def app_name(self) -> str | None:
        """Return the app name carried on the live rule payload, if any."""
        return _normalized_optional_string(
            self.raw_update_payload.get(_RAW_UPDATE_APP_NAME_KEY)
        )

    @property
    def app_uid(self) -> str | None:
        """Return the app UID carried on the live rule payload, if any."""
        return _normalized_optional_string(
            self.raw_update_payload.get(_RAW_UPDATE_APP_UID_KEY)
        )

    @property
    def disturb_level(self) -> str | None:
        """Return the disturb level carried on the live rule payload, if any."""
        return _normalized_optional_string(
            self.raw_update_payload.get(_RAW_UPDATE_DISTURB_LEVEL_KEY)
        )

    @property
    def disturb_method(self) -> dict[str, object] | None:
        """Return the disturb-method payload carried on the live rule payload."""
        return _normalized_optional_dict(
            self.raw_update_payload.get(_RAW_UPDATE_DISTURB_METHOD_KEY)
        )

    @property
    def duration(self) -> str | None:
        """Return the duration carried on the live rule payload, if any."""
        return _normalized_optional_string(
            self.raw_update_payload.get(_RAW_UPDATE_DURATION_KEY)
        )

    @property
    def schedule_duration(self) -> int | None:
        """Return the schedule duration in seconds, when the rule carries one."""
        raw_duration = self.duration
        if raw_duration is None or not raw_duration.isdigit():
            return None
        return int(raw_duration)

    @property
    def auto_delete_when_expires_raw(self) -> bool | None:
        """Return the raw auto-delete flag when Firewalla carries a live variant."""
        return _normalized_optional_bool(
            self.raw_update_payload.get(_RAW_UPDATE_AUTO_DELETE_WHEN_EXPIRES_KEY)
        )

    @property
    def app_time_quota(self) -> int | None:
        """Return the configured app-time quota, if the rule carries one."""
        raw_usage = self.raw_update_payload.get(_RAW_UPDATE_APP_TIME_USAGE_KEY)
        if not isinstance(raw_usage, dict):
            return None
        raw_quota = raw_usage.get("quota")
        if isinstance(raw_quota, bool):
            return None
        if isinstance(raw_quota, int):
            return raw_quota
        if isinstance(raw_quota, float):
            return int(raw_quota)
        if isinstance(raw_quota, str):
            stripped_quota = raw_quota.strip()
            if stripped_quota.isdigit():
                return int(stripped_quota)
        return None

    @property
    def app_time_used(self) -> int | None:
        """Return the used app-time value, if the rule carries one."""
        raw_used = self.raw_update_payload.get(_RAW_UPDATE_APP_TIME_USED_KEY)
        if isinstance(raw_used, bool):
            return None
        if isinstance(raw_used, int):
            return raw_used
        if isinstance(raw_used, float):
            return int(raw_used)
        if isinstance(raw_used, str):
            stripped_used = raw_used.strip()
            if stripped_used.isdigit():
                return int(stripped_used)
        return None

    @property
    def time_limit_period_cron(self) -> str | None:
        """Return the user-facing time-limit period cron expression."""
        return self.app_time_period

    @property
    def time_limit_quota(self) -> int | None:
        """Return the configured user-facing time-limit quota."""
        return self.app_time_quota

    @property
    def time_limit_used(self) -> int | None:
        """Return the used user-facing time-limit value."""
        return self.app_time_used

    def schedule_days(
        self,
        reference_ts: float | None = None,
        time_zone: tzinfo | None = None,
    ) -> tuple[str, ...] | None:
        """Return weekday labels inferred from the active schedule."""
        if (schedule := self.schedule_start_cron) is None:
            return None

        cron = _build_cron_sim(schedule, _reference_datetime(reference_ts, time_zone))
        if cron is None:
            return None

        days: list[str] = []
        seen_days: set[str] = set()
        for _ in range(14):
            next_run = next(cron)
            weekday = _WEEKDAY_LABELS[next_run.weekday()]
            if weekday in seen_days:
                continue
            seen_days.add(weekday)
            days.append(weekday)
            if len(seen_days) == len(_WEEKDAY_LABELS):
                break

        if not days:
            return None

        return tuple(sorted(days, key=_WEEKDAY_ORDER.__getitem__))

    def schedule_next_start(
        self,
        reference_ts: float | None = None,
        time_zone: tzinfo | None = None,
    ) -> datetime | None:
        """Return the next scheduled start time, if one can be derived."""
        if (schedule := self.schedule_start_cron) is None:
            return None

        cron = _build_cron_sim(schedule, _reference_datetime(reference_ts, time_zone))
        if cron is None:
            return None
        return next(cron)

    def schedule_window(
        self,
        reference_ts: float | None = None,
        time_zone: tzinfo | None = None,
    ) -> tuple[datetime, datetime] | None:
        """Return the current or next schedule window for the rule."""
        if (schedule := self.schedule_start_cron) is None:
            return None
        if (duration := self.schedule_duration) is None:
            return None

        now = _reference_datetime(reference_ts, time_zone)
        previous_cron = _build_cron_sim(
            schedule,
            now + timedelta(seconds=1),
            reverse=True,
        )
        next_cron = _build_cron_sim(schedule, now)
        if previous_cron is None or next_cron is None:
            return None

        previous_start = next(previous_cron)
        previous_end = previous_start + timedelta(seconds=duration)
        if previous_start <= now < previous_end:
            return previous_start, previous_end

        next_start = next(next_cron)
        return next_start, next_start + timedelta(seconds=duration)

    def current_state_reason(
        self,
        reference_ts: float | None = None,
        time_zone: tzinfo | None = None,
    ) -> str:
        """Return a compact user-facing explanation for the rule's current state."""
        if self.is_paused:
            return RULE_STATE_REASON_PAUSED

        if (
            self.time_limit_quota is not None
            and self.time_limit_used is not None
            and self.time_limit_used >= self.time_limit_quota
        ):
            return RULE_STATE_REASON_TIME_LIMIT_REACHED

        if self.schedule_start_cron is not None and self.schedule_duration is not None:
            window = self.schedule_window(reference_ts, time_zone)
            if window is not None:
                now = _reference_datetime(reference_ts, time_zone)
                if window[0] <= now < window[1]:
                    return RULE_STATE_REASON_ON_SCHEDULE
                return RULE_STATE_REASON_OFF_SCHEDULE

        if self.time_limit_quota is not None:
            return RULE_STATE_REASON_TIME_LIMIT_ACTIVE

        if self.enabled:
            return RULE_STATE_REASON_ENABLED

        return RULE_STATE_REASON_DISABLED


@dataclass(slots=True)
class FirewallaRuntimeSnapshot:
    """Coordinator-ready runtime snapshot fetched from the local API."""

    appliance_identity: FirewallaApplianceIdentityInput
    appliance_runtime: FirewallaApplianceRuntimeInput
    policy_rules: tuple[FirewallaPolicyRule, ...]
    exception_rule_count: int
    hosts: tuple[FirewallaHostRuntime, ...] = ()
    groups: tuple[FirewallaGroupRuntime, ...] = ()
    users: tuple[FirewallaUserRuntime, ...] = ()
    speed_tests: tuple[FirewallaSpeedTestRecord, ...] = ()
    alarms: tuple[FirewallaAlarm, ...] = ()
    alarm_exceptions: tuple[FirewallaAlarmException, ...] = ()
    active_alarm_count: int = 0
    archived_alarm_count: int = 0
    pending_alarm_count: int = 0


@dataclass(slots=True, frozen=True)
class FirewallaAlarm:
    """Normalized alarm record from the Firewalla local runtime.

    ``fired_at`` uses the alarm-specific ``alarmTimestamp`` rather than the
    underlying event ``timestamp``. ``remote_region`` is the ISO alpha-2
    value exposed as ``p.dest.country`` by the local payload.
    """

    alarm_id: str
    alarm_type: str | None
    device_name: str | None
    message: str | None
    state: str | None
    is_archived: bool
    fired_at: float | None
    remote_category: str | None
    remote_host: str | None
    remote_ip: str | None
    remote_app: str | None
    remote_region: str | None
    remote_latitude: str | None
    remote_longitude: str | None
    interface_name: str | None
    protocol: str | None
    severity: str | None
    raw_payload: dict[str, object] = field(default_factory=dict)


@dataclass(slots=True, frozen=True)
class FirewallaAlarmException:
    """Normalized local mute/exception record."""

    exception_id: str
    alarm_id: str | None
    alarm_type: str | None
    target_type: str | None
    target: str | None
    target_name: str | None
    expires_at: int | None
    raw_payload: dict[str, object] = field(default_factory=dict)


def build_rule_hit_attributes(
    hit: FirewallaFlowRecord | None,
) -> dict[str, object]:
    """Build the shared shape for one rule's last matched flow.

    One definition used by both the rule service payload and the rule-backed
    switch entities, so a hit reads identically wherever it is surfaced. Absent
    means the rule has never matched, never "unknown", so callers keep the two
    apart rather than defaulting to a zero count.

    This projects the shared record down to what a rule surface needs. It is a
    deliberate subset rather than the whole record: these keys land on an entity
    attribute, and a record carries 35 fields whose meaning depends on whether it
    was blocked or regular.

    ``host_id`` identifies the host the flow belongs to and is not necessarily a
    MAC; a VPN peer's id is not one. For a blocked record
    ``block_type`` and ``blocked_by_rule_id`` are populated and the byte keys are
    **absent, not zero**: a blocked flow never travelled. For a regular record the
    reverse holds, so ``block_type`` is ``None`` rather than a default.

    Stdlib only, so the models layer stays free of Home Assistant imports.
    """
    if hit is None:
        return {
            "matched_at_timestamp": None,
            "matched_at": None,
            "is_blocked": None,
            "block_type": None,
            "blocked_by_rule_id": None,
            "host_id": None,
            "host_ip": None,
            "destination": None,
            "destination_kind": None,
            "destination_ip": None,
            "destination_mac": None,
            "port": None,
            "host_port": None,
            "protocol": None,
            "download_bytes": None,
            "upload_bytes": None,
            "duration_seconds": None,
            "event_count": None,
            "network_id": None,
            "app": None,
            "category": None,
            "region": None,
        }
    return {
        "matched_at_timestamp": hit.timestamp,
        "matched_at": iso_instant(hit.timestamp),
        "is_blocked": hit.is_blocked,
        "block_type": hit.block_type,
        "blocked_by_rule_id": hit.blocked_by_rule_id,
        "host_id": hit.device_id,
        "host_ip": hit.device_ip,
        "destination": hit.destination,
        "destination_kind": hit.destination_kind,
        "destination_ip": hit.destination_ip,
        "destination_mac": hit.destination_mac,
        "port": hit.port,
        "host_port": hit.device_port,
        "protocol": hit.protocol,
        "download_bytes": hit.download_bytes,
        "upload_bytes": hit.upload_bytes,
        "duration_seconds": hit.duration_seconds,
        "event_count": hit.event_count,
        "network_id": hit.network_id,
        "app": hit.app,
        "category": hit.category,
        "region": hit.region,
    }


def format_policy_rule_name(rule: FirewallaPolicyRule) -> str:
    """Build a readable state-free name for one normalized policy rule."""
    if rule.custom_name is not None:
        return rule.custom_name

    applicability = f" for {', '.join(rule.applies_to)}" if rule.applies_to else ""

    if rule.is_tag_scoped:
        if rule.target_name:
            return f"{rule.action} internet for {rule.target_name}"
        return f"{rule.action} internet{applicability}"

    display_target = rule.target
    if rule.target_name:
        prettified_target = rule.target.replace(
            _PRETTIFIED_TARGET_SEPARATOR,
            _PRETTIFIED_TARGET_REPLACEMENT,
        )
        target_is_internal_id = rule.target_type in {
            RULE_TARGET_TYPE_NETWORK,
            RULE_TARGET_TYPE_CATEGORY,
        } and _looks_like_internal_identifier(rule.target)
        target_is_internal_category_ref = (
            rule.target_type == RULE_TARGET_TYPE_CATEGORY
            and rule.target.startswith(_APP_CATEGORY_TARGET_PREFIX)
        )
        if (
            rule.target_name.casefold() == prettified_target.casefold()
            or target_is_internal_id
            or target_is_internal_category_ref
        ):
            display_target = rule.target_name
        elif rule.target_name != rule.target:
            display_target = f"{rule.target_name} [{rule.target}]"
        else:
            display_target = rule.target_name

    if (
        applicability
        and rule.target_name
        and applicability == f" for {rule.target_name}"
    ):
        applicability = ""

    return f"{rule.action} {rule.target_type} {display_target}{applicability}"


def format_policy_rule_label(rule: FirewallaPolicyRule) -> str:
    """Build a readable label for one normalized Firewalla policy rule."""
    status = _STATUS_ENABLED if rule.enabled else _STATUS_DISABLED
    return f"{format_policy_rule_name(rule)} ({status})"


def supports_rule_switch(rule: FirewallaPolicyRule) -> bool:
    """Return whether a persistent existing rule can back an update-only switch."""
    if rule.is_temporary:
        return False

    if rule.action not in _SUPPORTED_SWITCH_RULE_ACTIONS:
        return False

    if rule.purpose in _EXCLUDED_SWITCH_RULE_PURPOSES:
        return False

    return rule.purpose in _SUPPORTED_SWITCH_RULE_PURPOSES


@dataclass(slots=True, frozen=True)
class FirewallaRuleTemplate:
    """Persisted template used to recreate and match one rule-backed switch."""

    source_rule_id: str
    name: str
    action: str
    target: str
    target_type: str
    scope: tuple[str, ...] = ()
    tag_refs: tuple[str, ...] = ()
    dnsmasq_only: bool | None = None
    use_bf: bool = True
    alarm_id: str | None = None

    @classmethod
    def from_rule(cls, rule: FirewallaPolicyRule) -> FirewallaRuleTemplate:
        """Build a durable template from one currently selected policy rule."""
        return cls(
            source_rule_id=rule.rule_id,
            name=format_policy_rule_name(rule),
            action=rule.action,
            target=rule.target,
            target_type=rule.target_type,
            scope=_normalize_ref_values(rule.scope),
            tag_refs=_normalize_ref_values(rule.tag_refs),
            dnsmasq_only=rule.dnsmasq_only,
            alarm_id=rule.alarm_id,
        )

    @classmethod
    def from_alarm(
        cls,
        alarm: FirewallaAlarm,
        *,
        action: str = RULE_ACTION_BLOCK,
    ) -> FirewallaRuleTemplate | None:
        """Build a block template from an alarm's target and device scope.

        Blocking in the Firewalla app is an ordinary policy-rule create whose
        target is the alarm's remote domain/IP and whose scope is the alarm's
        device. The alarm id is carried as a back-reference so the resulting
        rule can be resolved and removed later.
        """
        if alarm.remote_host:
            target, target_type = alarm.remote_host, RULE_TARGET_TYPE_DNS
        elif alarm.remote_ip:
            target, target_type = alarm.remote_ip, RULE_TARGET_TYPE_IP
        else:
            return None

        raw_mac = alarm.raw_payload.get(_RAW_ALARM_DEVICE_MAC_KEY)
        device_mac = normalize_mac_address(
            raw_mac if isinstance(raw_mac, str) else None
        )
        if not device_mac:
            return None

        return cls(
            source_rule_id=alarm.alarm_id,
            name=alarm.remote_host or alarm.remote_ip or alarm.alarm_id,
            action=action,
            target=target,
            target_type=target_type,
            scope=(device_mac,),
            dnsmasq_only=True if target_type == RULE_TARGET_TYPE_DNS else None,
            alarm_id=alarm.alarm_id,
        )

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> FirewallaRuleTemplate | None:
        """Deserialize a stored rule template from config entry options."""
        source_rule_id = data.get(_TEMPLATE_DATA_SOURCE_RULE_ID_KEY)
        name = data.get(_TEMPLATE_DATA_NAME_KEY)
        action = data.get(_TEMPLATE_DATA_ACTION_KEY)
        target = data.get(_TEMPLATE_DATA_TARGET_KEY)
        target_type = data.get(_TEMPLATE_DATA_TARGET_TYPE_KEY)
        if not all(
            isinstance(value, str) and value
            for value in (source_rule_id, name, action, target, target_type)
        ):
            return None
        assert isinstance(source_rule_id, str)
        assert isinstance(name, str)
        assert isinstance(action, str)
        assert isinstance(target, str)
        assert isinstance(target_type, str)

        raw_scope = data.get(_TEMPLATE_DATA_SCOPE_KEY)
        scope = (
            tuple(item for item in raw_scope if isinstance(item, str) and item)
            if isinstance(raw_scope, list)
            else ()
        )
        raw_tag_refs = data.get(_TEMPLATE_DATA_TAG_REFS_KEY)
        tag_refs = (
            tuple(item for item in raw_tag_refs if isinstance(item, str) and item)
            if isinstance(raw_tag_refs, list)
            else ()
        )
        dnsmasq_only = data.get(_TEMPLATE_DATA_DNSMASQ_ONLY_KEY)
        if dnsmasq_only is not None and not isinstance(dnsmasq_only, bool):
            dnsmasq_only = None
        use_bf = data.get(_TEMPLATE_DATA_USE_BF_KEY)

        return cls(
            source_rule_id=source_rule_id,
            name=name,
            action=action,
            target=target,
            target_type=target_type,
            scope=_normalize_ref_values(scope),
            tag_refs=_normalize_ref_values(tag_refs),
            dnsmasq_only=dnsmasq_only,
            use_bf=use_bf if isinstance(use_bf, bool) else True,
            alarm_id=_normalized_optional_string(data.get(_TEMPLATE_DATA_ALARM_ID_KEY)),
        )

    def to_dict(self) -> FirewallaRuleTemplateDict:
        """Serialize the template for config entry option storage."""
        payload: FirewallaRuleTemplateDict = {
            _TEMPLATE_DATA_SOURCE_RULE_ID_KEY: self.source_rule_id,
            _TEMPLATE_DATA_NAME_KEY: self.name,
            _TEMPLATE_DATA_ACTION_KEY: self.action,
            _TEMPLATE_DATA_TARGET_KEY: self.target,
            _TEMPLATE_DATA_TARGET_TYPE_KEY: self.target_type,
            _TEMPLATE_DATA_SCOPE_KEY: list(self.scope),
            _TEMPLATE_DATA_TAG_REFS_KEY: list(self.tag_refs),
            _TEMPLATE_DATA_DNSMASQ_ONLY_KEY: self.dnsmasq_only,
            _TEMPLATE_DATA_USE_BF_KEY: self.use_bf,
        }
        if self.alarm_id is not None:
            payload[_TEMPLATE_DATA_ALARM_ID_KEY] = self.alarm_id
        return payload

    def build_create_value(self, *, updated_time: float) -> FirewallaRuleCreatePayload:
        """Build the confirmed persistent create payload for this template."""
        payload: FirewallaRuleCreatePayload = {
            _CREATE_PAYLOAD_ACTION_KEY: self.action,
            _CREATE_PAYLOAD_APP_TIME_USAGE_KEY: {},
            _CREATE_PAYLOAD_DISTURB_LEVEL_KEY: "",
            _CREATE_PAYLOAD_DISTURB_METHOD_KEY: {},
            _CREATE_PAYLOAD_DURATION_KEY: "",
            _CREATE_PAYLOAD_SCOPE_KEY: list(self.scope),
            _CREATE_PAYLOAD_TARGET_KEY: self.target,
            _CREATE_PAYLOAD_TRUST_KEY: "",
            _CREATE_PAYLOAD_TYPE_KEY: self.target_type,
            _CREATE_PAYLOAD_UPDATED_TIME_KEY: updated_time,
            _CREATE_PAYLOAD_USE_BF_KEY: self.use_bf,
        }
        if self.tag_refs:
            payload[_CREATE_PAYLOAD_TAG_KEY] = list(self.tag_refs)
        if self.dnsmasq_only is not None:
            payload[_CREATE_PAYLOAD_DNSMASQ_ONLY_KEY] = self.dnsmasq_only
        if self.alarm_id is not None:
            payload[_CREATE_PAYLOAD_ALARM_ID_KEY] = self.alarm_id
        return payload
