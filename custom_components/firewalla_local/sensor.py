"""Sensor platform for Firewalla Local system-monitoring surfaces."""

from __future__ import annotations

from datetime import datetime
from typing import Final

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfDataRate,
    UnitOfInformation,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    ATTR_ALARM_ACTIVE_COUNT,
    ATTR_ALARM_ARCHIVED_COUNT,
    ATTR_ALARM_CATEGORY_COUNTS,
    ATTR_ALARM_CATEGORY_COUNTS_COMPLETE,
    ATTR_ALARM_PENDING_COUNT,
    ATTR_INTERNET_QUALITY_PING_LATENCY,
    ATTR_INTERNET_QUALITY_PING_LATENCY_MAX,
    ATTR_INTERNET_QUALITY_PING_LATENCY_MEDIAN,
    ATTR_INTERNET_QUALITY_PING_LATENCY_MIN,
    ATTR_INTERNET_QUALITY_PING_PACKET_LOSS,
    ATTR_INTERNET_QUALITY_PING_TARGET,
    ATTR_INTERNET_QUALITY_SAMPLED_AT,
    ATTR_INTERNET_QUALITY_SAMPLED_AT_TIMESTAMP,
    ATTR_INTERNET_QUALITY_WAN_NAME,
    ATTR_INTERNET_QUALITY_WAN_UUID,
    ATTR_SPEED_TEST_DOWNLOAD_MBYTES,
    ATTR_SPEED_TEST_ISP,
    ATTR_SPEED_TEST_JITTER,
    ATTR_SPEED_TEST_LATENCY,
    ATTR_SPEED_TEST_MANUAL,
    ATTR_SPEED_TEST_PACKET_LOSS,
    ATTR_SPEED_TEST_PUBLIC_IP,
    ATTR_SPEED_TEST_SERVER_COUNTRY,
    ATTR_SPEED_TEST_SERVER_HOST,
    ATTR_SPEED_TEST_SERVER_ID,
    ATTR_SPEED_TEST_SERVER_LOCATION,
    ATTR_SPEED_TEST_SERVER_SPONSOR,
    ATTR_SPEED_TEST_SUCCESS,
    ATTR_SPEED_TEST_TESTED_AT,
    ATTR_SPEED_TEST_TESTED_AT_TIMESTAMP,
    ATTR_SPEED_TEST_UPLOAD,
    ATTR_SPEED_TEST_UPLOAD_MBYTES,
    ATTR_SPEED_TEST_VENDOR,
    ATTR_SPEED_TEST_WAN_NAME,
    ATTR_SPEED_TEST_WAN_UUID,
    ATTR_WATCHED_USER_APP_USAGE_BY_APP,
    ATTR_WATCHED_USER_ASSOCIATED_HOST_COUNT,
    ATTR_WATCHED_USER_ASSOCIATED_HOST_GROUP,
    ATTR_WATCHED_USER_ASSOCIATED_HOSTS,
    ATTR_WATCHED_USER_LAST_ACTIVE,
    ATTR_WATCHED_USER_LAST_ACTIVE_TIMESTAMP,
    ATTR_WATCHED_USER_UNIQUE_USAGE_TODAY,
    ENTITY_SUFFIX_SENSOR,
    MANUFACTURER,
    TRANS_KEY_ENTITY_SENSOR_ALARM_COUNT,
    TRANS_KEY_ENTITY_SENSOR_AP_CLIENTS,
    TRANS_KEY_ENTITY_SENSOR_AP_CLIENTS_BAND,
    TRANS_KEY_ENTITY_SENSOR_AP_CPU_USAGE,
    TRANS_KEY_ENTITY_SENSOR_AP_FREE_MEMORY,
    TRANS_KEY_ENTITY_SENSOR_AP_LATENCY,
    TRANS_KEY_ENTITY_SENSOR_AP_RADIO_TEMPERATURE,
    TRANS_KEY_ENTITY_SENSOR_AP_UPLINK_SPEED,
    TRANS_KEY_ENTITY_SENSOR_AP_UPTIME,
    TRANS_KEY_ENTITY_SENSOR_SSID_BAND_RX_BYTES,
    TRANS_KEY_ENTITY_SENSOR_SSID_BAND_TX_BYTES,
    TRANS_KEY_ENTITY_SENSOR_SSID_CLIENTS,
    TRANS_KEY_ENTITY_SENSOR_WAN_INTERNET_QUALITY_LATENCY,
    TRANS_KEY_ENTITY_SENSOR_WAN_INTERNET_QUALITY_PACKET_LOSS,
    TRANS_KEY_ENTITY_SENSOR_WAN_SPEED_TEST_DOWNLOAD,
    TRANS_KEY_ENTITY_SENSOR_WAN_SPEED_TEST_LATENCY,
    TRANS_KEY_ENTITY_SENSOR_WAN_SPEED_TEST_UPLOAD,
    TRANS_KEY_ENTITY_SENSOR_WATCHED_USER_TODAY_USAGE,
    TRANS_KEY_PURPOSE_ALARM_ACTIVITY,
    TRANS_KEY_PURPOSE_AP_CLIENTS,
    TRANS_KEY_PURPOSE_AP_CPU_USAGE,
    TRANS_KEY_PURPOSE_AP_FREE_MEMORY,
    TRANS_KEY_PURPOSE_AP_LATENCY,
    TRANS_KEY_PURPOSE_AP_RADIO_TEMPERATURE,
    TRANS_KEY_PURPOSE_AP_UPLINK_SPEED,
    TRANS_KEY_PURPOSE_AP_UPTIME,
    TRANS_KEY_PURPOSE_INTERNET_QUALITY,
    TRANS_KEY_PURPOSE_SPEED_TEST,
    TRANS_KEY_PURPOSE_SSID_CLIENTS,
    TRANS_KEY_PURPOSE_SSID_TRAFFIC,
    TRANS_KEY_PURPOSE_WATCHED_USER_USAGE,
    TRANS_PLACEHOLDER_BAND,
    TRANS_PLACEHOLDER_SSID_NAME,
    TRANS_PLACEHOLDER_WAN_NAME,
)
from .coordinator import FirewallaConfigEntry, get_enabled_ssid_entities
from .entity import FirewallaEntity
from .managers.wireless_manager import (
    FirewallaAccessPoint,
    FirewallaAccessPointLive,
    FirewallaSsidProfile,
)
from .models import (
    FirewallaInternetQualitySample,
    FirewallaSpeedTestResult,
    FirewallaWatchedUser,
)
from .utils.values import iso_instant

