"""Home Assistant service handling for Firewalla Local."""

from __future__ import annotations

from collections.abc import Callable, Coroutine, Iterable, Mapping, Sequence
from datetime import UTC, datetime, tzinfo
from ipaddress import AddressValueError, IPv4Address, IPv4Network
from typing import Any, Final, cast

import voluptuous as vol
from homeassistant.core import (
    EntityServiceResponse,
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_admin_service
from homeassistant.util import dt as dt_util
from homeassistant.util.json import JsonObjectType, JsonValueType

from .api import FirewallaApiError
from .const import (
    ALARM_SERVICE_MAX_LIMIT,
    ALARM_SET_SELECTOR_FIELDS,
    ALARM_STATUS_ACTIVE,
    ALARM_STATUS_ARCHIVED,
    ALARM_TARGET_TYPES,
    DEFAULT_FLOW_REPORT_RECORD_COUNT,
    DEFAULT_FLOW_REPORT_WINDOW_HOURS,
    DEFAULT_INIT_TARGET,
    DEFAULT_NETWORK_USAGE_WINDOW,
    DEFAULT_WAN_EVENT_WINDOW_DAYS,
    DEFAULT_WAN_USAGE_CURRENT_PERIODS,
    DETAIL_FULL,
    DETAIL_LEVELS,
    DETAIL_SUMMARY,
    DOMAIN,
    FLOW_REPORT_INCLUDE_HOST_DETAIL,
    HIDDEN_RULE_PURPOSES,
    HOST_DEVICE_TYPE_OPTIONS,
    LIVE_SAMPLE_SECONDS_MAX,
    LIVE_SAMPLE_SECONDS_MIN,
    LLM_TOOL_MODE_OFF,
    LLM_TOOL_MODE_READ_AND_CONTROL,
    LLM_TOOL_MODE_READ_ONLY,
    LLM_TOOL_MODE_SUMMARY_ONLY,
    LOGGER,
    MAX_FLOW_LOG_PAGE_SIZE,
    MEMBERSHIP_KIND_GROUP,
    MEMBERSHIP_KIND_USER,
    MIN_FLOW_LOG_PAGE_SIZE,
    RULE_ACTION_BLOCK,
    RULE_PURPOSE_DAP,
    RULE_PURPOSE_FAMILY,
    RULE_TARGET_TYPE_DNS,
    RULE_TARGET_TYPE_IP,
    RULE_TARGET_TYPE_MAC,
    RULE_TARGET_TYPES,
    SERVICE_ARCHIVE_ALARMS,
    SERVICE_CREATE_RULE,
    SERVICE_DELETE_ALARMS,
    SERVICE_DELETE_HOST,
    SERVICE_DELETE_RULE,
    SERVICE_FIELD_ACTION,
    SERVICE_FIELD_ALARM_ID,
    SERVICE_FIELD_ALARM_STATUS,
    SERVICE_FIELD_ALARM_TARGET_TYPE,
    SERVICE_FIELD_ALARM_TARGET_VALUE,
    SERVICE_FIELD_ALARM_TYPE,
    SERVICE_FIELD_ALL_HOSTS,
    SERVICE_FIELD_APPLIES_TO,
    SERVICE_FIELD_CLEAR,
    SERVICE_FIELD_CONFIG_ENTRY_ID,
    SERVICE_FIELD_CONFIG_ENTRY_NAME,
    SERVICE_FIELD_CONFIRM,
    SERVICE_FIELD_CURRENT_PERIODS,
    SERVICE_FIELD_DETAIL,
    SERVICE_FIELD_DNS_HOSTNAME,
    SERVICE_FIELD_DURATION,
    SERVICE_FIELD_ENABLED,
    SERVICE_FIELD_EXCEPTION_ID,
    SERVICE_FIELD_FETCH_ALL_RECORDS,
    SERVICE_FIELD_GROUP_ID,
    SERVICE_FIELD_GROUP_NAME,
    SERVICE_FIELD_HISTORY_COUNT,
    SERVICE_FIELD_HISTORY_PERIOD,
    SERVICE_FIELD_HOST_DEVICE_TYPE,
    SERVICE_FIELD_HOST_ID,
    SERVICE_FIELD_HOST_MAC,
    SERVICE_FIELD_HOST_NAME,
    SERVICE_FIELD_INCLUDE,
    SERVICE_FIELD_INCLUDE_ARCHIVED,
    SERVICE_FIELD_INCLUDE_DNS,
    SERVICE_FIELD_INCLUDE_EXCEPTIONS,
    SERVICE_FIELD_INCLUDE_PURPOSE,
    SERVICE_FIELD_INCLUDE_SYSTEM_MANAGED,
    SERVICE_FIELD_KIND,
    SERVICE_FIELD_LIMIT,
    SERVICE_FIELD_MINUTES,
    SERVICE_FIELD_MODE,
    SERVICE_FIELD_NETWORK_NAME,
    SERVICE_FIELD_NETWORK_UUID,
    SERVICE_FIELD_NEW_NAME,
    SERVICE_FIELD_OFFSET,
    SERVICE_FIELD_ONLINE,
    SERVICE_FIELD_RECORD_COUNT,
    SERVICE_FIELD_REFRESH,
    SERVICE_FIELD_RESERVED_IPV4,
    SERVICE_FIELD_RULE_DURATION,
    SERVICE_FIELD_RULE_ID,
    SERVICE_FIELD_RULE_RESUME_AT,
    SERVICE_FIELD_SAMPLE_SECONDS,
    SERVICE_FIELD_SECTIONS,
    SERVICE_FIELD_SSID_PROFILE_ID,
    SERVICE_FIELD_TARGET_TYPE,
    SERVICE_FIELD_TARGET_VALUE,
    SERVICE_FIELD_TOP_N,
    SERVICE_FIELD_USAGE_HISTORY_APP_IDS,
    SERVICE_FIELD_USAGE_HISTORY_BEGIN,
    SERVICE_FIELD_USAGE_HISTORY_END,
    SERVICE_FIELD_USAGE_HISTORY_GRANULARITY,
    SERVICE_FIELD_USER,
    SERVICE_FIELD_USER_ID,
    SERVICE_FIELD_USER_NAME,
    SERVICE_FIELD_WAN_NAME,
    SERVICE_FIELD_WAN_UUID,
    SERVICE_FIELD_WINDOW,
    SERVICE_FIELD_WINDOW_DAYS,
    SERVICE_FIELD_WINDOW_HOURS,
    SERVICE_GET_ALARMS,
    SERVICE_GET_FLOW_REPORT,
    SERVICE_GET_HOSTS,
    SERVICE_GET_INTERNET_QUALITY,
    SERVICE_GET_LIVE_THROUGHPUT,
    SERVICE_GET_NETWORK_CONFIG,
    SERVICE_GET_NETWORK_USAGE,
    SERVICE_GET_RULES,
    SERVICE_GET_RUNTIME_INVENTORY,
    SERVICE_GET_SPEED_TESTS,
    SERVICE_GET_SYSTEM_OVERVIEW,
    SERVICE_GET_TIME_USAGE,
    SERVICE_GET_WAN_EVENTS,
    SERVICE_GET_WAN_USAGE,
    SERVICE_GET_WIRELESS_STATUS,
    SERVICE_MUTE_ALARM,
    SERVICE_PAUSE_RULE,
    SERVICE_RESUME_RULE,
    SERVICE_RUN_INTERNET_SPEED_TEST,
    SERVICE_SET_HOST_DEVICE_TYPE,
    SERVICE_SET_HOST_DHCP_RESERVATION,
    SERVICE_SET_HOST_DNS_HOSTNAME,
    SERVICE_SET_HOST_EMERGENCY_ACCESS,
    SERVICE_SET_HOST_MEMBERSHIP,
    SERVICE_SET_HOST_MONITORING,
    SERVICE_SET_HOST_NAME,
    SERVICE_SET_HOST_NOTIFY_WHEN_NEXT_OFFLINE,
    SERVICE_SET_HOST_NOTIFY_WHEN_NEXT_ONLINE,
    SERVICE_SET_SSID_PAUSED,
    SERVICE_SYNC_RUNTIME,
    SERVICE_UNMUTE_ALARM,
    SERVICE_WAKE_HOST,
    TAG_REF_PREFIX_GROUP,
    TAG_REF_PREFIX_NETWORK,
    TARGET_KIND_HOST,
    TARGET_KIND_NETWORK,
    TARGET_KIND_USER,
    TRANS_KEY_EXCEPTION_ALARM_ARCHIVED_REQUIRES_REFRESH,
    TRANS_KEY_EXCEPTION_ALARM_NOT_FOUND,
    TRANS_KEY_EXCEPTION_ALARM_OPERATION_FAILED,
    TRANS_KEY_EXCEPTION_ALARM_SELECTOR_REQUIRED,
    TRANS_KEY_EXCEPTION_CONFIG_ENTRY_NAME_AMBIGUOUS,
    TRANS_KEY_EXCEPTION_CONFIG_ENTRY_NAME_NOT_FOUND,
    TRANS_KEY_EXCEPTION_CONFIG_ENTRY_NOT_FOUND,
    TRANS_KEY_EXCEPTION_CONFIG_ENTRY_NOT_LOADED,
    TRANS_KEY_EXCEPTION_DELETE_ALARMS_CONFIRM_REQUIRED,
    TRANS_KEY_EXCEPTION_DELETE_HOST_CONFIRM_REQUIRED,
    TRANS_KEY_EXCEPTION_DELETE_HOST_FAILED,
    TRANS_KEY_EXCEPTION_DELETE_RULE_CONFIRM_REQUIRED,
    TRANS_KEY_EXCEPTION_DELETE_RULE_FAILED,
    TRANS_KEY_EXCEPTION_FLOW_REPORT_FAILED,
    TRANS_KEY_EXCEPTION_FLOW_REPORT_SCOPE_AMBIGUOUS,
    TRANS_KEY_EXCEPTION_FLOW_REPORT_SCOPE_NOT_FOUND,
    TRANS_KEY_EXCEPTION_HOST_NAME_AMBIGUOUS,
    TRANS_KEY_EXCEPTION_HOST_NOT_FOUND,
    TRANS_KEY_EXCEPTION_HOST_POLICY_NOT_SUPPORTED,
    TRANS_KEY_EXCEPTION_HOST_REQUIRED,
    TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_CONFLICT,
    TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_IN_USE,
    TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_INVALID,
    TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_NETWORK_AMBIGUOUS,
    TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_NETWORK_NOT_FOUND,
    TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_OUT_OF_RANGE,
    TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_REQUIRED,
    TRANS_KEY_EXCEPTION_HOST_SELECTOR_CONFLICT,
    TRANS_KEY_EXCEPTION_HOST_WAKE_NOT_SUPPORTED,
    TRANS_KEY_EXCEPTION_INVALID_DURATION,
    TRANS_KEY_EXCEPTION_MEMBERSHIP_GROUP_NAME_AMBIGUOUS,
    TRANS_KEY_EXCEPTION_MEMBERSHIP_GROUP_NOT_FOUND,
    TRANS_KEY_EXCEPTION_MEMBERSHIP_TARGET_CONFLICT,
    TRANS_KEY_EXCEPTION_MEMBERSHIP_TARGET_REQUIRED,
    TRANS_KEY_EXCEPTION_MEMBERSHIP_USER_NAME_AMBIGUOUS,
    TRANS_KEY_EXCEPTION_MEMBERSHIP_USER_NOT_FOUND,
    TRANS_KEY_EXCEPTION_MULTIPLE_ENTRIES_LOADED,
    TRANS_KEY_EXCEPTION_NETWORK_CONFIG_FAILED,
    TRANS_KEY_EXCEPTION_NETWORK_NAME_AMBIGUOUS,
    TRANS_KEY_EXCEPTION_NETWORK_NOT_FOUND,
    TRANS_KEY_EXCEPTION_NETWORK_REQUIRED,
    TRANS_KEY_EXCEPTION_NETWORK_SELECTOR_CONFLICT,
    TRANS_KEY_EXCEPTION_NETWORK_USAGE_FAILED,
    TRANS_KEY_EXCEPTION_PAUSE_RULE_TIMING_CONFLICT,
    TRANS_KEY_EXCEPTION_RESUME_AT_IN_PAST,
    TRANS_KEY_EXCEPTION_RULE_NOT_FOUND,
    TRANS_KEY_EXCEPTION_RULE_SCOPE_AMBIGUOUS,
    TRANS_KEY_EXCEPTION_RULE_SCOPE_NOT_FOUND,
    TRANS_KEY_EXCEPTION_RUN_INTERNET_SPEED_TEST_FAILED,
    TRANS_KEY_EXCEPTION_SELECTOR_CONFLICT,
    TRANS_KEY_EXCEPTION_SELECTOR_REQUIRED,
    TRANS_KEY_EXCEPTION_SET_HOST_DEVICE_TYPE_FAILED,
    TRANS_KEY_EXCEPTION_SET_HOST_DHCP_RESERVATION_FAILED,
    TRANS_KEY_EXCEPTION_SET_HOST_DNS_HOSTNAME_FAILED,
    TRANS_KEY_EXCEPTION_SET_HOST_EMERGENCY_ACCESS_FAILED,
    TRANS_KEY_EXCEPTION_SET_HOST_MEMBERSHIP_FAILED,
    TRANS_KEY_EXCEPTION_SET_HOST_MONITORING_FAILED,
    TRANS_KEY_EXCEPTION_SET_HOST_NAME_FAILED,
    TRANS_KEY_EXCEPTION_SET_HOST_NOTIFY_FAILED,
    TRANS_KEY_EXCEPTION_SPEED_TEST_WAN_NAME_AMBIGUOUS,
    TRANS_KEY_EXCEPTION_SPEED_TEST_WAN_NOT_FOUND,
    TRANS_KEY_EXCEPTION_SPEED_TEST_WAN_REQUIRED,
    TRANS_KEY_EXCEPTION_SPEED_TEST_WAN_SELECTOR_CONFLICT,
    TRANS_KEY_EXCEPTION_SSID_PROFILE_NOT_FOUND,
    TRANS_KEY_EXCEPTION_TIME_USAGE_END_BEFORE_BEGIN,
    TRANS_KEY_EXCEPTION_TIME_USAGE_FAILED,
    TRANS_KEY_EXCEPTION_TIME_USAGE_SCOPE_AMBIGUOUS,
    TRANS_KEY_EXCEPTION_TIME_USAGE_SCOPE_NOT_FOUND,
    TRANS_KEY_EXCEPTION_WAKE_HOST_FAILED,
    TRANS_KEY_EXCEPTION_WAN_EVENTS_FAILED,
    TRANS_KEY_EXCEPTION_WAN_USAGE_FAILED,
    TRANS_KEY_EXCEPTION_WAN_USAGE_HISTORY_PERIOD_REQUIRED,
    TRANS_KEY_EXCEPTION_WRONG_INTEGRATION_ENTRY,
    TRANS_PLACEHOLDER_DURATION,
    TRANS_PLACEHOLDER_HOST_MATCHES,
    TRANS_PLACEHOLDER_HOST_NAME,
    TRANS_PLACEHOLDER_MEMBERSHIP_MATCHES,
    TRANS_PLACEHOLDER_MEMBERSHIP_TARGET,
    TRANS_PLACEHOLDER_NETWORK_NAME,
    TRANS_PLACEHOLDER_NETWORK_UUID,
    TRANS_PLACEHOLDER_RESERVED_IPV4,
    TRANS_PLACEHOLDER_RULE_ID,
    TRANS_PLACEHOLDER_SCOPE_KIND,
    TRANS_PLACEHOLDER_SCOPE_TARGET,
    TRANS_PLACEHOLDER_SELECTOR_FIELDS,
    TRANS_PLACEHOLDER_SSID_PROFILE_ID,
    TRANS_PLACEHOLDER_WAN_CHOICES,
    TRANS_PLACEHOLDER_WAN_SELECTOR,
    build_tag_reference,
)
from .coordinator import FirewallaConfigEntry, get_llm_tool_mode
from .helpers.usage_report import serialize_usage_summary
from .helpers.wan_publish import serialize_wan_health, serialize_wan_routing

# Safe at module level: `llm_tools_common` is deliberately free of
# `homeassistant.helpers.llm` imports so it stays importable outside the version
# guard that gates the tool modules themselves.
from .llm_tools_common import SYSTEM_MODEL
from .managers.rule_manager import (
    build_switch_rule_evaluations_for_rules,
    is_system_managed_rule,
    is_user_visible_rule,
)
from .models import (
    FirewallaAlarm,
    FirewallaAlarmException,
    FirewallaBlockedDestination,
    FirewallaFlowDestination,
    FirewallaFlowMember,
    FirewallaFlowRecord,
    FirewallaFlowRecordView,
    FirewallaFlowReportTarget,
    FirewallaFlowReportView,
    FirewallaFlowTotals,
    FirewallaFlowWindow,
    FirewallaGroupRuntime,
    FirewallaHostRuntime,
    FirewallaInternetQualitySample,
    FirewallaLiveInterfaceThroughput,
    FirewallaLiveThroughput,
    FirewallaLocalPeer,
    FirewallaNetwork,
    FirewallaNetworkDhcpConfig,
    FirewallaNetworkHostActions,
    FirewallaNetworkHostDetail,
    FirewallaNetworkHostIpAssignment,
    FirewallaNetworkHostNotifications,
    FirewallaNetworkHostRanking,
    FirewallaNetworkHostTotals,
    FirewallaNetworkKind,
    FirewallaNetworkMetricSample,
    FirewallaNetworkMetricSeries,
    FirewallaNetworkSegment,
    FirewallaNetworkSegmentView,
    FirewallaNetworkUsageBucket,
    FirewallaPolicyRule,
    FirewallaReportProvenance,
    FirewallaReportTarget,
    FirewallaReportTimeBasis,
    FirewallaReportWarning,
    FirewallaRuleScope,
    FirewallaRuleTemplate,
    FirewallaScopeIdentity,
    FirewallaSpeedTestResult,
    FirewallaUsageHistoryDeviceUsage,
    FirewallaUsageHistoryEntry,
    FirewallaUsageHistoryInterval,
    FirewallaUsageHistoryMetric,
    FirewallaUsageHistorySlot,
    FirewallaUsageHistoryTarget,
    FirewallaUsageHistoryView,
    FirewallaWanDataUsage,
    FirewallaWanDataUsagePeriod,
    FirewallaWanDataUsageReport,
    FirewallaWanDataUsageRow,
    FirewallaWanEvent,
    FirewallaWanEventFailure,
    FirewallaWanEventStatus,
    FirewallaWanInterface,
    FirewallaWanRouting,
    build_rule_hit_attributes,
    format_policy_rule_name,
)
from .utils.duration import parse_duration_to_seconds
from .utils.host_activity import is_host_online, is_vpn_peer
from .utils.mac import normalize_mac_address
from .utils.network import wan_health_by_interface, wan_role
from .utils.selectors import (
    SelectorMatch,
    SelectorSelection,
    match_names,
    match_selector,
    select_exclusive,
    select_scope,
)
from .utils.values import (
    iso_instant,
    normalized_bool,
    normalized_int,
    normalized_string,
)

_TIME_USAGE_ALL_SECTIONS = (
    "internet",
    "app_totals",
    "apps",
    "categories",
)
_TIME_USAGE_SUMMARY_SECTIONS = (
    "internet",
    "app_totals",
)

GET_RUNTIME_INVENTORY_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

GET_RULES_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_ENABLED): cv.boolean,
        vol.Optional(SERVICE_FIELD_ACTION): vol.In(
            ("block", "allow", "qos", "disturb")
        ),
        vol.Optional(SERVICE_FIELD_TARGET_TYPE): vol.In(RULE_TARGET_TYPES),
        vol.Optional(SERVICE_FIELD_APPLIES_TO): cv.string,
        vol.Optional(SERVICE_FIELD_ALARM_ID): cv.string,
        vol.Optional(SERVICE_FIELD_INCLUDE_PURPOSE): vol.All(
            cv.ensure_list_csv,
            [vol.In(HIDDEN_RULE_PURPOSES)],
        ),
        vol.Optional(SERVICE_FIELD_INCLUDE_SYSTEM_MANAGED): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

SYNC_RUNTIME_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

GET_SYSTEM_OVERVIEW_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_INCLUDE): vol.All(
            cv.ensure_list_csv,
            [vol.In(("identifiers",))],
        ),
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

# The scope selector fields the report services accept. A report resolves a host by
# MAC or name and never by `host_id`, so it accepts exactly those; the group and user
# pairs are the same ones the other scope-taking services use. The free-text
# `scope_kind` + `scope_target` they used to take could not tell a group from a user
# that share a name, which is the defect the pairs remove.
REPORT_SCOPE_SELECTOR_FIELDS: Final = (
    SERVICE_FIELD_HOST_MAC,
    SERVICE_FIELD_HOST_NAME,
    SERVICE_FIELD_GROUP_ID,
    SERVICE_FIELD_GROUP_NAME,
    SERVICE_FIELD_USER_ID,
    SERVICE_FIELD_USER_NAME,
)

# What a rule can apply to. Wider than a report's scope: a rule can also target a
# whole network, and can be applied to every host.
RULE_SCOPE_SELECTOR_FIELDS: Final = (
    *REPORT_SCOPE_SELECTOR_FIELDS,
    SERVICE_FIELD_NETWORK_UUID,
    SERVICE_FIELD_NETWORK_NAME,
)

GET_FLOW_REPORT_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_HOST_MAC): cv.string,
        vol.Optional(SERVICE_FIELD_HOST_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_GROUP_ID): cv.string,
        vol.Optional(SERVICE_FIELD_GROUP_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_USER_ID): cv.string,
        vol.Optional(SERVICE_FIELD_USER_NAME): cv.string,
        vol.Optional(
            SERVICE_FIELD_WINDOW_HOURS, default=DEFAULT_FLOW_REPORT_WINDOW_HOURS
        ): vol.All(vol.Coerce(int), vol.Range(min=1)),
        vol.Optional(SERVICE_FIELD_DETAIL, default=DETAIL_SUMMARY): vol.In(
            DETAIL_LEVELS
        ),
        vol.Optional(
            SERVICE_FIELD_RECORD_COUNT, default=DEFAULT_FLOW_REPORT_RECORD_COUNT
        ): vol.All(
            vol.Coerce(int),
            vol.Range(min=MIN_FLOW_LOG_PAGE_SIZE, max=MAX_FLOW_LOG_PAGE_SIZE),
        ),
        vol.Optional(SERVICE_FIELD_FETCH_ALL_RECORDS, default=False): cv.boolean,
        vol.Optional(SERVICE_FIELD_INCLUDE): vol.All(
            cv.ensure_list_csv,
            [vol.In((FLOW_REPORT_INCLUDE_HOST_DETAIL,))],
        ),
        vol.Optional(SERVICE_FIELD_REFRESH, default=False): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

CREATE_RULE_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_ALARM_ID): cv.string,
        vol.Optional(SERVICE_FIELD_TARGET_TYPE): vol.In(
            (
                RULE_TARGET_TYPE_DNS,
                RULE_TARGET_TYPE_IP,
                RULE_TARGET_TYPE_MAC,
            )
        ),
        vol.Optional(SERVICE_FIELD_TARGET_VALUE): cv.string,
        # What the rule applies to: one host, one group, one user, one network, or
        # every host. The pairs are typed so a name cannot be passed where the wire
        # expects an identifier, and `all_hosts` makes the wide case explicit -- on the
        # wire an empty scope *is* the wide case, so a scope that got dropped would
        # silently widen the rule. The handler enforces "exactly one" because
        # voluptuous cannot express it.
        vol.Optional(SERVICE_FIELD_HOST_MAC): cv.string,
        vol.Optional(SERVICE_FIELD_HOST_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_GROUP_ID): cv.string,
        vol.Optional(SERVICE_FIELD_GROUP_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_USER_ID): cv.string,
        vol.Optional(SERVICE_FIELD_USER_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_NETWORK_UUID): cv.string,
        vol.Optional(SERVICE_FIELD_NETWORK_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_ALL_HOSTS, default=False): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

GET_ALARMS_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_LIMIT, default=10): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=ALARM_SERVICE_MAX_LIMIT)
        ),
        vol.Optional(SERVICE_FIELD_INCLUDE_ARCHIVED, default=False): cv.boolean,
        vol.Optional(SERVICE_FIELD_ALARM_TYPE): cv.string,
        vol.Optional(SERVICE_FIELD_DETAIL, default=DETAIL_SUMMARY): vol.In(
            DETAIL_LEVELS
        ),
        vol.Optional(SERVICE_FIELD_INCLUDE_EXCEPTIONS, default=False): cv.boolean,
        vol.Optional(SERVICE_FIELD_REFRESH, default=False): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

ARCHIVE_ALARMS_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_ALARM_ID): cv.string,
        # Only the active set: an alarm that is already archived has nothing left
        # to archive, so offering `archived` here would advertise a no-op.
        vol.Optional(SERVICE_FIELD_ALARM_STATUS): vol.In((ALARM_STATUS_ACTIVE,)),
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

DELETE_ALARMS_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_ALARM_ID): cv.string,
        vol.Optional(SERVICE_FIELD_ALARM_STATUS): vol.In(
            (ALARM_STATUS_ACTIVE, ALARM_STATUS_ARCHIVED)
        ),
        vol.Required(SERVICE_FIELD_CONFIRM): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

_ALARM_SCOPE_SCHEMA_FIELDS: dict[object, object] = {
    vol.Optional(SERVICE_FIELD_HOST_MAC): cv.string,
    vol.Optional(SERVICE_FIELD_HOST_NAME): cv.string,
    vol.Optional(SERVICE_FIELD_GROUP_ID): cv.string,
    vol.Optional(SERVICE_FIELD_GROUP_NAME): cv.string,
    vol.Optional(SERVICE_FIELD_USER_ID): cv.string,
    vol.Optional(SERVICE_FIELD_USER_NAME): cv.string,
    vol.Optional(SERVICE_FIELD_NETWORK_UUID): cv.string,
    vol.Optional(SERVICE_FIELD_NETWORK_NAME): cv.string,
    vol.Optional(SERVICE_FIELD_ALL_HOSTS, default=False): cv.boolean,
}

MUTE_ALARM_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_ALARM_ID): cv.string,
        vol.Required(SERVICE_FIELD_ALARM_TARGET_TYPE): vol.In(ALARM_TARGET_TYPES),
        vol.Optional(SERVICE_FIELD_ALARM_TARGET_VALUE): cv.string,
        **_ALARM_SCOPE_SCHEMA_FIELDS,
        vol.Required(SERVICE_FIELD_DURATION): vol.In(("1h", "today", "always")),
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

UNMUTE_ALARM_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_ALARM_ID): cv.string,
        vol.Optional(SERVICE_FIELD_EXCEPTION_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

DELETE_RULE_SCHEMA = vol.Schema(
    {
        vol.Required(SERVICE_FIELD_RULE_ID): cv.string,
        vol.Required(SERVICE_FIELD_CONFIRM): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

GET_HOSTS_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_DETAIL, default=DETAIL_SUMMARY): vol.In(
            DETAIL_LEVELS
        ),
        vol.Optional(SERVICE_FIELD_HOST_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_HOST_MAC): cv.string,
        vol.Optional(SERVICE_FIELD_GROUP_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_KIND): vol.In(("mac_host", "pseudo_host")),
        vol.Optional(SERVICE_FIELD_NETWORK_UUID): cv.string,
        vol.Optional(SERVICE_FIELD_ONLINE): cv.boolean,
        vol.Optional(SERVICE_FIELD_USER): cv.string,
        vol.Optional(SERVICE_FIELD_REFRESH, default=False): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

GET_NETWORK_CONFIG_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_NETWORK_UUID): cv.string,
        vol.Optional(SERVICE_FIELD_NETWORK_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_INCLUDE): vol.All(
            cv.ensure_list_csv,
            [vol.In(("hosts",))],
        ),
        vol.Optional(SERVICE_FIELD_REFRESH, default=False): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

GET_NETWORK_USAGE_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_NETWORK_UUID): cv.string,
        vol.Optional(SERVICE_FIELD_NETWORK_NAME): cv.string,
        vol.Optional(
            SERVICE_FIELD_WINDOW, default=DEFAULT_NETWORK_USAGE_WINDOW
        ): vol.In(
            (
                "last_60_minutes",
                "last_24_hours",
                "last_30_days",
                "last_12_months",
            )
        ),
        vol.Optional(SERVICE_FIELD_TOP_N, default=5): cv.positive_int,
        vol.Optional(SERVICE_FIELD_INCLUDE): vol.All(
            cv.ensure_list_csv,
            [vol.In(("series",))],
        ),
        vol.Optional(SERVICE_FIELD_REFRESH, default=False): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

