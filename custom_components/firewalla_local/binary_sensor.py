"""Binary sensor platform for Firewalla Local system-monitoring surfaces."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    ATTR_ALARM_ACTIVE_COUNT,
    ATTR_ALARM_ARCHIVED_COUNT,
    ATTR_ALARM_BLOCKED_DESTINATIONS_TODAY,
    ATTR_ALARM_BLOCKED_INBOUND_TODAY,
    ATTR_ALARM_CATEGORY_COUNTS,
    ATTR_ALARM_CATEGORY_COUNTS_COMPLETE,
    ATTR_ALARM_FIRED_AT,
    ATTR_ALARM_FIRED_AT_TIMESTAMP,
    ATTR_ALARM_HOST_NAME,
    ATTR_ALARM_ID,
    ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT,
    ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT_TIMESTAMP,
    ATTR_ALARM_MESSAGE,
    ATTR_ALARM_PENDING_COUNT,
    ATTR_ALARM_TYPE,
    ATTR_ALARM_UPNP_MAPPINGS,
    ATTR_ALARM_WEAK_PASSWORDS,
    ATTR_AP_ACTIVE_CONNECTIONS,
    ATTR_AP_BACKHAUL_STATE,
    ATTR_AP_BOOTED_AT,
    ATTR_AP_BOOTED_AT_TIMESTAMP,
    ATTR_AP_CHANNEL_2G,
    ATTR_AP_CHANNEL_5G,
    ATTR_AP_CHANNEL_6G,
    ATTR_AP_CHANNEL_WIDTH_2G,
    ATTR_AP_CHANNEL_WIDTH_5G,
    ATTR_AP_CHANNEL_WIDTH_6G,
    ATTR_AP_CLIENT_COUNT,
    ATTR_AP_CLIENT_COUNT_2G,
    ATTR_AP_CLIENT_COUNT_5G,
    ATTR_AP_CLIENT_COUNT_6G,
    ATTR_AP_COUNTRY,
    ATTR_AP_CPU_USAGE_PERCENT,
    ATTR_AP_DISABLE_ACL,
    ATTR_AP_FIRMWARE_VERSION,
    ATTR_AP_FREE_MEMORY_PERCENT,
    ATTR_AP_FREE_STORAGE_PERCENT,
    ATTR_AP_HEALTHY,
    ATTR_AP_HEALTHY_SINCE_AT,
    ATTR_AP_HEALTHY_SINCE_AT_TIMESTAMP,
    ATTR_AP_LAST_CONFIG_APPLIED_AT,
    ATTR_AP_LAST_CONFIG_APPLIED_AT_TIMESTAMP,
    ATTR_AP_LAST_FIRMWARE_UPDATE_AT,
    ATTR_AP_LAST_FIRMWARE_UPDATE_AT_TIMESTAMP,
    ATTR_AP_LATENCY_MS,
    ATTR_AP_LED,
    ATTR_AP_LOAD_1M,
    ATTR_AP_LOAD_5M,
    ATTR_AP_LOAD_15M,
    ATTR_AP_MESH_MODE,
    ATTR_AP_MODEL,
    ATTR_AP_NAME,
    ATTR_AP_PAUSE_WIFI,
    ATTR_AP_PORTS,
    ATTR_AP_RADIO_TEMPERATURE_2G,
    ATTR_AP_RADIO_TEMPERATURE_5G,
    ATTR_AP_RADIO_TEMPERATURE_6G,
    ATTR_AP_TIMEZONE,
    ATTR_AP_TX_POWER,
    ATTR_AP_TX_POWER_2G,
    ATTR_AP_TX_POWER_5G,
    ATTR_AP_TX_POWER_6G,
    ATTR_AP_UPLINK_MAC,
    ATTR_AP_UPLINK_SPEED_MBPS,
    ATTR_AP_UPSTREAM_RSSI,
    ATTR_AP_UPSTREAM_RX_RATE,
    ATTR_AP_UPSTREAM_TX_RATE,
    ATTR_DETAILS_TRUNCATED,
    ATTR_NETWORK_BLOCK_ICMP,
    ATTR_NETWORK_DHCP,
    ATTR_NETWORK_DNS_SERVERS,
    ATTR_NETWORK_ENABLED,
    ATTR_NETWORK_GATEWAY,
    ATTR_NETWORK_HOST_COUNT,
    ATTR_NETWORK_IPV4_ADDRESSES,
    ATTR_NETWORK_IPV4_SUBNETS,
    ATTR_NETWORK_IPV6_ADDRESSES,
    ATTR_NETWORK_IPV6_SUBNETS,
    ATTR_NETWORK_KIND,
    ATTR_NETWORK_MDNS_RELAY,
    ATTR_NETWORK_PORTS,
    ATTR_NETWORK_SSDP_RELAY,
    ATTR_NETWORK_TOP_TALKERS,
    ATTR_NETWORK_USAGE,
    ATTR_NETWORK_VLAN_ID,
    ATTR_SSID_BAND,
    ATTR_SSID_CLIENT_COUNT,
    ATTR_SSID_ENCRYPTION,
    ATTR_SSID_INTERFACE,
    ATTR_SSID_NAME,
    ATTR_SSID_PAUSED,
    ATTR_SSID_RECEIVED_BYTES_2G,
    ATTR_SSID_RECEIVED_BYTES_5G,
    ATTR_SSID_RECEIVED_BYTES_6G,
    ATTR_SSID_TRANSMITTED_BYTES_2G,
    ATTR_SSID_TRANSMITTED_BYTES_5G,
    ATTR_SSID_TRANSMITTED_BYTES_6G,
    ATTR_SSID_VLAN_ID,
    ATTR_SSID_WPA3,
    ATTR_SWITCH_AGENT_VERSION,
    ATTR_SWITCH_CPU_USAGE_PERCENT,
    ATTR_SWITCH_FIRMWARE_VERSION,
    ATTR_SWITCH_FREE_MEMORY_PERCENT,
    ATTR_SWITCH_HEALTH,
    ATTR_SWITCH_IP_ADDRESS,
    ATTR_SWITCH_LIVE_FIRMWARE_VERSION,
    ATTR_SWITCH_MODEL,
    ATTR_SWITCH_NAME,
    ATTR_SWITCH_POE_BUDGET_UTIL,
    ATTR_SWITCH_PORTS,
    ATTR_SWITCH_UPLINK_PORT,
    ATTR_SWITCH_UPSTREAM_MAC,
    ATTR_SWITCH_UPSTREAM_NAME,
    ATTR_SWITCH_UPSTREAM_PORT,
    ATTR_SWITCH_UPSTREAM_TYPE,
    ATTR_SWITCH_UPTIME_SECONDS,
    ATTR_SYSTEM_AUTO_UPGRADE,
    ATTR_SYSTEM_BLUETOOTH_MAC,
    ATTR_SYSTEM_BOOT_COMPLETE,
    ATTR_SYSTEM_BOOTED_AT,
    ATTR_SYSTEM_BOOTED_AT_TIMESTAMP,
    ATTR_SYSTEM_BOX_IMAGE_CODENAME,
    ATTR_SYSTEM_BOX_IMAGE_VERSION,
    ATTR_SYSTEM_CLOUD_CONNECTED,
    ATTR_SYSTEM_CPU_USAGE_1M,
    ATTR_SYSTEM_CURRENT_WAN_USAGE,
    ATTR_SYSTEM_DDNS,
    ATTR_SYSTEM_DISK_USAGE_PERCENT_BY_MOUNT,
    ATTR_SYSTEM_DOH_KILL_SWITCH,
    ATTR_SYSTEM_DOH_SERVERS,
    ATTR_SYSTEM_FAN_SPEED_RPM,
    ATTR_SYSTEM_FIRMWARE_RELEASE_TYPE,
    ATTR_SYSTEM_FLOW_CONTROL,
    ATTR_SYSTEM_HOSTS_OFFLINE,
    ATTR_SYSTEM_HOSTS_ONLINE,
    ATTR_SYSTEM_HOSTS_TOTAL,
    ATTR_SYSTEM_LLDP_ENABLED,
    ATTR_SYSTEM_MEMORY_FREE_MB,
    ATTR_SYSTEM_MEMORY_USAGE_PERCENT,
    ATTR_SYSTEM_NEW_HOSTS_7D,
    ATTR_SYSTEM_NEW_HOSTS_24H,
    ATTR_SYSTEM_PORTS,
    ATTR_SYSTEM_RELEASE_TYPE,
    ATTR_SYSTEM_REMOTE_SUPPORT,
    ATTR_SYSTEM_RUNTIME_DATA_UPDATED_AT,
    ATTR_SYSTEM_RUNTIME_DATA_UPDATED_AT_TIMESTAMP,
    ATTR_SYSTEM_SAFE_SEARCH,
    ATTR_SYSTEM_SOFTWARE_VERSION,
    ATTR_SYSTEM_STORM_CONTROL,
    ATTR_SYSTEM_STP_ENABLED,
    ATTR_SYSTEM_STP_PROTOCOL,
    ATTR_SYSTEM_TIMEZONE,
    ATTR_SYSTEM_UPTIME,
    ATTR_SYSTEM_UPTIME_SECONDS,
    ATTR_SYSTEM_VPN_HOSTS_OFFLINE,
    ATTR_SYSTEM_VPN_HOSTS_ONLINE,
    ATTR_SYSTEM_VPN_HOSTS_TOTAL,
    ATTR_SYSTEM_WAN_IP,
    ATTR_SYSTEM_WAN_IPS,
    ATTR_SYSTEM_WAN_ROUTING,
    ATTR_SYSTEM_WIFI_AUTO_OPTIMIZE,
    ATTR_SYSTEM_WIFI_AUTO_STEER,
    ATTR_SYSTEM_WIFI_DFS_CHANNELS,
    ATTR_WAN_FAILOVER_ACTIVE_WAN,
    ATTR_WAN_FAILOVER_MODE,
    ATTR_WAN_FAILOVER_PRIMARY,
    ATTR_WAN_HEALTH,
    ATTR_WAN_IN_USE,
    ATTR_WAN_READY,
    ATTR_WAN_ROLE,
    ATTR_WATCHED_DEVICE_CONNECTION_TYPE,
    ATTR_WATCHED_DEVICE_DNS_DOMAIN,
    ATTR_WATCHED_DEVICE_DNS_FQDN,
    ATTR_WATCHED_DEVICE_DNS_HOSTNAME,
    ATTR_WATCHED_DEVICE_DOWNLOAD_USAGE,
    ATTR_WATCHED_DEVICE_HOST_DEVICE_TYPE,
    ATTR_WATCHED_DEVICE_HOST_GROUP,
    ATTR_WATCHED_DEVICE_HOST_NAME,
    ATTR_WATCHED_DEVICE_IP_ADDRESS,
    ATTR_WATCHED_DEVICE_LAST_ACTIVE,
    ATTR_WATCHED_DEVICE_LAST_ACTIVE_TIMESTAMP,
    ATTR_WATCHED_DEVICE_MONITORING,
    ATTR_WATCHED_DEVICE_NETWORK_NAME,
    ATTR_WATCHED_DEVICE_TOPOLOGY_CONNECTION_TYPE,
    ATTR_WATCHED_DEVICE_UPLOAD_USAGE,
    ATTR_WATCHED_DEVICE_WIFI_AP,
    ATTR_WATCHED_DEVICE_WIFI_BAND,
    ATTR_WATCHED_DEVICE_WIFI_CHANNEL,
    ATTR_WATCHED_DEVICE_WIFI_RSSI,
    ATTR_WATCHED_DEVICE_WIFI_RX_RATE,
    ATTR_WATCHED_DEVICE_WIFI_SNR,
    ATTR_WATCHED_DEVICE_WIFI_SSID,
    ATTR_WATCHED_DEVICE_WIFI_TX_RATE,
    ENTITY_SUFFIX_BINARY_SENSOR,
    MANUFACTURER,
    NEW_HOSTS_7D_WINDOW_SECONDS,
    NEW_HOSTS_24H_WINDOW_SECONDS,
    TRANS_KEY_ENTITY_BINARY_SENSOR_ALARM_ACTIVE,
    TRANS_KEY_ENTITY_BINARY_SENSOR_AP_HEALTH,
    TRANS_KEY_ENTITY_BINARY_SENSOR_AP_STATUS,
    TRANS_KEY_ENTITY_BINARY_SENSOR_NETWORK,
    TRANS_KEY_ENTITY_BINARY_SENSOR_SSID,
    TRANS_KEY_ENTITY_BINARY_SENSOR_SWITCH_HEALTH,
    TRANS_KEY_ENTITY_BINARY_SENSOR_SWITCH_STATUS,
    TRANS_KEY_ENTITY_BINARY_SENSOR_SYSTEM_STATUS,
    TRANS_KEY_ENTITY_BINARY_SENSOR_WAN_FAILOVER,
    TRANS_KEY_ENTITY_BINARY_SENSOR_WATCHED_DEVICE,
    TRANS_KEY_PURPOSE_ALARM_ACTIVITY,
    TRANS_KEY_PURPOSE_AP_HEALTH,
    TRANS_KEY_PURPOSE_AP_STATUS,
    TRANS_KEY_PURPOSE_NETWORK,
    TRANS_KEY_PURPOSE_SSID,
    TRANS_KEY_PURPOSE_SWITCH_HEALTH,
    TRANS_KEY_PURPOSE_SWITCH_STATUS,
    TRANS_KEY_PURPOSE_SYSTEM_BOOT_STATUS,
    TRANS_KEY_PURPOSE_WAN_FAILOVER,
    TRANS_KEY_PURPOSE_WATCHED_DEVICE_CONNECTIVITY,
    TRANS_PLACEHOLDER_NETWORK_KIND,
    TRANS_PLACEHOLDER_NETWORK_NAME,
    TRANS_PLACEHOLDER_SSID_KIND,
    TRANS_PLACEHOLDER_SSID_NAME,
    WAN_MODE_PRIMARY_STANDBY,
)
from .coordinator import (
    FirewallaConfigEntry,
    get_enabled_network_entities,
    get_enabled_ssid_entities,
)
from .entity import FirewallaEntity
from .helpers.attribute_budget import (
    DISPLAY_TEXT_BOUND_BYTES,
    BudgetStep,
    FitCheck,
    apply_budget,
    bound_text,
    cap_list,
    cap_vlan_lists,
    drop_gold_port_extensions,
    drop_trailing_records,
    suppress_keys,
)
from .helpers.usage_report import serialize_usage_summary
from .helpers.wan_publish import serialize_wan_health, serialize_wan_routing
from .managers.wireless_manager import (
    FirewallaAccessPoint,
    FirewallaAccessPointLive,
    FirewallaSsidProfile,
    FirewallaStaConnection,
    FirewallaSwitchLive,
    FirewallaSwitchPortLive,
    FirewallaSwitchPortSetting,
    FirewallaSwitchUplink,
    FirewallaWirelessConnection,
)
from .models import (
    FirewallaAccessPointStatus,
    FirewallaHostRuntime,
    FirewallaNetwork,
    FirewallaNetworkKind,
    FirewallaWanRouting,
    FirewallaWanUsageSummary,
)
from .utils.network import (
    active_wan_interface_name,
    wan_health_by_interface,
    wan_role,
)
from .utils.values import iso_instant

PARALLEL_UPDATES = 0

_SYSTEM_STATUS_OBJECT_ID = "system_status"
_WAN_FAILOVER_OBJECT_ID = "wan_failover"
_SSID_KIND_DISPLAY_NAME = "SSID"


def _total_wan_bytes(
    download_bytes: int | None, upload_bytes: int | None
) -> int | None:
    """Return combined WAN usage, or ``None`` when both directions are absent."""
    if download_bytes is None and upload_bytes is None:
        return None
    return (download_bytes or 0) + (upload_bytes or 0)


def _used_wan_percent(
    download_bytes: object, upload_bytes: object, total_bytes: int | None
) -> float | None:
    """Return plan usage percent, allowing overage above 100%.

    ``None`` when the plan total is not positive or both usage directions
    are absent; a missing direction counts as zero otherwise.
    """
    if total_bytes is None or total_bytes <= 0:
        return None
    if not isinstance(download_bytes, int) and download_bytes is not None:
        return None
    if not isinstance(upload_bytes, int) and upload_bytes is not None:
        return None
    if download_bytes is None and upload_bytes is None:
        return None
    used = (download_bytes or 0) + (upload_bytes or 0)
    return round(used / total_bytes * 100, 1)


def _drop_wan_plan_additions(
    plan_only_keys: frozenset[str] = frozenset(),
) -> BudgetStep:
    """Return a step shedding WAN plan additions without phantom rows.

    ``total_bytes`` and ``data_plan`` shed as a group across usage rows while
    the original ``{download_bytes, upload_bytes}`` rows survive untouched;
    plan-only rows (which have no pre-existing contract) are removed instead
    of being stripped down to null-usage phantoms.
    """

    def _step(attributes: dict[str, Any], _fits: FitCheck) -> dict[str, Any]:
        usage = attributes.get(ATTR_SYSTEM_CURRENT_WAN_USAGE)
        if not isinstance(usage, dict):
            return attributes
        changed = False
        stripped: dict[str, Any] = {}
        for wan_name, record in usage.items():
            if wan_name in plan_only_keys:
                changed = True
                continue
            if isinstance(record, dict) and (
                "total_bytes" in record or "data_plan" in record
            ):
                stripped[wan_name] = {
                    key: value
                    for key, value in record.items()
                    if key in ("download_bytes", "upload_bytes")
                }
                changed = True
            else:
                stripped[wan_name] = record
        if not changed:
            return attributes
        return {**attributes, ATTR_SYSTEM_CURRENT_WAN_USAGE: stripped}

    return _step


def _shrink_detail_list(outer_key: str, inner_key: str | None = None) -> BudgetStep:
    """Return a step keeping the largest fitting prefix of one detail list.

    The detail lives at ``attributes[outer_key]`` (a top-level list such as
    the DoH servers) or at ``attributes[outer_key][inner_key]`` (either a
    list such as mappings, host labels and regions, or a keyed map such as
    categories). The surviving entries keep their published order; only a
    trailing prefix is ever shed, converging with a binary search instead of
    re-serializing per dropped entry.
    """

    def _prefix(count: int, values: Any) -> Any:
        """Return the first ``count`` detail entries in published order."""
        if isinstance(values, dict):
            return {key: values[key] for key in list(values)[:count]}
        return values[:count]

    def _step(attributes: dict[str, Any], fits: FitCheck) -> dict[str, Any]:
        if inner_key is None:
            values: Any = attributes.get(outer_key)
            if not isinstance(values, list) or not values:
                return attributes

            def _replace_top(trimmed: list[Any]) -> dict[str, Any]:
                return {**attributes, outer_key: trimmed}

            replace = _replace_top
        else:
            section = attributes.get(outer_key)
            if not isinstance(section, dict):
                return attributes
            values = section.get(inner_key)
            if not isinstance(values, (dict, list)) or not values:
                return attributes

            def _replace_section(trimmed: Any) -> dict[str, Any]:
                return {
                    **attributes,
                    outer_key: {**section, inner_key: trimmed},
                }

            replace = _replace_section
        if fits(attributes):
            return attributes
        total = len(values)
        lo, hi = 0, total
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if fits(replace(_prefix(mid, values))):
                lo = mid
            else:
                hi = mid - 1
        if lo == total:
            return attributes
        return replace(_prefix(lo, values))

    return _step


class _TruncationTracker:
    """Track out-of-band truncation from display-text bounds and skips.

    Bounded display text and skipped overlong identifiers never reach the
    budget steps, so the tracker carries the ``details_truncated`` signal to
    ``apply_budget`` via ``force_truncated``.
    """

    def __init__(self) -> None:
        """Initialize an unmarked tracker."""
        self.truncated = False

    def bind(self, value: str | None) -> str | None:
        """Bound new display text, marking when it was cut."""
        if not isinstance(value, str):
            return value
        bounded, was_truncated = bound_text(value)
        if was_truncated:
            self.truncated = True
        return bounded

    def skip(self) -> None:
        """Mark one skipped overlong record."""
        self.truncated = True


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: FirewallaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Firewalla Local binary sensors from a config entry."""
    del _hass
    network_entities = []
    if get_enabled_network_entities(entry.options):
        network_entities = [
            FirewallaNetworkBinarySensor(entry, network.uuid)
            for network in entry.runtime_data.integration_manager.get_networks()
        ]

    ssid_entities = []
    if get_enabled_ssid_entities(entry.options):
        ssid_entities = [
            FirewallaSsidBinarySensor(entry, profile.profile_uuid)
            for profile in entry.runtime_data.wireless_manager.get_ssid_profiles()
        ]

    ap_entities: list[BinarySensorEntity] = []
    added_status_anchors: set[str] = set()
    added_switch_health: set[str] = set()
    wireless_manager = entry.runtime_data.wireless_manager
    for ap in wireless_manager.get_access_points():
        # Every asset registers exactly one ap_<asset>_system_status anchor:
        # the AP status entity morphs to the switch presentation when its
        # asset resolves to a switch, so a duplicate anchor is never added.
        added_status_anchors.add(ap.asset_id)
        if wireless_manager.is_switch(ap.asset_id):
            ap_entities.append(FirewallaSwitchStatusBinarySensor(entry, ap.asset_id))
            if wireless_manager.get_switch_live(ap.asset_id) is not None:
                ap_entities.append(
                    FirewallaSwitchHealthBinarySensor(entry, ap.asset_id)
                )
                added_switch_health.add(ap.asset_id)
            continue
        ap_entities.append(FirewallaAccessPointStatusBinarySensor(entry, ap.asset_id))
        if wireless_manager.is_access_point(ap.asset_id):
            ap_entities.append(
                FirewallaAccessPointHealthBinarySensor(entry, ap.asset_id)
            )

    def _collect_new_switch_entities() -> list[BinarySensorEntity]:
        """Collect late switch anchors and health entities, once per asset.

        Switch Health is never created before the first live match for its
        switch; the anchor is added as soon as its switch is configured.
        Anchors registered for another presentation are never duplicated.
        """
        new_entities: list[BinarySensorEntity] = []
        for ap in wireless_manager.get_access_points():
            if not wireless_manager.is_switch(ap.asset_id):
                continue
            if ap.asset_id not in added_status_anchors:
                added_status_anchors.add(ap.asset_id)
                new_entities.append(
                    FirewallaSwitchStatusBinarySensor(entry, ap.asset_id)
                )
            if wireless_manager.get_switch_live(ap.asset_id) is None:
                continue
            if ap.asset_id not in added_switch_health:
                added_switch_health.add(ap.asset_id)
                new_entities.append(
                    FirewallaSwitchHealthBinarySensor(entry, ap.asset_id)
                )
        return new_entities

    async_add_entities(
        [
            FirewallaSystemStatusBinarySensor(entry),
            FirewallaWanFailoverBinarySensor(entry),
            FirewallaAlarmActiveBinarySensor(entry),
            *network_entities,
            *ssid_entities,
            *ap_entities,
            *[
                FirewallaWatchedDeviceBinarySensor(entry, mac)
                for mac in (
                    entry.runtime_data.host_manager.configured_watched_device_macs
                )
            ],
        ]
    )

    @callback
    def _async_add_late_switch_entities() -> None:
        """Add switch anchors and health entities discovered after setup."""
        if new_entities := _collect_new_switch_entities():
            async_add_entities(new_entities)

    entry.async_on_unload(
        entry.runtime_data.coordinator.async_add_listener(
            _async_add_late_switch_entities
        )
    )


