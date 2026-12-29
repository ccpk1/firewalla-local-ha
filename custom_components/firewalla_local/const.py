"""Constants for the Firewalla Local integration."""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Final, Literal, get_args

DOMAIN: Final = "firewalla_local"
LOGGER: Final = logging.getLogger(__name__)
MANUFACTURER: Final = "Firewalla"

# Minimum Home Assistant version that supports the LLM tool contract
# (llm.ToolResult, llm.ToolAnnotations, Tool.integration). Kept here as a pure
# tuple so this module stays free of homeassistant imports; the version
# predicate lives in llm_support.py.
MIN_LLM_TOOLS_HA_VERSION: Final = (2026, 10)

# Published report target kinds. This is the machine register for "what sort of
# thing is this target", so an endpoint is `host` and never the human word
# `device`. A network reports `network` and carries the box's own lan/vlan/vpn/wan
# type on a separate `network_kind` field rather than in the kind, because those
# are different questions and collapsing them would lose one.
#
# The set covers every object the integration publishes as a target, not only the
# report scopes: a control tool's result target names a rule, an alarm, a silence or
# an SSID, and those are the same kind of question. One vocabulary, so a reader who
# learns it from a report is not surprised by a tool result.
TARGET_KIND_HOST: Final = "host"
TARGET_KIND_GROUP: Final = "group"
TARGET_KIND_USER: Final = "user"
TARGET_KIND_NETWORK: Final = "network"
TARGET_KIND_RULE: Final = "rule"
TARGET_KIND_ALARM: Final = "alarm"
TARGET_KIND_SILENCE: Final = "silence"
TARGET_KIND_SSID: Final = "ssid"

# The request vocabulary spells an endpoint `device`; the published vocabulary
# spells it `host`. A resolved scope cannot be passed through as its own kind, so
# every report translates through this map rather than re-deciding per service.
TARGET_KIND_BY_REPORT_SCOPE: Final = {
    "device": TARGET_KIND_HOST,
    "group": TARGET_KIND_GROUP,
    "user": TARGET_KIND_USER,
}