PARALLEL_UPDATES = 0

_BAND_DISPLAY_LABELS: Final = {
    "2g": "2.4 GHz",
    "5g": "5 GHz",
    "6g": "6 GHz",
}
_SSID_TRAFFIC_BANDS: Final = ("2g", "5g", "6g")


def _format_band_label(band: str) -> str:
    """Return the user-facing frequency label for one wireless band key."""
    return _BAND_DISPLAY_LABELS.get(band, band)


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: FirewallaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Firewalla Local sensors from a config entry."""
    del _hass

    speed_test_entities: list[SensorEntity] = []
    for wan in entry.runtime_data.integration_manager.get_available_wans():
        speed_test_entities.extend(
            (
                FirewallaWanSpeedTestDownloadSensor(entry, wan.uuid),
                FirewallaWanSpeedTestUploadSensor(entry, wan.uuid),
                FirewallaWanSpeedTestLatencySensor(entry, wan.uuid),
                FirewallaWanInternetQualityLatencySensor(entry, wan.uuid),
                FirewallaWanInternetQualityPacketLossSensor(entry, wan.uuid),
            )
        )

    ap_entities: list[SensorEntity] = []
    wireless_manager = entry.runtime_data.wireless_manager
    for ap in wireless_manager.get_access_points():
        if not wireless_manager.is_access_point(ap.asset_id):
            continue
        ap_entities.extend(
            (
                FirewallaAccessPointClientsSensor(entry, ap.asset_id),
                FirewallaAccessPointCpuUsageSensor(entry, ap.asset_id),
                FirewallaAccessPointFreeMemorySensor(entry, ap.asset_id),
                FirewallaAccessPointUptimeSensor(entry, ap.asset_id),
                FirewallaAccessPointLatencySensor(entry, ap.asset_id),
                FirewallaAccessPointUplinkSpeedSensor(entry, ap.asset_id),
            )
        )
        if (live := wireless_manager.get_access_point_live(ap.asset_id)) is not None:
            for band in live.bands:
                ap_entities.extend(
                    (
                        FirewallaAccessPointBandClientsSensor(entry, ap.asset_id, band),
                        FirewallaAccessPointRadioTemperatureSensor(
                            entry, ap.asset_id, band
                        ),
                    )
                )

    ssid_entities: list[SensorEntity] = []
    if get_enabled_ssid_entities(entry.options):
        for profile in wireless_manager.get_ssid_profiles():
            ssid_entities.append(
                FirewallaSsidClientsSensor(entry, profile.profile_uuid)
            )
            for band in _SSID_TRAFFIC_BANDS:
                ssid_entities.extend(
                    (
                        FirewallaSsidBandTransmittedSensor(
                            entry, profile.profile_uuid, band
                        ),
                        FirewallaSsidBandReceivedSensor(
                            entry, profile.profile_uuid, band
                        ),
                    )
                )

    async_add_entities(
        [
            FirewallaAlarmCountSensor(entry),
            *speed_test_entities,
            *ap_entities,
            *ssid_entities,
            *[
                FirewallaWatchedUserTodayUsageSensor(entry, user_id)
                for user_id in (
                    entry.runtime_data.user_manager.configured_watched_user_ids
                )
            ],
        ]
    )


class FirewallaAlarmCountSensor(FirewallaEntity, SensorEntity):
    """Expose Firewalla's authoritative active-alarm count."""

    _attr_translation_key = TRANS_KEY_ENTITY_SENSOR_ALARM_COUNT
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: FirewallaConfigEntry) -> None:
        """Initialize the alarm-count sensor."""
        super().__init__(entry, entry.runtime_data.coordinator)
        self._attr_native_unit_of_measurement = None
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id="alarm_count",
            suffix=ENTITY_SUFFIX_SENSOR,
        )

    @property
    def native_value(self) -> int:
        """Return the active alarm count from the latest init payload."""
        return self.alarm_manager.active_count

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return bounded count summaries for active alarms."""
        return {
            **self.build_state_attributes(TRANS_KEY_PURPOSE_ALARM_ACTIVITY),
            ATTR_ALARM_ACTIVE_COUNT: self.alarm_manager.active_count,
            ATTR_ALARM_ARCHIVED_COUNT: self.alarm_manager.archived_count,
            ATTR_ALARM_PENDING_COUNT: self.alarm_manager.pending_count,
            ATTR_ALARM_CATEGORY_COUNTS: self.alarm_manager.active_by_category,
            ATTR_ALARM_CATEGORY_COUNTS_COMPLETE: (
                self.alarm_manager.active_category_counts_complete
            ),
        }


class FirewallaWanSpeedTestSensor(FirewallaEntity, SensorEntity):
    """Expose one WAN-scoped speed-test surface."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        entry: FirewallaConfigEntry,
        wan_uuid: str,
        *,
        metric: str,
        translation_key: str,
    ) -> None:
        """Initialize one WAN-scoped speed-test sensor."""
        super().__init__(entry, entry.runtime_data.coordinator)
        self._wan_uuid = wan_uuid
        self._attr_translation_key = translation_key
        self._update_translation_placeholders()
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id=f"speed_test_{metric}_{wan_uuid}",
            suffix=ENTITY_SUFFIX_SENSOR,
        )

    @property
    def _speed_test_result(self) -> FirewallaSpeedTestResult | None:
        """Return the latest speed-test result for this WAN."""
        results = self.integration_manager.get_speed_tests(
            wan_uuid=self._wan_uuid,
            limit=1,
        )
        return results[0] if results else None

    def _resolve_wan_name(self) -> str:
        """Return the current user-facing WAN label for this sensor."""
        for wan in self.integration_manager.get_available_wans():
            if wan.uuid == self._wan_uuid:
                return wan.name
        return self._wan_uuid

    def _update_translation_placeholders(self) -> None:
        """Refresh WAN placeholders from the latest runtime inventory."""
        self._attr_translation_placeholders = {
            TRANS_PLACEHOLDER_WAN_NAME: self._resolve_wan_name()
        }
        self.__dict__.pop("name", None)

    def _handle_coordinator_update(self) -> None:
        """Refresh dynamic placeholders before writing updated state."""
        self._update_translation_placeholders()
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        """Return whether the sensor's WAN still exists in the runtime inventory."""
        return super().available and any(
            wan.uuid == self._wan_uuid
            for wan in self.integration_manager.get_available_wans()
        )

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return stable attributes describing the latest WAN speed test."""
        speed_test = self._speed_test_result
        return {
            **self.build_state_attributes(TRANS_KEY_PURPOSE_SPEED_TEST),
            ATTR_SPEED_TEST_TESTED_AT: iso_instant(
                speed_test.tested_at_timestamp if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_TESTED_AT_TIMESTAMP: (
                speed_test.tested_at_timestamp if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_ISP: speed_test.isp if speed_test is not None else None,
            ATTR_SPEED_TEST_PUBLIC_IP: (
                speed_test.public_ip if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_UPLOAD: (
                speed_test.upload_mbps if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_LATENCY: (
                speed_test.latency_ms if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_JITTER: (
                speed_test.jitter_ms if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_PACKET_LOSS: (
                speed_test.packet_loss_percent if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_DOWNLOAD_MBYTES: (
                speed_test.download_megabytes if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_UPLOAD_MBYTES: (
                speed_test.upload_megabytes if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_SERVER_COUNTRY: (
                speed_test.server_country if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_SERVER_HOST: (
                speed_test.server_host if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_SERVER_ID: (
                speed_test.server_id if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_SERVER_LOCATION: (
                speed_test.server_location if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_SERVER_SPONSOR: (
                speed_test.server_sponsor if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_MANUAL: (
                speed_test.manual if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_SUCCESS: (
                speed_test.success if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_VENDOR: (
                speed_test.vendor if speed_test is not None else None
            ),
            ATTR_SPEED_TEST_WAN_NAME: (
                speed_test.wan_name
                if speed_test is not None
                else self._resolve_wan_name()
            ),
            ATTR_SPEED_TEST_WAN_UUID: self._wan_uuid,
        }


class FirewallaWanSpeedTestDownloadSensor(FirewallaWanSpeedTestSensor):
    """Expose the latest WAN-scoped speed-test download result."""

    _attr_device_class = SensorDeviceClass.DATA_RATE
    _attr_native_unit_of_measurement = UnitOfDataRate.MEGABITS_PER_SECOND

    def __init__(self, entry: FirewallaConfigEntry, wan_uuid: str) -> None:
        """Initialize one WAN-scoped download speed-test sensor."""
        super().__init__(
            entry,
            wan_uuid,
            metric="download",
            translation_key=TRANS_KEY_ENTITY_SENSOR_WAN_SPEED_TEST_DOWNLOAD,
        )

    @property
    def native_value(self) -> float | None:
        """Return the latest WAN download speed in Mbps."""
        speed_test = self._speed_test_result
        return speed_test.download_mbps if speed_test is not None else None


class FirewallaWanSpeedTestUploadSensor(FirewallaWanSpeedTestSensor):
    """Expose the latest WAN-scoped speed-test upload result."""

    _attr_device_class = SensorDeviceClass.DATA_RATE
    _attr_native_unit_of_measurement = UnitOfDataRate.MEGABITS_PER_SECOND

    def __init__(self, entry: FirewallaConfigEntry, wan_uuid: str) -> None:
        """Initialize one WAN-scoped upload speed-test sensor."""
        super().__init__(
            entry,
            wan_uuid,
            metric="upload",
            translation_key=TRANS_KEY_ENTITY_SENSOR_WAN_SPEED_TEST_UPLOAD,
        )

    @property
    def native_value(self) -> float | None:
        """Return the latest WAN upload speed in Mbps."""
        speed_test = self._speed_test_result
        return speed_test.upload_mbps if speed_test is not None else None


class FirewallaWanSpeedTestLatencySensor(FirewallaWanSpeedTestSensor):
    """Expose the latest WAN-scoped speed-test latency result."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MILLISECONDS

    def __init__(self, entry: FirewallaConfigEntry, wan_uuid: str) -> None:
        """Initialize one WAN-scoped latency speed-test sensor."""
        super().__init__(
            entry,
            wan_uuid,
            metric="latency",
            translation_key=TRANS_KEY_ENTITY_SENSOR_WAN_SPEED_TEST_LATENCY,
        )

    @property
    def native_value(self) -> float | None:
        """Return the latest WAN latency in milliseconds."""
        speed_test = self._speed_test_result
        return speed_test.latency_ms if speed_test is not None else None