PAUSE_RULE_SCHEMA = vol.Schema(
    {
        vol.Required(SERVICE_FIELD_RULE_ID): cv.string,
        vol.Optional(SERVICE_FIELD_RULE_DURATION): cv.string,
        vol.Optional(SERVICE_FIELD_RULE_RESUME_AT): cv.datetime,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

RESUME_RULE_SCHEMA = vol.Schema(
    {
        vol.Required(SERVICE_FIELD_RULE_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

RUN_INTERNET_SPEED_TEST_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_WAN_UUID): cv.string,
        vol.Optional(SERVICE_FIELD_WAN_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

_HOST_TARGET_SCHEMA_FIELDS: dict[object, object] = {
    vol.Optional(SERVICE_FIELD_HOST_ID): cv.string,
    vol.Optional(SERVICE_FIELD_HOST_MAC): cv.string,
    vol.Optional(SERVICE_FIELD_HOST_NAME): cv.string,
    vol.Optional(SERVICE_FIELD_REFRESH, default=False): cv.boolean,
    vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
    vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
}

WAKE_HOST_SCHEMA = vol.Schema(_HOST_TARGET_SCHEMA_FIELDS)

DELETE_HOST_SCHEMA = vol.Schema(
    {
        vol.Required(SERVICE_FIELD_HOST_MAC): vol.All(
            cv.ensure_list_csv,
            [cv.string],
        ),
        vol.Required(SERVICE_FIELD_CONFIRM): cv.boolean,
        vol.Optional(SERVICE_FIELD_REFRESH, default=False): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

SET_HOST_NOTIFY_WHEN_NEXT_ONLINE_SCHEMA = vol.Schema(
    {
        **_HOST_TARGET_SCHEMA_FIELDS,
        vol.Required(SERVICE_FIELD_ENABLED): cv.boolean,
    }
)

SET_HOST_NOTIFY_WHEN_NEXT_OFFLINE_SCHEMA = vol.Schema(
    {
        **_HOST_TARGET_SCHEMA_FIELDS,
        vol.Required(SERVICE_FIELD_ENABLED): cv.boolean,
    }
)

SET_HOST_MONITORING_SCHEMA = vol.Schema(
    {
        **_HOST_TARGET_SCHEMA_FIELDS,
        vol.Required(SERVICE_FIELD_ENABLED): cv.boolean,
    }
)

SET_HOST_EMERGENCY_ACCESS_SCHEMA = vol.Schema(
    {
        **_HOST_TARGET_SCHEMA_FIELDS,
        vol.Required(SERVICE_FIELD_ENABLED): cv.boolean,
        vol.Optional(SERVICE_FIELD_MINUTES): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=1440)
        ),
    }
)

SET_SSID_PAUSED_SCHEMA = vol.Schema(
    {
        vol.Required(SERVICE_FIELD_SSID_PROFILE_ID): cv.string,
        vol.Required(SERVICE_FIELD_ENABLED): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

GET_WIRELESS_STATUS_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_REFRESH, default=False): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

SET_HOST_NAME_SCHEMA = vol.Schema(
    {
        **_HOST_TARGET_SCHEMA_FIELDS,
        vol.Required(SERVICE_FIELD_NEW_NAME): cv.string,
    }
)

SET_HOST_DNS_HOSTNAME_SCHEMA = vol.Schema(
    {
        **_HOST_TARGET_SCHEMA_FIELDS,
        vol.Required(SERVICE_FIELD_DNS_HOSTNAME): cv.string,
    }
)

SET_HOST_DEVICE_TYPE_SCHEMA = vol.Schema(
    {
        **_HOST_TARGET_SCHEMA_FIELDS,
        vol.Required(SERVICE_FIELD_HOST_DEVICE_TYPE): vol.In(HOST_DEVICE_TYPE_OPTIONS),
    }
)

SET_HOST_DHCP_RESERVATION_SCHEMA = vol.Schema(
    {
        vol.Required(SERVICE_FIELD_MODE): vol.In(("dynamic", "static")),
        vol.Optional(SERVICE_FIELD_RESERVED_IPV4): cv.string,
        **_HOST_TARGET_SCHEMA_FIELDS,
        vol.Optional(SERVICE_FIELD_NETWORK_UUID): cv.string,
        vol.Optional(SERVICE_FIELD_NETWORK_NAME): cv.string,
    }
)

# A host holds exactly one membership, so a call either sets that one slot to a
# group or a user, or clears it. The four target fields are mutually exclusive and
# one of them (or ``clear``) is required; the handler enforces that because
# voluptuous cannot express "exactly one of".
SET_HOST_MEMBERSHIP_SCHEMA = vol.Schema(
    {
        **_HOST_TARGET_SCHEMA_FIELDS,
        vol.Optional(SERVICE_FIELD_GROUP_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_GROUP_ID): cv.string,
        vol.Optional(SERVICE_FIELD_USER_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_USER_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CLEAR, default=False): cv.boolean,
    }
)

GET_SPEED_TESTS_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_WAN_UUID): cv.string,
        vol.Optional(SERVICE_FIELD_WAN_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_LIMIT, default=1): cv.positive_int,
        vol.Optional(SERVICE_FIELD_REFRESH, default=False): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

GET_INTERNET_QUALITY_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_WAN_UUID): cv.string,
        vol.Optional(SERVICE_FIELD_WAN_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_LIMIT, default=1): cv.positive_int,
        vol.Optional(SERVICE_FIELD_REFRESH, default=False): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

GET_LIVE_THROUGHPUT_SCHEMA = vol.Schema(
    {
        # MAC and name only: a read needs no host id, and for a MAC-backed host the
        # id *is* the MAC, so accepting all three would add a redundant selector.
        vol.Optional(SERVICE_FIELD_HOST_MAC): cv.string,
        vol.Optional(SERVICE_FIELD_HOST_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_NETWORK_UUID): cv.string,
        vol.Optional(SERVICE_FIELD_NETWORK_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_TOP_N, default=10): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=500)
        ),
        vol.Optional(SERVICE_FIELD_SAMPLE_SECONDS, default=10): vol.All(
            vol.Coerce(int),
            vol.Range(min=LIVE_SAMPLE_SECONDS_MIN, max=LIVE_SAMPLE_SECONDS_MAX),
        ),
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

# Kinds whose interface counters face the hosts rather than the internet, so
# `tx` is the download. A WAN is the other way round; see
# `_live_interface_directions`.
_LIVE_HOST_FACING_NETWORK_KINDS: Final = frozenset(
    {
        FirewallaNetworkKind.LAN,
        FirewallaNetworkKind.VLAN,
        FirewallaNetworkKind.VPN,
    }
)

# Placeholder text for a failed WAN selector when the box reported no WAN at all.
_NO_WAN_CHOICES: Final = "none reported by the box"

GET_TIME_USAGE_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_HOST_MAC): cv.string,
        vol.Optional(SERVICE_FIELD_HOST_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_GROUP_ID): cv.string,
        vol.Optional(SERVICE_FIELD_GROUP_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_USER_ID): cv.string,
        vol.Optional(SERVICE_FIELD_USER_NAME): cv.string,
        vol.Required(SERVICE_FIELD_USAGE_HISTORY_BEGIN): cv.datetime,
        vol.Required(SERVICE_FIELD_USAGE_HISTORY_END): cv.datetime,
        vol.Required(SERVICE_FIELD_USAGE_HISTORY_GRANULARITY): vol.In(("day", "hour")),
        vol.Optional(SERVICE_FIELD_SECTIONS): vol.All(
            cv.ensure_list_csv,
            [vol.In(_TIME_USAGE_ALL_SECTIONS)],
        ),
        vol.Optional(SERVICE_FIELD_INCLUDE): vol.All(
            cv.ensure_list_csv,
            [vol.In(("intervals",))],
        ),
        vol.Optional(SERVICE_FIELD_DETAIL, default=DETAIL_FULL): vol.In(DETAIL_LEVELS),
        vol.Optional(SERVICE_FIELD_USAGE_HISTORY_APP_IDS): vol.All(
            cv.ensure_list_csv,
            [cv.string],
        ),
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

GET_WAN_USAGE_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_WAN_UUID): cv.string,
        vol.Optional(SERVICE_FIELD_WAN_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_INCLUDE): vol.All(
            cv.ensure_list_csv,
            [vol.In(("history", "subperiods"))],
        ),
        vol.Optional(SERVICE_FIELD_CURRENT_PERIODS): vol.All(
            cv.ensure_list_csv,
            [vol.In(("month", "week", "day"))],
        ),
        vol.Optional(SERVICE_FIELD_HISTORY_PERIOD): vol.In(("month", "week", "day")),
        vol.Optional(
            SERVICE_FIELD_HISTORY_COUNT,
            default=0,
        ): vol.All(vol.Coerce(int), vol.Range(min=0, max=366)),
        vol.Optional(SERVICE_FIELD_DETAIL, default=DETAIL_SUMMARY): vol.In(
            DETAIL_LEVELS
        ),
        vol.Optional(SERVICE_FIELD_REFRESH, default=False): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)

GET_WAN_EVENTS_SCHEMA = vol.Schema(
    {
        vol.Optional(SERVICE_FIELD_WAN_UUID): cv.string,
        vol.Optional(SERVICE_FIELD_WAN_NAME): cv.string,
        vol.Optional(SERVICE_FIELD_LIMIT, default=100): cv.positive_int,
        vol.Optional(SERVICE_FIELD_OFFSET, default=0): cv.positive_int,
        vol.Optional(
            SERVICE_FIELD_WINDOW_DAYS,
            default=DEFAULT_WAN_EVENT_WINDOW_DAYS,
        ): vol.All(
            vol.Coerce(int),
            vol.Range(min=0, max=366),
        ),
        vol.Optional(SERVICE_FIELD_INCLUDE_DNS, default=False): cv.boolean,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_ID): cv.string,
        vol.Optional(SERVICE_FIELD_CONFIG_ENTRY_NAME): cv.string,
    }
)


def _raise_runtime_service_error(
    err: FirewallaApiError,
    *,
    log_message: str,
    translation_key: str,
) -> None:
    """Raise one translation-backed runtime service error."""
    LOGGER.debug("%s: %s", log_message, err)
    raise HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key=translation_key,
    ) from err


def _service_validation_error(
    *,
    translation_key: str,
    translation_placeholders: dict[str, str] | None = None,
) -> ServiceValidationError:
    """Return one translation-backed service validation error."""
    return ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key=translation_key,
        translation_placeholders=translation_placeholders,
    )


_USAGE_HISTORY_REQUEST_SCOPE_HOST = "host"
_USAGE_HISTORY_REQUEST_SCOPE_TAG = "tag"

# The classified host-tag collection holds plain groups and user affiliations
# together; a membership selector is scoped by this discriminator.


def _get_loaded_entry(
    hass: HomeAssistant,
    *,
    entry_id: str | None,
    entry_name: str | None,
) -> FirewallaConfigEntry:
    """Return a loaded Firewalla config entry or raise a validation error."""
    loaded_entries = [
        entry
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.runtime_data is not None
    ]

    if entry_id:
        if not (entry := hass.config_entries.async_get_entry(entry_id)):
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_CONFIG_ENTRY_NOT_FOUND,
            )
        if entry.domain != DOMAIN:
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_WRONG_INTEGRATION_ENTRY,
            )
        if entry.runtime_data is None:
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_CONFIG_ENTRY_NOT_LOADED,
            )
        return cast(FirewallaConfigEntry, entry)

    if entry_name:
        matching_entries = [
            entry for entry in loaded_entries if entry.title == entry_name
        ]
        if not matching_entries:
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_CONFIG_ENTRY_NAME_NOT_FOUND,
            )
        if len(matching_entries) > 1:
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_CONFIG_ENTRY_NAME_AMBIGUOUS,
            )
        return cast(FirewallaConfigEntry, matching_entries[0])

    if len(loaded_entries) == 1:
        return cast(FirewallaConfigEntry, loaded_entries[0])

    raise _service_validation_error(
        translation_key=TRANS_KEY_EXCEPTION_MULTIPLE_ENTRIES_LOADED,
    )


async def _async_refresh_runtime_state(entry: FirewallaConfigEntry) -> None:
    """Force a fresh runtime refresh before mutating rules."""
    await entry.runtime_data.coordinator.async_request_refresh()


def _serialize_rule_summary(rule: FirewallaPolicyRule) -> JsonObjectType:
    """Serialize one live policy rule into the flat, agent-facing shape.

    `applies_to` and `tag_refs` carry a rule's group/user and network
    attachments, which are otherwise invisible: the scope-based `scope` field
    only covers host-scoped rules, so without these an agent cannot tell that
    a rule governs a group or a whole network.

    `hit_count` and `last_hit` report whether a rule ever fires and what it last
    matched. `hit_count` is always a number: a rule the box reports no count for
    is 0, which for the visible rule set means no recorded matches. `last_hit`
    stays null when there is no match to describe, since it is a point-in-time
    record rather than a tally.
    """
    return {
        "rule_id": rule.rule_id,
        "name": format_policy_rule_name(rule),
        "action": rule.action,
        "enabled": rule.enabled,
        "is_paused": rule.is_paused,
        # `is_paused` says a rule is not running, but not whether it will come back
        # on its own. These two say that: a rule paused for a set time carries a
        # boundary, and one paused indefinitely does not -- which is the same
        # state a rule switched off in the app has, since the box keeps only
        # enabled/disabled and puts the resume boundary in `idleTs`. Without them
        # a caller cannot tell a self-resuming pause from one that needs
        # `resume_rule`, so `is_paused` alone is not actionable.
        "pause_until": iso_instant(rule.pause_until),
        "pause_until_timestamp": rule.pause_until,
        "pause_remaining_seconds": rule.pause_remaining_seconds,
        # The box signals a group/user/host-scoped rule with the literal `TAG` in
        # `target`, which is its own word and must not be published as if it were
        # a target -- a caller cannot tell a sentinel from a host or label named
        # `TAG`. A tag-scoped rule's scope is described by `applies_to` /
        # `applies_to_kind` / `tag_refs`; a host-scoped Internet Block carries
        # the host MACs in `scope` and names the host in `target_name`. Either
        # way `target` is absent rather than sentinel-bearing.
        "target": None if rule.is_tag_scoped else rule.target,
        "target_name": rule.target_name,
        "target_type": rule.target_type,
        "scope": list(rule.scope),
        "applies_to": list(rule.applies_to),
        "applies_to_kind": list(rule.applies_to_kind),
        "tag_refs": list(rule.tag_refs),
        "purpose": rule.purpose,
        "alarm_id": rule.alarm_id,
        "hit_count": rule.hit_count,
        "last_hit": (
            cast(JsonObjectType, build_rule_hit_attributes(rule.last_hit))
            if rule.last_hit is not None
            else None
        ),
    }


def _serialize_speed_test_result(
    speed_test_result: FirewallaSpeedTestResult,
) -> JsonObjectType:
    """Serialize one shaped speed-test result for service responses."""
    return {
        "tested_at": datetime.fromtimestamp(
            speed_test_result.tested_at_timestamp,
            UTC,
        ).isoformat(),
        "tested_at_timestamp": speed_test_result.tested_at_timestamp,
        "download_mbps": speed_test_result.download_mbps,
        "upload_mbps": speed_test_result.upload_mbps,
        "latency_ms": speed_test_result.latency_ms,
        "jitter_ms": speed_test_result.jitter_ms,
        "packet_loss_percent": speed_test_result.packet_loss_percent,
        "download_megabytes": speed_test_result.download_megabytes,
        "upload_megabytes": speed_test_result.upload_megabytes,
        "isp": speed_test_result.isp,
        "public_ip": speed_test_result.public_ip,
        "server_country": speed_test_result.server_country,
        "server_host": speed_test_result.server_host,
        "server_id": speed_test_result.server_id,
        "server_location": speed_test_result.server_location,
        "server_sponsor": speed_test_result.server_sponsor,
        "manual": speed_test_result.manual,
        "success": speed_test_result.success,
        "vendor": speed_test_result.vendor,
        "wan_uuid": speed_test_result.wan_uuid,
        "wan_name": speed_test_result.wan_name,
    }


def _serialize_internet_quality_sample(
    sample: FirewallaInternetQualitySample,
) -> JsonObjectType:
    """Serialize one shaped internet-quality sample for service responses."""
    return {
        "sampled_at": iso_instant(sample.timestamp),
        "sampled_at_timestamp": sample.timestamp,
        "ping_target": sample.target,
        "ping_latency_ms": sample.ping_latency_ms,
        "ping_latency_max_ms": sample.ping_latency_max_ms,
        "ping_latency_median_ms": sample.ping_latency_median_ms,
        "ping_latency_min_ms": sample.ping_latency_min_ms,
        "ping_packet_loss_percent": sample.ping_packet_loss_percent,
        "wan_uuid": sample.wan_uuid,
        "wan_name": sample.wan_name,
    }


def _serialize_wan_interface(wan: FirewallaWanInterface) -> JsonObjectType:
    """Serialize one WAN interface for service responses."""
    return {"uuid": wan.uuid, "name": wan.name}


def _serialize_network_segment(network: FirewallaNetworkSegment) -> JsonObjectType:
    """Serialize one network-segment selector for service responses."""
    return {"uuid": network.uuid, "name": network.name}


def _serialize_local_timestamp(
    timestamp: int | None,
    *,
    time_zone: tzinfo,
) -> str | None:
    """Serialize one optional Unix timestamp to local ISO format."""
    if timestamp is None:
        return None
    return datetime.fromtimestamp(timestamp, UTC).astimezone(time_zone).isoformat()


def _serialize_usage_history_interval(
    interval: FirewallaUsageHistoryInterval,
    *,
    time_zone: tzinfo,
) -> JsonObjectType:
    """Serialize one usage-history interval for service responses."""
    return {
        "time_period": {
            "kind": "interval",
            "start_timestamp": interval.begin_timestamp,
            "start": _serialize_local_timestamp(
                interval.begin_timestamp,
                time_zone=time_zone,
            ),
            "end_timestamp": interval.end_timestamp,
            "end": _serialize_local_timestamp(
                interval.end_timestamp,
                time_zone=time_zone,
            ),
        },
        "duration_seconds": interval.duration_seconds,
        "duration_minutes": interval.duration_minutes,
    }


def _serialize_usage_history_summary(
    *,
    total_minutes: int | None,
    unique_minutes: int | None,
) -> JsonObjectType:
    """Serialize one usage summary section."""
    return {
        "total_minutes": total_minutes,
        "unique_minutes": unique_minutes,
    }


def _serialize_usage_history_device_usage(
    device_usage: FirewallaUsageHistoryDeviceUsage,
    *,
    time_zone: tzinfo,
    include_intervals: bool,
) -> JsonObjectType:
    """Serialize one host-level usage-history breakdown."""
    payload: JsonObjectType = {
        "host_id": device_usage.device_id,
        "host_name": device_usage.device_name,
        "summary": _serialize_usage_history_summary(
            total_minutes=device_usage.total_minutes,
            unique_minutes=device_usage.unique_minutes,
        ),
    }
    if include_intervals and device_usage.intervals:
        payload["intervals"] = [
            _serialize_usage_history_interval(interval, time_zone=time_zone)
            for interval in device_usage.intervals
        ]
    return payload


def _build_time_usage_period_label(
    begin_timestamp: int,
    *,
    granularity: str,
    time_zone: tzinfo,
) -> str:
    """Return a concise local label for one usage-report period."""
    local_begin = datetime.fromtimestamp(begin_timestamp, UTC).astimezone(time_zone)
    if granularity == "day":
        return local_begin.strftime("%Y-%m-%d")
    return local_begin.strftime("%Y-%m-%d %H:00")


def _serialize_usage_history_period(
    slot: FirewallaUsageHistorySlot,
    *,
    query_begin_timestamp: int,
    query_end_timestamp: int,
    granularity: str,
    time_zone: tzinfo,
) -> JsonObjectType:
    """Serialize one primary report period derived from a Firewalla slot."""
    slot_begin_timestamp = slot.timestamp
    slot_end_timestamp = slot.timestamp + (86_400 if granularity == "day" else 3_600)
    begin_timestamp = max(query_begin_timestamp, slot_begin_timestamp)
    end_timestamp = min(query_end_timestamp, slot_end_timestamp)
    return {
        "time_period": {
            "kind": granularity,
            "label": _build_time_usage_period_label(
                slot_begin_timestamp,
                granularity=granularity,
                time_zone=time_zone,
            ),
            "start_timestamp": begin_timestamp,
            "start": _serialize_local_timestamp(
                begin_timestamp,
                time_zone=time_zone,
            ),
            "end_timestamp": end_timestamp,
            "end": _serialize_local_timestamp(
                end_timestamp,
                time_zone=time_zone,
            ),
            "is_partial": (
                begin_timestamp != slot_begin_timestamp
                or end_timestamp != slot_end_timestamp
            ),
            "boundary_source": (
                "query_window"
                if begin_timestamp != slot_begin_timestamp
                or end_timestamp != slot_end_timestamp
                else "firewalla_slot"
            ),
        },
        "usage": _serialize_usage_history_summary(
            total_minutes=slot.total_minutes,
            unique_minutes=slot.unique_minutes,
        ),
    }


def _serialize_usage_history_metric(
    metric: FirewallaUsageHistoryMetric | None,
    *,
    query_begin_timestamp: int,
    query_end_timestamp: int,
    granularity: str,
    time_zone: tzinfo,
    include_intervals: bool,
) -> JsonObjectType | None:
    """Serialize one usage-history metric section."""
    if metric is None:
        return None

    payload: JsonObjectType = {
        "category": metric.category,
        "summary": _serialize_usage_history_summary(
            total_minutes=metric.total_minutes,
            unique_minutes=metric.unique_minutes,
        ),
        "periods": [
            _serialize_usage_history_period(
                slot,
                query_begin_timestamp=query_begin_timestamp,
                query_end_timestamp=query_end_timestamp,
                granularity=granularity,
                time_zone=time_zone,
            )
            for slot in metric.slots
        ],
        "hosts": [
            _serialize_usage_history_device_usage(
                device,
                time_zone=time_zone,
                include_intervals=include_intervals,
            )
            for device in metric.devices
        ],
    }
    if not payload["hosts"]:
        payload.pop("hosts")
    return payload


def _serialize_usage_history_entry(
    entry: FirewallaUsageHistoryEntry,
    *,
    query_begin_timestamp: int,
    query_end_timestamp: int,
    granularity: str,
    time_zone: tzinfo,
    include_intervals: bool,
) -> JsonObjectType:
    """Serialize one named usage-history entry."""
    return {
        "key": entry.key,
        **cast(
            JsonObjectType,
            _serialize_usage_history_metric(
                entry.metric,
                query_begin_timestamp=query_begin_timestamp,
                query_end_timestamp=query_end_timestamp,
                granularity=granularity,
                time_zone=time_zone,
                include_intervals=include_intervals,
            ),
        ),
    }


def _serialize_usage_history_target(
    target: FirewallaUsageHistoryTarget,
) -> JsonObjectType:
    """Serialize resolved usage-history target metadata."""
    return {
        "kind": target.kind,
        "resolved_field": target.selector_field,
        "target_id": target.target_id,
        "target_name": target.target_name,
        "request_scope_type": target.request_scope_type,
    }


def _serialize_report_target(target: FirewallaReportTarget) -> JsonObjectType:
    """Serialize one shared report target object."""
    return {
        "kind": target.kind,
        "id": target.id,
        "name": target.name,
        "network_kind": target.network_kind,
    }


def _serialize_report_time_basis(
    time_basis: FirewallaReportTimeBasis,
    *,
    time_zone: tzinfo | None = None,
) -> JsonObjectType:
    """Serialize one shared report time-basis object."""
    payload: JsonObjectType = {
        "kind": time_basis.kind,
        "label": time_basis.label,
        "begin_timestamp": time_basis.begin_timestamp,
        "end_timestamp": time_basis.end_timestamp,
        "anchor_timestamp": time_basis.anchor_timestamp,
        "is_partial": time_basis.is_partial,
        "boundary_source": time_basis.boundary_source,
        "time_zone": time_basis.time_zone,
    }
    if time_zone is not None:
        # Window positions, so the readable form is the bare boundary name and the
        # epoch form takes `_timestamp` -- the same family as `time_period`'s
        # `start` + `start_timestamp`, rather than the `_at` family used for a point
        # where something happened. Only the `_iso` suffix goes; it was the one part
        # of this shape outside the closed suffix set.
        #
        # These are local time, unlike most instants here, because a report window is
        # defined in the appliance's zone. The offset is carried in the string and
        # `time_zone` names the zone, so the instant stays exact.
        payload["begin"] = _serialize_local_timestamp(
            time_basis.begin_timestamp,
            time_zone=time_zone,
        )
        payload["end"] = _serialize_local_timestamp(
            time_basis.end_timestamp,
            time_zone=time_zone,
        )
        payload["anchor"] = _serialize_local_timestamp(
            time_basis.anchor_timestamp,
            time_zone=time_zone,
        )
    return payload


def _serialize_report_metadata(
    *,
    applied: JsonObjectType | None = None,
    warnings: tuple[FirewallaReportWarning, ...] = (),
    unavailable_sections: tuple[str, ...] = (),
    provenance: tuple[FirewallaReportProvenance, ...] = (),
) -> JsonObjectType:
    """Serialize shared report metadata."""
    return {
        "applied": applied or {},
        "warnings": [
            {"code": warning.code, "message": warning.message} for warning in warnings
        ],
        "unavailable_sections": list(unavailable_sections),
        "provenance": {
            item.section: {
                "source": item.source,
                "source_field": item.source_field,
                "note": item.note,
            }
            for item in provenance
        },
    }


def _serialize_alarm(
    alarm: FirewallaAlarm, *, exception_id: str | None
) -> JsonObjectType:
    """Serialize one normalized alarm and its associated silence identity."""
    detail = alarm.raw_payload.get("detail")
    return {
        "alarm_id": alarm.alarm_id,
        "alarm_type": alarm.alarm_type,
        # The same host name the `alarm_active` entity publishes as an attribute, so
        # one concept does not get two published names.
        "host_name": alarm.device_name,
        "message": alarm.message,
        "state": alarm.state,
        "is_archived": alarm.is_archived,
        "fired_at": iso_instant(alarm.fired_at),
        "fired_at_timestamp": alarm.fired_at,
        "remote_category": alarm.remote_category,
        "remote_host": alarm.remote_host,
        "remote_ip": alarm.remote_ip,
        "remote_app": alarm.remote_app,
        "remote_region": alarm.remote_region,
        "remote_latitude": alarm.remote_latitude,
        "remote_longitude": alarm.remote_longitude,
        "interface_name": alarm.interface_name,
        "protocol": alarm.protocol,
        "severity": alarm.severity,
        "exception_id": exception_id,
        "detail": cast(JsonValueType, detail) if isinstance(detail, dict) else None,
    }


def _serialize_alarm_exception(
    exception: FirewallaAlarmException,
) -> JsonObjectType:
    """Serialize one discovered silence record for universal unmute workflows."""
    return {
        "exception_id": exception.exception_id,
        "alarm_id": exception.alarm_id,
        "alarm_type": exception.alarm_type,
        "target_type": exception.target_type,
        "target": exception.target,
        "target_name": exception.target_name,
        "expires_at": iso_instant(exception.expires_at),
        "expires_at_timestamp": exception.expires_at,
    }


def _normalize_report_include(
    raw_include: object,
    *,
    allowed: tuple[str, ...],
) -> tuple[str, ...]:
    """Return a stable ordered include tuple limited to allowed values."""
    if raw_include is None:
        return ()

    include: list[str] = []
    for value in cast(list[str], raw_include):
        if value in allowed and value not in include:
            include.append(value)
    return tuple(include)


def _serialize_usage_history_view(
    view: FirewallaUsageHistoryView,
    *,
    time_zone: tzinfo,
    time_zone_name: str,
    detail: str,
    requested_sections: tuple[str, ...],
    applied_sections: tuple[str, ...],
    requested_include: tuple[str, ...],
    applied_include: tuple[str, ...],
) -> JsonObjectType:
    """Serialize one normalized usage-history response in the shared envelope."""
    include_intervals = "intervals" in applied_include
    app_entries = _select_usage_history_entries(
        view.apps,
        requested_keys=view.app_ids,
        drop_zero_only=view.app_ids is None,
    )
    category_entries = _select_usage_history_entries(
        view.categories,
        drop_zero_only=True,
    )
    internet_section = _serialize_usage_history_metric(
        view.internet,
        query_begin_timestamp=view.begin_timestamp,
        query_end_timestamp=view.end_timestamp,
        granularity=view.granularity,
        time_zone=time_zone,
        include_intervals=include_intervals,
    )
    app_totals_section = _serialize_usage_history_metric(
        view.app_totals,
        query_begin_timestamp=view.begin_timestamp,
        query_end_timestamp=view.end_timestamp,
        granularity=view.granularity,
        time_zone=time_zone,
        include_intervals=include_intervals,
    )
    sections: JsonObjectType = {}
    provenance: list[FirewallaReportProvenance] = []
    unavailable_sections: list[str] = []

    if "internet" in applied_sections:
        sections["internet"] = internet_section
        if internet_section is None:
            unavailable_sections.append("internet")
        else:
            provenance.append(
                FirewallaReportProvenance(
                    section="internet",
                    source="direct",
                    source_field="internetTimeUsage",
                    note=(
                        "Primary scoped internet usage comes from the direct "
                        "history payload"
                    ),
                )
            )
    if "app_totals" in applied_sections:
        sections["app_totals"] = app_totals_section
        if app_totals_section is None:
            unavailable_sections.append("app_totals")
        else:
            provenance.append(
                FirewallaReportProvenance(
                    section="app_totals",
                    source="direct",
                    source_field="appTimeUsageTotal",
                    note="Aggregate app totals come from the direct history payload",
                )
            )
    if "apps" in applied_sections:
        sections["apps"] = [
            _serialize_usage_history_entry(
                entry,
                query_begin_timestamp=view.begin_timestamp,
                query_end_timestamp=view.end_timestamp,
                granularity=view.granularity,
                time_zone=time_zone,
                include_intervals=include_intervals,
            )
            for entry in app_entries
        ]
        provenance.append(
            FirewallaReportProvenance(
                section="apps",
                source="direct",
                source_field="appTimeUsage",
                note="Per-app usage sections are ranked by returned usage totals",
            )
        )
    if "categories" in applied_sections:
        sections["categories"] = [
            _serialize_usage_history_entry(
                entry,
                query_begin_timestamp=view.begin_timestamp,
                query_end_timestamp=view.end_timestamp,
                granularity=view.granularity,
                time_zone=time_zone,
                include_intervals=include_intervals,
            )
            for entry in category_entries
        ]
        provenance.append(
            FirewallaReportProvenance(
                section="categories",
                source="direct",
                source_field="categoryTimeUsage",
                note="Per-category usage sections are ranked by returned usage totals",
            )
        )
    if include_intervals and "apps" in applied_sections:
        provenance.append(
            FirewallaReportProvenance(
                section="apps.hosts.intervals",
                source="direct",
                source_field="appTimeUsage.*.devices.*.intervals",
                note=(
                    "Interval detail appears only when requested and when "
                    "Firewalla returns host intervals"
                ),
            )
        )

    internet_section_payload = cast(
        JsonObjectType,
        internet_section
        or {
            "summary": _serialize_usage_history_summary(
                total_minutes=None,
                unique_minutes=None,
            ),
            "periods": [],
        },
    )
    internet_summary = cast(JsonObjectType, internet_section_payload["summary"])
    app_totals_summary = (
        cast(JsonObjectType, app_totals_section["summary"])
        if app_totals_section is not None
        else None
    )
    internet_periods = cast(list[JsonValueType], internet_section_payload["periods"])
    return {
        "target": _serialize_report_target(
            FirewallaReportTarget(
                # The resolved scope's kind, already in the machine vocabulary: the
                # selector field the caller wrote decides it, so no request-to-
                # published translation is left to disagree.
                kind=view.target.kind,
                id=view.target.target_id,
                name=view.target.target_name,
            )
        ),
        "query": {
            "detail": detail,
            "sections": list(requested_sections),
            "include": list(requested_include),
            "time_zone": time_zone_name,
            "begin_timestamp": view.begin_timestamp,
            "begin": _serialize_local_timestamp(
                view.begin_timestamp,
                time_zone=time_zone,
            ),
            "end_timestamp": view.end_timestamp,
            "end": _serialize_local_timestamp(
                view.end_timestamp,
                time_zone=time_zone,
            ),
            "granularity": view.granularity,
            "app_ids": list(view.app_ids) if view.app_ids is not None else None,
        },
        "time_basis": _serialize_report_time_basis(
            FirewallaReportTimeBasis(
                kind="custom_range",
                label=f"Requested {view.granularity} usage range",
                begin_timestamp=view.begin_timestamp,
                end_timestamp=view.end_timestamp,
                anchor_timestamp=view.end_timestamp,
                is_partial=False,
                boundary_source="query_window",
                time_zone=time_zone_name,
            ),
            time_zone=time_zone,
        ),
        "summary": {
            "total_minutes": internet_summary["total_minutes"],
            "unique_minutes": internet_summary["unique_minutes"],
            "app_total_minutes": (
                app_totals_summary["total_minutes"]
                if app_totals_summary is not None
                else None
            ),
            "app_count": len(app_entries),
            "category_count": len(category_entries),
            "period_count": len(internet_periods),
        },
        "sections": sections,
        "metadata": _serialize_report_metadata(
            applied={
                "detail": detail,
                "sections": list(applied_sections),
                "include": list(applied_include),
                "request_scope_type": view.target.request_scope_type,
            },
            unavailable_sections=tuple(unavailable_sections),
            provenance=tuple(provenance),
        ),
    }


def _resolve_time_usage_inputs(
    call: ServiceCall,
) -> tuple[
    str,
    tuple[str, ...],
    tuple[str, ...],
    tuple[str, ...],
    tuple[str, ...],
    tuple[str, ...] | None,
]:
    """Resolve shared detail and include options for time-usage reports."""
    detail = cast(str, call.data[SERVICE_FIELD_DETAIL])
    requested_sections = _normalize_report_include(
        call.data.get(SERVICE_FIELD_SECTIONS),
        allowed=_TIME_USAGE_ALL_SECTIONS,
    )
    requested_include = _normalize_report_include(
        call.data.get(SERVICE_FIELD_INCLUDE),
        allowed=("intervals",),
    )

    raw_app_ids = call.data.get(SERVICE_FIELD_USAGE_HISTORY_APP_IDS)
    app_ids = (
        tuple(str(app_id) for app_id in cast(list[str], raw_app_ids))
        if raw_app_ids is not None
        else None
    )
    applied_sections = list(requested_sections)
    if not applied_sections:
        applied_sections = list(
            _TIME_USAGE_SUMMARY_SECTIONS
            if detail == "summary"
            else _TIME_USAGE_ALL_SECTIONS
        )
    if app_ids and "apps" not in applied_sections:
        applied_sections.append("apps")

    applied_include = list(requested_include)
    return (
        detail,
        requested_sections,
        tuple(applied_sections),
        requested_include,
        tuple(applied_include),
        app_ids,
    )