# Entity state attributes
ATTR_INTEGRATION: Final = "integration"
ATTR_PURPOSE: Final = "purpose"
ATTR_RULE_PURPOSE: Final = "purpose"
ATTR_RULE_ID: Final = "rule_id"
ATTR_RULE_NAME: Final = "rule_name"
ATTR_RULE_APPLIES_TO: Final = "applies_to"
ATTR_RULE_APPLIES_TO_KIND: Final = "applies_to_kind"
ATTR_RULE_CATEGORY: Final = "category"
ATTR_RULE_CUSTOM_NAME: Final = "custom_name"
ATTR_RULE_ACTION: Final = "action"
ATTR_RULE_TEMPLATE_TARGET: Final = "target"
ATTR_RULE_TARGET_TYPE: Final = "target_type"
ATTR_RULE_TAG_REFS: Final = "tag_refs"
ATTR_RULE_NOTES: Final = "notes"
ATTR_RULE_HIT_COUNT: Final = "hit_count"
ATTR_RULE_LAST_HIT: Final = "last_hit"
ATTR_RULE_IS_PAUSED: Final = "is_paused"
ATTR_RULE_PAUSE_UNTIL: Final = "pause_until"
ATTR_RULE_PAUSE_UNTIL_TIMESTAMP: Final = "pause_until_timestamp"
ATTR_RULE_PAUSE_REMAINING_SECONDS: Final = "pause_remaining_seconds"
ATTR_RULE_ACTIVE_TIME_SCHEDULE: Final = "active_time_schedule"
ATTR_RULE_APP_TIME_PERIOD: Final = "app_time_period"
ATTR_RULE_APP_TIME_QUOTA: Final = "app_time_quota"
ATTR_RULE_APP_TIME_USED: Final = "app_time_used"
ATTR_RULE_SCHEDULE_START_CRON: Final = "schedule_start_cron"
ATTR_RULE_SCHEDULE_DURATION: Final = "schedule_duration"
ATTR_RULE_SCHEDULE_DAYS: Final = "schedule_days"
ATTR_RULE_SCHEDULE_NEXT_START: Final = "schedule_next_start"
ATTR_RULE_SCHEDULE_NEXT_END: Final = "schedule_next_end"
ATTR_RULE_TIME_LIMIT_PERIOD_CRON: Final = "time_limit_period_cron"
ATTR_RULE_TIME_LIMIT_QUOTA: Final = "time_limit_quota"
ATTR_RULE_TIME_LIMIT_USED: Final = "time_limit_used"
ATTR_RULE_CURRENT_STATE_REASON: Final = "current_state_reason"
ATTR_RULE_LOCAL_PORT: Final = "local_port"
ATTR_RULE_PROTOCOL: Final = "protocol"
ATTR_RULE_TRUST: Final = "trust"
ATTR_RULE_USE_BF: Final = "use_bf"
ATTR_RULE_UPNP: Final = "upnp"
ATTR_RULE_QDISC: Final = "qdisc"
ATTR_RULE_RATE_LIMIT: Final = "rate_limit"
ATTR_RULE_TRAFFIC_DIRECTION: Final = "traffic_direction"
ATTR_RULE_APP_NAME: Final = "app_name"
ATTR_RULE_APP_UID: Final = "app_uid"
ATTR_RULE_DISTURB_LEVEL: Final = "disturb_level"
ATTR_SYSTEM_BOX_IMAGE_CODENAME: Final = "box_image_codename"
ATTR_SYSTEM_BOX_IMAGE_VERSION: Final = "box_image_version"
ATTR_SYSTEM_BOOT_COMPLETE: Final = "boot_complete"
ATTR_SYSTEM_CPU_USAGE_1M: Final = "cpu_usage_1m"
ATTR_SYSTEM_CLOUD_CONNECTED: Final = "cloud_connected"
ATTR_SYSTEM_HOSTS_OFFLINE: Final = "hosts_offline"
ATTR_SYSTEM_HOSTS_ONLINE: Final = "hosts_online"
ATTR_SYSTEM_HOSTS_TOTAL: Final = "hosts_total"
ATTR_SYSTEM_VPN_HOSTS_OFFLINE: Final = "vpn_hosts_offline"
ATTR_SYSTEM_VPN_HOSTS_ONLINE: Final = "vpn_hosts_online"
ATTR_SYSTEM_VPN_HOSTS_TOTAL: Final = "vpn_hosts_total"
ATTR_SYSTEM_CURRENT_WAN_USAGE: Final = "current_wan_usage"
ATTR_SYSTEM_DDNS: Final = "ddns"
ATTR_SYSTEM_DISK_USAGE_PERCENT_BY_MOUNT: Final = "disk_usage_percent_by_mount"
ATTR_SYSTEM_FIRMWARE_RELEASE_TYPE: Final = "firmware_release_type"
ATTR_SYSTEM_MEMORY_FREE_MB: Final = "memory_free_mb"
ATTR_SYSTEM_SOFTWARE_VERSION: Final = "software_version"
ATTR_SYSTEM_MEMORY_USAGE_PERCENT: Final = "memory_usage_percent"
ATTR_SYSTEM_RUNTIME_DATA_UPDATED_AT: Final = "runtime_data_updated_at"
ATTR_SYSTEM_RUNTIME_DATA_UPDATED_AT_TIMESTAMP: Final = (
    "runtime_data_updated_at_timestamp"
)
ATTR_SYSTEM_UPTIME: Final = "uptime"
ATTR_SYSTEM_UPTIME_SECONDS: Final = "uptime_seconds"
ATTR_SYSTEM_BOOTED_AT: Final = "booted_at"
ATTR_SYSTEM_BOOTED_AT_TIMESTAMP: Final = "booted_at_timestamp"
ATTR_SYSTEM_FAN_SPEED_RPM: Final = "fan_speed_rpm"
ATTR_DETAILS_TRUNCATED: Final = "details_truncated"
ATTR_SYSTEM_WAN_IP: Final = "wan_ip"
ATTR_SYSTEM_WAN_IPS: Final = "wan_ips"
ATTR_SYSTEM_WAN_ROUTING: Final = "wan_routing"
ATTR_SYSTEM_PORTS: Final = "ports"
ATTR_SYSTEM_BLUETOOTH_MAC: Final = "bluetooth_mac"
ATTR_SYSTEM_TIMEZONE: Final = "timezone"
ATTR_NETWORK_KIND: Final = "network_kind"
ATTR_NETWORK_VLAN_ID: Final = "vlan_id"
ATTR_NETWORK_PORTS: Final = "ports"
ATTR_NETWORK_IPV4_ADDRESSES: Final = "ipv4_addresses"
ATTR_NETWORK_IPV4_SUBNETS: Final = "ipv4_subnets"
ATTR_NETWORK_IPV6_ADDRESSES: Final = "ipv6_addresses"
ATTR_NETWORK_IPV6_SUBNETS: Final = "ipv6_subnets"
ATTR_NETWORK_GATEWAY: Final = "gateway"
ATTR_NETWORK_DNS_SERVERS: Final = "dns_servers"
ATTR_NETWORK_DHCP: Final = "dhcp"
ATTR_NETWORK_HOST_COUNT: Final = "host_count"
ATTR_NETWORK_TOP_TALKERS: Final = "top_talkers"
ATTR_NETWORK_USAGE: Final = "network_usage"
ATTR_NETWORK_ENABLED: Final = "enabled"
ATTR_NETWORK_MDNS_RELAY: Final = "mdns_relay"
ATTR_NETWORK_SSDP_RELAY: Final = "ssdp_relay"
# WAN routing state. `wan_role` and friends are per-WAN; the same facts at box
# level are the `wan_routing` mapping on the System Status sensor.
ATTR_WAN_ROLE: Final = "wan_role"
ATTR_WAN_IN_USE: Final = "wan_in_use"
ATTR_WAN_READY: Final = "wan_ready"
ATTR_WAN_HEALTH: Final = "wan_health"
ATTR_WAN_FAILOVER_MODE: Final = "mode"
ATTR_WAN_FAILOVER_PRIMARY: Final = "primary"
ATTR_WAN_FAILOVER_ACTIVE_WAN: Final = "active_wan"
# WAN modes, verbatim as the box spells `networkConfig.routing.global.default.type`.
# The app calls them Single WAN, Failover, and Load Balance; the wire values are
# the ones published because the app names are presentation.
WAN_MODE_PRIMARY_STANDBY: Final = "primary_standby"
WAN_MODE_LOAD_BALANCE: Final = "load_balance"
ATTR_SSID_NAME: Final = "ssid_name"
ATTR_SSID_BAND: Final = "band"
ATTR_SSID_ENCRYPTION: Final = "encryption"
ATTR_SSID_WPA3: Final = "wpa3"
ATTR_SSID_VLAN_ID: Final = "vlan_id"
ATTR_SSID_INTERFACE: Final = "interface"
ATTR_SSID_PAUSED: Final = "paused"
ATTR_SSID_CLIENT_COUNT: Final = "client_count"
ATTR_SSID_TRANSMITTED_BYTES_2G: Final = "transmitted_bytes_2g"
ATTR_SSID_TRANSMITTED_BYTES_5G: Final = "transmitted_bytes_5g"
ATTR_SSID_TRANSMITTED_BYTES_6G: Final = "transmitted_bytes_6g"
ATTR_SSID_RECEIVED_BYTES_2G: Final = "received_bytes_2g"
ATTR_SSID_RECEIVED_BYTES_5G: Final = "received_bytes_5g"
ATTR_SSID_RECEIVED_BYTES_6G: Final = "received_bytes_6g"
ATTR_AP_NAME: Final = "ap_name"
ATTR_AP_MODEL: Final = "ap_model"
ATTR_AP_CHANNEL_5G: Final = "channel_5g"
ATTR_AP_CHANNEL_2G: Final = "channel_2g"
ATTR_AP_CHANNEL_6G: Final = "channel_6g"
ATTR_AP_LED: Final = "led"
ATTR_AP_TX_POWER: Final = "tx_power"
ATTR_AP_TX_POWER_2G: Final = "tx_power_2g"
ATTR_AP_TX_POWER_5G: Final = "tx_power_5g"
ATTR_AP_TX_POWER_6G: Final = "tx_power_6g"
ATTR_AP_CHANNEL_WIDTH_2G: Final = "channel_width_2g"
ATTR_AP_CHANNEL_WIDTH_5G: Final = "channel_width_5g"
ATTR_AP_CHANNEL_WIDTH_6G: Final = "channel_width_6g"
ATTR_AP_COUNTRY: Final = "country"
ATTR_AP_MESH_MODE: Final = "mesh_mode"
ATTR_AP_TIMEZONE: Final = "timezone"
ATTR_AP_PAUSE_WIFI: Final = "pause_wifi"
ATTR_AP_DISABLE_ACL: Final = "disable_acl"
ATTR_AP_CLIENT_COUNT: Final = "client_count"
ATTR_AP_CLIENT_COUNT_2G: Final = "client_count_2g"
ATTR_AP_CLIENT_COUNT_5G: Final = "client_count_5g"
ATTR_AP_CLIENT_COUNT_6G: Final = "client_count_6g"
ATTR_AP_RADIO_TEMPERATURE_2G: Final = "radio_temperature_2g"
ATTR_AP_RADIO_TEMPERATURE_5G: Final = "radio_temperature_5g"
ATTR_AP_RADIO_TEMPERATURE_6G: Final = "radio_temperature_6g"
ATTR_AP_CPU_USAGE_PERCENT: Final = "cpu_usage_percent"
ATTR_AP_FREE_MEMORY_PERCENT: Final = "free_memory_percent"
ATTR_AP_LATENCY_MS: Final = "latency_ms"
ATTR_AP_UPLINK_SPEED_MBPS: Final = "uplink_speed_mbps"
ATTR_AP_BOOTED_AT: Final = "booted_at"
ATTR_AP_BOOTED_AT_TIMESTAMP: Final = "booted_at_timestamp"
ATTR_AP_FIRMWARE_VERSION: Final = "firmware_version"
ATTR_AP_BACKHAUL_STATE: Final = "backhaul_state"
ATTR_AP_HEALTHY: Final = "healthy"
ATTR_AP_HEALTHY_SINCE_AT: Final = "healthy_since_at"
ATTR_AP_HEALTHY_SINCE_AT_TIMESTAMP: Final = "healthy_since_at_timestamp"
ATTR_AP_UPSTREAM_RSSI: Final = "upstream_rssi"
ATTR_AP_UPSTREAM_RX_RATE: Final = "upstream_rx_rate"
ATTR_AP_UPSTREAM_TX_RATE: Final = "upstream_tx_rate"
ATTR_AP_UPLINK_MAC: Final = "uplink_mac"
ATTR_AP_ACTIVE_CONNECTIONS: Final = "active_connections"
ATTR_AP_LOAD_1M: Final = "load_1m"
ATTR_AP_LOAD_5M: Final = "load_5m"
ATTR_AP_LOAD_15M: Final = "load_15m"
ATTR_AP_FREE_STORAGE_PERCENT: Final = "free_storage_percent"
ATTR_AP_PORTS: Final = "ports"
ATTR_AP_LAST_FIRMWARE_UPDATE_AT: Final = "last_firmware_update_at"
ATTR_AP_LAST_FIRMWARE_UPDATE_AT_TIMESTAMP: Final = "last_firmware_update_at_timestamp"
ATTR_AP_LAST_CONFIG_APPLIED_AT: Final = "last_config_applied_at"
ATTR_AP_LAST_CONFIG_APPLIED_AT_TIMESTAMP: Final = "last_config_applied_at_timestamp"
ATTR_SWITCH_NAME: Final = "switch_name"
ATTR_SWITCH_MODEL: Final = "switch_model"
ATTR_SWITCH_FIRMWARE_VERSION: Final = "firmware_version"
ATTR_SWITCH_IP_ADDRESS: Final = "ip_address"
ATTR_SWITCH_PORTS: Final = "ports"
ATTR_SWITCH_CPU_USAGE_PERCENT: Final = "cpu_usage_percent"
ATTR_SWITCH_FREE_MEMORY_PERCENT: Final = "free_memory_percent"
ATTR_SWITCH_UPTIME_SECONDS: Final = "uptime_seconds"
ATTR_SWITCH_AGENT_VERSION: Final = "switch_agent_version"
ATTR_SWITCH_LIVE_FIRMWARE_VERSION: Final = "switch_live_firmware_version"
ATTR_SWITCH_POE_BUDGET_UTIL: Final = "poe_budget_util"
ATTR_SWITCH_UPLINK_PORT: Final = "uplink_port"
ATTR_SWITCH_UPSTREAM_TYPE: Final = "upstream_type"
ATTR_SWITCH_UPSTREAM_MAC: Final = "upstream_mac"
ATTR_SWITCH_UPSTREAM_NAME: Final = "upstream_name"
ATTR_SWITCH_UPSTREAM_PORT: Final = "upstream_port"
ATTR_SWITCH_HEALTH: Final = "healthy"
ATTR_SYSTEM_DOH_SERVERS: Final = "doh_servers"
ATTR_SYSTEM_DOH_KILL_SWITCH: Final = "doh_kill_switch"
ATTR_SYSTEM_SAFE_SEARCH: Final = "safe_search"
ATTR_SYSTEM_REMOTE_SUPPORT: Final = "remote_support"
ATTR_SYSTEM_RELEASE_TYPE: Final = "release_type"
ATTR_SYSTEM_AUTO_UPGRADE: Final = "auto_upgrade"
ATTR_SYSTEM_STP_ENABLED: Final = "stp_enabled"
ATTR_SYSTEM_STP_PROTOCOL: Final = "stp_protocol"
ATTR_SYSTEM_STORM_CONTROL: Final = "storm_control"
ATTR_SYSTEM_FLOW_CONTROL: Final = "flow_control"
ATTR_SYSTEM_LLDP_ENABLED: Final = "lldp_enabled"
ATTR_SYSTEM_WIFI_AUTO_STEER: Final = "wifi_auto_steer"
ATTR_SYSTEM_WIFI_AUTO_OPTIMIZE: Final = "wifi_auto_optimize"
ATTR_SYSTEM_WIFI_DFS_CHANNELS: Final = "wifi_dfs_channels"
ATTR_NETWORK_BLOCK_ICMP: Final = "block_icmp"
ATTR_ACTIVITY_REFERENCE_AT: Final = "activity_reference_at"
ATTR_ACTIVITY_REFERENCE_AT_TIMESTAMP: Final = "activity_reference_at_timestamp"
ATTR_ONLINE_WINDOW_SECONDS: Final = "online_window_seconds"
ATTR_DEVICE_TRACKER_AWAY_WINDOW_SECONDS: Final = "away_window_seconds"
ATTR_DEVICE_TRACKER_AP_MAC: Final = "ap_mac"
ATTR_DEVICE_TRACKER_BSSID: Final = "bssid"
ATTR_DEVICE_TRACKER_ACCESS_POINT: Final = "access_point"
ATTR_DEVICE_TRACKER_SSID: Final = "ssid"
ATTR_DEVICE_TRACKER_BAND: Final = "band"
ATTR_DEVICE_TRACKER_IS_WIRED: Final = "is_wired"
ATTR_DEVICE_TRACKER_SWITCH_MAC: Final = "switch_mac"
ATTR_DEVICE_TRACKER_SWITCH_PORT: Final = "switch_port"
ATTR_WATCHED_DEVICE_CONNECTION_TYPE: Final = "connection_type"
ATTR_WATCHED_DEVICE_HOST_GROUP: Final = "host_group"
ATTR_WATCHED_DEVICE_HOST_NAME: Final = "host_name"
ATTR_WATCHED_DEVICE_HOST_DEVICE_TYPE: Final = "host_device_type"
ATTR_WATCHED_DEVICE_DNS_DOMAIN: Final = "dns_domain"
ATTR_WATCHED_DEVICE_DOWNLOAD_USAGE: Final = "download_usage"
ATTR_WATCHED_DEVICE_DNS_FQDN: Final = "dns_fqdn"
ATTR_WATCHED_DEVICE_DNS_HOSTNAME: Final = "dns_hostname"
ATTR_WATCHED_DEVICE_IP_ADDRESS: Final = "host_ip"
ATTR_WATCHED_DEVICE_LAST_ACTIVE: Final = "last_active_at"
ATTR_WATCHED_DEVICE_LAST_ACTIVE_TIMESTAMP: Final = "last_active_at_timestamp"
ATTR_WATCHED_DEVICE_MONITORING: Final = "monitoring"
ATTR_WATCHED_DEVICE_NETWORK_NAME: Final = "network_name"
ATTR_WATCHED_DEVICE_UPLOAD_USAGE: Final = "upload_usage"
ATTR_WATCHED_DEVICE_TOPOLOGY_CONNECTION_TYPE: Final = "topology_connection_type"
ATTR_WATCHED_DEVICE_WIFI_AP: Final = "wifi_ap"
ATTR_WATCHED_DEVICE_WIFI_BAND: Final = "wifi_band"
ATTR_WATCHED_DEVICE_WIFI_CHANNEL: Final = "wifi_channel"
ATTR_WATCHED_DEVICE_WIFI_RSSI: Final = "wifi_rssi"
ATTR_WATCHED_DEVICE_WIFI_RX_RATE: Final = "wifi_rx_rate"
ATTR_WATCHED_DEVICE_WIFI_SNR: Final = "wifi_snr"
ATTR_WATCHED_DEVICE_WIFI_SSID: Final = "wifi_ssid"
ATTR_WATCHED_DEVICE_WIFI_TX_RATE: Final = "wifi_tx_rate"
ATTR_WATCHED_USER_APP_USAGE_BY_APP: Final = "app_usage_by_app"
ATTR_WATCHED_USER_ASSOCIATED_HOST_COUNT: Final = "associated_host_count"
ATTR_WATCHED_USER_ASSOCIATED_HOST_GROUP: Final = "associated_host_group"
ATTR_WATCHED_USER_ASSOCIATED_HOSTS: Final = "associated_hosts"
ATTR_WATCHED_USER_LAST_ACTIVE: Final = "last_active_at"
ATTR_WATCHED_USER_LAST_ACTIVE_TIMESTAMP: Final = "last_active_at_timestamp"
ATTR_WATCHED_USER_UNIQUE_USAGE_TODAY: Final = "unique_usage_today"
ATTR_SPEED_TEST_DOWNLOAD_MBYTES: Final = "download_megabytes"
ATTR_SPEED_TEST_ISP: Final = "isp"
ATTR_SPEED_TEST_JITTER: Final = "jitter"
ATTR_SPEED_TEST_LATENCY: Final = "latency"
ATTR_SPEED_TEST_MANUAL: Final = "manual"
ATTR_SPEED_TEST_PACKET_LOSS: Final = "packet_loss"
ATTR_SPEED_TEST_PUBLIC_IP: Final = "public_ip"
ATTR_SPEED_TEST_SERVER_COUNTRY: Final = "server_country"
ATTR_SPEED_TEST_SERVER_HOST: Final = "server_host"
ATTR_SPEED_TEST_SERVER_ID: Final = "server_id"
ATTR_SPEED_TEST_SERVER_LOCATION: Final = "server_location"
ATTR_SPEED_TEST_SERVER_SPONSOR: Final = "server_sponsor"
ATTR_SPEED_TEST_SUCCESS: Final = "success"
ATTR_SPEED_TEST_TESTED_AT: Final = "tested_at"
ATTR_SPEED_TEST_TESTED_AT_TIMESTAMP: Final = "tested_at_timestamp"
ATTR_SPEED_TEST_UPLOAD: Final = "upload_speed"
ATTR_SPEED_TEST_UPLOAD_MBYTES: Final = "upload_megabytes"
ATTR_SPEED_TEST_VENDOR: Final = "vendor"
ATTR_SPEED_TEST_WAN_NAME: Final = "wan_name"
ATTR_SPEED_TEST_WAN_UUID: Final = "wan_uuid"
ATTR_INTERNET_QUALITY_PING_TARGET: Final = "ping_target"
ATTR_INTERNET_QUALITY_SAMPLED_AT: Final = "sampled_at"
ATTR_INTERNET_QUALITY_SAMPLED_AT_TIMESTAMP: Final = "sampled_at_timestamp"
ATTR_INTERNET_QUALITY_PING_LATENCY: Final = "ping_latency"
ATTR_INTERNET_QUALITY_PING_LATENCY_MAX: Final = "ping_latency_max"
ATTR_INTERNET_QUALITY_PING_LATENCY_MEDIAN: Final = "ping_latency_median"
ATTR_INTERNET_QUALITY_PING_LATENCY_MIN: Final = "ping_latency_min"
ATTR_INTERNET_QUALITY_PING_PACKET_LOSS: Final = "ping_packet_loss"
ATTR_INTERNET_QUALITY_WAN_NAME: Final = "wan_name"
ATTR_INTERNET_QUALITY_WAN_UUID: Final = "wan_uuid"

