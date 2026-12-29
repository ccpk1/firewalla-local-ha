"""Device tracker platform for Firewalla Local router-backed presence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.device_tracker import ScannerEntity  # type: ignore[attr-defined, unused-ignore]
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTR_DETAILS_TRUNCATED,
    ATTR_DEVICE_TRACKER_ACCESS_POINT,
    ATTR_DEVICE_TRACKER_AP_MAC,
    ATTR_DEVICE_TRACKER_AWAY_WINDOW_SECONDS,
    ATTR_DEVICE_TRACKER_BAND,
    ATTR_DEVICE_TRACKER_BSSID,
    ATTR_DEVICE_TRACKER_IS_WIRED,
    ATTR_DEVICE_TRACKER_SSID,
    ATTR_DEVICE_TRACKER_SWITCH_MAC,
    ATTR_DEVICE_TRACKER_SWITCH_PORT,
    ATTR_INTEGRATION,
    ATTR_SWITCH_NAME,
    ATTR_WATCHED_DEVICE_CONNECTION_TYPE,
    ATTR_WATCHED_DEVICE_HOST_GROUP,
    ATTR_WATCHED_DEVICE_DNS_DOMAIN,
    ATTR_WATCHED_DEVICE_DNS_FQDN,
    ATTR_WATCHED_DEVICE_DNS_HOSTNAME,
    ATTR_WATCHED_DEVICE_HOST_DEVICE_TYPE,
    ATTR_WATCHED_DEVICE_HOST_NAME,
    ATTR_WATCHED_DEVICE_IP_ADDRESS,
    ATTR_WATCHED_DEVICE_LAST_ACTIVE,
    ATTR_WATCHED_DEVICE_LAST_ACTIVE_TIMESTAMP,
    ATTR_WATCHED_DEVICE_NETWORK_NAME,
    DOMAIN,
    ENTITY_SUFFIX_DEVICE_TRACKER,
    PLATFORM_DEVICE_TRACKER,
    TRANS_KEY_ENTITY_DEVICE_TRACKER_AUTO_PRESENCE,
    TRANS_KEY_ENTITY_DEVICE_TRACKER_PRESENCE,
    TRANS_KEY_PURPOSE_DEVICE_TRACKER_PRESENCE,
)
from .coordinator import (
    FirewallaConfigEntry,
    FirewallaDataUpdateCoordinator,
    get_enabled_wifi_client_trackers,
    get_enabled_wired_client_trackers,
)
from .helpers.attribute_budget import bound_text
from .helpers.device_registry import async_get_entry_device
from .managers import FirewallaHostManager, FirewallaWirelessManager
from .models import FirewallaHostRuntime
from .utils.mac import normalize_mac_address
from .utils.values import iso_instant

PARALLEL_UPDATES = 0

_RESTORE_WIRED_AUTO_KEY: str = "is_wired_auto"


@dataclass(frozen=True, slots=True)
class _WiredAutoRestoreData(ExtraStoredData):
    """Extra restore data keeping the wired-auto flag across restarts."""

    is_wired_auto: bool

    def as_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dict of the restore data."""
        return {_RESTORE_WIRED_AUTO_KEY: self.is_wired_auto}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FirewallaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Firewalla Local device trackers from a config entry."""
    host_manager = entry.runtime_data.host_manager
    wireless_manager = entry.runtime_data.wireless_manager
    wifi_enabled = get_enabled_wifi_client_trackers(entry.options)
    wired_enabled = get_enabled_wired_client_trackers(entry.options)
    auto_enabled = wifi_enabled or wired_enabled

    added_formatted_macs: set[str] = set()
    entities: list[FirewallaDeviceTracker] = []

    for mac in host_manager.configured_device_tracker_macs:
        formatted = dr.format_mac(mac)
        if formatted in added_formatted_macs:
            continue
        added_formatted_macs.add(formatted)
        entities.append(FirewallaDeviceTracker(entry, mac))

    def _collect_new_auto_trackers() -> list[FirewallaDeviceTracker]:
        new_entities: list[FirewallaDeviceTracker] = []
        if wifi_enabled:
            for sta in wireless_manager.get_matched_wifi_sta_connections():
                formatted = dr.format_mac(sta.mac)
                if not formatted or formatted in added_formatted_macs:
                    continue
                host = host_manager.get_host(sta.mac)
                tracker_mac = (
                    host.mac
                    if host is not None
                    else (normalize_mac_address(sta.mac) or sta.mac)
                )
                added_formatted_macs.add(formatted)
                new_entities.append(FirewallaDeviceTracker(entry, tracker_mac))
        if wired_enabled:
            for wired in wireless_manager.get_wired_attachments():
                formatted = dr.format_mac(wired.host_mac)
                if not formatted or formatted in added_formatted_macs:
                    continue
                host = host_manager.get_host(wired.host_mac)
                tracker_mac = (
                    host.mac
                    if host is not None
                    else (normalize_mac_address(wired.host_mac) or wired.host_mac)
                )
                added_formatted_macs.add(formatted)
                new_entities.append(FirewallaDeviceTracker(entry, tracker_mac))
        return new_entities

    if auto_enabled:
        entity_registry = er.async_get(hass)
        prefix = f"{entry.entry_id}_"
        suffix = f"_{ENTITY_SUFFIX_DEVICE_TRACKER}"
        for entity_entry in er.async_entries_for_config_entry(
            entity_registry, entry.entry_id
        ):
            if (
                entity_entry.domain != PLATFORM_DEVICE_TRACKER
                or entity_entry.platform != DOMAIN
                or not entity_entry.unique_id.endswith(suffix)
                or not entity_entry.unique_id.startswith(prefix)
            ):
                continue
            raw_mac = entity_entry.unique_id[len(prefix) : -len(suffix)]
            formatted = dr.format_mac(raw_mac)
            if not raw_mac or formatted in added_formatted_macs:
                continue
            added_formatted_macs.add(formatted)
            entities.append(FirewallaDeviceTracker(entry, raw_mac))

        entities.extend(_collect_new_auto_trackers())

    async_add_entities(entities)

    if auto_enabled:

        @callback
        def _async_add_new_auto_trackers() -> None:
            if new_entities := _collect_new_auto_trackers():
                async_add_entities(new_entities)

        entry.async_on_unload(
            entry.runtime_data.coordinator.async_add_listener(
                _async_add_new_auto_trackers
            )
        )


class FirewallaDeviceTracker(
    CoordinatorEntity[FirewallaDataUpdateCoordinator],
    ScannerEntity,
    RestoreEntity,
):
    """Expose one selected or automatic Firewalla host as a device tracker."""

    _attr_has_entity_name = True
    _attr_entity_registry_enabled_default = True
    _attr_translation_key = TRANS_KEY_ENTITY_DEVICE_TRACKER_PRESENCE

    def __init__(self, entry: FirewallaConfigEntry, mac: str) -> None:
        """Initialize one device tracker."""
        super().__init__(entry.runtime_data.coordinator)
        self._entry = entry
        self._mac = mac
        self._is_picked = self.host_manager.is_picked_device_tracker(mac)
        self._uses_placeholder_name = False
        self._is_wired_auto = (
            not self._is_picked
            and get_enabled_wired_client_trackers(entry.options)
            and self.wireless_manager.get_matched_sta_connection(mac) is None
            and self.wireless_manager.get_wired_attachment(mac) is not None
        )
        self._attr_entity_registry_visible_default = self._is_picked
        self._attr_mac_address = dr.format_mac(mac)
        self._attr_unique_id = (
            entry.runtime_data.integration_manager.build_entity_unique_id(
                object_id=mac,
                suffix=ENTITY_SUFFIX_DEVICE_TRACKER,
            )
        )
        host = self.host_manager.get_host(mac)
        if self._is_picked:
            device_info = (
                entry.runtime_data.integration_manager.build_tracked_client_device_info(
                    mac, host
                )
            )
        else:
            self._attr_translation_key = TRANS_KEY_ENTITY_DEVICE_TRACKER_AUTO_PRESENCE
            integration_manager = entry.runtime_data.integration_manager
            attached_device = integration_manager.get_attached_auto_tracker_device(mac)
            device_info = integration_manager.build_auto_tracker_device_info(mac)
            if attached_device is not None and (
                attached_device.name_by_user or attached_device.name
            ):
                self._attr_name = None
            else:
                self._uses_placeholder_name = True
                self._update_translation_placeholders()
        # Core <=2026.10 types this as None and ignores it; Core 2026.12 reads it.
        self._attr_device_info = device_info  # type: ignore[assignment, unused-ignore]

    def _update_translation_placeholders(self) -> None:
        """Refresh translation placeholders for automatic device trackers."""
        host = self._host
        label = (
            host.host_name
            if host is not None and host.host_name
            else (self._attr_mac_address or self._mac)
        )
        self._attr_translation_placeholders = {"host_name": label}
        self.__dict__.pop("name", None)

    @property
    def host_manager(self) -> FirewallaHostManager:
        """Return the entry-scoped host manager."""
        return self._entry.runtime_data.host_manager

    @property
    def wireless_manager(self) -> FirewallaWirelessManager:
        """Return the entry-scoped wireless manager."""
        return self._entry.runtime_data.wireless_manager

    @property
    def unique_id(self) -> str:
        """Return the entry-scoped unique ID for this tracker."""
        return str(self._attr_unique_id)

    @property
    def entity_category(self) -> EntityCategory | None:
        """Return the entity category for this tracker."""
        return None

    def _build_state_attributes(self, purpose: str) -> dict[str, object]:
        """Return the common identifying state attributes for this tracker."""
        return {
            "purpose": purpose,
            ATTR_INTEGRATION: DOMAIN,
        }

    @property
    def entity_registry_enabled_default(self) -> bool:
        """Device trackers are always enabled; device lifecycle is manager-owned."""
        return True

    def find_device_entry(self) -> dr.DeviceEntry | None:
        """Return the device entry for this tracker."""
        if not self._is_picked:
            integration_manager = self._entry.runtime_data.integration_manager
            return integration_manager.get_attached_auto_tracker_device(self._mac)
        return async_get_entry_device(
            dr.async_get(self.hass),
            self._entry.runtime_data.integration_manager.build_tracked_client_device_identifier(
                self._mac
            ),
            self._entry.entry_id,
        )

    async def async_added_to_hass(self) -> None:
        """Attach picked trackers to their client device and restore auto flags."""
        await super().async_added_to_hass()

        if not self._is_picked:
            await self._restore_wired_auto_flag()
            return

        if self.registry_entry is None:
            return

        entity_registry = er.async_get(self.hass)
        device_entry = self.find_device_entry()
        if (
            device_entry is not None
            and self.registry_entry.device_id != device_entry.id
        ):
            self.registry_entry = entity_registry.async_update_entity(
                self.entity_id,
                device_id=device_entry.id,
            )

    @property
    def extra_restore_state_data(self) -> ExtraStoredData | None:
        """Return the wired-auto flag for the restore cache."""
        return _WiredAutoRestoreData(is_wired_auto=self._is_wired_auto)

    async def _restore_wired_auto_flag(self) -> None:
        """Restore the wired-auto flag from the restore cache after a restart."""
        if (
            self._is_wired_auto
            or not get_enabled_wired_client_trackers(self._entry.options)
            or self.wireless_manager.get_matched_sta_connection(self._mac) is not None
        ):
            return
        extra_data = await self.async_get_last_extra_data()
        if extra_data is not None:
            if extra_data.as_dict().get(_RESTORE_WIRED_AUTO_KEY) is True:
                self._is_wired_auto = True
            return
        last_state = await self.async_get_last_state()
        if (
            last_state is not None
            and last_state.attributes.get(ATTR_DEVICE_TRACKER_IS_WIRED) is True
        ):
            self._is_wired_auto = True

    @property
    def _host(self) -> FirewallaHostRuntime | None:
        """Return the currently resolved device-tracker host."""
        return self.host_manager.get_host(self._mac)

    @property
    def available(self) -> bool:
        """Return whether this device tracker is available."""
        if not super().available:
            return False
        if self._is_picked:
            return self._host is not None
        return True

    @callback
    def _handle_coordinator_update(self) -> None:
        """Track whether an unpicked tracker is wired before updating state."""
        if not self._is_picked:
            if self._uses_placeholder_name:
                self._update_translation_placeholders()
            if (
                not get_enabled_wired_client_trackers(self._entry.options)
                or self.wireless_manager.get_matched_sta_connection(self._mac)
                is not None
            ):
                self._is_wired_auto = False
            elif self.wireless_manager.get_wired_attachment(self._mac) is not None:
                self._is_wired_auto = True
        super()._handle_coordinator_update()

    @property
    def is_connected(self) -> bool:
        """Return whether the tracked host is currently connected/home."""
        if self._is_picked:
            host = self._host
            return bool(
                host is not None
                and self.host_manager.is_device_tracker_home(host) is True
            )
        if self.wireless_manager.get_matched_sta_connection(self._mac) is not None:
            return True
        if get_enabled_wired_client_trackers(self._entry.options) and (
            self.wireless_manager.get_wired_attachment(self._mac) is not None
            or self._is_wired_auto
            or not get_enabled_wifi_client_trackers(self._entry.options)
        ):
            host = self._host
            return bool(
                host is not None
                and self.host_manager.is_device_tracker_home(host) is True
            )
        return False

    @property
    def ip_address(self) -> str | None:
        """Return the primary IP address for the selected host."""
        host = self._host
        return host.ip_address if host is not None else None

    @property
    def mac_address(self) -> str | None:
        """Return the tracked client MAC address."""
        return self._attr_mac_address

    @property
    def hostname(self) -> str | None:
        """Return the hostname for the selected host."""
        host = self._host
        return host.dns_hostname if host is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return bounded device-tracker metadata attributes."""
        host = self._host
        attributes: dict[str, object] = {
            **self._build_state_attributes(TRANS_KEY_PURPOSE_DEVICE_TRACKER_PRESENCE),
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
            ATTR_WATCHED_DEVICE_LAST_ACTIVE: iso_instant(
                host.last_active if host is not None else None
            ),
            ATTR_WATCHED_DEVICE_LAST_ACTIVE_TIMESTAMP: (
                host.last_active if host is not None else None
            ),
            # Only the window, not a reference: this tracker measures from the
            # wall clock, so a published "now" would be stale the moment the
            # state was written and would then disagree with `is_connected`.
            # The caller supplies its own now, which is what makes the published
            # window sufficient here.
            ATTR_DEVICE_TRACKER_AWAY_WINDOW_SECONDS: (
                self.host_manager.device_tracker_away_window_seconds
            ),
        }
        truncated = False
        if (
            sta := self.wireless_manager.get_matched_sta_connection(self._mac)
        ) is not None:
            ap_name = sta.ap_name
            if ap_name is not None:
                ap_name, was_truncated = bound_text(ap_name)
                truncated = truncated or was_truncated
            ssid = sta.ssid
            if ssid is not None:
                ssid, was_truncated = bound_text(ssid)
                truncated = truncated or was_truncated
            attributes[ATTR_DEVICE_TRACKER_AP_MAC] = sta.ap_mac
            attributes[ATTR_DEVICE_TRACKER_BSSID] = sta.bssid
            attributes[ATTR_DEVICE_TRACKER_ACCESS_POINT] = ap_name
            attributes[ATTR_DEVICE_TRACKER_SSID] = ssid
            attributes[ATTR_DEVICE_TRACKER_BAND] = sta.band
            attributes[ATTR_DEVICE_TRACKER_IS_WIRED] = False
        elif (
            wired := self.wireless_manager.get_wired_attachment(self._mac)
        ) is not None:
            attributes[ATTR_DEVICE_TRACKER_SWITCH_MAC] = wired.switch_mac
            if wired.switch_name is not None:
                switch_name, was_truncated = bound_text(wired.switch_name)
                truncated = truncated or was_truncated
                attributes[ATTR_SWITCH_NAME] = switch_name
            if wired.switch_port is not None:
                switch_port: int | str = wired.switch_port
                if isinstance(switch_port, str):
                    switch_port, was_truncated = bound_text(switch_port)
                    truncated = truncated or was_truncated
                attributes[ATTR_DEVICE_TRACKER_SWITCH_PORT] = switch_port
            attributes[ATTR_DEVICE_TRACKER_IS_WIRED] = True
        if truncated:
            attributes[ATTR_DETAILS_TRUNCATED] = True
        return attributes
