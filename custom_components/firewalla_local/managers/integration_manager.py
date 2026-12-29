"""Integration-scoped orchestration for Firewalla Local."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import UTC, datetime, time, timedelta, tzinfo
from typing import TYPE_CHECKING, Final

from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_registry import (
    RegistryEntryDisabler,
    RegistryEntryHider,
)
from homeassistant.util import dt as dt_util

from ..api.exceptions import FirewallaApiError
from ..const import (
    CONF_LICENSE,
    DOMAIN,
    ENTITY_SUFFIX_BINARY_SENSOR,
    ENTITY_SUFFIX_DEVICE_TRACKER,
    ENTITY_SUFFIX_SENSOR,
    ENTITY_SUFFIX_SWITCH,
    LOGGER,
    MANUFACTURER,
    PLATFORM_BINARY_SENSOR,
    PLATFORM_DEVICE_TRACKER,
    PLATFORM_SENSOR,
    PLATFORM_SWITCH,
)
from ..helpers.device_registry import (
    async_get_entry_device,
    async_get_entry_device_by_connection,
    async_remove_entry_device,
    device_belongs_to_entry,
    find_other_device_with_connection,
    via_device_kwargs,
)
from ..models import (
    FirewallaApplianceIdentityInput,
    FirewallaApplianceRuntimeInput,
    FirewallaBlockedCategorySummary,
    FirewallaBlockedDestinationsSummary,
    FirewallaBlockedInboundSummary,
    FirewallaDiskUsageInput,
    FirewallaGroupRuntime,
    FirewallaHostRuntime,
    FirewallaInboundRegion,
    FirewallaInternetQualitySample,
    FirewallaNetwork,
    FirewallaNetworkHostRanking,
    FirewallaNetworkHostTotals,
    FirewallaNetworkKind,
    FirewallaNetworkMetricSample,
    FirewallaNetworkMetricSeries,
    FirewallaNetworkSegment,
    FirewallaNetworkSegmentView,
    FirewallaNetworkTopTalker,
    FirewallaNetworkUsageBucket,
    FirewallaNetworkUsageSummary,
    FirewallaNetworkUsageWindow,
    FirewallaRuleTemplate,
    FirewallaRuntimeSnapshot,
    FirewallaSpeedTestRecord,
    FirewallaSpeedTestResult,
    FirewallaSystemInfo,
    FirewallaSystemPortState,
    FirewallaSystemSettings,
    FirewallaSystemStatus,
    FirewallaUpnpMapping,
    FirewallaUpnpSummary,
    FirewallaUsageHistoryDeviceUsage,
    FirewallaUsageHistoryEntry,
    FirewallaUsageHistoryInterval,
    FirewallaUsageHistoryMetric,
    FirewallaUsageHistorySlot,
    FirewallaUsageHistoryTarget,
    FirewallaUsageHistoryView,
    FirewallaWanDataPlan,
    FirewallaWanDataUsage,
    FirewallaWanDataUsagePeriod,
    FirewallaWanDataUsageReport,
    FirewallaWanDataUsageRow,
    FirewallaWanDataUsageSample,
    FirewallaWanEvent,
    FirewallaWanEventFailure,
    FirewallaWanEventStatus,
    FirewallaWanInterface,
    FirewallaWanUsageSummary,
    FirewallaWeakPasswordSummary,
)
from ..utils.flow import (
    FlowHostActivity,
    extract_usage_window,
    flow_row_host_id,
    flow_row_metric_value,
    flow_row_remote_host,
    flow_row_remote_ip,
    host_traffic_sort_key,
    iter_flow_rows,
    metric_ranking_sort_key,
)
from ..utils.host_policy import (
    HOST_POLICY_ACL_KEY,
    HOST_POLICY_MONITOR_KEY,
    resolve_host_policy_emergency_access,
    resolve_host_policy_monitoring,
)
from ..utils.network import (
    active_wan_ipv4_address,
    build_network_inventory,
    primary_wan_interface_name,
    wan_routing,
)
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

if TYPE_CHECKING:
    from ..api import FirewallaApiClient
    from ..coordinator import FirewallaConfigEntry, FirewallaDataUpdateCoordinator
    from .wireless_manager import FirewallaAccessPoint

ORPHAN_POLICY_RETAIN_UNAVAILABLE_UNTIL_DESELECTED: Final = (
    "retain_unavailable_until_deselected"
)
_DEFAULT_BOX_NAME: Final = "Firewalla"
_RAW_MONTHLY_WAN_USAGE_KEY: Final = "monthlyDataUsageOnWans"
_RAW_WAN_DATA_PLAN_KEY: Final = "dataUsagePlan"
_RAW_WAN_PLAN_CONFS_KEY: Final = "wanConfs"
_RAW_WAN_PLAN_ENABLE_KEY: Final = "enable"
_RAW_WAN_PLAN_TOTAL_KEY: Final = "total"
_RAW_WAN_PLAN_RESET_DAY_KEY: Final = "date"
_RAW_DOH_CONFIG_KEY: Final = "dohConfig"
_RAW_DOH_SELECTED_SERVERS_KEY: Final = "selectedServers"
_RAW_DOH_KILL_SWITCH_KEY: Final = "killSwitch"
_RAW_SAFE_SEARCH_CONFIG_KEY: Final = "safeSearchConfig"
_RAW_SAFE_SEARCH_ON_VALUE: Final = "on"
_RAW_SAFE_SEARCH_OFF_VALUE: Final = "off"
_RAW_REMOTE_SUPPORT_KEY: Final = "remoteSupport"
_RAW_RELEASE_TYPE_KEY: Final = "releaseType"
_RAW_NO_AUTO_UPGRADE_KEY: Final = "no_auto_upgrade"
_RAW_WEAK_PASSWORD_SCAN_KEY: Final = "weakPasswordScanResult"
_RAW_LAST_COMPLETED_SCAN_TS_KEY: Final = "lastCompletedScanTs"
_RAW_RECENT_BLOCK_STATS_KEY: Final = "recentBlockStatsAggr"
_RAW_DAILY_INBOUND_BLOCK_STATS_KEY: Final = "dailyInboundBlockStats"
_RAW_SCAN_KEY: Final = "scan"
_RAW_UPNP_KEY: Final = "upnp"

#: Cache-miss sentinel for refresh-scoped WAN derivations. It distinguishes
#: "nothing cached yet" from a cached empty result, so even ``None`` and
#: ``{}`` payloads cache cleanly and invalidate on a new payload identity.
_UNSET: Final = object()

#: Refresh-scoped security summaries: weak passwords, last scan instant,
#: blocked destinations, blocked inbound and UPnP, in getter order.
_SecuritySummaries = tuple[
    FirewallaWeakPasswordSummary | None,
    float | None,
    FirewallaBlockedDestinationsSummary | None,
    FirewallaBlockedInboundSummary | None,
    FirewallaUpnpSummary | None,
]
_RAW_WAN_INTERFACE_NAME_KEY: Final = "wan_intf_name"
_RAW_WAN_INTERFACE_UUID_KEY: Final = "wan_intf_uuid"
_WEEK_START_MONDAY: Final = 0
_TOP_TALKER_LIMIT: Final = 5
_SUPPORTED_WAN_EVENT_STATE_FAMILIES: Final = frozenset(
    {"wan_state", "overall_wan_state", "dualwan_state", "dns"}
)
_SUPPORTED_WAN_EVENT_ACTION_FAMILIES: Final = frozenset(
    {
        "ping_RTT",
        "ping_lossrate",
        "dns_RTT",
        "dns_lossrate",
        "http_RTT",
        "http_lossrate",
        "system_reboot",
    }
)

# The app's WAN events view reads **fourteen** filters, taken from its own decoded
# request. An earlier revision of this constant carried only the three link-state
# entries and a comment claiming it was "this exact filter set"; it was not, and
# the effect was that every quality event -- latency and packet-loss faults, which
# is what "why did my internet drop" mostly means -- was excluded before the box
# ever answered. Measured: with these filters a 30-day window returns the
# 2026-09-30 ping_RTT event; with the three-entry set it returns nothing.
#
# `event_type` and `sub_type` are the **filter** names. The matching field on a
# returned event is `state_type` for state events and `action_type` for action
# events, which the normalizer already reads. The box ignores an unknown filter
# silently, so a stale entry here degrades to "fewer results" rather than an
# error -- which is why the set is now transcribed from the capture rather than
# inferred.
_WAN_EVENT_QUALITY_FILTERS: Final = (
    {"event_type": "action", "sub_type": "ping_RTT"},
    {"event_type": "action", "sub_type": "ping_lossrate"},
    {"event_type": "action", "sub_type": "dns_RTT"},
    {"event_type": "action", "sub_type": "dns_lossrate"},
    {"event_type": "action", "sub_type": "http_RTT"},
    {"event_type": "action", "sub_type": "http_lossrate"},
)
_WAN_EVENT_LINK_STATE_FILTERS: Final = (
    {"event_type": "action", "sub_type": "system_reboot"},
    {"event_type": "state", "sub_type": "dualwan_state"},
    {"event_type": "state", "sub_type": "ethernet_state"},
    {"event_type": "state", "sub_type": "wan_state"},
    {"event_type": "state", "sub_type": "overall_wan_state"},
    {"event_type": "state", "sub_type": "ap_ethernet_state"},
    {"event_type": "state", "sub_type": "ap_ethernet_speed_change"},
    {"event_type": "action", "sub_type": "wpa_connection"},
)
_WAN_EVENT_DNS_FILTER: Final[dict[str, str]] = {
    "event_type": "state",
    "sub_type": "dns",
}
_WAN_EVENT_DEFAULT_WINDOW_DAYS: Final = 7
_SYSTEM_STATUS_PRIMARY_DISK_MOUNTS: Final = (
    "/",
    "/boot",
    "/boot/efi",
    "/var/lib/docker",
    "/log",
    "/data",
)
_TRACKED_CLIENT_DEVICE_MODEL: Final = "Tracked client"
_TRACKED_CLIENT_DEVICE_NAME_PREFIX: Final = "Client"
_UBUNTU_DIST_RELEASES: Final = {
    "xenial": ("16.04 LTS", "Xenial Xerus"),
    "bionic": ("18.04 LTS", "Bionic Beaver"),
    "focal": ("20.04 LTS", "Focal Fossa"),
    "jammy": ("22.04 LTS", "Jammy Jellyfish"),
    "noble": ("24.04 LTS", "Noble Numbat"),
}


def _interface_port_number(interface_name: str | None) -> int:
    """Return the trailing port number of an interface name for ordering.

    ``eth0`` -> 0, ``eth1`` -> 1, ``bond0.10`` -> 10. Interfaces without a
    trailing number sort last so named WANs (e.g. ``tun_fwvpn``) do not
    displace physical ports.
    """
    if interface_name is None:
        return _MAX_INTERFACE_PORT
    match = re.search(r"(\d+)$", interface_name)
    if match is None:
        return _MAX_INTERFACE_PORT
    return int(match.group(1))


_MAX_INTERFACE_PORT: Final = 1 << 30
_MAC_RE: Final = re.compile(r"^[0-9a-f]{2}(?::[0-9a-f]{2}){5}$")


def _valid_formatted_mac(value: str | None) -> str | None:
    """Return a formatted lowercase MAC address if valid, else None."""
    if not value:
        return None
    formatted = dr.format_mac(value.strip())
    if _MAC_RE.fullmatch(formatted):
        return formatted
    return None


class FirewallaIntegrationManager(FirewallaBaseManager):
    """Own shared entry-scoped lifecycle and appliance behavior."""

    ORPHAN_POLICY: Final = ORPHAN_POLICY_RETAIN_UNAVAILABLE_UNTIL_DESELECTED

    def __init__(
        self,
        coordinator: FirewallaDataUpdateCoordinator,
        entry: FirewallaConfigEntry,
        client: FirewallaApiClient,
    ) -> None:
        """Initialize the integration manager."""
        super().__init__(coordinator, entry, client)
        self._system_info: FirewallaSystemInfo | None = None
        self._system_status: FirewallaSystemStatus | None = None
        self._latest_speed_test: FirewallaSpeedTestResult | None = None
        self._network_usage_by_uuid: dict[str, FirewallaNetworkUsageSummary] = {}
        self._top_talkers_by_uuid: dict[str, tuple[FirewallaNetworkTopTalker, ...]] = {}
        self._internet_quality_samples: tuple[FirewallaInternetQualitySample, ...] = ()
        self._network_names_by_uuid: dict[str, str] | None = None
        self._network_names_cache_data: FirewallaRuntimeSnapshot | None = None
        self._booted_at: datetime | None = None
        self._pre_refresh_booted_at: datetime | None = None
        self._refresh_uptime_seconds: int | None = None
        # Refresh-scoped derived indexes (D1). Both caches key on object
        # identity — the coordinator assigns a fresh init payload per
        # refresh and the host tuple is replaced on every refresh and
        # optimistic update — so direct unit tests that assign a new
        # payload still see fresh values while repeated entity reads
        # perform zero extra lookups. Strong references are held so an
        # unrelated object can never reuse an identity out from under us.
        self._available_wans: tuple[FirewallaWanInterface, ...] | None = None
        self._available_wans_payload: object = None
        self._wan_name_index: dict[str, str] | None = None
        self._wan_name_index_payload: object = _UNSET
        self._wan_data_plans: tuple[FirewallaWanDataPlan, ...] | None = None
        self._wan_data_plans_payload: object = _UNSET
        self._security_cache: _SecuritySummaries | None = None
        self._security_cache_payload: object = None
        self._security_cache_hosts: tuple[FirewallaHostRuntime, ...] | None = None
        self._logged_skipped_macs: set[tuple[str, str]] = set()

    def handle_refresh(self, snapshot: FirewallaRuntimeSnapshot) -> None:
        """Shape manager-owned appliance views from one refresh snapshot."""
        self._system_info = self._build_system_info(snapshot.appliance_identity)
        self._system_status = self._build_system_status(snapshot.appliance_runtime)
        self._latest_speed_test = self._build_latest_speed_test(snapshot.speed_tests)
        self._top_talkers_by_uuid = self._build_network_top_talkers(snapshot)
        if (
            host_manager := getattr(self.coordinator, "host_manager", None)
        ) is not None:
            self.async_reconcile_tracked_client_devices(
                host_manager.configured_device_tracker_macs,
                snapshot.hosts,
            )

    @property
    def system_info(self) -> FirewallaSystemInfo:
        """Return the current shaped appliance identity view."""
        if self._system_info is None:
            self._system_info = self._build_system_info(
                self.coordinator.data.appliance_identity
            )
        return self._system_info

    @property
    def system_status(self) -> FirewallaSystemStatus | None:
        """Return the current shaped appliance status view."""
        if self._system_status is None and self.coordinator.data is not None:
            self._system_status = self._build_system_status(
                self.coordinator.data.appliance_runtime
            )
        return self._system_status

    @property
    def latest_speed_test(self) -> FirewallaSpeedTestResult | None:
        """Return the latest successful shaped speed-test view."""
        if self._latest_speed_test is None and self.coordinator.data is not None:
            self._latest_speed_test = self._build_latest_speed_test(
                self.coordinator.data.speed_tests
            )
        return self._latest_speed_test

    def get_available_wans(self) -> tuple[FirewallaWanInterface, ...]:
        """Return the available WAN interfaces discovered in the runtime payload.

        The inventory parses once per init payload: repeated reads within
        one refresh return the cached index without rebuilding it.
        """
        payload = self.coordinator.last_init_payload or {}
        if self._available_wans is not None and self._available_wans_payload is payload:
            return self._available_wans
        wans = tuple(
            sorted(
                (
                    FirewallaWanInterface(
                        uuid=network.uuid,
                        name=network.name,
                        interface_name=network.interface_name,
                    )
                    for network in self.get_networks()
                    if network.kind is FirewallaNetworkKind.WAN
                ),
                key=lambda wan: (wan.name.casefold(), wan.uuid),
            )
        )
        self._available_wans_payload = payload
        self._available_wans = wans
        return wans

    def get_networks(self) -> tuple[FirewallaNetwork, ...]:
        """Return the unified network identities discovered in the runtime payload."""
        payload = self.coordinator.last_init_payload or {}
        return tuple(
            self._with_usage(network) for network in self._collect_networks(payload)
        )

    def get_network_names_by_uuid(self) -> Mapping[str, str]:
        """Return a per-refresh mapping of network UUID to display name.

        Built from the runtime payload rather than the Network entities, so
        VLAN names resolve even when Network entities are disabled.
        """
        current_data = self.coordinator.data
        if (
            self._network_names_by_uuid is not None
            and current_data is not None
            and current_data is self._network_names_cache_data
        ):
            return self._network_names_by_uuid
        names = {network.uuid: network.name for network in self.get_networks()}
        if current_data is not None:
            self._network_names_by_uuid = names
            self._network_names_cache_data = current_data
        return names

    def _build_wan_name_index(self) -> dict[str, str]:
        """Build the WAN UUID-to-name index from the current inventory."""
        return {wan.uuid: wan.name for wan in self.get_available_wans()}

    def _get_wan_name_index(self) -> Mapping[str, str]:
        """Return the refresh-scoped WAN UUID-to-name index, building it once.

        The index keys on the init payload identity, so repeated entity reads
        within one refresh share a single dict while a new payload rebuilds.
        """
        payload = self.coordinator.last_init_payload
        if self._wan_name_index_payload is payload and self._wan_name_index is not None:
            return self._wan_name_index
        index = self._build_wan_name_index()
        self._wan_name_index_payload = payload
        self._wan_name_index = index
        return index

    def get_speed_tests(
        self,
        *,
        wan_uuid: str | None = None,
        limit: int | None = None,
    ) -> tuple[FirewallaSpeedTestResult, ...]:
        """Return shaped speed-test results from the coordinator snapshot."""
        if self.coordinator.data is None:
            return ()

        return self._build_speed_tests(
            self.coordinator.data.speed_tests,
            wan_uuid=wan_uuid,
            limit=limit,
        )

    def get_internet_quality_samples(
        self,
        *,
        wan_uuid: str | None = None,
        limit: int | None = None,
    ) -> tuple[FirewallaInternetQualitySample, ...]:
        """Return shaped internet-quality samples from the manager cache."""
        return self._build_internet_quality_samples(
            self._internet_quality_samples,
            wan_uuid=wan_uuid,
            limit=limit,
        )

    def get_groups(self) -> tuple[FirewallaGroupRuntime, ...]:
        """Return normalized group inventory from the current snapshot."""
        if self.coordinator.data is None:
            return ()
        return self.coordinator.data.groups

    def get_available_networks(self) -> tuple[FirewallaNetworkSegment, ...]:
        """Return the available network segments discovered in runtime metadata."""
        return tuple(
            sorted(
                (
                    FirewallaNetworkSegment(uuid=network.uuid, name=network.name)
                    for network in self.get_networks()
                    if network.kind
                    in (FirewallaNetworkKind.LAN, FirewallaNetworkKind.VLAN)
                ),
                key=lambda network: (network.name.casefold(), network.uuid),
            )
        )

    async def async_run_internet_speed_test(self, wan_uuid: str) -> dict[str, object]:
        """Start one internet speed test for the requested WAN interface."""
        return await self.client.async_run_internet_speed_test(wan_uuid)

    async def async_wake_host(self, host_mac: str) -> dict[str, object]:
        """Send one Wake-on-LAN command to the requested host."""
        return await self.client.async_wake_host(host_mac)

    async def async_delete_host(self, host_mac: str) -> dict[str, object]:
        """Delete one MAC-identified host from the Firewalla inventory."""
        await self.client.async_delete_host(host_mac)
        self._apply_optimistic_host(host_mac, removed=True)
        return {"deleted": host_mac}

    async def async_set_host_policy(
        self, host_mac: str, policy_value: dict[str, object]
    ) -> dict[str, object]:
        """Write one host-scoped policy payload to the requested host."""
        result = await self.client.async_set_host_policy(host_mac, policy_value)
        self._apply_optimistic_host_policy(host_mac, policy_value)
        if HOST_POLICY_MONITOR_KEY in policy_value:
            # Monitoring is the one host policy key the normalized snapshot carries,
            # so the write has to land there as well for entities to follow it.
            monitoring = resolve_host_policy_monitoring(policy_value)
            self._apply_optimistic_host(
                host_mac,
                transform=lambda host: replace(host, monitoring=monitoring),
            )
        if HOST_POLICY_ACL_KEY in policy_value:
            # Emergency Access is carried on the snapshot too (acl false = on).
            emergency_access, until = resolve_host_policy_emergency_access(policy_value)
            self._apply_optimistic_host(
                host_mac,
                transform=lambda host: replace(
                    host,
                    emergency_access=emergency_access,
                    emergency_access_until=until,
                ),
            )
        return result

    async def async_set_host_name(
        self,
        host_mac: str,
        host_name: str,
    ) -> dict[str, object]:
        """Write one host-scoped custom name to the requested host."""
        result = await self.client.async_set_host_name(host_mac, host_name)
        self._apply_optimistic_host(
            host_mac, transform=lambda host: replace(host, host_name=host_name)
        )
        return result

    async def async_set_host_dns_hostname(
        self,
        host_mac: str,
        dns_hostname: str,
    ) -> dict[str, object]:
        """Write one host-scoped DNS hostname override to the requested host."""
        result = await self.client.async_set_host_dns_hostname(host_mac, dns_hostname)
        # The box derives the FQDN from the override, so leaving the old one beside
        # the new hostname would publish a pair that never coexisted.
        domain = self._host_dns_domain(host_mac)
        fqdn = f"{dns_hostname}.{domain}" if domain else dns_hostname
        self._apply_optimistic_host(
            host_mac,
            transform=lambda host: replace(
                host, dns_hostname=dns_hostname, dns_fqdn=fqdn
            ),
        )
        return result

    async def async_set_host_device_type(
        self,
        host_mac: str,
        device_type: str,
    ) -> dict[str, object]:
        """Write one host device type through the feedback path."""
        result = await self.client.async_set_host_device_type(host_mac, device_type)
        self._apply_optimistic_host(
            host_mac,
            transform=lambda host: replace(host, host_device_type=device_type),
        )
        return result

    def _apply_optimistic_host(
        self,
        host_mac: str,
        *,
        transform: Callable[[FirewallaHostRuntime], FirewallaHostRuntime] | None = None,
        removed: bool = False,
    ) -> None:
        """Publish one successful host write to the host manager's snapshot.

        The manager owns the inventory, so the update goes through it rather than
        rebuilding hosts here — and it keeps the host index and the snapshot in step,
        which a mutation applied to only one of them did not.
        """
        host_manager = getattr(self.coordinator, "host_manager", None)
        if host_manager is None:
            return
        host_manager.apply_optimistic_host_update(
            host_mac, transform=transform, removed=removed
        )

    def _apply_optimistic_host_policy(
        self, host_mac: str, policy_value: dict[str, object]
    ) -> None:
        """Publish one successful host policy write to the cached raw payload."""
        host_manager = getattr(self.coordinator, "host_manager", None)
        if host_manager is None:
            return
        host_manager.apply_optimistic_host_policy(host_mac, policy_value)

    def _host_dns_domain(self, host_mac: str) -> str | None:
        """Return one host's DNS domain, for deriving its optimistic FQDN."""
        host_manager = getattr(self.coordinator, "host_manager", None)
        if host_manager is None:
            return None
        host = host_manager.get_host(host_mac)
        return host.dns_domain if host is not None else None

    async def async_get_usage_history(
        self,
        *,
        target: FirewallaUsageHistoryTarget,
        begin_timestamp: int,
        end_timestamp: int,
        granularity: str,
        include_intervals: bool,
        app_ids: tuple[str, ...] | None,
    ) -> FirewallaUsageHistoryView:
        """Return one normalized usage-history response for the resolved target."""
        raw_payload = await self.client.async_get_usage_history_payload(
            scope_type=target.request_scope_type,
            target=target.target_id,
            begin_timestamp=begin_timestamp,
            end_timestamp=end_timestamp,
            granularity=granularity,
            app_ids=app_ids,
        )
        return self._build_usage_history_view(
            raw_payload,
            target=target,
            begin_timestamp=begin_timestamp,
            end_timestamp=end_timestamp,
            granularity=granularity,
            include_intervals=include_intervals,
            app_ids=app_ids,
        )

    def get_current_wan_usage_summaries(
        self,
        *,
        wan_uuid: str | None = None,
    ) -> tuple[FirewallaWanUsageSummary, ...]:
        """Return current WAN usage totals from the coordinator payload."""
        raw_usage = (self.coordinator.last_init_payload or {}).get(
            _RAW_MONTHLY_WAN_USAGE_KEY
        )
        return self._build_current_wan_usage_summaries(raw_usage, wan_uuid=wan_uuid)

    def get_wan_data_plans(
        self,
        *,
        wan_uuid: str | None = None,
    ) -> tuple[FirewallaWanDataPlan, ...]:
        """Return enabled data plans with a positive total, by UUID join key.

        The full plan tuple builds once per init payload; a UUID filter
        selects from the cached tuple without rebuilding it.
        """
        payload = self.coordinator.last_init_payload
        if self._wan_data_plans_payload is not payload or self._wan_data_plans is None:
            raw_plan = (payload or {}).get(_RAW_WAN_DATA_PLAN_KEY)
            self._wan_data_plans = self._build_wan_data_plans(raw_plan)
            self._wan_data_plans_payload = payload
        plans = self._wan_data_plans
        if wan_uuid is None:
            return plans
        return tuple(plan for plan in plans if plan.wan_uuid == wan_uuid)

    def _build_wan_data_plans(
        self,
        raw_plan: object,
    ) -> tuple[FirewallaWanDataPlan, ...]:
        """Build normalized data plans from the raw ``dataUsagePlan`` branch."""
        if not isinstance(raw_plan, Mapping):
            return ()
        raw_confs = raw_plan.get(_RAW_WAN_PLAN_CONFS_KEY)
        if not isinstance(raw_confs, Mapping):
            return ()

        wan_name_by_uuid = self._get_wan_name_index()
        plans: list[FirewallaWanDataPlan] = []
        for raw_plan_uuid, raw_conf in raw_confs.items():
            if not isinstance(raw_plan_uuid, str) or not raw_plan_uuid:
                continue
            if not isinstance(raw_conf, Mapping):
                continue
            if normalized_bool(raw_conf.get(_RAW_WAN_PLAN_ENABLE_KEY)) is not True:
                continue
            # Integral only: a fractional total would truncate into a wrong
            # cap, so the plan is dropped instead of rounded.
            total_bytes = normalized_integral_int(raw_conf.get(_RAW_WAN_PLAN_TOTAL_KEY))
            if total_bytes is None or total_bytes <= 0:
                continue
            reset_day = normalized_integral_int(
                raw_conf.get(_RAW_WAN_PLAN_RESET_DAY_KEY)
            )
            if reset_day is not None and not 1 <= reset_day <= 31:
                reset_day = None
            plans.append(
                FirewallaWanDataPlan(
                    wan_uuid=raw_plan_uuid,
                    wan_name=wan_name_by_uuid.get(raw_plan_uuid, raw_plan_uuid),
                    total_bytes=total_bytes,
                    reset_day=reset_day,
                )
            )

        return tuple(
            sorted(
                plans,
                key=lambda plan: (
                    (plan.wan_name or "").casefold(),
                    plan.wan_uuid,
                ),
            )
        )

    def get_system_settings(self) -> FirewallaSystemSettings:
        """Return normalized box-wide settings from the coordinator payload."""
        payload = self.coordinator.last_init_payload or {}
        raw_doh_config = payload.get(_RAW_DOH_CONFIG_KEY)
        raw_kill_switch = (
            raw_doh_config.get(_RAW_DOH_KILL_SWITCH_KEY)
            if isinstance(raw_doh_config, Mapping)
            else None
        )
        return FirewallaSystemSettings(
            doh_servers=self._build_doh_servers(raw_doh_config),
            doh_kill_switch=self._optional_bool(raw_kill_switch),
            safe_search=self._build_safe_search(
                payload.get(_RAW_SAFE_SEARCH_CONFIG_KEY)
            ),
            remote_support=self._optional_bool(payload.get(_RAW_REMOTE_SUPPORT_KEY)),
            release_type=self._optional_string(payload.get(_RAW_RELEASE_TYPE_KEY)),
            auto_upgrade=self._build_auto_upgrade(
                payload.get(_RAW_NO_AUTO_UPGRADE_KEY)
            ),
        )

    @staticmethod
    def _build_doh_servers(raw_doh_config: object) -> tuple[str, ...] | None:
        """Return selected DoH servers, or ``None`` when the branch is absent."""
        if not isinstance(raw_doh_config, Mapping):
            return None
        raw_servers = raw_doh_config.get(_RAW_DOH_SELECTED_SERVERS_KEY)
        if not isinstance(raw_servers, list):
            return None
        return tuple(
            server
            for raw_server in raw_servers
            if (server := normalized_string(raw_server)) is not None
        )

    @staticmethod
    def _build_safe_search(raw_config: object) -> dict[str, bool] | None:
        """Return per-engine safe-search flags, or ``None`` when unusable."""
        if not isinstance(raw_config, Mapping):
            return None
        parsed: dict[str, bool] = {}
        for raw_engine, raw_value in raw_config.items():
            engine = normalized_string(raw_engine)
            if engine is None:
                continue
            if isinstance(raw_value, bool):
                parsed[engine] = raw_value
                continue
            if isinstance(raw_value, str):
                lowered = raw_value.strip().casefold()
                if lowered == _RAW_SAFE_SEARCH_ON_VALUE:
                    parsed[engine] = True
                elif lowered == _RAW_SAFE_SEARCH_OFF_VALUE:
                    parsed[engine] = False
        if parsed or not raw_config:
            return parsed
        return None

    @staticmethod
    def _build_auto_upgrade(raw_no_auto_upgrade: object) -> bool | None:
        """Return whether the box may auto-upgrade, inverse of the raw flag."""
        no_auto_upgrade = normalized_bool(raw_no_auto_upgrade)
        if no_auto_upgrade is None:
            return None
        return not no_auto_upgrade

    def get_weak_password_summary(self) -> FirewallaWeakPasswordSummary | None:
        """Return the newest complete weak-password scan summary."""
        weak, _, _, _, _ = self._security_summaries()
        return weak

    def get_last_weak_password_scan_at(self) -> float | None:
        """Return the last completed weak-password scan as epoch seconds."""
        _, last_scan_at, _, _, _ = self._security_summaries()
        return last_scan_at

    def get_blocked_destinations_summary(
        self,
    ) -> FirewallaBlockedDestinationsSummary | None:
        """Return the newest-window blocked-destination summary."""
        _, _, destinations, _, _ = self._security_summaries()
        return destinations

    def get_blocked_inbound_summary(
        self,
    ) -> FirewallaBlockedInboundSummary | None:
        """Return the newest-window blocked-inbound summary."""
        _, _, _, inbound, _ = self._security_summaries()
        return inbound

    def get_upnp_summary(self) -> FirewallaUpnpSummary | None:
        """Return the enabled UPnP mapping summary from ``scan.upnp``."""
        _, _, _, _, upnp = self._security_summaries()
        return upnp

    def _security_summaries(self) -> _SecuritySummaries:
        """Return the refresh-scoped security summaries, building them once.

        All five summaries build together on the first read per refresh and
        share one host-MAC/IP lookup: repeated entity reads within the
        refresh return the cached tuple without rebuilding anything. The
        cache keys on the init payload and host-tuple identities, so a new
        payload or host inventory (including optimistic updates, which
        replace the tuple) rebuilds on the next read.
        """
        payload = self.coordinator.last_init_payload or {}
        host_manager = getattr(self.coordinator, "host_manager", None)
        hosts = host_manager.get_hosts() if host_manager is not None else None
        if (
            self._security_cache is not None
            and self._security_cache_payload is payload
            and self._security_cache_hosts is hosts
        ):
            return self._security_cache
        summaries: _SecuritySummaries = (
            self._build_weak_password_summary(),
            self._build_last_weak_password_scan_at(),
            self._build_blocked_destinations_summary(),
            self._build_blocked_inbound_summary(),
            self._build_upnp_summary(),
        )
        self._security_cache_payload = payload
        self._security_cache_hosts = hosts
        self._security_cache = summaries
        return summaries

    def _build_weak_password_summary(
        self,
    ) -> FirewallaWeakPasswordSummary | None:
        """Build the newest complete weak-password scan summary.

        Finding contents are never inspected: a result row with a nonempty
        ``result`` list counts as weak and only its host label is kept.
        """
        raw_scan = (self.coordinator.last_init_payload or {}).get(
            _RAW_WEAK_PASSWORD_SCAN_KEY
        )
        if not isinstance(raw_scan, Mapping):
            return None
        raw_tasks = raw_scan.get("tasks")
        if not isinstance(raw_tasks, Mapping):
            return None

        completed_tasks: list[tuple[float, str, Mapping[str, object]]] = []
        for task_id, task in raw_tasks.items():
            if not isinstance(task, Mapping):
                continue
            if normalized_string(task.get("state")) != "complete":
                continue
            ets = self._representable_epoch_seconds(task.get("ets"))
            ts = self._representable_epoch_seconds(task.get("ts"))
            sort_epoch = ets if ets is not None else (ts if ts is not None else 0.0)
            completed_tasks.append((sort_epoch, str(task_id), task))
        if not completed_tasks:
            return None
        _, _, newest_task = max(completed_tasks, key=lambda item: (item[0], item[1]))

        raw_results = newest_task.get("results")
        if not isinstance(raw_results, list):
            return None

        host_manager = getattr(self.coordinator, "host_manager", None)
        host_name_by_ip: dict[str, str] = {}
        if host_manager is not None:
            for host in host_manager.get_hosts():
                if host.ip_address:
                    host_name_by_ip.setdefault(
                        host.ip_address, host.host_name or host.mac
                    )

        hosts_scanned = 0
        weak_count = 0
        weak_hosts: list[str] = []
        for result_entry in raw_results:
            if not isinstance(result_entry, Mapping):
                continue
            hosts_scanned += 1
            raw_findings = result_entry.get("result")
            if not isinstance(raw_findings, list) or not raw_findings:
                continue
            weak_count += 1
            raw_host = normalized_string(result_entry.get("host"))
            if raw_host is None:
                continue
            resolved_name: str | None = None
            if host_manager is not None:
                matched_host = host_manager.get_host(raw_host)
                if matched_host is not None:
                    resolved_name = matched_host.host_name or matched_host.mac
                else:
                    resolved_name = host_name_by_ip.get(raw_host)
            weak_hosts.append(resolved_name or raw_host)

        return FirewallaWeakPasswordSummary(
            count=weak_count,
            hosts_scanned=hosts_scanned,
            weak_hosts=tuple(weak_hosts),
        )

    def _build_last_weak_password_scan_at(self) -> float | None:
        """Build the last completed weak-password scan as epoch seconds."""
        raw_scan = (self.coordinator.last_init_payload or {}).get(
            _RAW_WEAK_PASSWORD_SCAN_KEY
        )
        if not isinstance(raw_scan, Mapping):
            return None
        return self._representable_epoch_seconds(
            raw_scan.get(_RAW_LAST_COMPLETED_SCAN_TS_KEY)
        )

    @staticmethod
    def _representable_epoch_seconds(value: object) -> float | None:
        """Return normalized epoch seconds only if they form a real instant.

        Out-of-range values (``10**18`` and the like) parse numerically but
        raise ``ValueError``/``OverflowError``/``OSError`` in
        ``datetime.fromtimestamp`` during attribute construction, so they
        read as absent instead of crashing the read.
        """
        epoch = normalized_epoch_seconds(value)
        if epoch is None:
            return None
        try:
            datetime.fromtimestamp(epoch, tz=UTC)
        except (ValueError, OverflowError, OSError):
            return None
        return epoch

    @staticmethod
    def _select_newest_epoch_entry(
        raw_entries: object,
    ) -> tuple[float, Mapping[str, object]] | None:
        """Return ``(ts_seconds, entry)`` for the newest mapping in a list."""
        if not isinstance(raw_entries, list):
            return None
        candidates: list[tuple[float, int, Mapping[str, object]]] = []
        for idx, raw_entry in enumerate(raw_entries):
            if not isinstance(raw_entry, Mapping):
                continue
            ts = FirewallaIntegrationManager._representable_epoch_seconds(
                raw_entry.get("ts")
            )
            if ts is None:
                continue
            candidates.append((ts, idx, raw_entry))
        if not candidates:
            return None
        newest_ts, _, newest_entry = max(
            candidates, key=lambda item: (item[0], item[1])
        )
        return newest_ts, newest_entry

    def _build_blocked_destinations_summary(
        self,
    ) -> FirewallaBlockedDestinationsSummary | None:
        """Build the newest-window blocked-destination summary."""
        raw_entries = (self.coordinator.last_init_payload or {}).get(
            _RAW_RECENT_BLOCK_STATS_KEY
        )
        newest = self._select_newest_epoch_entry(raw_entries)
        if newest is None:
            return None
        newest_ts, newest_entry = newest

        raw_stats = newest_entry.get("blockStats")
        if not isinstance(raw_stats, list):
            return None

        # Integral counters only: a fractional input would be truncated into
        # a wrong count, so it reads as absent instead. An empty window is a
        # measured zero, but a nonempty window with no valid destination
        # counter is unknown rather than zero.
        saw_valid_destinations = False
        total_destinations = 0
        max_host_count: int | None = 0 if not raw_stats else None
        by_category: dict[str, FirewallaBlockedCategorySummary] = {}
        for stat in raw_stats:
            if not isinstance(stat, Mapping):
                continue
            dest_cnt = normalized_integral_int(stat.get("destCnt"))
            valid_dest = dest_cnt if dest_cnt is not None and dest_cnt >= 0 else None
            if valid_dest is not None:
                saw_valid_destinations = True
                total_destinations += valid_dest
            dev_cnt = normalized_integral_int(stat.get("deviceCnt"))
            valid_hosts = dev_cnt if dev_cnt is not None and dev_cnt >= 0 else None
            if valid_hosts is not None:
                max_host_count = (
                    valid_hosts
                    if max_host_count is None
                    else max(max_host_count, valid_hosts)
                )
            category_key = normalized_string(stat.get("key"))
            if category_key is None:
                continue
            existing = by_category.get(category_key)
            if existing is None:
                by_category[category_key] = FirewallaBlockedCategorySummary(
                    destinations=valid_dest,
                    host_count=valid_hosts,
                )
            else:
                merged_destinations = existing.destinations
                if valid_dest is not None:
                    merged_destinations = (
                        valid_dest
                        if merged_destinations is None
                        else merged_destinations + valid_dest
                    )
                merged_hosts = existing.host_count
                if valid_hosts is not None:
                    merged_hosts = (
                        valid_hosts
                        if merged_hosts is None
                        else max(merged_hosts, valid_hosts)
                    )
                by_category[category_key] = FirewallaBlockedCategorySummary(
                    destinations=merged_destinations,
                    host_count=merged_hosts,
                )

        count = (
            total_destinations if (not raw_stats or saw_valid_destinations) else None
        )
        return FirewallaBlockedDestinationsSummary(
            count=count,
            host_count=max_host_count,
            by_category=by_category,
            window_start=newest_ts,
        )

    def _build_blocked_inbound_summary(
        self,
    ) -> FirewallaBlockedInboundSummary | None:
        """Build the newest-window blocked-inbound summary."""
        raw_entries = (self.coordinator.last_init_payload or {}).get(
            _RAW_DAILY_INBOUND_BLOCK_STATS_KEY
        )
        newest = self._select_newest_epoch_entry(raw_entries)
        if newest is None:
            return None
        newest_ts, newest_entry = newest

        raw_records = newest_entry.get("records")
        if not isinstance(raw_records, list):
            return None

        saw_valid_counts = False
        total_count = 0
        counts_by_region: dict[str, int] = {}
        for record in raw_records:
            if not isinstance(record, Mapping):
                continue
            cnt = normalized_integral_int(record.get("cnt"))
            if cnt is None or cnt < 0:
                continue
            saw_valid_counts = True
            total_count += cnt
            region = normalized_string(record.get("country"))
            if region is not None:
                counts_by_region[region] = counts_by_region.get(region, 0) + cnt

        raw_region_cnt = normalized_integral_int(newest_entry.get("countryCnt"))
        region_count = (
            raw_region_cnt
            if raw_region_cnt is not None and raw_region_cnt >= 0
            else None
        )
        top_regions = tuple(
            FirewallaInboundRegion(region=region, count=count)
            for region, count in sorted(
                counts_by_region.items(),
                key=lambda item: (-item[1], item[0]),
            )
        )
        return FirewallaBlockedInboundSummary(
            count=total_count if (not raw_records or saw_valid_counts) else None,
            region_count=region_count,
            top_regions=top_regions,
            window_start=newest_ts,
        )

    def _build_upnp_summary(self) -> FirewallaUpnpSummary | None:
        """Build the enabled UPnP mapping summary from ``scan.upnp``."""
        raw_scan = (self.coordinator.last_init_payload or {}).get(_RAW_SCAN_KEY)
        if not isinstance(raw_scan, Mapping):
            return None
        raw_upnp = raw_scan.get(_RAW_UPNP_KEY)
        if not isinstance(raw_upnp, list):
            return None

        enabled_count = 0
        mappings: list[FirewallaUpnpMapping] = []
        for entry in raw_upnp:
            if not isinstance(entry, Mapping):
                continue
            if normalized_bool(entry.get("enabled")) is not True:
                continue
            enabled_count += 1
            raw_public = entry.get("public")
            raw_private = entry.get("private")
            public_port = (
                normalized_integral_int(raw_public.get("port"))
                if isinstance(raw_public, Mapping)
                else None
            )
            private_port = (
                normalized_integral_int(raw_private.get("port"))
                if isinstance(raw_private, Mapping)
                else None
            )
            private_ip = (
                (
                    normalized_string(raw_private.get("host"))
                    or normalized_string(raw_private.get("ip"))
                )
                if isinstance(raw_private, Mapping)
                else None
            )
            mappings.append(
                FirewallaUpnpMapping(
                    protocol=normalized_string(entry.get("protocol")),
                    public_port=public_port,
                    private_ip=private_ip,
                    private_port=private_port,
                    description=normalized_string(entry.get("description")),
                )
            )

        return FirewallaUpnpSummary(
            count=enabled_count,
            mappings=tuple(mappings),
        )

    async def async_get_wan_usage_reports(
        self,
        *,
        wan_uuid: str | None = None,
        current_periods: tuple[str, ...],
        history_period: str | None,
        history_count: int,
        detail: str,
        time_zone: tzinfo,
    ) -> tuple[FirewallaWanDataUsageReport, ...]:
        """Return normalized WAN data-usage reports from direct local reads."""
        current_requested = any(
            period in current_periods for period in ("month", "week", "day")
        )
        history_requested = history_period is not None and history_count > 0

        current_raw: object = {}
        history_raw: object = {}
        if current_requested and history_requested:
            current_raw, history_raw = await asyncio.gather(
                self.client.async_get_monthly_wan_usage_payload(),
                self.client.async_get_last12_monthly_wan_usage_payload(),
            )
        elif current_requested:
            current_raw = await self.client.async_get_monthly_wan_usage_payload()
        elif history_requested:
            history_raw = await self.client.async_get_last12_monthly_wan_usage_payload()

        current_rows, current_day_rows = self._build_current_wan_usage_rows(
            current_raw,
            wan_uuid=wan_uuid,
            detail=detail,
            time_zone=time_zone,
        )
        history_rows, history_day_rows = self._build_history_wan_usage_rows(
            history_raw,
            wan_uuid=wan_uuid,
            history_count=history_count,
            history_period=history_period,
            detail=detail,
            time_zone=time_zone,
        )
        wan_name_by_uuid = {wan.uuid: wan.name for wan in self.get_available_wans()}
        report_wan_ids = tuple(
            sorted(
                set(current_rows)
                | set(current_day_rows)
                | set(history_rows)
                | set(history_day_rows),
                key=lambda candidate: (
                    (wan_name_by_uuid.get(candidate, candidate) or "").casefold(),
                    candidate,
                ),
            )
        )

        return tuple(
            FirewallaWanDataUsageReport(
                wan_uuid=report_wan_id,
                wan_name=wan_name_by_uuid.get(report_wan_id, report_wan_id),
                current_month=(
                    current_rows.get(report_wan_id)
                    if "month" in current_periods
                    else None
                ),
                current_week=self._build_current_week_row(
                    current_day_rows.get(report_wan_id, ()),
                    detail=detail,
                    time_zone=time_zone,
                )
                if "week" in current_periods
                else None,
                current_day=self._build_current_day_row(
                    current_day_rows.get(report_wan_id, ())
                )
                if "day" in current_periods
                else None,
                history_months=history_rows.get(report_wan_id, ()),
                history_weeks=(
                    self._build_history_week_rows(
                        history_day_rows.get(report_wan_id, ()),
                        history_count=history_count,
                        detail=detail,
                        time_zone=time_zone,
                    )
                    if history_period == "week"
                    else ()
                ),
                history_days=(
                    self._build_history_day_rows(
                        history_day_rows.get(report_wan_id, ()),
                        history_count=history_count,
                    )
                    if history_period == "day"
                    else ()
                ),
            )
            for report_wan_id in report_wan_ids
        )

    async def async_get_wan_events(
        self,
        *,
        wan_uuid: str | None = None,
        limit: int,
        offset: int,
        window_days: int = _WAN_EVENT_DEFAULT_WINDOW_DAYS,
        include_dns: bool = False,
    ) -> tuple[FirewallaWanEvent, ...]:
        """Return normalized WAN health events from the local runtime.

        The read covers link-state changes **and** the quality events -- latency
        and packet-loss faults -- over a bounded window. The box's own DNS health
        probe fires roughly every three minutes and would drown both, so it is
        opt-in via ``include_dns`` and the window is the primary selector.
        """
        filters = list(_WAN_EVENT_LINK_STATE_FILTERS) + list(_WAN_EVENT_QUALITY_FILTERS)
        if include_dns:
            filters.append(dict(_WAN_EVENT_DNS_FILTER))

        min_timestamp_ms = (
            int((datetime.now(UTC).timestamp() - window_days * 86400) * 1000)
            if window_days > 0
            else None
        )
        raw_events = await self.client.async_get_wan_events_payload(
            limit_count=limit,
            limit_offset=offset,
            min_timestamp_ms=min_timestamp_ms,
            filters=filters,
        )
        return self._build_wan_events(raw_events, wan_uuid=wan_uuid)

    async def async_get_network_interfaces(
        self,
        *,
        network_uuid: str | None = None,
    ) -> tuple[FirewallaNetworkSegmentView, ...]:
        """Return normalized network-interface summaries from the local runtime."""
        available_networks = self.get_available_networks()
        requested_networks = tuple(
            network
            for network in available_networks
            if network_uuid is None or network.uuid == network_uuid
        )
        if not requested_networks:
            return ()

        raw_payloads = await asyncio.gather(
            *(
                self.client.async_get_network_interface_payload(
                    network_uuid=network.uuid,
                )
                for network in requested_networks
            )
        )
        host_lookup = self._build_host_lookup()
        return tuple(
            self._build_network_segment_view(
                raw_payload,
                target=network,
                host_lookup=host_lookup,
            )
            for network, raw_payload in zip(
                requested_networks,
                raw_payloads,
                strict=True,
            )
        )

    async def async_refresh_network_usage(self) -> None:
        """Refresh the cached per-network usage summaries for all networks.

        Non-WAN networks use the ``item=intf`` window totals. WAN networks are
        intentionally excluded: their ``item=intf`` windows are all zero, and the
        box-wide init-payload windows aggregate all WAN traffic (not per-WAN
        attribution), so there is no confirmed per-WAN windowed usage source.
        Fetching is resilient to per-network failures (some VPN types, e.g.
        OpenVPN, return an error for ``item=intf``); a failing network keeps its
        previous usage.
        """
        networks = tuple(
            network
            for network in self.get_networks()
            if network.kind is not FirewallaNetworkKind.WAN
        )
        if not networks:
            return

        results = await asyncio.gather(
            *(
                self.client.async_get_network_interface_payload(
                    network_uuid=network.uuid,
                )
                for network in networks
            ),
            return_exceptions=True,
        )

        for network, result in zip(networks, results, strict=True):
            if not isinstance(result, dict):
                continue
            self._network_usage_by_uuid[network.uuid] = self._build_network_usage(
                result
            )

    def get_network_top_talkers(
        self, network_uuid: str
    ) -> tuple[FirewallaNetworkTopTalker, ...]:
        """Return ranked talkers for one network, newest refresh wins.

        The cache is rebuilt on every refresh from the normalized host snapshot,
        so this read is synchronous and costs no box request. WAN networks have
        no host assignment in the local payload and therefore always return an
        empty tuple.
        """
        return self._top_talkers_by_uuid.get(network_uuid, ())

    @staticmethod
    def _build_network_top_talkers(
        snapshot: FirewallaRuntimeSnapshot,
    ) -> dict[str, tuple[FirewallaNetworkTopTalker, ...]]:
        """Group non-zero host totals per network and keep the top talkers."""
        active_hosts: dict[str, list[FirewallaHostRuntime]] = {}
        for host in snapshot.hosts:
            network_uuid = host.network_uuid
            if network_uuid is None:
                continue
            if not ((host.download_bytes or 0) or (host.upload_bytes or 0)):
                continue
            active_hosts.setdefault(network_uuid, []).append(host)

        return {
            network_uuid: tuple(
                FirewallaNetworkTopTalker(
                    host_id=host.mac,
                    device_name=host.host_name,
                    download_bytes=host.download_bytes or 0,
                    upload_bytes=host.upload_bytes or 0,
                )
                for host in sorted(
                    hosts,
                    key=lambda candidate: host_traffic_sort_key(
                        download_bytes=candidate.download_bytes,
                        upload_bytes=candidate.upload_bytes,
                        host_name=candidate.host_name,
                        host_id=candidate.mac,
                    ),
                )[:_TOP_TALKER_LIMIT]
            )
            for network_uuid, hosts in active_hosts.items()
        }

    @staticmethod
    def _build_network_usage(
        raw_payload: dict[str, object],
    ) -> FirewallaNetworkUsageSummary:
        """Build a bounded usage summary from one raw ``item=intf`` payload."""
        flows = raw_payload.get("flows")
        return FirewallaNetworkUsageSummary(
            last_24h=extract_usage_window(raw_payload.get("newLast24")),
            last_60m=extract_usage_window(raw_payload.get("last60")),
            last_30d=extract_usage_window(raw_payload.get("last30")),
            last_12m=extract_usage_window(raw_payload.get("last12Months")),
            flow_families=tuple(sorted(flows)) if isinstance(flows, dict) else (),
        )

    async def async_refresh_internet_quality(self) -> None:
        """Refresh the cached internet-quality samples for all WANs.

        A single ``networkMonitorData`` call returns samples for every WAN, so
        no per-WAN fan-out is needed. A failing fetch keeps the previous cache.
        """
        if not self.get_available_wans():
            return
        try:
            raw_payload = await self.client.async_get_internet_quality_payload()
        except FirewallaApiError:
            return
        self._internet_quality_samples = self.client._extract_internet_quality_samples(
            raw_payload
        )

    def _build_internet_quality_samples(
        self,
        samples: tuple[FirewallaInternetQualitySample, ...],
        *,
        wan_uuid: str | None = None,
        limit: int | None = None,
    ) -> tuple[FirewallaInternetQualitySample, ...]:
        """Shape protocol-facing samples into a stable, filtered result list."""
        wan_name_by_uuid = {wan.uuid: wan.name for wan in self.get_available_wans()}
        shaped = [
            replace(
                sample,
                wan_name=(
                    wan_name_by_uuid.get(sample.wan_uuid, sample.wan_uuid)
                    if sample.wan_uuid is not None
                    else None
                ),
            )
            for sample in samples
            if sample.timestamp is not None
            and (wan_uuid is None or sample.wan_uuid == wan_uuid)
        ]
        shaped.sort(
            key=lambda sample: sample.timestamp if sample.timestamp is not None else 0,
            reverse=True,
        )
        if limit is not None:
            shaped = shaped[:limit]
        return tuple(shaped)

    def _with_usage(self, network: FirewallaNetwork) -> FirewallaNetwork:
        """Return the network with its cached usage summary attached.

        Non-WAN networks use the cached ``item=intf`` windowed summary. WAN
        networks have no windowed source, so they carry only the confirmed
        current-month total from ``monthlyDataUsageOnWans`` under the distinct
        ``monthly`` key (never conflated with the rolling windows).
        """
        usage = self._network_usage_by_uuid.get(network.uuid)
        if network.kind is FirewallaNetworkKind.WAN:
            monthly = self._build_wan_monthly_usage(network.uuid)
            if monthly is not None:
                return replace(network, usage=monthly)
            return network
        if usage is None:
            return network
        return replace(network, usage=usage)

    def _build_wan_monthly_usage(
        self,
        wan_uuid: str,
    ) -> FirewallaNetworkUsageSummary | None:
        """Build a monthly-only usage summary for one WAN network.

        Reads ``monthlyDataUsageOnWans`` directly by WAN uuid to avoid the
        name-resolution path in ``get_current_wan_usage_summaries`` (which would
        recurse back into ``_with_usage``).
        """
        raw_usage = (self.coordinator.last_init_payload or {}).get(
            _RAW_MONTHLY_WAN_USAGE_KEY
        )
        if not isinstance(raw_usage, dict):
            return None

        raw_period = raw_usage.get(wan_uuid)
        if not isinstance(raw_period, dict):
            return None

        download_bytes = self._optional_int(raw_period.get("totalDownload"))
        upload_bytes = self._optional_int(raw_period.get("totalUpload"))
        if download_bytes is None and upload_bytes is None:
            return None

        return FirewallaNetworkUsageSummary(
            monthly=FirewallaNetworkUsageWindow(
                download_bytes=download_bytes,
                upload_bytes=upload_bytes,
            )
        )

    def _build_system_info(
        self, appliance_identity: FirewallaApplianceIdentityInput
    ) -> FirewallaSystemInfo:
        """Shape the appliance identity view from protocol-facing input."""
        return FirewallaSystemInfo(
            host=appliance_identity.host,
            name=(
                appliance_identity.group_name
                or appliance_identity.device_name
                or _DEFAULT_BOX_NAME
            ),
            model=self._build_model_name(appliance_identity.model),
            serial_number=appliance_identity.serial_number,
            software_version=appliance_identity.software_version,
        )

    @staticmethod
    def _build_model_name(model: str | None) -> str | None:
        """Return a presentation-friendly Firewalla model name."""
        if model is None:
            return None

        return " ".join(part.capitalize() for part in model.split())

    def get_system_ports(self) -> dict[str, FirewallaSystemPortState]:
        """Return normalized physical Ethernet port states from nicStates."""
        raw_nic_states = (self.coordinator.last_init_payload or {}).get("nicStates")
        if not isinstance(raw_nic_states, dict):
            return {}

        ports: dict[str, FirewallaSystemPortState] = {}
        for port_name in sorted(
            name for name in raw_nic_states if isinstance(name, str) and name
        ):
            raw_state = raw_nic_states[port_name]
            if not isinstance(raw_state, dict):
                continue
            carrier = raw_state.get("carrier")
            connected = isinstance(carrier, str) and carrier.strip() == "1"
            parsed_speed = normalized_integral_int(raw_state.get("speed"))
            speed_mbps = (
                parsed_speed if parsed_speed is not None and parsed_speed > 0 else None
            )
            raw_address = raw_state.get("address")
            mac = raw_address if isinstance(raw_address, str) else None
            parsed_drops = normalized_integral_int(raw_state.get("linkDown"))
            link_drops = (
                parsed_drops if parsed_drops is not None and parsed_drops >= 0 else None
            )
            error_parts = [
                value
                for key in ("rxError", "txError", "crcError")
                if (value := normalized_integral_int(raw_state.get(key))) is not None
                and value >= 0
            ]
            errors = sum(error_parts) if len(error_parts) == 3 else None
            ports[port_name] = FirewallaSystemPortState(
                port=port_name,
                connected=connected,
                speed_mbps=speed_mbps,
                duplex=normalized_string(raw_state.get("duplex")),
                mac=mac,
                link_drops=link_drops,
                errors=errors,
            )
        return ports

    @staticmethod
    def _boot_candidate(
        uptime_seconds: int | None, reference_at: datetime
    ) -> datetime | None:
        """Return the minute-rounded boot instant for one uptime sample."""
        if uptime_seconds is None or uptime_seconds < 0:
            return None
        boot_epoch = reference_at.timestamp() - uptime_seconds
        if boot_epoch <= 0:
            return None
        rounded_epoch = round(boot_epoch / 60) * 60
        try:
            return datetime.fromtimestamp(rounded_epoch, tz=UTC)
        except (OverflowError, OSError, ValueError):
            return None

    @staticmethod
    def _stabilize_booted_at(
        candidate: datetime | None, previous: datetime | None
    ) -> datetime | None:
        """Hold the previous instant when the candidate jitters by <= 60s."""
        if (
            candidate is not None
            and previous is not None
            and abs((candidate - previous).total_seconds()) <= 60
        ):
            return previous
        return candidate

    def _build_booted_at(
        self, uptime_seconds: int | None, reference_at: datetime | None = None
    ) -> datetime | None:
        """Stabilize the box boot time once per refresh, rounded to the minute.

        Uses the refresh time minus valid uptime. The previous valid
        instant is held when a new candidate jitters by at most 60 seconds so
        the published time does not flap between polls; missing or invalid
        uptime resets the hold. Entity properties only read the result.
        """
        if reference_at is None:
            reference_at = dt_util.utcnow()
        self._booted_at = self._stabilize_booted_at(
            self._boot_candidate(uptime_seconds, reference_at), self._booted_at
        )
        return self._booted_at

    def finalize_booted_at(self, completed_at: datetime) -> datetime | None:
        """Restabilize the boot instant from the completed refresh timestamp.

        The coordinator calls this once per successful refresh after the async
        network refreshes complete, so the published instant reflects when the
        refresh finished rather than when shaping started. The jitter hold and
        reset apply against the pre-refresh baseline, so the baseline advances
        exactly once per refresh. Entity properties only read the result.
        """
        finalized = self._stabilize_booted_at(
            self._boot_candidate(self._refresh_uptime_seconds, completed_at),
            self._pre_refresh_booted_at,
        )
        self._booted_at = finalized
        if self._system_status is not None:
            self._system_status.booted_at = finalized
        return finalized

    def _build_system_status(
        self, appliance_runtime: FirewallaApplianceRuntimeInput
    ) -> FirewallaSystemStatus:
        """Shape the appliance status view from protocol-facing input."""
        self._pre_refresh_booted_at = self._booted_at
        self._refresh_uptime_seconds = appliance_runtime.uptime_seconds
        wan_ip, wan_ips = self._build_wan_ips()
        fan_speed_rpm = appliance_runtime.fan_speed_rpm
        if fan_speed_rpm is None:
            raw_fan_speed = (self.coordinator.last_init_payload or {}).get("fanSpeed")
            parsed_fan_speed = normalized_integral_int(raw_fan_speed)
            if parsed_fan_speed is not None and parsed_fan_speed >= 0:
                fan_speed_rpm = parsed_fan_speed
        elif fan_speed_rpm < 0:
            fan_speed_rpm = None
        return FirewallaSystemStatus(
            booting_complete=appliance_runtime.booting_complete,
            box_image_codename=appliance_runtime.dist_codename,
            box_image_version=self._build_box_image_version(appliance_runtime),
            cloud_connected=appliance_runtime.cloud_connected,
            ddns=appliance_runtime.ddns,
            firmware_release_type=appliance_runtime.firmware_release_type,
            timezone_name=appliance_runtime.timezone_name,
            wan_routing=wan_routing(self.coordinator.last_init_payload or {}),
            wan_ip=wan_ip,
            wan_ips=wan_ips,
            cpu_usage_1m=appliance_runtime.cpu_usage_1m,
            memory_usage_percent=self._build_memory_usage_percent(appliance_runtime),
            memory_free_mb=self._build_memory_free_mb(appliance_runtime),
            uptime_seconds=appliance_runtime.uptime_seconds,
            fan_speed_rpm=fan_speed_rpm,
            booted_at=self._build_booted_at(appliance_runtime.uptime_seconds),
            disk_usage_percent_by_mount=self._build_disk_usage_percent_by_mount(
                appliance_runtime.disk_usages
            ),
        )

    def _build_box_image_version(
        self, appliance_runtime: FirewallaApplianceRuntimeInput
    ) -> str | None:
        """Build a trusted box image version from the runtime codename."""
        dist_codename = appliance_runtime.dist_codename
        if dist_codename is None:
            return None

        if (
            release_details := _UBUNTU_DIST_RELEASES.get(dist_codename.casefold())
        ) is None:
            return dist_codename

        release_version, release_name = release_details
        return f"Ubuntu {release_version} ({release_name})"

    def _build_wan_ips(self) -> tuple[str | None, dict[str, str] | None]:
        """Build the box WAN IPs, preferring the address the box itself reports.

        The top-level ``network`` block is the box's own statement of the WAN it
        is routing through: its interface, label and address. That is the value
        the app shows, so it is used as-is rather than derived — the app's answer
        is not ours to recompute. ``publicIp``/``publicIps`` are not used because
        some models (e.g. Gold SE) fill them with a DNS resolver address.

        ``wan_ips`` maps every WAN's interface name to its first IPv4 from
        ``networkProfiles``, which is per-WAN data the block above does not carry.
        When the payload has no ``network`` block, ``wan_ip`` falls back to the
        configured primary's address; it never falls back to port ordering, which
        cannot tell a primary from a standby.
        """
        payload = self.coordinator.last_init_payload or {}
        wan_networks = [
            network
            for network in self.get_networks()
            if network.kind is FirewallaNetworkKind.WAN and network.ipv4_addresses
        ]
        if not wan_networks:
            return None, None

        wan_ips = {
            network.interface_name or network.uuid: network.ipv4_addresses[0]
            for network in wan_networks
        }

        reported_address = active_wan_ipv4_address(payload)
        if reported_address is not None:
            return reported_address, wan_ips

        configured_primary = primary_wan_interface_name(payload)
        if configured_primary is not None:
            for network in wan_networks:
                if network.interface_name == configured_primary:
                    return network.ipv4_addresses[0], wan_ips

        wan_networks.sort(
            key=lambda network: _interface_port_number(network.interface_name)
        )
        return wan_networks[0].ipv4_addresses[0], wan_ips

    def _build_memory_usage_percent(
        self, appliance_runtime: FirewallaApplianceRuntimeInput
    ) -> float | None:
        """Build the memory usage percentage from protocol-facing input."""
        if appliance_runtime.memory_usage_ratio is None:
            return None
        return round(appliance_runtime.memory_usage_ratio * 100, 1)

    def _build_memory_free_mb(
        self, appliance_runtime: FirewallaApplianceRuntimeInput
    ) -> float | None:
        """Build free memory in megabytes from protocol-facing input."""
        if (
            appliance_runtime.total_memory_mb is None
            or appliance_runtime.memory_usage_ratio is None
        ):
            return None
        return round(
            appliance_runtime.total_memory_mb
            * (1 - appliance_runtime.memory_usage_ratio),
            1,
        )

    def _build_disk_usage_percent_by_mount(
        self, disk_usages: tuple[FirewallaDiskUsageInput, ...]
    ) -> dict[str, int] | None:
        """Build a filtered disk usage map for important system mounts."""
        usage_by_mount: dict[str, int] = {}
        for disk_usage in disk_usages:
            if disk_usage.mount not in _SYSTEM_STATUS_PRIMARY_DISK_MOUNTS:
                continue

            usage_ratio = disk_usage.capacity_ratio
            if usage_ratio is None:
                if (
                    disk_usage.used_bytes is None
                    or disk_usage.size_bytes is None
                    or disk_usage.size_bytes == 0
                ):
                    continue
                usage_ratio = disk_usage.used_bytes / disk_usage.size_bytes

            usage_by_mount[disk_usage.mount] = round(usage_ratio * 100)

        filtered_usage: dict[str, int] = {
            mount: usage_by_mount[mount]
            for mount in _SYSTEM_STATUS_PRIMARY_DISK_MOUNTS
            if mount in usage_by_mount
        }
        return filtered_usage or None

    def _build_latest_speed_test(
        self, speed_test_records: tuple[FirewallaSpeedTestRecord, ...]
    ) -> FirewallaSpeedTestResult | None:
        """Shape the latest successful speed-test view from protocol-facing input."""
        successful_results = tuple(
            result
            for result in self._build_speed_tests(speed_test_records)
            if result.success is True
        )
        if not successful_results:
            return None
        return successful_results[0]

    def _build_host_lookup(self) -> dict[str, FirewallaHostRuntime]:
        """Build a host-id to normalized host lookup from the current snapshot."""
        if self.coordinator.data is None:
            return {}
        return {host.mac: host for host in self.coordinator.data.hosts if host.mac}

    def _collect_networks(
        self, data: dict[str, object]
    ) -> tuple[FirewallaNetwork, ...]:
        """Return unified network identities from the raw init payload."""
        return build_network_inventory(data)

    def _build_network_segment_view(
        self,
        raw_payload: dict[str, object],
        *,
        target: FirewallaNetworkSegment,
        host_lookup: dict[str, FirewallaHostRuntime],
    ) -> FirewallaNetworkSegmentView:
        """Normalize one raw item=intf payload into a bounded segment view."""
        raw_flows = raw_payload.get("flows")
        flows = raw_flows if isinstance(raw_flows, Mapping) else {}
        hosts = self._build_network_hosts(
            raw_payload.get("hosts"),
            host_lookup=host_lookup,
        )
        activity_hosts = self._build_network_activity_hosts(
            flows,
            host_lookup=host_lookup,
        )
        return FirewallaNetworkSegmentView(
            target=FirewallaNetworkSegment(
                uuid=target.uuid,
                name=self._optional_string(raw_payload.get("name")) or target.name,
            ),
            interface_name=self._optional_string(raw_payload.get("intf")),
            interface_type=self._optional_string(raw_payload.get("type")),
            monitoring=self._optional_bool(raw_payload.get("monitoring")),
            active=self._optional_bool(raw_payload.get("active")),
            ready=self._optional_bool(raw_payload.get("ready")),
            pending_test=self._optional_bool(raw_payload.get("pendingTest")),
            gateway=self._optional_string(raw_payload.get("gateway")),
            gateway6=self._optional_string(raw_payload.get("gateway6")),
            route_id=self._optional_string(raw_payload.get("rtid")),
            dns_servers=self._string_tuple(raw_payload.get("dns")),
            dns6_servers=self._string_tuple(raw_payload.get("dns6")),
            original_dns_servers=self._string_tuple(raw_payload.get("origDns")),
            original_dns6_servers=self._string_tuple(raw_payload.get("origDns6")),
            ipv4_addresses=self._combine_string_values(
                raw_payload.get("ipv4"),
                raw_payload.get("ipv4s"),
            ),
            ipv4_subnets=self._combine_string_values(
                raw_payload.get("ipv4Subnet"),
                raw_payload.get("ipv4Subnets"),
            ),
            ipv6_addresses=self._string_tuple(raw_payload.get("ipv6")),
            ipv6_subnets=self._string_tuple(raw_payload.get("ipv6Subnets")),
            route4_subnets=self._string_tuple(raw_payload.get("rt4Subnets")),
            route6_subnets=self._string_tuple(raw_payload.get("rt6Subnets")),
            policy=self._normalized_dict(raw_payload.get("policy")),
            hosts=hosts,
            top_download_hosts=self._build_network_flow_rankings(
                flows.get("download") or raw_payload.get("download"),
                host_lookup=host_lookup,
                metric_key="download",
            ),
            top_upload_hosts=self._build_network_flow_rankings(
                flows.get("upload") or raw_payload.get("upload"),
                host_lookup=host_lookup,
                metric_key="upload",
            ),
            activity_hosts=activity_hosts,
            top_apps=self._build_network_usage_buckets(flows.get("appDetails")),
            top_categories=self._build_network_usage_buckets(
                flows.get("categoryDetails")
            ),
            flow_families=tuple(sorted(flows)),
            new_last24=self._build_network_metric_series(raw_payload.get("newLast24")),
            last60=self._build_network_metric_series(raw_payload.get("last60")),
            last30=self._build_network_metric_series(raw_payload.get("last30")),
            last12_months=self._build_network_metric_series(
                raw_payload.get("last12Months")
            ),
        )

    def _build_network_hosts(
        self,
        raw_hosts: object,
        *,
        host_lookup: dict[str, FirewallaHostRuntime],
    ) -> tuple[FirewallaNetworkHostTotals, ...]:
        """Normalize per-host totals exposed by one item=intf payload."""
        if not isinstance(raw_hosts, Mapping):
            return ()

        hosts: list[FirewallaNetworkHostTotals] = []
        for host_id, raw_totals in raw_hosts.items():
            if not isinstance(host_id, str) or not host_id:
                continue
            if not isinstance(raw_totals, Mapping):
                continue

            host = host_lookup.get(host_id)
            hosts.append(
                FirewallaNetworkHostTotals(
                    host_id=host_id,
                    host_name=host.host_name if host is not None else None,
                    ip_address=host.ip_address if host is not None else None,
                    conn=self._optional_int(raw_totals.get("conn")),
                    dns=self._optional_int(raw_totals.get("dns")),
                    dns_blocked=self._optional_int(raw_totals.get("dnsB")),
                    ip_blocked=self._optional_int(raw_totals.get("ipB")),
                    ip_denied=self._optional_int(raw_totals.get("ipD")),
                    ntp=self._optional_int(raw_totals.get("ntp")),
                    download_bytes=self._optional_int(raw_totals.get("download")),
                    upload_bytes=self._optional_int(raw_totals.get("upload")),
                )
            )

        return tuple(
            sorted(
                hosts,
                key=lambda host: host_traffic_sort_key(
                    download_bytes=host.download_bytes,
                    upload_bytes=host.upload_bytes,
                    host_name=host.host_name,
                    host_id=host.host_id,
                ),
            )
        )

    def _build_network_activity_hosts(
        self,
        raw_flows: Mapping[str, object],
        *,
        host_lookup: dict[str, FirewallaHostRuntime],
    ) -> tuple[FirewallaNetworkHostTotals, ...]:
        """Build per-host activity rows from the richer flow families.

        Each host is described by three families -- ``appDetails`` for bytes,
        ``recent`` for connection counts, and the ``download`` / ``upload``
        rankings for peak bytes -- so it is accumulated once and shaped once,
        rather than rebuilt as a frozen record on every row.
        """
        activity_by_host: dict[str, FlowHostActivity] = {}

        def ensure_activity_host(
            host_id: str,
            *,
            ip_address: str | None = None,
        ) -> FlowHostActivity:
            activity = activity_by_host.get(host_id)
            if activity is None:
                host = host_lookup.get(host_id)
                activity = FlowHostActivity(
                    host_name=host.host_name if host is not None else None,
                    ip_address=host.ip_address if host is not None else ip_address,
                )
                activity_by_host[host_id] = activity
            elif activity.ip_address is None and ip_address is not None:
                activity.ip_address = ip_address
            return activity

        raw_app_details = raw_flows.get("appDetails")
        if isinstance(raw_app_details, Mapping):
            for raw_rows in raw_app_details.values():
                if not isinstance(raw_rows, list):
                    continue
                for raw_row in iter_flow_rows(raw_rows):
                    host_id = flow_row_host_id(raw_row)
                    if host_id is None:
                        continue
                    activity = ensure_activity_host(host_id)
                    activity.download_bytes += (
                        self._optional_int(raw_row.get("download")) or 0
                    )
                    activity.upload_bytes += (
                        self._optional_int(raw_row.get("upload")) or 0
                    )

        raw_recent = raw_flows.get("recent")
        if isinstance(raw_recent, list):
            for raw_row in iter_flow_rows(raw_recent):
                host_id = flow_row_host_id(raw_row)
                if host_id is None:
                    continue
                activity = ensure_activity_host(
                    host_id,
                    ip_address=self._optional_string(raw_row.get("deviceIP")),
                )
                activity.conn += self._optional_int(raw_row.get("count")) or 0

        for metric_key in ("download", "upload"):
            for raw_row in iter_flow_rows(raw_flows.get(metric_key)):
                host_id = flow_row_host_id(raw_row)
                if host_id is None:
                    continue
                activity = ensure_activity_host(
                    host_id,
                    ip_address=self._optional_string(raw_row.get("deviceIP")),
                )
                value = flow_row_metric_value(raw_row, metric_key=metric_key) or 0
                if metric_key == "download":
                    activity.download_bytes = max(activity.download_bytes, value)
                else:
                    activity.upload_bytes = max(activity.upload_bytes, value)

        hosts = [
            FirewallaNetworkHostTotals(
                host_id=host_id,
                host_name=activity.host_name,
                ip_address=activity.ip_address,
                conn=activity.conn,
                download_bytes=activity.download_bytes,
                upload_bytes=activity.upload_bytes,
            )
            for host_id, activity in activity_by_host.items()
            if activity.conn > 0
            or activity.download_bytes > 0
            or activity.upload_bytes > 0
        ]

        return tuple(
            sorted(
                hosts,
                key=lambda host: (
                    -((host.download_bytes or 0) + (host.upload_bytes or 0)),
                    -(host.conn or 0),
                    host.host_name.casefold() if host.host_name else "",
                    host.host_id,
                ),
            )
        )

    def _build_network_usage_buckets(
        self,
        raw_buckets: object,
    ) -> tuple[FirewallaNetworkUsageBucket, ...]:
        """Build aggregated app or category activity buckets."""
        if not isinstance(raw_buckets, Mapping):
            return ()

        buckets: list[FirewallaNetworkUsageBucket] = []
        for key, raw_rows in raw_buckets.items():
            if not isinstance(key, str) or not key or not isinstance(raw_rows, list):
                continue

            download_bytes = 0
            upload_bytes = 0
            duration_seconds = 0.0
            session_count = 0
            latest_timestamp: int | None = None
            active_devices: set[str] = set()

            for raw_row in raw_rows:
                if not isinstance(raw_row, Mapping):
                    continue
                session_count += 1
                download_bytes += self._optional_int(raw_row.get("download")) or 0
                upload_bytes += self._optional_int(raw_row.get("upload")) or 0
                duration_value = raw_row.get("duration")
                if isinstance(duration_value, (int, float)):
                    duration_seconds += float(duration_value)
                if device_id := flow_row_host_id(raw_row):
                    active_devices.add(device_id)
                timestamp = self._optional_int(raw_row.get("ts"))
                if timestamp is not None and (
                    latest_timestamp is None or timestamp > latest_timestamp
                ):
                    latest_timestamp = timestamp

            if session_count == 0:
                continue

            buckets.append(
                FirewallaNetworkUsageBucket(
                    key=key,
                    download_bytes=download_bytes,
                    upload_bytes=upload_bytes,
                    duration_seconds=duration_seconds,
                    session_count=session_count,
                    active_device_count=len(active_devices),
                    latest_timestamp=latest_timestamp,
                )
            )

        return tuple(
            sorted(
                buckets,
                key=lambda bucket: (
                    -(bucket.download_bytes + bucket.upload_bytes),
                    -bucket.session_count,
                    bucket.key,
                ),
            )
        )

    def _build_network_flow_rankings(
        self,
        raw_rankings: object,
        *,
        host_lookup: dict[str, FirewallaHostRuntime],
        metric_key: str,
    ) -> tuple[FirewallaNetworkHostRanking, ...]:
        """Build ranked traffic summaries from one raw flows ranking list."""
        rankings: list[FirewallaNetworkHostRanking] = []
        for raw_ranking in iter_flow_rows(raw_rankings):
            host_id = flow_row_host_id(raw_ranking)
            if host_id is None:
                continue

            value = flow_row_metric_value(raw_ranking, metric_key=metric_key)
            if value is None:
                continue

            host = host_lookup.get(host_id)
            rankings.append(
                FirewallaNetworkHostRanking(
                    host_id=host_id,
                    host_name=host.host_name if host is not None else None,
                    ip_address=(
                        host.ip_address
                        if host is not None
                        else self._optional_string(raw_ranking.get("deviceIP"))
                    ),
                    remote_host=flow_row_remote_host(raw_ranking),
                    remote_ip=flow_row_remote_ip(raw_ranking),
                    value=value,
                )
            )

        return tuple(
            sorted(
                rankings,
                key=lambda ranking: metric_ranking_sort_key(
                    value=ranking.value,
                    host_name=ranking.host_name,
                    host_id=ranking.host_id,
                ),
            )
        )

    def _build_network_metric_series(
        self,
        raw_window: object,
    ) -> tuple[FirewallaNetworkMetricSeries, ...]:
        """Normalize one network summary window keyed by metric name."""
        if not isinstance(raw_window, Mapping):
            return ()

        series_collection: list[FirewallaNetworkMetricSeries] = []
        for metric, raw_samples in raw_window.items():
            if not isinstance(metric, str) or not metric:
                continue
            if not isinstance(raw_samples, list):
                continue

            samples: list[FirewallaNetworkMetricSample] = []
            for raw_sample in raw_samples:
                if (
                    not isinstance(raw_sample, list)
                    or len(raw_sample) != 2
                    or (timestamp := self._optional_int(raw_sample[0])) is None
                ):
                    continue

                value = raw_sample[1]
                if not isinstance(value, (int, float)):
                    continue

                samples.append(
                    FirewallaNetworkMetricSample(
                        timestamp=timestamp,
                        value=value,
                    )
                )

            series_collection.append(
                FirewallaNetworkMetricSeries(
                    metric=metric,
                    samples=tuple(samples),
                )
            )

        return tuple(sorted(series_collection, key=lambda series: series.metric))

    def _optional_bool(self, value: object) -> bool | None:
        """Return a normalized boolean when one is present."""
        return normalized_bool(value)

    def _string_tuple(self, value: object) -> tuple[str, ...]:
        """Return a stable tuple of non-empty strings."""
        if isinstance(value, str):
            return (value,) if value else ()
        if isinstance(value, list):
            return tuple(item for item in value if isinstance(item, str) and item)
        return ()

    def _combine_string_values(self, *values: object) -> tuple[str, ...]:
        """Combine one or more string or list-like string sources."""
        combined: list[str] = []
        seen: set[str] = set()
        for value in values:
            for item in self._string_tuple(value):
                if item in seen:
                    continue
                seen.add(item)
                combined.append(item)
        return tuple(combined)

    def _normalized_dict(self, value: object) -> dict[str, object] | None:
        """Return a shallow normalized dictionary when one is present."""
        if not isinstance(value, Mapping):
            return None

        normalized: dict[str, object] = {}
        for key, nested_value in value.items():
            if not isinstance(key, str):
                continue
            if not isinstance(nested_value, (str, bool, int, float, dict, list)):
                continue
            normalized[key] = nested_value

        return normalized or None

    def _build_speed_tests(
        self,
        speed_test_records: tuple[FirewallaSpeedTestRecord, ...],
        *,
        wan_uuid: str | None = None,
        limit: int | None = None,
    ) -> tuple[FirewallaSpeedTestResult, ...]:
        """Shape protocol-facing speed tests into one stable result list."""
        wan_name_by_uuid = {wan.uuid: wan.name for wan in self.get_available_wans()}
        results = [
            result
            for record in speed_test_records
            if (result := self._build_speed_test_result(record, wan_name_by_uuid))
            is not None
            and (wan_uuid is None or result.wan_uuid == wan_uuid)
        ]
        results.sort(key=lambda result: result.tested_at_timestamp, reverse=True)
        if limit is not None:
            results = results[:limit]
        return tuple(results)

    def _build_speed_test_result(
        self,
        speed_test_record: FirewallaSpeedTestRecord,
        wan_name_by_uuid: Mapping[str, str],
    ) -> FirewallaSpeedTestResult | None:
        """Shape one protocol-facing speed-test record into a stable result."""
        if (
            speed_test_record.tested_at_timestamp is None
            or speed_test_record.success is None
        ):
            return None

        wan_uuid = speed_test_record.wan_uuid
        return FirewallaSpeedTestResult(
            tested_at_timestamp=speed_test_record.tested_at_timestamp,
            download_mbps=speed_test_record.download_mbps,
            upload_mbps=speed_test_record.upload_mbps,
            latency_ms=speed_test_record.latency_ms,
            jitter_ms=speed_test_record.jitter_ms,
            packet_loss_percent=speed_test_record.packet_loss_percent,
            download_megabytes=speed_test_record.download_megabytes,
            upload_megabytes=speed_test_record.upload_megabytes,
            isp=speed_test_record.isp,
            public_ip=speed_test_record.public_ip,
            server_country=speed_test_record.server_country,
            server_host=speed_test_record.server_host,
            server_id=speed_test_record.server_id,
            server_location=speed_test_record.server_location,
            server_sponsor=speed_test_record.server_sponsor,
            manual=speed_test_record.manual,
            success=speed_test_record.success,
            vendor=speed_test_record.vendor,
            wan_uuid=wan_uuid,
            wan_name=wan_name_by_uuid.get(wan_uuid) if wan_uuid is not None else None,
        )

    def _build_current_wan_usage_summaries(
        self,
        raw_usage: object,
        *,
        wan_uuid: str | None = None,
    ) -> tuple[FirewallaWanUsageSummary, ...]:
        """Build compact current WAN usage summaries from raw payload data."""
        if not isinstance(raw_usage, dict):
            return ()

        wan_name_by_uuid = self._get_wan_name_index()
        summaries: list[FirewallaWanUsageSummary] = []
        for raw_wan_uuid, raw_period in raw_usage.items():
            if not isinstance(raw_wan_uuid, str) or not raw_wan_uuid:
                continue
            if wan_uuid is not None and raw_wan_uuid != wan_uuid:
                continue
            if not isinstance(raw_period, dict):
                continue

            summaries.append(
                FirewallaWanUsageSummary(
                    wan_uuid=raw_wan_uuid,
                    wan_name=wan_name_by_uuid.get(raw_wan_uuid, raw_wan_uuid),
                    download_bytes=self._optional_int(raw_period.get("totalDownload")),
                    upload_bytes=self._optional_int(raw_period.get("totalUpload")),
                )
            )

        return tuple(
            sorted(
                summaries,
                key=lambda summary: (
                    (summary.wan_name or "").casefold(),
                    summary.wan_uuid,
                ),
            )
        )

    def _build_current_wan_usage_rows(
        self,
        raw_usage: object,
        *,
        wan_uuid: str | None,
        detail: str,
        time_zone: tzinfo,
    ) -> tuple[
        dict[str, FirewallaWanDataUsageRow],
        dict[str, tuple[FirewallaWanDataUsageRow, ...]],
    ]:
        """Build current-month WAN data-usage rows from raw payload data."""
        if not isinstance(raw_usage, dict):
            return {}, {}

        rows: dict[str, FirewallaWanDataUsageRow] = {}
        day_rows_by_wan: dict[str, tuple[FirewallaWanDataUsageRow, ...]] = {}
        for raw_wan_uuid, raw_period in raw_usage.items():
            if not isinstance(raw_wan_uuid, str) or not raw_wan_uuid:
                continue
            if wan_uuid is not None and raw_wan_uuid != wan_uuid:
                continue
            if not isinstance(raw_period, dict):
                continue

            if (
                result := self._build_current_month_wan_usage_row(
                    raw_period,
                    detail=detail,
                    time_zone=time_zone,
                )
            ) is None:
                continue
            row, day_rows = result
            rows[raw_wan_uuid] = row
            day_rows_by_wan[raw_wan_uuid] = day_rows

        return rows, day_rows_by_wan

    def _build_history_wan_usage_rows(
        self,
        raw_usage: object,
        *,
        wan_uuid: str | None,
        history_count: int,
        history_period: str | None,
        detail: str,
        time_zone: tzinfo,
    ) -> tuple[
        dict[str, tuple[FirewallaWanDataUsageRow, ...]],
        dict[str, tuple[FirewallaWanDataUsageRow, ...]],
    ]:
        """Build trailing monthly WAN data-usage rows from raw payload data."""
        if not isinstance(raw_usage, dict):
            return {}, {}

        rows_by_wan: dict[str, tuple[FirewallaWanDataUsageRow, ...]] = {}
        day_rows_by_wan: dict[str, tuple[FirewallaWanDataUsageRow, ...]] = {}
        for raw_wan_uuid, raw_periods in raw_usage.items():
            if not isinstance(raw_wan_uuid, str) or not raw_wan_uuid:
                continue
            if wan_uuid is not None and raw_wan_uuid != wan_uuid:
                continue
            if not isinstance(raw_periods, list):
                continue

            month_results = [
                result
                for raw_period in raw_periods
                if isinstance(raw_period, dict)
                and (
                    result := self._build_history_month_wan_usage_row(
                        raw_period,
                        detail=detail,
                        time_zone=time_zone,
                    )
                )
                is not None
            ]
            sorted_results = tuple(
                sorted(
                    month_results,
                    key=lambda result: result[0].time_period.anchor_timestamp or 0,
                    reverse=True,
                )
            )

            if history_period == "month" and history_count > 0:
                sorted_results = sorted_results[:history_count]

            rows = tuple(result[0] for result in sorted_results)
            day_rows = tuple(
                day_row for result in sorted_results for day_row in result[1]
            )
            if rows:
                rows_by_wan[raw_wan_uuid] = rows
            if day_rows:
                day_rows_by_wan[raw_wan_uuid] = day_rows

        return rows_by_wan, day_rows_by_wan

    def _build_current_month_wan_usage_row(
        self,
        raw_stats: dict[str, object],
        *,
        detail: str,
        time_zone: tzinfo,
    ) -> tuple[FirewallaWanDataUsageRow, tuple[FirewallaWanDataUsageRow, ...]] | None:
        """Build one current-month WAN data-usage row."""
        usage = self._build_wan_usage(raw_stats)
        if usage is None:
            return None

        month_begin_timestamp = self._optional_int(raw_stats.get("monthlyBeginTs"))
        month_end_timestamp = self._optional_int(raw_stats.get("monthlyEndTs"))
        all_day_rows = self._build_daily_wan_usage_rows(
            raw_stats,
            month_begin_timestamp=month_begin_timestamp,
            is_current=True,
            time_zone=time_zone,
        )
        week_rows = (
            self._build_week_rows(
                all_day_rows,
                detail=detail,
                is_current=True,
                time_zone=time_zone,
            )
            if detail == "weekly"
            else ()
        )
        day_rows = all_day_rows if detail == "daily" else ()

        return (
            FirewallaWanDataUsageRow(
                time_period=FirewallaWanDataUsagePeriod(
                    kind="month",
                    begin_timestamp=month_begin_timestamp,
                    end_timestamp=month_end_timestamp,
                    anchor_timestamp=month_begin_timestamp,
                    is_partial=True,
                    boundary_source="firewalla_explicit_bounds",
                ),
                usage=usage,
                detail=detail if week_rows or day_rows else "summary",
                weeks=week_rows,
                days=day_rows,
            ),
            all_day_rows,
        )

    def _build_history_month_wan_usage_row(
        self,
        raw_period: dict[str, object],
        *,
        detail: str,
        time_zone: tzinfo,
    ) -> tuple[FirewallaWanDataUsageRow, tuple[FirewallaWanDataUsageRow, ...]] | None:
        """Build one historical monthly WAN data-usage row."""
        raw_stats = raw_period.get("stats")
        if not isinstance(raw_stats, dict):
            return None

        usage = self._build_wan_usage(raw_stats)
        if usage is None:
            return None

        month_anchor_timestamp = self._optional_int(raw_period.get("ts"))
        all_day_rows = self._build_daily_wan_usage_rows(
            raw_stats,
            month_begin_timestamp=month_anchor_timestamp,
            is_current=False,
            time_zone=time_zone,
        )
        week_rows = (
            self._build_week_rows(
                all_day_rows,
                detail=detail,
                is_current=False,
                time_zone=time_zone,
            )
            if detail == "weekly"
            else ()
        )
        day_rows = all_day_rows if detail == "daily" else ()
        begin_timestamp, end_timestamp = self._derive_month_bounds(
            month_anchor_timestamp,
            time_zone=time_zone,
        )

        return (
            FirewallaWanDataUsageRow(
                time_period=FirewallaWanDataUsagePeriod(
                    kind="month",
                    begin_timestamp=begin_timestamp,
                    end_timestamp=end_timestamp,
                    anchor_timestamp=month_anchor_timestamp,
                    is_partial=False,
                    boundary_source="firewalla_month_bucket",
                ),
                usage=usage,
                detail=detail if week_rows or day_rows else "summary",
                weeks=week_rows,
                days=day_rows,
            ),
            all_day_rows,
        )

    def _build_daily_wan_usage_rows(
        self,
        raw_stats: dict[str, object],
        *,
        month_begin_timestamp: int | None,
        is_current: bool,
        time_zone: tzinfo,
    ) -> tuple[FirewallaWanDataUsageRow, ...]:
        """Build daily WAN data-usage rows from monthly samples."""
        if month_begin_timestamp is None:
            return ()

        download_by_timestamp = {
            sample.timestamp: sample.value
            for sample in self._build_wan_usage_samples(raw_stats.get("download"))
        }
        upload_by_timestamp = {
            sample.timestamp: sample.value
            for sample in self._build_wan_usage_samples(raw_stats.get("upload"))
        }
        ordered_sample_timestamps = sorted(
            set(download_by_timestamp) | set(upload_by_timestamp)
        )
        if not ordered_sample_timestamps:
            return ()

        month_start_local = self._local_datetime(month_begin_timestamp, time_zone)

        rows: list[FirewallaWanDataUsageRow] = []
        for day_index, sample_timestamp in enumerate(ordered_sample_timestamps):
            day_begin_local = month_start_local + timedelta(days=day_index)
            day_end_local = day_begin_local + timedelta(days=1)
            begin_timestamp = int(day_begin_local.astimezone(UTC).timestamp())
            end_timestamp = int(day_end_local.astimezone(UTC).timestamp())
            rows.append(
                FirewallaWanDataUsageRow(
                    time_period=FirewallaWanDataUsagePeriod(
                        kind="day",
                        begin_timestamp=begin_timestamp,
                        end_timestamp=end_timestamp,
                        anchor_timestamp=begin_timestamp,
                        is_partial=(
                            is_current
                            and day_index == len(ordered_sample_timestamps) - 1
                        ),
                        boundary_source="derived_local_day_from_firewalla_samples",
                    ),
                    usage=FirewallaWanDataUsage(
                        download_bytes=download_by_timestamp.get(sample_timestamp),
                        upload_bytes=upload_by_timestamp.get(sample_timestamp),
                    ),
                )
            )

        return tuple(reversed(rows))

    def _build_current_day_row(
        self,
        day_rows: tuple[FirewallaWanDataUsageRow, ...],
    ) -> FirewallaWanDataUsageRow | None:
        """Return the latest current-day row when one is available."""
        return day_rows[0] if day_rows else None

    def _build_current_week_row(
        self,
        day_rows: tuple[FirewallaWanDataUsageRow, ...],
        *,
        detail: str,
        time_zone: tzinfo,
    ) -> FirewallaWanDataUsageRow | None:
        """Return the latest current-week row when one is available."""
        week_rows = self._build_week_rows(
            day_rows,
            detail=detail,
            is_current=True,
            time_zone=time_zone,
        )
        return week_rows[0] if week_rows else None

    def _build_history_day_rows(
        self,
        day_rows: tuple[FirewallaWanDataUsageRow, ...],
        *,
        history_count: int,
    ) -> tuple[FirewallaWanDataUsageRow, ...]:
        """Return the requested trailing historical day rows."""
        return day_rows[:history_count] if history_count > 0 else ()

    def _build_history_week_rows(
        self,
        day_rows: tuple[FirewallaWanDataUsageRow, ...],
        *,
        history_count: int,
        detail: str,
        time_zone: tzinfo,
    ) -> tuple[FirewallaWanDataUsageRow, ...]:
        """Return the requested trailing historical week rows."""
        week_rows = self._build_week_rows(
            day_rows,
            detail=detail,
            is_current=False,
            time_zone=time_zone,
        )
        return week_rows[:history_count] if history_count > 0 else ()

    def _build_week_rows(
        self,
        day_rows: tuple[FirewallaWanDataUsageRow, ...],
        *,
        detail: str,
        is_current: bool,
        time_zone: tzinfo,
    ) -> tuple[FirewallaWanDataUsageRow, ...]:
        """Build week rows from day rows using a configurable local week start."""
        if not day_rows:
            return ()

        grouped_days: dict[datetime, list[FirewallaWanDataUsageRow]] = {}
        for day_row in sorted(
            day_rows,
            key=lambda row: row.time_period.begin_timestamp or 0,
        ):
            begin_timestamp = day_row.time_period.begin_timestamp
            if begin_timestamp is None:
                continue
            day_begin_local = self._local_datetime(begin_timestamp, time_zone)
            week_start_date = day_begin_local.date() - timedelta(
                days=(day_begin_local.weekday() - _WEEK_START_MONDAY) % 7
            )
            week_start_local = datetime.combine(
                week_start_date,
                time.min,
                tzinfo=time_zone,
            )
            grouped_days.setdefault(week_start_local, []).append(day_row)

        week_rows: list[FirewallaWanDataUsageRow] = []
        latest_week_start = max(grouped_days) if grouped_days else None
        for week_start_local, grouped_row_days in grouped_days.items():
            if not grouped_row_days:
                continue
            if not is_current and len(grouped_row_days) < 7:
                continue

            week_end_local = week_start_local + timedelta(days=7)
            begin_timestamp = int(week_start_local.astimezone(UTC).timestamp())
            end_timestamp = int(week_end_local.astimezone(UTC).timestamp())
            week_rows.append(
                FirewallaWanDataUsageRow(
                    time_period=FirewallaWanDataUsagePeriod(
                        kind="week",
                        begin_timestamp=begin_timestamp,
                        end_timestamp=end_timestamp,
                        anchor_timestamp=begin_timestamp,
                        is_partial=is_current and week_start_local == latest_week_start,
                        boundary_source="derived_local_week_monday_start",
                    ),
                    usage=FirewallaWanDataUsage(
                        download_bytes=sum(
                            day_row.usage.download_bytes or 0
                            for day_row in grouped_row_days
                        ),
                        upload_bytes=sum(
                            day_row.usage.upload_bytes or 0
                            for day_row in grouped_row_days
                        ),
                    ),
                    detail="daily" if detail == "daily" else "summary",
                    days=(tuple(grouped_row_days) if detail == "daily" else ()),
                )
            )

        return tuple(
            sorted(
                week_rows,
                key=lambda row: row.time_period.begin_timestamp or 0,
                reverse=True,
            )
        )

    def _derive_month_bounds(
        self,
        month_begin_timestamp: int | None,
        *,
        time_zone: tzinfo,
    ) -> tuple[int | None, int | None]:
        """Derive one local month window from its local start timestamp."""
        if month_begin_timestamp is None:
            return None, None

        month_start_local = self._local_datetime(month_begin_timestamp, time_zone)
        next_month_local = self._next_month_start(month_start_local)
        return (
            int(month_start_local.astimezone(UTC).timestamp()),
            int(next_month_local.astimezone(UTC).timestamp()),
        )

    @staticmethod
    def _next_month_start(current_month_start: datetime) -> datetime:
        """Return the next local calendar month start."""
        if current_month_start.month == 12:
            return current_month_start.replace(
                year=current_month_start.year + 1,
                month=1,
                day=1,
            )
        return current_month_start.replace(month=current_month_start.month + 1, day=1)

    @staticmethod
    def _local_datetime(timestamp: int, time_zone: tzinfo) -> datetime:
        """Return one timestamp converted into the requested local timezone."""
        return datetime.fromtimestamp(timestamp, UTC).astimezone(time_zone)

    def _build_wan_usage(
        self,
        raw_stats: object,
    ) -> FirewallaWanDataUsage | None:
        """Build normalized WAN data-usage totals from raw stats."""
        if not isinstance(raw_stats, dict):
            return None

        return FirewallaWanDataUsage(
            download_bytes=self._optional_int(raw_stats.get("totalDownload")),
            upload_bytes=self._optional_int(raw_stats.get("totalUpload")),
        )

    def _build_wan_usage_samples(
        self,
        raw_samples: object,
    ) -> tuple[FirewallaWanDataUsageSample, ...]:
        """Build normalized WAN data-usage samples from a raw list payload."""
        if not isinstance(raw_samples, list):
            return ()

        samples: list[FirewallaWanDataUsageSample] = []
        for raw_sample in raw_samples:
            if not isinstance(raw_sample, list) or len(raw_sample) < 2:
                continue
            timestamp = self._optional_int(raw_sample[0])
            value = self._optional_int(raw_sample[1])
            if timestamp is None or value is None:
                continue
            samples.append(
                FirewallaWanDataUsageSample(
                    timestamp=timestamp,
                    value=value,
                )
            )

        return tuple(samples)

    def _build_wan_events(
        self,
        raw_events: object,
        *,
        wan_uuid: str | None,
    ) -> tuple[FirewallaWanEvent, ...]:
        """Build normalized WAN events from one raw list payload."""
        if not isinstance(raw_events, list):
            return ()

        events: list[FirewallaWanEvent] = []
        for raw_event in raw_events:
            if not isinstance(raw_event, dict):
                continue
            if (event := self._build_wan_event(raw_event)) is None:
                continue
            if wan_uuid is not None and not self._wan_event_matches_wan(
                event,
                wan_uuid,
            ):
                continue
            events.append(event)

        return tuple(events)

    def _build_wan_event(
        self,
        raw_event: dict[str, object],
    ) -> FirewallaWanEvent | None:
        """Build one normalized WAN event from one raw record."""
        event_type = raw_event.get("event_type")
        if not isinstance(event_type, str) or not event_type:
            return None

        timestamp_ms = self._optional_int(raw_event.get("ts"))
        if timestamp_ms is None:
            return None
        timestamp = timestamp_ms / 1000

        raw_labels = raw_event.get("labels")
        labels = raw_labels if isinstance(raw_labels, dict) else {}

        if event_type == "state":
            family = raw_event.get("state_type")
            if not isinstance(family, str) or (
                family not in _SUPPORTED_WAN_EVENT_STATE_FAMILIES
            ):
                return None

            wan_statuses = self._build_wan_event_statuses(labels.get("wanStatus"))
            changed_interface = self._optional_string(labels.get("changedInterface"))
            wan_uuid, wan_name = self._resolve_wan_event_identity(
                labels=labels,
                wan_statuses=wan_statuses,
                interface_key=changed_interface,
            )
            return FirewallaWanEvent(
                family=family,
                event_type=event_type,
                timestamp=timestamp,
                value=self._optional_number(raw_event.get("state_value")),
                previous_value=self._optional_number(raw_event.get("prev_state_value")),
                ok_value=self._optional_number(labels.get("ok_value")),
                state_key=self._optional_string(raw_event.get("state_key")),
                wan_uuid=wan_uuid,
                wan_name=wan_name,
                active=self._normalized_bool(labels.get("active")),
                ready=self._normalized_bool(labels.get("ready")),
                changed_interface=changed_interface,
                primary_interface=self._optional_string(labels.get("primaryInterface")),
                wan_type=self._optional_string(labels.get("wanType")),
                wan_switched=self._normalized_bool(labels.get("wanSwitched")),
                name_server=self._optional_string(labels.get("name_server")),
                dns_test_domain=self._optional_string(labels.get("dns_test_domain")),
                wan_interface_address=self._optional_string(
                    labels.get("wan_intf_address")
                ),
                failures=self._build_wan_event_failures(labels.get("failures")),
                wan_statuses=wan_statuses,
            )

        if event_type == "action":
            family = raw_event.get("action_type")
            if not isinstance(family, str) or (
                family not in _SUPPORTED_WAN_EVENT_ACTION_FAMILIES
            ):
                return None

            # Derived from the name rather than compared against one family: a
            # single equality would classify every family beyond ping_RTT as a
            # loss rate, which is wrong for dns_RTT and http_RTT and would have
            # shipped the moment the filter set was widened.
            measurement_kind = "rtt" if family.endswith("_RTT") else "lossrate"
            return FirewallaWanEvent(
                family=family,
                event_type=event_type,
                timestamp=timestamp,
                value=self._optional_number(raw_event.get("action_value")),
                wan_uuid=self._optional_string(labels.get(_RAW_WAN_INTERFACE_UUID_KEY)),
                wan_name=self._optional_string(labels.get(_RAW_WAN_INTERFACE_NAME_KEY)),
                target=self._optional_string(labels.get("target")),
                measurement_kind=measurement_kind,
                measurement_value=self._optional_float(labels.get(measurement_kind)),
                threshold_value=self._optional_float(
                    labels.get(f"{measurement_kind}Limit")
                ),
            )

        return None

    def _build_wan_event_failures(
        self,
        raw_failures: object,
    ) -> tuple[FirewallaWanEventFailure, ...]:
        """Build normalized WAN event failures from a raw list payload."""
        if not isinstance(raw_failures, list):
            return ()

        failures: list[FirewallaWanEventFailure] = []
        for raw_failure in raw_failures:
            if not isinstance(raw_failure, dict):
                continue
            failure_type = self._optional_string(raw_failure.get("type"))
            if failure_type is None:
                continue
            failures.append(
                FirewallaWanEventFailure(
                    type=failure_type,
                    target=self._optional_string(raw_failure.get("target")),
                )
            )

        return tuple(failures)

    def _build_wan_event_statuses(
        self,
        raw_statuses: object,
    ) -> tuple[FirewallaWanEventStatus, ...]:
        """Build normalized WAN interface statuses from a raw mapping."""
        if not isinstance(raw_statuses, dict):
            return ()

        statuses: list[FirewallaWanEventStatus] = []
        for interface_key, raw_status in raw_statuses.items():
            if not isinstance(interface_key, str) or not interface_key:
                continue
            if not isinstance(raw_status, dict):
                continue
            statuses.append(
                FirewallaWanEventStatus(
                    interface_key=interface_key,
                    wan_uuid=self._optional_string(
                        raw_status.get(_RAW_WAN_INTERFACE_UUID_KEY)
                    ),
                    wan_name=self._optional_string(
                        raw_status.get(_RAW_WAN_INTERFACE_NAME_KEY)
                    ),
                    active=self._normalized_bool(raw_status.get("active")),
                    ready=self._normalized_bool(raw_status.get("ready")),
                    ip4_addresses=self._normalized_string_list(raw_status.get("ip4s")),
                    seq=self._optional_int(raw_status.get("seq")),
                )
            )

        return tuple(
            sorted(statuses, key=lambda status: status.interface_key.casefold())
        )

    def _resolve_wan_event_identity(
        self,
        *,
        labels: dict[str, object],
        wan_statuses: tuple[FirewallaWanEventStatus, ...],
        interface_key: str | None,
    ) -> tuple[str | None, str | None]:
        """Resolve the primary WAN identity for one event when Firewalla exposes one."""
        wan_uuid = self._optional_string(labels.get(_RAW_WAN_INTERFACE_UUID_KEY))
        wan_name = self._optional_string(labels.get(_RAW_WAN_INTERFACE_NAME_KEY))
        if wan_uuid is not None or wan_name is not None:
            return wan_uuid, wan_name

        if interface_key is not None:
            matched_status = next(
                (
                    status
                    for status in wan_statuses
                    if status.interface_key == interface_key
                ),
                None,
            )
            if matched_status is not None:
                return matched_status.wan_uuid, matched_status.wan_name

        if len(wan_statuses) == 1:
            return wan_statuses[0].wan_uuid, wan_statuses[0].wan_name

        return None, None

    def _wan_event_matches_wan(
        self,
        event: FirewallaWanEvent,
        wan_uuid: str,
    ) -> bool:
        """Return whether one normalized event applies to the selected WAN."""
        return event.wan_uuid == wan_uuid or any(
            status.wan_uuid == wan_uuid for status in event.wan_statuses
        )

    def _build_usage_history_view(
        self,
        raw_payload: object,
        *,
        target: FirewallaUsageHistoryTarget,
        begin_timestamp: int,
        end_timestamp: int,
        granularity: str,
        include_intervals: bool,
        app_ids: tuple[str, ...] | None,
    ) -> FirewallaUsageHistoryView:
        """Build one normalized usage-history response from raw payload data."""
        payload = raw_payload if isinstance(raw_payload, dict) else {}
        return FirewallaUsageHistoryView(
            target=target,
            begin_timestamp=begin_timestamp,
            end_timestamp=end_timestamp,
            granularity=granularity,
            app_ids=app_ids,
            internet=self._build_usage_history_metric(
                payload.get("internetTimeUsage"),
                include_intervals=include_intervals,
            ),
            app_totals=self._build_usage_history_metric(
                payload.get("appTimeUsageTotal"),
                include_intervals=include_intervals,
            ),
            apps=self._build_usage_history_entries(
                payload.get("appTimeUsage"),
                include_intervals=include_intervals,
            ),
            categories=self._build_usage_history_entries(
                payload.get("categoryTimeUsage"),
                include_intervals=include_intervals,
            ),
        )

    def _build_usage_history_entries(
        self,
        raw_entries: object,
        *,
        include_intervals: bool,
    ) -> tuple[FirewallaUsageHistoryEntry, ...]:
        """Build normalized usage-history entries from a raw keyed section."""
        if not isinstance(raw_entries, dict):
            return ()

        entries: list[FirewallaUsageHistoryEntry] = []
        for key, raw_entry in raw_entries.items():
            if not isinstance(key, str) or not key or not isinstance(raw_entry, dict):
                continue
            if (
                metric := self._build_usage_history_metric(
                    raw_entry,
                    include_intervals=include_intervals,
                )
            ) is None:
                continue
            entries.append(
                FirewallaUsageHistoryEntry(
                    key=key,
                    metric=metric,
                )
            )

        return tuple(sorted(entries, key=lambda entry: entry.key.casefold()))

    def _build_usage_history_metric(
        self,
        raw_metric: object,
        *,
        include_intervals: bool,
    ) -> FirewallaUsageHistoryMetric | None:
        """Build one normalized usage-history metric from raw payload data."""
        if not isinstance(raw_metric, dict):
            return None

        return FirewallaUsageHistoryMetric(
            category=(
                category
                if isinstance((category := raw_metric.get("category")), str)
                and category
                else None
            ),
            total_minutes=self._optional_int(raw_metric.get("totalMins")),
            unique_minutes=self._optional_int(raw_metric.get("uniqueMins")),
            slots=self._build_usage_history_slots(raw_metric.get("slots")),
            intervals=(
                self._build_usage_history_intervals(raw_metric.get("intervals"))
                if include_intervals
                else ()
            ),
            devices=self._build_usage_history_devices(
                raw_metric.get("devices"),
                include_intervals=include_intervals,
            ),
        )

    def _build_usage_history_slots(
        self, raw_slots: object
    ) -> tuple[FirewallaUsageHistorySlot, ...]:
        """Build normalized usage-history slots from a raw slot mapping."""
        if not isinstance(raw_slots, dict):
            return ()

        slots: list[FirewallaUsageHistorySlot] = []
        for raw_timestamp, raw_slot in raw_slots.items():
            timestamp = self._optional_int(raw_timestamp)
            if timestamp is None or not isinstance(raw_slot, dict):
                continue
            slots.append(
                FirewallaUsageHistorySlot(
                    timestamp=timestamp,
                    total_minutes=self._optional_int(raw_slot.get("totalMins")),
                    unique_minutes=self._optional_int(raw_slot.get("uniqueMins")),
                )
            )

        return tuple(sorted(slots, key=lambda slot: slot.timestamp))

    def _build_usage_history_intervals(
        self, raw_intervals: object
    ) -> tuple[FirewallaUsageHistoryInterval, ...]:
        """Build normalized usage-history intervals from a raw list payload."""
        if not isinstance(raw_intervals, list):
            return ()

        intervals: list[FirewallaUsageHistoryInterval] = []
        for raw_interval in raw_intervals:
            if not isinstance(raw_interval, dict):
                continue
            begin_timestamp = self._optional_int(raw_interval.get("begin"))
            end_timestamp = self._optional_int(raw_interval.get("end"))
            if begin_timestamp is None or end_timestamp is None:
                continue
            intervals.append(
                FirewallaUsageHistoryInterval(
                    begin_timestamp=begin_timestamp,
                    end_timestamp=end_timestamp,
                )
            )

        return tuple(
            sorted(
                intervals,
                key=lambda interval: (
                    interval.begin_timestamp,
                    interval.end_timestamp,
                ),
            )
        )

    def _build_usage_history_devices(
        self,
        raw_devices: object,
        *,
        include_intervals: bool,
    ) -> tuple[FirewallaUsageHistoryDeviceUsage, ...]:
        """Build normalized host interval breakdowns from a raw mapping."""
        if not isinstance(raw_devices, dict):
            return ()

        host_name_by_id = (
            {host.mac: host.host_name for host in self.coordinator.data.hosts}
            if self.coordinator.data is not None
            else {}
        )
        devices: list[FirewallaUsageHistoryDeviceUsage] = []
        for device_id, raw_device in raw_devices.items():
            if not isinstance(device_id, str) or not device_id:
                continue
            if not isinstance(raw_device, dict):
                continue
            devices.append(
                FirewallaUsageHistoryDeviceUsage(
                    device_id=device_id,
                    device_name=host_name_by_id.get(device_id),
                    total_minutes=self._optional_int(raw_device.get("totalMins")),
                    unique_minutes=self._optional_int(raw_device.get("uniqueMins")),
                    intervals=(
                        self._build_usage_history_intervals(raw_device.get("intervals"))
                        if include_intervals
                        else ()
                    ),
                )
            )

        return tuple(sorted(devices, key=lambda device: device.device_id.casefold()))

    def _optional_int(self, value: object) -> int | None:
        """Return an integer when one can be honestly derived.

        Delegates to the shared coercion policy so the manager cannot read a
        field differently from the client or the services layer.
        """
        return normalized_int(value)

    def _optional_float(self, value: object) -> float | None:
        """Return a float when one can be honestly derived."""
        return normalized_float(value)

    def _optional_number(self, value: object) -> int | float | None:
        """Return an int or float when one can be honestly derived."""
        return normalized_number(value)

    def _normalized_bool(self, value: object) -> bool | None:
        """Return a normalized boolean from a Firewalla field when possible."""
        return normalized_bool(value)

    def _optional_string(self, value: object) -> str | None:
        """Return a non-empty stripped string when one is present."""
        return normalized_string(value)

    def _normalized_string_list(self, value: object) -> tuple[str, ...]:
        """Return a stable tuple of non-empty strings from one raw list."""
        if not isinstance(value, list):
            return ()

        normalized_values = []
        for item in value:
            if not isinstance(item, str):
                continue
            stripped_value = item.strip()
            if not stripped_value:
                continue
            normalized_values.append(stripped_value)

        return tuple(normalized_values)

    def build_device_info(self) -> DeviceInfo:
        """Build the license-anchored device entry for this config entry."""
        system_info = self.system_info
        return DeviceInfo(
            identifiers={
                (DOMAIN, self.entry.unique_id or self.entry.data[CONF_LICENSE])
            },
            manufacturer=MANUFACTURER,
            model=system_info.model,
            name=system_info.name,
            serial_number=system_info.serial_number,
            sw_version=system_info.software_version,
        )

    def build_primary_device_identifier(self) -> tuple[str, str]:
        """Build the stable identifier for the primary Firewalla device."""
        return (DOMAIN, self.entry.unique_id or self.entry.data[CONF_LICENSE])

    def build_tracked_client_device_identifier(self, mac: str) -> tuple[str, str]:
        """Build the stable identifier for one tracked client device."""
        return (
            DOMAIN,
            (
                f"{self.entry.unique_id or self.entry.data[CONF_LICENSE]}"
                f"_tracked_client_{dr.format_mac(mac)}"
            ),
        )

    def _build_tracked_client_device_name(
        self, mac: str, host: FirewallaHostRuntime | None
    ) -> str:
        """Build the default device name for one tracked client."""
        if host is not None and host.host_name:
            return host.host_name
        return f"{_TRACKED_CLIENT_DEVICE_NAME_PREFIX} {dr.format_mac(mac)}"

    def _is_entry_owned_identifiers(self, identifiers: set[tuple[str, str]]) -> bool:
        """Return whether a device's identifiers belong to this config entry."""
        primary_identifier = self.build_primary_device_identifier()
        entry_key = primary_identifier[1]
        tracked_client_prefix = f"{entry_key}_tracked_client_"
        ap_prefix = f"{entry_key}_ap_"
        return any(
            identifier == primary_identifier
            or (
                identifier[0] == DOMAIN
                and (
                    identifier[1].startswith(tracked_client_prefix)
                    or identifier[1].startswith(ap_prefix)
                )
            )
            for identifier in identifiers
        )

    def build_tracked_client_device_info(
        self, mac: str, host: FirewallaHostRuntime | None
    ) -> DeviceInfo:
        """Build the device info identity for one tracked client."""
        formatted_mac = dr.format_mac(mac)
        identifier = self.build_tracked_client_device_identifier(mac)
        name = self._build_tracked_client_device_name(mac, host)
        connection = (dr.CONNECTION_NETWORK_MAC, formatted_mac)
        device_registry = dr.async_get(self.coordinator.hass)
        own_device = async_get_entry_device(
            device_registry, identifier, self.entry.entry_id
        )
        other = find_other_device_with_connection(
            device_registry,
            connection,
            own_device.id if own_device is not None else "",
            config_entry_id=self.entry.entry_id,
        )
        if other is not None:
            return DeviceInfo(
                identifiers={identifier},
                manufacturer=MANUFACTURER,
                model=_TRACKED_CLIENT_DEVICE_MODEL,
                name=name,
                serial_number=formatted_mac,
            )
        return DeviceInfo(
            identifiers={identifier},
            connections={connection},
            manufacturer=MANUFACTURER,
            model=_TRACKED_CLIENT_DEVICE_MODEL,
            name=name,
            serial_number=formatted_mac,
        )

    def build_auto_tracker_device_info(
        self, mac: str, host: FirewallaHostRuntime | None
    ) -> DeviceInfo:
        """Build device info for an automatic tracker without creating a picked device.

        Preserves any pre-existing entry-owned device link on HA 2026.12+,
        otherwise associates via MAC connection only.
        """
        hass = self.coordinator.hass
        entity_registry = er.async_get(hass)
        device_registry = dr.async_get(hass)
        unique_id = self.build_entity_unique_id(
            object_id=mac, suffix=ENTITY_SUFFIX_DEVICE_TRACKER
        )
        entity_id = entity_registry.async_get_entity_id(
            PLATFORM_DEVICE_TRACKER, DOMAIN, unique_id
        )
        if (
            entity_id is not None
            and (entity_entry := entity_registry.async_get(entity_id)) is not None
            and entity_entry.device_id is not None
        ):
            attached_device = device_registry.async_get(entity_entry.device_id)
            if isinstance(attached_device, dr.DeviceEntry) and device_belongs_to_entry(
                attached_device, self.entry.entry_id
            ):
                if attached_device.identifiers:
                    return DeviceInfo(identifiers=attached_device.identifiers)
                if attached_device.connections:
                    return DeviceInfo(connections=attached_device.connections)

        formatted_mac = dr.format_mac(mac)
        if not formatted_mac:
            return DeviceInfo()
        connection = (dr.CONNECTION_NETWORK_MAC, formatted_mac)
        existing = async_get_entry_device_by_connection(
            device_registry, connection, self.entry.entry_id
        )
        if existing is not None:
            if existing.identifiers:
                return DeviceInfo(identifiers=existing.identifiers)
            return DeviceInfo(connections={connection})
        device_name = (
            (host.dns_hostname if host is not None and host.dns_hostname else None)
            or (host.host_name if host is not None and host.host_name else None)
            or formatted_mac
        )
        return DeviceInfo(connections={connection}, name=device_name)

    def async_ensure_primary_device(self) -> dr.DeviceEntry:
        """Ensure the primary Firewalla device exists in the device registry."""
        system_info = self.system_info
        return dr.async_get(self.coordinator.hass).async_get_or_create(
            config_entry_id=self.entry.entry_id,
            identifiers={self.build_primary_device_identifier()},
            manufacturer=MANUFACTURER,
            model=system_info.model,
            name=system_info.name,
            serial_number=system_info.serial_number,
            sw_version=system_info.software_version,
        )

    def async_reconcile_primary_device_macs(
        self,
        router_device: dr.DeviceEntry | None = None,
    ) -> None:
        """Ensure the primary Firewalla device carries its physical port MACs.

        On the single-entry device model (Home Assistant 2026.10+), connections
        are unique per config entry, so adding physical port MACs cannot merge
        with or collide against another integration's device. On older
        multi-entry Core, keep existing behavior untouched.
        """
        if not hasattr(dr.DeviceEntry, "config_entry_id"):
            return

        if router_device is None:
            router_device = self.async_ensure_primary_device()

        candidate_connections: set[tuple[str, str]] = set()
        for port_state in self.get_system_ports().values():
            formatted_mac = _valid_formatted_mac(port_state.mac)
            if formatted_mac is not None:
                candidate_connections.add((dr.CONNECTION_NETWORK_MAC, formatted_mac))

        missing_connections = candidate_connections - router_device.connections
        if not missing_connections:
            self._prune_logged_skipped_macs("primary", set())
            return

        device_registry = dr.async_get(self.coordinator.hass)
        connections_to_add: set[tuple[str, str]] = set()
        active_primary_keys: set[tuple[str, str]] = set()
        for connection in sorted(missing_connections):
            existing = find_other_device_with_connection(
                device_registry,
                connection,
                router_device.id,
                config_entry_id=self.entry.entry_id,
            )
            if existing is not None:
                mac = connection[1]
                key = ("primary", mac)
                active_primary_keys.add(key)
                if key not in self._logged_skipped_macs:
                    self._logged_skipped_macs.add(key)
                    LOGGER.debug(
                        "Skipping MAC connection for primary Firewalla device; "
                        "already owned by another device"
                    )
                continue
            connections_to_add.add(connection)

        self._prune_logged_skipped_macs("primary", active_primary_keys)

        if not connections_to_add:
            return

        device_registry.async_update_device(
            router_device.id,
            new_connections={*router_device.connections, *connections_to_add},
        )

    def async_reconcile_tracked_client_devices(
        self,
        selected_macs: tuple[str, ...],
        hosts: tuple[FirewallaHostRuntime, ...],
    ) -> None:
        """Create, update, and prune tracked-client devices for device trackers."""
        device_registry = dr.async_get(self.coordinator.hass)
        router_device = self.async_ensure_primary_device()
        host_lookup = {host.mac: host for host in hosts}
        expected_identifiers = {
            self.build_tracked_client_device_identifier(mac) for mac in selected_macs
        }

        for mac in selected_macs:
            host = host_lookup.get(mac)
            device_name = self._build_tracked_client_device_name(mac, host)
            device = device_registry.async_get_or_create(
                config_entry_id=self.entry.entry_id,
                identifiers={self.build_tracked_client_device_identifier(mac)},
                manufacturer=MANUFACTURER,
                model=_TRACKED_CLIENT_DEVICE_MODEL,
                name=device_name,
                serial_number=dr.format_mac(mac),
                **via_device_kwargs(
                    router_device.id, self.build_primary_device_identifier()
                ),
            )

            if device.name_by_user is None and device.name != device_name:
                device_registry.async_update_device(
                    device.id,
                    name=device_name,
                    manufacturer=MANUFACTURER,
                    model=_TRACKED_CLIENT_DEVICE_MODEL,
                    serial_number=dr.format_mac(mac),
                    **via_device_kwargs(
                        router_device.id, self.build_primary_device_identifier()
                    ),
                )

        entry_key = self.entry.unique_id or self.entry.data[CONF_LICENSE]
        tracked_client_prefix = f"{entry_key}_tracked_client_"
        for device in dr.async_entries_for_config_entry(
            device_registry, self.entry.entry_id
        ):
            if self.build_primary_device_identifier() in device.identifiers:
                continue
            if any(
                identifier in expected_identifiers for identifier in device.identifiers
            ):
                continue
            # Only prune tracked-client devices owned by this reconciler;
            # AP/switch devices belong to the AP reconciler and any foreign
            # device linked via ScannerEntity is never touched here.
            if not any(
                identifier[0] == DOMAIN
                and identifier[1].startswith(tracked_client_prefix)
                for identifier in device.identifiers
            ):
                continue
            async_remove_entry_device(
                device_registry,
                device.id,
                self.entry.entry_id,
            )

    def build_ap_device_identifier(self, asset_id: str) -> tuple[str, str]:
        """Build the stable identifier for one AP7 access-point device."""
        return (
            DOMAIN,
            (
                f"{self.entry.unique_id or self.entry.data[CONF_LICENSE]}"
                f"_ap_{dr.format_mac(asset_id)}"
            ),
        )

    def _build_ap_device_name(self, ap: FirewallaAccessPoint) -> str:
        """Build the default device name for one access point."""
        if ap.name:
            return ap.name
        return f"AP {dr.format_mac(ap.asset_id)}"

    def _prune_logged_skipped_macs(
        self, scope: str, active_keys: set[tuple[str, str]]
    ) -> None:
        """Drop resolved collision keys for ``scope`` without touching others."""
        self._logged_skipped_macs = {
            key
            for key in self._logged_skipped_macs
            if key[0] != scope or key in active_keys
        }

    def async_reconcile_ap_devices(
        self,
        access_points: tuple[FirewallaAccessPoint, ...],
        *,
        prune: bool = True,
    ) -> None:
        """Create, update, and optionally prune AP7 access-point devices.

        AP and switch MACs join their device through guarded reconciliation
        only, never through entity ``device_info``: a connection already
        claimed by another device is skipped, never stolen, merged or
        reassigned.
        """
        device_registry = dr.async_get(self.coordinator.hass)
        router_device = self.async_ensure_primary_device()
        self.async_reconcile_primary_device_macs(router_device)
        expected_identifiers = {
            self.build_ap_device_identifier(ap.asset_id) for ap in access_points
        }

        wireless_manager = self.coordinator.wireless_manager
        active_asset_keys: set[tuple[str, str]] = set()

        for ap in access_points:
            device_name = self._build_ap_device_name(ap)
            device = device_registry.async_get_or_create(
                config_entry_id=self.entry.entry_id,
                identifiers={self.build_ap_device_identifier(ap.asset_id)},
                manufacturer=MANUFACTURER,
                model=ap.model or "fwap",
                name=device_name,
                serial_number=dr.format_mac(ap.asset_id),
                **via_device_kwargs(
                    router_device.id, self.build_primary_device_identifier()
                ),
            )

            if device.name_by_user is None and device.name != device_name:
                updated_device = device_registry.async_update_device(
                    device.id,
                    name=device_name,
                    manufacturer=MANUFACTURER,
                    model=ap.model or "fwap",
                    serial_number=dr.format_mac(ap.asset_id),
                    **via_device_kwargs(
                        router_device.id, self.build_primary_device_identifier()
                    ),
                )
                if updated_device is not None:
                    device = updated_device

            asset_mac = _valid_formatted_mac(ap.asset_id)
            if (
                asset_mac is None
                and wireless_manager is not None
                and (live := wireless_manager.get_access_point_live(ap.asset_id))
                is not None
            ):
                asset_mac = _valid_formatted_mac(live.mac)

            if asset_mac is not None:
                connection = (dr.CONNECTION_NETWORK_MAC, asset_mac)
                if connection not in device.connections:
                    existing = find_other_device_with_connection(
                        device_registry,
                        connection,
                        device.id,
                        config_entry_id=self.entry.entry_id,
                    )
                    if existing is not None:
                        key = ("asset", asset_mac)
                        active_asset_keys.add(key)
                        if key not in self._logged_skipped_macs:
                            self._logged_skipped_macs.add(key)
                            LOGGER.debug(
                                "Skipping MAC connection for Firewalla asset; "
                                "already owned by another device"
                            )
                    else:
                        device_registry.async_update_device(
                            device.id,
                            new_connections={*device.connections, connection},
                        )

        self._prune_logged_skipped_macs("asset", active_asset_keys)

        if not prune:
            return

        # Only prune AP/switch devices owned by this entry; leave the primary
        # box device, tracked-client devices, and any foreign devices
        # untouched. Without a confirmed APC asset inventory nothing is
        # pruned: an absent asset may be a degraded payload rather than a
        # retirement.
        if (
            wireless_manager is None
            or not wireless_manager.has_authoritative_apc_assets
        ):
            return
        entry_key = self.entry.unique_id or self.entry.data[CONF_LICENSE]
        ap_prefix = f"{entry_key}_ap_"
        for device in dr.async_entries_for_config_entry(
            device_registry, self.entry.entry_id
        ):
            if self.build_primary_device_identifier() in device.identifiers:
                continue
            if any(
                identifier in expected_identifiers for identifier in device.identifiers
            ):
                continue
            if not any(
                identifier[0] == DOMAIN and identifier[1].startswith(ap_prefix)
                for identifier in device.identifiers
            ):
                continue
            async_remove_entry_device(
                device_registry,
                device.id,
                self.entry.entry_id,
            )

    def build_entity_unique_id(self, *, object_id: str, suffix: str) -> str:
        """Build a multi-instance-safe unique ID for one entity surface."""
        return f"{self.entry.entry_id}_{object_id}_{suffix}"

    async def async_reconcile_rule_switch_entities(
        self, templates: tuple[FirewallaRuleTemplate, ...]
    ) -> None:
        """Remove stale rule-switch registry entries for deselected templates."""
        entity_registry = er.async_get(self.coordinator.hass)
        expected_unique_ids = {
            self.build_entity_unique_id(
                object_id=template.source_rule_id,
                suffix=ENTITY_SUFFIX_SWITCH,
            )
            for template in templates
        }

        for entity_entry in er.async_entries_for_config_entry(
            entity_registry,
            self.entry.entry_id,
        ):
            if (
                entity_entry.domain != PLATFORM_SWITCH
                or entity_entry.platform != DOMAIN
            ):
                continue
            if not entity_entry.unique_id.endswith(f"_{ENTITY_SUFFIX_SWITCH}"):
                continue
            if entity_entry.unique_id in expected_unique_ids:
                continue

            entity_registry.async_remove(entity_entry.entity_id)

    async def async_reconcile_device_tracker_entities(
        self,
        selected_macs: tuple[str, ...],
        *,
        wifi_client_trackers_enabled: bool = False,
        wired_client_trackers_enabled: bool = False,
        known_host_macs: frozenset[str] = frozenset(),
        wifi_station_macs: frozenset[str] = frozenset(),
    ) -> None:
        """Reconcile picked and automatic Wi-Fi/wired device tracker registry entries.

        Unpicked trackers are kept per D17:
        - Wi-Fi on: keep when MAC is in ``known_host_macs``.
        - Wi-Fi off, wired on: keep when MAC is in ``known_host_macs`` and not in
          ``wifi_station_macs`` (so former Wi-Fi auto trackers still prune).
        - Both off: remove all unpicked trackers.

        When an automatic tracker is removed and no entity from this config
        entry remains on its device, this entry is removed from that device
        (skipping primary, AP/switch, and tracked-client devices). On Home
        Assistant 2026.10+ (single config entry per device), removing the sole
        owner deletes the MAC-only device; on older multi-entry versions, only
        this entry's link is removed and other entries stay intact.
        """
        entity_registry = er.async_get(self.coordinator.hass)
        expected_unique_ids = {
            self.build_entity_unique_id(
                object_id=mac,
                suffix=ENTITY_SUFFIX_DEVICE_TRACKER,
            )
            for mac in selected_macs
        }
        prefix = f"{self.entry.entry_id}_"
        suffix = f"_{ENTITY_SUFFIX_DEVICE_TRACKER}"
        removed_device_ids: set[str] = set()
        auto_trackers_enabled = (
            wifi_client_trackers_enabled or wired_client_trackers_enabled
        )
        empty_inventory_skip = auto_trackers_enabled and not known_host_macs
        if empty_inventory_skip:
            LOGGER.debug(
                "Skipping stale automatic device tracker cleanup for entry %s "
                "because host inventory is empty",
                self.entry.entry_id,
            )

        for entity_entry in er.async_entries_for_config_entry(
            entity_registry,
            self.entry.entry_id,
        ):
            if (
                entity_entry.domain != PLATFORM_DEVICE_TRACKER
                or entity_entry.platform != DOMAIN
            ):
                continue
            if not entity_entry.unique_id.endswith(suffix):
                continue
            if entity_entry.unique_id in expected_unique_ids:
                if entity_entry.disabled_by == RegistryEntryDisabler.INTEGRATION:
                    entity_registry.async_update_entity(
                        entity_entry.entity_id, disabled_by=None
                    )
                if entity_entry.hidden_by == RegistryEntryHider.INTEGRATION:
                    entity_registry.async_update_entity(
                        entity_entry.entity_id, hidden_by=None
                    )
                continue

            if empty_inventory_skip:
                continue

            entry_mac = (
                entity_entry.unique_id[len(prefix) : -len(suffix)]
                if entity_entry.unique_id.startswith(prefix)
                else ""
            )
            formatted_mac = dr.format_mac(entry_mac) if entry_mac else ""
            if wifi_client_trackers_enabled and formatted_mac in known_host_macs:
                continue
            if (
                wired_client_trackers_enabled
                and not wifi_client_trackers_enabled
                and formatted_mac in known_host_macs
                and formatted_mac not in wifi_station_macs
            ):
                continue

            if entity_entry.device_id is not None:
                removed_device_ids.add(entity_entry.device_id)
            entity_registry.async_remove(entity_entry.entity_id)

        if removed_device_ids:
            device_registry = dr.async_get(self.coordinator.hass)
            for device_id in removed_device_ids:
                device = device_registry.async_get(device_id)
                if device is None or not device_belongs_to_entry(
                    device, self.entry.entry_id
                ):
                    continue
                if self._is_entry_owned_identifiers(device.identifiers):
                    continue
                has_remaining_entry_entity = any(
                    remaining.config_entry_id == self.entry.entry_id
                    for remaining in er.async_entries_for_device(
                        entity_registry,
                        device.id,
                        include_disabled_entities=True,
                    )
                )
                if not has_remaining_entry_entity:
                    async_remove_entry_device(
                        device_registry,
                        device.id,
                        self.entry.entry_id,
                    )

    async def async_reconcile_speed_test_sensor_entities(
        self, wan_uuids: tuple[str, ...]
    ) -> None:
        """Remove stale speed-test sensor entries for this config entry."""
        entity_registry = er.async_get(self.coordinator.hass)
        expected_unique_ids = {
            self.build_entity_unique_id(
                object_id=f"speed_test_{metric}_{wan_uuid}",
                suffix=ENTITY_SUFFIX_SENSOR,
            )
            for wan_uuid in wan_uuids
            for metric in ("download", "upload", "latency")
        }

        for entity_entry in er.async_entries_for_config_entry(
            entity_registry,
            self.entry.entry_id,
        ):
            if (
                entity_entry.domain != PLATFORM_SENSOR
                or entity_entry.platform != DOMAIN
            ):
                continue
            if not entity_entry.unique_id.endswith(f"_{ENTITY_SUFFIX_SENSOR}"):
                continue
            if "_speed_test_" not in entity_entry.unique_id:
                continue
            if entity_entry.unique_id in expected_unique_ids:
                continue

            entity_registry.async_remove(entity_entry.entity_id)

    async def async_reconcile_ap_entities(self, asset_ids: tuple[str, ...]) -> None:
        """Retain only AP status and Health entities; remove stale AP entries.

        Like every other destructive reconcile, pruning runs only against a
        confirmed inventory: without authoritative APC assets an absent asset
        may be a degraded payload rather than a retirement, so nothing is
        deleted. A real authoritative empty inventory still prunes.
        """
        wireless_manager = self.coordinator.wireless_manager
        if (
            wireless_manager is None
            or not wireless_manager.has_authoritative_apc_assets
        ):
            return
        entity_registry = er.async_get(self.coordinator.hass)
        expected_unique_ids: set[str] = set()
        for asset_id in asset_ids:
            expected_unique_ids.add(
                self.build_entity_unique_id(
                    object_id=f"ap_{asset_id}_system_status",
                    suffix=ENTITY_SUFFIX_BINARY_SENSOR,
                )
            )
            if (
                wireless_manager is not None
                and wireless_manager.get_access_point(asset_id) is not None
                and wireless_manager.is_access_point(asset_id)
            ):
                expected_unique_ids.add(
                    self.build_entity_unique_id(
                        object_id=f"ap_{asset_id}_health",
                        suffix=ENTITY_SUFFIX_BINARY_SENSOR,
                    )
                )

        for entity_entry in er.async_entries_for_config_entry(
            entity_registry,
            self.entry.entry_id,
        ):
            if entity_entry.platform != DOMAIN:
                continue
            if not entity_entry.unique_id.startswith(f"{self.entry.entry_id}_ap_"):
                continue
            if entity_entry.unique_id in expected_unique_ids:
                continue

            entity_registry.async_remove(entity_entry.entity_id)

    async def async_reconcile_switch_health_entities(self) -> None:
        """Retain Switch Health entities for configured switches; prune retired.

        Pruning runs only against a confirmed inventory: without authoritative
        APC assets nothing is deleted. A registered Switch Health survives
        while its switch stays configured, even with a missing model or
        without live data; only an asset confirmed absent from an
        authoritative inventory, or confirmed to be a non-switch AP model,
        loses its health entity. The scope stays tight to this entry's
        switch health rows so rule and SSID switches are never touched.
        """
        wireless_manager = self.coordinator.wireless_manager
        if (
            wireless_manager is None
            or not wireless_manager.has_authoritative_apc_assets
        ):
            return
        entity_registry = er.async_get(self.coordinator.hass)
        access_points = {ap.asset_id: ap for ap in wireless_manager.get_access_points()}
        expected_unique_ids = {
            self.build_entity_unique_id(
                object_id=f"switch_{asset_id}_health",
                suffix=ENTITY_SUFFIX_BINARY_SENSOR,
            )
            for asset_id, ap in access_points.items()
            if wireless_manager.is_switch(asset_id) or ap.model is None
        }

        for entity_entry in er.async_entries_for_config_entry(
            entity_registry,
            self.entry.entry_id,
        ):
            if (
                entity_entry.domain != PLATFORM_BINARY_SENSOR
                or entity_entry.platform != DOMAIN
            ):
                continue
            if not entity_entry.unique_id.startswith(f"{self.entry.entry_id}_switch_"):
                continue
            if not entity_entry.unique_id.endswith(
                f"_health_{ENTITY_SUFFIX_BINARY_SENSOR}"
            ):
                continue
            if entity_entry.unique_id in expected_unique_ids:
                continue
            asset_id = entity_entry.unique_id[
                len(f"{self.entry.entry_id}_switch_") : -len(
                    f"_health_{ENTITY_SUFFIX_BINARY_SENSOR}"
                )
            ]
            if asset_id not in access_points:
                # Confirmed absent from an authoritative inventory.
                entity_registry.async_remove(entity_entry.entity_id)
                continue
            model = access_points[asset_id].model
            if isinstance(model, str) and model.lower().startswith("fwap"):
                # Confirmed to be a non-switch AP model.
                entity_registry.async_remove(entity_entry.entity_id)

    async def async_reconcile_ssid_entities(
        self, profile_uuids: tuple[str, ...]
    ) -> None:
        """Retain only SSID status and toggle entities; remove stale SSID entries."""
        entity_registry = er.async_get(self.coordinator.hass)
        expected_unique_ids = {
            self.build_entity_unique_id(
                object_id=f"ssid_{profile_uuid}",
                suffix=ENTITY_SUFFIX_BINARY_SENSOR,
            )
            for profile_uuid in profile_uuids
        } | {
            self.build_entity_unique_id(
                object_id=f"ssid_{profile_uuid}",
                suffix=ENTITY_SUFFIX_SWITCH,
            )
            for profile_uuid in profile_uuids
        }

        for entity_entry in er.async_entries_for_config_entry(
            entity_registry,
            self.entry.entry_id,
        ):
            if entity_entry.platform != DOMAIN:
                continue
            if not entity_entry.unique_id.startswith(f"{self.entry.entry_id}_ssid_"):
                continue
            if entity_entry.unique_id in expected_unique_ids:
                continue

            entity_registry.async_remove(entity_entry.entity_id)

    async def async_reconcile_network_entities(
        self, network_uuids: tuple[str, ...]
    ) -> None:
        """Remove stale network-status registry entries when networks are hidden."""
        entity_registry = er.async_get(self.coordinator.hass)
        expected_unique_ids = {
            self.build_entity_unique_id(
                object_id=f"network_{network_uuid}",
                suffix=ENTITY_SUFFIX_BINARY_SENSOR,
            )
            for network_uuid in network_uuids
        }

        for entity_entry in er.async_entries_for_config_entry(
            entity_registry,
            self.entry.entry_id,
        ):
            if (
                entity_entry.domain != PLATFORM_BINARY_SENSOR
                or entity_entry.platform != DOMAIN
            ):
                continue
            if not entity_entry.unique_id.endswith(f"_{ENTITY_SUFFIX_BINARY_SENSOR}"):
                continue
            if not entity_entry.unique_id.startswith(f"{self.entry.entry_id}_network_"):
                continue
            if entity_entry.unique_id in expected_unique_ids:
                continue

            entity_registry.async_remove(entity_entry.entity_id)