# Service input fields
SERVICE_FIELD_CONFIG_ENTRY_ID: Final = "config_entry_id"
SERVICE_FIELD_CONFIG_ENTRY_NAME: Final = "config_entry_name"
SERVICE_FIELD_DETAIL: Final = "detail"
SERVICE_FIELD_ENABLED: Final = "enabled"
SERVICE_FIELD_MINUTES: Final = "minutes"
SERVICE_FIELD_INCLUDE: Final = "include"
SERVICE_FIELD_CURRENT_PERIODS: Final = "current_periods"
SERVICE_FIELD_HISTORY_COUNT: Final = "history_count"
SERVICE_FIELD_HISTORY_PERIOD: Final = "history_period"
SERVICE_FIELD_HOST_ID: Final = "host_id"
SERVICE_FIELD_HOST_MAC: Final = "host_mac"
SERVICE_FIELD_HOST_NAME: Final = "host_name"
SERVICE_FIELD_CONFIRM: Final = "confirm"
SERVICE_FIELD_DNS_HOSTNAME: Final = "dns_hostname"
SERVICE_FIELD_MODE: Final = "mode"
SERVICE_FIELD_NEW_NAME: Final = "new_name"
SERVICE_FIELD_HOST_DEVICE_TYPE: Final = "host_device_type"
SERVICE_FIELD_USAGE_HISTORY_APP_IDS: Final = "app_ids"
SERVICE_FIELD_USAGE_HISTORY_BEGIN: Final = "begin"
SERVICE_FIELD_USAGE_HISTORY_END: Final = "end"
SERVICE_FIELD_USAGE_HISTORY_GRANULARITY: Final = "granularity"
SERVICE_FIELD_LIMIT: Final = "limit"
SERVICE_FIELD_WINDOW_DAYS: Final = "window_days"
SERVICE_FIELD_INCLUDE_DNS: Final = "include_dns"
SERVICE_FIELD_GROUP_NAME: Final = "group_name"
SERVICE_FIELD_GROUP_ID: Final = "group_id"
SERVICE_FIELD_USER_NAME: Final = "user_name"
SERVICE_FIELD_USER_ID: Final = "user_id"
SERVICE_FIELD_CLEAR: Final = "clear"
SERVICE_FIELD_KIND: Final = "kind"
SERVICE_FIELD_ONLINE: Final = "online"
SERVICE_FIELD_USER: Final = "user"
SERVICE_FIELD_ACTION: Final = "action"
SERVICE_FIELD_APPLIES_TO: Final = "applies_to"
SERVICE_FIELD_INCLUDE_PURPOSE: Final = "include_purpose"
SERVICE_FIELD_INCLUDE_SYSTEM_MANAGED: Final = "include_system_managed"