def _usage_history_metric_has_activity(metric: FirewallaUsageHistoryMetric) -> bool:
    """Return whether a usage-history metric contains meaningful activity."""
    if (metric.total_minutes or 0) > 0 or (metric.unique_minutes or 0) > 0:
        return True
    if any(
        (slot.total_minutes or 0) > 0 or (slot.unique_minutes or 0) > 0
        for slot in metric.slots
    ):
        return True
    if any(
        (device.total_minutes or 0) > 0
        or (device.unique_minutes or 0) > 0
        or bool(device.intervals)
        for device in metric.devices
    ):
        return True
    return bool(metric.intervals)


def _select_usage_history_entries(
    entries: Sequence[FirewallaUsageHistoryEntry],
    *,
    requested_keys: tuple[str, ...] | None = None,
    drop_zero_only: bool = False,
) -> tuple[FirewallaUsageHistoryEntry, ...]:
    """Return user-facing usage-history entries in a stable, useful order."""
    filtered_entries = [
        entry
        for entry in entries
        if not drop_zero_only or _usage_history_metric_has_activity(entry.metric)
    ]
    requested_order = {
        key: index
        for index, key in enumerate(requested_keys or ())
        if key != "internet"
    }
    return tuple(
        sorted(
            filtered_entries,
            key=lambda entry: (
                requested_order.get(entry.key, len(requested_order)),
                -(entry.metric.total_minutes or 0),
                -(entry.metric.unique_minutes or 0),
                entry.key.casefold(),
            ),
        )
    )


def _serialize_wan_usage_period(
    period: FirewallaWanDataUsagePeriod,
    *,
    time_zone: tzinfo,
) -> JsonObjectType:
    """Serialize one WAN data-usage time period."""
    return _serialize_report_time_basis(
        FirewallaReportTimeBasis(
            kind=period.kind,
            label=_build_wan_usage_label(period, time_zone=time_zone),
            begin_timestamp=period.begin_timestamp,
            end_timestamp=period.end_timestamp,
            anchor_timestamp=period.anchor_timestamp,
            is_partial=period.is_partial,
            boundary_source=period.boundary_source,
        ),
        time_zone=time_zone,
    )


def _build_wan_usage_label(
    period: FirewallaWanDataUsagePeriod,
    *,
    time_zone: tzinfo,
) -> str | None:
    """Build a stable user-facing label for one WAN data-usage time period."""
    reference_timestamp = (
        period.begin_timestamp or period.anchor_timestamp or period.end_timestamp
    )
    if reference_timestamp is None:
        return None

    local_time = datetime.fromtimestamp(reference_timestamp, UTC).astimezone(time_zone)
    if period.kind == "month":
        return local_time.strftime("%Y-%m")
    if period.kind == "week" and period.begin_timestamp is not None:
        week_begin = datetime.fromtimestamp(period.begin_timestamp, UTC).astimezone(
            time_zone
        )
        return week_begin.strftime("Week of %Y-%m-%d")
    if period.kind == "day":
        return local_time.strftime("%Y-%m-%d")
    return local_time.isoformat()


def _serialize_wan_usage(
    usage: FirewallaWanDataUsage,
) -> JsonObjectType:
    """Serialize normalized WAN data-usage totals."""
    return {
        "download_bytes": usage.download_bytes,
        "upload_bytes": usage.upload_bytes,
        "total_bytes": usage.total_bytes,
    }


def _serialize_wan_usage_row(
    row: FirewallaWanDataUsageRow,
    *,
    time_zone: tzinfo,
) -> JsonObjectType:
    """Serialize one WAN data-usage row."""
    return {
        "time_period": _serialize_wan_usage_period(
            row.time_period,
            time_zone=time_zone,
        ),
        "usage": _serialize_wan_usage(row.usage),
        "detail": row.detail,
        "weeks": [
            _serialize_wan_usage_row(week_row, time_zone=time_zone)
            for week_row in row.weeks
        ],
        "days": [
            _serialize_wan_usage_row(day_row, time_zone=time_zone)
            for day_row in row.days
        ],
    }


def _serialize_wan_usage_report(
    report: FirewallaWanDataUsageReport,
    *,
    time_zone: tzinfo,
) -> JsonObjectType:
    """Serialize one WAN data-usage report."""
    return {
        "target": _serialize_report_target(
            FirewallaReportTarget(
                kind=TARGET_KIND_NETWORK,
                network_kind=FirewallaNetworkKind.WAN.value,
                id=report.wan_uuid,
                name=report.wan_name,
            )
        ),
        "summary": {
            "current_periods_present": [
                period
                for period, row in (
                    ("month", report.current_month),
                    ("week", report.current_week),
                    ("day", report.current_day),
                )
                if row is not None
            ],
            "history_counts": {
                "months": len(report.history_months),
                "weeks": len(report.history_weeks),
                "days": len(report.history_days),
            },
        },
        "current": {
            "month": (
                _serialize_wan_usage_row(report.current_month, time_zone=time_zone)
                if report.current_month is not None
                else None
            ),
            "week": (
                _serialize_wan_usage_row(report.current_week, time_zone=time_zone)
                if report.current_week is not None
                else None
            ),
            "day": (
                _serialize_wan_usage_row(report.current_day, time_zone=time_zone)
                if report.current_day is not None
                else None
            ),
        },
        "history": {
            "months": [
                _serialize_wan_usage_row(row, time_zone=time_zone)
                for row in report.history_months
            ],
            "weeks": [
                _serialize_wan_usage_row(row, time_zone=time_zone)
                for row in report.history_weeks
            ],
            "days": [
                _serialize_wan_usage_row(row, time_zone=time_zone)
                for row in report.history_days
            ],
        },
    }


def _serialize_network_metric_sample(
    sample: FirewallaNetworkMetricSample,
) -> JsonObjectType:
    """Serialize one network metric sample for service responses."""
    return {
        "sampled_at_timestamp": sample.timestamp,
        "sampled_at": iso_instant(sample.timestamp),
        "value": sample.value,
    }


def _serialize_network_metric_series(
    series: FirewallaNetworkMetricSeries,
) -> JsonObjectType:
    """Serialize one named network metric series."""
    return {
        "metric": series.metric,
        "samples": [
            _serialize_network_metric_sample(sample) for sample in series.samples
        ],
    }


def _serialize_network_host_totals(
    host: FirewallaNetworkHostTotals,
) -> JsonObjectType:
    """Serialize one per-host network totals row.

    The counters are spelled out rather than carried as the rollup's own
    abbreviations (`conn`, `dns`, `ntp`), because the same measurements are
    published by the flow report under the descriptive names and one concept
    must not have two names. `conn` in particular reads as either connections or
    connected.
    """
    return {
        "host_id": host.host_id,
        "host_name": host.host_name,
        "host_ip": host.ip_address,
        "connection_count": host.conn,
        "dns_count": host.dns,
        "blocked_dns_count": host.dns_blocked,
        "blocked_ip_count": host.ip_blocked,
        "denied_ip_count": host.ip_denied,
        "ntp_count": host.ntp,
        "download_bytes": host.download_bytes,
        "upload_bytes": host.upload_bytes,
    }


def _serialize_network_host_ranking(
    host: FirewallaNetworkHostRanking,
) -> JsonObjectType:
    """Serialize one derived network host ranking entry."""
    return {
        "host_id": host.host_id,
        "host_name": host.host_name,
        "host_ip": host.ip_address,
        "remote_host": host.remote_host,
        "remote_ip": host.remote_ip,
        "value": host.value,
    }


def _serialize_network_usage_bucket(
    bucket: FirewallaNetworkUsageBucket,
    *,
    time_zone: tzinfo,
) -> JsonObjectType:
    """Serialize one aggregated network usage bucket."""
    return {
        "key": bucket.key,
        "download_bytes": bucket.download_bytes,
        "upload_bytes": bucket.upload_bytes,
        "total_bytes": bucket.download_bytes + bucket.upload_bytes,
        "duration_seconds": round(bucket.duration_seconds, 3),
        "session_count": bucket.session_count,
        "active_host_count": bucket.active_device_count,
        "latest_timestamp": bucket.latest_timestamp,
        "latest": _serialize_local_timestamp(
            bucket.latest_timestamp,
            time_zone=time_zone,
        ),
    }


def _serialize_network_host_ip_assignment(
    assignment: FirewallaNetworkHostIpAssignment | None,
) -> JsonObjectType | None:
    """Serialize one host IP assignment section."""
    if assignment is None:
        return None
    return {
        "mode": assignment.mode,
        "network_uuid": assignment.network_uuid,
        "reserved_ipv4": assignment.reserved_ipv4,
    }


def _serialize_network_host_notifications(
    notifications: FirewallaNetworkHostNotifications | None,
) -> JsonObjectType | None:
    """Serialize one host notification settings section."""
    if notifications is None:
        return None
    return {
        "notify_when_next_online": notifications.notify_when_next_online,
        "notify_when_next_offline": notifications.notify_when_next_offline,
    }


def _serialize_network_host_actions(
    actions: FirewallaNetworkHostActions | None,
) -> JsonObjectType | None:
    """Serialize one host action-affordance section."""
    if actions is None:
        return None
    return {"wake_on_lan_supported": actions.wake_on_lan_supported}


def _serialize_network_host_detail(
    host: FirewallaNetworkHostDetail,
) -> JsonObjectType:
    """Serialize one configuration-oriented host detail row."""
    return {
        "host_id": host.host_id,
        "host_name": host.host_name,
        "host_ip": host.ip_address,
        "dhcp_name": host.dhcp_name,
        "host_device_type": host.host_device_type,
        "ip_assignment": _serialize_network_host_ip_assignment(host.ip_assignment),
        "notifications": _serialize_network_host_notifications(host.notifications),
        "actions": _serialize_network_host_actions(host.actions),
    }


def _serialize_network_dhcp_config(
    dhcp: FirewallaNetworkDhcpConfig | None,
) -> JsonObjectType | None:
    """Serialize one DHCP config section for `get_network_config`."""
    if dhcp is None:
        return None
    return {
        "gateway": dhcp.gateway,
        "subnet_mask": dhcp.subnet_mask,
        "lease_seconds": dhcp.lease_seconds,
        "range": {
            "start": dhcp.range_start,
            "end": dhcp.range_end,
        },
        "name_servers": list(dhcp.name_servers),
        "search_domains": list(dhcp.search_domains),
        "extra_options": cast(JsonObjectType | None, dhcp.extra_options),
    }


def _serialize_network_metric_summary(
    series: FirewallaNetworkMetricSeries,
    *,
    time_zone: tzinfo,
) -> JsonObjectType:
    """Serialize the summary metadata for one network metric series."""
    latest_sample = series.samples[-1] if series.samples else None
    latest_timestamp = latest_sample.timestamp if latest_sample is not None else None
    return {
        "sample_count": len(series.samples),
        "total_value": sum(sample.value for sample in series.samples),
        "max_value": max((sample.value for sample in series.samples), default=None),
        "latest_timestamp": latest_timestamp,
        "latest": _serialize_local_timestamp(
            latest_timestamp,
            time_zone=time_zone,
        ),
    }


def _network_host_has_activity(host: FirewallaNetworkHostTotals) -> bool:
    """Return whether a host totals row carries meaningful activity."""
    return any(
        value not in (None, 0)
        for value in (
            host.conn,
            host.dns,
            host.dns_blocked,
            host.ip_blocked,
            host.ip_denied,
            host.ntp,
            host.download_bytes,
            host.upload_bytes,
        )
    )


def _calculate_window_transfer_totals(
    series_list: tuple[FirewallaNetworkMetricSeries, ...],
) -> tuple[int | None, int | None]:
    """Calculate transfer totals from the selected window when available."""
    download_total: int | None = None
    upload_total: int | None = None

    for series in series_list:
        total_value = int(sum(sample.value for sample in series.samples))
        if series.metric == "download":
            download_total = total_value
        elif series.metric == "upload":
            upload_total = total_value

    return download_total, upload_total


def _serialize_network_usage_metric(
    series: FirewallaNetworkMetricSeries,
    *,
    include_samples: bool,
    time_zone: tzinfo,
) -> JsonObjectType:
    """Serialize one usage-oriented network metric section."""
    payload: JsonObjectType = {
        "metric": series.metric,
        "summary": _serialize_network_metric_summary(series, time_zone=time_zone),
    }
    if include_samples:
        payload["samples"] = [
            _serialize_network_metric_sample(sample) for sample in series.samples
        ]
    return payload


def _serialize_network_time_window(
    *,
    series_list: tuple[FirewallaNetworkMetricSeries, ...],
    source: str,
    label: str,
    include_samples: bool,
    time_zone: tzinfo,
) -> JsonObjectType:
    """Serialize one named network usage time window."""
    return {
        "source": source,
        "label": label,
        "metrics": [
            _serialize_network_usage_metric(
                series,
                include_samples=include_samples,
                time_zone=time_zone,
            )
            for series in series_list
        ],
    }


def _resolve_network_usage_window(
    view: FirewallaNetworkSegmentView,
    *,
    window: str,
) -> tuple[str, str, tuple[FirewallaNetworkMetricSeries, ...]]:
    """Resolve the requested public window key to one network metric series set."""
    match window:
        case "last_60_minutes":
            return "last60", "Last 60 minutes", view.last60
        case "last_24_hours":
            return "newLast24", "Last 24 hours", view.new_last24
        case "last_30_days":
            return "last30", "Last 30 days", view.last30
        case "last_12_months":
            return "last12Months", "Last 12 months", view.last12_months
        case _:
            raise ValueError(f"Unsupported network usage window: {window}")


def _build_network_usage_time_basis(
    *,
    series_list: tuple[FirewallaNetworkMetricSeries, ...],
    source: str,
    label: str,
    time_zone_name: str,
) -> FirewallaReportTimeBasis:
    """Build the time basis for one selected network usage window."""
    timestamps = [
        sample.timestamp
        for series in series_list
        for sample in series.samples
        if sample.timestamp is not None
    ]
    begin_timestamp = min(timestamps) if timestamps else None
    end_timestamp = max(timestamps) if timestamps else None
    return FirewallaReportTimeBasis(
        kind="window",
        label=label,
        begin_timestamp=begin_timestamp,
        end_timestamp=end_timestamp,
        anchor_timestamp=end_timestamp,
        is_partial=None,
        boundary_source=source,
        time_zone=time_zone_name,
    )


def _optional_string(value: object) -> str | None:
    """Return a stripped string when one is present."""
    return normalized_string(value)


def _optional_bool(value: object) -> bool | None:
    """Return a normalized boolean when one is present."""
    return normalized_bool(value)


def _optional_int(value: object) -> int | None:
    """Return one integer when one can be honestly derived."""
    return normalized_int(value)


def _string_tuple(value: object) -> tuple[str, ...]:
    """Return a stable tuple of non-empty strings."""
    if isinstance(value, str):
        return (value,) if value else ()
    if isinstance(value, list):
        return tuple(item for item in value if isinstance(item, str) and item)
    return ()


def _normalized_dict(value: object) -> dict[str, object] | None:
    """Return a shallow normalized dictionary when one is present."""
    if not isinstance(value, dict):
        return None

    normalized: dict[str, object] = {}
    for key, nested_value in value.items():
        if not isinstance(key, str):
            continue
        if not isinstance(nested_value, (str, bool, int, float, dict, list)):
            continue
        normalized[key] = nested_value

    return normalized or None


def _resolve_requested_network_required(
    entry: FirewallaConfigEntry,
    *,
    network_uuid: str | None,
    network_name: str | None,
) -> FirewallaNetworkSegment:
    """Resolve one required network selector against runtime metadata."""
    resolved_network = _resolve_requested_network(
        entry,
        network_uuid=network_uuid,
        network_name=network_name,
    )
    if resolved_network is not None:
        return resolved_network

    raise _service_validation_error(
        translation_key=TRANS_KEY_EXCEPTION_NETWORK_REQUIRED,
    )


def _require_full_network(
    entry: FirewallaConfigEntry,
    network: FirewallaNetworkSegment,
) -> FirewallaNetwork:
    """Return the unified network behind one resolved segment selector.

    The segment model carries only identity, so the geometry and the network's own
    kind come from the unified model. Both segment services need the kind, because a
    network target publishes it.
    """
    full_network = next(
        (
            candidate
            for candidate in entry.runtime_data.integration_manager.get_networks()
            if candidate.uuid == network.uuid
        ),
        None,
    )
    if full_network is None:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_NETWORK_NOT_FOUND,
            translation_placeholders={TRANS_PLACEHOLDER_NETWORK_UUID: network.uuid},
        )
    return full_network


def _resolve_requested_host(
    entry: FirewallaConfigEntry,
    *,
    host_id: str | None,
    host_mac: str | None,
    host_name: str | None,
    required: bool,
) -> FirewallaHostRuntime | None:
    """Resolve one requested host selector against normalized runtime metadata."""
    selector_values = [
        value
        for value in (host_id, host_mac, host_name)
        if isinstance(value, str) and value.strip()
    ]
    if len(selector_values) > 1:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_HOST_SELECTOR_CONFLICT,
        )

    host_manager = entry.runtime_data.host_manager

    if host_mac is not None:
        if host := host_manager.get_host(host_mac):
            return host
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_HOST_NOT_FOUND,
        )

    if host_id is not None:
        if host := host_manager.get_host(host_id):
            return host
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_HOST_NOT_FOUND,
        )

    if host_name is not None:
        choices = host_manager.get_watched_device_choices()
        matches = match_names(
            host_name,
            (
                (
                    host.mac,
                    (
                        host.host_name,
                        host.dns_hostname,
                        host.dhcp_name,
                        host.dns_fqdn,
                        choices.get(host.mac),
                    ),
                )
                for host in host_manager.get_hosts()
            ),
        )
        if (
            len(matches) == 1
            and (host := host_manager.get_host(matches[0])) is not None
        ):
            return host
        if len(matches) > 1:
            matching_labels = ", ".join(
                f"{choices.get(mac) or mac} [{mac}]"
                for mac in sorted(
                    matches,
                    key=lambda mac: ((choices.get(mac) or mac).casefold(), mac),
                )
            )
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_HOST_NAME_AMBIGUOUS,
                translation_placeholders={
                    TRANS_PLACEHOLDER_HOST_MATCHES: matching_labels,
                    TRANS_PLACEHOLDER_HOST_NAME: host_name,
                },
            )
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_HOST_NOT_FOUND,
        )

    if required:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_HOST_REQUIRED,
        )

    return None


async def _async_resolve_requested_host(
    entry: FirewallaConfigEntry,
    *,
    host_id: str | None,
    host_mac: str | None,
    host_name: str | None,
    required: bool,
) -> FirewallaHostRuntime | None:
    """Resolve a host selector for a write, re-polling once when it is not found.

    A write resolves its target against the cached snapshot, which can be a poll
    interval old. A host that joined, or that was renamed so the selector no longer
    matches, is then *missing from our view* rather than missing from the box, and
    raising `host_not_found` is simply wrong — the caller's target exists. So a miss
    is retried once after a refresh, which costs a poll only in the case that would
    otherwise have failed.

    Two other outcomes are deliberately not retried. An **ambiguous** name is a
    different error and a fresher snapshot would only be more ambiguous. A missing
    selector is a caller mistake that no poll can fix.
    """
    try:
        return _resolve_requested_host(
            entry,
            host_id=host_id,
            host_mac=host_mac,
            host_name=host_name,
            required=required,
        )
    except ServiceValidationError as err:
        if err.translation_key != TRANS_KEY_EXCEPTION_HOST_NOT_FOUND:
            raise

    await _async_refresh_runtime_state(entry)
    return _resolve_requested_host(
        entry,
        host_id=host_id,
        host_mac=host_mac,
        host_name=host_name,
        required=required,
    )


def _build_raw_host_lookup(entry: FirewallaConfigEntry) -> dict[str, dict[str, object]]:
    """Build a raw runtime host lookup keyed by MAC address."""
    raw_hosts = (entry.runtime_data.coordinator.last_init_payload or {}).get("hosts")
    if not isinstance(raw_hosts, list):
        return {}

    host_lookup: dict[str, dict[str, object]] = {}
    for raw_host in raw_hosts:
        if not isinstance(raw_host, dict):
            continue
        raw_host_mac = _optional_string(raw_host.get("mac"))
        if not (host_id := normalize_mac_address(raw_host_mac)):
            continue
        host_lookup[host_id] = raw_host
    return host_lookup


def _build_device_tag_lookup(entry: FirewallaConfigEntry) -> dict[str, str]:
    """Build a host-tag ID to readable name lookup from the init payload."""
    raw_device_tags = (entry.runtime_data.coordinator.last_init_payload or {}).get(
        "deviceTags"
    )
    if not isinstance(raw_device_tags, dict):
        return {}

    tag_lookup: dict[str, str] = {}
    for tag_id, raw_tag in raw_device_tags.items():
        if not isinstance(tag_id, str) or not isinstance(raw_tag, dict):
            continue
        if not (tag_name := _optional_string(raw_tag.get("name"))):
            continue
        tag_lookup[tag_id] = tag_name
    return tag_lookup


def _resolve_host_device_type(
    raw_host: dict[str, object] | None,
    *,
    device_tag_lookup: dict[str, str],
) -> str | None:
    """Resolve one host device type from feedback, detect, or host tag names."""
    if raw_host is None:
        return None

    raw_detect = raw_host.get("detect")
    if isinstance(raw_detect, dict):
        raw_feedback = raw_detect.get("feedback")
        if isinstance(raw_feedback, dict) and (
            feedback_type := _optional_string(raw_feedback.get("type"))
        ):
            return feedback_type
        if detect_type := _optional_string(raw_detect.get("type")):
            return detect_type

    raw_device_tags = raw_host.get("deviceTags")
    if isinstance(raw_device_tags, list):
        for tag_id in raw_device_tags:
            if isinstance(tag_id, str) and tag_id in device_tag_lookup:
                return device_tag_lookup[tag_id]

    return None


def _resolve_host_ip_assignment(
    raw_host: dict[str, object] | None,
    *,
    network_uuid: str,
) -> FirewallaNetworkHostIpAssignment | None:
    """Resolve one host IP assignment section for the requested network."""
    if raw_host is None:
        return None

    default_assignment = FirewallaNetworkHostIpAssignment(
        mode="dynamic",
        network_uuid=network_uuid,
    )

    raw_policy = raw_host.get("policy")
    if not isinstance(raw_policy, dict):
        return default_assignment

    raw_ip_allocation = raw_policy.get("ipAllocation")
    if not isinstance(raw_ip_allocation, dict):
        return default_assignment

    raw_allocations = raw_ip_allocation.get("allocations")
    if not isinstance(raw_allocations, dict):
        return default_assignment

    raw_allocation = raw_allocations.get(network_uuid)
    if not isinstance(raw_allocation, dict):
        return default_assignment

    mode = _optional_string(raw_allocation.get("type")) or "dynamic"
    reserved_ipv4 = _optional_string(raw_allocation.get("ipv4"))
    return FirewallaNetworkHostIpAssignment(
        mode=mode,
        network_uuid=network_uuid,
        reserved_ipv4=reserved_ipv4 if mode == "static" else None,
    )


def _resolve_host_notifications(
    raw_host: dict[str, object] | None,
) -> FirewallaNetworkHostNotifications | None:
    """Resolve one host notification settings section."""
    if raw_host is None:
        return None

    raw_policy = raw_host.get("policy")
    if not isinstance(raw_policy, dict):
        return FirewallaNetworkHostNotifications()

    return FirewallaNetworkHostNotifications(
        notify_when_next_online=bool(_optional_bool(raw_policy.get("devicePresence"))),
        notify_when_next_offline=bool(_optional_bool(raw_policy.get("deviceOffline"))),
    )


def _build_host_ip_allocation_policy_value(
    raw_host: dict[str, object] | None,
    *,
    network_uuid: str,
    mode: str,
    reserved_ipv4: str | None,
) -> dict[str, object]:
    """Build one host policy payload for a DHCP reservation change."""
    allocations: dict[str, dict[str, object]] = {}

    raw_policy = raw_host.get("policy") if isinstance(raw_host, dict) else None
    raw_ip_allocation = (
        raw_policy.get("ipAllocation") if isinstance(raw_policy, dict) else None
    )
    raw_allocations = (
        raw_ip_allocation.get("allocations")
        if isinstance(raw_ip_allocation, dict)
        else None
    )
    if isinstance(raw_allocations, dict):
        for allocation_network_uuid, raw_allocation in raw_allocations.items():
            if not isinstance(allocation_network_uuid, str):
                continue
            if normalized_allocation := _normalized_dict(raw_allocation):
                allocations[allocation_network_uuid] = normalized_allocation

    updated_allocation: dict[str, object] = {"type": mode}
    if reserved_ipv4 is not None:
        updated_allocation["ipv4"] = reserved_ipv4
    allocations[network_uuid] = updated_allocation

    return {
        "ipAllocation": {
            "allocations": allocations,
        }
    }


def identity_aliases(user: FirewallaGroupRuntime) -> tuple[str, ...]:
    """Return every id that addresses one user, for matching an identifier.

    A user entry in the tag collection carries two ids and the box uses both for
    different things, so a selector has to accept both:

    - **`user_id`** is the user's identity -- what the watched-user entities key on
      and what every report publishes as the user's id. This is the one a caller
      should have.
    - **`group_id`** is the user's *affiliated backing tag*, which is how the box
      addresses the user on the wire. It is not the user's identity, but it is
      reported back by the services that write it, so a caller echoing a reported
      value needs it accepted.

    Both are matched exactly, as identifiers. A name is matched separately and
    case-folded, because a name is typed by a human rather than assigned by the box.
    """
    identifiers = [user.group_id]
    if user.user_id is not None:
        identifiers.append(user.user_id)
    return tuple(identifiers)


def _build_host_membership_policy_value(tag_id: str | None) -> dict[str, object]:
    """Build the membership policy payload for one host.

    Sends only ``tags``. Finding 43 confirmed on the box that this leaves every
    other policy key untouched, and a minimal payload is safer than the app's full
    object because it cannot carry a key the caller did not intend to send. Tag ids
    are integers in the write but strings in the read payload.
    """
    return {"tags": [] if tag_id is None else [int(tag_id)]}


def _describe_membership(
    entry: FirewallaConfigEntry, tag_id: str | None
) -> dict[str, object] | None:
    """Describe one membership slot as a kind, id and display name."""
    if tag_id is None:
        return None
    for group in entry.runtime_data.integration_manager.get_groups():
        if group.group_id == tag_id:
            return {"kind": group.kind, "id": group.group_id, "name": group.name}
    return None


def _resolve_membership_target(
    entry: FirewallaConfigEntry,
    *,
    group_name: str | None,
    group_id: str | None,
    user_name: str | None,
    user_id: str | None,
    clear: bool,
) -> FirewallaGroupRuntime | None:
    """Resolve one group or user membership target.

    Resolution is scoped by kind: a group selector only ever matches a ``group``
    entry and a user selector only a ``user`` entry. That guard is why the selector
    is split by kind in the first place -- a group and a user on a real box can carry
    the same name, so a single free-text target could silently pick the wrong one.
    """
    group_selectors = [
        value for value in (group_name, group_id) if _optional_string(value)
    ]
    user_selectors = [
        value for value in (user_name, user_id) if _optional_string(value)
    ]

    if clear:
        if group_selectors or user_selectors:
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_MEMBERSHIP_TARGET_CONFLICT,
            )
        return None

    if len(group_selectors) + len(user_selectors) != 1:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_MEMBERSHIP_TARGET_REQUIRED,
        )

    is_group_target = bool(group_selectors)
    wanted_kind = MEMBERSHIP_KIND_GROUP if is_group_target else MEMBERSHIP_KIND_USER
    wanted_value = cast(str, group_name or group_id or user_name or user_id)
    wanted_name = group_name if is_group_target else user_name
    # The identifier means something different by kind. A group is addressed by its own
    # tag id. A user carries two ids -- `user_id` is the user's identity, `group_id` is
    # its affiliated backing tag -- so both are accepted. Matching `user_id` against
    # `group_id` alone, as this did, rejected the user's own id and accepted only the
    # tag, which is the opposite of what every other surface publishes as a user's id.
    wanted_id = group_id if is_group_target else user_id

    candidates = [
        group
        for group in entry.runtime_data.integration_manager.get_groups()
        if group.kind == wanted_kind
    ]

    if wanted_id is not None:
        exact = next(
            (group for group in candidates if wanted_id in identity_aliases(group)),
            None,
        )
        if exact is not None:
            return exact

    if wanted_name is not None:
        matches = list(
            match_names(
                wanted_name, ((group.group_id, (group.name,)) for group in candidates)
            )
        )
        by_id = {group.group_id: group for group in candidates}
        if len(matches) == 1:
            return by_id[matches[0]]
        if len(matches) > 1:
            raise _service_validation_error(
                translation_key=(
                    TRANS_KEY_EXCEPTION_MEMBERSHIP_GROUP_NAME_AMBIGUOUS
                    if is_group_target
                    else TRANS_KEY_EXCEPTION_MEMBERSHIP_USER_NAME_AMBIGUOUS
                ),
                translation_placeholders={
                    TRANS_PLACEHOLDER_MEMBERSHIP_MATCHES: ", ".join(
                        f"{by_id[group_id].name} [{group_id}]" for group_id in matches
                    ),
                    TRANS_PLACEHOLDER_MEMBERSHIP_TARGET: wanted_name,
                },
            )

    raise _service_validation_error(
        translation_key=(
            TRANS_KEY_EXCEPTION_MEMBERSHIP_GROUP_NOT_FOUND
            if is_group_target
            else TRANS_KEY_EXCEPTION_MEMBERSHIP_USER_NOT_FOUND
        ),
        translation_placeholders={
            TRANS_PLACEHOLDER_MEMBERSHIP_TARGET: wanted_value,
        },
    )


def _resolve_network_interface_name(
    entry: FirewallaConfigEntry,
    *,
    network_uuid: str,
) -> str | None:
    """Resolve the runtime interface name for one network UUID."""
    raw_network_profiles = (entry.runtime_data.coordinator.last_init_payload or {}).get(
        "networkProfiles"
    )
    if not isinstance(raw_network_profiles, dict):
        return None

    raw_profile = raw_network_profiles.get(network_uuid)
    if not isinstance(raw_profile, dict):
        return None

    return _optional_string(raw_profile.get("intf"))


def _resolve_network_dhcp_config(
    entry: FirewallaConfigEntry,
    *,
    network_uuid: str,
) -> FirewallaNetworkDhcpConfig | None:
    """Resolve the DHCP config for one network UUID from runtime metadata."""
    return _build_network_dhcp_config(
        entry,
        interface_name=_resolve_network_interface_name(
            entry,
            network_uuid=network_uuid,
        ),
    )


def _resolve_network_ipv4_subnet(
    entry: FirewallaConfigEntry,
    *,
    network_uuid: str,
) -> IPv4Network | None:
    """Resolve the IPv4 subnet for one network from runtime metadata."""
    raw_network_profiles = (entry.runtime_data.coordinator.last_init_payload or {}).get(
        "networkProfiles"
    )
    if isinstance(raw_network_profiles, dict):
        raw_profile = raw_network_profiles.get(network_uuid)
        if isinstance(raw_profile, dict) and isinstance(
            raw_ipv4_subnet := raw_profile.get("ipv4Subnet"),
            str,
        ):
            try:
                return IPv4Network(raw_ipv4_subnet, strict=False)
            except AddressValueError:
                return None

    dhcp_config = _resolve_network_dhcp_config(entry, network_uuid=network_uuid)
    if (
        dhcp_config is None
        or dhcp_config.gateway is None
        or dhcp_config.subnet_mask is None
    ):
        return None

    try:
        return IPv4Network(
            f"{dhcp_config.gateway}/{dhcp_config.subnet_mask}",
            strict=False,
        )
    except AddressValueError:
        return None


def _ipv4_in_network_subnet(
    address: IPv4Address,
    network: IPv4Network | None,
) -> bool | None:
    """Return whether one IPv4 address falls inside the known network subnet."""
    if network is None:
        return None
    return address in network