class FirewallaSystemStatusBinarySensor(FirewallaEntity, BinarySensorEntity):
    """Expose the Firewalla boot-status binary sensor surface."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_translation_key = TRANS_KEY_ENTITY_BINARY_SENSOR_SYSTEM_STATUS

    def __init__(self, entry: FirewallaConfigEntry) -> None:
        """Initialize the system-status binary sensor."""
        super().__init__(entry, entry.runtime_data.coordinator)
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id=_SYSTEM_STATUS_OBJECT_ID,
            suffix=ENTITY_SUFFIX_BINARY_SENSOR,
        )

    @property
    def is_on(self) -> bool | None:
        """Return whether system status data is currently available."""
        return self.system_status is not None

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return stable system-status metadata attributes."""
        system_status = self.system_status
        booted_at = system_status.booted_at if system_status is not None else None
        tracker = _TruncationTracker()
        plan_only_keys: set[str] = set()
        attributes: dict[str, object] = {
            **self.build_state_attributes(TRANS_KEY_PURPOSE_SYSTEM_BOOT_STATUS),
            **self.build_activity_basis_attributes(),
            ATTR_SYSTEM_UPTIME: (
                self._format_uptime(system_status.uptime_seconds)
                if system_status is not None
                else None
            ),
            ATTR_SYSTEM_UPTIME_SECONDS: (
                system_status.uptime_seconds if system_status is not None else None
            ),
            ATTR_SYSTEM_BOOTED_AT: iso_instant(booted_at),
            ATTR_SYSTEM_BOOTED_AT_TIMESTAMP: (
                booted_at.timestamp() if booted_at is not None else None
            ),
            ATTR_SYSTEM_FAN_SPEED_RPM: (
                system_status.fan_speed_rpm if system_status is not None else None
            ),
            ATTR_SYSTEM_BOOT_COMPLETE: (
                system_status.booting_complete if system_status is not None else None
            ),
            ATTR_SYSTEM_BOX_IMAGE_VERSION: (
                system_status.box_image_version if system_status is not None else None
            ),
            ATTR_SYSTEM_SOFTWARE_VERSION: self.system_info.software_version,
            ATTR_SYSTEM_BOX_IMAGE_CODENAME: (
                system_status.box_image_codename if system_status is not None else None
            ),
            ATTR_SYSTEM_CLOUD_CONNECTED: (
                system_status.cloud_connected if system_status is not None else None
            ),
            ATTR_SYSTEM_FIRMWARE_RELEASE_TYPE: (
                system_status.firmware_release_type
                if system_status is not None
                else None
            ),
            ATTR_SYSTEM_DDNS: system_status.ddns if system_status is not None else None,
            ATTR_SYSTEM_WAN_IP: (
                system_status.wan_ip if system_status is not None else None
            ),
            ATTR_SYSTEM_WAN_IPS: (
                system_status.wan_ips if system_status is not None else None
            ),
            ATTR_SYSTEM_WAN_ROUTING: self._build_wan_routing_attribute(),
            ATTR_SYSTEM_CURRENT_WAN_USAGE: self._build_current_wan_usage_attribute(
                tracker, plan_only_keys
            ),
            ATTR_SYSTEM_HOSTS_TOTAL: self.host_manager.count_total_devices(),
            ATTR_SYSTEM_HOSTS_ONLINE: self.host_manager.count_online_devices(),
            ATTR_SYSTEM_HOSTS_OFFLINE: self.host_manager.count_offline_devices(),
            ATTR_SYSTEM_VPN_HOSTS_TOTAL: self.host_manager.count_vpn_total_devices(),
            ATTR_SYSTEM_VPN_HOSTS_ONLINE: (
                self.host_manager.count_vpn_online_devices()
            ),
            ATTR_SYSTEM_VPN_HOSTS_OFFLINE: (
                self.host_manager.count_vpn_offline_devices()
            ),
            ATTR_SYSTEM_CPU_USAGE_1M: (
                system_status.cpu_usage_1m if system_status is not None else None
            ),
            ATTR_SYSTEM_MEMORY_USAGE_PERCENT: (
                system_status.memory_usage_percent
                if system_status is not None
                else None
            ),
            ATTR_SYSTEM_MEMORY_FREE_MB: (
                system_status.memory_free_mb if system_status is not None else None
            ),
            ATTR_SYSTEM_RUNTIME_DATA_UPDATED_AT: (
                self.coordinator.last_runtime_data_updated_at.isoformat()
                if self.coordinator.last_runtime_data_updated_at is not None
                else None
            ),
            ATTR_SYSTEM_RUNTIME_DATA_UPDATED_AT_TIMESTAMP: (
                self.coordinator.last_runtime_data_updated_at.timestamp()
                if self.coordinator.last_runtime_data_updated_at is not None
                else None
            ),
            ATTR_SYSTEM_DISK_USAGE_PERCENT_BY_MOUNT: (
                system_status.disk_usage_percent_by_mount
                if system_status is not None
                else None
            ),
            ATTR_SYSTEM_PORTS: self._build_ports_attribute(tracker),
            ATTR_SYSTEM_BLUETOOTH_MAC: self._build_bluetooth_mac_attribute(),
            ATTR_SYSTEM_TIMEZONE: (
                system_status.timezone_name if system_status is not None else None
            ),
            **self._build_controller_attributes(tracker),
            **self._build_system_settings_attributes(tracker),
            ATTR_SYSTEM_NEW_HOSTS_24H: self._build_new_hosts_attribute(
                tracker, NEW_HOSTS_24H_WINDOW_SECONDS
            ),
            ATTR_SYSTEM_NEW_HOSTS_7D: self._build_new_hosts_attribute(
                tracker, NEW_HOSTS_7D_WINDOW_SECONDS
            ),
        }
        # Shed in D9 order: new-host labels, then the DoH server list, then
        # Task 2/3 Gold extensions as a group, then WAN plan additions
        # (pre-existing usage rows survive; plan-only rows drop cleanly),
        # then the new Task 2/3, 6 and 7 additions as one atomic group
        # (timestamp pairs never split). Original Gold rows and pre-existing
        # WAN usage rows are never shed: a pre-existing payload that alone
        # exceeds the budget keeps its contract and only loses additions,
        # with the marker set.
        return apply_budget(
            attributes,
            (
                _shrink_detail_list(ATTR_SYSTEM_NEW_HOSTS_7D, "hosts"),
                _shrink_detail_list(ATTR_SYSTEM_NEW_HOSTS_24H, "hosts"),
                _shrink_detail_list(ATTR_SYSTEM_DOH_SERVERS),
                drop_gold_port_extensions(ATTR_SYSTEM_PORTS),
                _drop_wan_plan_additions(frozenset(plan_only_keys)),
                suppress_keys(
                    ATTR_SYSTEM_STP_ENABLED,
                    ATTR_SYSTEM_STP_PROTOCOL,
                    ATTR_SYSTEM_STORM_CONTROL,
                    ATTR_SYSTEM_FLOW_CONTROL,
                    ATTR_SYSTEM_LLDP_ENABLED,
                    ATTR_SYSTEM_WIFI_AUTO_STEER,
                    ATTR_SYSTEM_WIFI_AUTO_OPTIMIZE,
                    ATTR_SYSTEM_WIFI_DFS_CHANNELS,
                    ATTR_SYSTEM_FAN_SPEED_RPM,
                    ATTR_SYSTEM_BOOTED_AT,
                    ATTR_SYSTEM_BOOTED_AT_TIMESTAMP,
                    ATTR_SYSTEM_DOH_SERVERS,
                    ATTR_SYSTEM_DOH_KILL_SWITCH,
                    ATTR_SYSTEM_SAFE_SEARCH,
                    ATTR_SYSTEM_REMOTE_SUPPORT,
                    ATTR_SYSTEM_RELEASE_TYPE,
                    ATTR_SYSTEM_AUTO_UPGRADE,
                    ATTR_SYSTEM_NEW_HOSTS_24H,
                    ATTR_SYSTEM_NEW_HOSTS_7D,
                ),
            ),
            marker_key=ATTR_DETAILS_TRUNCATED,
            force_truncated=tracker.truncated,
        )

    def _build_ports_attribute(
        self, tracker: _TruncationTracker
    ) -> dict[str, dict[str, str | int | None]]:
        """Return the physical port state map with link and error counters."""
        return {
            port_name: {
                "link": "up" if port.connected else "down",
                "speed_mbps": port.speed_mbps,
                "mac": port.mac,
                "duplex": tracker.bind(port.duplex),
                "link_drops": port.link_drops,
                "errors": port.errors,
            }
            for port_name, port in self.integration_manager.get_system_ports().items()
        }

    def _build_bluetooth_mac_attribute(self) -> str | None:
        """Return the box Bluetooth MAC from the init payload."""
        raw_bt_mac = (self.coordinator.last_init_payload or {}).get("btMac")
        if not isinstance(raw_bt_mac, str) or not raw_bt_mac.strip():
            return None
        return raw_bt_mac.strip()

    def _build_controller_attributes(
        self, tracker: _TruncationTracker
    ) -> dict[str, bool | str | None]:
        """Return controller-wide switch and Wi-Fi flags from globalSysConfig."""
        controller = self.wireless_manager.get_global_sys_config()
        return {
            ATTR_SYSTEM_STP_ENABLED: (
                controller.stp_enabled if controller is not None else None
            ),
            ATTR_SYSTEM_STP_PROTOCOL: tracker.bind(
                controller.stp_protocol if controller is not None else None
            ),
            ATTR_SYSTEM_STORM_CONTROL: (
                controller.storm_control if controller is not None else None
            ),
            ATTR_SYSTEM_FLOW_CONTROL: (
                controller.flow_control if controller is not None else None
            ),
            ATTR_SYSTEM_LLDP_ENABLED: (
                controller.lldp_enabled if controller is not None else None
            ),
            ATTR_SYSTEM_WIFI_AUTO_STEER: (
                controller.wifi_auto_steer if controller is not None else None
            ),
            ATTR_SYSTEM_WIFI_AUTO_OPTIMIZE: (
                controller.wifi_auto_optimize if controller is not None else None
            ),
            ATTR_SYSTEM_WIFI_DFS_CHANNELS: (
                controller.wifi_dfs_channels if controller is not None else None
            ),
        }

    def _build_wan_routing_attribute(self) -> dict[str, object] | None:
        """Return how the box distributes traffic across its WANs.

        One attribute rather than a field per setting, because most of the fields
        are mode-specific: a flat set would carry four keys that are empty in any
        given mode and hide which ones the mode actually uses. Interfaces are
        published as the WAN labels the user sees, matching the naming already
        used by ``current_wan_usage`` and the WAN sensors.

        ``None`` when the box states no preference, which is the same convention
        every other attribute on this entity uses. Inside the mapping, a field the
        active mode does not use is omitted, so a consumer can tell "not
        applicable" from "not reported".
        """
        system_status = self.integration_manager.system_status
        routing = system_status.wan_routing if system_status is not None else None
        return serialize_wan_routing(
            routing,
            label_for_interface=self._wan_label,
        )

    def _wan_label(self, interface_name: str) -> str:
        """Return the WAN label for one interface, falling back to its name."""
        for wan in self.integration_manager.get_available_wans():
            if wan.interface_name == interface_name:
                return wan.name
        return interface_name

    def _build_current_wan_usage_attribute(
        self, tracker: _TruncationTracker, plan_only_keys: set[str]
    ) -> dict[str, dict[str, int | float | dict[str, int | float | None] | None]]:
        """Return the current WAN usage summary keyed by WAN name.

        Usage rows allocate labels first; data-plan rows join by UUID and
        take a plan-only row (null usage fields) without overwriting a label
        an existing usage row already claimed. Plan-only labels bind to the
        display-text limit and overlong or colliding identifiers skip with
        the truncation marker; their keys land in ``plan_only_keys`` so the
        D9 budget step can remove the rows instead of leaving phantoms.
        """
        usage_by_wan_name: dict[
            str, dict[str, int | float | dict[str, int | float | None] | None]
        ] = {}
        usage_label_by_uuid: dict[str, str] = {}

        for usage_summary in self.integration_manager.get_current_wan_usage_summaries():
            wan_name = self._resolve_wan_usage_name(usage_summary, usage_by_wan_name)
            usage_by_wan_name[wan_name] = {
                "download_bytes": usage_summary.download_bytes,
                "upload_bytes": usage_summary.upload_bytes,
                "total_bytes": _total_wan_bytes(
                    usage_summary.download_bytes, usage_summary.upload_bytes
                ),
                "data_plan": None,
            }
            usage_label_by_uuid[usage_summary.wan_uuid] = wan_name

        for plan in self.integration_manager.get_wan_data_plans():
            plan_label = usage_label_by_uuid.get(plan.wan_uuid)
            if plan_label is None:
                if plan.wan_name is not None and plan.wan_name != plan.wan_uuid:
                    bounded_name = tracker.bind(plan.wan_name)
                    if (
                        bounded_name is not None
                        and bounded_name not in usage_by_wan_name
                    ):
                        plan_label = bounded_name
                    else:
                        plan_label = plan.wan_uuid
                else:
                    # No inventory name: the UUID is the identifier, so it
                    # is length-checked raw rather than truncated.
                    plan_label = plan.wan_uuid
                if (
                    len(plan_label.encode("utf-8")) > DISPLAY_TEXT_BOUND_BYTES
                    or plan_label in usage_by_wan_name
                ):
                    tracker.skip()
                    continue
                plan_only_keys.add(plan_label)
                usage_by_wan_name[plan_label] = {
                    "download_bytes": None,
                    "upload_bytes": None,
                    "total_bytes": None,
                    "data_plan": None,
                }
            record = usage_by_wan_name[plan_label]
            record["data_plan"] = {
                "total_bytes": plan.total_bytes,
                "reset_day": plan.reset_day,
                "used_percent": _used_wan_percent(
                    record.get("download_bytes"),
                    record.get("upload_bytes"),
                    plan.total_bytes,
                ),
            }

        return usage_by_wan_name

    @staticmethod
    def _resolve_wan_usage_name(
        usage_summary: FirewallaWanUsageSummary,
        usage_by_wan_name: dict[
            str, dict[str, int | float | dict[str, int | float | None] | None]
        ],
    ) -> str:
        """Return a stable WAN usage key without clobbering duplicates."""
        wan_name = usage_summary.wan_name or usage_summary.wan_uuid
        if wan_name not in usage_by_wan_name:
            return wan_name
        return usage_summary.wan_uuid

    @staticmethod
    def _build_safe_search_attribute(
        tracker: _TruncationTracker, safe_search: dict[str, bool] | None
    ) -> dict[str, bool] | None:
        """Return per-engine safe-search flags with bounded engine names."""
        if safe_search is None:
            return None
        bounded: dict[str, bool] = {}
        for engine, enabled in safe_search.items():
            if len(engine.encode("utf-8")) > DISPLAY_TEXT_BOUND_BYTES:
                tracker.skip()
                continue
            bounded_engine = tracker.bind(engine)
            if bounded_engine is None or bounded_engine in bounded:
                tracker.skip()
                continue
            bounded[bounded_engine] = enabled
        return bounded

    def _build_new_hosts_attribute(
        self, tracker: _TruncationTracker, window_seconds: int
    ) -> dict[str, object] | None:
        """Return the new-host window summary, or ``None`` when unknown.

        The label list caps at twenty while ``count`` stays full, so a
        capped window marks the truncation signal.
        """
        result = self.host_manager.new_hosts_in_window(window_seconds)
        if result is None:
            return None
        count, labels = result
        if count > len(labels):
            tracker.skip()
        return {
            "count": count,
            "window_seconds": window_seconds,
            "hosts": [tracker.bind(label) for label in labels],
        }

    def _build_system_settings_attributes(
        self, tracker: _TruncationTracker
    ) -> dict[str, object]:
        """Return box-wide settings published on System Status."""
        settings = self.integration_manager.get_system_settings()
        return {
            ATTR_SYSTEM_DOH_SERVERS: (
                [tracker.bind(server) for server in settings.doh_servers]
                if settings.doh_servers is not None
                else None
            ),
            ATTR_SYSTEM_DOH_KILL_SWITCH: settings.doh_kill_switch,
            ATTR_SYSTEM_SAFE_SEARCH: self._build_safe_search_attribute(
                tracker, settings.safe_search
            ),
            ATTR_SYSTEM_REMOTE_SUPPORT: settings.remote_support,
            ATTR_SYSTEM_RELEASE_TYPE: tracker.bind(settings.release_type),
            ATTR_SYSTEM_AUTO_UPGRADE: settings.auto_upgrade,
        }

    @staticmethod
    def _format_uptime(uptime_seconds: int | None) -> str | None:
        """Return uptime as a readable duration string."""
        if uptime_seconds is None:
            return None

        total_minutes = uptime_seconds // 60
        total_hours, minutes = divmod(total_minutes, 60)
        days, hours = divmod(total_hours, 24)

        if days > 0:
            return f"{days}d {hours:02d}h {minutes:02d}m"
        if total_hours > 0:
            return f"{total_hours}h {minutes:02d}m"
        return f"{total_minutes}m"