# Rule purposes that are product-owned and never user-facing. They are excluded
# from rule listings unless explicitly requested: on a real box they outnumber
# user rules several times over.
HIDDEN_RULE_PURPOSES: Final = ("dap", "family")
SERVICE_FIELD_NETWORK_NAME: Final = "network_name"
SERVICE_FIELD_NETWORK_UUID: Final = "network_uuid"

# A rule's scope can name a whole population instead of specific hosts. It is a flag
# rather than a `scope_kind: "all"` value for two reasons: the wide case must be
# chosen rather than reached by leaving a field out, and on the wire an empty scope
# *is* the wide case -- so a scope that gets dropped by mistake would silently widen
# a rule. Naming it `all_hosts` keeps the machine word (`host`, never `device`).
SERVICE_FIELD_ALL_HOSTS: Final = "all_hosts"

# How a rule names what it applies to, on the wire. A rule carries its scope as a
# list of prefixed references, and the prefix says what kind each one is. The
# vocabulary lives here rather than in the API client because it is shared: the client
# reads these back and the service layer writes them, and a second copy is how the two
# would drift.
#
# **A user is a group-prefixed reference.** The box expresses a rule's user attachment
# as `tag:<affiliated_tag_id>` -- the *group* prefix carrying the user's affiliated
# backing tag -- not as `utag:<user_id>`. The client's reader reconciles exactly that
# shape, resolving a `tag:` reference to a user when the id is an affiliated tag. So a
# `utag:` reference, which looks like the obvious choice from this list, is wrong for
# a rule.
TAG_REF_PREFIX_GROUP: Final = "tag"
TAG_REF_PREFIX_DEVICE: Final = "dtag"
TAG_REF_PREFIX_USER: Final = "utag"
TAG_REF_PREFIX_USER_ALT: Final = "userTag"
TAG_REF_PREFIX_NETWORK: Final = "intf"
TAG_REF_SEPARATOR: Final = ":"


def build_tag_reference(prefix: str, value: str) -> str:
    """Return one prefixed rule-scope reference as the wire expects it."""
    return f"{prefix}{TAG_REF_SEPARATOR}{value}"


SERVICE_FIELD_OFFSET: Final = "offset"
SERVICE_FIELD_REFRESH: Final = "refresh"
SERVICE_FIELD_RESERVED_IPV4: Final = "reserved_ipv4"
SERVICE_FIELD_SECTIONS: Final = "sections"
SERVICE_FIELD_RULE_DURATION: Final = "duration"
SERVICE_FIELD_RULE_RESUME_AT: Final = "resume_at"
SERVICE_FIELD_TOP_N: Final = "top_n"
SERVICE_FIELD_SAMPLE_SECONDS: Final = "sample_seconds"
SERVICE_FIELD_WAN_NAME: Final = "wan_name"
SERVICE_FIELD_WAN_UUID: Final = "wan_uuid"
SERVICE_FIELD_WINDOW: Final = "window"
SERVICE_FIELD_WINDOW_HOURS: Final = "window_hours"
SERVICE_FIELD_RECORD_COUNT: Final = "record_count"
SERVICE_FIELD_FETCH_ALL_RECORDS: Final = "fetch_all_records"
SERVICE_FIELD_SSID_PROFILE_ID: Final = "ssid_profile_id"

# Default query windows. The network usage default is the smallest supported
# window so the common call stays cheap; the WAN usage default is day+week, the
# periods callers actually ask for.
DEFAULT_NETWORK_USAGE_WINDOW: Final = "last_60_minutes"
DEFAULT_WAN_USAGE_CURRENT_PERIODS: Final = ("day", "week")
DEFAULT_WAN_EVENT_WINDOW_DAYS: Final = 7

# The flow report's default window. The box serves its own 24-hour window when a
# request carries no time bounds at all, which is what this mirrors; it is a
# constant because the box can change that default, and a caller asking for a
# wider window is served 24 hours anyway rather than being told.
DEFAULT_FLOW_REPORT_WINDOW_HOURS: Final = 24

# The most records one flow-log or block-log request will return, measured. The
# box caps a positive ``count`` here and silently returns this many for anything
# larger, so a full 24-hour window on a busy target needs pagination rather than a
# bigger request. A non-positive ``count`` bypasses the cap and returns the whole
# retained window, so a caller-supplied count is never forwarded unvalidated.
MAX_FLOW_LOG_PAGE_SIZE: Final = 5000

# The smallest page worth asking for. Below this the box's behaviour is undefined
# rather than merely small -- measured: `count: 1` returned zero rows while
# `count: 0` returned 100 -- so a caller-supplied count is clamped to at least
# this rather than forwarded. It is a constant because the service schema and the
# client must agree on it: a schema that admitted a smaller value would have the
# client silently adjust it.
MIN_FLOW_LOG_PAGE_SIZE: Final = 50

# The all-available walk stops on a wall-clock deadline rather than a row cap, so
# a slow box cannot stall a report indefinitely. It is deliberately not a service
# field: a caller able to raise it without limit would defeat its purpose.
FLOW_LOG_PAGE_DEADLINE_SECONDS: Final = 30

# The box averages each live-throughput reading over 2 seconds, so the rates are
# only meaningful in whole readings and the achievable windows are even seconds.
# An odd request is served at the next even second rather than rejected: rejecting
# is a worse answer than serving the nearest window it can honour, as long as the
# response says which window that was. It rounds up and never down, because a
# caller asking for 5 seconds must not receive 4 -- `round(5 / 2)` is 2 in Python,
# which is the bug this replaced.
LIVE_SAMPLE_READING_SECONDS: Final = 2
LIVE_SAMPLE_SECONDS_MIN: Final = 2
LIVE_SAMPLE_SECONDS_MAX: Final = 30
# Every window a request can be served at, in order. Shared so the service schema,
# the tool schema and the documentation cannot disagree about the range.
LIVE_SAMPLE_SECONDS_CHOICES: Final = tuple(
    range(
        LIVE_SAMPLE_SECONDS_MIN,
        LIVE_SAMPLE_SECONDS_MAX + 1,
        LIVE_SAMPLE_READING_SECONDS,
    )
)