def _resolve_dhcp_reservation_network(
    entry: FirewallaConfigEntry,
    *,
    network_uuid: str | None,
    network_name: str | None,
    reserved_ipv4: IPv4Address | None,
) -> FirewallaNetworkSegment:
    """Resolve one DHCP reservation target network."""
    if network_uuid is not None or network_name is not None:
        return _resolve_requested_network_required(
            entry,
            network_uuid=network_uuid,
            network_name=network_name,
        )

    if reserved_ipv4 is None:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_NETWORK_REQUIRED,
        )

    matching_networks = [
        network
        for network in entry.runtime_data.integration_manager.get_available_networks()
        if _ipv4_in_network_subnet(
            reserved_ipv4,
            _resolve_network_ipv4_subnet(entry, network_uuid=network.uuid),
        )
        is True
    ]

    if len(matching_networks) == 1:
        return matching_networks[0]

    if not matching_networks:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_NETWORK_NOT_FOUND,
            translation_placeholders={
                TRANS_PLACEHOLDER_RESERVED_IPV4: str(reserved_ipv4),
            },
        )

    raise _service_validation_error(
        translation_key=TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_NETWORK_AMBIGUOUS,
        translation_placeholders={
            TRANS_PLACEHOLDER_RESERVED_IPV4: str(reserved_ipv4),
        },
    )


def _validate_dhcp_reservation_request(
    entry: FirewallaConfigEntry,
    *,
    host: FirewallaHostRuntime,
    network: FirewallaNetworkSegment,
    reserved_ipv4: IPv4Address | None,
    raw_host_lookup: dict[str, dict[str, object]],
) -> None:
    """Validate one static DHCP reservation request against runtime metadata."""
    if reserved_ipv4 is None:
        return

    if (
        _ipv4_in_network_subnet(
            reserved_ipv4,
            _resolve_network_ipv4_subnet(entry, network_uuid=network.uuid),
        )
        is False
    ):
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_OUT_OF_RANGE,
            translation_placeholders={
                TRANS_PLACEHOLDER_NETWORK_NAME: network.name,
                TRANS_PLACEHOLDER_RESERVED_IPV4: str(reserved_ipv4),
            },
        )

    for raw_host_mac, raw_host in raw_host_lookup.items():
        if normalize_mac_address(raw_host_mac) == normalize_mac_address(host.mac):
            continue
        existing_assignment = _resolve_host_ip_assignment(
            raw_host,
            network_uuid=network.uuid,
        )
        if (
            existing_assignment is not None
            and existing_assignment.mode == "static"
            and existing_assignment.reserved_ipv4 == str(reserved_ipv4)
        ):
            duplicate_host = entry.runtime_data.host_manager.get_host(raw_host_mac)
            duplicate_host_name = (
                duplicate_host.host_name if duplicate_host is not None else raw_host_mac
            )
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_IN_USE,
                translation_placeholders={
                    TRANS_PLACEHOLDER_HOST_NAME: duplicate_host_name,
                    TRANS_PLACEHOLDER_RESERVED_IPV4: str(reserved_ipv4),
                },
            )


def _supports_wake_on_lan(host_id: str) -> bool:
    """Return whether one host ID looks like a WOL-targetable MAC address."""
    parts = host_id.split(":")
    if len(parts) != 6:
        return False
    return all(len(part) == 2 for part in parts)


def _build_network_host_detail_rows(
    entry: FirewallaConfigEntry,
    view: FirewallaNetworkSegmentView,
) -> tuple[FirewallaNetworkHostDetail, ...]:
    """Build configuration-oriented host detail rows for `get_network_config`."""
    raw_host_lookup = _build_raw_host_lookup(entry)
    device_tag_lookup = _build_device_tag_lookup(entry)

    return tuple(
        FirewallaNetworkHostDetail(
            host_id=host.host_id,
            host_name=host.host_name,
            ip_address=host.ip_address,
            dhcp_name=(
                _optional_string(raw_host.get("dhcpName"))
                if (raw_host := raw_host_lookup.get(host.host_id)) is not None
                else None
            ),
            host_device_type=_resolve_host_device_type(
                raw_host_lookup.get(host.host_id),
                device_tag_lookup=device_tag_lookup,
            ),
            ip_assignment=_resolve_host_ip_assignment(
                raw_host_lookup.get(host.host_id),
                network_uuid=view.target.uuid,
            ),
            notifications=_resolve_host_notifications(
                raw_host_lookup.get(host.host_id)
            ),
            actions=FirewallaNetworkHostActions(
                wake_on_lan_supported=_supports_wake_on_lan(host.host_id)
            ),
        )
        for host in view.hosts
    )


def _build_network_dhcp_config(
    entry: FirewallaConfigEntry,
    *,
    interface_name: str | None,
) -> FirewallaNetworkDhcpConfig | None:
    """Build one normalized DHCP config section for the requested interface."""
    if interface_name is None:
        return None

    raw_network_config = (entry.runtime_data.coordinator.last_init_payload or {}).get(
        "networkConfig"
    )
    if not isinstance(raw_network_config, dict):
        return None

    raw_dhcp_by_interface = raw_network_config.get("dhcp")
    if not isinstance(raw_dhcp_by_interface, dict):
        return None

    raw_dhcp = raw_dhcp_by_interface.get(interface_name)
    if not isinstance(raw_dhcp, dict):
        return None

    raw_range = raw_dhcp.get("range")
    range_start = None
    range_end = None
    if isinstance(raw_range, dict):
        range_start = _optional_string(raw_range.get("from"))
        range_end = _optional_string(raw_range.get("to"))

    return FirewallaNetworkDhcpConfig(
        gateway=_optional_string(raw_dhcp.get("gateway")),
        subnet_mask=_optional_string(raw_dhcp.get("subnetMask")),
        lease_seconds=_optional_int(raw_dhcp.get("lease")),
        range_start=range_start,
        range_end=range_end,
        name_servers=_string_tuple(raw_dhcp.get("nameservers")),
        search_domains=_string_tuple(raw_dhcp.get("searchDomain")),
        extra_options=_normalized_dict(raw_dhcp.get("extraOptions")),
    )


def _serialize_flow_window(window: FirewallaFlowWindow) -> JsonObjectType:
    """Serialize the window a flow response actually covered.

    The requested window is deliberately not repeated here: it is already in
    ``query``, and putting the two side by side in one object invites reading the
    served value as the requested one.
    """
    return {
        "requested_hours": window.requested_hours,
        "begin_timestamp": window.begin_timestamp,
        "end_timestamp": window.end_timestamp,
        "served_hours": window.served_hours,
        "is_clamped": window.is_clamped,
    }


def _serialize_flow_totals(totals: FirewallaFlowTotals) -> JsonObjectType:
    """Serialize whole-window totals, with each unit kept apart."""
    return {
        "download_bytes": totals.download_bytes,
        "upload_bytes": totals.upload_bytes,
        "total_bytes": totals.total_bytes,
        "local_download_bytes": totals.local_download_bytes,
        "local_upload_bytes": totals.local_upload_bytes,
        "blocked_dns_count": totals.blocked_dns_count,
        "blocked_ip_count": totals.blocked_ip_count,
        "denied_ip_count": totals.denied_ip_count,
        "blocked_total": totals.blocked_total,
        "connection_count": totals.connection_count,
    }


def _serialize_flow_destination(
    destination: FirewallaFlowDestination,
    *,
    include_host_detail: bool,
) -> JsonObjectType:
    """Serialize one ranked destination.

    The hostname and its addresses are the report's subject and are never gated.
    ``host_ids`` names the hosts that reached it, which are hosts the caller may
    not have named, so they follow the ``host_detail`` include.
    """
    payload: JsonObjectType = {
        "destination": destination.destination,
        "destination_kind": destination.destination_kind,
        "destination_ips": list(destination.destination_ips),
        "download_bytes": destination.download_bytes,
        "upload_bytes": destination.upload_bytes,
        "total_bytes": destination.total_bytes,
        "rollup_rows": destination.rollup_rows,
    }
    if include_host_detail:
        payload["host_ids"] = list(destination.device_ids)
    return payload


def _serialize_blocked_destination(
    destination: FirewallaBlockedDestination,
    *,
    include_host_detail: bool,
) -> JsonObjectType:
    """Serialize one blocked destination, counted in blocks rather than bytes."""
    payload: JsonObjectType = {
        "destination": destination.destination,
        "destination_kind": destination.destination_kind,
        "destination_ips": list(destination.destination_ips),
        "block_type": destination.block_type,
        "direction": destination.direction,
        "block_count": destination.block_count,
        "rollup_rows": destination.rollup_rows,
    }
    if include_host_detail:
        payload["host_ids"] = list(destination.device_ids)
    return payload


def _serialize_local_peer(peer: FirewallaLocalPeer) -> JsonObjectType:
    """Serialize one LAN peer, which is counted in connections."""
    return {
        "peer_id": peer.peer_id,
        "connection_count": peer.connection_count,
        "rollup_rows": peer.rollup_rows,
    }


def _serialize_flow_member(member: FirewallaFlowMember) -> JsonObjectType:
    """Serialize one ranked member of a group or user report."""
    return {
        "host_id": member.device_id,
        "host_name": member.device_name,
        "host_ip": member.device_ip,
        "download_bytes": member.download_bytes,
        "upload_bytes": member.upload_bytes,
        "total_bytes": member.total_bytes,
        "connection_count": member.connection_count,
        "dns_count": member.dns_count,
        "blocked_dns_count": member.blocked_dns_count,
        "blocked_ip_count": member.blocked_ip_count,
        "denied_ip_count": member.denied_ip_count,
        "blocked_total": member.blocked_total,
        "ntp_count": member.ntp_count,
        "local_download_bytes": member.local_download_bytes,
        "local_upload_bytes": member.local_upload_bytes,
    }


def _resolved_names(
    ids: tuple[str, ...], names: Mapping[str, str]
) -> list[JsonValueType]:
    """Return the display names for a record's id list, omitting unknown ids."""
    return [names[value] for value in ids if value in names]


def _serialize_flow_record(
    record: FirewallaFlowRecord,
    *,
    rule_names: Mapping[int, str],
    network_names: Mapping[str, str],
    membership_names: Mapping[str, str],
    include_host_detail: bool,
) -> JsonObjectType:
    """Serialize one flow record, resolving the ids it references to names.

    ``host_id`` and ``host_ip`` identify the host a flow belongs to and follow
    the ``host_detail`` include. Everything the *destination* is -- hostname,
    address, port -- is the record's subject and is not gated.
    """
    payload: JsonObjectType = {
        "occurred_at_timestamp": record.timestamp,
        "occurred_at": iso_instant(record.timestamp),
        "is_blocked": record.is_blocked,
        "block_type": record.block_type,
        "blocked_by_rule_id": record.blocked_by_rule_id,
        "rule_name": (
            rule_names.get(record.blocked_by_rule_id)
            if record.blocked_by_rule_id is not None
            else None
        ),
        "destination": record.destination,
        "destination_kind": record.destination_kind,
        "destination_ip": record.destination_ip,
        "destination_mac": record.destination_mac,
        "port": record.port,
        "host_port": record.device_port,
        "protocol": record.protocol,
        "download_bytes": record.download_bytes,
        "upload_bytes": record.upload_bytes,
        "duration_seconds": record.duration_seconds,
        "event_count": record.event_count,
        "app": record.app,
        "category": record.category,
        "region": record.region,
        "apid": record.apid,
        "network_name": (
            network_names.get(record.network_id)
            if record.network_id is not None
            else None
        ),
        "remote_network_name": (
            network_names.get(record.remote_network_id)
            if record.remote_network_id is not None
            else None
        ),
        "group_names": _resolved_names(record.tags, membership_names),
        "user_names": _resolved_names(record.user_tags, membership_names),
    }
    if include_host_detail:
        payload["host_id"] = record.device_id
        payload["host_ip"] = record.device_ip
    return payload


def _serialize_flow_record_view(
    record_view: FirewallaFlowRecordView,
    *,
    detail: str,
    time_basis: FirewallaReportTimeBasis,
    include_host_detail: bool,
) -> JsonObjectType:
    """Serialize one record family, with its own reverse-walk time basis.

    Each family carries its own ``time_basis`` because a record read is a reverse
    walk from an instant rather than a windowed aggregate, so the report's
    top-level window would describe it wrongly. ``truncated`` is repeated here as
    well as in the basis ``is_partial`` so a consumer reading either sees it.
    """
    return {
        "detail": detail,
        "time_basis": _serialize_report_time_basis(time_basis),
        "rows_returned": record_view.rows_returned,
        "rows_available": record_view.rows_available,
        "blocked_count": record_view.blocked_count,
        "unattributed_blocks": record_view.unattributed_blocks,
        "pages_fetched": record_view.pages_fetched,
        "records_dropped_as_duplicates": record_view.records_dropped_as_duplicates,
        "truncated": record_view.truncated,
        "next_cursor": record_view.next_cursor,
        "records": [
            _serialize_flow_record(
                record,
                rule_names=record_view.rule_names,
                network_names=record_view.network_names,
                membership_names=record_view.membership_names,
                include_host_detail=include_host_detail,
            )
            for record in record_view.records
        ],
    }


def _serialize_flow_report(
    entry: FirewallaConfigEntry,
    *,
    view: FirewallaFlowReportView,
    target: FirewallaFlowReportTarget,
    selection: SelectorSelection,
    detail: str,
    window_hours: int,
    record_count: int,
    fetch_all_records: bool,
    requested_include: tuple[str, ...],
    refresh_requested: bool,
    requested_at: int,
    time_zone: tzinfo,
    time_zone_name: str,
) -> JsonObjectType:
    """Serialize one flow report in the shared report envelope.

    The identity gate lives here rather than in the aggregation: the summary model
    carries every field unconditionally, so what a response omits is exactly what
    this function chose to omit. Building the gate into the aggregation would make
    a report unauditable -- there would be no way to tell a withheld value from one
    the box never returned.
    """
    summary = view.summary
    # A host target names nothing the caller did not itself name, so it needs no
    # flag: this is a property of the data, not a special case for one scope.
    include_host_detail = (
        FLOW_REPORT_INCLUDE_HOST_DETAIL in requested_include
        or view.target_type == _USAGE_HISTORY_REQUEST_SCOPE_HOST
    )
    resolved_field = selection.field

    warnings: list[FirewallaReportWarning] = []
    unavailable_sections: list[str] = []
    sections: dict[str, JsonValueType] = {}

    if summary is None:
        unavailable_sections.append("summary")
        warnings.append(
            FirewallaReportWarning(
                code="flow_summary_unavailable",
                message=(
                    "The box did not return a flow rollup for this target, so the "
                    "report carries no totals or destinations."
                ),
            )
        )
    else:
        sections["totals"] = _serialize_flow_totals(summary.totals)
        sections["top_download"] = [
            _serialize_flow_destination(
                destination, include_host_detail=include_host_detail
            )
            for destination in summary.top_download
        ]
        sections["top_upload"] = [
            _serialize_flow_destination(
                destination, include_host_detail=include_host_detail
            )
            for destination in summary.top_upload
        ]
        sections["blocked"] = [
            _serialize_blocked_destination(
                destination, include_host_detail=include_host_detail
            )
            for destination in summary.blocked
        ]
        sections["local_peers"] = [
            _serialize_local_peer(peer) for peer in summary.local_peers
        ]
        sections["rollup_families"] = dict(summary.family_row_counts)
        if summary.top_members and include_host_detail:
            sections["member_ranking"] = [
                _serialize_flow_member(member) for member in summary.top_members
            ]
        elif not summary.top_members:
            # An empty member list on a tag request cannot be told apart from a
            # host request, where member ranking does not apply at all. Reporting
            # the section as empty would state "this group has no members", so it
            # is reported as unavailable instead -- and it is not a withheld
            # section, because when there are members to rank they are returned.
            unavailable_sections.append("member_ranking")

    if detail == DETAIL_FULL:
        for section, record_view in (
            ("blocked_records", view.blocked_records),
            ("flow_records", view.flow_records),
        ):
            if record_view is None:
                unavailable_sections.append(section)
                warnings.append(
                    FirewallaReportWarning(
                        code="flow_records_unavailable",
                        message=(
                            f"The box did not return {section.replace('_', ' ')} "
                            "for this target."
                        ),
                    )
                )
                continue
            sections[section] = _serialize_flow_record_view(
                record_view,
                detail=detail,
                time_basis=FirewallaReportTimeBasis(
                    kind="flow_log",
                    label="Reverse walk of the record log from the request instant",
                    anchor_timestamp=requested_at,
                    is_partial=record_view.truncated,
                    boundary_source="request",
                    time_zone=time_zone_name,
                ),
                include_host_detail=include_host_detail,
            )

    time_basis = (
        FirewallaReportTimeBasis(
            kind="window",
            label="Windowed flow rollup, as served by the box",
            begin_timestamp=summary.window.begin_timestamp,
            end_timestamp=summary.window.end_timestamp,
            is_partial=summary.window.is_clamped,
            boundary_source="flow_rollup",
            time_zone=time_zone_name,
        )
        if summary is not None
        else FirewallaReportTimeBasis(
            kind="flow_log",
            label="Reverse walk of the record log from the request instant",
            anchor_timestamp=requested_at,
            boundary_source="request",
            time_zone=time_zone_name,
        )
    )

    summary_payload: JsonObjectType = {
        "window": (
            _serialize_flow_window(summary.window) if summary is not None else None
        ),
        "totals": (
            _serialize_flow_totals(summary.totals) if summary is not None else None
        ),
        "rollup_rows": summary.rollup_rows if summary is not None else None,
        "top_download_count": len(summary.top_download) if summary is not None else 0,
        "top_upload_count": len(summary.top_upload) if summary is not None else 0,
        "blocked_destination_count": len(summary.blocked) if summary is not None else 0,
        "local_peer_count": len(summary.local_peers) if summary is not None else 0,
        # None rather than 0 when the ranking was not returned, so a withheld
        # count is not read as a target with no members.
        "member_count": (
            len(summary.top_members)
            if summary is not None and include_host_detail
            else None
        ),
        "includes_records": detail == DETAIL_FULL,
    }

    return {
        "target": _serialize_report_target(
            FirewallaReportTarget(
                # The caller-facing identity, in the caller's own vocabulary, so a
                # user is named by its user id exactly as the watched-user
                # entities and `get_time_usage` do. The kind is the resolved
                # scope's own, already in the machine vocabulary.
                kind=target.kind,
                id=target.identity_id,
                name=target.identity_name,
            )
        ),
        "query": {
            # Which selector field the caller actually wrote, so a caller who asked
            # by name and got a MAC back can read which of their inputs was used.
            # The kind is not repeated here: `target.kind` states it.
            "resolved_field": resolved_field,
            # What the flow queries were actually asked. Present always, including
            # when it matches the identity, so the shape does not change with the
            # scope kind and a caller can rely on reading it.
            "resolved_type": target.request_type,
            "resolved_target": target.request_target,
            "identity_remapped": target.is_identity_remapped,
            "detail": detail,
            "include": list(requested_include),
            "window_hours": window_hours,
            "record_count": record_count,
            "fetch_all_records": fetch_all_records,
            "time_zone": time_zone_name,
            "refresh": refresh_requested,
        },
        "time_basis": _serialize_report_time_basis(time_basis, time_zone=time_zone),
        "summary": summary_payload,
        "sections": sections,
        "metadata": _serialize_report_metadata(
            applied={
                "detail": detail,
                "include": list(requested_include),
                # Reported separately from `include` because it is true for a
                # host target whether or not the flag was passed. A caller who
                # sees no member ranking on a group report can read this to learn
                # that the include is what widens it -- the gate is a default, not
                # a limit on what can be retrieved, and not an access control: the
                # service is non-admin, so any caller who can reach it can ask.
                "host_detail": include_host_detail,
            },
            warnings=tuple(warnings),
            unavailable_sections=tuple(unavailable_sections),
            provenance=(
                FirewallaReportProvenance(
                    section="summary",
                    source="direct",
                    source_field=f"item={view.target_type}",
                    note=(
                        "Totals, ranked destinations, the blocked breakdown and the "
                        "member ranking all come from one windowed rollup request"
                    ),
                ),
                FirewallaReportProvenance(
                    section="records",
                    source="direct",
                    source_field="item=flows, item=auditLogs",
                    note=(
                        "Blocked records come from item=auditLogs and regular records "
                        "from item=flows, discriminated on the record's own ltype"
                    ),
                ),
            ),
        ),
    }


def _serialize_network_config(
    entry: FirewallaConfigEntry,
    *,
    view: FirewallaNetworkSegmentView,
    network: FirewallaNetwork,
    refresh_requested: bool,
    applied_include: tuple[str, ...] = (),
) -> JsonObjectType:
    """Serialize the configuration-oriented `get_network_config` payload.

    Host rows are identity-bearing (MAC, hostname, IP, reservation), so they are
    omitted unless explicitly requested, and the section is absent rather than
    present-and-empty when it is not.
    """
    include_hosts = "hosts" in applied_include
    host_details = _build_network_host_detail_rows(entry, view) if include_hosts else []
    dhcp_config = _build_network_dhcp_config(entry, interface_name=view.interface_name)
    return {
        "refreshed": refresh_requested,
        "target": _serialize_report_target(
            FirewallaReportTarget(
                kind=TARGET_KIND_NETWORK,
                network_kind=network.kind.value,
                id=view.target.uuid,
                name=view.target.name,
            )
        ),
        "query": {"refresh": refresh_requested},
        "time_basis": _serialize_report_time_basis(
            FirewallaReportTimeBasis(
                kind="snapshot",
                label="Current network segment configuration snapshot",
                boundary_source="runtime_snapshot",
            )
        ),
        "summary": {
            # Stable regardless of `include`: the network's host count from the
            # host inventory, never the size of the optionally-returned row set.
            # `returned_host_count` reports that row set when it is asked for,
            # since the segment view can return fewer rows than the inventory
            # counts.
            "host_count": network.device_host_count,
            "returned_host_count": len(host_details) if include_hosts else None,
            "has_dhcp_config": dhcp_config is not None,
            "has_ipv4_addressing": bool(view.ipv4_addresses or view.ipv4_subnets),
            "has_ipv6_addressing": bool(view.ipv6_addresses or view.ipv6_subnets),
        },
        **_network_config_sections(
            view,
            network=network,
            dhcp_config=dhcp_config,
            host_details=host_details,
            include_hosts=include_hosts,
        ),
        "metadata": _serialize_report_metadata(
            applied={
                "refresh": refresh_requested,
                "include": list(applied_include),
            },
            provenance=(
                FirewallaReportProvenance(
                    section="configuration",
                    source="direct",
                    source_field="networkInterface",
                    note="Interface state comes from the direct network view",
                ),
                FirewallaReportProvenance(
                    section="addressing",
                    source="direct",
                    source_field="networkInterface",
                    note="Addressing fields come from the direct network view",
                ),
                FirewallaReportProvenance(
                    section="dns",
                    source="direct",
                    source_field="networkInterface",
                    note="DNS fields come from the direct network view",
                ),
                FirewallaReportProvenance(
                    section="dhcp",
                    source="derived",
                    source_field="logic.dhcpRange",
                    note=(
                        "DHCP settings are derived from the runtime snapshot for "
                        "the matching interface"
                    ),
                ),
                *(
                    (
                        FirewallaReportProvenance(
                            section="hosts",
                            source="derived",
                            source_field="hostManager",
                            note="Host rows are derived from runtime host inventory",
                        ),
                    )
                    if include_hosts
                    else ()
                ),
                FirewallaReportProvenance(
                    section="usage",
                    source="manager",
                    source_field="item=intf",
                    note=(
                        "Windowed usage comes from the cached per-network "
                        "usage summary; WAN windowed usage is not available"
                    ),
                ),
            ),
        ),
    }


def _network_config_sections(
    view: FirewallaNetworkSegmentView,
    *,
    network: FirewallaNetwork,
    dhcp_config: FirewallaNetworkDhcpConfig | None,
    host_details: Sequence[FirewallaNetworkHostDetail],
    include_hosts: bool,
) -> JsonObjectType:
    """Build the section payload for one configuration-oriented report.

    The `hosts` section is present only when explicitly included, and never as an
    empty placeholder, so its absence is unambiguous.
    """
    sections: dict[str, object] = {
        "configuration": {
            # `network_kind` is the box's coarse type and carries the same name
            # `target` uses for it, so one response does not call one concept two
            # things. It is lossy: see `interface_category` in the overview for
            # the specific transport.
            "network_kind": network.kind.value,
            "interface_name": view.interface_name,
            "interface_category": network.interface_category,
            "interface_type": view.interface_type,
            "vlan_id": network.vlan_id,
            "ports": list(network.ports),
            "enabled": network.enabled,
            "mdns_relay": network.mdns_relay,
            "ssdp_relay": network.ssdp_relay,
            "block_icmp": network.block_icmp,
            "monitoring": view.monitoring,
            "active": view.active,
            "ready": view.ready,
            "pending_test": view.pending_test,
            "policy": cast(JsonObjectType | None, view.policy),
        },
        "usage": serialize_usage_summary(network.usage),
        "addressing": {
            "gateway": view.gateway,
            "gateway6": view.gateway6,
            "route_id": view.route_id,
            "ipv4_addresses": list(view.ipv4_addresses),
            "ipv4_subnets": list(view.ipv4_subnets),
            "ipv6_addresses": list(view.ipv6_addresses),
            "ipv6_subnets": list(view.ipv6_subnets),
            "route4_subnets": list(view.route4_subnets),
            "route6_subnets": list(view.route6_subnets),
        },
        "dns": {
            "servers": list(view.dns_servers),
            "servers6": list(view.dns6_servers),
            "original_servers": list(view.original_dns_servers),
            "original_servers6": list(view.original_dns6_servers),
        },
        "dhcp": _serialize_network_dhcp_config(dhcp_config),
    }
    if include_hosts:
        sections["hosts"] = {
            "count": len(host_details),
            "items": [
                _serialize_network_host_detail(host_detail)
                for host_detail in host_details
            ],
        }
    return cast(JsonObjectType, {"sections": sections})


def _serialize_network_usage(
    entry: FirewallaConfigEntry,
    *,
    view: FirewallaNetworkSegmentView,
    network: FirewallaNetwork,
    refresh_requested: bool,
    window: str,
    top_n: int,
    requested_include: tuple[str, ...],
    applied_include: tuple[str, ...],
    time_zone: tzinfo,
    time_zone_name: str,
) -> JsonObjectType:
    """Serialize the usage-oriented `get_network_usage` payload."""
    source, label, series_list = _resolve_network_usage_window(
        view,
        window=window,
    )
    include_series = "series" in applied_include
    device_rows = view.activity_hosts or tuple(
        host for host in view.hosts if _network_host_has_activity(host)
    )
    serialized_top_download_hosts: list[JsonValueType] = [
        _serialize_network_host_ranking(host)
        for host in view.top_download_hosts[:top_n]
    ]
    serialized_top_upload_hosts: list[JsonValueType] = [
        _serialize_network_host_ranking(host) for host in view.top_upload_hosts[:top_n]
    ]
    serialized_devices: list[JsonValueType] = [
        _serialize_network_host_totals(host) for host in device_rows
    ]
    serialized_apps: list[JsonValueType] = [
        _serialize_network_usage_bucket(bucket, time_zone=time_zone)
        for bucket in view.top_apps[:top_n]
    ]
    serialized_categories: list[JsonValueType] = [
        _serialize_network_usage_bucket(bucket, time_zone=time_zone)
        for bucket in view.top_categories[:top_n]
    ]
    window_download_total, window_upload_total = _calculate_window_transfer_totals(
        series_list
    )
    derived_download_total = sum(host.download_bytes or 0 for host in device_rows)
    derived_upload_total = sum(host.upload_bytes or 0 for host in device_rows)
    activity_section = _serialize_network_time_window(
        series_list=series_list,
        source=source,
        label=label,
        include_samples=False,
        time_zone=time_zone,
    )
    sections: JsonObjectType = {
        "hosts": {
            "count": len(serialized_devices),
            "items": serialized_devices,
        },
        "rankings": {
            "top_download_hosts": serialized_top_download_hosts,
            "top_upload_hosts": serialized_top_upload_hosts,
        },
        "activity": activity_section,
    }
    provenance_items: list[FirewallaReportProvenance] = [
        FirewallaReportProvenance(
            section="rankings",
            source="direct",
            source_field="flows",
            note=(
                "Top upload and download rankings come from the direct flow "
                "ranking payload"
            ),
        ),
        FirewallaReportProvenance(
            section="activity",
            source="direct",
            source_field=source,
            note=(
                "Selected activity window metrics come from the direct "
                "network interface payload"
            ),
        ),
    ]
    if serialized_devices:
        if view.activity_hosts:
            provenance_items.append(
                FirewallaReportProvenance(
                    section="hosts",
                    source="derived",
                    source_field=(
                        "flows.appDetails|flows.recent|flows.download|flows.upload"
                    ),
                    note=(
                        "Per-host activity is derived from richer flow "
                        "families when raw host counters are sparse"
                    ),
                )
            )
        else:
            provenance_items.append(
                FirewallaReportProvenance(
                    section="hosts",
                    source="direct",
                    source_field="hosts",
                    note=(
                        "Per-host totals come from the direct network interface payload"
                    ),
                )
            )
    if serialized_apps:
        sections["apps"] = {
            "count": len(serialized_apps),
            "items": serialized_apps,
        }
        provenance_items.append(
            FirewallaReportProvenance(
                section="apps",
                source="derived",
                source_field="flows.appDetails",
                note="Top apps are aggregated from classified flow activity",
            )
        )
    if serialized_categories:
        sections["categories"] = {
            "count": len(serialized_categories),
            "items": serialized_categories,
        }
        provenance_items.append(
            FirewallaReportProvenance(
                section="categories",
                source="derived",
                source_field="flows.categoryDetails",
                note="Top categories are aggregated from classified flow activity",
            )
        )
    if include_series:
        sections["series"] = _serialize_network_time_window(
            series_list=series_list,
            source=source,
            label=label,
            include_samples=True,
            time_zone=time_zone,
        )
        provenance_items.append(
            FirewallaReportProvenance(
                section="series",
                source="direct",
                source_field=source,
                note=(
                    "Series samples expose the raw points for the selected "
                    "activity window"
                ),
            )
        )

    # An empty ranking has two very different causes: no host transferred
    # anything, or the box did not return the ranking families at all. The second
    # is what a bare `item=intf` produces, and without a warning the empty list
    # reads as the first. The families are reported alongside so a caller can see
    # what the payload actually carried.
    families = view.flow_families
    ranking_families_present = view.has_ranking_families
    warnings: list[FirewallaReportWarning] = []
    if families and not ranking_families_present and not serialized_top_download_hosts:
        warnings.append(
            FirewallaReportWarning(
                code="ranking_families_unavailable",
                message=(
                    "The box did not return the per-host ranking families for "
                    "this network, so the top talker lists are empty because "
                    "nothing was measured, not because nothing was transferred. "
                    f"Families returned: {', '.join(families)}."
                ),
            )
        )

    return {
        "refreshed": refresh_requested,
        "target": _serialize_report_target(
            FirewallaReportTarget(
                kind=TARGET_KIND_NETWORK,
                network_kind=network.kind.value,
                id=view.target.uuid,
                name=view.target.name,
            )
        ),
        "query": {
            "refresh": refresh_requested,
            "window": window,
            "top_n": top_n,
            "include": list(requested_include),
            "time_zone": time_zone_name,
        },
        "time_basis": _serialize_report_time_basis(
            _build_network_usage_time_basis(
                series_list=series_list,
                source=source,
                label=label,
                time_zone_name=time_zone_name,
            ),
            time_zone=time_zone,
        ),
        "summary": {
            "host_count": len(serialized_devices),
            "known_host_count": len(view.hosts),
            "active_host_count": len(serialized_devices),
            "metric_count": len(series_list),
            "sample_count": sum(len(series.samples) for series in series_list),
            "top_download_count": len(serialized_top_download_hosts),
            "top_upload_count": len(serialized_top_upload_hosts),
            "app_count": len(view.top_apps),
            "category_count": len(view.top_categories),
            "total_download_bytes": (
                window_download_total
                if window_download_total not in (None, 0)
                else derived_download_total
            ),
            "total_upload_bytes": (
                window_upload_total
                if window_upload_total not in (None, 0)
                else derived_upload_total
            ),
            "includes_series": include_series,
            "flow_families": list(families),
        },
        "sections": sections,
        "metadata": _serialize_report_metadata(
            applied={
                "window": window,
                "top_n": top_n,
                "include": list(applied_include),
                "time_zone": time_zone_name,
            },
            warnings=tuple(warnings),
            provenance=tuple(provenance_items),
        ),
    }