class FirewallaWanInternetQualitySensor(FirewallaEntity, SensorEntity):
    """Expose one WAN-scoped internet-quality surface."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        entry: FirewallaConfigEntry,
        wan_uuid: str,
        *,
        metric: str,
        translation_key: str,
    ) -> None:
        """Initialize one WAN-scoped internet-quality sensor."""
        super().__init__(entry, entry.runtime_data.coordinator)
        self._wan_uuid = wan_uuid
        self._attr_translation_key = translation_key
        self._update_translation_placeholders()
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id=f"internet_quality_{metric}_{wan_uuid}",
            suffix=ENTITY_SUFFIX_SENSOR,
        )

    @property
    def _internet_quality_sample(self) -> FirewallaInternetQualitySample | None:
        """Return the latest internet-quality sample for this WAN."""
        samples = self.integration_manager.get_internet_quality_samples(
            wan_uuid=self._wan_uuid,
            limit=1,
        )
        return samples[0] if samples else None

    def _resolve_wan_name(self) -> str:
        """Return the current user-facing WAN label for this sensor."""
        for wan in self.integration_manager.get_available_wans():
            if wan.uuid == self._wan_uuid:
                return wan.name
        return self._wan_uuid

    def _update_translation_placeholders(self) -> None:
        """Refresh WAN placeholders from the latest runtime inventory."""
        self._attr_translation_placeholders = {
            TRANS_PLACEHOLDER_WAN_NAME: self._resolve_wan_name()
        }
        self.__dict__.pop("name", None)

    def _handle_coordinator_update(self) -> None:
        """Refresh dynamic placeholders before writing updated state."""
        self._update_translation_placeholders()
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        """Return whether the sensor's WAN still exists in the runtime inventory."""
        return super().available and any(
            wan.uuid == self._wan_uuid
            for wan in self.integration_manager.get_available_wans()
        )

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return stable attributes describing the latest internet-quality sample."""
        sample = self._internet_quality_sample
        return {
            **self.build_state_attributes(TRANS_KEY_PURPOSE_INTERNET_QUALITY),
            ATTR_INTERNET_QUALITY_PING_TARGET: (
                sample.target if sample is not None else None
            ),
            ATTR_INTERNET_QUALITY_SAMPLED_AT: iso_instant(
                sample.timestamp if sample is not None else None
            ),
            ATTR_INTERNET_QUALITY_SAMPLED_AT_TIMESTAMP: (
                sample.timestamp if sample is not None else None
            ),
            ATTR_INTERNET_QUALITY_PING_LATENCY: (
                sample.ping_latency_ms if sample is not None else None
            ),
            ATTR_INTERNET_QUALITY_PING_LATENCY_MAX: (
                sample.ping_latency_max_ms if sample is not None else None
            ),
            ATTR_INTERNET_QUALITY_PING_LATENCY_MEDIAN: (
                sample.ping_latency_median_ms if sample is not None else None
            ),
            ATTR_INTERNET_QUALITY_PING_LATENCY_MIN: (
                sample.ping_latency_min_ms if sample is not None else None
            ),
            ATTR_INTERNET_QUALITY_PING_PACKET_LOSS: (
                sample.ping_packet_loss_percent if sample is not None else None
            ),
            ATTR_INTERNET_QUALITY_WAN_NAME: (
                sample.wan_name
                if sample is not None and sample.wan_name is not None
                else self._resolve_wan_name()
            ),
            ATTR_INTERNET_QUALITY_WAN_UUID: self._wan_uuid,
        }


class FirewallaWanInternetQualityLatencySensor(FirewallaWanInternetQualitySensor):
    """Expose the latest WAN-scoped internet-quality ping latency."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MILLISECONDS

    def __init__(self, entry: FirewallaConfigEntry, wan_uuid: str) -> None:
        """Initialize one WAN-scoped internet-quality latency sensor."""
        super().__init__(
            entry,
            wan_uuid,
            metric="ping_latency",
            translation_key=TRANS_KEY_ENTITY_SENSOR_WAN_INTERNET_QUALITY_LATENCY,
        )

    @property
    def native_value(self) -> float | None:
        """Return the latest WAN ping latency in milliseconds."""
        sample = self._internet_quality_sample
        return sample.ping_latency_ms if sample is not None else None


