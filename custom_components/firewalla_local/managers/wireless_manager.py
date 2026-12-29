"""Wireless-domain orchestration for Firewalla Local AP7 access points."""

from __future__ import annotations

import re
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from math import isfinite
from typing import Any, Final

from homeassistant.helpers import device_registry as dr
from homeassistant.util.json import JsonObjectType

from ..api import FirewallaApiClient
from ..coordinator import FirewallaConfigEntry, FirewallaDataUpdateCoordinator
from ..helpers.attribute_budget import DISPLAY_TEXT_BOUND_BYTES
from ..models import FirewallaAccessPointStatus
from ..utils.values import (
    normalized_bool,
    normalized_epoch_seconds,
    normalized_float,
    normalized_int,
    normalized_integral_int,
    normalized_number,
    normalized_string,
)
from .base_manager import FirewallaBaseManager

_RAW_NETWORK_CONFIG_KEY: Final = "networkConfig"
_RAW_SWITCH_TOPOLOGY_KEY: Final = "switchTopology"
_RAW_APC_KEY: Final = "apc"
_RAW_PROFILE_KEY: Final = "profile"
_RAW_ASSETS_KEY: Final = "assets"
_RAW_ASSETS_TEMPLATE_KEY: Final = "assets_template"
_RAW_WIFI_NETWORKS_KEY: Final = "wifiNetworks"
_RAW_SSID_PROFILES_KEY: Final = "ssidProfiles"
_RAW_PAUSED_KEY: Final = "paused"
_RAW_SSID_KEY: Final = "ssid"
_RAW_BAND_KEY: Final = "band"
_RAW_ENCRYPTION_KEY: Final = "encryption"
_RAW_WPA3_KEY: Final = "wpa3"
_RAW_SYS_CONFIG_KEY: Final = "sysConfig"
_RAW_NAME_KEY: Final = "name"
_RAW_MODEL_KEY: Final = "model"
_RAW_INTF_KEY: Final = "intf"
_RAW_VLAN_KEY: Final = "vlan"
_RAW_TS_KEY: Final = "ts"
_RAW_CHANNEL_KEY: Final = "channel"
_RAW_TX_POWER_KEY: Final = "txPower"
_RAW_COUNTRY_KEY: Final = "country"
_RAW_MESH_MODE_KEY: Final = "meshMode"
_RAW_TIMEZONE_KEY: Final = "timezone"
_RAW_PAUSE_WIFI_KEY: Final = "pauseWifi"
_RAW_DISABLE_ACL_KEY: Final = "disableAcl"
_RAW_LED_KEY: Final = "led"
_RAW_TYPE_KEY: Final = "type"
_RAW_AP_TYPE_KEY: Final = "ap"
_RAW_DEVICE_TYPE_KEY: Final = "device"
_RAW_CHILDREN_KEY: Final = "children"
_RAW_HOSTS_KEY: Final = "hosts"
_RAW_STA_INFO_KEY: Final = "staInfo"
_RAW_ASSET_UID_KEY: Final = "assetUID"
_RAW_MAC_KEY: Final = "mac"
_RAW_APS_KEY: Final = "aps"
_RAW_WIFIS_KEY: Final = "wifis"
_RAW_HEALTHY_KEY: Final = "healthy"
_RAW_HEALTHY_SINCE_KEY: Final = "healthySince"
_RAW_CPU_KEY: Final = "cpu"
_RAW_FREE_MEM_KEY: Final = "freeMem"
_RAW_SYS_UPTIME_KEY: Final = "sysUptime"
_RAW_VERSION_KEY: Final = "version"
_RAW_BACKHAUL_STATE_KEY: Final = "backhaulState"
_RAW_ACTIVE_UPLINK_KEY: Final = "activeUplink"
_RAW_LLDP_KEY: Final = "lldp"
_RAW_ENTRIES_KEY: Final = "entries"
_RAW_PORT_KEY: Final = "port"
_RAW_CHASSIS_ID_KEY: Final = "chassis_id"
_RAW_ETHS_KEY: Final = "eths"
_RAW_CONNECTED_KEY: Final = "connected"
_RAW_LINK_STATE_KEY: Final = "linkState"
_RAW_LINK_SPEED_KEY: Final = "linkSpeed"
_RAW_ECM_CONN_COUNT_KEY: Final = "ecmConnCount"
_RAW_LOAD_AVG_KEY: Final = "loadAvg"
_RAW_FREE_OVERLAYFS_KEY: Final = "freeOverlayfs"
_RAW_IMAGE_LAST_UPDATE_TS_KEY: Final = "imageLastUpdateTs"
_RAW_LAST_CONFIG_APPLY_TS_KEY: Final = "lastConfigApplyTs"
_RAW_VER_KEY: Final = "ver"
_RAW_IP_KEY: Final = "ip"
_RAW_SWITCH_SYS_CONFIG_KEY: Final = "switchSysConfig"
_RAW_PORT_SETTINGS_KEY: Final = "portSettings"
_RAW_PVID_KEY: Final = "pvid"
_RAW_UNTAGGED_KEY: Final = "untagged"
_RAW_TAGGED_KEY: Final = "tagged"
_RAW_APP_KEY: Final = "app"
_RAW_LAN_UID_KEY: Final = "lanUid"
_RAW_GLOBAL_SYS_CONFIG_KEY: Final = "globalSysConfig"
_RAW_STP_KEY: Final = "stp"
_RAW_ENABLE_KEY: Final = "enable"
_RAW_PROTOCOL_KEY: Final = "protocol"
_RAW_STORM_CONTROL_KEY: Final = "stormControl"
_RAW_FLOW_CONTROL_KEY: Final = "flowControl"
_RAW_LLDPD_KEY: Final = "lldpd"
_RAW_ENABLED_KEY: Final = "enabled"
_RAW_AUTO_STEER_KEY: Final = "autoSteer"
_RAW_AUTO_OPTIMIZE_WIFI_KEY: Final = "autoOptimizeWifi"
_RAW_USE_DFS_CHANNELS_KEY: Final = "useDfsChannels"
_RAW_LATENCY_TO_CONTROLLER_KEY: Final = "latencyToController"
_RAW_UPSTREAM_RSSIS_KEY: Final = "upstreamRSSIs"
_RAW_UPSTREAM_RX_RATES_KEY: Final = "upstreamRxRates"
_RAW_UPSTREAM_TX_RATES_KEY: Final = "upstreamTxRates"
_RAW_WIDTH_KEY: Final = "width"
_RAW_TEMP_KEY: Final = "temp"
_RAW_TX_BYTES_KEY: Final = "txBytes"
_RAW_RX_BYTES_KEY: Final = "rxBytes"
_RAW_RSSI_KEY: Final = "rssi"
_RAW_SNR_KEY: Final = "snr"
_RAW_BSSID_KEY: Final = "bssid"
_RAW_TX_RATE_KEY: Final = "txRate"
_RAW_RX_RATE_KEY: Final = "rxRate"
_RAW_SWITCH_INFO_KEY: Final = "switchInfo"
_RAW_INFO_KEY: Final = "info"
_RAW_SYSTEM_STATUS_KEY: Final = "systemStatus"
_RAW_FIRMWARE_VERSION_KEY: Final = "firmwareVersion"
_RAW_BUDGET_UTIL_KEY: Final = "budgetUtil"
_RAW_CPU_UTIL_KEY: Final = "cpuUtil"
_RAW_MEM_UTIL_KEY: Final = "memUtil"
_RAW_TOTAL_KEY: Final = "total"
_RAW_FREE_KEY: Final = "free"
_RAW_PORTS_KEY: Final = "ports"
_RAW_LINK_UP_KEY: Final = "linkUp"
_RAW_UPTIME_KEY: Final = "uptime"
_RAW_SWITCH_TYPE_KEY: Final = "switch"
_RAW_CONNECTION_TYPE_KEY: Final = "connectionType"
_RAW_WIRED_CONNECTION_TYPE: Final = "wired"
_RAW_PARENT_PORT_KEY: Final = "parent_port"
_RAW_CHILD_PORT_KEY: Final = "child_port"

_CANONICAL_BAND_ORDER: Final = {"2g": 0, "5g": 1, "6g": 2}
_MAX_MISSING_TOPOLOGY_POLLS: Final = 2
_SWITCH_CPU_FIELDS: Final = (
    "usr",
    "nice",
    "sys",
    "iowait",
    "irq",
    "soft",
    "steal",
    "guest",
    "idle",
)
_SWITCH_CPU_IDLE_INDEX: Final = 8


def _as_str(value: object) -> str | None:
    """Return a non-empty stripped string, or None."""
    return normalized_string(value)


def _as_int(value: object) -> int | None:
    """Return an integer when one can be honestly derived."""
    return normalized_int(value)


def _as_float(value: object) -> float | None:
    """Return a finite float when one can be honestly derived."""
    parsed = normalized_float(value)
    if parsed is None or not isfinite(parsed):
        return None
    return parsed


def _as_number(value: object) -> int | float | None:
    """Return an int or finite float when one can be honestly derived."""
    parsed = normalized_number(value)
    if isinstance(parsed, float) and not isfinite(parsed):
        return None
    return parsed


def _as_number_tuple(value: object) -> tuple[int | float, ...] | None:
    """Return a tuple of numbers from a list payload, or None if malformed."""
    if not isinstance(value, list):
        return None
    numbers = [num for item in value if (num := _as_number(item)) is not None]
    if value and not numbers:
        return None
    return tuple(numbers)


_MAC_RE: Final = re.compile(r"^[0-9a-f]{2}(?::[0-9a-f]{2}){5}$")


def _format_valid_mac(value: object) -> str | None:
    """Return a formatted lowercase MAC address if valid, else None."""
    raw = _as_str(value)
    if raw is None:
        return None
    formatted = dr.format_mac(raw)
    if _MAC_RE.fullmatch(formatted):
        return formatted
    return None


def _as_bool(value: object) -> bool | None:
    """Return a boolean under the shared policy, or None."""
    return normalized_bool(value)


def _as_int_list(value: object) -> tuple[int, ...]:
    """Return integral ints from a list payload, skipping malformed members."""
    if not isinstance(value, list):
        return ()
    return tuple(
        item
        for item in (normalized_integral_int(raw) for raw in value)
        if item is not None
    )