def _serialize_wan_event_failure(
    failure: FirewallaWanEventFailure,
) -> JsonObjectType:
    """Serialize one normalized WAN event failure."""
    return {"type": failure.type, "target": failure.target}


def _serialize_wan_event_status(
    status: FirewallaWanEventStatus,
) -> JsonObjectType:
    """Serialize one normalized WAN event status."""
    return {
        "interface_key": status.interface_key,
        "wan_uuid": status.wan_uuid,
        "wan_name": status.wan_name,
        "active": status.active,
        "ready": status.ready,
        "ip4_addresses": list(status.ip4_addresses),
        "seq": status.seq,
    }


def _serialize_wan_event(event: FirewallaWanEvent) -> JsonObjectType:
    """Serialize one normalized WAN event for service responses."""
    return {
        "family": event.family,
        "event_type": event.event_type,
        "occurred_at_timestamp": event.timestamp,
        "occurred_at": iso_instant(event.timestamp),
        "value": event.value,
        "previous_value": event.previous_value,
        "ok_value": event.ok_value,
        "state_key": event.state_key,
        "wan_uuid": event.wan_uuid,
        "wan_name": event.wan_name,
        "active": event.active,
        "ready": event.ready,
        "changed_interface": event.changed_interface,
        "primary_interface": event.primary_interface,
        "wan_type": event.wan_type,
        "wan_switched": event.wan_switched,
        "target": event.target,
        "name_server": event.name_server,
        "dns_test_domain": event.dns_test_domain,
        "wan_interface_address": event.wan_interface_address,
        "measurement_kind": event.measurement_kind,
        "measurement_value": event.measurement_value,
        "threshold_value": event.threshold_value,
        "failures": [
            _serialize_wan_event_failure(failure) for failure in event.failures
        ],
        "wan_statuses": [
            _serialize_wan_event_status(status) for status in event.wan_statuses
        ],
    }


def _format_wan_choices(available_wans: tuple[FirewallaWanInterface, ...]) -> str:
    """Return the selectable WANs as ``name (interface)`` pairs."""
    return (
        ", ".join(
            f"{wan.name} ({wan.interface_name})" if wan.interface_name else wan.name
            for wan in available_wans
        )
        or _NO_WAN_CHOICES
    )


def _resolve_requested_wan(
    entry: FirewallaConfigEntry,
    *,
    wan_uuid: str | None,
    wan_name: str | None,
    required: bool,
) -> FirewallaWanInterface | None:
    """Resolve one optional or required WAN selector against runtime metadata."""
    if wan_uuid and wan_name:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_SPEED_TEST_WAN_SELECTOR_CONFLICT,
        )

    available_wans = entry.runtime_data.integration_manager.get_available_wans()

    if wan_uuid:
        if resolved_wan := next(
            (wan for wan in available_wans if wan.uuid == wan_uuid),
            None,
        ):
            return resolved_wan
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_SPEED_TEST_WAN_NOT_FOUND,
            translation_placeholders={
                TRANS_PLACEHOLDER_WAN_SELECTOR: wan_uuid,
                TRANS_PLACEHOLDER_WAN_CHOICES: _format_wan_choices(available_wans),
            },
        )

    if wan_name:
        # A user names a WAN either by its label or by the interface the box
        # shows (``pppoe0``), and the two must not count as two candidates.
        wans_by_uuid = {wan.uuid: wan for wan in available_wans}
        matching_uuids = match_names(
            wan_name,
            ((wan.uuid, (wan.name, wan.interface_name)) for wan in available_wans),
        )
        if not matching_uuids:
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_SPEED_TEST_WAN_NOT_FOUND,
                translation_placeholders={
                    TRANS_PLACEHOLDER_WAN_SELECTOR: wan_name,
                    TRANS_PLACEHOLDER_WAN_CHOICES: _format_wan_choices(available_wans),
                },
            )
        matching_wans = tuple(wans_by_uuid[wan_id] for wan_id in matching_uuids)
        if len(matching_wans) > 1:
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_SPEED_TEST_WAN_NAME_AMBIGUOUS,
                translation_placeholders={
                    TRANS_PLACEHOLDER_WAN_SELECTOR: wan_name,
                    TRANS_PLACEHOLDER_WAN_CHOICES: _format_wan_choices(matching_wans),
                },
            )
        return matching_wans[0]

    if required:
        if len(available_wans) == 1:
            return available_wans[0]
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_SPEED_TEST_WAN_REQUIRED,
            translation_placeholders={
                TRANS_PLACEHOLDER_WAN_CHOICES: _format_wan_choices(available_wans),
            },
        )

    return None


def _resolve_requested_network(
    entry: FirewallaConfigEntry,
    *,
    network_uuid: str | None,
    network_name: str | None,
) -> FirewallaNetworkSegment | None:
    """Resolve one optional network selector against runtime metadata."""
    if network_uuid and network_name:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_NETWORK_SELECTOR_CONFLICT,
        )

    available_networks = entry.runtime_data.integration_manager.get_available_networks()

    if network_uuid:
        if resolved_network := next(
            (network for network in available_networks if network.uuid == network_uuid),
            None,
        ):
            return resolved_network
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_NETWORK_NOT_FOUND,
            translation_placeholders={TRANS_PLACEHOLDER_NETWORK_UUID: network_uuid},
        )

    if network_name:
        matching_networks = [
            network
            for network in available_networks
            if network.name.casefold() == network_name.casefold()
        ]
        if not matching_networks:
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_NETWORK_NOT_FOUND,
                translation_placeholders={TRANS_PLACEHOLDER_NETWORK_NAME: network_name},
            )
        if len(matching_networks) > 1:
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_NETWORK_NAME_AMBIGUOUS,
                translation_placeholders={TRANS_PLACEHOLDER_NETWORK_NAME: network_name},
            )
        return matching_networks[0]

    return None


def _select_report_scope(call: ServiceCall) -> SelectorSelection:
    """Return the one scope a report call selected, or raise.

    Both report services select a scope the same way, so they enforce the same rule
    and raise the same keys: exactly one selector field, never two and never none.
    That is one sentence for the caller to learn, wherever they meet it, rather than
    the per-service conflict messages this replaces.
    """
    selection = select_scope(call.data, fields=REPORT_SCOPE_SELECTOR_FIELDS)
    if selection.is_selected:
        return selection
    if selection.supplied:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_SELECTOR_CONFLICT,
            translation_placeholders={
                TRANS_PLACEHOLDER_SELECTOR_FIELDS: ", ".join(
                    REPORT_SCOPE_SELECTOR_FIELDS
                )
            },
        )
    raise _service_validation_error(
        translation_key=TRANS_KEY_EXCEPTION_SELECTOR_REQUIRED,
        translation_placeholders={
            TRANS_PLACEHOLDER_SELECTOR_FIELDS: ", ".join(REPORT_SCOPE_SELECTOR_FIELDS)
        },
    )


def _match_scope_selection(
    selection: SelectorSelection,
    candidates: Iterable[tuple[str, Sequence[str | None]]],
    *,
    normalize_identifier: Callable[[str], str | None] | None = None,
) -> SelectorMatch:
    """Match one typed scope selector against ``(identifier, names)`` records.

    An identifier field matches identifiers only, and a label field matches labels
    only. That split is the point of the pair: the single free-text field this
    replaces tried both, so a selector that looked like a group id could resolve
    against a user's *name* and silently return the wrong scope's data.
    """
    assert selection.value is not None
    if selection.is_identified:
        return match_selector(
            selection.value,
            candidates,
            normalize_identifier=normalize_identifier,
        )
    return SelectorMatch(name_matches=match_names(selection.value, candidates))


def _resolve_usage_history_target(
    entry: FirewallaConfigEntry,
    *,
    selection: SelectorSelection,
) -> FirewallaUsageHistoryTarget:
    """Resolve one usage-history target against normalized runtime metadata.

    The matching itself is shared (``utils/selectors.py``); this keeps the
    usage-specific parts -- which name fields count, and the translation keys the
    failure maps to.
    """
    if selection.kind == "host":
        host_manager = entry.runtime_data.host_manager
        choices = host_manager.get_watched_device_choices()
        match = _match_scope_selection(
            selection,
            (
                (host.mac, (host.host_name, choices.get(host.mac)))
                for host in host_manager.get_hosts()
            ),
            normalize_identifier=normalize_mac_address,
        )
        if (mac := match.resolved) is not None and (
            host := host_manager.get_host(mac)
        ) is not None:
            return FirewallaUsageHistoryTarget(
                kind=selection.kind,
                selector_field=selection.field or "",
                target_id=host.mac,
                target_name=host.host_name,
                request_scope_type=_USAGE_HISTORY_REQUEST_SCOPE_HOST,
            )
        raise _usage_history_scope_error(match, selection=selection)

    if selection.kind == "user":
        user_manager = entry.runtime_data.user_manager
        choices = user_manager.get_watched_user_choices()
        match = _match_scope_selection(
            selection,
            (
                (user.user_id, (user.name, choices.get(user.user_id)))
                for user in user_manager.get_users()
            ),
        )
        if (user_id := match.resolved) is not None and (
            user := user_manager.get_user(user_id)
        ) is not None:
            return FirewallaUsageHistoryTarget(
                kind=selection.kind,
                selector_field=selection.field or "",
                target_id=user.user_id,
                target_name=user.name,
                request_scope_type=_USAGE_HISTORY_REQUEST_SCOPE_TAG,
            )
        raise _usage_history_scope_error(match, selection=selection)

    # Group scope. The tag collection holds plain groups and user affiliations
    # together, and a user entry carries the user's own name, so filtering to
    # plain groups is what keeps a group-scoped request from resolving to a
    # user's backing tag and returning that user's usage labelled as a group.
    # Users resolve through the user branch above, not here.
    match = _match_scope_selection(
        selection,
        (
            (group.group_id, (group.name,))
            for group in entry.runtime_data.integration_manager.get_groups()
            if group.kind == MEMBERSHIP_KIND_GROUP
        ),
    )
    if (group_id := match.resolved) is None:
        raise _usage_history_scope_error(match, selection=selection)
    for group in entry.runtime_data.integration_manager.get_groups():
        if group.group_id == group_id:
            return FirewallaUsageHistoryTarget(
                kind=selection.kind or "",
                selector_field=selection.field or "",
                target_id=group.group_id,
                target_name=group.name,
                request_scope_type=_USAGE_HISTORY_REQUEST_SCOPE_TAG,
            )
    raise _usage_history_scope_error(match, selection=selection)


def _usage_history_scope_error(
    match: SelectorMatch,
    *,
    selection: SelectorSelection,
) -> ServiceValidationError:
    """Build the usage-report error for a selector that did not resolve."""
    return _service_validation_error(
        translation_key=(
            TRANS_KEY_EXCEPTION_TIME_USAGE_SCOPE_AMBIGUOUS
            if match.is_ambiguous
            else TRANS_KEY_EXCEPTION_TIME_USAGE_SCOPE_NOT_FOUND
        ),
        translation_placeholders={
            TRANS_PLACEHOLDER_SCOPE_KIND: selection.kind or "",
            TRANS_PLACEHOLDER_SCOPE_TARGET: selection.value or "",
        },
    )


def _resolve_flow_report_target(
    entry: FirewallaConfigEntry,
    *,
    selection: SelectorSelection,
) -> FirewallaFlowReportTarget:
    """Resolve one flow-report scope to its identity **and** its protocol target.

    The two are not always the same, and conflating them is what made this service
    the only surface in the integration to publish a user by anything other than
    its user id. The contract every other surface follows -- the watched-user
    entities, and ``get_time_usage``'s ``target_id`` -- is that a user is
    identified by its user id, with the affiliated backing tag treated as an
    association. So the identity returned here is the caller's, and the protocol
    target is carried separately.

    **A user's protocol target is its affiliated tag, and that is measured**: of 10
    users on the dev box, 8 returned 398-578 rollup rows for the affiliated tag
    and **zero** for the user id, while ``item=appTimeUsage`` returned
    byte-identical payloads for both. Sending the user id here would have shipped a
    selector that silently returns an empty report.

    A user is therefore matched on its user id, its name, **and** its affiliated
    tag. Accepting the tag is not a convenience: it is what the response reports as
    the resolved target, so without it a caller echoing an id this service handed
    out would get a not-found error.
    """
    if selection.kind == "host":
        host_manager = entry.runtime_data.host_manager
        choices = host_manager.get_watched_device_choices()
        match = _match_scope_selection(
            selection,
            (
                (host.mac, (host.host_name, choices.get(host.mac)))
                for host in host_manager.get_hosts()
            ),
            normalize_identifier=normalize_mac_address,
        )
        if (mac := match.resolved) is not None and (
            host := host_manager.get_host(mac)
        ) is not None:
            # A host's identity and its protocol target are the same MAC; only a
            # user is remapped, so the asymmetry stays visible here.
            return FirewallaFlowReportTarget(
                kind=selection.kind,
                identity_id=host.mac,
                identity_name=host.host_name,
                request_type=_USAGE_HISTORY_REQUEST_SCOPE_HOST,
                request_target=host.mac,
            )
        raise _flow_report_scope_error(match, selection=selection)

    if selection.kind == "user":
        # Read from the tag collection rather than the user manager: a user entry
        # carries both ids, and the affiliation is the whole reason a user needs a
        # remapped protocol target. `FirewallaWatchedUser` exposes only the
        # affiliated *name*, so it cannot answer what tag to send.
        choices = entry.runtime_data.user_manager.get_watched_user_choices()
        user_candidates: list[tuple[str, tuple[str | None, ...]]] = [
            (
                user_id,
                # The affiliated tag rides along in the name list because a caller
                # may echo the resolved target this service reported. It is an
                # identifier, not a label, and the collection keeps tag ids and
                # user ids in separate fields, so matching it stays exact.
                (group.name, choices.get(user_id), group.group_id),
            )
            for group in entry.runtime_data.integration_manager.get_groups()
            if group.kind == MEMBERSHIP_KIND_USER
            and (user_id := group.user_id) is not None
        ]
        match = _match_scope_selection(selection, user_candidates)
        if (user_id := match.resolved) is None:
            raise _flow_report_scope_error(match, selection=selection)
        for group in entry.runtime_data.integration_manager.get_groups():
            if group.kind == MEMBERSHIP_KIND_USER and group.user_id == user_id:
                return FirewallaFlowReportTarget(
                    kind=selection.kind,
                    identity_id=user_id,
                    identity_name=group.name,
                    request_type=_USAGE_HISTORY_REQUEST_SCOPE_TAG,
                    request_target=group.group_id,
                )
        raise _flow_report_scope_error(match, selection=selection)

    # Group scope. Filtered to plain groups for the same reason the usage resolver
    # is: the tag collection holds user affiliations too, and a user entry carries
    # the user's own name, so resolving a group request to a user's backing tag
    # would return that user's traffic labelled as a group.
    match = _match_scope_selection(
        selection,
        (
            (group.group_id, (group.name,))
            for group in entry.runtime_data.integration_manager.get_groups()
            if group.kind == MEMBERSHIP_KIND_GROUP
        ),
    )
    if (group_id := match.resolved) is not None:
        for group in entry.runtime_data.integration_manager.get_groups():
            if group.group_id == group_id:
                return FirewallaFlowReportTarget(
                    kind=selection.kind or "",
                    identity_id=group.group_id,
                    identity_name=group.name,
                    request_type=_USAGE_HISTORY_REQUEST_SCOPE_TAG,
                    request_target=group.group_id,
                )
    raise _flow_report_scope_error(match, selection=selection)


def _flow_report_scope_error(
    match: SelectorMatch,
    *,
    selection: SelectorSelection,
) -> ServiceValidationError:
    """Build the flow-report error for a selector that did not resolve."""
    return _service_validation_error(
        translation_key=(
            TRANS_KEY_EXCEPTION_FLOW_REPORT_SCOPE_AMBIGUOUS
            if match.is_ambiguous
            else TRANS_KEY_EXCEPTION_FLOW_REPORT_SCOPE_NOT_FOUND
        ),
        translation_placeholders={
            TRANS_PLACEHOLDER_SCOPE_KIND: selection.kind or "",
            TRANS_PLACEHOLDER_SCOPE_TARGET: selection.value or "",
        },
    )


async def _async_handle_get_runtime_inventory(call: ServiceCall) -> JsonObjectType:
    """Return the current runtime inventory as markdown and structured data."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    response = (
        await entry.runtime_data.rule_manager.async_get_runtime_inventory_response()
    )
    LOGGER.info("Generated runtime inventory for config entry %s", entry.entry_id)
    return {
        "inventory": cast(JsonObjectType, response["inventory"]),
        "markdown": cast(str, response["markdown"]),
    }


async def _async_handle_get_rules(call: ServiceCall) -> JsonObjectType:
    """Return the live policy rules as a flat, selectable list.

    Defaults to user-visible rules: product-owned DAP and family rules, and
    rules owned by a Firewalla subsystem (the alarm-intel auto-blocks), are
    hidden because including them buries the rules a user manages.
    `include_purpose` and `include_system_managed` opt each set back in.
    Filters are applied server-side so a caller can ask a narrow question
    without pulling the whole rule table.
    """
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    include_purpose = cast(list[str], call.data.get(SERVICE_FIELD_INCLUDE_PURPOSE, []))
    include_system_managed = cast(
        bool, call.data.get(SERVICE_FIELD_INCLUDE_SYSTEM_MANAGED, False)
    )
    live_rules = entry.runtime_data.rule_manager.get_rules()
    evaluations = build_switch_rule_evaluations_for_rules(live_rules)
    rules = [
        rule
        for rule in live_rules
        if _rule_matches_filters(
            rule,
            call.data,
            include_purpose=include_purpose,
            include_system_managed=include_system_managed,
            raw_extras=evaluations[rule.rule_id].raw_extras,
        )
    ]
    return {
        "rules": [_serialize_rule_summary(rule) for rule in rules],
    }


def _rule_matches_filters(
    rule: FirewallaPolicyRule,
    data: Mapping[str, Any],
    *,
    include_purpose: list[str],
    include_system_managed: bool,
    raw_extras: Mapping[str, object],
) -> bool:
    """Return whether one rule passes the default exclusion and every filter."""
    if not is_user_visible_rule(rule, raw_extras):
        opted_in_by_purpose = rule.purpose in include_purpose
        opted_in_by_classification = include_system_managed and is_system_managed_rule(
            raw_extras
        )
        if not (opted_in_by_purpose or opted_in_by_classification):
            return False

    enabled_filter = cast(bool | None, data.get(SERVICE_FIELD_ENABLED))
    if enabled_filter is not None and rule.enabled is not enabled_filter:
        return False

    action_filter = cast(str | None, data.get(SERVICE_FIELD_ACTION))
    if action_filter is not None and rule.action != action_filter:
        return False

    target_type_filter = cast(str | None, data.get(SERVICE_FIELD_TARGET_TYPE))
    if target_type_filter is not None and rule.target_type != target_type_filter:
        return False

    applies_to_filter = cast(str | None, data.get(SERVICE_FIELD_APPLIES_TO))
    if applies_to_filter is not None and applies_to_filter not in rule.applies_to:
        return False

    # A filter rather than a default, because the alarm-created rules are also the
    # ones hidden by `is_user_visible_rule`. Finding one to unblock therefore needs
    # both this filter and `include_system_managed`.
    alarm_id_filter = cast(str | None, data.get(SERVICE_FIELD_ALARM_ID))
    return alarm_id_filter is None or rule.alarm_id == alarm_id_filter


def _build_llm_access_note(mode: str) -> str:
    """Return what the current AI access level does and does not reach.

    Written from the active mode rather than as fixed text: a static "raise
    access for rules and alarms" line is false once the user is in `read_only`
    or above, and would have the assistant tell someone to unlock what they
    already have. It also names the next tier, so the assistant can answer
    "what else could you do?" without guessing.
    """
    if mode == LLM_TOOL_MODE_OFF:
        return (
            "AI tool access is off; no Firewalla tools are registered. The user "
            "can enable it in the integration options."
        )
    if mode == LLM_TOOL_MODE_SUMMARY_ONLY:
        return (
            "This report is intentionally limited to counts, network names, and "
            "performance metrics. For host names and addresses, rules, alarms, "
            "or usage detail, the user must raise Firewalla's AI access level to "
            "Read only in the integration options."
        )
    if mode == LLM_TOOL_MODE_READ_ONLY:
        return (
            "Read-only access. Host names, addresses, rules, alarms, and usage "
            "detail are available. To change anything, the user must raise access "
            "to Read and control; Full additionally allows destructive actions."
        )
    if mode == LLM_TOOL_MODE_READ_AND_CONTROL:
        return (
            "Read and reversible control access. Destructive actions (deleting a "
            "host, rule, or alarm, and bulk archive) are NOT available; the user "
            "must raise access to Full to enable them, and they cannot be undone."
        )
    return (
        "Full access, including destructive actions that cannot be undone. "
        "Confirm with the user before using them."
    )


def _build_network_overview_entries(
    entry: FirewallaConfigEntry,
) -> list[JsonObjectType]:
    """Return one entry per network with its host counts.

    Host counts are computed from the same host inventory and online
    definition the system-status attributes use, so a network's total plus the
    global total can never disagree about the same box.

    ``host_count`` is our own count over the normalized inventory, which is why
    ``online`` and ``offline`` add up to it. It is not the same number as
    ``device_host_count``: that one is counted from the raw payload's
    ``host.intf`` and excludes the Firewalla box itself, because the box is the
    gateway rather than a client on any one network. Both are published so the
    difference is inspectable instead of being hidden behind one name.
    """
    hosts = entry.runtime_data.host_manager.get_hosts()
    basis = entry.runtime_data.host_manager.activity_basis()
    online_macs = {
        host.mac
        for host in hosts
        if is_host_online(
            host,
            reference_activity=basis.reference_at,
            online_window_seconds=basis.window_seconds,
        )
        is True
    }

    entries: list[JsonObjectType] = []
    for network in entry.runtime_data.integration_manager.get_networks():
        # A host carries the box's interface id in `network_uuid`, and for a VPN
        # peer that is the network's interface name (``wg0``, ``awg0``) rather
        # than its uuid. Matching on the uuid alone counted every VPN network as
        # empty, while the peers were listed under it by `get_hosts`.
        network_keys = {network.uuid, network.interface_name}
        network_hosts = [host for host in hosts if host.network_uuid in network_keys]
        online = sum(1 for host in network_hosts if host.mac in online_macs)
        entries.append(
            {
                "uuid": network.uuid,
                "name": network.name,
                "kind": network.kind.value,
                # The specific transport behind `kind`, which is lossy on purpose:
                # three categories map to VPN, two to WAN and two to LAN. Absent
                # when the network came from the WAN-status fallback, which does
                # not say which interface carries it.
                "interface_category": network.interface_category,
                "ipv4_subnets": list(network.ipv4_subnets),
                # Ours, over the normalized inventory, so it reconciles with the two
                # counts below. The box also reports a client-device count for each
                # network, counted from the raw payload's `host.intf` with the
                # Firewalla box itself excluded, so the two are different questions
                # rather than two answers -- which is why converging them onto one
                # published name is a decision for the rename phase, not this one.
                "host_count": len(network_hosts),
                "online": online,
                "offline": len(network_hosts) - online,
            }
        )
    return entries


def _system_wan_routing(entry: FirewallaConfigEntry) -> FirewallaWanRouting | None:
    """Return the box's multi-WAN mode for this entry."""
    system_status = entry.runtime_data.integration_manager.system_status
    return system_status.wan_routing if system_status is not None else None


def _wan_label_resolver(entry: FirewallaConfigEntry) -> Callable[[str], str]:
    """Return a function mapping a WAN interface name to its published label."""
    labels = {
        wan.interface_name: wan.name
        for wan in entry.runtime_data.integration_manager.get_available_wans()
        if wan.interface_name is not None
    }
    return lambda interface_name: labels.get(interface_name, interface_name)


def _serialize_wan_routing(entry: FirewallaConfigEntry) -> JsonObjectType | None:
    """Return the multi-WAN mode with its interfaces as published WAN labels."""
    return cast(
        JsonObjectType | None,
        serialize_wan_routing(
            _system_wan_routing(entry),
            label_for_interface=_wan_label_resolver(entry),
        ),
    )


def _build_wan_overview_entries(
    entry: FirewallaConfigEntry,
) -> list[JsonObjectType]:
    """Return one entry per WAN, with its metrics nested rather than pooled.

    Speed-test and quality records both carry a WAN identity, so nesting them
    here states that identity once and removes any chance of a reader matching
    a record to the wrong WAN. Metrics only — never the public IP or ISP.
    """
    manager = entry.runtime_data.integration_manager
    speed_tests = manager.get_speed_tests(limit=1)
    quality_samples = manager.get_internet_quality_samples(limit=1)
    routing = _system_wan_routing(entry)
    health_by_interface = wan_health_by_interface(
        entry.runtime_data.coordinator.last_init_payload or {}
    )

    entries: list[JsonObjectType] = []
    for network in manager.get_networks():
        if network.kind is not FirewallaNetworkKind.WAN:
            continue

        latest_speed_test = next(
            (test for test in speed_tests if test.wan_uuid == network.uuid), None
        )
        quality = next(
            (sample for sample in quality_samples if sample.wan_uuid == network.uuid),
            None,
        )
        entries.append(
            {
                "uuid": network.uuid,
                "name": network.name,
                "kind": network.kind.value,
                "enabled": network.enabled,
                # The WAN's part in the mode stated above, so a reader does not
                # have to cross-reference the routing block itself.
                "role": wan_role(routing, network.interface_name),
                "in_use": network.active,
                "ready": network.ready,
                "health": cast(
                    JsonValueType,
                    serialize_wan_health(
                        health_by_interface.get(network.interface_name or "")
                    ),
                ),
                "latest_speed_test": (
                    {
                        "tested_at": iso_instant(latest_speed_test.tested_at_timestamp),
                        "download_mbps": latest_speed_test.download_mbps,
                        "upload_mbps": latest_speed_test.upload_mbps,
                        "latency_ms": latest_speed_test.latency_ms,
                        "jitter_ms": latest_speed_test.jitter_ms,
                        "packet_loss_percent": latest_speed_test.packet_loss_percent,
                    }
                    if latest_speed_test is not None
                    else None
                ),
                "internet_quality": (
                    {
                        "sampled_at": iso_instant(quality.timestamp),
                        "ping_latency_ms": quality.ping_latency_ms,
                        "ping_latency_max_ms": quality.ping_latency_max_ms,
                        "ping_latency_median_ms": quality.ping_latency_median_ms,
                        "ping_latency_min_ms": quality.ping_latency_min_ms,
                        "ping_packet_loss_percent": quality.ping_packet_loss_percent,
                    }
                    if quality is not None
                    else None
                ),
            }
        )
    return entries


def _build_rule_overview_counts(entry: FirewallaConfigEntry) -> JsonObjectType:
    """Return the rule counts by ownership and visibility."""
    rules = entry.runtime_data.rule_manager.get_rules()
    evaluations = build_switch_rule_evaluations_for_rules(rules)
    visible = 0
    visible_enabled = 0
    dap = 0
    family = 0
    system_managed = 0
    for rule in rules:
        raw_extras = evaluations[rule.rule_id].raw_extras
        if is_system_managed_rule(raw_extras):
            system_managed += 1
        if rule.purpose == RULE_PURPOSE_DAP:
            dap += 1
        elif rule.purpose == RULE_PURPOSE_FAMILY:
            family += 1
        if is_user_visible_rule(rule, raw_extras):
            visible += 1
            if rule.enabled:
                visible_enabled += 1

    return {
        "total": len(rules),
        "visible": visible,
        "visible_enabled": visible_enabled,
        "dap": dap,
        "family": family,
        "system_managed": system_managed,
    }


async def _async_handle_get_system_overview(call: ServiceCall) -> JsonObjectType:
    """Return the curated system summary.

    Counts, network identities, and performance metrics — never a record
    collection, so the payload cannot grow with the size of the network. The
    group and user identities the other tools need are only included when
    ``include: ["identifiers"]`` is requested; the anonymous tier registers a
    tool that cannot request them, so nothing is filtered at runtime.
    """
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    include = cast(list[str], call.data.get(SERVICE_FIELD_INCLUDE, []))
    include_identifiers = "identifiers" in include

    runtime_data = entry.runtime_data
    system_status = runtime_data.integration_manager.system_status
    system_info = runtime_data.integration_manager.system_info
    snapshot = runtime_data.coordinator.data

    groups = snapshot.groups if snapshot is not None else ()
    users = snapshot.users if snapshot is not None else ()

    # The tag collection holds plain groups and user affiliations together. The
    # `groups` section reports only the plain groups, so its count matches what a
    # caller means by "groups"; the user population has its own section below.
    group_entries = [group for group in groups if group.kind == MEMBERSHIP_KIND_GROUP]

    groups_section: JsonObjectType = {"count": len(group_entries)}
    if include_identifiers:
        groups_section["items"] = cast(
            JsonValueType,
            [
                {"id": group.group_id, "name": group.name, "kind": group.kind}
                for group in group_entries
            ],
        )

    users_section: JsonObjectType = {"count": len(users)}
    if include_identifiers:
        users_section["items"] = cast(
            JsonValueType,
            [
                {
                    "id": user.user_id,
                    "name": user.name,
                    "kind": TARGET_KIND_USER,
                    "affiliated_group_id": user.affiliated_group_id,
                    "affiliated_group_name": user.affiliated_group_name,
                }
                for user in users
            ],
        )

    network_entries = _build_network_overview_entries(entry)
    wan_entries = _build_wan_overview_entries(entry)
    mode = get_llm_tool_mode(entry.options)
    basis = runtime_data.host_manager.activity_basis()
    return {
        "llm_access": {
            "mode": mode,
            "note": _build_llm_access_note(mode),
        },
        # The cross-cutting model, served here so a client that sees only tool
        # results can still obtain it. Every tool description's family block tells
        # an agent to call this tool once for exactly this field, so the pointer is
        # only honest while the field is present. Assist already has the same text
        # as the API prompt, which is why this is the one place both paths carry it
        # identically rather than two texts that can drift.
        "system_model": SYSTEM_MODEL,
        "activity_reference_at": iso_instant(basis.reference_at),
        "activity_reference_at_timestamp": basis.reference_at,
        "online_window_seconds": basis.window_seconds,
        "appliance": {
            "model": system_info.model,
            "software_version": system_info.software_version,
            "firmware_release_type": (
                system_status.firmware_release_type if system_status else None
            ),
            "box_image_codename": (
                system_status.box_image_codename if system_status else None
            ),
            "box_image_version": (
                system_status.box_image_version if system_status else None
            ),
            "cloud_connected": (
                system_status.cloud_connected if system_status else None
            ),
            "booting_complete": (
                system_status.booting_complete if system_status else None
            ),
            "uptime_seconds": system_status.uptime_seconds if system_status else None,
            "timezone_name": system_status.timezone_name if system_status else None,
            "cpu_usage_1m": system_status.cpu_usage_1m if system_status else None,
            "memory_usage_percent": (
                system_status.memory_usage_percent if system_status else None
            ),
            "memory_free_mb": (system_status.memory_free_mb if system_status else None),
            "disk_usage_percent_by_mount": (
                cast(
                    JsonValueType,
                    system_status.disk_usage_percent_by_mount,
                )
                if system_status
                else None
            ),
        },
        "hosts": {
            "total": runtime_data.host_manager.count_total_devices(),
            "online": runtime_data.host_manager.count_online_devices(),
            "offline": runtime_data.host_manager.count_offline_devices(),
        },
        "vpn_hosts": {
            "total": runtime_data.host_manager.count_vpn_total_devices(),
            "online": runtime_data.host_manager.count_vpn_online_devices(),
            "offline": runtime_data.host_manager.count_vpn_offline_devices(),
        },
        "networks": {
            "count": len(network_entries),
            "items": cast(JsonValueType, network_entries),
        },
        "groups": groups_section,
        "users": users_section,
        "rules": _build_rule_overview_counts(entry),
        "alarms": {
            "active": runtime_data.alarm_manager.active_count,
            "archived": runtime_data.alarm_manager.archived_count,
        },
        "wan": {
            "count": len(wan_entries),
            # The mode decides what the rest means — which WAN is primary, whether
            # a share exists — so it is stated before the WANs themselves rather
            # than left for a reader to infer from `wan_ips` having two entries.
            "routing": _serialize_wan_routing(entry),
            "items": cast(JsonValueType, wan_entries),
        },
    }