class FirewallaWanInternetQualityPacketLossSensor(FirewallaWanInternetQualitySensor):
    """Expose the latest WAN-scoped internet-quality ping packet loss."""

    _attr_native_unit_of_measurement = "%"

    def __init__(self, entry: FirewallaConfigEntry, wan_uuid: str) -> None:
        """Initialize one WAN-scoped internet-quality packet-loss sensor."""
        super().__init__(
            entry,
            wan_uuid,
            metric="ping_packet_loss",
            translation_key=TRANS_KEY_ENTITY_SENSOR_WAN_INTERNET_QUALITY_PACKET_LOSS,
        )

    @property
    def native_value(self) -> float | None:
        """Return the latest WAN ping packet loss as a percentage."""
        sample = self._internet_quality_sample
        return sample.ping_packet_loss_percent if sample is not None else None


class FirewallaWatchedUserTodayUsageSensor(FirewallaEntity, SensorEntity):
    """Expose today's total usage for one selected watched user."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_translation_key = TRANS_KEY_ENTITY_SENSOR_WATCHED_USER_TODAY_USAGE

    def __init__(self, entry: FirewallaConfigEntry, user_id: str) -> None:
        """Initialize one watched-user today-usage sensor."""
        super().__init__(entry, entry.runtime_data.coordinator)
        self._user_id = user_id
        self._update_translation_placeholders()
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id=user_id,
            suffix=ENTITY_SUFFIX_SENSOR,
        )

    @property
    def _watched_user(self) -> FirewallaWatchedUser | None:
        """Return the current watched-user view."""
        return self.get_watched_user(self._user_id)

    def _update_translation_placeholders(self) -> None:
        """Refresh name placeholders from the latest watched-user view."""
        watched_user = self._watched_user
        self._attr_translation_placeholders = {
            "user_name": (
                watched_user.name if watched_user is not None else self._user_id
            )
        }
        self.__dict__.pop("name", None)

    def _handle_coordinator_update(self) -> None:
        """Refresh dynamic placeholders before writing updated state."""
        self._update_translation_placeholders()
        super()._handle_coordinator_update()

    @property
    def available(self) -> bool:
        """Return whether the selected watched user is present in the runtime."""
        return super().available and self._watched_user is not None

    @property
    def native_value(self) -> int | None:
        """Return today's total usage minutes for the watched user."""
        watched_user = self._watched_user
        return watched_user.total_minutes_today if watched_user is not None else None

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return bounded watched-user metadata attributes."""
        watched_user = self._watched_user
        return {
            **self.build_state_attributes(TRANS_KEY_PURPOSE_WATCHED_USER_USAGE),
            ATTR_WATCHED_USER_ASSOCIATED_HOST_GROUP: (
                watched_user.affiliated_group_name if watched_user is not None else None
            ),
            ATTR_WATCHED_USER_ASSOCIATED_HOSTS: (
                list(watched_user.associated_host_names)
                if watched_user is not None
                else None
            ),
            ATTR_WATCHED_USER_ASSOCIATED_HOST_COUNT: (
                len(watched_user.associated_host_names)
                if watched_user is not None
                else None
            ),
            ATTR_WATCHED_USER_UNIQUE_USAGE_TODAY: (
                watched_user.unique_minutes_today if watched_user is not None else None
            ),
            ATTR_WATCHED_USER_APP_USAGE_BY_APP: (
                {
                    usage.app_id: usage.total_minutes
                    for usage in watched_user.app_usage_today
                    if usage.total_minutes > 0
                }
                if watched_user is not None
                else None
            ),
            ATTR_WATCHED_USER_LAST_ACTIVE: iso_instant(
                watched_user.last_active if watched_user is not None else None
            ),
            ATTR_WATCHED_USER_LAST_ACTIVE_TIMESTAMP: (
                watched_user.last_active if watched_user is not None else None
            ),
        }


class _FirewallaAccessPointSensor(FirewallaEntity, SensorEntity):
    """Shared base for AP7 access-point sensors."""

    def __init__(
        self,
        entry: FirewallaConfigEntry,
        asset_id: str,
        *,
        object_id_suffix: str,
        translation_key: str,
        purpose_key: str,
    ) -> None:
        """Initialize one access-point sensor."""
        super().__init__(entry, entry.runtime_data.coordinator)
        self._asset_id = asset_id
        self._purpose_key = purpose_key
        self._attr_translation_key = translation_key
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id=f"ap_{asset_id}_{object_id_suffix}",
            suffix=ENTITY_SUFFIX_SENSOR,
        )

    @property
    def _ap(self) -> FirewallaAccessPoint | None:
        """Return the configured access-point view for this sensor."""
        return self.wireless_manager.get_access_point(self._asset_id)

    @property
    def _ap_live(self) -> FirewallaAccessPointLive | None:
        """Return the live access-point view for this sensor."""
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

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Return bounded metadata attributes."""
        return self.build_state_attributes(self._purpose_key)