class _FirewallaAccessPointBinarySensor(FirewallaEntity, BinarySensorEntity):
    """Shared base for AP7 access-point binary sensors."""

    def __init__(self, entry: FirewallaConfigEntry, asset_id: str) -> None:
        """Initialize one access-point binary sensor."""
        super().__init__(entry, entry.runtime_data.coordinator)
        self._asset_id = asset_id

    @property
    def _ap(self) -> FirewallaAccessPoint | None:
        """Return the current access-point view for this sensor."""
        return self.wireless_manager.get_access_point(self._asset_id)

    @property
    def _ap_live(self) -> FirewallaAccessPointLive | None:
        """Return the current live access-point view for this sensor."""
        return self.wireless_manager.get_access_point_live(self._asset_id)

    @property
    def device_info(self) -> DeviceInfo:
        """Return the access-point device information for this sensor."""
        ap = self._ap
        return DeviceInfo(
            identifiers={
                self.integration_manager.build_ap_device_identifier(self._asset_id)
            },
            manufacturer=MANUFACTURER,
            model=ap.model if ap is not None else None,
            name=ap.name if ap is not None else None,
            serial_number=self._asset_id,
        )

    @property
    def available(self) -> bool:
        """Return whether the access point is present in the runtime payload."""
        return super().available and self._ap is not None