async def _async_handle_sync_runtime(call: ServiceCall) -> JsonObjectType:
    """Poll the Firewalla box now and report the resulting snapshot time.

    Requests within the coordinator's debounce window are coalesced, so calling
    this alongside other tools still costs at most one box poll. The returned
    timestamp is what a caller can use to confirm the snapshot moved.
    """
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    await _async_refresh_runtime_state(entry)
    updated_at = entry.runtime_data.coordinator.last_runtime_data_updated_at
    return {
        "synced": True,
        "synced_at": (
            datetime.fromtimestamp(updated_at.timestamp(), UTC).isoformat()
            if updated_at is not None
            else None
        ),
        "synced_at_timestamp": (
            updated_at.timestamp() if updated_at is not None else None
        ),
    }


async def _async_handle_create_rule(call: ServiceCall) -> JsonObjectType:
    """Create a policy rule, optionally scoped to an alarm's target.

    Blocking a target from an alarm is ordinary rule creation: the alarm is used
    as the rule source and its id is recorded as a back-reference.
    """
    alarm_id = cast(str | None, call.data.get(SERVICE_FIELD_ALARM_ID))
    # An alarm supplies the scope from the alarm it came from, so a scope selector is
    # required only when the caller is naming one themselves. Selecting before the
    # entry is resolved means a caller mistake is reported without any I/O.
    selection = None if alarm_id is not None else _select_one_scope(call)
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    target_type = cast(str | None, call.data.get(SERVICE_FIELD_TARGET_TYPE))
    target_value = cast(str | None, call.data.get(SERVICE_FIELD_TARGET_VALUE))

    if alarm_id is not None:
        alarm = entry.runtime_data.alarm_manager.get_alarm(alarm_id)
        if alarm is None:
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_ALARM_NOT_FOUND,
            )
        template = FirewallaRuleTemplate.from_alarm(alarm)
        if template is None:
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_ALARM_SELECTOR_REQUIRED,
            )
    else:
        assert selection is not None
        if target_type is None or target_value is None:
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_ALARM_SELECTOR_REQUIRED,
            )
        rule_scope = _rule_scope_from_identity(
            _resolve_scope_identity(entry, selection)
        )
        template = FirewallaRuleTemplate(
            source_rule_id="",
            name=f"block {target_value}",
            action=RULE_ACTION_BLOCK,
            target=target_value,
            target_type=target_type,
            scope=rule_scope.scope,
            tag_refs=rule_scope.tag_refs,
            dnsmasq_only=True if target_type == RULE_TARGET_TYPE_DNS else None,
        )

    try:
        new_rule_id = await entry.runtime_data.rule_manager.async_create_rule(template)
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Failed to create Firewalla rule",
            translation_key=TRANS_KEY_EXCEPTION_ALARM_OPERATION_FAILED,
        )

    return {
        "rule_id": new_rule_id,
        "action": template.action,
        "target": template.target,
        "target_type": template.target_type,
        "scope": list(template.scope),
        "tag_refs": list(template.tag_refs),
        "alarm_id": template.alarm_id,
    }


async def _async_handle_get_alarms(call: ServiceCall) -> JsonObjectType:
    """Return active and optionally archived alarms with shared report metadata."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    limit = cast(int, call.data[SERVICE_FIELD_LIMIT])
    include_archived = cast(bool, call.data[SERVICE_FIELD_INCLUDE_ARCHIVED])
    alarm_type = cast(str | None, call.data.get(SERVICE_FIELD_ALARM_TYPE))
    detail = cast(str, call.data[SERVICE_FIELD_DETAIL]) == DETAIL_FULL
    include_exceptions = cast(
        bool, call.data.get(SERVICE_FIELD_INCLUDE_EXCEPTIONS, False)
    )
    refresh_requested = cast(bool, call.data[SERVICE_FIELD_REFRESH])
    # The archived set is box-retained history the snapshot never holds, so this
    # combination asks for something the cache cannot answer. Refusing says so
    # plainly; fetching anyway would poll behind a read that reports itself as
    # cached, which is the inconsistency this default exists to remove.
    if include_archived and not refresh_requested:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_ALARM_ARCHIVED_REQUIRES_REFRESH,
        )

    if refresh_requested:
        await _async_refresh_runtime_state(entry)

    try:
        alarms = await entry.runtime_data.alarm_manager.async_get_alarms(
            limit=limit,
            include_archived=include_archived,
            alarm_type=alarm_type,
            detail=detail,
            refresh=refresh_requested,
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Unable to retrieve Firewalla alarms",
            translation_key=TRANS_KEY_EXCEPTION_ALARM_OPERATION_FAILED,
        )

    manager = entry.runtime_data.alarm_manager
    _, time_zone_name = await _async_resolve_report_time_zone(call.hass, entry)
    exceptions_by_alarm = {
        exception.alarm_id: exception.exception_id
        for exception in manager.exceptions
        if exception.alarm_id is not None
    }
    now = int(dt_util.utcnow().timestamp())
    provenance = (
        FirewallaReportProvenance(
            section="alarms",
            source="firewalla_local",
            source_field=(
                "alarms / archivedAlarms"
                if refresh_requested
                else "coordinator snapshot alarms"
            ),
            note=(
                "Read from the box: the newest records from its retained set."
                if refresh_requested
                else (
                    "Read from the cached snapshot, which holds the active set and "
                    "reflects local changes already made in this session."
                )
            ),
        ),
    )
    result: JsonObjectType = {
        "alarms": [
            _serialize_alarm(
                alarm,
                exception_id=exceptions_by_alarm.get(alarm.alarm_id),
            )
            for alarm in alarms
        ],
        "returned_count": len(alarms),
        "active_count": manager.active_count,
        "archived_count": manager.archived_count,
        "pending_count": manager.pending_count,
        "query": {
            "limit": limit,
            "include_archived": include_archived,
            "alarm_type": alarm_type,
            "detail": detail,
            "include_exceptions": include_exceptions,
            "refresh": refresh_requested,
        },
        "metadata": _serialize_report_metadata(
            applied={
                "limit": limit,
                "include_archived": include_archived,
                "alarm_type": alarm_type,
                "detail": detail,
                "include_exceptions": include_exceptions,
                "refresh": refresh_requested,
            },
            provenance=provenance,
        ),
        "time_basis": _serialize_report_time_basis(
            FirewallaReportTimeBasis(
                kind="box_retained_history",
                label="Newest records from the box-retained alarm history",
                anchor_timestamp=now,
                is_partial=True,
                boundary_source="Firewalla local runtime retention",
                time_zone=time_zone_name,
            )
        ),
    }
    # The silence table is the only unbounded part of this response, so it is
    # opt-in: each alarm already carries its own `exception_id`, and the full
    # table is wanted only when hunting a silence to remove.
    if include_exceptions:
        result["exceptions"] = [
            _serialize_alarm_exception(exception) for exception in manager.exceptions
        ]
    return result


def _select_one_scope(call: ServiceCall) -> SelectorSelection:
    """Return the one scope a call selected, or raise, without touching runtime data.

    Split from the resolution so a caller mistake is reported before any I/O: the
    "exactly one" rule needs only `call.data`, while resolving a selector needs the
    loaded entry. Both services that take a scope share this, so the wide case is
    stated the same way in each.

    `all_hosts` is reported as the selected field, which keeps the caller's shape --
    one selection -- even though the wide case carries no value to resolve.
    """
    selection = select_scope(call.data, fields=RULE_SCOPE_SELECTOR_FIELDS)
    all_hosts = cast(bool, call.data.get(SERVICE_FIELD_ALL_HOSTS, False))
    field_list = ", ".join((*RULE_SCOPE_SELECTOR_FIELDS, SERVICE_FIELD_ALL_HOSTS))

    if all_hosts and selection.is_selected:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_SELECTOR_CONFLICT,
            translation_placeholders={TRANS_PLACEHOLDER_SELECTOR_FIELDS: field_list},
        )
    if all_hosts:
        return SelectorSelection(field=SERVICE_FIELD_ALL_HOSTS)
    if selection.supplied:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_SELECTOR_CONFLICT,
            translation_placeholders={TRANS_PLACEHOLDER_SELECTOR_FIELDS: field_list},
        )
    if not selection.is_selected:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_SELECTOR_REQUIRED,
            translation_placeholders={TRANS_PLACEHOLDER_SELECTOR_FIELDS: field_list},
        )
    return selection


def _resolve_scope_identity(
    entry: FirewallaConfigEntry,
    selection: SelectorSelection,
) -> FirewallaScopeIdentity:
    """Resolve the one scope a call selected, in the machine vocabulary.

    Shared by the two services that take a scope, because the resolution is where the
    mistakes live and a second copy is how they would come to disagree.

    **A group and a user are not interchangeable.** The tag collection holds both, and
    a user entry's `group_id` is its *affiliated backing tag* rather than a group. The
    box addresses a user by that affiliated tag, not by the user id, so the id returned
    here for a user is deliberately the affiliated tag. Matching is on the user's own
    id or name -- what a caller has -- **and** on the affiliated tag, because that is
    what the services which write a tag-scoped rule report back. Accepting it is the
    round-trip rule, not a convenience: a caller echoing `tag_refs` from `get_rules`
    must be able to select what it was told.
    """
    if selection.field == SERVICE_FIELD_ALL_HOSTS:
        return FirewallaScopeIdentity(kind="all")

    if selection.kind == "host":
        host_manager = entry.runtime_data.host_manager
        match = _match_scope_selection(
            selection,
            ((host.mac, (host.host_name,)) for host in host_manager.get_hosts()),
            normalize_identifier=normalize_mac_address,
        )
        if (mac := match.resolved) is not None:
            return FirewallaScopeIdentity(kind="host", identifier=mac)
        raise _rule_scope_error(match, selection=selection)

    if selection.kind == "network":
        match = _match_scope_selection(
            selection,
            (
                (network.uuid, (network.name,))
                for network in entry.runtime_data.integration_manager.get_networks()
            ),
        )
        if (uuid := match.resolved) is not None:
            return FirewallaScopeIdentity(kind="network", identifier=uuid)
        raise _rule_scope_error(match, selection=selection)

    if selection.kind == "user":
        users = [
            group
            for group in entry.runtime_data.integration_manager.get_groups()
            if group.kind == MEMBERSHIP_KIND_USER and group.user_id is not None
        ]
        match = _match_scope_selection(
            selection,
            (
                # The user's own name, plus its affiliated tag as an identifier the
                # caller may be echoing from a rule this service previously created.
                (cast(str, group.user_id), (group.name, group.group_id))
                for group in users
            ),
        )
        if (resolved := match.resolved) is None:
            raise _rule_scope_error(match, selection=selection)
        for group in users:
            if group.user_id == resolved or group.group_id == resolved:
                return FirewallaScopeIdentity(kind="user", identifier=group.group_id)
        raise _rule_scope_error(match, selection=selection)

    # Plain groups only. The collection holds user affiliations too, and a user entry
    # carries the user's own name, so an unfiltered match would let a group request
    # resolve to a user's backing tag and apply to that user instead.
    match = _match_scope_selection(
        selection,
        (
            (group.group_id, (group.name,))
            for group in entry.runtime_data.integration_manager.get_groups()
            if group.kind == MEMBERSHIP_KIND_GROUP
        ),
    )
    if (group_id := match.resolved) is not None:
        return FirewallaScopeIdentity(kind="group", identifier=group_id)
    raise _rule_scope_error(match, selection=selection)


def _rule_scope_from_identity(identity: FirewallaScopeIdentity) -> FirewallaRuleScope:
    """Translate one resolved scope into the two lists a rule carries."""
    if identity.kind == "all":
        return FirewallaRuleScope()
    assert identity.identifier is not None
    if identity.kind == "host":
        return FirewallaRuleScope(scope=(identity.identifier,))
    if identity.kind == "network":
        reference = build_tag_reference(TAG_REF_PREFIX_NETWORK, identity.identifier)
    else:
        # A group or a user, both carried as a group-prefixed tag. The identity's
        # identifier is already the affiliated tag for a user, so this needs no
        # branch -- which is the point of resolving it in one place.
        reference = build_tag_reference(TAG_REF_PREFIX_GROUP, identity.identifier)
    return FirewallaRuleScope(tag_refs=(reference,))


def _rule_scope_error(
    match: SelectorMatch,
    *,
    selection: SelectorSelection,
) -> ServiceValidationError:
    """Build the rule-scope error for a selector that did not resolve."""
    return _service_validation_error(
        translation_key=(
            TRANS_KEY_EXCEPTION_RULE_SCOPE_AMBIGUOUS
            if match.is_ambiguous
            else TRANS_KEY_EXCEPTION_RULE_SCOPE_NOT_FOUND
        ),
        translation_placeholders={
            TRANS_PLACEHOLDER_SCOPE_KIND: selection.kind or "",
            TRANS_PLACEHOLDER_SCOPE_TARGET: selection.value or "",
        },
    )


def _select_alarm_set(call: ServiceCall) -> SelectorSelection:
    """Return the one alarm set a bulk operation named, or raise.

    Exactly one of `alarm_id` (a single alarm) and `alarm_status` (a whole set) is
    required, which is the rule every selecting service shares and therefore the
    same message. Requiring one also removes the old failure mode where `mode` said
    "this" but no alarm was named -- the mistake is now unrepresentable rather than
    caught.
    """
    selection = select_exclusive(call.data, fields=ALARM_SET_SELECTOR_FIELDS)
    if selection.is_selected:
        return selection
    raise _service_validation_error(
        translation_key=(
            TRANS_KEY_EXCEPTION_SELECTOR_CONFLICT
            if selection.supplied
            else TRANS_KEY_EXCEPTION_SELECTOR_REQUIRED
        ),
        translation_placeholders={
            TRANS_PLACEHOLDER_SELECTOR_FIELDS: ", ".join(ALARM_SET_SELECTOR_FIELDS)
        },
    )


async def _async_handle_archive_alarms(call: ServiceCall) -> None:
    """Archive one alarm or the complete active set."""
    selection = _select_alarm_set(call)
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    try:
        await entry.runtime_data.alarm_manager.async_archive_alarms(
            alarm_id=cast(str, selection.value)
            if selection.field == SERVICE_FIELD_ALARM_ID
            else None
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Unable to archive Firewalla alarms",
            translation_key=TRANS_KEY_EXCEPTION_ALARM_OPERATION_FAILED,
        )


async def _async_handle_delete_alarms(call: ServiceCall) -> None:
    """Permanently delete selected alarms after explicit confirmation."""
    if not cast(bool, call.data[SERVICE_FIELD_CONFIRM]):
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_DELETE_ALARMS_CONFIRM_REQUIRED
        )
    selection = _select_alarm_set(call)
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    try:
        await entry.runtime_data.alarm_manager.async_delete_alarms(
            alarm_id=cast(str, selection.value)
            if selection.field == SERVICE_FIELD_ALARM_ID
            else None,
            alarm_status=(
                cast(str, selection.value)
                if selection.field == SERVICE_FIELD_ALARM_STATUS
                else None
            ),
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Unable to delete Firewalla alarms",
            translation_key=TRANS_KEY_EXCEPTION_ALARM_OPERATION_FAILED,
        )


async def _async_handle_mute_alarm(call: ServiceCall) -> None:
    """Create a silence for one alarm pattern and explicit box scope."""
    selection = _select_one_scope(call)
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    scope = _resolve_scope_identity(entry, selection)
    alarm_id = cast(str | None, call.data.get(SERVICE_FIELD_ALARM_ID))
    target_type = cast(str, call.data[SERVICE_FIELD_ALARM_TARGET_TYPE])
    target_value = cast(str | None, call.data.get(SERVICE_FIELD_ALARM_TARGET_VALUE))
    if target_value is None and alarm_id is None:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_ALARM_SELECTOR_REQUIRED
        )
    try:
        await entry.runtime_data.alarm_manager.async_mute_alarm(
            alarm_id=alarm_id,
            target_type=target_type,
            target_value=target_value,
            scope_kind=scope.kind,
            scope_target=scope.identifier,
            duration=cast(str, call.data[SERVICE_FIELD_DURATION]),
        )
    except ValueError as err:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_ALARM_NOT_FOUND
        ) from err
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Unable to mute Firewalla alarm",
            translation_key=TRANS_KEY_EXCEPTION_ALARM_OPERATION_FAILED,
        )


async def _async_handle_unmute_alarm(call: ServiceCall) -> None:
    """Remove one alarm silence by alarm ID or exception ID."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    alarm_id = cast(str | None, call.data.get(SERVICE_FIELD_ALARM_ID))
    exception_id = cast(str | None, call.data.get(SERVICE_FIELD_EXCEPTION_ID))
    if (alarm_id is None) == (exception_id is None):
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_ALARM_SELECTOR_REQUIRED
        )
    try:
        await entry.runtime_data.alarm_manager.async_unmute_alarm(
            alarm_id=alarm_id, exception_id=exception_id
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Unable to unmute Firewalla alarm",
            translation_key=TRANS_KEY_EXCEPTION_ALARM_OPERATION_FAILED,
        )


async def _async_handle_delete_rule(call: ServiceCall) -> None:
    """Delete one indexed policy rule after explicit confirmation."""
    if not cast(bool, call.data[SERVICE_FIELD_CONFIRM]):
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_DELETE_RULE_CONFIRM_REQUIRED
        )
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    try:
        if not await entry.runtime_data.rule_manager.async_delete_rule(
            cast(str, call.data[SERVICE_FIELD_RULE_ID])
        ):
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_RULE_NOT_FOUND,
                translation_placeholders={
                    TRANS_PLACEHOLDER_RULE_ID: cast(
                        str, call.data[SERVICE_FIELD_RULE_ID]
                    )
                },
            )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Unable to delete Firewalla rule",
            translation_key=TRANS_KEY_EXCEPTION_DELETE_RULE_FAILED,
        )


async def _async_handle_get_hosts(call: ServiceCall) -> JsonObjectType:
    """Return the current host identity mapping for Firewalla hosts.

    `summary` drops derivable and provenance-only fields (`dns_fqdn`,
    `dhcp_name`, nested `ip_assignment`); `full` returns the complete shape.
    Filters narrow the result server-side so "find one host" does not require
    pulling every host.
    """
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    refresh_requested = cast(bool, call.data[SERVICE_FIELD_REFRESH])
    if refresh_requested:
        await _async_refresh_runtime_state(entry)

    detail = cast(str, call.data.get(SERVICE_FIELD_DETAIL, DETAIL_SUMMARY))
    raw_host_lookup = _build_raw_host_lookup(entry)
    # One online definition for the whole surface: the same activity-window rule
    # the system-status counts and the overview's vpn_hosts use. The filter and
    # the exposed `online` field both read from it, so "how many are connected?"
    # cannot be answered two different ways depending on which tool was asked.
    basis = entry.runtime_data.host_manager.activity_basis()
    user_filter = cast(str | None, call.data.get(SERVICE_FIELD_USER))
    user_tag_ids = (
        _resolve_user_filter_tag_ids(entry, user_filter)
        if user_filter is not None
        else frozenset()
    )
    hosts: list[JsonValueType] = []
    for host in sorted(
        entry.runtime_data.host_manager.get_hosts(),
        key=lambda host: host.mac,
    ):
        is_online = is_host_online(
            host,
            reference_activity=basis.reference_at,
            online_window_seconds=basis.window_seconds,
        )
        if not _host_matches_filters(
            host,
            call.data,
            is_online=is_online,
            user_tag_ids=user_tag_ids,
        ):
            continue
        is_mac_host = _supports_wake_on_lan(host.mac)
        raw_host = raw_host_lookup.get(host.mac)
        raw_network_uuid = (
            _optional_string(raw_host.get("intf"))
            if isinstance(raw_host, dict)
            else None
        )
        ip_assignment = (
            _resolve_host_ip_assignment(raw_host, network_uuid=raw_network_uuid)
            if raw_network_uuid is not None
            else None
        )
        record: dict[str, object] = {
            "host_id": host.mac,
            "mac": host.mac if is_mac_host else None,
            "host_ip": host.ip_address,
            "host_name": host.host_name,
            "dns_hostname": host.dns_hostname,
            "dns_domain": host.dns_domain,
            "group_name": host.group_name,
            "membership_kind": host.membership_kind,
            "host_device_type": host.host_device_type,
            "kind": "mac_host" if is_mac_host else "pseudo_host",
            "network_uuid": host.network_uuid or raw_network_uuid,
            "network_name": host.network_name,
            "online": is_online,
            "stale": host.stale,
            "last_active_at": iso_instant(host.last_active),
            "last_active_at_timestamp": host.last_active,
            "monitoring": host.monitoring,
            "emergency_access": host.emergency_access,
            "emergency_access_until": (
                iso_instant(host.emergency_access_until)
                if host.emergency_access_until
                else None
            ),
            "emergency_access_until_timestamp": host.emergency_access_until,
            "vpn_client": (
                {
                    "profile_id": host.vpn_client.profile_id,
                    "state": host.vpn_client.state,
                }
                if host.vpn_client is not None
                else None
            ),
        }
        if detail == "full":
            record["dns_fqdn"] = host.dns_fqdn
            record["dhcp_name"] = host.dhcp_name
            record["ip_assignment"] = _serialize_network_host_ip_assignment(
                ip_assignment
            )
        else:
            record["ip_assignment_mode"] = ip_assignment.mode if ip_assignment else None
            record["reserved_ipv4"] = (
                ip_assignment.reserved_ipv4 if ip_assignment else None
            )
        hosts.append(cast(JsonValueType, record))

    return {
        "hosts": hosts,
        "activity_reference_at": iso_instant(basis.reference_at),
        "activity_reference_at_timestamp": basis.reference_at,
        "online_window_seconds": basis.window_seconds,
    }


def _resolve_user_filter_tag_ids(
    entry: FirewallaConfigEntry,
    user_filter: str,
) -> frozenset[str]:
    """Resolve a `get_hosts` user filter to that user's backing tag ids.

    Accepts a user id or a user name. Returns the user's affiliated backing tag,
    which is what a host assigned to that user carries in `group_ids`. An
    unknown user resolves to nothing, so the call returns no hosts rather than
    raising, which is how the filter behaved before.
    """
    snapshot = entry.runtime_data.coordinator.data
    if snapshot is None:
        return frozenset()

    folded = user_filter.casefold()
    for user in snapshot.users:
        if (
            user.user_id == user_filter or user.name.casefold() == folded
        ) and user.affiliated_group_id is not None:
            return frozenset({user.affiliated_group_id})
    return frozenset()


def _host_matches_filters(
    host: FirewallaHostRuntime,
    data: Mapping[str, Any],
    *,
    is_online: bool | None,
    user_tag_ids: frozenset[str] = frozenset(),
) -> bool:
    """Return whether one host satisfies every supplied filter."""
    name_filter = cast(str | None, data.get(SERVICE_FIELD_HOST_NAME))
    if (
        name_filter is not None
        and name_filter.casefold() not in (host.host_name or "").casefold()
    ):
        return False

    mac_filter = cast(str | None, data.get(SERVICE_FIELD_HOST_MAC))
    if mac_filter is not None and host.mac.casefold() != mac_filter.casefold():
        return False

    group_filter = cast(str | None, data.get(SERVICE_FIELD_GROUP_NAME))
    if (
        group_filter is not None
        and group_filter.casefold() != (host.group_name or "").casefold()
    ):
        return False

    kind_filter = cast(str | None, data.get(SERVICE_FIELD_KIND))
    if kind_filter is not None:
        host_kind = "mac_host" if _supports_wake_on_lan(host.mac) else "pseudo_host"
        if host_kind != kind_filter:
            return False

    network_filter = cast(str | None, data.get(SERVICE_FIELD_NETWORK_UUID))
    if network_filter is not None and host.network_uuid != network_filter:
        return False

    online_filter = cast(bool | None, data.get(SERVICE_FIELD_ONLINE))
    if online_filter is not None and is_online is not online_filter:
        return False

    user_filter = cast(str | None, data.get(SERVICE_FIELD_USER))
    if user_filter is None or user_filter in host.user_ids:
        return True
    # A host assigned to a user carries the user's affiliated backing tag in
    # `group_ids`. The host-level `userTags` array that feeds `user_ids` is always
    # empty on a real box, so matching on `user_ids` alone never matches anything.
    return any(tag_id in user_tag_ids for tag_id in host.group_ids)


async def _async_handle_run_internet_speed_test(call: ServiceCall) -> JsonObjectType:
    """Start one internet speed test on the resolved WAN interface."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    await _async_refresh_runtime_state(entry)
    wan = _resolve_requested_wan(
        entry,
        wan_uuid=call.data.get(SERVICE_FIELD_WAN_UUID),
        wan_name=call.data.get(SERVICE_FIELD_WAN_NAME),
        required=True,
    )
    assert wan is not None

    try:
        command_response = (
            await entry.runtime_data.integration_manager.async_run_internet_speed_test(
                wan.uuid
            )
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Failed to start internet speed test",
            translation_key=TRANS_KEY_EXCEPTION_RUN_INTERNET_SPEED_TEST_FAILED,
        )

    return {
        "wan": _serialize_wan_interface(wan),
        "command": {
            "item": "runInternetSpeedtest",
            "value": {SERVICE_FIELD_WAN_UUID: wan.uuid},
        },
        "command_response": cast(JsonObjectType, command_response),
    }


async def _async_handle_wake_host(call: ServiceCall) -> JsonObjectType:
    """Send one Wake-on-LAN command to the resolved host."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    refresh_requested = cast(bool, call.data[SERVICE_FIELD_REFRESH])
    if refresh_requested:
        await _async_refresh_runtime_state(entry)

    host = await _async_resolve_requested_host(
        entry,
        host_id=cast(str | None, call.data.get(SERVICE_FIELD_HOST_ID)),
        host_mac=cast(str | None, call.data.get(SERVICE_FIELD_HOST_MAC)),
        host_name=cast(str | None, call.data.get(SERVICE_FIELD_HOST_NAME)),
        required=True,
    )
    assert host is not None

    if not _supports_wake_on_lan(host.mac):
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_HOST_WAKE_NOT_SUPPORTED,
        )

    try:
        command_response = await entry.runtime_data.integration_manager.async_wake_host(
            host.mac
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Failed to wake host",
            translation_key=TRANS_KEY_EXCEPTION_WAKE_HOST_FAILED,
        )

    return {
        "refreshed": refresh_requested,
        "target": _serialize_report_target(
            FirewallaReportTarget(
                kind=TARGET_KIND_HOST,
                id=host.mac,
                name=host.host_name,
            )
        ),
        "query": {
            "host_id": call.data.get(SERVICE_FIELD_HOST_ID),
            "host_mac": call.data.get(SERVICE_FIELD_HOST_MAC),
            "host_name": call.data.get(SERVICE_FIELD_HOST_NAME),
            "refresh": refresh_requested,
        },
        "command": {
            "item": "wol:wake",
            "target": host.mac,
        },
        "command_response": cast(JsonObjectType, command_response),
    }