class _FirewallaAccessPointLiveSensor(_FirewallaAccessPointSensor):
    """Shared base for AP7 sensors that require live asset data."""

    @property
    def available(self) -> bool:
        """Return whether the AP and its live data are present."""
        return super().available and self._ap_live is not None


class _FirewallaAccessPointBandMixin:
    """Mixin for per-band AP7 sensors."""

    _band: str

    @staticmethod
    def _band_placeholders(band: str) -> dict[str, str]:
        """Return translation placeholders for one band."""
        return {TRANS_PLACEHOLDER_BAND: _format_band_label(band)}


class FirewallaAccessPointClientsSensor(_FirewallaAccessPointSensor):
    """Expose total connected clients for one AP7 access point."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: FirewallaConfigEntry, asset_id: str) -> None:
        """Initialize the AP total clients sensor."""
        super().__init__(
            entry,
            asset_id,
            object_id_suffix="clients",
            translation_key=TRANS_KEY_ENTITY_SENSOR_AP_CLIENTS,
            purpose_key=TRANS_KEY_PURPOSE_AP_CLIENTS,
        )

    @property
    def native_value(self) -> int | None:
        """Return the AP client count, or None when unknown."""
        ap = self._ap
        return ap.client_count if ap is not None else None


class FirewallaAccessPointBandClientsSensor(
    _FirewallaAccessPointSensor, _FirewallaAccessPointBandMixin
):
    """Expose per-band connected clients for one AP7 access point."""

    _attr_entity_registry_enabled_default = False
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: FirewallaConfigEntry, asset_id: str, band: str) -> None:
        """Initialize one AP per-band clients sensor."""
        self._band = band
        super().__init__(
            entry,
            asset_id,
            object_id_suffix=f"clients_{band}",
            translation_key=TRANS_KEY_ENTITY_SENSOR_AP_CLIENTS_BAND,
            purpose_key=TRANS_KEY_PURPOSE_AP_CLIENTS,
        )
        self._attr_translation_placeholders = self._band_placeholders(band)

    @property
    def native_value(self) -> int | None:
        """Return the per-band client count from staInfo, or None when unknown."""
        return self.wireless_manager.get_ap_band_client_count(
            self._asset_id, self._band
        )


class _FirewallaAccessPointBandLiveSensor(
    _FirewallaAccessPointLiveSensor, _FirewallaAccessPointBandMixin
):
    """Shared base for per-band live AP7 sensors."""

    def __init__(
        self,
        entry: FirewallaConfigEntry,
        asset_id: str,
        band: str,
        *,
        metric: str,
        translation_key: str,
        purpose_key: str,
    ) -> None:
        """Initialize one per-band live access-point sensor."""
        self._band = band
        super().__init__(
            entry,
            asset_id,
            object_id_suffix=f"{metric}_{band}",
            translation_key=translation_key,
            purpose_key=purpose_key,
        )
        self._attr_translation_placeholders = self._band_placeholders(band)

    @property
    def available(self) -> bool:
        """Return whether the AP, live data, and band are present."""
        live = self._ap_live
        return super().available and live is not None and self._band in live.bands


class FirewallaAccessPointRadioTemperatureSensor(_FirewallaAccessPointBandLiveSensor):
    """Expose radio temperature for one AP7 band."""

    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: FirewallaConfigEntry, asset_id: str, band: str) -> None:
        """Initialize one AP per-band radio temperature sensor."""
        super().__init__(
            entry,
            asset_id,
            band,
            metric="radio_temperature",
            translation_key=TRANS_KEY_ENTITY_SENSOR_AP_RADIO_TEMPERATURE,
            purpose_key=TRANS_KEY_PURPOSE_AP_RADIO_TEMPERATURE,
        )

    @property
    def native_value(self) -> int | None:
        """Return the radio temperature in Celsius for this band."""
        live = self._ap_live
        return live.temperature_by_band.get(self._band) if live is not None else None


class FirewallaAccessPointCpuUsageSensor(_FirewallaAccessPointLiveSensor):
    """Expose CPU usage percentage for one AP7 access point."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: FirewallaConfigEntry, asset_id: str) -> None:
        """Initialize the AP CPU usage sensor."""
        super().__init__(
            entry,
            asset_id,
            object_id_suffix="cpu_usage",
            translation_key=TRANS_KEY_ENTITY_SENSOR_AP_CPU_USAGE,
            purpose_key=TRANS_KEY_PURPOSE_AP_CPU_USAGE,
        )

    @property
    def native_value(self) -> float | None:
        """Return the AP CPU usage percentage."""
        live = self._ap_live
        return live.cpu_percent if live is not None else None


