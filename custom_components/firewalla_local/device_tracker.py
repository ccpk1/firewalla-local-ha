"""Device tracker platform for Firewalla Local router-backed presence."""

from __future__ import annotations

from homeassistant.components.device_tracker import ScannerEntity  # type: ignore[attr-defined, unused-ignore]
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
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
    TRANS_KEY_ENTITY_DEVICE_TRACKER_PRESENCE,
    TRANS_KEY_PURPOSE_DEVICE_TRACKER_PRESENCE,
)
from .coordinator import FirewallaConfigEntry, FirewallaDataUpdateCoordinator
from .helpers.attribute_budget import bound_text
from .helpers.device_registry import async_get_entry_device
from .managers import FirewallaHostManager, FirewallaWirelessManager
from .models import FirewallaHostRuntime
from .utils.values import iso_instant

PARALLEL_UPDATES = 0


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: FirewallaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Firewalla Local device trackers from a config entry."""
    del _hass
    async_add_entities(
        FirewallaDeviceTracker(entry, mac)
        for mac in entry.runtime_data.host_manager.configured_device_tracker_macs
    )


class FirewallaDeviceTracker(
    CoordinatorEntity[FirewallaDataUpdateCoordinator],
    ScannerEntity,
):
    """Expose one selected Firewalla host as a router-backed device tracker."""

    _attr_has_entity_name = True
    _attr_entity_registry_enabled_default = True
    _attr_translation_key = TRANS_KEY_ENTITY_DEVICE_TRACKER_PRESENCE

    def __init__(self, entry: FirewallaConfigEntry, mac: str) -> None:
        """Initialize one device tracker."""
        super().__init__(entry.runtime_data.coordinator)
        self._entry = entry
        self._mac = mac
        self._attr_mac_address = dr.format_mac(mac)
        self._attr_unique_id = (
            entry.runtime_data.integration_manager.build_entity_unique_id(
                object_id=mac,
                suffix=ENTITY_SUFFIX_DEVICE_TRACKER,
            )
        )
        device_info = (
            entry.runtime_data.integration_manager.build_tracked_client_device_info(
                mac, entry.runtime_data.host_manager.get_host(mac)
            )
        )
        # Core <=2026.10 types this as None and ignores it; Core 2026.12 reads it.
        self._attr_device_info = device_info  # type: ignore[assignment, unused-ignore]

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
        """Return the tracked-client device entry for this tracker."""
        return async_get_entry_device(
            dr.async_get(self.hass),
            self._entry.runtime_data.integration_manager.build_tracked_client_device_identifier(
                self._mac
            ),
            self._entry.entry_id,
        )

    async def async_added_to_hass(self) -> None:
        """Attach the tracker to its client device."""
        await super().async_added_to_hass()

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
    def _host(self) -> FirewallaHostRuntime | None:
        """Return the currently resolved device-tracker host."""
        return self.host_manager.get_host(self._mac)

    @property
    def available(self) -> bool:
        """Return whether the selected device-tracker host is present in runtime."""
        return super().available and self._host is not None

    @property
    def is_connected(self) -> bool:
        """Return whether the selected host is currently online."""
        host = self._host
        return bool(
            host is not None and self.host_manager.is_device_tracker_home(host) is True
        )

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