async def _async_handle_delete_host(call: ServiceCall) -> JsonObjectType:
    """Delete one or more MAC-identified hosts from the Firewalla box."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    if not cast(bool, call.data[SERVICE_FIELD_CONFIRM]):
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_DELETE_HOST_CONFIRM_REQUIRED,
        )

    refresh_requested = cast(bool, call.data[SERVICE_FIELD_REFRESH])
    if refresh_requested:
        await _async_refresh_runtime_state(entry)

    host_manager = entry.runtime_data.host_manager
    requested_macs = cast(list[str], call.data[SERVICE_FIELD_HOST_MAC])

    results: list[JsonValueType] = []
    for raw_mac in requested_macs:
        normalized = normalize_mac_address(raw_mac)
        mac = normalized or raw_mac.strip()
        host = host_manager.get_host(mac)
        if host is None:
            results.append(
                {
                    "host_mac": raw_mac,
                    "status": "skipped",
                    "reason": "not_found",
                }
            )
            continue

        try:
            await entry.runtime_data.integration_manager.async_delete_host(host.mac)
        except FirewallaApiError as err:
            _raise_runtime_service_error(
                err,
                log_message="Failed to delete host",
                translation_key=TRANS_KEY_EXCEPTION_DELETE_HOST_FAILED,
            )
        results.append(
            {
                "host_mac": raw_mac,
                "status": "success",
            }
        )

    return {
        "refreshed": refresh_requested,
        "command": {
            "item": "host:delete",
        },
        "results": results,
    }


def _find_device_rule_ids(entry: FirewallaConfigEntry, host_mac: str) -> list[str]:
    """Return the ids of a host's own host-scoped rules.

    The app deletes all of these when the host's membership changes, so the
    host follows only its group's rules from then on. Confirmed by capture on
    2026-10-02: assigning an unassigned host to a group produced
    ``policy:delete`` for all four of its rules -- two enabled user rules and two
    disabled Active Protect rules -- followed by the tags write, in one batch.

    A rule belongs to the host when the host's MAC is the ``target`` or
    appears in ``scope``. That is deliberately broader than ``purpose == "dap"``:
    an earlier version keyed on ``dap`` and would have left the host's enabled
    user rules behind, which is the opposite of what the app does.
    """
    snapshot = entry.runtime_data.coordinator.data
    if snapshot is None:
        return []

    mac = host_mac.upper()
    return [
        rule.rule_id
        for rule in snapshot.policy_rules
        if (rule.target_type == RULE_TARGET_TYPE_MAC and rule.target.upper() == mac)
        or any(scope.upper() == mac for scope in rule.scope)
    ]


async def _async_handle_set_host_membership(call: ServiceCall) -> JsonObjectType:
    """Set or clear the single group or user membership of one host.

    A host holds exactly one membership, so this replaces whatever was there.
    Assigning a group to a host that is currently assigned to a user therefore
    removes the user assignment rather than adding alongside it.
    """
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    refresh_requested = cast(bool, call.data[SERVICE_FIELD_REFRESH])
    if refresh_requested:
        await _async_refresh_runtime_state(entry)

    host = await _async_resolve_requested_host(
        entry,
        host_id=cast(str | None, call.data.get(SERVICE_FIELD_HOST_ID)),
        host_mac=cast(str | None, call.data.get(SERVICE_FIELD_HOST_MAC)),
        host_name=cast(str | None, call.data.get(SERVICE_FIELD_HOST_NAME)),
        required=True,
    )
    assert host is not None

    clear = cast(bool, call.data[SERVICE_FIELD_CLEAR])
    target = _resolve_membership_target(
        entry,
        group_name=cast(str | None, call.data.get(SERVICE_FIELD_GROUP_NAME)),
        group_id=cast(str | None, call.data.get(SERVICE_FIELD_GROUP_ID)),
        user_name=cast(str | None, call.data.get(SERVICE_FIELD_USER_NAME)),
        user_id=cast(str | None, call.data.get(SERVICE_FIELD_USER_ID)),
        clear=clear,
    )

    previous_tag_id = host.group_ids[0] if host.group_ids else None
    before = _describe_membership(entry, previous_tag_id)
    after = (
        None
        if target is None
        else {"kind": target.kind, "id": target.group_id, "name": target.name}
    )
    policy_value = _build_host_membership_policy_value(
        target.group_id if target is not None else None
    )

    # The app deletes the host's own rules as the first step of the same batch,
    # before the tags write, so the host follows only its group's rules from then
    # on. Order matters: the capture shows the deletes ahead of the policy write.
    device_rule_ids = _find_device_rule_ids(entry, host.mac)
    for rule_id in device_rule_ids:
        try:
            await entry.runtime_data.rule_manager.async_delete_rule(rule_id)
        except FirewallaApiError as err:
            _raise_runtime_service_error(
                err,
                log_message="Failed to clear host rules",
                translation_key=TRANS_KEY_EXCEPTION_SET_HOST_MEMBERSHIP_FAILED,
            )

    try:
        command_response = (
            await entry.runtime_data.integration_manager.async_set_host_policy(
                host.mac,
                policy_value,
            )
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Failed to update host membership",
            translation_key=TRANS_KEY_EXCEPTION_SET_HOST_MEMBERSHIP_FAILED,
        )

    # The tags write succeeded, so the host now belongs to `target` — or to nothing.
    # Publishing it here is what makes the next read agree; without it the old
    # membership stood until the next poll, and `host_rules.removed` below already
    # reported rules as gone while the host still looked as though it owned them.
    # Membership is deliberately *not* published optimistically, unlike the other
    # host fields. A user assignment is stored as that user's affiliated backing tag
    # in the host's `tags`, which the model surfaces as `group_ids` for a group and
    # for a user alike — so a host record carries no membership *kind*. The tag
    # collection distinguishes them with a `kind` discriminator precisely so no
    # consumer has to infer it, and writing `group_ids` from a resolved target would
    # assert a kind through a field that cannot carry one, from state this process
    # built rather than the box's own normalized answer. Reporting membership is
    # therefore left to the next refresh.

    return {
        "refreshed": refresh_requested,
        "target": _serialize_report_target(
            FirewallaReportTarget(
                kind=TARGET_KIND_HOST,
                id=host.mac,
                name=host.host_name,
            )
        ),
        "query": {
            "clear": clear,
            "group_id": call.data.get(SERVICE_FIELD_GROUP_ID),
            "group_name": call.data.get(SERVICE_FIELD_GROUP_NAME),
            "user_id": call.data.get(SERVICE_FIELD_USER_ID),
            "user_name": call.data.get(SERVICE_FIELD_USER_NAME),
            "host_id": call.data.get(SERVICE_FIELD_HOST_ID),
            "host_mac": call.data.get(SERVICE_FIELD_HOST_MAC),
            "host_name": call.data.get(SERVICE_FIELD_HOST_NAME),
            "refresh": refresh_requested,
        },
        "membership": {
            "before": cast(JsonValueType, before),
            "after": cast(JsonValueType, after),
            "changed": before != after,
        },
        "host_rules": {
            "removed": cast(JsonValueType, device_rule_ids),
        },
        "command": {
            "item": "policy",
            "target": host.mac,
            "value": cast(JsonObjectType, policy_value),
        },
        "command_response": cast(JsonObjectType, command_response),
    }


async def _async_handle_set_host_policy_toggle(
    call: ServiceCall,
    *,
    policy_key: str,
    setting_name: str,
    result_key: str,
    log_message: str,
    translation_key: str,
) -> JsonObjectType:
    """Set one boolean host policy value on the resolved host.

    Shared by the notification toggles and the monitoring toggle: each writes one
    `{policy_key: enabled}` host policy and reports it under its own `result_key`.
    """
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    refresh_requested = cast(bool, call.data[SERVICE_FIELD_REFRESH])
    if refresh_requested:
        await _async_refresh_runtime_state(entry)

    host = await _async_resolve_requested_host(
        entry,
        host_id=cast(str | None, call.data.get(SERVICE_FIELD_HOST_ID)),
        host_mac=cast(str | None, call.data.get(SERVICE_FIELD_HOST_MAC)),
        host_name=cast(str | None, call.data.get(SERVICE_FIELD_HOST_NAME)),
        required=True,
    )
    assert host is not None

    if is_vpn_peer(host):
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_HOST_POLICY_NOT_SUPPORTED,
        )

    enabled = cast(bool, call.data[SERVICE_FIELD_ENABLED])
    policy_value = {policy_key: enabled}

    try:
        command_response = (
            await entry.runtime_data.integration_manager.async_set_host_policy(
                host.mac,
                cast(dict[str, object], policy_value),
            )
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message=log_message,
            translation_key=translation_key,
        )

    return {
        "refreshed": refresh_requested,
        "target": _serialize_report_target(
            FirewallaReportTarget(
                kind=TARGET_KIND_HOST,
                id=host.mac,
                name=host.host_name,
            )
        ),
        "query": {
            "enabled": enabled,
            "host_id": call.data.get(SERVICE_FIELD_HOST_ID),
            "host_mac": call.data.get(SERVICE_FIELD_HOST_MAC),
            "host_name": call.data.get(SERVICE_FIELD_HOST_NAME),
            "refresh": refresh_requested,
        },
        result_key: {
            "enabled": enabled,
            "name": setting_name,
            "policy_key": policy_key,
        },
        "command": {
            "item": "policy",
            "target": host.mac,
            "value": cast(JsonObjectType, policy_value),
        },
        "command_response": cast(JsonObjectType, command_response),
    }


async def _async_handle_set_host_notify_when_next_online(
    call: ServiceCall,
) -> JsonObjectType:
    """Set the notify-when-next-online host notification policy."""
    return await _async_handle_set_host_policy_toggle(
        call,
        policy_key="devicePresence",
        setting_name="notify_when_next_online",
        result_key="notification",
        log_message="Failed to update host notification setting",
        translation_key=TRANS_KEY_EXCEPTION_SET_HOST_NOTIFY_FAILED,
    )


async def _async_handle_set_host_notify_when_next_offline(
    call: ServiceCall,
) -> JsonObjectType:
    """Set the notify-when-next-offline host notification policy."""
    return await _async_handle_set_host_policy_toggle(
        call,
        policy_key="deviceOffline",
        setting_name="notify_when_next_offline",
        result_key="notification",
        log_message="Failed to update host notification setting",
        translation_key=TRANS_KEY_EXCEPTION_SET_HOST_NOTIFY_FAILED,
    )


async def _async_handle_set_host_monitoring(
    call: ServiceCall,
) -> JsonObjectType:
    """Set the app's Monitoring toggle on the resolved host.

    Monitoring off means the box stops applying rules to the host and stops
    tracking it. The host's current value is published as `monitoring` on
    `get_hosts` and on the watched-device binary sensor.
    """
    return await _async_handle_set_host_policy_toggle(
        call,
        policy_key="monitor",
        setting_name="monitoring",
        result_key="monitoring",
        log_message="Failed to update host monitoring setting",
        translation_key=TRANS_KEY_EXCEPTION_SET_HOST_MONITORING_FAILED,
    )


async def _async_handle_set_host_emergency_access(
    call: ServiceCall,
) -> JsonObjectType:
    """Turn the app's Emergency Access on or off on the resolved host.

    Emergency Access is `policy.acl: false`: the box stops applying the host's
    rules. With `minutes`, it also writes `aclTimer`, and the box itself turns the
    rules back on when the time is up, even across a reboot. Turning it off (or on
    with no `minutes`) clears any timer.
    """
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    refresh_requested = cast(bool, call.data[SERVICE_FIELD_REFRESH])
    if refresh_requested:
        await _async_refresh_runtime_state(entry)

    host = await _async_resolve_requested_host(
        entry,
        host_id=cast(str | None, call.data.get(SERVICE_FIELD_HOST_ID)),
        host_mac=cast(str | None, call.data.get(SERVICE_FIELD_HOST_MAC)),
        host_name=cast(str | None, call.data.get(SERVICE_FIELD_HOST_NAME)),
        required=True,
    )
    assert host is not None

    if is_vpn_peer(host):
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_HOST_POLICY_NOT_SUPPORTED,
        )

    enabled = cast(bool, call.data[SERVICE_FIELD_ENABLED])
    minutes = cast(int | None, call.data.get(SERVICE_FIELD_MINUTES))
    until = (
        int(dt_util.utcnow().timestamp()) + minutes * 60
        if enabled and minutes
        else None
    )
    policy_value: dict[str, object] = {
        "acl": not enabled,
        "aclTimer": {"state": True, "time": until} if until else {},
    }

    try:
        command_response = (
            await entry.runtime_data.integration_manager.async_set_host_policy(
                host.mac, policy_value
            )
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Failed to update host emergency access",
            translation_key=TRANS_KEY_EXCEPTION_SET_HOST_EMERGENCY_ACCESS_FAILED,
        )

    return {
        "refreshed": refresh_requested,
        "target": _serialize_report_target(
            FirewallaReportTarget(
                kind=TARGET_KIND_HOST,
                id=host.mac,
                name=host.host_name,
            )
        ),
        "query": {
            "enabled": enabled,
            "minutes": minutes,
            "host_id": call.data.get(SERVICE_FIELD_HOST_ID),
            "host_mac": call.data.get(SERVICE_FIELD_HOST_MAC),
            "host_name": call.data.get(SERVICE_FIELD_HOST_NAME),
            "refresh": refresh_requested,
        },
        "emergency_access": {
            "enabled": enabled,
            "until": iso_instant(until) if until else None,
            "until_timestamp": until,
        },
        "command": {
            "item": "policy",
            "target": host.mac,
            "value": cast(JsonObjectType, policy_value),
        },
        "command_response": cast(JsonObjectType, command_response),
    }


async def _async_handle_set_host_name(
    call: ServiceCall,
) -> JsonObjectType:
    """Set one custom host name on the resolved host."""
    return await _async_handle_host_string_mutation(
        call,
        mutation_value_field=SERVICE_FIELD_NEW_NAME,
        result_key="host_name",
        result_value_key=SERVICE_FIELD_NEW_NAME,
        mutation_executor=(
            lambda manager, host_mac, value: manager.async_set_host_name(
                host_mac,
                value,
            )
        ),
        command_builder=lambda host_mac, value: {
            "item": "host",
            "target": host_mac,
            "value": {"name": value},
        },
        log_message="Failed to rename host",
        translation_key=TRANS_KEY_EXCEPTION_SET_HOST_NAME_FAILED,
    )


async def _async_handle_set_host_dns_hostname(
    call: ServiceCall,
) -> JsonObjectType:
    """Set one custom host DNS hostname on the resolved host."""
    return await _async_handle_host_string_mutation(
        call,
        mutation_value_field=SERVICE_FIELD_DNS_HOSTNAME,
        result_key="dns_hostname",
        result_value_key=SERVICE_FIELD_DNS_HOSTNAME,
        mutation_executor=(
            lambda manager, host_mac, value: manager.async_set_host_dns_hostname(
                host_mac,
                value,
            )
        ),
        command_builder=lambda host_mac, value: {
            "item": "hostDomain",
            "target": host_mac,
            "value": {"customizeDomainName": value},
        },
        log_message="Failed to update host DNS hostname",
        translation_key=TRANS_KEY_EXCEPTION_SET_HOST_DNS_HOSTNAME_FAILED,
    )


async def _async_handle_set_host_device_type(
    call: ServiceCall,
) -> JsonObjectType:
    """Set one custom host device type on the resolved host."""
    return await _async_handle_host_string_mutation(
        call,
        mutation_value_field=SERVICE_FIELD_HOST_DEVICE_TYPE,
        result_key="host_device_type",
        result_value_key=SERVICE_FIELD_HOST_DEVICE_TYPE,
        mutation_executor=(
            lambda manager, host_mac, value: manager.async_set_host_device_type(
                host_mac,
                value,
            )
        ),
        command_builder=lambda host_mac, value: {
            "item": "feedback",
            "target": DEFAULT_INIT_TARGET,
            "value": {
                "key": "device.detect",
                "target": host_mac,
                "value": {"type": value},
            },
        },
        log_message="Failed to update host device type",
        translation_key=TRANS_KEY_EXCEPTION_SET_HOST_DEVICE_TYPE_FAILED,
    )


async def _async_handle_host_string_mutation(
    call: ServiceCall,
    *,
    mutation_value_field: str,
    result_key: str,
    result_value_key: str,
    mutation_executor: Callable[
        [Any, str, str], Coroutine[Any, Any, dict[str, object]]
    ],
    command_builder: Callable[[str, str], JsonObjectType],
    log_message: str,
    translation_key: str,
) -> JsonObjectType:
    """Resolve one host-targeted string mutation and return one shared response."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    refresh_requested = cast(bool, call.data[SERVICE_FIELD_REFRESH])
    if refresh_requested:
        await _async_refresh_runtime_state(entry)

    host = await _async_resolve_requested_host(
        entry,
        host_id=cast(str | None, call.data.get(SERVICE_FIELD_HOST_ID)),
        host_mac=cast(str | None, call.data.get(SERVICE_FIELD_HOST_MAC)),
        host_name=cast(str | None, call.data.get(SERVICE_FIELD_HOST_NAME)),
        required=True,
    )
    assert host is not None

    mutation_value = cast(str, call.data[mutation_value_field])

    try:
        command_response = await mutation_executor(
            entry.runtime_data.integration_manager,
            host.mac,
            mutation_value,
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message=log_message,
            translation_key=translation_key,
        )

    return {
        "refreshed": refresh_requested,
        "target": _serialize_report_target(
            FirewallaReportTarget(
                kind=TARGET_KIND_HOST,
                id=host.mac,
                name=host.host_name,
            )
        ),
        "query": {
            mutation_value_field: mutation_value,
            "host_id": call.data.get(SERVICE_FIELD_HOST_ID),
            "host_mac": call.data.get(SERVICE_FIELD_HOST_MAC),
            "host_name": call.data.get(SERVICE_FIELD_HOST_NAME),
            "refresh": refresh_requested,
        },
        result_key: {
            result_value_key: mutation_value,
        },
        "command": command_builder(host.mac, mutation_value),
        "command_response": cast(JsonObjectType, command_response),
    }


async def _async_handle_set_host_dhcp_reservation(
    call: ServiceCall,
) -> JsonObjectType:
    """Set one host DHCP reservation mode for the selected network."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    refresh_requested = cast(bool, call.data[SERVICE_FIELD_REFRESH])
    if refresh_requested:
        await _async_refresh_runtime_state(entry)

    host = await _async_resolve_requested_host(
        entry,
        host_id=cast(str | None, call.data.get(SERVICE_FIELD_HOST_ID)),
        host_mac=cast(str | None, call.data.get(SERVICE_FIELD_HOST_MAC)),
        host_name=cast(str | None, call.data.get(SERVICE_FIELD_HOST_NAME)),
        required=True,
    )
    assert host is not None

    network_uuid = cast(str | None, call.data.get(SERVICE_FIELD_NETWORK_UUID))
    network_name = cast(str | None, call.data.get(SERVICE_FIELD_NETWORK_NAME))
    mode = cast(str, call.data[SERVICE_FIELD_MODE])
    reserved_ipv4_input = cast(
        str | None,
        call.data.get(SERVICE_FIELD_RESERVED_IPV4),
    )

    if mode == "static" and reserved_ipv4_input is None:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_REQUIRED,
        )

    if mode == "dynamic" and reserved_ipv4_input is not None:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_CONFLICT,
        )

    reserved_ipv4: IPv4Address | None = None
    if reserved_ipv4_input is not None:
        try:
            reserved_ipv4 = IPv4Address(reserved_ipv4_input)
        except AddressValueError as err:
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_HOST_RESERVATION_IPV4_INVALID,
            ) from err

    network = _resolve_dhcp_reservation_network(
        entry,
        network_uuid=network_uuid,
        network_name=network_name,
        reserved_ipv4=reserved_ipv4,
    )

    raw_host_lookup = _build_raw_host_lookup(entry)
    _validate_dhcp_reservation_request(
        entry,
        host=host,
        network=network,
        reserved_ipv4=reserved_ipv4,
        raw_host_lookup=raw_host_lookup,
    )
    policy_value = _build_host_ip_allocation_policy_value(
        raw_host_lookup.get(host.mac),
        network_uuid=network.uuid,
        mode=mode,
        reserved_ipv4=str(reserved_ipv4) if reserved_ipv4 is not None else None,
    )
    assignment = FirewallaNetworkHostIpAssignment(
        mode=mode,
        network_uuid=network.uuid,
        reserved_ipv4=str(reserved_ipv4) if reserved_ipv4 is not None else None,
    )

    try:
        command_response = (
            await entry.runtime_data.integration_manager.async_set_host_policy(
                host.mac,
                policy_value,
            )
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Failed to update host DHCP reservation",
            translation_key=TRANS_KEY_EXCEPTION_SET_HOST_DHCP_RESERVATION_FAILED,
        )

    return {
        "refreshed": refresh_requested,
        "target": _serialize_report_target(
            FirewallaReportTarget(
                kind=TARGET_KIND_HOST,
                id=host.mac,
                name=host.host_name,
            )
        ),
        "network": _serialize_network_segment(network),
        "query": {
            "mode": mode,
            "reserved_ipv4": (
                str(reserved_ipv4) if reserved_ipv4 is not None else None
            ),
            "host_id": call.data.get(SERVICE_FIELD_HOST_ID),
            "host_mac": call.data.get(SERVICE_FIELD_HOST_MAC),
            "host_name": call.data.get(SERVICE_FIELD_HOST_NAME),
            "network_uuid": call.data.get(SERVICE_FIELD_NETWORK_UUID),
            "network_name": call.data.get(SERVICE_FIELD_NETWORK_NAME),
            "refresh": refresh_requested,
        },
        "ip_assignment": _serialize_network_host_ip_assignment(assignment),
        "command": {
            "item": "policy",
            "target": host.mac,
            "value": cast(JsonObjectType, policy_value),
        },
        "command_response": cast(JsonObjectType, command_response),
    }


async def _async_handle_get_speed_tests(call: ServiceCall) -> JsonObjectType:
    """Return shaped speed-test results from the coordinator snapshot path."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    refresh_requested = cast(bool, call.data[SERVICE_FIELD_REFRESH])
    if refresh_requested:
        await _async_refresh_runtime_state(entry)

    wan = _resolve_requested_wan(
        entry,
        wan_uuid=call.data.get(SERVICE_FIELD_WAN_UUID),
        wan_name=call.data.get(SERVICE_FIELD_WAN_NAME),
        required=False,
    )

    speed_tests = entry.runtime_data.integration_manager.get_speed_tests(
        wan_uuid=wan.uuid if wan is not None else None,
        limit=cast(int, call.data[SERVICE_FIELD_LIMIT]),
    )
    serialized_results: list[JsonValueType] = [
        _serialize_speed_test_result(speed_test_result)
        for speed_test_result in speed_tests
    ]

    return {
        "refreshed": refresh_requested,
        "wan": _serialize_wan_interface(wan) if wan is not None else None,
        "count": len(serialized_results),
        # Newest first. `latest` used to repeat `results[0]` here, which doubled
        # the payload and made `limit: 1` return the same record twice.
        "results": serialized_results,
    }


async def _async_handle_get_internet_quality(
    call: ServiceCall,
) -> JsonObjectType:
    """Return shaped internet-quality samples from the manager cache."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    refresh_requested = cast(bool, call.data[SERVICE_FIELD_REFRESH])
    if refresh_requested:
        await _async_refresh_runtime_state(entry)

    wan = _resolve_requested_wan(
        entry,
        wan_uuid=call.data.get(SERVICE_FIELD_WAN_UUID),
        wan_name=call.data.get(SERVICE_FIELD_WAN_NAME),
        required=False,
    )

    samples = entry.runtime_data.integration_manager.get_internet_quality_samples(
        wan_uuid=wan.uuid if wan is not None else None,
        limit=cast(int, call.data[SERVICE_FIELD_LIMIT]),
    )
    serialized_samples: list[JsonValueType] = [
        _serialize_internet_quality_sample(sample) for sample in samples
    ]

    return {
        "refreshed": refresh_requested,
        "wan": _serialize_wan_interface(wan) if wan is not None else None,
        "count": len(serialized_samples),
        # Newest first, as with speed tests: no separate `latest` copy.
        "samples": serialized_samples,
    }


async def _async_handle_get_live_throughput(call: ServiceCall) -> JsonObjectType:
    """Return live throughput, read from the box now.

    Three scopes, because they answer three different questions and mixing them is
    what made the first version unreadable: one host, one network, or every host
    on every network.
    """
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    top_n = cast(int, call.data[SERVICE_FIELD_TOP_N])
    sample_seconds = cast(int, call.data[SERVICE_FIELD_SAMPLE_SECONDS])
    host = _resolve_requested_host(
        entry,
        host_id=None,
        host_mac=cast(str | None, call.data.get(SERVICE_FIELD_HOST_MAC)),
        host_name=cast(str | None, call.data.get(SERVICE_FIELD_HOST_NAME)),
        required=False,
    )
    if host is not None:
        _reject_live_scope_conflict(call)
        sample = await entry.runtime_data.flow_manager.async_get_host_live_throughput(
            mac=host.mac, sample_seconds=sample_seconds
        )
        return _serialize_live_throughput(
            entry,
            sample,
            host=host,
            network=None,
            top_n=top_n,
            sample_seconds=sample_seconds,
        )

    network = _resolve_live_network(
        entry,
        network_uuid=cast(str | None, call.data.get(SERVICE_FIELD_NETWORK_UUID)),
        network_name=cast(str | None, call.data.get(SERVICE_FIELD_NETWORK_NAME)),
    )
    sample = await entry.runtime_data.flow_manager.async_get_live_throughput(
        sample_seconds=sample_seconds,
        network_kinds={
            candidate.uuid: candidate.kind
            for candidate in entry.runtime_data.integration_manager.get_networks()
        },
    )
    return _serialize_live_throughput(
        entry,
        sample,
        host=None,
        network=network,
        top_n=top_n,
        sample_seconds=sample_seconds,
    )


def _reject_live_scope_conflict(call: ServiceCall) -> None:
    """Reject a request that selects a host and a network at once."""
    if call.data.get(SERVICE_FIELD_NETWORK_UUID) or call.data.get(
        SERVICE_FIELD_NETWORK_NAME
    ):
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_NETWORK_SELECTOR_CONFLICT,
        )


def _resolve_live_network(
    entry: FirewallaConfigEntry,
    *,
    network_uuid: str | None,
    network_name: str | None,
) -> FirewallaNetwork | None:
    """Resolve the live report's optional network selector against every network.

    This resolves against all networks rather than the segments other services
    accept, because a WAN is a legitimate answer to "what is my internet doing
    right now". The box returns WAN interfaces in the same answer as the LAN ones;
    excluding them was a restriction in this module, not in the protocol.
    """
    if not network_uuid and not network_name:
        return None

    networks = entry.runtime_data.integration_manager.get_networks()
    if network_uuid:
        for candidate in networks:
            if candidate.uuid == network_uuid:
                return candidate
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_NETWORK_NOT_FOUND,
            translation_placeholders={TRANS_PLACEHOLDER_NETWORK_UUID: network_uuid},
        )

    assert network_name is not None
    matching = [
        candidate
        for candidate in networks
        if candidate.name.casefold() == network_name.casefold()
    ]
    if not matching:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_NETWORK_NOT_FOUND,
            translation_placeholders={TRANS_PLACEHOLDER_NETWORK_NAME: network_name},
        )
    if len(matching) > 1:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_NETWORK_NAME_AMBIGUOUS,
            translation_placeholders={TRANS_PLACEHOLDER_NETWORK_NAME: network_name},
        )
    return matching[0]


def _serialize_live_throughput(
    entry: FirewallaConfigEntry,
    sample: FirewallaLiveThroughput | None,
    *,
    host: FirewallaHostRuntime | None,
    network: FirewallaNetwork | None,
    top_n: int,
    sample_seconds: int,
) -> JsonObjectType:
    """Serialize one live sample, naming hosts and networks from the snapshot.

    Interface counters are published as ``download``/``upload`` rather than the
    box's own ``rx``/``tx``, because those two names mean opposite things at each
    edge: on a WAN ``rx`` is the download, on a LAN it is what the LAN sent toward
    the box. A caller should never have to know that.
    """
    network_names = {
        candidate.uuid: candidate.name
        for candidate in entry.runtime_data.integration_manager.get_networks()
    }
    snapshot = entry.runtime_data.coordinator.data
    hosts = {candidate.mac.upper(): candidate for candidate in snapshot.hosts}
    warnings: list[FirewallaReportWarning] = []
    unavailable_sections: list[str] = []
    interfaces: list[JsonValueType] = []
    devices: list[JsonValueType] = []
    matched = 0

    if sample is None:
        unavailable_sections.extend(("interfaces", "hosts"))
        warnings.append(
            FirewallaReportWarning(
                code="live_throughput_unavailable",
                message="The box did not return live throughput.",
            )
        )
    else:
        if sample.warming_up:
            warnings.append(
                FirewallaReportWarning(
                    code="live_throughput_warming_up",
                    message=(
                        "The box's live sampler was still starting: its interfaces "
                        "carried traffic but it had not attributed any of it to a "
                        "host yet. Call again in a few seconds."
                    ),
                )
            )
        if sample.sample_seconds != sample_seconds:
            warnings.append(
                FirewallaReportWarning(
                    code="live_throughput_window_rounded",
                    message=(
                        f"Asked for {sample_seconds} seconds, served "
                        f"{sample.sample_seconds}: the box averages one reading "
                        "every 2 seconds, so a window is a whole number of "
                        "readings and is rounded up rather than down."
                    ),
                )
            )
        warnings.extend(_live_interface_warnings(sample.interfaces))
        for interface in sample.interfaces:
            if network is not None and interface.network_uuid != network.uuid:
                continue
            interfaces.append(_serialize_live_interface(interface, network_names))
        # Only the rows that survived the network filter are described, so a
        # warning cannot complain about an interface the answer omits.
        warnings = [
            warning
            for warning in warnings
            if warning.code != "live_throughput_direction_unknown"
        ]
        warnings.extend(
            _live_interface_warnings(
                tuple(
                    interface
                    for interface in sample.interfaces
                    if network is None or interface.network_uuid == network.uuid
                )
            )
        )

        for device in sample.devices:
            if network is not None and device.network_uuid != network.uuid:
                continue
            matched += 1
            if len(devices) >= top_n:
                continue
            host_row = hosts.get(device.host_id.upper())
            devices.append(
                {
                    "host_id": device.host_id,
                    "host_name": host_row.host_name if host_row is not None else None,
                    "host_ip": host_row.ip_address if host_row is not None else None,
                    "network_uuid": device.network_uuid or None,
                    "network_name": network_names.get(device.network_uuid),
                    "download_bytes_per_second": device.download_bytes_per_second,
                    "upload_bytes_per_second": device.upload_bytes_per_second,
                    "total_bytes_per_second": (
                        device.download_bytes_per_second
                        + device.upload_bytes_per_second
                    ),
                }
            )

    sampled_at = sample.sampled_at_timestamp if sample is not None else None
    return {
        "scope": _live_scope(host),
        "host": (
            {
                "host_id": host.mac,
                "host_name": host.host_name,
                "host_ip": host.ip_address,
            }
            if host is not None
            else None
        ),
        "network": (
            {
                "uuid": network.uuid,
                "name": network.name,
                "kind": network.kind,
            }
            if network is not None
            else None
        ),
        "sampled_at": iso_instant(sampled_at),
        "sampled_at_timestamp": sampled_at,
        "warming_up": sample.warming_up if sample is not None else None,
        # The window the rates were really averaged over, and the request it was
        # served at. They differ when an odd request was rounded up.
        "sample_seconds": sample.sample_seconds if sample is not None else None,
        "sample_seconds_requested": sample_seconds,
        "sample_count": sample.sample_count if sample is not None else None,
        "interfaces": {"count": len(interfaces), "items": interfaces},
        # Busiest first, ranked by download plus upload. `count` is what was
        # returned; `available` is what there was to return, so a truncated answer
        # says so instead of looking complete.
        "hosts": {
            "count": len(devices),
            "available": matched,
            "items": devices,
        },
        "metadata": _serialize_report_metadata(
            applied={"top_n": top_n, "sample_seconds": sample_seconds},
            warnings=tuple(warnings),
            unavailable_sections=tuple(unavailable_sections),
            provenance=(
                FirewallaReportProvenance(
                    section="hosts",
                    source="direct",
                    source_field="liveStats.throughput",
                    note=(
                        "Bytes per second, averaged over back-to-back 2 s iftop "
                        "readings across the served window. A host's figures come "
                        "from the box's per-host attribution and include traffic "
                        "that never crosses a box interface (same-segment, "
                        "switched), so they are not a slice of any interface total."
                    ),
                ),
            ),
        ),
    }


def _live_scope(host: FirewallaHostRuntime | None) -> str:
    """Return which of the three questions this answer addressed.

    Read from the request rather than the sample, so a failed host read still
    reports the scope that was asked for.
    """
    return "host" if host is not None else "network"


def _serialize_live_interface(
    interface: FirewallaLiveInterfaceThroughput,
    network_names: Mapping[str, str],
) -> JsonObjectType:
    """Serialize one interface row with its counters named by direction."""
    download, upload = _live_interface_directions(interface)
    return {
        "interface_name": interface.interface_name,
        "network_uuid": interface.network_uuid,
        "network_name": network_names.get(interface.network_uuid or ""),
        "network_kind": interface.network_kind,
        "download_bytes_per_second": download,
        "upload_bytes_per_second": upload,
        "total_bytes_per_second": (
            None if download is None or upload is None else download + upload
        ),
    }


def _live_interface_directions(
    interface: FirewallaLiveInterfaceThroughput,
) -> tuple[float | None, float | None]:
    """Return ``(download, upload)`` for one interface, or ``(None, None)``.

    An interface's own counters face the box, so the two edges disagree: a WAN's
    ``rx`` is the download, while a LAN's ``tx`` is. Direction is therefore only
    reported for a row whose kind is known, rather than guessing and presenting the
    guess as fact.
    """
    if interface.network_kind is FirewallaNetworkKind.WAN:
        return interface.rx_bytes_per_second, interface.tx_bytes_per_second
    if interface.network_kind in _LIVE_HOST_FACING_NETWORK_KINDS:
        return interface.tx_bytes_per_second, interface.rx_bytes_per_second
    return None, None


def _live_interface_warnings(
    interfaces: Sequence[FirewallaLiveInterfaceThroughput],
) -> list[FirewallaReportWarning]:
    """Return warnings about rows a caller could otherwise misread.

    Two shapes are worth flagging rather than silently publishing: an aggregate
    interface alongside the interfaces it contains, which double-counts if summed,
    and an interface whose kind is unknown, whose direction therefore cannot be
    stated.
    """
    warnings: list[FirewallaReportWarning] = []
    names = {interface.interface_name for interface in interfaces}
    aggregates = sorted(
        interface.interface_name
        for interface in interfaces
        if any(name.startswith(f"{interface.interface_name}.") for name in names)
    )
    if aggregates:
        warnings.append(
            FirewallaReportWarning(
                code="live_throughput_aggregate_interface",
                message=(
                    f"{', '.join(aggregates)} aggregate other interfaces in this "
                    "answer, so summing every row counts that traffic twice."
                ),
            )
        )
    unknown = sorted(
        interface.interface_name
        for interface in interfaces
        if interface.network_kind is None
    )
    if unknown:
        named = ", ".join(unknown)
        warnings.append(
            FirewallaReportWarning(
                code="live_throughput_direction_unknown",
                message=(
                    f"{named} {'is' if len(unknown) == 1 else 'are'} not in the "
                    "network inventory, so download and upload are unknown for "
                    f"{'it' if len(unknown) == 1 else 'them'} rather than guessed."
                ),
            )
        )
    return warnings


async def _async_resolve_report_time_zone(
    hass: HomeAssistant,
    entry: FirewallaConfigEntry,
) -> tuple[tzinfo, str]:
    """Return the effective timezone used for report shaping and display.

    The zone the box reports is not the one Home Assistant already loaded, so
    building it reads tzdata from disk. That has to happen off the event loop,
    which is why this and its callers are async.
    """
    snapshot = entry.runtime_data.coordinator.data
    if snapshot is not None and snapshot.appliance_runtime.timezone_name is not None:
        time_zone_name = snapshot.appliance_runtime.timezone_name
        if firewalla_time_zone := await dt_util.async_get_time_zone(time_zone_name):
            return firewalla_time_zone, time_zone_name

    time_zone = await dt_util.async_get_time_zone(hass.config.time_zone) or UTC
    return time_zone, getattr(time_zone, "key", None) or hass.config.time_zone


async def _async_handle_get_time_usage(call: ServiceCall) -> JsonObjectType:
    """Return one normalized time-usage report from the local runtime."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    begin_input = cast(datetime, call.data[SERVICE_FIELD_USAGE_HISTORY_BEGIN])
    end_input = cast(datetime, call.data[SERVICE_FIELD_USAGE_HISTORY_END])
    begin_utc = dt_util.as_utc(begin_input)
    end_utc = dt_util.as_utc(end_input)
    time_zone, time_zone_name = await _async_resolve_report_time_zone(call.hass, entry)
    if end_utc <= begin_utc:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_TIME_USAGE_END_BEFORE_BEGIN,
        )

    target = _resolve_usage_history_target(
        entry,
        selection=_select_report_scope(call),
    )
    (
        detail,
        requested_sections,
        applied_sections,
        requested_include,
        applied_include,
        app_ids,
    ) = _resolve_time_usage_inputs(call)

    try:
        usage_history = (
            await entry.runtime_data.integration_manager.async_get_usage_history(
                target=target,
                begin_timestamp=int(begin_utc.timestamp()),
                end_timestamp=int(end_utc.timestamp()),
                granularity=cast(
                    str,
                    call.data[SERVICE_FIELD_USAGE_HISTORY_GRANULARITY],
                ),
                include_intervals="intervals" in applied_include,
                app_ids=app_ids,
            )
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Failed to read time usage report",
            translation_key=TRANS_KEY_EXCEPTION_TIME_USAGE_FAILED,
        )

    return {
        **_serialize_usage_history_view(
            usage_history,
            time_zone=time_zone,
            time_zone_name=time_zone_name,
            detail=detail,
            requested_sections=requested_sections,
            applied_sections=applied_sections,
            requested_include=requested_include,
            applied_include=applied_include,
        ),
    }