class FirewallaAccessPointStatusBinarySensor(_FirewallaAccessPointBinarySensor):
    """Expose one AP7 access-point system-status binary sensor surface.

    The anchor shares its unique ID with Switch Status: when the asset
    later resolves to a switch, this entity morphs to the switch
    presentation instead of a duplicate anchor being added.
    """

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, entry: FirewallaConfigEntry, asset_id: str) -> None:
        """Initialize one access-point status binary sensor."""
        super().__init__(entry, asset_id)
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id=f"ap_{asset_id}_system_status",
            suffix=ENTITY_SUFFIX_BINARY_SENSOR,
        )

    @property
    def translation_key(self) -> str | None:
        """Return the switch key once the asset resolves to a switch."""
        if self.wireless_manager.is_switch(self._asset_id):
            return TRANS_KEY_ENTITY_BINARY_SENSOR_SWITCH_STATUS
        return TRANS_KEY_ENTITY_BINARY_SENSOR_AP_STATUS

    @callback
    def _handle_coordinator_update(self) -> None:
        """Sync the registry presentation once the asset resolves to a switch."""
        self._async_sync_switch_registry_presentation()
        super()._handle_coordinator_update()

    @callback
    def _async_sync_switch_registry_presentation(self) -> None:
        """Update the registry name records after a late AP-to-switch morph.

        The entity attributes and translation key already follow the live
        classification; without this the registry row keeps the AP
        presentation and the friendly name never refreshes. The unique ID,
        entity ID and any user-assigned name are left untouched, and the
        update is skipped once the registry already shows the switch key.
        """
        if not self.wireless_manager.is_switch(self._asset_id):
            return
        entry = self.registry_entry
        if entry is None or self.entity_id is None:
            return
        if entry.translation_key == TRANS_KEY_ENTITY_BINARY_SENSOR_SWITCH_STATUS:
            return
        # Expire the cached entity name and its translation key so both
        # re-resolve through the switch translation key, exactly as
        # registration does.
        self.__dict__.pop("name", None)
        self.__dict__.pop("_name_translation_key", None)
        resolved_name = self.name
        registry = er.async_get(self.hass)
        if isinstance(resolved_name, str) and resolved_name:
            registry.async_update_entity(
                self.entity_id,
                translation_key=TRANS_KEY_ENTITY_BINARY_SENSOR_SWITCH_STATUS,
                original_name=resolved_name,
            )
        else:
            registry.async_update_entity(
                self.entity_id,
                translation_key=TRANS_KEY_ENTITY_BINARY_SENSOR_SWITCH_STATUS,
            )

    @property
    def _ap_status(self) -> FirewallaAccessPointStatus | None:
        """Return the current normalized access-point status view."""
        return self.wireless_manager.build_ap_status(self._asset_id)

    @property
    def is_on(self) -> bool | None:
        """Return whether access-point status data is currently available."""
        return self._ap_status is not None

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return stable access-point status and live telemetry attributes.

        When the asset resolves to a switch, publish the full Switch Status
        presentation on this same anchor instead.
        """
        if self.wireless_manager.is_switch(self._asset_id):
            return _build_switch_status_attributes(self, self._asset_id)
        ap_status = self._ap_status
        ap_live = self._ap_live
        last_firmware_update = (
            ap_live.last_firmware_update if ap_live is not None else None
        )
        last_config_applied = (
            ap_live.last_config_applied if ap_live is not None else None
        )
        tracker = _TruncationTracker()
        attributes: dict[str, object] = {
            **self.build_state_attributes(TRANS_KEY_PURPOSE_AP_STATUS),
            ATTR_AP_NAME: (ap_status.name if ap_status is not None else None),
            ATTR_AP_MODEL: (ap_status.model if ap_status is not None else None),
            ATTR_AP_CHANNEL_5G: (
                ap_status.channel_5g if ap_status is not None else None
            ),
            ATTR_AP_CHANNEL_2G: (
                ap_status.channel_2g if ap_status is not None else None
            ),
            ATTR_AP_CHANNEL_6G: (
                ap_status.channel_6g if ap_status is not None else None
            ),
            ATTR_AP_LED: (ap_status.led if ap_status is not None else None),
            ATTR_AP_TX_POWER: (ap_status.tx_power if ap_status is not None else None),
            ATTR_AP_TX_POWER_2G: (
                ap_status.tx_power_by_band.get("2g") if ap_status is not None else None
            ),
            ATTR_AP_TX_POWER_5G: (
                ap_status.tx_power_by_band.get("5g") if ap_status is not None else None
            ),
            ATTR_AP_TX_POWER_6G: (
                ap_status.tx_power_by_band.get("6g") if ap_status is not None else None
            ),
            ATTR_AP_CHANNEL_WIDTH_2G: (
                ap_status.channel_width_by_band.get("2g")
                if ap_status is not None
                else None
            ),
            ATTR_AP_CHANNEL_WIDTH_5G: (
                ap_status.channel_width_by_band.get("5g")
                if ap_status is not None
                else None
            ),
            ATTR_AP_CHANNEL_WIDTH_6G: (
                ap_status.channel_width_by_band.get("6g")
                if ap_status is not None
                else None
            ),
            ATTR_AP_COUNTRY: (ap_status.country if ap_status is not None else None),
            ATTR_AP_MESH_MODE: (ap_status.mesh_mode if ap_status is not None else None),
            ATTR_AP_TIMEZONE: (ap_status.timezone if ap_status is not None else None),
            ATTR_AP_PAUSE_WIFI: (
                ap_status.pause_wifi if ap_status is not None else None
            ),
            ATTR_AP_DISABLE_ACL: (
                ap_status.disable_acl if ap_status is not None else None
            ),
            ATTR_AP_CLIENT_COUNT: (
                ap_status.client_count if ap_status is not None else None
            ),
            ATTR_AP_CLIENT_COUNT_2G: (
                self.wireless_manager.get_ap_band_client_count(self._asset_id, "2g")
            ),
            ATTR_AP_CLIENT_COUNT_5G: (
                self.wireless_manager.get_ap_band_client_count(self._asset_id, "5g")
            ),
            ATTR_AP_CLIENT_COUNT_6G: (
                self.wireless_manager.get_ap_band_client_count(self._asset_id, "6g")
            ),
            ATTR_AP_RADIO_TEMPERATURE_2G: (
                ap_live.temperature_by_band.get("2g") if ap_live is not None else None
            ),
            ATTR_AP_RADIO_TEMPERATURE_5G: (
                ap_live.temperature_by_band.get("5g") if ap_live is not None else None
            ),
            ATTR_AP_RADIO_TEMPERATURE_6G: (
                ap_live.temperature_by_band.get("6g") if ap_live is not None else None
            ),
            ATTR_AP_CPU_USAGE_PERCENT: (
                ap_live.cpu_percent if ap_live is not None else None
            ),
            ATTR_AP_FREE_MEMORY_PERCENT: (
                ap_live.free_memory_percent if ap_live is not None else None
            ),
            ATTR_AP_LATENCY_MS: (ap_live.latency_ms if ap_live is not None else None),
            ATTR_AP_UPLINK_SPEED_MBPS: (
                ap_live.uplink_speed_mbps if ap_live is not None else None
            ),
            ATTR_AP_BOOTED_AT: (
                iso_instant(ap_live.boot_time) if ap_live is not None else None
            ),
            ATTR_AP_BOOTED_AT_TIMESTAMP: (
                ap_live.boot_time.timestamp()
                if ap_live is not None and ap_live.boot_time is not None
                else None
            ),
            ATTR_AP_FIRMWARE_VERSION: (
                ap_status.firmware_version if ap_status is not None else None
            ),
            ATTR_AP_BACKHAUL_STATE: (
                ap_status.backhaul_state if ap_status is not None else None
            ),
            ATTR_AP_UPSTREAM_RSSI: (
                list(ap_status.upstream_rssi)
                if ap_status is not None and ap_status.upstream_rssi is not None
                else None
            ),
            ATTR_AP_UPSTREAM_RX_RATE: (
                list(ap_status.upstream_rx_rate)
                if ap_status is not None and ap_status.upstream_rx_rate is not None
                else None
            ),
            ATTR_AP_UPSTREAM_TX_RATE: (
                list(ap_status.upstream_tx_rate)
                if ap_status is not None and ap_status.upstream_tx_rate is not None
                else None
            ),
            ATTR_AP_UPLINK_MAC: (ap_live.uplink_mac if ap_live is not None else None),
            ATTR_AP_ACTIVE_CONNECTIONS: (
                ap_live.ecm_conn_count if ap_live is not None else None
            ),
            ATTR_AP_LOAD_1M: (ap_live.load_1m if ap_live is not None else None),
            ATTR_AP_LOAD_5M: (ap_live.load_5m if ap_live is not None else None),
            ATTR_AP_LOAD_15M: (ap_live.load_15m if ap_live is not None else None),
            ATTR_AP_FREE_STORAGE_PERCENT: (
                ap_live.free_storage_percent if ap_live is not None else None
            ),
            ATTR_AP_PORTS: self._build_ap_ports_attribute(ap_live, tracker),
            ATTR_AP_LAST_FIRMWARE_UPDATE_AT: iso_instant(last_firmware_update),
            ATTR_AP_LAST_FIRMWARE_UPDATE_AT_TIMESTAMP: (
                last_firmware_update.timestamp()
                if last_firmware_update is not None
                else None
            ),
            ATTR_AP_LAST_CONFIG_APPLIED_AT: iso_instant(last_config_applied),
            ATTR_AP_LAST_CONFIG_APPLIED_AT_TIMESTAMP: (
                last_config_applied.timestamp()
                if last_config_applied is not None
                else None
            ),
        }
        # Shed the new Task 3 port records first; if the pre-existing AP
        # attributes alone still exceed the budget, suppress the new additions
        # as one atomic group so the original contract stays intact.
        return apply_budget(
            attributes,
            (
                drop_trailing_records(ATTR_AP_PORTS),
                suppress_keys(
                    ATTR_AP_UPLINK_MAC,
                    ATTR_AP_ACTIVE_CONNECTIONS,
                    ATTR_AP_LOAD_1M,
                    ATTR_AP_LOAD_5M,
                    ATTR_AP_LOAD_15M,
                    ATTR_AP_FREE_STORAGE_PERCENT,
                    ATTR_AP_LAST_FIRMWARE_UPDATE_AT,
                    ATTR_AP_LAST_FIRMWARE_UPDATE_AT_TIMESTAMP,
                    ATTR_AP_LAST_CONFIG_APPLIED_AT,
                    ATTR_AP_LAST_CONFIG_APPLIED_AT_TIMESTAMP,
                    ATTR_AP_PORTS,
                ),
            ),
            marker_key=ATTR_DETAILS_TRUNCATED,
            force_truncated=tracker.truncated,
        )

    @staticmethod
    def _build_ap_ports_attribute(
        ap_live: FirewallaAccessPointLive | None,
        tracker: _TruncationTracker,
    ) -> dict[str, dict[str, str | int | None]]:
        """Return the AP Ethernet port link/speed/counter map from eths.

        Overlong interface identifiers are skipped rather than shortened;
        unknown links stay null.
        """
        if ap_live is None:
            return {}
        ports: dict[str, dict[str, str | int | None]] = {}
        for port_name, port in sorted(ap_live.ports.items()):
            if len(port_name.encode("utf-8")) > DISPLAY_TEXT_BOUND_BYTES:
                tracker.skip()
                continue
            if port.connected is None:
                link: str | None = None
            else:
                link = "up" if port.connected else "down"
            ports[port_name] = {
                "link": link,
                "link_state": tracker.bind(port.link_state),
                "speed_mbps": port.link_speed_mbps,
                "transmitted_bytes": port.tx_bytes,
                "received_bytes": port.rx_bytes,
            }
        return ports


def _switch_port_sort_key(name: str) -> tuple[int, int, str]:
    """Order merged switch port keys numerically for digits, lexically else.

    Mirrors the shedding order in ``helpers.attribute_budget`` so the
    published map and a shed prefix agree on which records are last.
    """
    try:
        return (0, int(name), name)
    except ValueError:
        return (1, 0, name)


def _build_switch_uplink_attributes(
    uplink: FirewallaSwitchUplink | None, tracker: _TruncationTracker
) -> dict[str, object]:
    """Return the conditional uplink attributes, omitting absent fields."""
    if uplink is None:
        return {}
    uplink_port = uplink.uplink_port
    if isinstance(uplink_port, str):
        uplink_port = tracker.bind(uplink_port)
    upstream_port = uplink.upstream_port
    if isinstance(upstream_port, str):
        upstream_port = tracker.bind(upstream_port)
    attributes: dict[str, object] = {}
    if uplink_port is not None:
        attributes[ATTR_SWITCH_UPLINK_PORT] = uplink_port
    if uplink.upstream_type is not None:
        attributes[ATTR_SWITCH_UPSTREAM_TYPE] = tracker.bind(uplink.upstream_type)
    if uplink.upstream_mac is not None:
        attributes[ATTR_SWITCH_UPSTREAM_MAC] = uplink.upstream_mac
    if uplink.upstream_name is not None:
        attributes[ATTR_SWITCH_UPSTREAM_NAME] = tracker.bind(uplink.upstream_name)
    if upstream_port is not None:
        attributes[ATTR_SWITCH_UPSTREAM_PORT] = upstream_port
    return attributes


def _build_switch_ports_attribute(
    network_names: Mapping[str, str],
    switch: FirewallaAccessPoint | None,
    live: FirewallaSwitchLive | None,
    tracker: _TruncationTracker,
) -> dict[str, dict[str, str | int | list[int] | None]]:
    """Return the merged switch port map keyed by port.

    Configured and live keys union into one record per port: configured
    records carry the VLAN fields with unknown link and speed, live-only
    records omit the VLAN fields, and a down live link forces the speed
    to null. Overlong port keys are skipped rather than shortened.
    """
    configured: dict[str, FirewallaSwitchPortSetting] = {}
    if switch is not None:
        for port_setting in switch.port_settings:
            configured[str(port_setting.port)] = port_setting
        if switch.ports_truncated:
            tracker.skip()
    live_ports: dict[str, FirewallaSwitchPortLive] = {}
    if live is not None:
        live_ports = live.ports
        if live.ports_truncated:
            tracker.skip()
    if not configured and not live_ports:
        return {}
    ports: dict[str, dict[str, str | int | list[int] | None]] = {}
    for port_key in sorted(
        set(configured) | set(live_ports), key=_switch_port_sort_key
    ):
        if len(port_key.encode("utf-8")) > DISPLAY_TEXT_BOUND_BYTES:
            tracker.skip()
            continue
        setting = configured.get(port_key)
        live_port = live_ports.get(port_key)
        if live_port is None:
            network_name = (
                network_names.get(setting.lan_uid)
                if setting is not None and setting.lan_uid is not None
                else None
            )
            ports[port_key] = {
                "link": None,
                "speed_mbps": None,
                "pvid": setting.pvid if setting is not None else None,
                "untagged": list(setting.untagged) if setting is not None else [],
                "tagged": list(setting.tagged) if setting is not None else [],
                "network": tracker.bind(network_name),
            }
            continue
        if live_port.link_up is None:
            link: str | None = None
        else:
            link = "up" if live_port.link_up else "down"
        record: dict[str, str | int | list[int] | None] = {
            "link": link,
            "speed_mbps": (
                live_port.link_speed_mbps if live_port.link_up is not False else None
            ),
        }
        if setting is not None:
            network_name = (
                network_names.get(setting.lan_uid)
                if setting.lan_uid is not None
                else None
            )
            record["pvid"] = setting.pvid
            record["untagged"] = list(setting.untagged)
            record["tagged"] = list(setting.tagged)
            record["network"] = tracker.bind(network_name)
        ports[port_key] = record
    return ports


def _build_switch_status_attributes(
    entity: FirewallaEntity, asset_id: str
) -> dict[str, object]:
    """Return switch configuration merged with live telemetry attributes."""
    switch = entity.wireless_manager.get_access_point(asset_id)
    live = entity.wireless_manager.get_switch_live(asset_id)
    uplink = entity.wireless_manager.get_switch_uplink(asset_id)
    tracker = _TruncationTracker()
    attributes: dict[str, object] = {
        **entity.build_state_attributes(TRANS_KEY_PURPOSE_SWITCH_STATUS),
        ATTR_SWITCH_NAME: tracker.bind(switch.name if switch is not None else None),
        ATTR_SWITCH_MODEL: tracker.bind(switch.model if switch is not None else None),
        ATTR_SWITCH_FIRMWARE_VERSION: tracker.bind(
            switch.firmware_version if switch is not None else None
        ),
        ATTR_SWITCH_IP_ADDRESS: (switch.ip_address if switch is not None else None),
        ATTR_SWITCH_CPU_USAGE_PERCENT: (live.cpu_percent if live is not None else None),
        ATTR_SWITCH_FREE_MEMORY_PERCENT: (
            live.free_memory_percent if live is not None else None
        ),
        ATTR_SWITCH_UPTIME_SECONDS: (live.uptime_seconds if live is not None else None),
        ATTR_SWITCH_AGENT_VERSION: tracker.bind(
            live.agent_version if live is not None else None
        ),
        ATTR_SWITCH_LIVE_FIRMWARE_VERSION: tracker.bind(
            live.firmware_version if live is not None else None
        ),
        ATTR_SWITCH_POE_BUDGET_UTIL: (
            live.poe_budget_raw if live is not None else None
        ),
        **_build_switch_uplink_attributes(uplink, tracker),
        ATTR_SWITCH_PORTS: _build_switch_ports_attribute(
            entity.integration_manager.get_network_names_by_uuid(),
            switch,
            live,
            tracker,
        ),
    }
    # Optional settings lists shed first, then trailing new port records;
    # if the budget still does not fit, the new live, uplink and scalar
    # fields suppress as one atomic group so the purpose and integration
    # markers stay intact. Original configured rows are never shed.
    return apply_budget(
        attributes,
        (
            cap_vlan_lists(ATTR_SWITCH_PORTS),
            drop_trailing_records(ATTR_SWITCH_PORTS),
            suppress_keys(
                ATTR_SWITCH_NAME,
                ATTR_SWITCH_MODEL,
                ATTR_SWITCH_FIRMWARE_VERSION,
                ATTR_SWITCH_IP_ADDRESS,
                ATTR_SWITCH_CPU_USAGE_PERCENT,
                ATTR_SWITCH_FREE_MEMORY_PERCENT,
                ATTR_SWITCH_UPTIME_SECONDS,
                ATTR_SWITCH_AGENT_VERSION,
                ATTR_SWITCH_LIVE_FIRMWARE_VERSION,
                ATTR_SWITCH_POE_BUDGET_UTIL,
                ATTR_SWITCH_UPLINK_PORT,
                ATTR_SWITCH_UPSTREAM_TYPE,
                ATTR_SWITCH_UPSTREAM_MAC,
                ATTR_SWITCH_UPSTREAM_NAME,
                ATTR_SWITCH_UPSTREAM_PORT,
                ATTR_SWITCH_PORTS,
            ),
        ),
        marker_key=ATTR_DETAILS_TRUNCATED,
        force_truncated=tracker.truncated,
    )


class _FirewallaSwitchBinarySensor(_FirewallaAccessPointBinarySensor):
    """Shared base for Firewalla switch binary sensors."""

    @property
    def _switch(self) -> FirewallaAccessPoint | None:
        """Return the current configured switch view for this sensor."""
        return self.wireless_manager.get_access_point(self._asset_id)

    @property
    def _switch_live(self) -> FirewallaSwitchLive | None:
        """Return the current live switch view for this sensor."""
        return self.wireless_manager.get_switch_live(self._asset_id)


class FirewallaSwitchStatusBinarySensor(_FirewallaSwitchBinarySensor):
    """Expose one Firewalla switch status binary sensor surface.

    Reuses the existing entry-scoped ``ap_<asset_id>_system_status`` unique
    ID: only the translated name, purpose and switch attributes change, so
    user entity IDs, names and area assignments survive the relabel.
    """

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_translation_key = TRANS_KEY_ENTITY_BINARY_SENSOR_SWITCH_STATUS

    def __init__(self, entry: FirewallaConfigEntry, asset_id: str) -> None:
        """Initialize one switch status binary sensor."""
        super().__init__(entry, asset_id)
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id=f"ap_{asset_id}_system_status",
            suffix=ENTITY_SUFFIX_BINARY_SENSOR,
        )

    @property
    def is_on(self) -> bool | None:
        """Return whether switch configuration data is currently available."""
        return self._switch is not None

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return switch configuration merged with live telemetry attributes."""
        return _build_switch_status_attributes(self, self._asset_id)