class FirewallaAccessPointFreeMemorySensor(_FirewallaAccessPointLiveSensor):
    """Expose free memory percentage for one AP7 access point."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: FirewallaConfigEntry, asset_id: str) -> None:
        """Initialize the AP free memory sensor."""
        super().__init__(
            entry,
            asset_id,
            object_id_suffix="free_memory",
            translation_key=TRANS_KEY_ENTITY_SENSOR_AP_FREE_MEMORY,
            purpose_key=TRANS_KEY_PURPOSE_AP_FREE_MEMORY,
        )

    @property
    def native_value(self) -> float | None:
        """Return the AP free memory percentage."""
        live = self._ap_live
        return live.free_memory_percent if live is not None else None


class FirewallaAccessPointUptimeSensor(_FirewallaAccessPointLiveSensor):
    """Expose boot timestamp for one AP7 access point."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: FirewallaConfigEntry, asset_id: str) -> None:
        """Initialize the AP uptime timestamp sensor."""
        super().__init__(
            entry,
            asset_id,
            object_id_suffix="uptime",
            translation_key=TRANS_KEY_ENTITY_SENSOR_AP_UPTIME,
            purpose_key=TRANS_KEY_PURPOSE_AP_UPTIME,
        )

    @property
    def native_value(self) -> datetime | None:
        """Return the AP boot timestamp."""
        live = self._ap_live
        return live.boot_time if live is not None else None