def _raw_port_str(value: object) -> str | None:
    """Return a stripped non-empty raw port string for uplink comparison.

    Overlong digit strings are not port numbers: like the configured and
    live port parsers, values over 10 digits read as absent instead of
    risking an unbounded ``int`` conversion.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        if value < 0:
            return None
        try:
            raw: str | None = str(value)
        except ValueError:
            return None
    else:
        raw = _as_str(value)
    if raw is not None and raw.isascii() and raw.isdigit() and len(raw) > 10:
        return None
    return raw


def normalize_topology_port(value: object) -> int | str | None:
    """Normalize one switchTopology port value.

    ASCII whole-number strings become ``int``; ``""``, whitespace-only, and
    ``None`` return ``None``; non-numeric strings are returned stripped.
    Digit strings over 10 characters read as absent rather than risking an
    unbounded ``int`` conversion.
    """
    raw = _raw_port_str(value)
    if raw is None:
        return None
    if raw.isascii() and raw.isdigit():
        return int(raw)
    return raw


def _sort_bands(bands: set[str]) -> tuple[str, ...]:
    """Return bands ordered canonically (2g, 5g, 6g, then alphabetical)."""
    return tuple(
        sorted(bands, key=lambda band: (_CANONICAL_BAND_ORDER.get(band, 99), band))
    )


class FirewallaSsidProfile:
    """Normalized view of one AP7 SSID profile."""

    __slots__ = (
        "band",
        "encryption",
        "interface",
        "paused",
        "profile_uuid",
        "ssid",
        "vlan",
        "wpa3",
    )

    def __init__(
        self,
        *,
        profile_uuid: str,
        ssid: str | None,
        band: str | None,
        encryption: str | None,
        wpa3: bool | None,
        paused: bool,
        vlan: int | None,
        interface: str | None,
    ) -> None:
        """Initialize one SSID profile."""
        self.profile_uuid = profile_uuid
        self.ssid = ssid
        self.band = band
        self.encryption = encryption
        self.wpa3 = wpa3
        self.paused = paused
        self.vlan = vlan
        self.interface = interface

    @property
    def display_name(self) -> str:
        """Return a readable display name for the profile."""
        if self.ssid:
            return self.ssid
        return self.profile_uuid


@dataclass(slots=True, frozen=True)
class FirewallaApcGlobalConfig:
    """Normalized controller-wide switch and Wi-Fi flags from apc.globalSysConfig."""

    stp_enabled: bool | None = None
    stp_protocol: str | None = None
    storm_control: bool | None = None
    flow_control: bool | None = None
    lldp_enabled: bool | None = None
    wifi_auto_steer: bool | None = None
    wifi_auto_optimize: bool | None = None
    wifi_dfs_channels: bool | None = None


@dataclass(slots=True, frozen=True)
class FirewallaSwitchPortSetting:
    """Normalized switch port VLAN configuration from switchSysConfig.portSettings."""

    port: int
    pvid: int | None = None
    untagged: tuple[int, ...] = ()
    tagged: tuple[int, ...] = ()
    lan_uid: str | None = None


class FirewallaAccessPoint:
    """Normalized view of one AP7 access point or Firewalla switch."""

    __slots__ = (
        "asset_id",
        "channel_2g",
        "channel_5g",
        "channel_6g",
        "client_count",
        "country",
        "disable_acl",
        "firmware_version",
        "ip_address",
        "led",
        "mesh_mode",
        "model",
        "name",
        "pause_wifi",
        "port_settings",
        "ports_truncated",
        "timezone",
        "tx_power",
        "tx_power_by_band",
    )

    def __init__(
        self,
        *,
        asset_id: str,
        name: str | None,
        model: str | None,
        channel_5g: str | None,
        channel_2g: str | None,
        channel_6g: str | None = None,
        led: str | None,
        tx_power: str | None,
        tx_power_by_band: dict[str, int] | None = None,
        country: str | None,
        mesh_mode: str | None,
        timezone: str | None,
        pause_wifi: bool | None,
        disable_acl: bool | None,
        client_count: int | None,
        firmware_version: str | None = None,
        ip_address: str | None = None,
        port_settings: tuple[FirewallaSwitchPortSetting, ...] = (),
        ports_truncated: bool = False,
    ) -> None:
        """Initialize one access point or switch."""
        self.asset_id = asset_id
        self.name = name
        self.model = model
        self.channel_5g = channel_5g
        self.channel_2g = channel_2g
        self.channel_6g = channel_6g
        self.led = led
        self.tx_power = tx_power
        self.tx_power_by_band = (
            dict(tx_power_by_band) if tx_power_by_band is not None else {}
        )
        self.country = country
        self.mesh_mode = mesh_mode
        self.timezone = timezone
        self.pause_wifi = pause_wifi
        self.disable_acl = disable_acl
        self.client_count = client_count
        self.firmware_version = firmware_version
        self.ip_address = ip_address
        self.port_settings = port_settings
        self.ports_truncated = ports_truncated

    def is_access_point(self, *, has_live: bool = False) -> bool:
        """Return whether this asset is a Wi-Fi access point (not a switch)."""
        model = _as_str(self.model)
        if model is not None:
            normalized = model.lower()
            if normalized.startswith("fwap"):
                return True
            if normalized.startswith("fwsw"):
                return False
        return has_live

    def is_switch(self) -> bool:
        """Return whether this asset is a Firewalla switch (model starts with fwsw)."""
        model = _as_str(self.model)
        return model is not None and model.lower().startswith("fwsw")


@dataclass(slots=True, frozen=True)
class FirewallaAccessPointPortLive:
    """Normalized live Ethernet port view for one AP7 access point."""

    port: str
    connected: bool | None = None
    link_state: str | None = None
    link_speed_mbps: int | None = None
    tx_bytes: int | None = None
    rx_bytes: int | None = None


@dataclass(slots=True, frozen=True)
class FirewallaAccessPointLive:
    """Normalized live radio, health, and uplink view for one AP7 access point."""

    asset_id: str
    mac: str | None = None
    bands: tuple[str, ...] = ()
    channel_by_band: dict[str, int] = field(default_factory=dict)
    width_by_band: dict[str, int] = field(default_factory=dict)
    tx_power_by_band: dict[str, int] = field(default_factory=dict)
    temperature_by_band: dict[str, int] = field(default_factory=dict)
    healthy: str | None = None
    healthy_since: float | None = None
    cpu_percent: float | None = None
    free_memory_percent: float | None = None
    boot_time: datetime | None = None
    firmware_version: str | None = None
    backhaul_state: str | None = None
    uplink_speed_mbps: int | None = None
    uplink_mac: str | None = None
    latency_ms: float | None = None
    upstream_rssis: tuple[int | float, ...] | None = None
    upstream_rx_rates: tuple[int | float, ...] | None = None
    upstream_tx_rates: tuple[int | float, ...] | None = None
    ports: dict[str, FirewallaAccessPointPortLive] = field(default_factory=dict)
    ecm_conn_count: int | None = None
    load_1m: float | None = None
    load_5m: float | None = None
    load_15m: float | None = None
    free_storage_percent: float | None = None
    last_firmware_update: datetime | None = None
    last_config_applied: datetime | None = None


@dataclass(slots=True, frozen=True)
class FirewallaSwitchPortLive:
    """Normalized live Ethernet port view for one Firewalla switch."""

    port: str
    link_up: bool | None = None
    link_speed_mbps: int | None = None


@dataclass(slots=True, frozen=True)
class FirewallaSwitchLive:
    """Normalized live health and port view for one Firewalla switch."""

    asset_id: str
    mac: str | None = None
    healthy: str | None = None
    cpu_percent: float | None = None
    free_memory_percent: float | None = None
    uptime_seconds: int | float | None = None
    firmware_version: str | None = None
    agent_version: str | None = None
    poe_budget_raw: int | float | None = None
    ports: dict[str, FirewallaSwitchPortLive] = field(default_factory=dict)
    ports_truncated: bool = False


@dataclass(slots=True, frozen=True)
class FirewallaWiredAttachment:
    """Normalized wired host attachment under a Firewalla switch."""

    host_mac: str
    switch_mac: str
    switch_asset_id: str | None
    switch_name: str | None
    switch_port: int | str | None


@dataclass(slots=True, frozen=True)
class FirewallaSwitchUplink:
    """Normalized Firewalla switch uplink and upstream node."""

    asset_id: str
    switch_mac: str
    uplink_port: int | str | None
    upstream_type: str | None
    upstream_mac: str | None
    upstream_name: str | None
    upstream_port: int | str | None


@dataclass(slots=True, frozen=True)
class FirewallaStaConnection:
    """Normalized per-host Wi-Fi connection info from hosts[].staInfo."""

    mac: str
    ap_asset_id: str | None = None
    ap_mac: str | None = None
    ap_name: str | None = None
    bssid: str | None = None
    ssid: str | None = None
    band: str | None = None
    channel: int | None = None
    rssi: int | None = None
    snr: int | None = None
    tx_rate: int | None = None
    rx_rate: int | None = None


class FirewallaWirelessConnection:
    """Normalized per-client connection info from switchTopology.

    Covers both wired and wireless clients attached to the box or an AP7.
    """

    __slots__ = (
        "ap_name",
        "band",
        "connection_type",
        "mac",
        "rssi",
        "ssid",
    )

    def __init__(
        self,
        *,
        mac: str,
        connection_type: str | None,
        ssid: str | None,
        band: str | None,
        rssi: int | None,
        ap_name: str | None,
    ) -> None:
        """Initialize one wired or wireless connection."""
        self.mac = mac
        self.connection_type = connection_type
        self.ssid = ssid
        self.band = band
        self.rssi = rssi
        self.ap_name = ap_name


class FirewallaWirelessManager(FirewallaBaseManager):
    """Own the AP7 wireless config surface from the raw init payload."""

    def __init__(
        self,
        coordinator: FirewallaDataUpdateCoordinator,
        entry: FirewallaConfigEntry,
        client: FirewallaApiClient,
    ) -> None:
        """Initialize the wireless manager."""
        super().__init__(coordinator, entry, client)
        self._last_payload: dict[str, object] = {}
        self._access_points: tuple[FirewallaAccessPoint, ...] = ()
        self._access_points_live: dict[str, FirewallaAccessPointLive] = {}
        self._global_sys_config: FirewallaApcGlobalConfig | None = None
        self._ap_lookup: dict[str, str] = {}
        self._sta_connections: tuple[FirewallaStaConnection, ...] = ()
        self._sta_by_mac: dict[str, FirewallaStaConnection] = {}
        self._sta_client_counts_by_ap: dict[str, int] = {}
        self._sta_band_client_counts_by_ap: dict[str, dict[str, int]] = {}
        self._ssid_client_counts: dict[str, int] = {}
        self._ssid_band_tx_bytes: dict[tuple[str, str], int] = {}
        self._ssid_band_rx_bytes: dict[tuple[str, str], int] = {}
        self._has_sta_data: bool = False
        self._topology_tree: tuple[dict[str, Any], ...] = ()
        self._missing_topology_polls: int = 0
        self._wired_attachments_by_mac: dict[str, FirewallaWiredAttachment] = {}
        self._switch_uplinks_by_asset_id: dict[str, FirewallaSwitchUplink] = {}
        self._switches_live: dict[str, FirewallaSwitchLive] = {}
        self._missing_switch_polls: int = 0
        self._prev_switch_cpu_counters: dict[str, tuple[float, ...]] = {}
        self._last_switch_cpu_percent: dict[str, float] = {}
        self._has_authoritative_apc_assets: bool = False

    def handle_refresh(self, payload: Mapping[str, object]) -> None:
        """Store the latest raw init payload for wireless reads."""
        self._last_payload = dict(payload)
        self._has_authoritative_apc_assets = self._has_apc_asset_inventory(payload)
        self._update_topology_tree(payload)
        self._access_points = self._parse_base_access_points()
        self._global_sys_config = self._parse_global_sys_config()
        self._ap_lookup = self._build_ap_lookup(self._access_points)
        self._access_points_live = self._parse_access_points_live(self._access_points)
        self._parse_switches_live_into_cache()
        self._parse_sta_connections()
        client_counts = self._build_ap_client_counts()
        for ap in self._access_points:
            ap.client_count = client_counts.get(ap.asset_id)
        (
            self._wired_attachments_by_mac,
            self._switch_uplinks_by_asset_id,
        ) = self._parse_wired_topology()

    @property
    def has_authoritative_apc_assets(self) -> bool:
        """Return whether the last refresh carried a usable APC asset map.

        Pruning must only run against a confirmed inventory: a payload whose
        ``networkConfig.apc.assets`` is missing or malformed says nothing
        about retired assets, so reconcilers skip destructive deletes.
        """
        return self._has_authoritative_apc_assets

    @staticmethod
    def _has_apc_asset_inventory(payload: Mapping[str, object]) -> bool:
        """Return True only when apc.assets is a fully usable mapping.

        A null or otherwise malformed asset row means the inventory is only
        partial: pruning against it could mistake a degraded payload for a
        retirement, so reconcilers skip destructive deletes instead.
        """
        raw_network_config = payload.get(_RAW_NETWORK_CONFIG_KEY)
        if not isinstance(raw_network_config, dict):
            return False
        raw_apc = raw_network_config.get(_RAW_APC_KEY)
        if not isinstance(raw_apc, dict):
            return False
        raw_assets = raw_apc.get(_RAW_ASSETS_KEY)
        return isinstance(raw_assets, dict) and all(
            isinstance(asset, dict) for asset in raw_assets.values()
        )

    def _update_topology_tree(self, payload: Mapping[str, object]) -> None:
        """Keep the last good topology tree through up to two failed polls."""
        extracted_tree = self._extract_topology_tree(payload)
        if extracted_tree is not None:
            self._topology_tree = extracted_tree
            self._missing_topology_polls = 0
        elif self._topology_tree:
            self._missing_topology_polls += 1
            if self._missing_topology_polls > _MAX_MISSING_TOPOLOGY_POLLS:
                self._topology_tree = ()
                self._missing_topology_polls = 0

    @staticmethod
    def _extract_topology_tree(
        payload: Mapping[str, object],
    ) -> tuple[dict[str, Any], ...] | None:
        """Extract non-empty dict roots from switchTopology.info.tree."""
        raw_switch_topology = payload.get(_RAW_SWITCH_TOPOLOGY_KEY)
        if not isinstance(raw_switch_topology, dict):
            return None
        raw_info = raw_switch_topology.get("info")
        if not isinstance(raw_info, dict):
            return None
        raw_tree = raw_info.get("tree")
        if not isinstance(raw_tree, list):
            return None
        roots = tuple(node for node in raw_tree if isinstance(node, dict))
        return roots or None

    def _resolve_node_name(
        self, node: Mapping[str, Any], mac: str | None
    ) -> str | None:
        """Prefer the configured apc.assets name for a node, else its tree name."""
        if mac is not None:
            asset_id = self._resolve_ap_asset_id(mac)
            if asset_id is not None:
                asset = self.get_access_point(asset_id)
                if (
                    asset is not None
                    and (asset_name := _as_str(asset.name)) is not None
                ):
                    return asset_name
        return _as_str(node.get(_RAW_NAME_KEY))

    def _parse_wired_topology(
        self,
    ) -> tuple[dict[str, FirewallaWiredAttachment], dict[str, FirewallaSwitchUplink]]:
        """Parse wired host attachments and switch uplinks from the retained tree."""
        if not self._topology_tree:
            return {}, {}

        attachments: dict[str, FirewallaWiredAttachment] = {}
        uplinks: dict[str, FirewallaSwitchUplink] = {}

        def walk(node: object, parent: Mapping[str, Any] | None) -> None:
            if not isinstance(node, dict):
                return

            node_type = _as_str(node.get(_RAW_TYPE_KEY))
            if node_type == _RAW_SWITCH_TYPE_KEY:
                switch_mac = _format_valid_mac(node.get(_RAW_MAC_KEY))
                if switch_mac is not None:
                    asset_id = self._resolve_ap_asset_id(switch_mac)
                    if asset_id is not None and self.is_switch(asset_id):
                        upstream_type: str | None = None
                        upstream_mac: str | None = None
                        upstream_name: str | None = None
                        if parent is not None:
                            upstream_type = _as_str(parent.get(_RAW_TYPE_KEY))
                            upstream_mac = _format_valid_mac(parent.get(_RAW_MAC_KEY))
                            upstream_name = self._resolve_node_name(
                                parent, upstream_mac
                            )
                        uplinks.setdefault(
                            asset_id,
                            FirewallaSwitchUplink(
                                asset_id=asset_id,
                                switch_mac=switch_mac,
                                uplink_port=normalize_topology_port(
                                    node.get(_RAW_CHILD_PORT_KEY)
                                ),
                                upstream_type=upstream_type,
                                upstream_mac=upstream_mac,
                                upstream_name=upstream_name,
                                upstream_port=normalize_topology_port(
                                    node.get(_RAW_PARENT_PORT_KEY)
                                ),
                            ),
                        )
            elif (
                node_type == _RAW_DEVICE_TYPE_KEY
                and parent is not None
                and _as_str(parent.get(_RAW_TYPE_KEY)) == _RAW_SWITCH_TYPE_KEY
                and _as_str(node.get(_RAW_CONNECTION_TYPE_KEY))
                == _RAW_WIRED_CONNECTION_TYPE
            ):
                host_mac = _format_valid_mac(node.get(_RAW_MAC_KEY))
                switch_mac = _format_valid_mac(parent.get(_RAW_MAC_KEY))
                switch_child_port_raw = _raw_port_str(parent.get(_RAW_CHILD_PORT_KEY))
                host_parent_port_raw = _raw_port_str(node.get(_RAW_PARENT_PORT_KEY))
                is_uplink_host = (
                    switch_child_port_raw is not None
                    and host_parent_port_raw == switch_child_port_raw
                )
                if (
                    host_mac is not None
                    and switch_mac is not None
                    and not is_uplink_host
                ):
                    attachments.setdefault(
                        host_mac,
                        FirewallaWiredAttachment(
                            host_mac=host_mac,
                            switch_mac=switch_mac,
                            switch_asset_id=self._resolve_ap_asset_id(switch_mac),
                            switch_name=self._resolve_node_name(parent, switch_mac),
                            switch_port=normalize_topology_port(
                                node.get(_RAW_PARENT_PORT_KEY)
                            ),
                        ),
                    )

            raw_children = node.get(_RAW_CHILDREN_KEY)
            if isinstance(raw_children, list):
                for child in raw_children:
                    walk(child, node)

        for root in self._topology_tree:
            walk(root, None)
        return attachments, uplinks

    def _get_apc(self) -> dict[str, Any]:
        """Return the current ``networkConfig.apc`` value or an empty dict."""
        raw_network_config = self._last_payload.get(_RAW_NETWORK_CONFIG_KEY)
        if not isinstance(raw_network_config, dict):
            return {}
        raw_apc = raw_network_config.get(_RAW_APC_KEY)
        if not isinstance(raw_apc, dict):
            return {}
        return raw_apc

    def _get_network_config(self) -> dict[str, Any]:
        """Return the current ``networkConfig`` value or an empty dict."""
        raw_network_config = self._last_payload.get(_RAW_NETWORK_CONFIG_KEY)
        if not isinstance(raw_network_config, dict):
            return {}
        return raw_network_config

    def get_ssid_profiles(self) -> tuple[FirewallaSsidProfile, ...]:
        """Return the current SSID profiles with their network mapping."""
        apc = self._get_apc()
        raw_profiles = apc.get(_RAW_PROFILE_KEY)
        if not isinstance(raw_profiles, dict):
            return ()

        # Build a profile-uuid -> (vlan, interface) mapping from wifiNetworks.
        network_map: dict[str, tuple[int | None, str | None]] = {}
        raw_template = apc.get(_RAW_ASSETS_TEMPLATE_KEY)
        if isinstance(raw_template, dict):
            # wifiNetworks lives under the default template (e.g. ap_default).
            for raw_template_value in raw_template.values():
                if not isinstance(raw_template_value, dict):
                    continue
                for raw_network in raw_template_value.get(_RAW_WIFI_NETWORKS_KEY, []):
                    if not isinstance(raw_network, dict):
                        continue
                    vlan = raw_network.get(_RAW_VLAN_KEY)
                    interface = raw_network.get(_RAW_INTF_KEY)
                    raw_ssid_profiles = raw_network.get(_RAW_SSID_PROFILES_KEY)
                    if not isinstance(raw_ssid_profiles, list):
                        continue
                    for profile_uuid in raw_ssid_profiles:
                        if not isinstance(profile_uuid, str):
                            continue
                        network_map[profile_uuid] = (
                            vlan if isinstance(vlan, int) else None,
                            interface if isinstance(interface, str) else None,
                        )

        profiles: list[FirewallaSsidProfile] = []
        for profile_uuid, raw_profile in raw_profiles.items():
            if not isinstance(profile_uuid, str) or not isinstance(raw_profile, dict):
                continue
            vlan, interface = network_map.get(profile_uuid, (None, None))
            profiles.append(
                FirewallaSsidProfile(
                    profile_uuid=profile_uuid,
                    ssid=(
                        raw_profile.get(_RAW_SSID_KEY)
                        if isinstance(raw_profile.get(_RAW_SSID_KEY), str)
                        else None
                    ),
                    band=(
                        raw_profile.get(_RAW_BAND_KEY)
                        if isinstance(raw_profile.get(_RAW_BAND_KEY), str)
                        else None
                    ),
                    encryption=(
                        raw_profile.get(_RAW_ENCRYPTION_KEY)
                        if isinstance(raw_profile.get(_RAW_ENCRYPTION_KEY), str)
                        else None
                    ),
                    wpa3=(
                        raw_profile.get(_RAW_WPA3_KEY)
                        if isinstance(raw_profile.get(_RAW_WPA3_KEY), bool)
                        else None
                    ),
                    paused=bool(raw_profile.get(_RAW_PAUSED_KEY, False)),
                    vlan=vlan,
                    interface=interface,
                )
            )
        return tuple(profiles)

    def get_access_points(self) -> tuple[FirewallaAccessPoint, ...]:
        """Return the current AP7 access points from the cached parse."""
        return self._access_points

    def get_access_points_live(self) -> tuple[FirewallaAccessPointLive, ...]:
        """Return the live AP7 views from the cached parse."""
        return tuple(self._access_points_live.values())

    def get_access_point_live(self, asset_id: str) -> FirewallaAccessPointLive | None:
        """Return the live AP7 view for one access point."""
        return self._access_points_live.get(asset_id)

    def get_switch_live(self, asset_id: str) -> FirewallaSwitchLive | None:
        """Return the retained live switch view for one configured switch."""
        return self._switches_live.get(asset_id)

    def get_topology_tree(self) -> tuple[dict[str, Any], ...]:
        """Return the current or retained switchTopology.info.tree roots."""
        return self._topology_tree

    def get_wired_attachment(self, mac: str) -> FirewallaWiredAttachment | None:
        """Return the wired switch attachment for one host MAC, if any."""
        normalized_mac = dr.format_mac(mac)
        if not normalized_mac:
            return None
        return self._wired_attachments_by_mac.get(normalized_mac)

    def get_wired_attachments(self) -> tuple[FirewallaWiredAttachment, ...]:
        """Return all parsed wired switch attachments."""
        return tuple(self._wired_attachments_by_mac.values())

    def get_switch_uplink(self, asset_id: str) -> FirewallaSwitchUplink | None:
        """Return the parsed uplink and upstream parent for one switch asset."""
        return self._switch_uplinks_by_asset_id.get(asset_id)

    def get_global_sys_config(self) -> FirewallaApcGlobalConfig | None:
        """Return controller-wide switch and Wi-Fi flags from globalSysConfig."""
        return self._global_sys_config

    def is_access_point(self, asset_id: str) -> bool:
        """Return whether a configured asset should receive AP-only entities."""
        ap = self.get_access_point(asset_id)
        if ap is None:
            return False
        return ap.is_access_point(
            has_live=self.get_access_point_live(asset_id) is not None
        )

    def is_switch(self, asset_id: str) -> bool:
        """Return whether a configured asset is a Firewalla switch."""
        ap = self.get_access_point(asset_id)
        return ap is not None and ap.is_switch()

    def get_sta_connections(self) -> tuple[FirewallaStaConnection, ...]:
        """Return per-host Wi-Fi connection views parsed from hosts[].staInfo."""
        return self._sta_connections

    def get_sta_connection(self, mac: str) -> FirewallaStaConnection | None:
        """Return the staInfo connection for one host MAC, if present."""
        normalized_mac = dr.format_mac(mac)
        if not normalized_mac:
            return None
        return self._sta_by_mac.get(normalized_mac)

    def get_matched_sta_connection(self, mac: str) -> FirewallaStaConnection | None:
        """Return the staInfo connection if it resolves to a configured AP."""
        sta = self.get_sta_connection(mac)
        if sta is None or sta.ap_asset_id is None:
            return None
        if self.is_switch(sta.ap_asset_id):
            return None
        return sta

    def get_matched_wifi_sta_connections(self) -> tuple[FirewallaStaConnection, ...]:
        """Return all deduplicated staInfo connections resolving to configured APs."""
        return tuple(
            sta
            for sta in self._sta_by_mac.values()
            if sta.ap_asset_id is not None and not self.is_switch(sta.ap_asset_id)
        )

    def get_ap_band_client_count(self, asset_id: str, band: str) -> int | None:
        """Return the staInfo client count for one AP and band."""
        if not self._has_sta_data or not self._sta_client_counts_by_ap:
            return None
        band_counts = self._sta_band_client_counts_by_ap.get(asset_id)
        if band_counts is None:
            return 0 if asset_id in self._access_points_live else None
        return band_counts.get(band, 0)

    def get_ssid_client_count(self, ssid_name: str) -> int | None:
        """Return the staInfo client count for one SSID name across all APs."""
        if not self._has_sta_data:
            return None
        return self._ssid_client_counts.get(ssid_name, 0)

    def get_ssid_band_tx_bytes(self, ssid_name: str, band: str) -> int | None:
        """Return summed txBytes for one SSID and band across all AP interfaces."""
        return self._ssid_band_tx_bytes.get((ssid_name, band))

    def get_ssid_band_rx_bytes(self, ssid_name: str, band: str) -> int | None:
        """Return summed rxBytes for one SSID and band across all AP interfaces."""
        return self._ssid_band_rx_bytes.get((ssid_name, band))

    def _resolve_ap_asset_id(self, candidate: str | None) -> str | None:
        """Resolve a candidate asset ID, UID, or MAC to a configured AP asset_id."""
        if candidate is None:
            return None
        stripped = candidate.strip()
        if not stripped:
            return None
        if stripped in self._ap_lookup:
            return self._ap_lookup[stripped]
        formatted = dr.format_mac(stripped)
        return self._ap_lookup.get(formatted)

    @staticmethod
    def _build_ap_lookup(
        access_points: tuple[FirewallaAccessPoint, ...],
    ) -> dict[str, str]:
        """Build a lookup table from asset IDs and normalized MACs to asset_id."""
        lookup: dict[str, str] = {}
        for ap in access_points:
            lookup[ap.asset_id] = ap.asset_id
            if formatted := dr.format_mac(ap.asset_id):
                lookup.setdefault(formatted, ap.asset_id)
        return lookup

    @staticmethod
    def _parse_tx_power_by_band(raw_tx_power: object) -> dict[str, int]:
        """Parse the sysConfig.txPower per-band integer mapping."""
        if not isinstance(raw_tx_power, dict):
            return {}
        result: dict[str, int] = {}
        for raw_band, raw_value in raw_tx_power.items():
            band = _as_str(raw_band)
            power = _as_int(raw_value)
            if band is not None and power is not None:
                result[band] = power
        return result

    def _parse_global_sys_config(self) -> FirewallaApcGlobalConfig | None:
        """Parse controller-wide switch and Wi-Fi settings from globalSysConfig."""
        apc = self._get_apc()
        raw_global = apc.get(_RAW_GLOBAL_SYS_CONFIG_KEY)
        if not isinstance(raw_global, dict):
            return None

        raw_stp = raw_global.get(_RAW_STP_KEY)
        stp = raw_stp if isinstance(raw_stp, dict) else {}
        raw_lldpd = raw_global.get(_RAW_LLDPD_KEY)
        lldpd = raw_lldpd if isinstance(raw_lldpd, dict) else {}
        raw_auto_opt = raw_global.get(_RAW_AUTO_OPTIMIZE_WIFI_KEY)
        auto_opt = raw_auto_opt if isinstance(raw_auto_opt, dict) else {}

        return FirewallaApcGlobalConfig(
            stp_enabled=_as_bool(stp.get(_RAW_ENABLE_KEY)),
            stp_protocol=_as_str(stp.get(_RAW_PROTOCOL_KEY)),
            storm_control=_as_bool(raw_global.get(_RAW_STORM_CONTROL_KEY)),
            flow_control=_as_bool(raw_global.get(_RAW_FLOW_CONTROL_KEY)),
            lldp_enabled=_as_bool(lldpd.get(_RAW_ENABLED_KEY)),
            wifi_auto_steer=_as_bool(raw_global.get(_RAW_AUTO_STEER_KEY)),
            wifi_auto_optimize=_as_bool(auto_opt.get(_RAW_ENABLED_KEY)),
            wifi_dfs_channels=_as_bool(raw_global.get(_RAW_USE_DFS_CHANNELS_KEY)),
        )

    @staticmethod
    def _parse_switch_port_settings(
        raw_asset: Mapping[str, object],
    ) -> tuple[tuple[FirewallaSwitchPortSetting, ...], bool]:
        """Parse switchSysConfig.portSettings sorted numerically by port.

        Digit keys canonicalize to decimal integers, so a zero-padded alias
        merges with its canonical key instead of publishing a second record.
        Returns the settings plus whether an overlong port key was skipped.
        """
        raw_switch_sys_config = raw_asset.get(_RAW_SWITCH_SYS_CONFIG_KEY)
        if not isinstance(raw_switch_sys_config, dict):
            return (), False
        raw_port_settings = raw_switch_sys_config.get(_RAW_PORT_SETTINGS_KEY)
        if not isinstance(raw_port_settings, dict):
            return (), False

        ports_by_num: dict[int, tuple[str, FirewallaSwitchPortSetting]] = {}
        skipped_overlong_key = False
        for raw_port_key in sorted(
            key for key in raw_port_settings if isinstance(key, str)
        ):
            raw_port_value = raw_port_settings[raw_port_key]
            if not isinstance(raw_port_value, dict):
                continue
            stripped_key = raw_port_key.strip()
            if not stripped_key.isascii() or not stripped_key.isdigit():
                if len(raw_port_key.encode("utf-8")) > DISPLAY_TEXT_BOUND_BYTES:
                    skipped_overlong_key = True
                continue
            if len(stripped_key) > 10:
                # Absurdly long digit strings are not port numbers, and int()
                # refuses thousands of digits outright: skip them as unknown.
                skipped_overlong_key = True
                continue
            port_num = int(stripped_key)
            raw_app = raw_port_value.get(_RAW_APP_KEY)
            lan_uid = (
                _as_str(raw_app.get(_RAW_LAN_UID_KEY))
                if isinstance(raw_app, dict)
                else None
            )
            setting = FirewallaSwitchPortSetting(
                port=port_num,
                pvid=normalized_integral_int(raw_port_value.get(_RAW_PVID_KEY)),
                untagged=_as_int_list(raw_port_value.get(_RAW_UNTAGGED_KEY)),
                tagged=_as_int_list(raw_port_value.get(_RAW_TAGGED_KEY)),
                lan_uid=lan_uid,
            )
            existing = ports_by_num.get(port_num)
            if existing is None or (
                raw_port_key == str(port_num) and existing[0] != str(port_num)
            ):
                ports_by_num[port_num] = (raw_port_key, setting)
        return (
            tuple(setting for _, (_, setting) in sorted(ports_by_num.items())),
            skipped_overlong_key,
        )

    def _parse_base_access_points(self) -> tuple[FirewallaAccessPoint, ...]:
        """Parse configured AP7 access points from networkConfig.apc.assets."""
        apc = self._get_apc()
        raw_assets = apc.get(_RAW_ASSETS_KEY)
        if not isinstance(raw_assets, dict):
            return ()

        access_points: list[FirewallaAccessPoint] = []
        for asset_id, raw_asset in raw_assets.items():
            if not isinstance(asset_id, str) or not isinstance(raw_asset, dict):
                continue
            raw_sys_config = raw_asset.get(_RAW_SYS_CONFIG_KEY)
            sys_config = raw_sys_config if isinstance(raw_sys_config, dict) else {}
            raw_channel = sys_config.get(_RAW_CHANNEL_KEY)
            channel = raw_channel if isinstance(raw_channel, dict) else {}
            raw_tx_power = sys_config.get(_RAW_TX_POWER_KEY)
            port_settings, ports_truncated = self._parse_switch_port_settings(raw_asset)
            access_points.append(
                FirewallaAccessPoint(
                    asset_id=asset_id,
                    name=(
                        sys_config.get(_RAW_NAME_KEY)
                        if isinstance(sys_config.get(_RAW_NAME_KEY), str)
                        else None
                    ),
                    model=(
                        raw_asset.get(_RAW_MODEL_KEY)
                        if isinstance(raw_asset.get(_RAW_MODEL_KEY), str)
                        else None
                    ),
                    channel_5g=(
                        channel.get("5g")
                        if isinstance(channel.get("5g"), str)
                        else None
                    ),
                    channel_2g=(
                        channel.get("2g")
                        if isinstance(channel.get("2g"), str)
                        else None
                    ),
                    channel_6g=_as_str(channel.get("6g")),
                    led=(
                        sys_config.get(_RAW_LED_KEY)
                        if isinstance(sys_config.get(_RAW_LED_KEY), str)
                        else None
                    ),
                    tx_power=(raw_tx_power if isinstance(raw_tx_power, str) else None),
                    tx_power_by_band=self._parse_tx_power_by_band(raw_tx_power),
                    country=(
                        sys_config.get(_RAW_COUNTRY_KEY)
                        if isinstance(sys_config.get(_RAW_COUNTRY_KEY), str)
                        else None
                    ),
                    mesh_mode=(
                        sys_config.get(_RAW_MESH_MODE_KEY)
                        if isinstance(sys_config.get(_RAW_MESH_MODE_KEY), str)
                        else None
                    ),
                    timezone=(
                        sys_config.get(_RAW_TIMEZONE_KEY)
                        if isinstance(sys_config.get(_RAW_TIMEZONE_KEY), str)
                        else None
                    ),
                    pause_wifi=(
                        sys_config.get(_RAW_PAUSE_WIFI_KEY)
                        if isinstance(sys_config.get(_RAW_PAUSE_WIFI_KEY), bool)
                        else None
                    ),
                    disable_acl=(
                        sys_config.get(_RAW_DISABLE_ACL_KEY)
                        if isinstance(sys_config.get(_RAW_DISABLE_ACL_KEY), bool)
                        else None
                    ),
                    client_count=None,
                    firmware_version=_as_str(raw_asset.get(_RAW_VER_KEY)),
                    ip_address=_as_str(raw_asset.get(_RAW_IP_KEY)),
                    port_settings=port_settings,
                    ports_truncated=ports_truncated,
                )
            )
        return tuple(access_points)

    def _parse_access_points_live(
        self,
        access_points: tuple[FirewallaAccessPoint, ...],
    ) -> dict[str, FirewallaAccessPointLive]:
        """Parse live AP7 radio, health, uplink, and per-SSID traffic data."""
        self._ssid_band_tx_bytes = {}
        self._ssid_band_rx_bytes = {}

        raw_live_assets = self._last_payload.get(_RAW_ASSETS_KEY)
        if not isinstance(raw_live_assets, dict) or not access_points:
            return {}

        # First match live asset entries to configured APs per D8, preferring
        # direct key matches over MAC matches.
        matched_entries: dict[str, tuple[str, dict[str, Any]]] = {}
        matched_by_key: set[str] = set()
        for raw_key, raw_live in raw_live_assets.items():
            if not isinstance(raw_key, str) or not isinstance(raw_live, dict):
                continue
            matched_asset_id = self._resolve_ap_asset_id(raw_key)
            key_matched = matched_asset_id is not None
            if matched_asset_id is None:
                raw_mac = _as_str(raw_live.get(_RAW_MAC_KEY))
                matched_asset_id = self._resolve_ap_asset_id(raw_mac)
            if matched_asset_id is None:
                continue
            if matched_asset_id in matched_entries and not (
                key_matched and matched_asset_id not in matched_by_key
            ):
                continue
            if key_matched:
                matched_by_key.add(matched_asset_id)
            matched_entries[matched_asset_id] = (raw_key, raw_live)

        live_by_ap: dict[str, FirewallaAccessPointLive] = {}

        for matched_asset_id, (raw_key, raw_live) in matched_entries.items():
            live_mac_str = _as_str(raw_live.get(_RAW_MAC_KEY))
            live_mac = dr.format_mac(live_mac_str) if live_mac_str else None
            if live_mac_str and not live_mac:
                live_mac = None

            first_by_band: dict[str, dict[str, Any]] = {}
            active_by_band: dict[str, dict[str, Any]] = {}
            raw_aps = raw_live.get(_RAW_APS_KEY)
            if isinstance(raw_aps, dict):
                for raw_intf in raw_aps.values():
                    if not isinstance(raw_intf, dict):
                        continue
                    band = _as_str(raw_intf.get(_RAW_BAND_KEY))
                    tx_bytes = _as_int(raw_intf.get(_RAW_TX_BYTES_KEY))
                    rx_bytes = _as_int(raw_intf.get(_RAW_RX_BYTES_KEY))
                    if band is not None:
                        first_by_band.setdefault(band, raw_intf)
                        has_traffic = (tx_bytes is not None and tx_bytes > 0) or (
                            rx_bytes is not None and rx_bytes > 0
                        )
                        if has_traffic and band not in active_by_band:
                            active_by_band[band] = raw_intf

                    ssid = _as_str(raw_intf.get(_RAW_SSID_KEY))
                    if ssid is not None and band is not None:
                        ssid_band = (ssid, band)
                        if tx_bytes is not None and tx_bytes >= 0:
                            self._ssid_band_tx_bytes[ssid_band] = (
                                self._ssid_band_tx_bytes.get(ssid_band, 0) + tx_bytes
                            )
                        if rx_bytes is not None and rx_bytes >= 0:
                            self._ssid_band_rx_bytes[ssid_band] = (
                                self._ssid_band_rx_bytes.get(ssid_band, 0) + rx_bytes
                            )

            channel_by_band: dict[str, int] = {}
            width_by_band: dict[str, int] = {}
            tx_power_by_band: dict[str, int] = {}
            for band, first_intf in first_by_band.items():
                chosen = active_by_band.get(band, first_intf)
                if (ch := _as_int(chosen.get(_RAW_CHANNEL_KEY))) is not None and ch > 0:
                    channel_by_band[band] = ch
                if (w := _as_int(chosen.get(_RAW_WIDTH_KEY))) is not None and w > 0:
                    width_by_band[band] = w
                if (pwr := _as_int(chosen.get(_RAW_TX_POWER_KEY))) is not None:
                    tx_power_by_band[band] = pwr

            present_bands: set[str] = set()
            temperature_by_band: dict[str, int] = {}
            raw_wifis = raw_live.get(_RAW_WIFIS_KEY)
            if isinstance(raw_wifis, dict):
                for raw_radio in raw_wifis.values():
                    if not isinstance(raw_radio, dict):
                        continue
                    band = _as_str(raw_radio.get(_RAW_BAND_KEY))
                    if band is None:
                        continue
                    present_bands.add(band)
                    if (temp := _as_int(raw_radio.get(_RAW_TEMP_KEY))) is not None:
                        temperature_by_band[band] = temp

            healthy_since = _as_float(raw_live.get(_RAW_HEALTHY_SINCE_KEY))
            if healthy_since is not None and healthy_since <= 0:
                healthy_since = None

            cpu = _as_float(raw_live.get(_RAW_CPU_KEY))
            cpu_percent = cpu if cpu is not None and cpu >= 0.0 else None

            free_mem = _as_float(raw_live.get(_RAW_FREE_MEM_KEY))
            free_memory_percent = (
                round(free_mem * 100, 1)
                if free_mem is not None and 0.0 <= free_mem <= 1.0
                else None
            )

            boot_time: datetime | None = None
            ts = _as_float(raw_live.get(_RAW_TS_KEY))
            sys_uptime = _as_float(raw_live.get(_RAW_SYS_UPTIME_KEY))
            if ts is not None and ts > 0 and sys_uptime is not None and sys_uptime >= 0:
                boot_epoch = ts - sys_uptime
                if boot_epoch > 0:
                    rounded_epoch = round(boot_epoch / 60) * 60
                    try:
                        boot_time = datetime.fromtimestamp(rounded_epoch, tz=UTC)
                    except (OverflowError, OSError, ValueError):
                        boot_time = None

            latency = _as_float(raw_live.get(_RAW_LATENCY_TO_CONTROLLER_KEY))
            latency_ms = latency if latency is not None and latency >= 0.0 else None

            ecm_conn = normalized_integral_int(raw_live.get(_RAW_ECM_CONN_COUNT_KEY))
            ecm_conn_count = (
                ecm_conn if ecm_conn is not None and ecm_conn >= 0 else None
            )
            load_1m, load_5m, load_15m = self._extract_load_avg(
                raw_live.get(_RAW_LOAD_AVG_KEY)
            )
            free_overlayfs = _as_float(raw_live.get(_RAW_FREE_OVERLAYFS_KEY))
            free_storage_percent = (
                round(free_overlayfs * 100, 1)
                if free_overlayfs is not None and 0.0 <= free_overlayfs <= 1.0
                else None
            )

            live_by_ap[matched_asset_id] = FirewallaAccessPointLive(
                asset_id=matched_asset_id,
                mac=live_mac,
                bands=_sort_bands(present_bands),
                channel_by_band=channel_by_band,
                width_by_band=width_by_band,
                tx_power_by_band=tx_power_by_band,
                temperature_by_band=temperature_by_band,
                healthy=_as_str(raw_live.get(_RAW_HEALTHY_KEY)),
                healthy_since=healthy_since,
                cpu_percent=cpu_percent,
                free_memory_percent=free_memory_percent,
                boot_time=boot_time,
                firmware_version=_as_str(raw_live.get(_RAW_VERSION_KEY)),
                backhaul_state=_as_str(raw_live.get(_RAW_BACKHAUL_STATE_KEY)),
                uplink_speed_mbps=self._extract_uplink_speed(raw_live),
                uplink_mac=self._extract_uplink_mac(raw_live),
                latency_ms=latency_ms,
                upstream_rssis=_as_number_tuple(raw_live.get(_RAW_UPSTREAM_RSSIS_KEY)),
                upstream_rx_rates=_as_number_tuple(
                    raw_live.get(_RAW_UPSTREAM_RX_RATES_KEY)
                ),
                upstream_tx_rates=_as_number_tuple(
                    raw_live.get(_RAW_UPSTREAM_TX_RATES_KEY)
                ),
                ports=self._extract_ports(raw_live),
                ecm_conn_count=ecm_conn_count,
                load_1m=load_1m,
                load_5m=load_5m,
                load_15m=load_15m,
                free_storage_percent=free_storage_percent,
                last_firmware_update=self._epoch_to_utc_datetime(
                    raw_live.get(_RAW_IMAGE_LAST_UPDATE_TS_KEY)
                ),
                last_config_applied=self._epoch_to_utc_datetime(
                    raw_live.get(_RAW_LAST_CONFIG_APPLY_TS_KEY)
                ),
            )
            if live_mac:
                self._ap_lookup.setdefault(live_mac, matched_asset_id)
            self._ap_lookup.setdefault(raw_key, matched_asset_id)
            if formatted_key := dr.format_mac(raw_key):
                self._ap_lookup.setdefault(formatted_key, matched_asset_id)

        return live_by_ap

    def _parse_switches_live_into_cache(self) -> None:
        """Parse switchInfo into the retained per-switch live cache.

        A poll whose ``switchInfo.info`` is missing or empty keeps the last
        good data for two successful refreshes, then drops it so switch
        entities go unavailable instead of showing stale values. This timer
        is independent of the topology retention above.

        Retained live MACs re-seed the asset lookup every refresh, so
        topology parsing keeps resolving switches keyed by non-MAC asset
        IDs through the whole grace window.
        """
        parsed = self._parse_switches_live()
        if parsed:
            self._switches_live = parsed
            self._missing_switch_polls = 0
            self._prune_switch_cpu_memory(set(parsed))
        elif self._switches_live:
            self._missing_switch_polls += 1
            if self._missing_switch_polls > _MAX_MISSING_TOPOLOGY_POLLS:
                self._switches_live = {}
                self._missing_switch_polls = 0
                self._prune_switch_cpu_memory(set())
        for asset_id, live in self._switches_live.items():
            if live.mac is not None and self.is_switch(asset_id):
                self._ap_lookup.setdefault(live.mac, asset_id)

    def _prune_switch_cpu_memory(self, present_asset_ids: set[str]) -> None:
        """Drop CPU state for switches with no live data.

        A switch whose live data was dropped starts fresh on return, like a
        brand-new switch: neither a held percentage nor a stale counter
        baseline survives.
        """
        for asset_id in list(self._last_switch_cpu_percent):
            if asset_id not in present_asset_ids:
                del self._last_switch_cpu_percent[asset_id]
        for asset_id in list(self._prev_switch_cpu_counters):
            if asset_id not in present_asset_ids:
                del self._prev_switch_cpu_counters[asset_id]

    def _parse_switches_live(self) -> dict[str, FirewallaSwitchLive]:
        """Parse live per-switch health and port data from switchInfo.info."""
        raw_switch_info = self._last_payload.get(_RAW_SWITCH_INFO_KEY)
        if not isinstance(raw_switch_info, dict):
            return {}
        raw_info = raw_switch_info.get(_RAW_INFO_KEY)
        if not isinstance(raw_info, dict):
            return {}

        live_by_switch: dict[str, FirewallaSwitchLive] = {}
        for raw_key, raw_record in raw_info.items():
            if not isinstance(raw_key, str) or not isinstance(raw_record, dict):
                continue
            asset_id = self._resolve_ap_asset_id(raw_key)
            if asset_id is None:
                asset_id = self._resolve_ap_asset_id(
                    _as_str(raw_record.get(_RAW_MAC_KEY))
                )
            if asset_id is None:
                continue
            if not self.is_switch(asset_id):
                continue
            if asset_id in live_by_switch:
                continue
            live_by_switch[asset_id] = self._build_switch_live(asset_id, raw_record)
        return live_by_switch

    def _build_switch_live(
        self, asset_id: str, raw_record: dict[str, Any]
    ) -> FirewallaSwitchLive:
        """Build one normalized live switch view; malformed fields become None."""
        raw_system_status = raw_record.get(_RAW_SYSTEM_STATUS_KEY)
        system_status = raw_system_status if isinstance(raw_system_status, dict) else {}
        ports, ports_truncated = self._extract_switch_ports(
            raw_record.get(_RAW_PORTS_KEY)
        )
        return FirewallaSwitchLive(
            asset_id=asset_id,
            mac=_format_valid_mac(raw_record.get(_RAW_MAC_KEY)),
            healthy=_as_str(raw_record.get(_RAW_HEALTHY_KEY)),
            cpu_percent=self._compute_switch_cpu_percent(
                asset_id,
                self._extract_switch_cpu_counters(system_status.get(_RAW_CPU_UTIL_KEY)),
            ),
            free_memory_percent=self._extract_switch_free_memory(
                system_status.get(_RAW_MEM_UTIL_KEY)
            ),
            uptime_seconds=self._extract_switch_uptime(
                raw_record.get(_RAW_SYS_UPTIME_KEY),
                system_status.get(_RAW_UPTIME_KEY),
            ),
            firmware_version=_as_str(system_status.get(_RAW_FIRMWARE_VERSION_KEY)),
            agent_version=_as_str(raw_record.get(_RAW_VERSION_KEY)),
            poe_budget_raw=_as_number(system_status.get(_RAW_BUDGET_UTIL_KEY)),
            ports=ports,
            ports_truncated=ports_truncated,
        )

    @staticmethod
    def _extract_switch_cpu_counters(value: object) -> tuple[float, ...] | None:
        """Return the ordered cpuUtil counters, or None when malformed.

        Counters must be nonnegative integral values; a fractional float the
        truncating coercer would silently floor is absent instead of wrong.
        """
        if not isinstance(value, dict):
            return None
        counters: list[float] = []
        for field_name in _SWITCH_CPU_FIELDS:
            counter = normalized_integral_int(value.get(field_name))
            if counter is None or counter < 0:
                return None
            counters.append(float(counter))
        return tuple(counters)

    def _compute_switch_cpu_percent(
        self, asset_id: str, current: tuple[float, ...] | None
    ) -> float | None:
        """Return switch CPU % from the cpuUtil counter delta.

        cpuUtil values are counters since boot: the percentage comes from the
        delta between two polls of the same switch. On the first poll, or when
        any counter went down (reboot), fall back to the since-boot ratio.
        When the counters are unchanged (the switch has not refreshed them),
        hold the last value instead of going unknown.
        """
        if current is None:
            return None
        total = sum(current)
        if total <= 0:
            return None
        since_boot = round(100 * (total - current[_SWITCH_CPU_IDLE_INDEX]) / total, 1)
        previous = self._prev_switch_cpu_counters.get(asset_id)
        self._prev_switch_cpu_counters[asset_id] = current
        if previous is None or len(previous) != len(current):
            self._last_switch_cpu_percent[asset_id] = since_boot
            return since_boot
        if any(cur < prev for cur, prev in zip(current, previous, strict=True)):
            self._last_switch_cpu_percent[asset_id] = since_boot
            return since_boot
        delta_total = total - sum(previous)
        if delta_total <= 0:
            # Defensive fallback: every path that sets the baseline also sets
            # the held value, so the default is unreachable in live flow.
            return self._last_switch_cpu_percent.get(asset_id, since_boot)
        delta_idle = current[_SWITCH_CPU_IDLE_INDEX] - previous[_SWITCH_CPU_IDLE_INDEX]
        percent = round(100 * (delta_total - delta_idle) / delta_total, 1)
        self._last_switch_cpu_percent[asset_id] = percent
        return percent

    @staticmethod
    def _extract_switch_free_memory(value: object) -> float | None:
        """Return free memory % from memUtil, or None when malformed."""
        if not isinstance(value, dict):
            return None
        total = _as_number(value.get(_RAW_TOTAL_KEY))
        free = _as_number(value.get(_RAW_FREE_KEY))
        if total is None or total <= 0 or free is None or free < 0:
            return None
        return round(100 * free / total, 1)

    @staticmethod
    def _extract_switch_uptime(
        sys_uptime: object, status_uptime: object
    ) -> int | float | None:
        """Return switch uptime seconds, preferring top-level sysUptime."""
        for candidate in (sys_uptime, status_uptime):
            uptime = _as_number(candidate)
            if uptime is not None and uptime >= 0:
                return uptime
        return None

    def _extract_switch_ports(
        self, raw_ports: object
    ) -> tuple[dict[str, FirewallaSwitchPortLive], bool]:
        """Extract normalized per-port live views and an overlong-key flag.

        Overlong port keys (>10 digits or >128 UTF-8 bytes) are skipped
        rather than shortened, and flag the record so the entity can mark
        ``details_truncated``.
        """
        if not isinstance(raw_ports, list):
            return {}, False
        ports: dict[str, FirewallaSwitchPortLive] = {}
        truncated = False
        for raw_port in raw_ports:
            if not isinstance(raw_port, dict):
                continue
            raw_number = raw_port.get(_RAW_PORT_KEY)
            if isinstance(raw_number, bool):
                continue
            if isinstance(raw_number, int):
                port: str | None = str(raw_number)
            else:
                port = _as_str(raw_number)
            if port is None:
                continue
            if port.isascii() and port.isdigit():
                if len(port) > 10:
                    truncated = True
                    continue
                # Canonicalize digit keys before dedup, matching the
                # configured parser: "01" and "1" are the same port, and the
                # first valid live record wins.
                port = str(int(port))
            elif len(port.encode("utf-8")) > DISPLAY_TEXT_BOUND_BYTES:
                truncated = True
                continue
            if port in ports:
                continue
            speed = normalized_integral_int(raw_port.get(_RAW_LINK_SPEED_KEY))
            ports[port] = FirewallaSwitchPortLive(
                port=port,
                link_up=_as_bool(raw_port.get(_RAW_LINK_UP_KEY)),
                link_speed_mbps=speed if speed is not None and speed > 0 else None,
            )
        return ports, truncated

    @staticmethod
    def _extract_uplink_speed(raw_live: Mapping[str, object]) -> int | None:
        """Extract the connected uplink port speed in Mbps."""
        raw_eths = raw_live.get(_RAW_ETHS_KEY)
        if not isinstance(raw_eths, dict):
            return None

        active_uplink = _as_str(raw_live.get(_RAW_ACTIVE_UPLINK_KEY))
        if active_uplink is not None:
            base_port = active_uplink.split(".", 1)[0]
            raw_port = raw_eths.get(base_port)
            if not isinstance(raw_port, dict):
                raw_port = raw_eths.get(active_uplink)
            if (
                not isinstance(raw_port, dict)
                or raw_port.get(_RAW_CONNECTED_KEY) is not True
            ):
                return None
            speed = _as_int(raw_port.get(_RAW_LINK_SPEED_KEY))
            return speed if speed is not None and speed > 0 else None

        for raw_port in raw_eths.values():
            if not isinstance(raw_port, dict):
                continue
            if raw_port.get(_RAW_CONNECTED_KEY) is not True:
                continue
            speed = _as_int(raw_port.get(_RAW_LINK_SPEED_KEY))
            if speed is not None and speed > 0:
                return speed
        return None

    @staticmethod
    def _extract_uplink_mac(raw_live: Mapping[str, object]) -> str | None:
        """Extract the formatted neighbor MAC matching activeUplink's LLDP port.

        Only the base interface of ``activeUplink`` (before any ``.vlan``
        suffix) is matched against the LLDP entries, and only a valid MAC
        chassis ID is returned.
        """
        active_uplink = _as_str(raw_live.get(_RAW_ACTIVE_UPLINK_KEY))
        if active_uplink is None:
            return None
        base_port = active_uplink.split(".", 1)[0].strip()
        if not base_port:
            return None

        raw_lldp = raw_live.get(_RAW_LLDP_KEY)
        if not isinstance(raw_lldp, dict):
            return None
        raw_entries = raw_lldp.get(_RAW_ENTRIES_KEY)
        if not isinstance(raw_entries, list):
            return None

        for entry in raw_entries:
            if not isinstance(entry, dict):
                continue
            if _as_str(entry.get(_RAW_PORT_KEY)) != base_port:
                continue
            if (
                formatted := _format_valid_mac(entry.get(_RAW_CHASSIS_ID_KEY))
            ) is not None:
                return formatted
        return None

    @staticmethod
    def _extract_ports(
        raw_live: Mapping[str, object],
    ) -> dict[str, FirewallaAccessPointPortLive]:
        """Extract normalized per-port Ethernet live telemetry from eths."""
        raw_eths = raw_live.get(_RAW_ETHS_KEY)
        if not isinstance(raw_eths, dict):
            return {}

        ports: dict[str, FirewallaAccessPointPortLive] = {}
        for port_name in sorted(
            name for name in raw_eths if isinstance(name, str) and name.strip()
        ):
            raw_port = raw_eths[port_name]
            if not isinstance(raw_port, dict):
                continue
            connected = _as_bool(raw_port.get(_RAW_CONNECTED_KEY))
            speed = normalized_integral_int(raw_port.get(_RAW_LINK_SPEED_KEY))
            tx = normalized_integral_int(raw_port.get(_RAW_TX_BYTES_KEY))
            rx = normalized_integral_int(raw_port.get(_RAW_RX_BYTES_KEY))
            ports[port_name] = FirewallaAccessPointPortLive(
                port=port_name,
                connected=connected,
                link_state=_as_str(raw_port.get(_RAW_LINK_STATE_KEY)),
                link_speed_mbps=speed if speed is not None and speed > 0 else None,
                tx_bytes=tx if tx is not None and tx >= 0 else None,
                rx_bytes=rx if rx is not None and rx >= 0 else None,
            )
        return ports

    @staticmethod
    def _extract_load_avg(
        value: object,
    ) -> tuple[float | None, float | None, float | None]:
        """Parse 1m/5m/15m load averages from the space-separated loadAvg string."""
        raw = _as_str(value)
        if raw is None:
            return None, None, None
        parts = raw.split()

        def _parse_part(index: int) -> float | None:
            if index >= len(parts):
                return None
            try:
                parsed = float(parts[index])
            except ValueError:
                return None
            return parsed if isfinite(parsed) and parsed >= 0.0 else None

        return _parse_part(0), _parse_part(1), _parse_part(2)

    @staticmethod
    def _epoch_to_utc_datetime(value: object) -> datetime | None:
        """Return an aware UTC datetime from epoch seconds or milliseconds."""
        seconds = normalized_epoch_seconds(value)
        if seconds is None:
            return None
        try:
            return datetime.fromtimestamp(seconds, tz=UTC)
        except (OverflowError, OSError, ValueError):
            return None

    def _parse_sta_connections(self) -> None:
        """Parse Wi-Fi connections and aggregate counts from hosts[].staInfo."""
        connections: list[FirewallaStaConnection] = []
        by_mac: dict[str, FirewallaStaConnection] = {}
        ap_counts: dict[str, int] = {}
        ap_band_counts: dict[str, dict[str, int]] = {}
        ssid_counts: dict[str, int] = {}
        has_sta_data = False

        raw_hosts = self._last_payload.get(_RAW_HOSTS_KEY)
        if isinstance(raw_hosts, list):
            for raw_host in raw_hosts:
                if not isinstance(raw_host, dict):
                    continue
                raw_mac = _as_str(raw_host.get(_RAW_MAC_KEY))
                if raw_mac is None:
                    continue
                raw_sta = raw_host.get(_RAW_STA_INFO_KEY)
                if not isinstance(raw_sta, dict) or not raw_sta:
                    continue

                has_sta_data = True
                mac = dr.format_mac(raw_mac)
                if not mac:
                    continue

                ap_asset_id = self._resolve_ap_asset_id(
                    _as_str(raw_sta.get(_RAW_ASSET_UID_KEY))
                )
                ap = self.get_access_point(ap_asset_id) if ap_asset_id else None
                ap_mac: str | None = None
                if ap_asset_id is not None:
                    ap_mac = _format_valid_mac(ap_asset_id)
                    if (
                        ap_mac is None
                        and (live := self.get_access_point_live(ap_asset_id))
                        is not None
                    ):
                        ap_mac = _format_valid_mac(live.mac)
                bssid = _format_valid_mac(raw_sta.get(_RAW_BSSID_KEY))
                ssid = _as_str(raw_sta.get(_RAW_SSID_KEY))
                band = _as_str(raw_sta.get(_RAW_BAND_KEY))
                channel = _as_int(raw_sta.get(_RAW_CHANNEL_KEY))
                if channel is not None and channel <= 0:
                    channel = None
                tx_rate = _as_int(raw_sta.get(_RAW_TX_RATE_KEY))
                if tx_rate is not None and tx_rate < 0:
                    tx_rate = None
                rx_rate = _as_int(raw_sta.get(_RAW_RX_RATE_KEY))
                if rx_rate is not None and rx_rate < 0:
                    rx_rate = None

                conn = FirewallaStaConnection(
                    mac=mac,
                    ap_asset_id=ap_asset_id,
                    ap_mac=ap_mac,
                    ap_name=ap.name if ap is not None else None,
                    bssid=bssid,
                    ssid=ssid,
                    band=band,
                    channel=channel,
                    rssi=_as_int(raw_sta.get(_RAW_RSSI_KEY)),
                    snr=_as_int(raw_sta.get(_RAW_SNR_KEY)),
                    tx_rate=tx_rate,
                    rx_rate=rx_rate,
                )
                connections.append(conn)
                by_mac[mac] = conn

                if ap_asset_id is not None:
                    ap_counts[ap_asset_id] = ap_counts.get(ap_asset_id, 0) + 1
                    if band is not None:
                        band_map = ap_band_counts.setdefault(ap_asset_id, {})
                        band_map[band] = band_map.get(band, 0) + 1
                if ssid is not None:
                    ssid_counts[ssid] = ssid_counts.get(ssid, 0) + 1

        self._sta_connections = tuple(connections)
        self._sta_by_mac = by_mac
        self._sta_client_counts_by_ap = ap_counts
        self._sta_band_client_counts_by_ap = ap_band_counts
        self._ssid_client_counts = ssid_counts
        self._has_sta_data = has_sta_data

    def get_access_point(self, asset_id: str) -> FirewallaAccessPoint | None:
        """Resolve one access point by its asset ID (MAC)."""
        for ap in self._access_points:
            if ap.asset_id == asset_id:
                return ap
        return None

    def _build_ap_client_counts(self) -> dict[str, int]:
        """Return a per-AP client count map from staInfo, else switchTopology."""
        if self._has_sta_data:
            if not self._sta_client_counts_by_ap:
                return {}
            counts = dict(self._sta_client_counts_by_ap)
            for asset_id in self._access_points_live:
                counts.setdefault(asset_id, 0)
            return counts

        if self._topology_tree:
            counts = {}

            def walk(node: object, ap_mac: str | None) -> None:
                if not isinstance(node, dict):
                    return
                node_type = node.get(_RAW_TYPE_KEY)
                if node_type == _RAW_AP_TYPE_KEY:
                    raw_mac = node.get(_RAW_MAC_KEY)
                    if isinstance(raw_mac, str):
                        ap_mac = self._resolve_ap_asset_id(raw_mac) or raw_mac
                elif node_type == _RAW_DEVICE_TYPE_KEY and ap_mac is not None:
                    counts[ap_mac] = counts.get(ap_mac, 0) + 1
                raw_children = node.get(_RAW_CHILDREN_KEY, [])
                if isinstance(raw_children, list):
                    for child in raw_children:
                        walk(child, ap_mac)

            for root in self._topology_tree:
                walk(root, None)
            return counts

        if not self._access_points_live:
            return {}
        return dict.fromkeys(self._access_points_live, 0)

    def build_ap_status(self, asset_id: str) -> FirewallaAccessPointStatus | None:
        """Return the normalized system-status view for one access point."""
        ap = self.get_access_point(asset_id)
        if ap is None:
            return None
        live = self.get_access_point_live(asset_id)
        return FirewallaAccessPointStatus(
            asset_id=ap.asset_id,
            name=ap.name,
            model=ap.model,
            channel_5g=ap.channel_5g,
            channel_2g=ap.channel_2g,
            channel_6g=ap.channel_6g,
            led=ap.led,
            tx_power=ap.tx_power,
            tx_power_by_band=dict(ap.tx_power_by_band),
            channel_width_by_band=(
                dict(live.width_by_band) if live is not None else {}
            ),
            country=ap.country,
            mesh_mode=ap.mesh_mode,
            timezone=ap.timezone,
            pause_wifi=ap.pause_wifi,
            disable_acl=ap.disable_acl,
            client_count=ap.client_count,
            firmware_version=(live.firmware_version if live is not None else None),
            backhaul_state=(live.backhaul_state if live is not None else None),
            upstream_rssi=(live.upstream_rssis if live is not None else None),
            upstream_rx_rate=(live.upstream_rx_rates if live is not None else None),
            upstream_tx_rate=(live.upstream_tx_rates if live is not None else None),
        )

    def get_wireless_connections(self) -> tuple[FirewallaWirelessConnection, ...]:
        """Return per-client connection info from switchTopology.

        Only meaningful when AP7 access points are present: without them the
        topology tree contains only the box and its wired clients, and a
        partial wired/wireless label would be misleading. Returns an empty
        tuple when ``networkConfig.apc.assets`` has no AP entries.

        The ``switchTopology`` section of the init response is a tree rooted at
        the box, with ``type=ap`` nodes (the APs) whose children are
        ``type=device`` nodes. Each device node carries ``connectionType``
        (``wired`` or ``wireless``), and wireless ones also carry ``ssid``,
        ``band``, ``rssi``, and ``parent_port`` (the radio it is attached to).
        The AP name is resolved from the parent ``ap`` node.
        """
        if not self.get_access_points() or not self._topology_tree:
            return ()

        connections: list[FirewallaWirelessConnection] = []

        def walk(node: object, ap_name: str | None) -> None:
            if not isinstance(node, dict):
                return
            node_type = node.get("type")
            if node_type == "ap":
                ap_name = (
                    node.get(_RAW_NAME_KEY)
                    if isinstance(node.get(_RAW_NAME_KEY), str)
                    else ap_name
                )
            elif node_type == "device":
                mac = node.get("mac")
                if isinstance(mac, str):
                    connections.append(
                        FirewallaWirelessConnection(
                            mac=mac,
                            connection_type=(
                                node.get("connectionType")
                                if isinstance(node.get("connectionType"), str)
                                else None
                            ),
                            ssid=(
                                node.get("ssid")
                                if isinstance(node.get("ssid"), str)
                                else None
                            ),
                            band=(
                                node.get("band")
                                if isinstance(node.get("band"), str)
                                else None
                            ),
                            rssi=(
                                node.get("rssi")
                                if isinstance(node.get("rssi"), int)
                                else None
                            ),
                            ap_name=ap_name,
                        )
                    )
            raw_children = node.get(_RAW_CHILDREN_KEY, [])
            if isinstance(raw_children, list):
                for child in raw_children:
                    walk(child, ap_name)

        for root in self._topology_tree:
            walk(root, None)
        return tuple(connections)

    def resolve_ssid_profile(
        self, profile_uuid_or_ssid: str
    ) -> FirewallaSsidProfile | None:
        """Resolve an SSID profile by UUID or by SSID name.

        Accepts either the profile UUID (stable identifier) or the human-facing
        SSID name (e.g. "Universe Guest"). Returns the matching profile or
        ``None`` if no profile matches.
        """
        for profile in self.get_ssid_profiles():
            if profile.profile_uuid == profile_uuid_or_ssid:
                return profile
            if profile.ssid == profile_uuid_or_ssid:
                return profile
        return None

    def _build_network_config_with_paused(
        self, profile_uuid: str, *, paused: bool
    ) -> dict[str, Any]:
        """Return a copy of the full networkConfig with the profile's paused set.

        The confirmed write contract sends the entire ``networkConfig`` object
        (not just ``apc``) wrapped in ``value.config``, with a fresh ``ts``.
        """
        network_config = self._get_network_config()
        raw_apc = network_config.get(_RAW_APC_KEY)
        if not isinstance(raw_apc, dict):
            raise ValueError("No AP controller config available in the runtime payload")
        raw_profiles = raw_apc.get(_RAW_PROFILE_KEY)
        if not isinstance(raw_profiles, dict):
            raise ValueError("No SSID profiles available in the runtime payload")

        updated_profiles = dict(raw_profiles)
        raw_profile = updated_profiles.get(profile_uuid)
        if not isinstance(raw_profile, dict):
            raise ValueError(f"SSID profile not found: {profile_uuid}")

        updated_profile = dict(raw_profile)
        if paused:
            updated_profile[_RAW_PAUSED_KEY] = True
        else:
            updated_profile.pop(_RAW_PAUSED_KEY, None)
        updated_profiles[profile_uuid] = updated_profile

        updated_apc = dict(raw_apc)
        updated_apc[_RAW_PROFILE_KEY] = updated_profiles

        updated_network_config = dict(network_config)
        updated_network_config[_RAW_APC_KEY] = updated_apc
        updated_network_config[_RAW_TS_KEY] = int(time.time() * 1000)
        return updated_network_config

    async def async_set_ssid_paused(
        self,
        profile_uuid: str,
        *,
        paused: bool,
    ) -> dict[str, object]:
        """Toggle the paused state of one SSID profile."""
        network_config_payload = self._build_network_config_with_paused(
            profile_uuid, paused=paused
        )
        result = await self.client.async_set_ssid_paused(
            network_config_payload=network_config_payload,
        )
        self._apply_optimistic_ssid_paused(profile_uuid, paused=paused)
        return result

    def _apply_optimistic_ssid_paused(self, profile_uuid: str, *, paused: bool) -> None:
        """Apply a successful SSID mutation to the in-memory payload state."""
        network_config = self._get_network_config()
        raw_apc = network_config.get(_RAW_APC_KEY)
        if not isinstance(raw_apc, dict):
            return
        raw_profiles = raw_apc.get(_RAW_PROFILE_KEY)
        if not isinstance(raw_profiles, dict):
            return
        raw_profile = raw_profiles.get(profile_uuid)
        if not isinstance(raw_profile, dict):
            return

        updated_profiles = dict(raw_profiles)
        updated_profile = dict(raw_profile)
        if paused:
            updated_profile[_RAW_PAUSED_KEY] = True
        else:
            updated_profile.pop(_RAW_PAUSED_KEY, None)
        updated_profiles[profile_uuid] = updated_profile

        updated_apc = dict(raw_apc)
        updated_apc[_RAW_PROFILE_KEY] = updated_profiles

        updated_network_config = dict(network_config)
        updated_network_config[_RAW_APC_KEY] = updated_apc
        self._last_payload = dict(self._last_payload)
        self._last_payload[_RAW_NETWORK_CONFIG_KEY] = updated_network_config
        self.coordinator.async_update_listeners()

    def get_wireless_status(self) -> JsonObjectType:
        """Return a structured view of the current wireless config.

        `manages_access_points` is what makes an empty result readable: a box with
        no Firewalla APs legitimately reports no SSIDs and no access points, and
        without this a caller cannot tell that from a read that returned nothing.
        `set_ssid_paused` has nothing to act on in that case.
        """
        access_points = self.get_access_points()
        return {
            "manages_access_points": bool(access_points),
            "ssid_profiles": [
                {
                    "profile_uuid": profile.profile_uuid,
                    "ssid": profile.ssid,
                    "band": profile.band,
                    "encryption": profile.encryption,
                    "wpa3": profile.wpa3,
                    "paused": profile.paused,
                    "vlan": profile.vlan,
                    "interface": profile.interface,
                }
                for profile in self.get_ssid_profiles()
            ],
            "access_points": [
                {
                    "asset_id": ap.asset_id,
                    "name": ap.name,
                    "model": ap.model,
                    "channel_5g": ap.channel_5g,
                    "channel_2g": ap.channel_2g,
                    "led": ap.led,
                    "tx_power": ap.tx_power,
                    "country": ap.country,
                    "mesh_mode": ap.mesh_mode,
                    "timezone": ap.timezone,
                    "pause_wifi": ap.pause_wifi,
                    "disable_acl": ap.disable_acl,
                    "client_count": ap.client_count,
                }
                for ap in access_points
            ],
        }