def served_live_sample_seconds(requested: int) -> int:
    """Return the even sample window a request is served at.

    Rounded up so the answer always covers at least what was asked for, then
    clamped to the range the service admits. The result is what the response
    reports as ``sample_seconds``; the request is echoed beside it.
    """
    readings = -(-requested // LIVE_SAMPLE_READING_SECONDS)
    return min(
        max(readings * LIVE_SAMPLE_READING_SECONDS, LIVE_SAMPLE_SECONDS_MIN),
        LIVE_SAMPLE_SECONDS_MAX,
    )


# Which unit a rollup family's `count` is in. The box overloads the field and
# documents doing so: "number of TCP connections or UDP sessions for flow, or
# block count for blocked flow". Measured, the byte families run 49,148+ against
# the blocked ones' 5,410 maximum, so reading one as the other is not a rounding
# error -- it is a thousands-fold misstatement.
FLOW_UNIT_BYTES: Final = "bytes"
FLOW_UNIT_BLOCKED: Final = "blocked"
FLOW_UNIT_CONNECTIONS: Final = "connections"

# A flow's direction, taken from the family name and never from `fd`. Measured:
# `fd` is "in" on all 199 `download` rows *and* all 199 `upload` rows, so it
# cannot be a byte direction. `local` is a third case -- the traffic never left
# the network, so it is neither inbound nor outbound.
FLOW_DIRECTION_INBOUND: Final = "inbound"
FLOW_DIRECTION_OUTBOUND: Final = "outbound"
FLOW_DIRECTION_LOCAL: Final = "local"

# The flow report's two depth levels. A summary is one rollup request and carries
# no records; records adds the flow log and the block log, which are separate
# reads and are only made when asked for.
# The one `detail` vocabulary. A service returns either its summary or everything it
# can, and that is the same question everywhere it is asked -- so one pair of values,
# not the boolean, `standard` and `records` this replaces. What differs between
# services is what "everything" costs: for some it is extra fields, for others an extra
# request, and for the flow report it is the raw record log. That belongs in the field's
# description, not in a second set of value names.
DETAIL_SUMMARY: Final = "summary"
DETAIL_FULL: Final = "full"
DETAIL_LEVELS: Final = (DETAIL_SUMMARY, DETAIL_FULL)

# The one include that widens a report: it adds the host identifiers the caller did
# not itself name (member ranking, a destination's host ids, a record's host id and
# address). Destination hostnames and addresses are never gated -- they are the
# report's subject -- and a host target needs no flag at all, because it contains no
# identity beyond the host that was asked for.
FLOW_REPORT_INCLUDE_HOST_DETAIL: Final = "host_detail"

# The page a records read asks for when the caller does not say. One page is the
# default because a full day on a busy target is thousands of records; asking for
# everything is an explicit choice, not a side effect of reading records.
DEFAULT_FLOW_REPORT_RECORD_COUNT: Final = 300

# Config entry data and options keys
CONF_AID: Final = "aid"
CONF_EID: Final = "eid"
CONF_GID: Final = "gid"
CONF_HOST: Final = "host"
CONF_LICENSE: Final = "license"
CONF_LOCAL_IP: Final = "local_ip"
CONF_QR_JSON: Final = "qr_json"
CONF_SELECTED_RULE_IDS: Final = "selected_rule_ids"
CONF_SELECTED_RULE_TEMPLATES: Final = "selected_rule_templates"
CONF_SYMMETRIC_KEY: Final = "symmetric_key"
CONF_DEVICE_TRACKERS: Final = "device_trackers"
CONF_UPDATE_INTERVAL: Final = "update_interval"
CONF_DEVICE_TRACKER_AWAY_WINDOW: Final = "device_tracker_away_window"
CONF_WATCHED_DEVICE_ONLINE_WINDOW: Final = "watched_device_online_window"
CONF_WATCHED_DEVICES: Final = "watched_devices"
CONF_WATCHED_USERS: Final = "watched_users"
CONF_ENABLE_NETWORK_ENTITIES: Final = "enable_network_entities"
CONF_ENABLE_SSID_ENTITIES: Final = "enable_ssid_entities"
CONF_WIFI_CLIENT_TRACKERS: Final = "wifi_client_trackers"
CONF_WIRED_CLIENT_TRACKERS: Final = "wired_client_trackers"
CONF_LLM_TOOL_MODE: Final = "llm_tool_mode"

DEFAULT_ENABLE_NETWORK_ENTITIES = True
DEFAULT_ENABLE_SSID_ENTITIES = True
DEFAULT_WIFI_CLIENT_TRACKERS: Final = False
DEFAULT_WIRED_CLIENT_TRACKERS: Final = False

APP_API_BASE: Final = "https://firewalla.encipher.io/app/api/v2"
APP_GROUP_ENDPOINT_CANDIDATES: Final = (
    "/ept/group/me",
    "/ept/groups/me",
)
FIREWALLA_PROTOCOL_CLIENT_ID: Final = "com.rottiesoft.circle"
FIREWALLA_PROTOCOL_CLIENT_KEY: Final = "fbb05afa-9145-41f1-8076-9de8be56f104"
FIREWALLA_PROTOCOL_CLIENT_VERSION: Final = "1.68.89"

DEFAULT_UPDATE_INTERVAL_MINUTES: Final = 3
# Presence: how long after going quiet a tracked device still counts as home.
# This is the device tracker's own question ("is it home?"), deliberately longer
# and wall-clock based, because a device can be connected while nobody is home.
DEFAULT_DEVICE_TRACKER_AWAY_WINDOW_MINUTES: Final = 15
# Connectivity: how long a device can be idle and still count as *connected*.
# This is the connectivity definition, so it is shared by every surface that
# reports online state: the watched-device sensors, the device counts, the VPN
# peer counts, the runtime inventory summary, and the `online` field in the host
# list. Keep it distinct from the presence window above; only connectivity
# belongs here, and 5 minutes is the intended tolerance: a device quiet longer
# than that is treated as disconnected rather than still active.
DEFAULT_WATCHED_DEVICE_ONLINE_WINDOW_MINUTES: Final = 5

#: Inventory windows for the System Status new-host summaries, in seconds.
NEW_HOSTS_24H_WINDOW_SECONDS: Final = 86_400
NEW_HOSTS_7D_WINDOW_SECONDS: Final = 604_800

# LLM/MCP tool exposure. The summary tier registers one curated, non-identifying
# report; read tools are the low-risk step up; control tools require an explicit
# opt-in. "full" additionally exposes destructive operations (data-destroying or
# bulk) for users prepared to monitor closely.
LLM_TOOL_MODE_OFF: Final = "off"
LLM_TOOL_MODE_SUMMARY_ONLY: Final = "summary_only"
LLM_TOOL_MODE_READ_ONLY: Final = "read_only"
LLM_TOOL_MODE_READ_AND_CONTROL: Final = "read_and_control"
LLM_TOOL_MODE_FULL: Final = "full"
LLM_TOOL_MODES: Final = (
    LLM_TOOL_MODE_OFF,
    LLM_TOOL_MODE_SUMMARY_ONLY,
    LLM_TOOL_MODE_READ_ONLY,
    LLM_TOOL_MODE_READ_AND_CONTROL,
    LLM_TOOL_MODE_FULL,
)
DEFAULT_LLM_TOOL_MODE: Final = LLM_TOOL_MODE_SUMMARY_ONLY
MIN_UPDATE_INTERVAL_MINUTES: Final = 1
MIN_DEVICE_TRACKER_AWAY_WINDOW_MINUTES: Final = 5
MIN_WATCHED_DEVICE_ONLINE_WINDOW_MINUTES: Final = 3
MAX_UPDATE_INTERVAL_MINUTES: Final = 10
DEFAULT_UPDATE_INTERVAL: Final = timedelta(minutes=DEFAULT_UPDATE_INTERVAL_MINUTES)
DEFAULT_GROUP_POLL_ATTEMPTS: Final = 20
DEFAULT_GROUP_POLL_INTERVAL: Final = 3.0
DEFAULT_INIT_TARGET: Final = "0.0.0.0"
DEFAULT_FIREWALLA_HOST: Final = "fire.walla"
DEFAULT_PAIRING_DEVICE_NAME: Final = "Firewalla-Local-HA-v1"
DEFAULT_BOX_NAME: Final = "Firewalla"
ENTITY_SUFFIX_BINARY_SENSOR: Final = "binary_sensor"
ENTITY_SUFFIX_BUTTON: Final = "button"
ENTITY_SUFFIX_DEVICE_TRACKER: Final = "device_tracker"
ENTITY_SUFFIX_SENSOR: Final = "sensor"
ENTITY_SUFFIX_SWITCH: Final = "switch"
PLATFORM_BINARY_SENSOR: Final = "binary_sensor"
PLATFORM_BUTTON: Final = "button"
PLATFORM_DEVICE_TRACKER: Final = "device_tracker"
PLATFORM_SENSOR: Final = "sensor"
PLATFORM_SWITCH: Final = "switch"
# A group and a user assignment are the same Firewalla protocol object (a host tag),
# so every surface that reports membership discriminates it with these two values.
MembershipKind = Literal["group", "user"]
MEMBERSHIP_KIND_GROUP: Final = get_args(MembershipKind)[0]
MEMBERSHIP_KIND_USER: Final = get_args(MembershipKind)[1]
RULE_ACTION_ALLOW: Final = "allow"
ATTR_ALARM_ACTIVE_COUNT: Final = "active_count"
ATTR_ALARM_ARCHIVED_COUNT: Final = "archived_count"
ATTR_ALARM_PENDING_COUNT: Final = "pending_count"
ATTR_ALARM_CATEGORY_COUNTS: Final = "active_by_category"
ATTR_ALARM_CATEGORY_COUNTS_COMPLETE: Final = "active_by_category_complete"
ATTR_ALARM_TYPE: Final = "alarm_type"
ATTR_ALARM_HOST_NAME: Final = "host_name"
ATTR_ALARM_MESSAGE: Final = "message"
ATTR_ALARM_FIRED_AT: Final = "fired_at"
ATTR_ALARM_FIRED_AT_TIMESTAMP: Final = "fired_at_timestamp"
ATTR_ALARM_ID: Final = "alarm_id"
ATTR_ALARM_WEAK_PASSWORDS: Final = "weak_passwords"
ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT: Final = "last_weak_password_scan_at"
ATTR_ALARM_LAST_WEAK_PASSWORD_SCAN_AT_TIMESTAMP: Final = (
    "last_weak_password_scan_at_timestamp"
)
ATTR_ALARM_BLOCKED_DESTINATIONS_TODAY: Final = "blocked_destinations_today"
ATTR_ALARM_BLOCKED_INBOUND_TODAY: Final = "blocked_inbound_today"
ATTR_ALARM_UPNP_MAPPINGS: Final = "upnp_mappings"
ATTR_SYSTEM_NEW_HOSTS_24H: Final = "new_hosts_24h"
ATTR_SYSTEM_NEW_HOSTS_7D: Final = "new_hosts_7d"
RULE_ACTION_BLOCK: Final = "block"
RULE_ACTION_DISTURB: Final = "disturb"
RULE_ACTION_QOS: Final = "qos"
RULE_ACTION_ROUTE: Final = "route"
RULE_STATE_REASON_DISABLED: Final = "disabled"
RULE_STATE_REASON_ENABLED: Final = "enabled"
RULE_STATE_REASON_OFF_SCHEDULE: Final = "off_schedule"
RULE_STATE_REASON_ON_SCHEDULE: Final = "on_schedule"
RULE_STATE_REASON_PAUSED: Final = "paused"
RULE_STATE_REASON_TIME_LIMIT_ACTIVE: Final = "time_limit_active"
RULE_STATE_REASON_TIME_LIMIT_REACHED: Final = "time_limit_reached"
RULE_PURPOSE_DAP: Final = "dap"
RULE_PURPOSE_FIREWALL: Final = "firewall"
RULE_PURPOSE_FAMILY: Final = "family"
RULE_PURPOSE_PORT_FORWARDING: Final = "port_forwarding"
RULE_TARGET_TAG: Final = "TAG"
RULE_TARGET_TYPE_CATEGORY: Final = "category"
RULE_TARGET_TYPE_DNS: Final = "dns"
RULE_TARGET_TYPE_IP: Final = "ip"
RULE_TARGET_TYPE_MAC: Final = "mac"
RULE_TARGET_TYPE_NETWORK: Final = "network"
RULE_TARGET_TYPE_REMOTE_PORT: Final = "remotePort"

# Every matcher type a live rule can carry, which is what a rule filter may ask for.
# The read side produces all six, so a filter that accepted fewer would reject values
# it had just returned.
RULE_TARGET_TYPES: Final = (
    RULE_TARGET_TYPE_CATEGORY,
    RULE_TARGET_TYPE_DNS,
    RULE_TARGET_TYPE_IP,
    RULE_TARGET_TYPE_MAC,
    RULE_TARGET_TYPE_NETWORK,
    RULE_TARGET_TYPE_REMOTE_PORT,
)

# What `create_rule` can build. A deliberate subset: the create path is verified for
# these three, and the wider set above describes rules the box may hold rather than
# rules this integration can author.
CREATE_RULE_TARGET_TYPES: Final = (
    RULE_TARGET_TYPE_DNS,
    RULE_TARGET_TYPE_IP,
    RULE_TARGET_TYPE_MAC,
)
CONFIG_ERROR_CANNOT_CONNECT: Final = "cannot_connect"
CONFIG_ERROR_INVALID_HOST: Final = "invalid_host"
CONFIG_ERROR_INVALID_QR: Final = "invalid_qr"
CONFIG_ERROR_WRONG_ACCOUNT: Final = "wrong_account"
SERVICE_GET_RUNTIME_INVENTORY: Final = "get_runtime_inventory"
SERVICE_GET_HOSTS: Final = "get_hosts"
SERVICE_GET_NETWORK_CONFIG: Final = "get_network_config"
SERVICE_GET_NETWORK_USAGE: Final = "get_network_usage"
SERVICE_GET_SPEED_TESTS: Final = "get_speed_tests"
SERVICE_GET_INTERNET_QUALITY: Final = "get_internet_quality"
SERVICE_GET_LIVE_THROUGHPUT: Final = "get_live_throughput"
SERVICE_GET_TIME_USAGE: Final = "get_time_usage"
SERVICE_GET_WAN_USAGE: Final = "get_wan_usage"
SERVICE_GET_WAN_EVENTS: Final = "get_wan_events"
SERVICE_SET_HOST_NAME: Final = "set_host_name"
SERVICE_SET_HOST_DNS_HOSTNAME: Final = "set_host_dns_hostname"
SERVICE_SET_HOST_DEVICE_TYPE: Final = "set_host_device_type"
SERVICE_SET_HOST_DHCP_RESERVATION: Final = "set_host_dhcp_reservation"
SERVICE_SET_HOST_MEMBERSHIP: Final = "set_host_membership"
SERVICE_SET_HOST_MONITORING: Final = "set_host_monitoring"
SERVICE_SET_HOST_EMERGENCY_ACCESS: Final = "set_host_emergency_access"
SERVICE_SET_HOST_NOTIFY_WHEN_NEXT_OFFLINE: Final = "set_host_notify_when_next_offline"
SERVICE_SET_HOST_NOTIFY_WHEN_NEXT_ONLINE: Final = "set_host_notify_when_next_online"
SERVICE_WAKE_HOST: Final = "wake_host"
SERVICE_DELETE_HOST: Final = "delete_host"
SERVICE_PAUSE_RULE: Final = "pause_rule"
SERVICE_RESUME_RULE: Final = "resume_rule"
SERVICE_RUN_INTERNET_SPEED_TEST: Final = "run_internet_speed_test"
SERVICE_SET_SSID_PAUSED: Final = "set_ssid_paused"
SERVICE_GET_WIRELESS_STATUS: Final = "get_wireless_status"
SERVICE_GET_ALARMS: Final = "get_alarms"
SERVICE_GET_RULES: Final = "get_rules"
SERVICE_SYNC_RUNTIME: Final = "sync_runtime"
SERVICE_GET_SYSTEM_OVERVIEW: Final = "get_system_overview"
SERVICE_GET_FLOW_REPORT: Final = "get_flow_report"
SERVICE_CREATE_RULE: Final = "create_rule"
SERVICE_ARCHIVE_ALARMS: Final = "archive_alarms"
SERVICE_DELETE_ALARMS: Final = "delete_alarms"
SERVICE_MUTE_ALARM: Final = "mute_alarm"
SERVICE_UNMUTE_ALARM: Final = "unmute_alarm"
SERVICE_DELETE_RULE: Final = "delete_rule"
SERVICE_FIELD_ALARM_ID: Final = "alarm_id"
SERVICE_FIELD_ALARM_TARGET_TYPE: Final = "alarm_target_type"
SERVICE_FIELD_ALARM_TARGET_VALUE: Final = "alarm_target_value"
SERVICE_FIELD_ALARM_STATUS: Final = "alarm_status"
SERVICE_FIELD_ALARM_TYPE: Final = "alarm_type"
SERVICE_FIELD_DURATION: Final = "duration"
SERVICE_FIELD_EXCEPTION_ID: Final = "exception_id"
SERVICE_FIELD_TARGET_TYPE: Final = "target_type"
SERVICE_FIELD_TARGET_VALUE: Final = "target_value"
SERVICE_FIELD_SCOPE_KIND: Final = "scope_kind"
SERVICE_FIELD_SCOPE_TARGET: Final = "scope_target"
SERVICE_FIELD_INCLUDE_ARCHIVED: Final = "include_archived"
SERVICE_FIELD_INCLUDE_EXCEPTIONS: Final = "include_exceptions"
SERVICE_FIELD_RULE_ID: Final = "rule_id"
ALARM_SERVICE_MAX_LIMIT: Final = 500

# Which alarms one bulk operation acts on. The box populates three sets -- its
# snapshot reports active, archived and pending counts -- but only these two are
# reachable through the alarm commands, so the vocabulary names what the operation
# can actually select rather than everything the box models.
ALARM_STATUS_ACTIVE: Final = "active"
ALARM_STATUS_ARCHIVED: Final = "archived"

# What an alarm silence targets. The caller's vocabulary, deliberately distinct from
# the wire's (`alarmType` / `dns` / `ip`), because the alarm's own `alarm_type` value
# is what `alarm_target_value` carries -- naming both the same thing would make
# "target the alarm type ALARM_INTEL" read as a contradiction.
ALARM_TARGET_ALARM_TYPE: Final = "alarm_type"
ALARM_TARGET_DOMAIN: Final = "domain"
ALARM_TARGET_IP: Final = "ip"
ALARM_TARGET_TYPES: Final = (
    ALARM_TARGET_ALARM_TYPE,
    ALARM_TARGET_DOMAIN,
    ALARM_TARGET_IP,
)

# The selector field sets the alarm services enforce "exactly one of" against.
# Naming them in one place is what lets the archive, delete and silence services
# raise the same message for the same mistake.
ALARM_SET_SELECTOR_FIELDS: Final = (
    SERVICE_FIELD_ALARM_ID,
    SERVICE_FIELD_ALARM_STATUS,
)
HOST_DEVICE_TYPE_OPTIONS: Final = (
    "desktop",
    "phone",
    "tablet",
    "wearable",
    "personal_default",
    "console",
    "smart speaker",
    "tv",
    "projector",
    "entertainment_default",
    "switch",
    "automation",
    "iot_default",
    "peripheral",
    "router",
    "camera",
    "network_default",
    "nas",
    "printer",
    "security",
    "sensor",
    "car browser",
    "business",
    "medical",
    "ap",
)
VPN_PEER_MAC_PREFIXES: Final = ("wg_peer", "awg_peer")
TRANS_KEY_EXCEPTION_CONFIG_ENTRY_NAME_AMBIGUOUS: Final = "config_entry_name_ambiguous"
TRANS_KEY_EXCEPTION_CONFIG_ENTRY_NAME_NOT_FOUND: Final = "config_entry_name_not_found"
TRANS_KEY_EXCEPTION_CONFIG_ENTRY_NOT_FOUND: Final = "config_entry_not_found"
TRANS_KEY_EXCEPTION_CONFIG_ENTRY_NOT_LOADED: Final = "config_entry_not_loaded"
TRANS_KEY_EXCEPTION_INVALID_DURATION: Final = "invalid_duration"
TRANS_KEY_EXCEPTION_MULTIPLE_ENTRIES_LOADED: Final = "multiple_entries_loaded"
TRANS_KEY_EXCEPTION_HOST_NAME_AMBIGUOUS: Final = "host_name_ambiguous"
TRANS_KEY_EXCEPTION_HOST_NOT_FOUND: Final = "host_not_found"
TRANS_KEY_EXCEPTION_HOST_POLICY_NOT_SUPPORTED: Final = "host_policy_not_supported"
TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_CONFLICT: Final = (
    "host_reservation_ipv4_conflict"
)
TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_IN_USE: Final = "host_reservation_ipv4_in_use"
TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_INVALID: Final = (
    "host_reservation_ipv4_invalid"
)
TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_NETWORK_AMBIGUOUS: Final = (
    "host_reservation_ipv4_network_ambiguous"
)
TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_NETWORK_NOT_FOUND: Final = (
    "host_reservation_ipv4_network_not_found"
)
TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_OUT_OF_RANGE: Final = (
    "host_reservation_ipv4_out_of_range"
)
TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_REQUIRED: Final = (
    "host_reservation_ipv4_required"
)
TRANS_KEY_EXCEPTION_HOST_REQUIRED: Final = "host_required"
TRANS_KEY_EXCEPTION_HOST_SELECTOR_CONFLICT: Final = "host_selector_conflict"
TRANS_KEY_EXCEPTION_HOST_WAKE_NOT_SUPPORTED: Final = "host_wake_not_supported"
TRANS_KEY_EXCEPTION_MEMBERSHIP_GROUP_NAME_AMBIGUOUS: Final = (
    "membership_group_name_ambiguous"
)
TRANS_KEY_EXCEPTION_MEMBERSHIP_GROUP_NOT_FOUND: Final = "membership_group_not_found"
TRANS_KEY_EXCEPTION_MEMBERSHIP_TARGET_CONFLICT: Final = "membership_target_conflict"
TRANS_KEY_EXCEPTION_MEMBERSHIP_TARGET_REQUIRED: Final = "membership_target_required"
TRANS_KEY_EXCEPTION_MEMBERSHIP_USER_NAME_AMBIGUOUS: Final = (
    "membership_user_name_ambiguous"
)
TRANS_KEY_EXCEPTION_MEMBERSHIP_USER_NOT_FOUND: Final = "membership_user_not_found"
TRANS_KEY_EXCEPTION_NETWORK_CONFIG_FAILED: Final = "network_config_failed"
TRANS_KEY_EXCEPTION_NETWORK_USAGE_FAILED: Final = "network_usage_failed"
TRANS_KEY_EXCEPTION_NETWORK_NAME_AMBIGUOUS: Final = "network_name_ambiguous"
TRANS_KEY_EXCEPTION_NETWORK_NOT_FOUND: Final = "network_not_found"
TRANS_KEY_EXCEPTION_NETWORK_REQUIRED: Final = "network_required"
TRANS_KEY_EXCEPTION_NETWORK_SELECTOR_CONFLICT: Final = "network_selector_conflict"
# One message for one rule. Every service that selects something enforces the same
# thing -- exactly one selector field, never two and never none -- so it raises the
# same key and the caller reads the same sentence wherever they meet it. Named for
# the rule rather than for the scopes that first needed it, because the alarm
# services enforce it too.
TRANS_KEY_EXCEPTION_SELECTOR_CONFLICT: Final = "selector_conflict"
TRANS_KEY_EXCEPTION_SELECTOR_REQUIRED: Final = "selector_required"
TRANS_KEY_ENTITY_BUTTON_SYNC_RUNTIME: Final = "sync_runtime"
TRANS_KEY_EXCEPTION_PAUSE_RULE_TIMING_CONFLICT: Final = "pause_rule_timing_conflict"
TRANS_KEY_EXCEPTION_RESUME_AT_IN_PAST: Final = "resume_at_in_past"
TRANS_KEY_EXCEPTION_SSID_PROFILE_NOT_FOUND: Final = "ssid_profile_not_found"
TRANS_KEY_EXCEPTION_RUN_INTERNET_SPEED_TEST_FAILED: Final = (
    "run_internet_speed_test_failed"
)
TRANS_KEY_EXCEPTION_SET_HOST_DHCP_RESERVATION_FAILED: Final = (
    "set_host_dhcp_reservation_failed"
)
TRANS_KEY_EXCEPTION_SET_HOST_DNS_HOSTNAME_FAILED: Final = "set_host_dns_hostname_failed"
TRANS_KEY_EXCEPTION_SET_HOST_DEVICE_TYPE_FAILED: Final = "set_host_device_type_failed"
TRANS_KEY_EXCEPTION_SET_HOST_NAME_FAILED: Final = "set_host_name_failed"
TRANS_KEY_EXCEPTION_SET_HOST_MEMBERSHIP_FAILED: Final = "set_host_membership_failed"
TRANS_KEY_EXCEPTION_SET_HOST_MONITORING_FAILED: Final = "set_host_monitoring_failed"
TRANS_KEY_EXCEPTION_SET_HOST_EMERGENCY_ACCESS_FAILED: Final = (
    "set_host_emergency_access_failed"
)
TRANS_KEY_EXCEPTION_SET_HOST_NOTIFY_FAILED: Final = "set_host_notify_failed"
TRANS_KEY_EXCEPTION_SPEED_TEST_WAN_NAME_AMBIGUOUS: Final = (
    "speed_test_wan_name_ambiguous"
)
TRANS_KEY_EXCEPTION_SPEED_TEST_WAN_NOT_FOUND: Final = "speed_test_wan_not_found"
TRANS_KEY_EXCEPTION_SPEED_TEST_WAN_REQUIRED: Final = "speed_test_wan_required"
TRANS_KEY_EXCEPTION_SPEED_TEST_WAN_SELECTOR_CONFLICT: Final = (
    "speed_test_wan_selector_conflict"
)
TRANS_KEY_EXCEPTION_TIME_USAGE_END_BEFORE_BEGIN: Final = "time_usage_end_before_begin"
TRANS_KEY_EXCEPTION_TIME_USAGE_SCOPE_AMBIGUOUS: Final = "time_usage_scope_ambiguous"
TRANS_KEY_EXCEPTION_TIME_USAGE_SCOPE_NOT_FOUND: Final = "time_usage_scope_not_found"
TRANS_KEY_EXCEPTION_TIME_USAGE_FAILED: Final = "time_usage_failed"
TRANS_KEY_EXCEPTION_FLOW_REPORT_SCOPE_AMBIGUOUS: Final = "flow_report_scope_ambiguous"
TRANS_KEY_EXCEPTION_FLOW_REPORT_SCOPE_NOT_FOUND: Final = "flow_report_scope_not_found"
TRANS_KEY_EXCEPTION_FLOW_REPORT_FAILED: Final = "flow_report_failed"
TRANS_KEY_EXCEPTION_WAKE_HOST_FAILED: Final = "wake_host_failed"
TRANS_KEY_EXCEPTION_DELETE_HOST_FAILED: Final = "delete_host_failed"
TRANS_KEY_EXCEPTION_DELETE_HOST_CONFIRM_REQUIRED: Final = "delete_host_confirm_required"
TRANS_KEY_EXCEPTION_DELETE_RULE_CONFIRM_REQUIRED: Final = "delete_rule_confirm_required"
TRANS_KEY_EXCEPTION_RULE_NOT_FOUND: Final = "rule_not_found"
TRANS_KEY_EXCEPTION_RULE_SCOPE_AMBIGUOUS: Final = "rule_scope_ambiguous"
TRANS_KEY_EXCEPTION_RULE_SCOPE_NOT_FOUND: Final = "rule_scope_not_found"
TRANS_KEY_EXCEPTION_ALARM_NOT_FOUND: Final = "alarm_not_found"
TRANS_KEY_EXCEPTION_ALARM_SCOPE_TARGET_REQUIRED: Final = "alarm_scope_target_required"
TRANS_KEY_EXCEPTION_ALARM_SELECTOR_REQUIRED: Final = "alarm_selector_required"
TRANS_KEY_EXCEPTION_ALARM_OPERATION_FAILED: Final = "alarm_operation_failed"
TRANS_KEY_EXCEPTION_ALARM_ARCHIVED_REQUIRES_REFRESH: Final = (
    "alarm_archived_requires_refresh"
)
TRANS_KEY_EXCEPTION_DELETE_ALARMS_CONFIRM_REQUIRED: Final = (
    "delete_alarms_confirm_required"
)
TRANS_KEY_EXCEPTION_DELETE_RULE_FAILED: Final = "delete_rule_failed"
TRANS_KEY_EXCEPTION_WAN_USAGE_FAILED: Final = "wan_usage_failed"
TRANS_KEY_EXCEPTION_WAN_USAGE_HISTORY_PERIOD_REQUIRED: Final = (
    "wan_usage_history_period_required"
)
TRANS_KEY_EXCEPTION_WAN_EVENTS_FAILED: Final = "wan_events_failed"
TRANS_KEY_EXCEPTION_WRONG_INTEGRATION_ENTRY: Final = "wrong_integration_entry"
TRANS_KEY_ENTITY_BINARY_SENSOR_SYSTEM_STATUS: Final = "system_status"
TRANS_KEY_ENTITY_BINARY_SENSOR_AP_STATUS: Final = "ap_status"
TRANS_KEY_ENTITY_BINARY_SENSOR_SWITCH_STATUS: Final = "switch_status"
TRANS_KEY_ENTITY_BINARY_SENSOR_SWITCH_HEALTH: Final = "switch_health"
TRANS_KEY_ENTITY_BINARY_SENSOR_AP_HEALTH: Final = "ap_health"
TRANS_KEY_ENTITY_BINARY_SENSOR_WATCHED_DEVICE: Final = "watched_device"
TRANS_KEY_ENTITY_BINARY_SENSOR_NETWORK: Final = "network"
TRANS_KEY_ENTITY_BINARY_SENSOR_SSID: Final = "ssid"
TRANS_KEY_ENTITY_BINARY_SENSOR_ALARM_ACTIVE: Final = "alarm_active"
TRANS_KEY_ENTITY_BINARY_SENSOR_WAN_FAILOVER: Final = "wan_failover"
TRANS_KEY_ENTITY_DEVICE_TRACKER_PRESENCE: Final = "presence"
TRANS_KEY_ENTITY_DEVICE_TRACKER_AUTO_PRESENCE: Final = "auto_presence"
TRANS_KEY_ENTITY_SENSOR_WAN_SPEED_TEST_DOWNLOAD: Final = "wan_speed_test_download"
TRANS_KEY_ENTITY_SENSOR_WAN_SPEED_TEST_LATENCY: Final = "wan_speed_test_latency"
TRANS_KEY_ENTITY_SENSOR_WAN_SPEED_TEST_UPLOAD: Final = "wan_speed_test_upload"
TRANS_KEY_ENTITY_SENSOR_WAN_INTERNET_QUALITY_LATENCY: Final = (
    "wan_internet_quality_latency"
)
TRANS_KEY_ENTITY_SENSOR_WAN_INTERNET_QUALITY_PACKET_LOSS: Final = (
    "wan_internet_quality_packet_loss"
)
TRANS_KEY_ENTITY_SENSOR_WATCHED_USER_TODAY_USAGE: Final = "watched_user_today_usage"
TRANS_KEY_ENTITY_SENSOR_ALARM_COUNT: Final = "alarm_count"
TRANS_KEY_ENTITY_SWITCH_ALLOW_RULE: Final = "allow_rule"
TRANS_KEY_ENTITY_SWITCH_BLOCK_RULE: Final = "block_rule"
TRANS_KEY_ENTITY_SWITCH_SSID: Final = "ssid"
TRANS_KEY_PURPOSE_DEVICE_TRACKER_PRESENCE: Final = "purpose_device_tracker_presence"
TRANS_KEY_PURPOSE_SYSTEM_BOOT_STATUS: Final = "purpose_system_boot_status"
TRANS_KEY_PURPOSE_AP_STATUS: Final = "purpose_ap_status"
TRANS_KEY_PURPOSE_SWITCH_STATUS: Final = "purpose_switch_status"
TRANS_KEY_PURPOSE_SWITCH_HEALTH: Final = "purpose_switch_health"
TRANS_KEY_PURPOSE_AP_HEALTH: Final = "purpose_ap_health"
TRANS_KEY_PURPOSE_WATCHED_DEVICE_CONNECTIVITY: Final = (
    "purpose_watched_device_connectivity"
)
TRANS_KEY_PURPOSE_WATCHED_USER_USAGE: Final = "purpose_watched_user_usage"
TRANS_KEY_PURPOSE_ALARM_ACTIVITY: Final = "purpose_alarm_activity"
TRANS_KEY_PURPOSE_WAN_FAILOVER: Final = "purpose_wan_failover"
TRANS_KEY_PURPOSE_SPEED_TEST: Final = "purpose_speed_test"
TRANS_KEY_PURPOSE_INTERNET_QUALITY: Final = "purpose_internet_quality"
TRANS_KEY_PURPOSE_RUNTIME_SYNC_BUTTON: Final = "purpose_runtime_sync_button"
TRANS_KEY_PURPOSE_RULE_SWITCH: Final = "purpose_rule_control"
TRANS_KEY_PURPOSE_NETWORK: Final = "purpose_network"
TRANS_KEY_PURPOSE_SSID: Final = "purpose_ssid"
TRANS_KEY_OPTION_LABEL_UNAVAILABLE_DEVICE: Final = "unavailable_device"
TRANS_KEY_OPTION_LABEL_UNAVAILABLE_DEVICE_TRACKER: Final = "unavailable_device_tracker"
TRANS_KEY_OPTION_LABEL_UNAVAILABLE_RULE: Final = "unavailable_rule"
TRANS_KEY_OPTION_LABEL_UNAVAILABLE_RULE_SUFFIX: Final = "unavailable_rule_suffix"
TRANS_KEY_OPTION_LABEL_UNAVAILABLE_USER: Final = "unavailable_user"
TRANS_PLACEHOLDER_DURATION: Final = "duration"
TRANS_PLACEHOLDER_HOST_MATCHES: Final = "host_matches"
TRANS_PLACEHOLDER_HOST_NAME: Final = "host_name"
TRANS_PLACEHOLDER_MEMBERSHIP_MATCHES: Final = "membership_matches"
TRANS_PLACEHOLDER_MEMBERSHIP_TARGET: Final = "membership_target"
TRANS_PLACEHOLDER_NETWORK_NAME: Final = "network_name"
TRANS_PLACEHOLDER_NETWORK_UUID: Final = "network_uuid"
TRANS_PLACEHOLDER_RESERVED_IPV4: Final = "reserved_ipv4"
TRANS_PLACEHOLDER_RULE_NAME: Final = "rule_name"
TRANS_PLACEHOLDER_RULE_ID: Final = "rule_id"
TRANS_PLACEHOLDER_SSID_PROFILE_ID: Final = "ssid_profile_id"
TRANS_PLACEHOLDER_SCOPE_KIND: Final = "scope_kind"
TRANS_PLACEHOLDER_SCOPE_TARGET: Final = "scope_target"
TRANS_PLACEHOLDER_SELECTOR_FIELDS: Final = "selector_fields"
TRANS_PLACEHOLDER_WAN_CHOICES: Final = "wan_choices"
TRANS_PLACEHOLDER_WAN_NAME: Final = "wan_name"
TRANS_PLACEHOLDER_WAN_SELECTOR: Final = "wan_selector"
TRANS_PLACEHOLDER_NETWORK_KIND: Final = "network_kind"
TRANS_PLACEHOLDER_SSID_KIND: Final = "ssid_kind"
TRANS_PLACEHOLDER_SSID_NAME: Final = "ssid_name"