def _resolve_wan_usage_inputs(
    call: ServiceCall,
) -> tuple[
    tuple[str, ...],
    str | None,
    int,
    str,
    tuple[str, ...],
    tuple[str, ...],
    tuple[FirewallaReportWarning, ...],
    tuple[str, ...],
]:
    """Resolve and validate WAN data-usage service inputs."""
    raw_current_periods = call.data.get(SERVICE_FIELD_CURRENT_PERIODS)
    history_period = cast(str | None, call.data.get(SERVICE_FIELD_HISTORY_PERIOD))
    history_count = cast(int, call.data[SERVICE_FIELD_HISTORY_COUNT])
    detail = cast(str, call.data[SERVICE_FIELD_DETAIL])
    requested_include = _normalize_report_include(
        call.data.get(SERVICE_FIELD_INCLUDE),
        allowed=("history", "subperiods"),
    )

    current_periods = (
        tuple(str(period) for period in cast(list[str], raw_current_periods))
        if raw_current_periods is not None
        else (() if history_count > 0 else DEFAULT_WAN_USAGE_CURRENT_PERIODS)
    )

    if history_count > 0 and history_period is None:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_WAN_USAGE_HISTORY_PERIOD_REQUIRED,
        )

    warnings: list[FirewallaReportWarning] = []
    unavailable_sections: list[str] = []
    applied_include: list[str] = []

    if history_count > 0:
        applied_include.append("history")
    elif "history" in requested_include:
        unavailable_sections.append("history")
        warnings.append(
            FirewallaReportWarning(
                code="history_not_available",
                message="History was requested but history_count is 0",
            )
        )

    subperiods_requested = detail == "full" or "subperiods" in requested_include
    if subperiods_requested:
        if (
            "month" in current_periods
            or "week" in current_periods
            or (history_period in {"month", "week"} and history_count > 0)
        ):
            applied_include.append("subperiods")
        else:
            unavailable_sections.append("subperiods")
            warnings.append(
                FirewallaReportWarning(
                    code="subperiods_not_available",
                    message=(
                        "Subperiod breakdowns are only available for month "
                        "or week usage rows"
                    ),
                )
            )

    return (
        current_periods,
        history_period,
        history_count,
        detail,
        requested_include,
        tuple(applied_include),
        tuple(warnings),
        tuple(unavailable_sections),
    )


def _iter_wan_usage_rows(
    reports: Sequence[FirewallaWanDataUsageReport],
) -> list[FirewallaWanDataUsageRow]:
    """Return all WAN data-usage rows included in the current response."""
    rows: list[FirewallaWanDataUsageRow] = []
    for report in reports:
        for current_row in (
            report.current_month,
            report.current_week,
            report.current_day,
        ):
            if current_row is not None:
                rows.append(current_row)
        rows.extend(report.history_months)
        rows.extend(report.history_weeks)
        rows.extend(report.history_days)
    return rows


def _build_wan_usage_time_basis(
    reports: Sequence[FirewallaWanDataUsageReport],
    *,
    time_zone_name: str,
) -> FirewallaReportTimeBasis:
    """Build the top-level time-basis object for WAN usage reports."""
    rows = _iter_wan_usage_rows(reports)
    begin_values = [
        row.time_period.begin_timestamp
        for row in rows
        if row.time_period.begin_timestamp is not None
    ]
    end_values = [
        row.time_period.end_timestamp
        for row in rows
        if row.time_period.end_timestamp is not None
    ]
    anchor_values = [
        row.time_period.anchor_timestamp
        for row in rows
        if row.time_period.anchor_timestamp is not None
    ]

    return FirewallaReportTimeBasis(
        kind="period_bundle",
        label="Current and historical WAN usage periods",
        begin_timestamp=min(begin_values) if begin_values else None,
        end_timestamp=max(end_values) if end_values else None,
        anchor_timestamp=max(anchor_values) if anchor_values else None,
        is_partial=any(row.time_period.is_partial for row in rows) if rows else None,
        boundary_source="firewalla_periods",
        time_zone=time_zone_name,
    )


async def _async_handle_get_wan_usage(call: ServiceCall) -> JsonObjectType:
    """Return one normalized WAN data-usage report from direct local reads."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    refresh_requested = cast(bool, call.data[SERVICE_FIELD_REFRESH])
    if refresh_requested:
        await _async_refresh_runtime_state(entry)

    wan = _resolve_requested_wan(
        entry,
        wan_uuid=call.data.get(SERVICE_FIELD_WAN_UUID),
        wan_name=call.data.get(SERVICE_FIELD_WAN_NAME),
        required=False,
    )
    (
        current_periods,
        history_period,
        history_count,
        detail,
        requested_include,
        applied_include,
        warnings,
        unavailable_sections,
    ) = _resolve_wan_usage_inputs(call)
    time_zone, time_zone_name = await _async_resolve_report_time_zone(call.hass, entry)
    integration_manager = entry.runtime_data.integration_manager
    manager_detail = (
        "daily" if ("subperiods" in applied_include or detail == "full") else "summary"
    )

    try:
        usage_reports = await integration_manager.async_get_wan_usage_reports(
            wan_uuid=wan.uuid if wan is not None else None,
            current_periods=current_periods,
            history_period=history_period,
            history_count=history_count,
            detail=manager_detail,
            time_zone=time_zone,
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Failed to read WAN data usage",
            translation_key=TRANS_KEY_EXCEPTION_WAN_USAGE_FAILED,
        )
    serialized_reports: list[JsonValueType] = [
        _serialize_wan_usage_report(report, time_zone=time_zone)
        for report in usage_reports
    ]
    provenance: list[FirewallaReportProvenance] = [
        FirewallaReportProvenance(
            section="reports",
            source="direct",
            source_field="monthlyDataUsageOnWans",
            note="Current and history rows come from direct WAN usage payloads",
        )
    ]
    if "history" in applied_include:
        provenance.append(
            FirewallaReportProvenance(
                section="reports.history",
                source="direct",
                source_field="last12MonthlyDataUsageOnWans",
                note="History rows appear only when history_count is greater than zero",
            )
        )
    if "subperiods" in applied_include:
        provenance.append(
            FirewallaReportProvenance(
                section="reports.current.subperiods",
                source="derived",
                source_field="monthlyDataUsageOnWans",
                note=(
                    "Nested week and day breakdowns are derived from current "
                    "WAN usage samples"
                ),
            )
        )
    time_basis = _build_wan_usage_time_basis(
        usage_reports,
        time_zone_name=time_zone_name,
    )

    return {
        "refreshed": refresh_requested,
        "target": _serialize_report_target(
            FirewallaReportTarget(
                kind=TARGET_KIND_NETWORK,
                network_kind=FirewallaNetworkKind.WAN.value,
                # Null id means every WAN, which is what the query covers; the
                # narrowing is expressed by absence rather than by a second kind.
                id=wan.uuid if wan is not None else None,
                name=wan.name if wan is not None else None,
            )
        ),
        "query": {
            "detail": detail,
            "include": list(requested_include),
            "time_zone": time_zone_name,
            "refresh": refresh_requested,
            "current_periods": list(current_periods),
            "history_period": history_period,
            "history_count": history_count,
        },
        "time_basis": _serialize_report_time_basis(time_basis, time_zone=time_zone),
        "summary": {
            "wan_count": len(serialized_reports),
            "current_periods": list(current_periods),
            "history_period": history_period,
            "history_count": history_count,
            "includes_history": "history" in applied_include,
            "includes_subperiods": "subperiods" in applied_include,
        },
        "sections": {
            "reports": serialized_reports,
        },
        "metadata": _serialize_report_metadata(
            applied={
                "detail": detail,
                "include": list(applied_include),
            },
            warnings=warnings,
            unavailable_sections=unavailable_sections,
            provenance=tuple(provenance),
        ),
    }


async def _async_handle_get_flow_report(call: ServiceCall) -> JsonObjectType:
    """Return one flow report for the requested host, group, or user."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    refresh_requested = cast(bool, call.data[SERVICE_FIELD_REFRESH])
    if refresh_requested:
        await _async_refresh_runtime_state(entry)

    selection = _select_report_scope(call)
    target = _resolve_flow_report_target(entry, selection=selection)

    detail = cast(str, call.data[SERVICE_FIELD_DETAIL])
    include_records = detail == DETAIL_FULL
    time_zone, time_zone_name = await _async_resolve_report_time_zone(call.hass, entry)

    try:
        view = await entry.runtime_data.flow_manager.async_get_report(
            # The protocol pair, which is the affiliated tag for a user.
            target_type=target.request_type,
            target=target.request_target,
            window_hours=cast(int, call.data[SERVICE_FIELD_WINDOW_HOURS]),
            include_summary=True,
            include_blocked_records=include_records,
            include_flow_records=include_records,
            fetch_all_records=cast(bool, call.data[SERVICE_FIELD_FETCH_ALL_RECORDS]),
            page_size=cast(int, call.data[SERVICE_FIELD_RECORD_COUNT]),
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Failed to read flow report",
            translation_key=TRANS_KEY_EXCEPTION_FLOW_REPORT_FAILED,
        )

    return _serialize_flow_report(
        entry,
        view=view,
        target=target,
        selection=selection,
        detail=detail,
        window_hours=cast(int, call.data[SERVICE_FIELD_WINDOW_HOURS]),
        record_count=cast(int, call.data[SERVICE_FIELD_RECORD_COUNT]),
        fetch_all_records=cast(bool, call.data[SERVICE_FIELD_FETCH_ALL_RECORDS]),
        requested_include=_normalize_report_include(
            call.data.get(SERVICE_FIELD_INCLUDE),
            allowed=(FLOW_REPORT_INCLUDE_HOST_DETAIL,),
        ),
        refresh_requested=refresh_requested,
        requested_at=int(dt_util.utcnow().timestamp()),
        time_zone=time_zone,
        time_zone_name=time_zone_name,
    )


async def _async_handle_get_network_config(call: ServiceCall) -> JsonObjectType:
    """Return one configuration-oriented report for the requested segment."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    refresh_requested = cast(bool, call.data[SERVICE_FIELD_REFRESH])
    if refresh_requested:
        await _async_refresh_runtime_state(entry)

    network = _resolve_requested_network_required(
        entry,
        network_uuid=call.data.get(SERVICE_FIELD_NETWORK_UUID),
        network_name=call.data.get(SERVICE_FIELD_NETWORK_NAME),
    )

    # The unified network model carries the geometry/usage/advanced-option
    # fields surfaced alongside the item=intf segment view.
    full_network = _require_full_network(entry, network)

    try:
        network_views = (
            await entry.runtime_data.integration_manager.async_get_network_interfaces(
                network_uuid=network.uuid,
            )
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Failed to read network config",
            translation_key=TRANS_KEY_EXCEPTION_NETWORK_CONFIG_FAILED,
        )

    if not network_views:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_NETWORK_NOT_FOUND,
            translation_placeholders={TRANS_PLACEHOLDER_NETWORK_UUID: network.uuid},
        )

    return _serialize_network_config(
        entry,
        view=network_views[0],
        network=full_network,
        refresh_requested=refresh_requested,
        applied_include=_normalize_report_include(
            call.data.get(SERVICE_FIELD_INCLUDE),
            allowed=("hosts",),
        ),
    )


async def _async_handle_get_network_usage(call: ServiceCall) -> JsonObjectType:
    """Return one usage-oriented report for the requested segment."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    refresh_requested = cast(bool, call.data[SERVICE_FIELD_REFRESH])
    if refresh_requested:
        await _async_refresh_runtime_state(entry)

    network = _resolve_requested_network_required(
        entry,
        network_uuid=call.data.get(SERVICE_FIELD_NETWORK_UUID),
        network_name=call.data.get(SERVICE_FIELD_NETWORK_NAME),
    )
    window = cast(str, call.data[SERVICE_FIELD_WINDOW])
    top_n = cast(int, call.data[SERVICE_FIELD_TOP_N])
    requested_include = _normalize_report_include(
        call.data.get(SERVICE_FIELD_INCLUDE),
        allowed=("series",),
    )
    time_zone, time_zone_name = await _async_resolve_report_time_zone(call.hass, entry)
    full_network = _require_full_network(entry, network)

    try:
        network_views = (
            await entry.runtime_data.integration_manager.async_get_network_interfaces(
                network_uuid=network.uuid,
            )
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Failed to read network segment usage",
            translation_key=TRANS_KEY_EXCEPTION_NETWORK_USAGE_FAILED,
        )

    if not network_views:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_NETWORK_NOT_FOUND,
            translation_placeholders={TRANS_PLACEHOLDER_NETWORK_UUID: network.uuid},
        )

    return _serialize_network_usage(
        entry,
        view=network_views[0],
        network=full_network,
        refresh_requested=refresh_requested,
        window=window,
        top_n=top_n,
        requested_include=requested_include,
        applied_include=requested_include,
        time_zone=time_zone,
        time_zone_name=time_zone_name,
    )


async def _async_handle_get_wan_events(call: ServiceCall) -> JsonObjectType:
    """Return normalized WAN health events from the local runtime."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )

    wan = _resolve_requested_wan(
        entry,
        wan_uuid=call.data.get(SERVICE_FIELD_WAN_UUID),
        wan_name=call.data.get(SERVICE_FIELD_WAN_NAME),
        required=False,
    )
    limit = cast(int, call.data[SERVICE_FIELD_LIMIT])
    offset = cast(int, call.data[SERVICE_FIELD_OFFSET])
    time_zone, time_zone_name = await _async_resolve_report_time_zone(call.hass, entry)

    try:
        events = await entry.runtime_data.integration_manager.async_get_wan_events(
            wan_uuid=wan.uuid if wan is not None else None,
            limit=limit,
            offset=offset,
            window_days=cast(int, call.data[SERVICE_FIELD_WINDOW_DAYS]),
            include_dns=cast(bool, call.data[SERVICE_FIELD_INCLUDE_DNS]),
        )
    except FirewallaApiError as err:
        _raise_runtime_service_error(
            err,
            log_message="Failed to read WAN events",
            translation_key=TRANS_KEY_EXCEPTION_WAN_EVENTS_FAILED,
        )

    serialized_events: list[JsonValueType] = [
        _serialize_wan_event(event) for event in events
    ]

    window_days = cast(int, call.data[SERVICE_FIELD_WINDOW_DAYS])
    return {
        "wan": _serialize_wan_interface(wan) if wan is not None else None,
        "query": {
            "limit": limit,
            "offset": offset,
            "window_days": window_days,
            "include_dns": cast(bool, call.data[SERVICE_FIELD_INCLUDE_DNS]),
        },
        "count": len(serialized_events),
        "results": serialized_events,
        # Every sibling report carries these. Without them an empty result is
        # indistinguishable from a failed or bounded read, and this service can
        # legitimately return nothing -- a quiet week is a real answer, not an
        # error -- so the caller has to be able to tell the two apart.
        "time_basis": _serialize_report_time_basis(
            FirewallaReportTimeBasis(
                kind="event_window",
                label=f"WAN events in the last {window_days} days",
                boundary_source="query_window",
                is_partial=True,
                time_zone=time_zone_name,
            ),
            time_zone=time_zone,
        ),
        "metadata": _serialize_report_metadata(
            applied={
                "limit": limit,
                "offset": offset,
                "window_days": window_days,
                "include_dns": cast(bool, call.data[SERVICE_FIELD_INCLUDE_DNS]),
            },
            warnings=(
                (
                    FirewallaReportWarning(
                        code="no_wan_events",
                        message=(
                            "No WAN link-state or quality events were recorded in "
                            f"the last {window_days} days. This is a quiet period, "
                            "not a failed read: the window was searched and the box "
                            "returned nothing."
                        ),
                    ),
                )
                if not serialized_events
                else ()
            ),
            provenance=(
                FirewallaReportProvenance(
                    section="events",
                    source="direct",
                    source_field="item=events",
                    note=(
                        "Link-state and quality events come from the box's event "
                        "timeline; its DNS health probe is excluded unless "
                        "include_dns is set"
                    ),
                ),
            ),
        ),
    }


async def _async_handle_pause_rule(call: ServiceCall) -> None:
    """Pause one managed rule target.

    Support indefinite, duration-based, and explicit resume-time pauses.
    """
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    await _async_refresh_runtime_state(entry)

    rule_id = call.data[SERVICE_FIELD_RULE_ID]
    duration = call.data.get(SERVICE_FIELD_RULE_DURATION)
    resume_at = call.data.get(SERVICE_FIELD_RULE_RESUME_AT)

    if not entry.runtime_data.rule_manager.has_rule_target(rule_id):
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_RULE_NOT_FOUND,
            translation_placeholders={TRANS_PLACEHOLDER_RULE_ID: rule_id},
        )

    if duration is not None and resume_at is not None:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_PAUSE_RULE_TIMING_CONFLICT,
        )

    resume_ts: int | None = None

    if duration is not None:
        try:
            duration_seconds = parse_duration_to_seconds(duration)
        except ValueError as err:
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_INVALID_DURATION,
                translation_placeholders={TRANS_PLACEHOLDER_DURATION: duration},
            ) from err

        resume_ts = int(dt_util.utcnow().timestamp()) + duration_seconds

    elif isinstance(resume_at, datetime):
        resume_at_utc = dt_util.as_utc(resume_at)
        if resume_at_utc <= dt_util.utcnow():
            raise _service_validation_error(
                translation_key=TRANS_KEY_EXCEPTION_RESUME_AT_IN_PAST,
            )
        resume_ts = int(resume_at_utc.timestamp())

    await entry.runtime_data.rule_manager.async_pause_rule(rule_id, resume_ts)


async def _async_handle_resume_rule(call: ServiceCall) -> None:
    """Resume one managed rule target immediately."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    await _async_refresh_runtime_state(entry)

    rule_id = call.data[SERVICE_FIELD_RULE_ID]

    if not entry.runtime_data.rule_manager.has_rule_target(rule_id):
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_RULE_NOT_FOUND,
            translation_placeholders={TRANS_PLACEHOLDER_RULE_ID: rule_id},
        )

    await entry.runtime_data.rule_manager.async_resume_rule(rule_id)


async def _async_handle_set_ssid_paused(call: ServiceCall) -> None:
    """Pause or resume one AP7 SSID profile."""
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    await _async_refresh_runtime_state(entry)

    profile_uuid_or_ssid = call.data[SERVICE_FIELD_SSID_PROFILE_ID]
    enabled = call.data[SERVICE_FIELD_ENABLED]

    wireless_manager = entry.runtime_data.wireless_manager
    profile = wireless_manager.resolve_ssid_profile(profile_uuid_or_ssid)
    if profile is None:
        raise _service_validation_error(
            translation_key=TRANS_KEY_EXCEPTION_SSID_PROFILE_NOT_FOUND,
            translation_placeholders={
                TRANS_PLACEHOLDER_SSID_PROFILE_ID: profile_uuid_or_ssid
            },
        )

    await wireless_manager.async_set_ssid_paused(
        profile.profile_uuid,
        paused=not enabled,
    )


async def _async_handle_get_wireless_status(call: ServiceCall) -> JsonObjectType:
    """Return the current Firewalla wireless configuration as structured data.

    For Firewalla boxes with AP7 access points, this returns the per-SSID
    profiles (SSID, band, encryption, paused state, VLAN, interface) and
    the per-access-point assets (name, model, channels, LED). For boxes
    without AP7s, the returned sections are empty.

    Reads the cached snapshot unless the caller asks for a poll. This handler
    used to refresh unconditionally, with no way for a caller to opt out, so every
    read paid for a full box poll to learn something that changes when the user
    changes it and not otherwise.
    """
    entry = _get_loaded_entry(
        call.hass,
        entry_id=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_ID),
        entry_name=call.data.get(SERVICE_FIELD_CONFIG_ENTRY_NAME),
    )
    if cast(bool, call.data.get(SERVICE_FIELD_REFRESH, False)):
        await _async_refresh_runtime_state(entry)
    return entry.runtime_data.wireless_manager.get_wireless_status()


type FirewallaServiceHandler = Callable[
    [ServiceCall],
    Coroutine[Any, Any, ServiceResponse | EntityServiceResponse]
    | ServiceResponse
    | EntityServiceResponse
    | None,
]

type FirewallaServiceRegistration = tuple[
    str,
    FirewallaServiceHandler,
    vol.Schema,
    SupportsResponse,
    bool,
]

_SERVICE_REGISTRATIONS: tuple[FirewallaServiceRegistration, ...] = (
    (
        SERVICE_GET_RUNTIME_INVENTORY,
        _async_handle_get_runtime_inventory,
        GET_RUNTIME_INVENTORY_SCHEMA,
        SupportsResponse.ONLY,
        True,
    ),
    (
        SERVICE_GET_HOSTS,
        _async_handle_get_hosts,
        GET_HOSTS_SCHEMA,
        SupportsResponse.ONLY,
        False,
    ),
    (
        SERVICE_GET_NETWORK_CONFIG,
        _async_handle_get_network_config,
        GET_NETWORK_CONFIG_SCHEMA,
        SupportsResponse.ONLY,
        False,
    ),
    (
        SERVICE_GET_NETWORK_USAGE,
        _async_handle_get_network_usage,
        GET_NETWORK_USAGE_SCHEMA,
        SupportsResponse.ONLY,
        False,
    ),
    (
        SERVICE_RUN_INTERNET_SPEED_TEST,
        _async_handle_run_internet_speed_test,
        RUN_INTERNET_SPEED_TEST_SCHEMA,
        SupportsResponse.ONLY,
        True,
    ),
    (
        SERVICE_WAKE_HOST,
        _async_handle_wake_host,
        WAKE_HOST_SCHEMA,
        SupportsResponse.ONLY,
        True,
    ),
    (
        SERVICE_DELETE_HOST,
        _async_handle_delete_host,
        DELETE_HOST_SCHEMA,
        SupportsResponse.ONLY,
        True,
    ),
    (
        SERVICE_SET_HOST_NAME,
        _async_handle_set_host_name,
        SET_HOST_NAME_SCHEMA,
        SupportsResponse.ONLY,
        True,
    ),
    (
        SERVICE_SET_HOST_DNS_HOSTNAME,
        _async_handle_set_host_dns_hostname,
        SET_HOST_DNS_HOSTNAME_SCHEMA,
        SupportsResponse.ONLY,
        True,
    ),
    (
        SERVICE_SET_HOST_DEVICE_TYPE,
        _async_handle_set_host_device_type,
        SET_HOST_DEVICE_TYPE_SCHEMA,
        SupportsResponse.ONLY,
        True,
    ),
    (
        SERVICE_SET_HOST_NOTIFY_WHEN_NEXT_ONLINE,
        _async_handle_set_host_notify_when_next_online,
        SET_HOST_NOTIFY_WHEN_NEXT_ONLINE_SCHEMA,
        SupportsResponse.ONLY,
        True,
    ),
    (
        SERVICE_SET_HOST_NOTIFY_WHEN_NEXT_OFFLINE,
        _async_handle_set_host_notify_when_next_offline,
        SET_HOST_NOTIFY_WHEN_NEXT_OFFLINE_SCHEMA,
        SupportsResponse.ONLY,
        True,
    ),
    (
        SERVICE_SET_HOST_MONITORING,
        _async_handle_set_host_monitoring,
        SET_HOST_MONITORING_SCHEMA,
        SupportsResponse.ONLY,
        True,
    ),
    (
        SERVICE_SET_HOST_EMERGENCY_ACCESS,
        _async_handle_set_host_emergency_access,
        SET_HOST_EMERGENCY_ACCESS_SCHEMA,
        SupportsResponse.ONLY,
        True,
    ),
    (
        SERVICE_SET_HOST_DHCP_RESERVATION,
        _async_handle_set_host_dhcp_reservation,
        SET_HOST_DHCP_RESERVATION_SCHEMA,
        SupportsResponse.ONLY,
        True,
    ),
    (
        SERVICE_SET_HOST_MEMBERSHIP,
        _async_handle_set_host_membership,
        SET_HOST_MEMBERSHIP_SCHEMA,
        SupportsResponse.ONLY,
        True,
    ),
    (
        SERVICE_GET_SPEED_TESTS,
        _async_handle_get_speed_tests,
        GET_SPEED_TESTS_SCHEMA,
        SupportsResponse.ONLY,
        False,
    ),
    (
        SERVICE_GET_INTERNET_QUALITY,
        _async_handle_get_internet_quality,
        GET_INTERNET_QUALITY_SCHEMA,
        SupportsResponse.ONLY,
        False,
    ),
    (
        SERVICE_GET_LIVE_THROUGHPUT,
        _async_handle_get_live_throughput,
        GET_LIVE_THROUGHPUT_SCHEMA,
        SupportsResponse.ONLY,
        False,
    ),
    (
        SERVICE_GET_TIME_USAGE,
        _async_handle_get_time_usage,
        GET_TIME_USAGE_SCHEMA,
        SupportsResponse.ONLY,
        False,
    ),
    (
        SERVICE_GET_WAN_USAGE,
        _async_handle_get_wan_usage,
        GET_WAN_USAGE_SCHEMA,
        SupportsResponse.ONLY,
        False,
    ),
    (
        SERVICE_GET_WAN_EVENTS,
        _async_handle_get_wan_events,
        GET_WAN_EVENTS_SCHEMA,
        SupportsResponse.ONLY,
        False,
    ),
    (
        SERVICE_PAUSE_RULE,
        _async_handle_pause_rule,
        PAUSE_RULE_SCHEMA,
        SupportsResponse.NONE,
        True,
    ),
    (
        SERVICE_RESUME_RULE,
        _async_handle_resume_rule,
        RESUME_RULE_SCHEMA,
        SupportsResponse.NONE,
        True,
    ),
    (
        SERVICE_SET_SSID_PAUSED,
        _async_handle_set_ssid_paused,
        SET_SSID_PAUSED_SCHEMA,
        SupportsResponse.NONE,
        True,
    ),
    (
        SERVICE_GET_WIRELESS_STATUS,
        _async_handle_get_wireless_status,
        GET_WIRELESS_STATUS_SCHEMA,
        SupportsResponse.ONLY,
        False,
    ),
    (
        SERVICE_GET_ALARMS,
        _async_handle_get_alarms,
        GET_ALARMS_SCHEMA,
        SupportsResponse.ONLY,
        False,
    ),
    (
        SERVICE_GET_RULES,
        _async_handle_get_rules,
        GET_RULES_SCHEMA,
        SupportsResponse.ONLY,
        False,
    ),
    (
        SERVICE_GET_SYSTEM_OVERVIEW,
        _async_handle_get_system_overview,
        GET_SYSTEM_OVERVIEW_SCHEMA,
        SupportsResponse.ONLY,
        False,
    ),
    (
        SERVICE_GET_FLOW_REPORT,
        _async_handle_get_flow_report,
        GET_FLOW_REPORT_SCHEMA,
        SupportsResponse.ONLY,
        False,
    ),
    (
        SERVICE_SYNC_RUNTIME,
        _async_handle_sync_runtime,
        SYNC_RUNTIME_SCHEMA,
        SupportsResponse.ONLY,
        False,
    ),
    (
        SERVICE_CREATE_RULE,
        _async_handle_create_rule,
        CREATE_RULE_SCHEMA,
        SupportsResponse.ONLY,
        True,
    ),
    (
        SERVICE_ARCHIVE_ALARMS,
        _async_handle_archive_alarms,
        ARCHIVE_ALARMS_SCHEMA,
        SupportsResponse.NONE,
        True,
    ),
    (
        SERVICE_DELETE_ALARMS,
        _async_handle_delete_alarms,
        DELETE_ALARMS_SCHEMA,
        SupportsResponse.NONE,
        True,
    ),
    (
        SERVICE_MUTE_ALARM,
        _async_handle_mute_alarm,
        MUTE_ALARM_SCHEMA,
        SupportsResponse.NONE,
        True,
    ),
    (
        SERVICE_UNMUTE_ALARM,
        _async_handle_unmute_alarm,
        UNMUTE_ALARM_SCHEMA,
        SupportsResponse.NONE,
        True,
    ),
    (
        SERVICE_DELETE_RULE,
        _async_handle_delete_rule,
        DELETE_RULE_SCHEMA,
        SupportsResponse.NONE,
        True,
    ),
)


def _async_register_service(
    hass: HomeAssistant,
    *,
    service: str,
    handler: FirewallaServiceHandler,
    schema: vol.Schema,
    supports_response: SupportsResponse,
    admin: bool,
) -> None:
    """Register one Firewalla Local service."""
    if admin:
        async_register_admin_service(
            hass,
            DOMAIN,
            service,
            handler,
            schema=schema,
            supports_response=supports_response,
        )
        return

    hass.services.async_register(
        DOMAIN,
        service,
        handler,
        schema=schema,
        supports_response=supports_response,
    )


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register Firewalla Local services."""
    for service, handler, schema, supports_response, admin in _SERVICE_REGISTRATIONS:
        _async_register_service(
            hass,
            service=service,
            handler=handler,
            schema=schema,
            supports_response=supports_response,
            admin=admin,
        )


def async_remove_services(hass: HomeAssistant) -> None:
    """Remove Firewalla Local services."""
    for service, _, _, _, _ in _SERVICE_REGISTRATIONS:
        if hass.services.has_service(DOMAIN, service):
            hass.services.async_remove(DOMAIN, service)