class FirewallaAccessPointLatencySensor(_FirewallaAccessPointLiveSensor):
    """Expose latency to the Firewalla box for one AP7 access point."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = UnitOfTime.MILLISECONDS
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: FirewallaConfigEntry, asset_id: str) -> None:
        """Initialize the AP latency sensor."""
        super().__init__(
            entry,
            asset_id,
            object_id_suffix="latency",
            translation_key=TRANS_KEY_ENTITY_SENSOR_AP_LATENCY,
            purpose_key=TRANS_KEY_PURPOSE_AP_LATENCY,
        )

    @property
    def native_value(self) -> float | None:
        """Return the AP latency to the Firewalla box in milliseconds."""
        live = self._ap_live
        return live.latency_ms if live is not None else None


class FirewallaAccessPointUplinkSpeedSensor(_FirewallaAccessPointLiveSensor):
    """Expose connected uplink link speed for one AP7 access point."""

    _attr_device_class = SensorDeviceClass.DATA_RATE
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = UnitOfDataRate.MEGABITS_PER_SECOND
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: FirewallaConfigEntry, asset_id: str) -> None:
        """Initialize the AP uplink speed sensor."""
        super().__init__(
            entry,
            asset_id,
            object_id_suffix="uplink_speed",
            translation_key=TRANS_KEY_ENTITY_SENSOR_AP_UPLINK_SPEED,
            purpose_key=TRANS_KEY_PURPOSE_AP_UPLINK_SPEED,
        )

    @property
    def native_value(self) -> int | None:
        """Return the AP uplink speed in Mbps."""
        live = self._ap_live
        return live.uplink_speed_mbps if live is not None else None


class _FirewallaSsidSensor(FirewallaEntity, SensorEntity):
    """Shared base for disabled-by-default per-SSID sensors."""

    _attr_entity_registry_enabled_default = False

    def __init__(
        self,
        entry: FirewallaConfigEntry,
        profile_uuid: str,
        *,
        metric: str,
        translation_key: str,
        purpose_key: str,
    ) -> None:
        """Initialize one SSID sensor."""
        super().__init__(entry, entry.runtime_data.coordinator)
        self._profile_uuid = profile_uuid
        self._purpose_key = purpose_key
        self._attr_translation_key = translation_key
        self._update_translation_placeholders()
        self._attr_unique_id = self.integration_manager.build_entity_unique_id(
            object_id=f"ssid_{profile_uuid}_{metric}",
            suffix=ENTITY_SUFFIX_SENSOR,
        )

    @property
    def _profile(self) -> FirewallaSsidProfile | None:
        """Return the current SSID profile view for this sensor."""
        return self.wireless_manager.resolve_ssid_profile(self._profile_uuid)

    def _update_translation_placeholders(self) -> None:
        """Refresh name placeholders from the latest SSID profile view."""
        profile = self._profile
        self._attr_translation_placeholders = {
            TRANS_PLACEHOLDER_SSID_NAME: (
                profile.display_name if profile is not None else self._profile_uuid
            )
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
    def extra_state_attributes(self) -> dict[str, object]:
        """Return bounded metadata attributes."""
        return self.build_state_attributes(self._purpose_key)


class FirewallaSsidClientsSensor(_FirewallaSsidSensor):
    """Expose connected wireless clients for one SSID across all APs."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, entry: FirewallaConfigEntry, profile_uuid: str) -> None:
        """Initialize one SSID client-count sensor."""
        super().__init__(
            entry,
            profile_uuid,
            metric="clients",
            translation_key=TRANS_KEY_ENTITY_SENSOR_SSID_CLIENTS,
            purpose_key=TRANS_KEY_PURPOSE_SSID_CLIENTS,
        )

    @property
    def native_value(self) -> int | None:
        """Return the staInfo client count for this SSID, or None when unknown."""
        profile = self._profile
        if profile is None or profile.ssid is None:
            return None
        return self.wireless_manager.get_ssid_client_count(profile.ssid)