class FirewallaSwitchHealthBinarySensor(_FirewallaSwitchBinarySensor):
    """Expose one Firewalla switch health problem binary sensor."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_translation_key = TRANS_KEY_ENTITY_BINARY_SENSOR_SWITCH_HEALTH

    def __init__(self, entry: FirewallaConfigEntry, asset_id: str) -> None:
        """Initialize one switch health binary sensor."""
        super().__init__(entry, asset_id)
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id=f"switch_{asset_id}_health",
            suffix=ENTITY_SUFFIX_BINARY_SENSOR,
        )

    @property
    def available(self) -> bool:
        """Return whether the switch and its live health data are present."""
        return super().available and self._switch_live is not None

    @property
    def is_on(self) -> bool | None:
        """Return True when the switch reports any health state other than Healthy."""
        live = self._switch_live
        if live is None or live.healthy is None:
            return None
        return live.healthy != "Healthy"

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return the bounded raw switch health state."""
        live = self._switch_live
        tracker = _TruncationTracker()
        attributes: dict[str, object] = {
            **self.build_state_attributes(TRANS_KEY_PURPOSE_SWITCH_HEALTH),
            ATTR_SWITCH_HEALTH: tracker.bind(
                live.healthy if live is not None else None
            ),
        }
        if tracker.truncated:
            attributes[ATTR_DETAILS_TRUNCATED] = True
        return attributes