class _FirewallaSsidBandTrafficSensor(_FirewallaSsidSensor):
    """Shared base for per-SSID, per-band AP traffic sensors."""

    _attr_device_class = SensorDeviceClass.DATA_SIZE
    _attr_native_unit_of_measurement = UnitOfInformation.BYTES
    _attr_state_class = SensorStateClass.TOTAL_INCREASING

    def __init__(
        self,
        entry: FirewallaConfigEntry,
        profile_uuid: str,
        band: str,
        *,
        direction_metric: str,
        translation_key: str,
    ) -> None:
        """Initialize one per-band SSID traffic sensor."""
        self._band = band
        super().__init__(
            entry,
            profile_uuid,
            metric=f"{band}_{direction_metric}",
            translation_key=translation_key,
            purpose_key=TRANS_KEY_PURPOSE_SSID_TRAFFIC,
        )
        profile = self._profile
        self._attr_entity_registry_enabled_default = (
            profile is not None
            and profile.ssid is not None
            and self.wireless_manager.has_ssid_band_interface(profile.ssid, band)
        )

    def _update_translation_placeholders(self) -> None:
        """Refresh name placeholders from the latest SSID profile view and band."""
        profile = self._profile
        self._attr_translation_placeholders = {
            TRANS_PLACEHOLDER_SSID_NAME: (
                profile.display_name if profile is not None else self._profile_uuid
            ),
            TRANS_PLACEHOLDER_BAND: _format_band_label(self._band),
        }
        self.__dict__.pop("name", None)


class FirewallaSsidBandTransmittedSensor(_FirewallaSsidBandTrafficSensor):
    """Expose AP-side transmitted bytes for one SSID and band across AP interfaces."""

    def __init__(
        self, entry: FirewallaConfigEntry, profile_uuid: str, band: str
    ) -> None:
        """Initialize one SSID per-band transmitted-bytes sensor."""
        super().__init__(
            entry,
            profile_uuid,
            band,
            direction_metric="tx_bytes",
            translation_key=TRANS_KEY_ENTITY_SENSOR_SSID_BAND_TX_BYTES,
        )

    @property
    def native_value(self) -> int | None:
        """Return summed AP txBytes for this SSID and band, or None when unavailable."""
        profile = self._profile
        if profile is None or profile.ssid is None:
            return None
        return self.wireless_manager.get_ssid_band_tx_bytes(profile.ssid, self._band)


class FirewallaSsidBandReceivedSensor(_FirewallaSsidBandTrafficSensor):
    """Expose AP-side received bytes for one SSID and band across AP interfaces."""

    def __init__(
        self, entry: FirewallaConfigEntry, profile_uuid: str, band: str
    ) -> None:
        """Initialize one SSID per-band received-bytes sensor."""
        super().__init__(
            entry,
            profile_uuid,
            band,
            direction_metric="rx_bytes",
            translation_key=TRANS_KEY_ENTITY_SENSOR_SSID_BAND_RX_BYTES,
        )

    @property
    def native_value(self) -> int | None:
        """Return summed AP rxBytes for this SSID and band, or None when unavailable."""
        profile = self._profile
        if profile is None or profile.ssid is None:
            return None
        return self.wireless_manager.get_ssid_band_rx_bytes(profile.ssid, self._band)