class FirewallaAccessPointHealthBinarySensor(_FirewallaAccessPointBinarySensor):
    """Expose one AP7 access-point health problem binary sensor."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_translation_key = TRANS_KEY_ENTITY_BINARY_SENSOR_AP_HEALTH

    def __init__(self, entry: FirewallaConfigEntry, asset_id: str) -> None:
        """Initialize one access-point health binary sensor."""
        super().__init__(entry, asset_id)
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id=f"ap_{asset_id}_health",
            suffix=ENTITY_SUFFIX_BINARY_SENSOR,
        )

    @property
    def available(self) -> bool:
        """Return whether the AP and its live health data are present."""
        return super().available and self._ap_live is not None

    @property
    def is_on(self) -> bool | None:
        """Return True when the AP reports any health state other than Healthy."""
        live = self._ap_live
        if live is None or live.healthy is None:
            return None
        return live.healthy != "Healthy"

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return bounded health state and metadata attributes."""
        live = self._ap_live
        return {
            **self.build_state_attributes(TRANS_KEY_PURPOSE_AP_HEALTH),
            ATTR_AP_HEALTHY: live.healthy if live is not None else None,
            ATTR_AP_HEALTHY_SINCE_AT: (
                iso_instant(live.healthy_since) if live is not None else None
            ),
            ATTR_AP_HEALTHY_SINCE_AT_TIMESTAMP: (
                live.healthy_since if live is not None else None
            ),
        }


class FirewallaNetworkBinarySensor(FirewallaEntity, BinarySensorEntity):
    """Expose one Firewalla unified network (LAN/VLAN/VPN/WAN) surface."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_translation_key = TRANS_KEY_ENTITY_BINARY_SENSOR_NETWORK

    def __init__(self, entry: FirewallaConfigEntry, network_uuid: str) -> None:
        """Initialize one network binary sensor."""
        super().__init__(entry, entry.runtime_data.coordinator)
        self._network_uuid = network_uuid
        self._update_translation_placeholders()
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id=f"network_{network_uuid}",
            suffix=ENTITY_SUFFIX_BINARY_SENSOR,
        )

    @property
    def _network(self) -> FirewallaNetwork | None:
        """Return the current network view for this sensor."""
        for network in self.integration_manager.get_networks():
            if network.uuid == self._network_uuid:
                return network
        return None

    def _update_translation_placeholders(self) -> None:
        """Refresh name placeholders from the latest network view."""
        network = self._network
        self._attr_translation_placeholders = {
            TRANS_PLACEHOLDER_NETWORK_KIND: (
                network.kind.display_name if network is not None else "Network"
            ),
            TRANS_PLACEHOLDER_NETWORK_NAME: (
                network.name if network is not None else self._network_uuid
            ),
        }
        self.__dict__.pop("name", None)

    def _handle_coordinator_update(self) -> None:
        """Refresh dynamic placeholders before writing updated state."""
        self._update_translation_placeholders()
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        """Return whether the network is present in the runtime inventory."""
        return super().available and self._network is not None

    @property
    def is_on(self) -> bool | None:
        """Return whether the network is configured/enabled."""
        network = self._network
        if network is None:
            return None
        return network.enabled

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return bounded network metadata attributes."""
        network = self._network
        attributes: dict[str, object] = {
            **self.build_state_attributes(TRANS_KEY_PURPOSE_NETWORK),
            ATTR_NETWORK_KIND: (network.kind.value if network is not None else None),
            ATTR_NETWORK_PORTS: (list(network.ports) if network is not None else None),
            ATTR_NETWORK_IPV4_ADDRESSES: (
                list(network.ipv4_addresses) if network is not None else None
            ),
            ATTR_NETWORK_IPV4_SUBNETS: (
                list(network.ipv4_subnets) if network is not None else None
            ),
            ATTR_NETWORK_IPV6_ADDRESSES: (
                list(network.ipv6_addresses) if network is not None else None
            ),
            ATTR_NETWORK_IPV6_SUBNETS: (
                list(network.ipv6_subnets) if network is not None else None
            ),
            ATTR_NETWORK_GATEWAY: (network.gateway if network is not None else None),
            ATTR_NETWORK_DHCP: (
                self._serialize_dhcp(network.dhcp) if network is not None else None
            ),
            ATTR_NETWORK_HOST_COUNT: (
                network.device_host_count if network is not None else None
            ),
            ATTR_NETWORK_USAGE: (
                serialize_usage_summary(network.usage)
                if network is not None and network.usage is not None
                else None
            ),
            ATTR_NETWORK_TOP_TALKERS: self._serialize_top_talkers(),
            ATTR_NETWORK_ENABLED: (network.enabled if network is not None else None),
            ATTR_NETWORK_MDNS_RELAY: (
                network.mdns_relay if network is not None else None
            ),
            ATTR_NETWORK_SSDP_RELAY: (
                network.ssdp_relay if network is not None else None
            ),
            ATTR_NETWORK_BLOCK_ICMP: (
                network.block_icmp if network is not None else None
            ),
        }
        # DNS servers are exposed for WAN networks only (matching the Firewalla
        # app, which does not list DNS for local networks). Omit the attribute
        # for non-WAN networks so it does not render as "unknown".
        if network is not None and network.kind is FirewallaNetworkKind.WAN:
            attributes[ATTR_NETWORK_DNS_SERVERS] = list(network.dns_servers)
        # VLAN ID is exposed only when the network actually has a VLAN, so it
        # does not render as "unknown" for untagged networks.
        if network is not None and network.vlan_id is not None:
            attributes[ATTR_NETWORK_VLAN_ID] = network.vlan_id
        # Routing state is a WAN question, and each piece is added only when the
        # box actually states it: `role` exists in failover alone, and `in_use` /
        # `ready` only once the WAN's profile reports link state.
        if network is not None and network.kind is FirewallaNetworkKind.WAN:
            routing = self.integration_manager.system_status
            role = wan_role(
                routing.wan_routing if routing is not None else None,
                network.interface_name,
            )
            if role is not None:
                attributes[ATTR_WAN_ROLE] = role
            if network.active is not None:
                attributes[ATTR_WAN_IN_USE] = network.active
            if network.ready is not None:
                attributes[ATTR_WAN_READY] = network.ready
            health = serialize_wan_health(
                wan_health_by_interface(self.coordinator.last_init_payload or {}).get(
                    network.interface_name or ""
                )
            )
            if health is not None:
                attributes[ATTR_WAN_HEALTH] = health
        return attributes

    @staticmethod
    def _serialize_dhcp(dhcp: object) -> dict[str, object] | None:
        """Serialize one DHCP config into a bounded attribute dict."""
        if dhcp is None:
            return None
        return {
            "gateway": getattr(dhcp, "gateway", None),
            "subnet_mask": getattr(dhcp, "subnet_mask", None),
            "lease_seconds": getattr(dhcp, "lease_seconds", None),
            "range_start": getattr(dhcp, "range_start", None),
            "range_end": getattr(dhcp, "range_end", None),
            "name_servers": list(getattr(dhcp, "name_servers", ())),
            "search_domains": list(getattr(dhcp, "search_domains", ())),
        }

    def _serialize_top_talkers(self) -> list[dict[str, object]]:
        """Serialize ranked up/down talkers for this network.

        Returns an empty list when the network has no traffic to rank (which is
        always the case for WAN, where the box assigns no hosts).
        """
        return [
            {
                "host_name": talker.device_name,
                "download_bytes": talker.download_bytes,
                "upload_bytes": talker.upload_bytes,
            }
            for talker in self.integration_manager.get_network_top_talkers(
                self._network_uuid
            )
        ]


class FirewallaAlarmActiveBinarySensor(FirewallaEntity, BinarySensorEntity):
    """Expose whether the Firewalla box reports any active alarms."""

    # Alarm presence is a problem signal, not a connectivity state.
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_translation_key = TRANS_KEY_ENTITY_BINARY_SENSOR_ALARM_ACTIVE

    def __init__(self, entry: FirewallaConfigEntry) -> None:
        """Initialize the alarm-active binary sensor."""
        super().__init__(entry, entry.runtime_data.coordinator)
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id="alarm_active",
            suffix=ENTITY_SUFFIX_BINARY_SENSOR,
        )

    @property
    def is_on(self) -> bool:
        """Return whether the box reports one or more active alarms."""
        return self.alarm_manager.active_count > 0

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return bounded alarm counts and metadata for the newest active alarm."""
        latest_alarm = max(
            self.alarm_manager.active_alarms,
            key=lambda alarm: alarm.fired_at or 0,
            default=None,
        )
        tracker = _TruncationTracker()
        last_scan_at = self.integration_manager.get_last_weak_password_scan_at()
        attributes: dict[str, object] = {
            **self.build_state_attributes(TRANS_KEY_PURPOSE_ALARM_ACTIVITY),
            ATTR_ALARM_ACTIVE_COUNT: self.alarm_manager.active_count,
            ATTR_ALARM_ARCHIVED_COUNT: self.alarm_manager.archived_count,
            ATTR_ALARM_PENDING_COUNT: self.alarm_manager.pending_count,
            ATTR_ALARM_CATEGORY_COUNTS: self.alarm_manager.active_by_category,
            ATTR_ALARM_CATEGORY_COUNTS_COMPLETE: (
                self.alarm_manager.active_category_counts_complete
            ),
            ATTR_ALARM_TYPE: latest_alarm.alarm_type if latest_alarm else None,
            ATTR_ALARM_HOST_NAME: latest_alarm.device_name if latest_alarm else None,
            ATTR_ALARM_MESSAGE: latest_alarm.message if latest_alarm else None,
            ATTR_ALARM_FIRED_AT: (
                iso_instant(latest_alarm.fired_at) if latest_alarm else None
            ),
            ATTR_ALARM_FIRED_AT_TIMESTAMP: (
                latest_alarm.fired_at if latest_alarm else None
            ),
            ATTR_ALARM_ID: latest_alarm.alarm_id if latest_alarm else None,
            ATTR_ALARM_WEAK_PASSWORDS: self._build_weak_passwords_attribute(tracker),
            ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT: iso_instant(last_scan_at),
            ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT_TIMESTAMP: last_scan_at,
            ATTR_ALARM_BLOCKED_DESTINATIONS_TODAY: (
                self._build_blocked_destinations_attribute(tracker)
            ),
            ATTR_ALARM_BLOCKED_INBOUND_TODAY: self._build_blocked_inbound_attribute(
                tracker
            ),
            ATTR_ALARM_UPNP_MAPPINGS: self._build_upnp_mappings_attribute(tracker),
        }
        # Shed in D9 order: trailing UPnP details, host labels, then
        # category and region details. The pre-existing alarm counts and
        # newest-alarm metadata are never shed; new summaries suppress as
        # one atomic group (timestamp pairs never split) only when details
        # alone cannot bring the dictionary under budget.
        return apply_budget(
            attributes,
            (
                _shrink_detail_list(ATTR_ALARM_UPNP_MAPPINGS, "mappings"),
                _shrink_detail_list(ATTR_ALARM_WEAK_PASSWORDS, "weak_hosts"),
                _shrink_detail_list(
                    ATTR_ALARM_BLOCKED_DESTINATIONS_TODAY, "by_category"
                ),
                _shrink_detail_list(ATTR_ALARM_BLOCKED_INBOUND_TODAY, "top_regions"),
                suppress_keys(
                    ATTR_ALARM_WEAK_PASSWORDS,
                    ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT,
                    ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT_TIMESTAMP,
                    ATTR_ALARM_BLOCKED_DESTINATIONS_TODAY,
                    ATTR_ALARM_BLOCKED_INBOUND_TODAY,
                    ATTR_ALARM_UPNP_MAPPINGS,
                ),
            ),
            marker_key=ATTR_DETAILS_TRUNCATED,
            force_truncated=tracker.truncated,
        )

    def _build_weak_passwords_attribute(
        self, tracker: _TruncationTracker
    ) -> dict[str, object] | None:
        """Return the bounded weak-password summary, or ``None`` when unknown."""
        summary = self.integration_manager.get_weak_password_summary()
        if summary is None:
            return None
        weak_hosts, capped = cap_list(
            [tracker.bind(label) for label in summary.weak_hosts],
            20,
        )
        if capped:
            tracker.skip()
        return {
            "count": summary.count,
            "hosts_scanned": summary.hosts_scanned,
            "weak_hosts": weak_hosts,
        }

    def _build_blocked_destinations_attribute(
        self, tracker: _TruncationTracker
    ) -> dict[str, object] | None:
        """Return the bounded blocked-destination summary, or ``None``."""
        summary = self.integration_manager.get_blocked_destinations_summary()
        if summary is None:
            return None
        ordered = sorted(
            summary.by_category.items(),
            key=lambda item: (
                item[1].destinations is None,
                -(item[1].destinations or 0),
                item[0],
            ),
        )
        if len(ordered) > 20:
            tracker.skip()
        by_category: dict[str, dict[str, int | None]] = {}
        for category, detail in ordered[:20]:
            if len(category.encode("utf-8")) > DISPLAY_TEXT_BOUND_BYTES:
                # Identity keys are never truncated into a colliding prefix:
                # a skipped key keeps the totals and the shorter keys intact.
                tracker.skip()
                continue
            bounded_category = tracker.bind(category)
            if bounded_category is None or bounded_category in by_category:
                tracker.skip()
                continue
            by_category[bounded_category] = {
                "destinations": detail.destinations,
                "host_count": detail.host_count,
            }
        return {
            "count": summary.count,
            "host_count": summary.host_count,
            "by_category": by_category,
            "window_start": iso_instant(summary.window_start),
            "window_start_timestamp": summary.window_start,
        }

    def _build_blocked_inbound_attribute(
        self, tracker: _TruncationTracker
    ) -> dict[str, object] | None:
        """Return the bounded blocked-inbound summary, or ``None``."""
        summary = self.integration_manager.get_blocked_inbound_summary()
        if summary is None:
            return None
        regions = summary.top_regions
        if len(regions) > 5:
            tracker.skip()
        return {
            "count": summary.count,
            "region_count": summary.region_count,
            "top_regions": [
                {"region": tracker.bind(region.region), "count": region.count}
                for region in regions[:5]
            ],
            "window_start": iso_instant(summary.window_start),
            "window_start_timestamp": summary.window_start,
        }

    def _build_upnp_mappings_attribute(
        self, tracker: _TruncationTracker
    ) -> dict[str, object] | None:
        """Return the bounded UPnP mapping summary, or ``None``."""
        summary = self.integration_manager.get_upnp_summary()
        if summary is None:
            return None
        mappings, capped = cap_list(
            [
                {
                    "protocol": tracker.bind(mapping.protocol),
                    "public_port": mapping.public_port,
                    "private_ip": tracker.bind(mapping.private_ip),
                    "private_port": mapping.private_port,
                    "description": tracker.bind(mapping.description),
                }
                for mapping in summary.mappings
            ],
            20,
        )
        if capped:
            tracker.skip()
        return {
            "count": summary.count,
            "mappings": mappings,
        }


class FirewallaWanFailoverBinarySensor(FirewallaEntity, BinarySensorEntity):
    """Expose whether a failover box is running on its standby WAN.

    Only meaningful in failover mode: load balance has no primary to fail away
    from, so the entity is unavailable there rather than reporting an off that
    would read as "primary is healthy".

    The signal is the box's own top-level ``network`` block, which names the WAN
    it is routing through. It follows the configured primary normally and the
    standby once the primary has failed, so comparing it to ``viaIntf`` answers
    "are we failed over" without inferring anything from link flags.
    """

    # A failover is a degraded state worth noticing, not a fault.
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_translation_key = TRANS_KEY_ENTITY_BINARY_SENSOR_WAN_FAILOVER

    def __init__(self, entry: FirewallaConfigEntry) -> None:
        """Initialize the WAN failover binary sensor."""
        super().__init__(entry, entry.runtime_data.coordinator)
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id=_WAN_FAILOVER_OBJECT_ID,
            suffix=ENTITY_SUFFIX_BINARY_SENSOR,
        )

    @property
    def _routing(self) -> FirewallaWanRouting | None:
        """Return the box's multi-WAN mode, if it states one."""
        system_status = self.system_status
        return system_status.wan_routing if system_status is not None else None

    @property
    def available(self) -> bool:
        """Return whether the box is in a mode that can fail over."""
        routing = self._routing
        return (
            super().available
            and routing is not None
            and routing.mode == WAN_MODE_PRIMARY_STANDBY
        )

    @property
    def is_on(self) -> bool | None:
        """Return whether traffic is going through the standby."""
        routing = self._routing
        if routing is None or routing.mode != WAN_MODE_PRIMARY_STANDBY:
            return None
        active_interface = active_wan_interface_name(
            self.coordinator.last_init_payload or {}
        )
        if active_interface is None or routing.primary is None:
            return None
        return active_interface != routing.primary

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return the configured primary and the WAN actually in use."""
        routing = self._routing
        return {
            **self.build_state_attributes(TRANS_KEY_PURPOSE_WAN_FAILOVER),
            ATTR_WAN_FAILOVER_MODE: routing.mode if routing is not None else None,
            ATTR_WAN_FAILOVER_PRIMARY: (
                self._wan_label(routing.primary)
                if routing is not None and routing.primary is not None
                else None
            ),
            ATTR_WAN_FAILOVER_ACTIVE_WAN: self._wan_label(
                active_wan_interface_name(self.coordinator.last_init_payload or {})
            ),
        }

    def _wan_label(self, interface_name: str | None) -> str | None:
        """Return the WAN label for one interface, falling back to its name."""
        if interface_name is None:
            return None
        for wan in self.integration_manager.get_available_wans():
            if wan.interface_name == interface_name:
                return wan.name
        return interface_name


class FirewallaSsidBinarySensor(FirewallaEntity, BinarySensorEntity):
    """Expose one Firewalla AP7 SSID (wireless network) surface."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_translation_key = TRANS_KEY_ENTITY_BINARY_SENSOR_SSID

    def __init__(self, entry: FirewallaConfigEntry, profile_uuid: str) -> None:
        """Initialize one SSID binary sensor."""
        super().__init__(entry, entry.runtime_data.coordinator)
        self._profile_uuid = profile_uuid
        self._update_translation_placeholders()
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id=f"ssid_{profile_uuid}",
            suffix=ENTITY_SUFFIX_BINARY_SENSOR,
        )

    @property
    def _profile(self) -> FirewallaSsidProfile | None:
        """Return the current SSID profile view for this sensor."""
        return self.wireless_manager.resolve_ssid_profile(self._profile_uuid)

    def _update_translation_placeholders(self) -> None:
        """Refresh name placeholders from the latest SSID profile view."""
        profile = self._profile
        self._attr_translation_placeholders = {
            TRANS_PLACEHOLDER_SSID_KIND: _SSID_KIND_DISPLAY_NAME,
            TRANS_PLACEHOLDER_SSID_NAME: (
                profile.display_name if profile is not None else self._profile_uuid
            ),
        }
        self.__dict__.pop("name", None)

    def _handle_coordinator_update(self) -> None:
        """Refresh dynamic placeholders before writing updated state."""
        self._update_translation_placeholders()
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        """Return whether the SSID profile is present in the runtime payload."""
        return super().available and self._profile is not None

    @property
    def is_on(self) -> bool | None:
        """Return whether the SSID is enabled (not paused)."""
        profile = self._profile
        if profile is None:
            return None
        return not profile.paused

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return bounded SSID metadata and live traffic attributes."""
        profile = self._profile
        ssid = profile.ssid if profile is not None else None
        return {
            **self.build_state_attributes(TRANS_KEY_PURPOSE_SSID),
            ATTR_SSID_NAME: ssid,
            ATTR_SSID_BAND: (profile.band if profile is not None else None),
            ATTR_SSID_ENCRYPTION: (profile.encryption if profile is not None else None),
            ATTR_SSID_WPA3: (profile.wpa3 if profile is not None else None),
            ATTR_SSID_VLAN_ID: (profile.vlan if profile is not None else None),
            ATTR_SSID_INTERFACE: (profile.interface if profile is not None else None),
            ATTR_SSID_PAUSED: (profile.paused if profile is not None else None),
            ATTR_SSID_CLIENT_COUNT: (
                self.wireless_manager.get_ssid_client_count(ssid)
                if ssid is not None
                else None
            ),
            ATTR_SSID_TRANSMITTED_BYTES_2G: (
                self.wireless_manager.get_ssid_band_tx_bytes(ssid, "2g")
                if ssid is not None
                else None
            ),
            ATTR_SSID_TRANSMITTED_BYTES_5G: (
                self.wireless_manager.get_ssid_band_tx_bytes(ssid, "5g")
                if ssid is not None
                else None
            ),
            ATTR_SSID_TRANSMITTED_BYTES_6G: (
                self.wireless_manager.get_ssid_band_tx_bytes(ssid, "6g")
                if ssid is not None
                else None
            ),
            ATTR_SSID_RECEIVED_BYTES_2G: (
                self.wireless_manager.get_ssid_band_rx_bytes(ssid, "2g")
                if ssid is not None
                else None
            ),
            ATTR_SSID_RECEIVED_BYTES_5G: (
                self.wireless_manager.get_ssid_band_rx_bytes(ssid, "5g")
                if ssid is not None
                else None
            ),
            ATTR_SSID_RECEIVED_BYTES_6G: (
                self.wireless_manager.get_ssid_band_rx_bytes(ssid, "6g")
                if ssid is not None
                else None
            ),
        }


class FirewallaWatchedDeviceBinarySensor(FirewallaEntity, BinarySensorEntity):
    """Expose one selected watched-device connectivity surface."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_translation_key = TRANS_KEY_ENTITY_BINARY_SENSOR_WATCHED_DEVICE

    def __init__(self, entry: FirewallaConfigEntry, mac: str) -> None:
        """Initialize one watched-device binary sensor."""
        super().__init__(entry, entry.runtime_data.coordinator)
        self._mac = mac
        self._update_translation_placeholders()
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id=mac,
            suffix=ENTITY_SUFFIX_BINARY_SENSOR,
        )

    @property
    def _host(self) -> FirewallaHostRuntime | None:
        """Return the currently resolved watched host."""
        return self.host_manager.get_host(self._mac)

    def _update_translation_placeholders(self) -> None:
        """Refresh name placeholders from the latest watched-host view."""
        host = self._host
        self._attr_translation_placeholders = {
            "host_name": host.host_name if host is not None else self._mac
        }
        self.__dict__.pop("name", None)

    def _handle_coordinator_update(self) -> None:
        """Refresh dynamic placeholders before writing updated state."""
        self._update_translation_placeholders()
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        """Return whether the selected watched device is present in the runtime."""
        return super().available and self._host is not None

    @property
    def is_on(self) -> bool | None:
        """Return whether the watched device is currently online."""
        host = self._host
        if host is None:
            return None
        return self.host_manager.is_watched_device_online(host)

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return bounded watched-device metadata attributes."""
        host = self._host
        attributes: dict[str, object] = {
            **self.build_state_attributes(
                TRANS_KEY_PURPOSE_WATCHED_DEVICE_CONNECTIVITY
            ),
            **self.build_activity_basis_attributes(),
            ATTR_WATCHED_DEVICE_IP_ADDRESS: (
                host.ip_address if host is not None else None
            ),
            ATTR_WATCHED_DEVICE_HOST_NAME: (
                host.host_name if host is not None else None
            ),
            ATTR_WATCHED_DEVICE_DNS_HOSTNAME: (
                host.dns_hostname if host is not None else None
            ),
            ATTR_WATCHED_DEVICE_DNS_DOMAIN: (
                host.dns_domain if host is not None else None
            ),
            ATTR_WATCHED_DEVICE_DNS_FQDN: (host.dns_fqdn if host is not None else None),
            ATTR_WATCHED_DEVICE_HOST_DEVICE_TYPE: (
                host.host_device_type if host is not None else None
            ),
            ATTR_WATCHED_DEVICE_HOST_GROUP: (
                host.group_name if host is not None else None
            ),
            ATTR_WATCHED_DEVICE_NETWORK_NAME: (
                host.network_name if host is not None else None
            ),
            ATTR_WATCHED_DEVICE_CONNECTION_TYPE: (
                host.connection_type if host is not None else None
            ),
            ATTR_WATCHED_DEVICE_DOWNLOAD_USAGE: (
                host.download_bytes if host is not None else None
            ),
            ATTR_WATCHED_DEVICE_UPLOAD_USAGE: (
                host.upload_bytes if host is not None else None
            ),
            ATTR_WATCHED_DEVICE_LAST_ACTIVE: iso_instant(
                host.last_active if host is not None else None
            ),
            ATTR_WATCHED_DEVICE_LAST_ACTIVE_TIMESTAMP: (
                host.last_active if host is not None else None
            ),
            ATTR_WATCHED_DEVICE_MONITORING: (
                host.monitoring if host is not None else None
            ),
        }
        topology_connection = self._get_topology_connection()
        sta_connection = self._get_sta_connection()
        if topology_connection is not None:
            attributes[ATTR_WATCHED_DEVICE_TOPOLOGY_CONNECTION_TYPE] = (
                topology_connection.connection_type
            )
            if topology_connection.connection_type == "wireless":
                attributes[ATTR_WATCHED_DEVICE_WIFI_SSID] = topology_connection.ssid
                attributes[ATTR_WATCHED_DEVICE_WIFI_BAND] = topology_connection.band
                attributes[ATTR_WATCHED_DEVICE_WIFI_RSSI] = topology_connection.rssi
                attributes[ATTR_WATCHED_DEVICE_WIFI_AP] = topology_connection.ap_name
                if sta_connection is not None:
                    self._add_sta_detail_attributes(attributes, sta_connection)
        elif sta_connection is not None:
            attributes[ATTR_WATCHED_DEVICE_TOPOLOGY_CONNECTION_TYPE] = "wireless"
            attributes[ATTR_WATCHED_DEVICE_WIFI_SSID] = sta_connection.ssid
            attributes[ATTR_WATCHED_DEVICE_WIFI_BAND] = sta_connection.band
            attributes[ATTR_WATCHED_DEVICE_WIFI_RSSI] = sta_connection.rssi
            attributes[ATTR_WATCHED_DEVICE_WIFI_AP] = sta_connection.ap_name
            self._add_sta_detail_attributes(attributes, sta_connection)
        return attributes

    @staticmethod
    def _add_sta_detail_attributes(
        attributes: dict[str, object], sta_connection: FirewallaStaConnection
    ) -> None:
        """Populate extra Wi-Fi attributes provided by hosts[].staInfo."""
        attributes[ATTR_WATCHED_DEVICE_WIFI_CHANNEL] = sta_connection.channel
        attributes[ATTR_WATCHED_DEVICE_WIFI_SNR] = sta_connection.snr
        attributes[ATTR_WATCHED_DEVICE_WIFI_TX_RATE] = sta_connection.tx_rate
        attributes[ATTR_WATCHED_DEVICE_WIFI_RX_RATE] = sta_connection.rx_rate

    def _get_topology_connection(self) -> FirewallaWirelessConnection | None:
        """Return the topology connection info for this host, if any."""
        if self._host is None:
            return None
        for connection in self.wireless_manager.get_wireless_connections():
            if connection.mac == self._mac:
                return connection
        return None

    def _get_sta_connection(self) -> FirewallaStaConnection | None:
        """Return the staInfo Wi-Fi connection info for this host, if any."""
        if self._host is None:
            return None
        return self.wireless_manager.get_sta_connection(self._mac)
