"""Strictly local Firewalla runtime client."""

# pylint: disable=too-many-lines

from __future__ import annotations

import json
import logging
import sys
import time
import uuid
from datetime import datetime
from typing import Final

from aiohttp import ClientSession
from aiohttp.client_exceptions import ClientError

from ..const import (
    DEFAULT_INIT_TARGET,
    FIREWALLA_PROTOCOL_CLIENT_ID,
    FIREWALLA_PROTOCOL_CLIENT_VERSION,
    LOGGER,
    MAX_FLOW_LOG_PAGE_SIZE,
    MIN_FLOW_LOG_PAGE_SIZE,
    MembershipKind,
)
from ..const import (
    TAG_REF_PREFIX_DEVICE as _RAW_TAG_PREFIX_DEVICE,
)
from ..const import (
    TAG_REF_PREFIX_GROUP as _RAW_TAG_PREFIX_GROUP,
)
from ..const import (
    TAG_REF_PREFIX_NETWORK as _RAW_TAG_PREFIX_NETWORK,
)
from ..const import (
    TAG_REF_PREFIX_USER as _RAW_TAG_PREFIX_USER,
)
from ..const import (
    TAG_REF_PREFIX_USER_ALT as _RAW_TAG_PREFIX_USER_ALT,
)
from ..const import (
    TAG_REF_SEPARATOR as _RAW_TAG_SEPARATOR,
)
from ..models import (
    FirewallaAlarm,
    FirewallaAlarmException,
    FirewallaApplianceIdentityInput,
    FirewallaApplianceRuntimeInput,
    FirewallaDiskUsageInput,
    FirewallaFlowRecord,
    FirewallaGroupRuntime,
    FirewallaHostRuntime,
    FirewallaHostVpnClient,
    FirewallaInternetQualitySample,
    FirewallaPolicyRule,
    FirewallaRuleTemplate,
    FirewallaRuntimeSnapshot,
    FirewallaSpeedTestRecord,
    FirewallaUserAppUsage,
    FirewallaUserRuntime,
)
from ..utils.flow import build_flow_record
from ..utils.host_policy import (
    resolve_host_policy_emergency_access,
    resolve_host_policy_monitoring,
)
from ..utils.mac import normalize_mac_address
from ..utils.network import build_network_inventory
from ..utils.values import (
    normalized_bool,
    normalized_epoch_seconds,
    normalized_float,
    normalized_int,
    normalized_integral_int,
    normalized_packet_loss_percent,
)
from .crypto import aes256_cbc_decrypt_from_base64, aes256_cbc_encrypt_to_base64
from .exceptions import (
    FirewallaApiError,
    FirewallaAuthError,
    FirewallaConnectionError,
    FirewallaLocalRuntimeNotReadyError,
    FirewallaProtocolError,
    FirewallaValidationError,
)
from .models import FlowLogPage

_FWMESSAGE_TYPE_MSG: Final = "msg"
_FWMESSAGE_TYPE_JSONDATA: Final = "jsondata"
_FWMESSAGE_OBJECT_TYPE_JSONMSG: Final = "jsonmsg"
_FWMESSAGE_LANGUAGE_ENGLISH: Final = "en"
_FWMESSAGE_TIMEZONE_UTC: Final = "UTC"

_RAW_MESSAGE_KEY: Final = "message"
_RAW_MESSAGE_ERROR_KEY: Final = "error"
_RAW_MESSAGE_DATA_KEY: Final = "data"
_RAW_MESSAGE_CODE_KEY: Final = "code"
_RAW_MESSAGE_TIMESTAMP_KEY: Final = "timestamp"

_COMMAND_MESSAGE_TYPE: Final = "cmd"
_GET_MESSAGE_TYPE: Final = "get"
_INIT_MESSAGE_TYPE: Final = "init"
_SET_MESSAGE_TYPE: Final = "set"
_PAIRING_COMMAND_TIMEOUT_KEY: Final = "COMMAND_TIMEOUT"
_WIRELESS_WRITE_TIMEOUT_SECONDS: Final = 90
_WIRELESS_WRITE_LAN_ONLY_KEY: Final = "LAN_ONLY"
_WIRELESS_WRITE_LAN_ONLY_VALUE: Final = 1
_PAIRING_DAP_OPS_KEY: Final = "dapOps"
_PAIRING_FWAPC_OPS_KEY: Final = "fwapcOps"
_FWAPC_OP_STATION_CONTROLS: Final = ("stationControls", "/config/stations")
_FWAPC_OP_SWITCH_TOPOLOGY: Final = ("switchTopology", "/status/wired_station")
_FWAPC_OP_SWITCH_INFO: Final = ("switchInfo", "/status/switch")
_FWAPC_OP_COUNTRY: Final = ("fwapcCountry", "/config/country")
_RUNTIME_FWAPC_OPS: Final = (_FWAPC_OP_SWITCH_TOPOLOGY, _FWAPC_OP_SWITCH_INFO)
_PAIRING_FWAPC_OPS: Final = (
    _FWAPC_OP_STATION_CONTROLS,
    _FWAPC_OP_SWITCH_TOPOLOGY,
    _FWAPC_OP_SWITCH_INFO,
    _FWAPC_OP_COUNTRY,
)
_PAIRING_EMBEDDED_OPS_KEY: Final = "embeddedOps"
_PAIRING_HTTP_METHOD_KEY: Final = "method"
_PAIRING_HTTP_PATH_KEY: Final = "path"
_PAIRING_HTTP_BODY_KEY: Final = "body"
_PAIRING_HTTP_RESULT_KEY: Final = "key"
_PAIRING_VALUE_KEY: Final = "value"
_PAIRING_TIMEOUT_SECONDS: Final = 15
_PAIRING_EMBEDDED_OPS_ITEM_EVENTS: Final = "events"
_PAIRING_EMBEDDED_OPS_KEY_EVENTS: Final = "latest24MainNetworkEvents"
_PAIRING_EMBEDDED_OPS_EVENT_TYPE_ACTION: Final = "action"
_PAIRING_EMBEDDED_OPS_EVENT_TYPE_STATE: Final = "state"
_PAIRING_EMBEDDED_OPS_SUB_TYPE_SYSTEM_REBOOT: Final = "system_reboot"
_PAIRING_EMBEDDED_OPS_SUB_TYPE_DUALWAN_STATE: Final = "dualwan_state"
_PAIRING_EMBEDDED_OPS_SUB_TYPE_WAN_STATE: Final = "wan_state"
_HTTP_CONNECTION_HEADER: Final = "Connection"
_HTTP_CONNECTION_CLOSE_VALUE: Final = "close"
_COMMAND_ITEM_KEY: Final = "item"
_COMMAND_VALUE_KEY: Final = "value"

# Flow reporting. Three queries share a target of a tag id or a host id and differ
# in `item` and in which parameters they accept. Verified against the app's own
# requests and by live probe on 2026-10-04.
_FLOW_API_VERSION: Final = 2
_FLOW_LOG_ITEM: Final = "flows"
_FLOW_BLOCK_LOG_ITEM: Final = "auditLogs"
_FLOW_TARGET_TYPES: Final = ("tag", "host")
_RAW_FLOW_API_VER_KEY: Final = "apiVer"
_RAW_FLOW_AUDIT_KEY: Final = "audit"
_RAW_FLOW_CATEGORY_KEY: Final = "category"
_RAW_FLOW_COUNT_KEY: Final = "count"
_RAW_FLOW_END_KEY: Final = "end"
_RAW_FLOW_ETS_KEY: Final = "ets"
_RAW_FLOW_EXCLUDE_KEY: Final = "exclude"
_RAW_FLOW_HOURBLOCK_KEY: Final = "hourblock"
_RAW_FLOW_LOCAL_KEY: Final = "local"
_RAW_FLOW_START_KEY: Final = "start"
_RAW_FLOW_TS_KEY: Final = "ts"
# The same wire key names the flow target type and the user-scope type. They are
# different concepts that collide on the name, so each keeps its own constant.
_RAW_FLOW_TARGET_TYPE_KEY: Final = "type"
_RAW_FLOW_RECORDS_KEY: Final = "flows"
_RAW_FLOW_BLOCK_RECORDS_KEY: Final = "logs"
_RAW_FLOW_NEXT_CURSOR_KEY: Final = "nextTs"

# The box honours a positive `count` up to MAX_FLOW_LOG_PAGE_SIZE and silently
# caps anything larger, so a bigger request buys no more rows. Below
# MIN_FLOW_LOG_PAGE_SIZE its behaviour is undefined rather than merely small --
# measured: `count: 1` returned zero rows while `count: 0` returned 100 -- and a
# non-positive value returns the ENTIRE retained window (~6,956 rows), so a
# caller-supplied count is clamped rather than forwarded.
# `hourblock` is a gate, not the granularity the name implies. Measured across a
# fixed 24h window: 0 and 1 both return an **empty** response, while 2 and every
# value above it return identical data -- 592 rows over 11 families, span 24.00h,
# unchanged. So it must be at least 2 to be served at all, and it is clamped
# rather than forwarded because a caller passing 1 gets silence, not an error.
_MIN_FLOW_HOURBLOCK: Final = 2
_COMMAND_GET_KEY: Final = "get"
_COMMAND_INIT_INCLUDE_INACTIVE_HOSTS_KEY: Final = "includeInactiveHosts"
_COMMAND_SET_POLICY: Final = "policy"
_COMMAND_POLICY_CREATE: Final = "policy:create"
_COMMAND_POLICY_DELETE: Final = "policy:delete"
_COMMAND_POLICY_UPDATE: Final = "policy:update"
_COMMAND_RUN_INTERNET_SPEED_TEST: Final = "runInternetSpeedtest"
_COMMAND_WAKE_HOST: Final = "wol:wake"
_COMMAND_DELETE_HOST: Final = "host:delete"
_COMMAND_ALARM_ARCHIVE: Final = "alarm:ignore"
_COMMAND_ALARM_ARCHIVE_ALL: Final = "alarm:ignoreAll"
_COMMAND_ALARM_DELETE: Final = "alarm:delete"
_COMMAND_ALARM_DELETE_ACTIVE_ALL: Final = "alarm:deleteActiveAll"
_COMMAND_ALARM_DELETE_ARCHIVED_ALL: Final = "alarm:deleteArchivedAll"
_COMMAND_ALARM_MUTE: Final = "alarm:allow"
_COMMAND_ALARM_UNMUTE: Final = "alarm:unallow"
_COMMAND_EXCEPTION_CREATE: Final = "exception:create"
_COMMAND_EXCEPTION_DELETE: Final = "exception:delete"
_COMMAND_SET_HOST: Final = "host"
_COMMAND_SET_HOST_DOMAIN: Final = "hostDomain"
_COMMAND_SET_FEEDBACK: Final = "feedback"
_COMMAND_POLICY_ID_KEY: Final = "policyID"

_RAW_RULE_ID_KEY: Final = "pid"
_RAW_RULE_ACTION_KEY: Final = "action"
_RAW_RULE_TARGET_KEY: Final = "target"
_RAW_RULE_TYPE_KEY: Final = "type"
_RAW_RULE_DIRECTION_KEY: Final = "direction"
_RAW_RULE_PURPOSE_KEY: Final = "purpose"
_RAW_RULE_SCOPE_KEY: Final = "scope"
_RAW_RULE_TAGS_KEY: Final = "tag"
_RAW_RULE_DISABLED_KEY: Final = "disabled"
_RAW_RULE_UPDATED_TIME_KEY: Final = "updatedTime"
_RAW_RULE_IDLE_TS_KEY: Final = "idleTs"
_RAW_RULE_TARGET_NAME_KEY: Final = "target_name"
_RAW_RULE_APP_NAME_KEY: Final = "app_name"
_RAW_RULE_ACTIVATED_TIME_KEY: Final = "activatedTime"
_RAW_RULE_LAST_ACTIVATED_TIME_KEY: Final = "lastActivatedTime"
_RAW_RULE_EXPIRE_KEY: Final = "expire"
_RAW_RULE_AUTO_DELETE_WHEN_EXPIRES_KEY: Final = "autoDeleteWhenExpires"
_RAW_RULE_DNSMASQ_ONLY_KEY: Final = "dnsmasq_only"
_RAW_RULE_HIT_COUNT_KEY: Final = "hitCount"
_RAW_RULE_LAST_HIT_FLOW_KEY: Final = "lastHitFlow"

_RAW_SYSTEM_MODEL_KEY: Final = "model"
_RAW_SYSTEM_CPU_ID_KEY: Final = "cpuid"
_RAW_SYSTEM_LONG_VERSION_KEY: Final = "longVersion"
_RAW_SYSTEM_DIST_CODENAME_KEY: Final = "distCodename"
_RAW_SYSTEM_GROUP_NAME_KEY: Final = "groupName"
_RAW_SYSTEM_DEVICE_NAME_KEY: Final = "device"
_RAW_SYSTEM_BOOTING_COMPLETE_KEY: Final = "bootingComplete"
_RAW_SYSTEM_CLOUD_CONNECTED_KEY: Final = "cloudConnected"
_RAW_SYSTEM_DDNS_KEY: Final = "ddns"
_RAW_SYSTEM_FIRMWARE_RELEASE_TYPE_KEY: Final = "firmwareReleaseType"
_RAW_SYSTEM_TIMEZONE_KEY: Final = "timezone"
_RAW_SYSTEM_PUBLIC_IP_KEY: Final = "publicIp"
_RAW_SYSTEM_PUBLIC_IPS_KEY: Final = "publicIps"
_RAW_SYSTEM_OS_UPTIME_KEY: Final = "osUptime"
_RAW_SYSTEM_FAN_SPEED_KEY: Final = "fanSpeed"
_RAW_SYSTEM_SYS_METRICS_KEY: Final = "sysMetrics"
_RAW_SYSTEM_SYS_METRICS_CPU_USAGE_1_KEY: Final = "cpuUsage1"
_RAW_SYSTEM_SYS_METRICS_MEMORY_USAGE_KEY: Final = "memUsage"
_RAW_SYSTEM_SYS_METRICS_TOTAL_MEMORY_KEY: Final = "totalMem"
_RAW_SYSTEM_SYS_METRICS_DISK_INFO_KEY: Final = "diskInfo"
_RAW_SYSTEM_SYS_METRICS_DISK_MOUNT_KEY: Final = "mount"
_RAW_SYSTEM_SYS_METRICS_DISK_CAPACITY_KEY: Final = "capacity"
_RAW_SYSTEM_SYS_METRICS_DISK_USED_KEY: Final = "used"
_RAW_SYSTEM_SYS_METRICS_DISK_SIZE_KEY: Final = "size"
_RAW_CUSTOMIZED_CATEGORIES_KEY: Final = "customizedCategories"
_RAW_NETWORK_PROFILES_KEY: Final = "networkProfiles"
_RAW_NETWORK_CONFIG_KEY: Final = "networkConfig"
_RAW_UUID_KEY: Final = "uuid"
_RAW_NAME_KEY: Final = "name"
_RAW_DESC_KEY: Final = "desc"
_RAW_INTF_KEY: Final = "intf"
_RAW_DEVICE_TAGS_KEY: Final = "deviceTags"
_RAW_USER_TAGS_KEY: Final = "userTags"
_RAW_HOSTS_KEY: Final = "hosts"
_RAW_HOST_MAC_KEY: Final = "mac"
_RAW_HOST_BACKUP_NAME_KEY: Final = "bname"
_RAW_HOST_BONJOUR_NAME_KEY: Final = "bonjourName"
_RAW_HOST_DHCP_NAME_KEY: Final = "dhcpName"
_RAW_HOST_LOCAL_DOMAIN_KEY: Final = "localDomain"
_RAW_HOST_USER_LOCAL_DOMAIN_KEY: Final = "userLocalDomain"
_RAW_HOST_IP_KEY: Final = "ip"
_RAW_HOST_LAST_ACTIVE_KEY: Final = "lastActive"
_RAW_HOST_LAST_ACTIVE_TIMESTAMP_KEY: Final = "lastActiveTimestamp"
_RAW_HOST_FIRST_FOUND_KEY: Final = "firstFound"
_RAW_HOST_FLOWSUMMARY_KEY: Final = "flowsummary"
_RAW_HOST_STALE_KEY: Final = "stale"
_RAW_HOST_POLICY_KEY: Final = "policy"
_RAW_HOST_ALLOWED_IPS_KEY: Final = "allowedIPs"
_RAW_HOST_DETECT_KEY: Final = "detect"
_RAW_HOST_FEEDBACK_KEY: Final = "feedback"
_RAW_HOST_TYPE_KEY: Final = "type"
_RAW_HOST_CUSTOMIZE_DOMAIN_NAME_KEY: Final = "customizeDomainName"
_RAW_HOST_VPN_CLIENT_KEY: Final = "vpnClient"
_RAW_HOST_STATE_KEY: Final = "state"
_RAW_HOST_PROFILE_ID_KEY: Final = "profileId"
_RAW_USER_AFFILIATED_TAG_KEY: Final = "affiliatedTag"
_RAW_USER_APP_TIME_USAGE_TODAY_KEY: Final = "appTimeUsageToday"
_RAW_USER_INTERNET_TIME_USAGE_TODAY_KEY: Final = "internetTimeUsageToday"
_RAW_USER_TOTAL_MINS_KEY: Final = "totalMins"
_RAW_USER_UNIQUE_MINS_KEY: Final = "uniqueMins"
_RAW_USER_CATEGORY_KEY: Final = "category"
_RAW_USER_UID_KEY: Final = "uid"
_RAW_USER_TYPE_KEY: Final = "type"
_RAW_EXCEPTION_RULES_KEY: Final = "exceptionRules"
_RAW_ALARMS_KEY: Final = "newAlarms"
_RAW_ACTIVE_ALARM_COUNT_KEY: Final = "activeAlarmCount"
_RAW_ARCHIVED_ALARM_COUNT_KEY: Final = "archivedAlarmCount"
_RAW_PENDING_ALARM_COUNT_KEY: Final = "pendingAlarmCount"
_RAW_ALARM_ID_KEY: Final = "aid"
_RAW_ALARM_TIMESTAMP_KEY: Final = "alarmTimestamp"
_RAW_ALARM_DEVICE_KEY: Final = "device"
_RAW_ALARM_MESSAGE_KEY: Final = "message"
_RAW_ALARM_STATE_KEY: Final = "state"
_RAW_ALARM_TYPE_KEY: Final = "type"
_RAW_ALARM_REMOTE_CATEGORY_KEY: Final = "p.dest.category"
_RAW_ALARM_REMOTE_HOST_KEY: Final = "p.dest.domain"
_RAW_ALARM_REMOTE_IP_KEY: Final = "p.dest.ip"
_RAW_ALARM_REMOTE_APP_KEY: Final = "p.dest.app"
_RAW_ALARM_REMOTE_REGION_KEY: Final = "p.dest.country"
_RAW_ALARM_REMOTE_LATITUDE_KEY: Final = "p.dest.latitude"
_RAW_ALARM_REMOTE_LONGITUDE_KEY: Final = "p.dest.longitude"
_RAW_ALARM_INTERFACE_NAME_KEY: Final = "p.intf.name"
_RAW_ALARM_PROTOCOL_KEY: Final = "p.protocol"
_RAW_ALARM_SEVERITY_KEY: Final = "p.severity"
_RAW_POLICY_RULES_KEY: Final = "policyRules"
_RAW_WG_PEERS_KEY: Final = "wgPeers"
_RAW_AWG_PEERS_KEY: Final = "awgPeers"
_RAW_SPEED_TEST_RESULTS_KEY: Final = "internetSpeedtestResults"
_RAW_SPEED_TEST_CLIENT_KEY: Final = "client"
_RAW_SPEED_TEST_RESULT_KEY: Final = "result"
_RAW_SPEED_TEST_SERVER_KEY: Final = "server"
_RAW_SPEED_TEST_TIMESTAMP_KEY: Final = "timestamp"
_RAW_SPEED_TEST_MANUAL_KEY: Final = "manual"
_RAW_SPEED_TEST_SUCCESS_KEY: Final = "success"
_RAW_SPEED_TEST_VENDOR_KEY: Final = "vendor"
_RAW_SPEED_TEST_WAN_UUID_KEY: Final = "wanUUID"
_RAW_SPEED_TEST_PUBLIC_IP_KEY: Final = "publicIp"
_RAW_SPEED_TEST_ISP_KEY: Final = "isp"
_RAW_SPEED_TEST_DOWNLOAD_KEY: Final = "download"
_RAW_SPEED_TEST_UPLOAD_KEY: Final = "upload"
_RAW_SPEED_TEST_LATENCY_KEY: Final = "latency"
_RAW_SPEED_TEST_JITTER_KEY: Final = "jitter"
_RAW_SPEED_TEST_PACKET_LOSS_KEY: Final = "ploss"
_RAW_SPEED_TEST_DOWNLOAD_MBYTES_KEY: Final = "dlMbytes"
_RAW_SPEED_TEST_UPLOAD_MBYTES_KEY: Final = "ulMbytes"
_RAW_SPEED_TEST_SERVER_COUNTRY_KEY: Final = "country"
_RAW_SPEED_TEST_SERVER_HOST_KEY: Final = "host"
_RAW_SPEED_TEST_SERVER_ID_KEY: Final = "id"
_RAW_SPEED_TEST_SERVER_LOCATION_KEY: Final = "location"
_RAW_SPEED_TEST_SERVER_SPONSOR_KEY: Final = "sponsor"
_RAW_APP_TIME_USAGE_KEY: Final = "appTimeUsage"
_RAW_MONTHLY_WAN_USAGE_KEY: Final = "monthlyDataUsageOnWans"
_RAW_LAST12_WAN_USAGE_KEY: Final = "last12monthlyDataUsageOnWans"

_RAW_INTERNET_QUALITY_ITEM_KEY: Final = "networkMonitorData"
# The Firewalla app's live view. The box starts `iftop` per monitored interface on
# the first request for a stream id and stops it about 30 s after the last one.
_LIVE_STATS_ITEM: Final = "liveStats"
_LIVE_STATS_SCOPE_SYSTEM: Final = "system"
# The box also accepts a single-host scope, keyed by MAC. It answers one row
# (`{target, rx, tx}`) with no interface counters, which is the query the app's
# device-detail chart uses.
_LIVE_STATS_SCOPE_HOST: Final = "host"
_RAW_INTERNET_QUALITY_METRIC_PREFIX: Final = "metric:monitor:raw:ping:"
_RAW_INTERNET_QUALITY_STAT_KEY: Final = "stat"
_RAW_INTERNET_QUALITY_LOSS_KEY: Final = "lossrate"
_RAW_INTERNET_QUALITY_MEAN_KEY: Final = "mean"
_RAW_INTERNET_QUALITY_MAX_KEY: Final = "max"
_RAW_INTERNET_QUALITY_MEDIAN_KEY: Final = "median"
_RAW_INTERNET_QUALITY_MIN_KEY: Final = "min"

_RULE_TARGET_TAG: Final = "TAG"
_RULE_TARGET_LIST_PREFIX: Final = "TL-"
_RULE_TARGET_TYPE_CATEGORY: Final = "category"
_RULE_TARGET_TYPE_MAC: Final = "mac"
_RULE_TARGET_TYPE_NETWORK: Final = "network"

_QOS_PREFIX: Final = "qos_"
_QOS_LABEL_PREFIX: Final = "QoS "
_DEFAULT_BOX_NAME: Final = "Firewalla"
# A rule's ``disabled`` flag is its own encoding, not a general boolean: the box
# sends it as the string "1"/"0" or as a real bool, and ``True == 1`` in Python,
# so a single membership test covers both without a coercer. Kept separate from
# the shared boolean policy because this is a rule *state*, read in one place.
_DISABLED_TRUE_VALUES: Final = {"1", "true", "True", 1}
_RAW_RULE_DISABLED_FALSE_VALUE: Final = 0
_RAW_RULE_DISABLED_TRUE_VALUE: Final = 1
_RAW_RULE_IDLE_TS_EMPTY_VALUE: Final = ""


def _extract_created_rule_id(response: dict[str, object]) -> str | None:
    """Return the new policy rule id from a policy:create response."""
    policy = response.get(_COMMAND_SET_POLICY)
    if not isinstance(policy, dict):
        return None
    raw_id = policy.get(_RAW_RULE_ID_KEY)
    if isinstance(raw_id, (int, str)):
        return str(raw_id)
    return None


def _merge_network_interface_payloads(
    primary: dict[str, object],
    traffic: dict[str, object],
) -> dict[str, object]:
    """Merge the v1 and v2 ``item=intf`` payloads into one.

    The two calls return the same envelope with **disjoint** ``flows`` families,
    so the merge is a union: the v2 traffic families are added to the v1 app and
    category families rather than replacing them. Every other key is identical
    between the two, so the primary is kept and only ``flows`` is combined.

    ``hosts`` is deliberately taken from the primary. The block is present on both
    and reads all-zero on both -- the per-device counters come from the families,
    not from here -- so there is nothing to reconcile.
    """
    merged = dict(primary)

    primary_flows = primary.get("flows")
    traffic_flows = traffic.get("flows")
    if not isinstance(traffic_flows, dict):
        return merged

    combined: dict[str, object] = (
        dict(primary_flows) if isinstance(primary_flows, dict) else {}
    )
    for family, rows in traffic_flows.items():
        # A family present in both is kept from the traffic payload: it is the
        # one that was asked for the ranking data, so its rows are the better
        # source if they ever differ.
        combined[family] = rows
    merged["flows"] = combined
    return merged


def _build_fwapc_ops(
    ops: tuple[tuple[str, str], ...],
) -> list[dict[str, object]]:
    """Build FWAPC GET op descriptors for init requests."""
    return [
        {
            _PAIRING_HTTP_BODY_KEY: {},
            _PAIRING_HTTP_RESULT_KEY: result_key,
            _PAIRING_HTTP_METHOD_KEY: "GET",
            _PAIRING_HTTP_PATH_KEY: path,
        }
        for result_key, path in ops
    ]


class FirewallaApiClient:
    """Strictly local client for the Encipher runtime endpoint."""

    def __init__(
        self,
        session: ClientSession,
        host: str,
        gid: str,
        eid: str,
        aid: str,
        symmetric_key: str,
        device_name: str,
        timezone_name: str | None = None,
    ) -> None:
        """Initialize the client."""
        self._session = session
        self.host = host
        self.gid = gid
        self.eid = eid
        self.aid = aid
        self.symmetric_key = symmetric_key
        self.device_name = device_name
        self.timezone_name = timezone_name

    def _build_fwmessage(
        self,
        *,
        message_type: str,
        data: dict[str, object],
        target: str = DEFAULT_INIT_TARGET,
    ) -> dict[str, object]:
        """Build the Firewalla-style local message envelope."""
        timezone_name = self.timezone_name or (
            datetime.now().astimezone().tzname() or _FWMESSAGE_TIMEZONE_UTC
        )
        return {
            "mtype": _FWMESSAGE_TYPE_MSG,
            _RAW_MESSAGE_KEY: {
                "mtype": _FWMESSAGE_TYPE_MSG,
                "type": _FWMESSAGE_TYPE_JSONDATA,
                "msg": "",
                "from": self.device_name,
                "obj": {
                    "type": _FWMESSAGE_OBJECT_TYPE_JSONMSG,
                    "id": str(uuid.uuid4()),
                    "mtype": message_type,
                    "target": target,
                    "data": data,
                },
                "appInfo": {
                    "deviceName": self.device_name,
                    "appID": FIREWALLA_PROTOCOL_CLIENT_ID,
                    "platform": sys.platform,
                    "timezone": timezone_name,
                    "language": _FWMESSAGE_LANGUAGE_ENGLISH,
                    "version": FIREWALLA_PROTOCOL_CLIENT_VERSION,
                    "eid": self.eid,
                },
                "compressMode": 1,
            },
        }

    async def _async_post_local_payload(
        self,
        payload: dict[str, object],
        *,
        force_close: bool = False,
        log_level: int = logging.DEBUG,
    ) -> tuple[int, str]:
        """Post an encrypted payload to the local runtime endpoint."""
        url = f"http://{self.host}:8833/v1/encipher/message/{self.gid}"
        headers = (
            {_HTTP_CONNECTION_HEADER: _HTTP_CONNECTION_CLOSE_VALUE}
            if force_close
            else None
        )
        LOGGER.log(
            log_level,
            "Posting Firewalla local runtime payload to host %s",
            self.host,
        )
        try:
            async with self._session.post(
                url,
                json=payload,
                headers=headers,
            ) as response:
                LOGGER.log(
                    log_level,
                    "Firewalla local runtime responded with HTTP %s for host %s",
                    response.status,
                    self.host,
                )
                return response.status, await response.text()
        except ClientError as err:
            raise FirewallaConnectionError(
                f"Could not reach Firewalla box at {self.host}: {err}"
            ) from err

    async def _async_send_local_message(
        self,
        *,
        message_type: str,
        data: dict[str, object],
        force_close: bool = False,
        target: str = DEFAULT_INIT_TARGET,
        log_level: int = logging.DEBUG,
    ) -> dict[str, object]:
        """Send a local Encipher message and return one decrypted data object."""
        data_payload = await self._async_send_local_message_data(
            message_type=message_type,
            data=data,
            force_close=force_close,
            target=target,
            log_level=log_level,
        )
        if not isinstance(data_payload, dict):
            raise FirewallaProtocolError(
                "Firewalla local runtime payload did not include a data object"
            )

        return data_payload

    async def _async_send_local_message_data(
        self,
        *,
        message_type: str,
        data: dict[str, object],
        force_close: bool = False,
        target: str = DEFAULT_INIT_TARGET,
        log_level: int = logging.DEBUG,
    ) -> object:
        """Send a local Encipher message and return the decrypted data payload."""
        message = self._build_fwmessage(
            message_type=message_type,
            data=data,
            target=target,
        )
        encrypted_message = aes256_cbc_encrypt_to_base64(
            json.dumps(message, separators=(",", ":")),
            self.symmetric_key,
        )
        payload = {
            _RAW_MESSAGE_KEY: encrypted_message,
            _RAW_MESSAGE_TIMESTAMP_KEY: int(time.time()),
        }

        response_status, response_text = await self._async_post_local_payload(
            payload,
            force_close=force_close,
            log_level=log_level,
        )
        if response_status == 401:
            LOGGER.debug(
                "Firewalla local runtime returned unauthorized for host %s; "
                "retrying once",
                self.host,
            )
            response_status, response_text = await self._async_post_local_payload(
                payload,
                force_close=force_close,
                log_level=log_level,
            )
            if response_status == 401:
                raise FirewallaAuthError(
                    "Firewalla local runtime returned unauthorized after one retry"
                )

        if response_status == 412:
            raise FirewallaLocalRuntimeNotReadyError(
                "Firewalla local runtime did not accept the pairing credentials: "
                f"HTTP {response_status}: {response_text}"
            )

        if response_status != 200:
            raise FirewallaProtocolError(
                "Firewalla local runtime returned HTTP "
                f"{response_status}: {response_text}"
            )

        try:
            response_payload = json.loads(response_text)
        except json.JSONDecodeError as err:
            raise FirewallaProtocolError(
                "Firewalla local runtime response was not valid JSON"
            ) from err

        if not isinstance(response_payload, dict):
            raise FirewallaProtocolError(
                "Firewalla local runtime response was not a JSON object"
            )

        if response_error := response_payload.get(_RAW_MESSAGE_ERROR_KEY):
            raise FirewallaProtocolError(
                f"Firewalla local runtime returned an error: {response_error}"
            )

        response_message = response_payload.get(_RAW_MESSAGE_KEY)
        if not isinstance(response_message, str) or not response_message:
            raise FirewallaProtocolError(
                "Firewalla local runtime response did not include an encrypted message"
            )

        decrypted = aes256_cbc_decrypt_from_base64(response_message, self.symmetric_key)
        try:
            decrypted_payload = json.loads(decrypted)
        except json.JSONDecodeError as err:
            raise FirewallaProtocolError(
                "Firewalla local runtime decrypted payload was not valid JSON"
            ) from err

        if not isinstance(decrypted_payload, dict):
            raise FirewallaProtocolError(
                "Firewalla local runtime decrypted payload was not a JSON object"
            )

        if decrypted_payload.get(_RAW_MESSAGE_CODE_KEY) != 200:
            raise FirewallaProtocolError(
                "Firewalla local runtime returned code "
                f"{decrypted_payload.get(_RAW_MESSAGE_CODE_KEY)}"
            )

        data_payload = decrypted_payload.get(_RAW_MESSAGE_DATA_KEY)
        return data_payload

    async def async_get_runtime_init_payload(
        self, *, log_as_info: bool = False
    ) -> dict[str, object]:
        """Fetch the raw Firewalla init payload from the local runtime."""
        log_level = logging.INFO if log_as_info else logging.DEBUG
        LOGGER.log(
            log_level,
            "Requesting Firewalla local init payload from host %s",
            self.host,
        )
        if log_as_info:
            LOGGER.info(
                "Firewalla local init request metadata for host %s: aid present=%s, "
                "device name=%s, timezone=%s",
                self.host,
                bool(self.aid),
                self.device_name,
                self.timezone_name,
            )
        return await self._async_send_local_message(
            message_type=_INIT_MESSAGE_TYPE,
            data={
                _COMMAND_GET_KEY: DEFAULT_INIT_TARGET,
                _COMMAND_INIT_INCLUDE_INACTIVE_HOSTS_KEY: True,
                _PAIRING_FWAPC_OPS_KEY: _build_fwapc_ops(_RUNTIME_FWAPC_OPS),
            },
            target=DEFAULT_INIT_TARGET,
            log_level=log_level,
        )

    async def async_get_alarms(
        self, *, limit: int, offset: int = 0
    ) -> tuple[dict[str, object], ...]:
        """Fetch the active alarm page from the local runtime."""
        return await self._async_get_alarm_list(
            item="alarms", limit=limit, offset=offset
        )

    async def async_get_archived_alarms(
        self, *, limit: int, offset: int = 0
    ) -> tuple[dict[str, object], ...]:
        """Fetch the archived alarm page from the local runtime."""
        return await self._async_get_alarm_list(
            item="archivedAlarms", limit=limit, offset=offset
        )

    async def _async_get_alarm_list(
        self, *, item: str, limit: int, offset: int
    ) -> tuple[dict[str, object], ...]:
        """Fetch a verified active or archived alarm list item."""
        payload = await self._async_send_local_message(
            message_type=_GET_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: item,
                _COMMAND_VALUE_KEY: {"count": limit, "limit": limit, "offset": offset},
            },
            target=DEFAULT_INIT_TARGET,
        )
        alarms = payload.get("alarms")
        if not isinstance(alarms, list):
            return ()
        return tuple(alarm for alarm in alarms if isinstance(alarm, dict))

    async def async_get_alarm_detail(self, alarm_id: str) -> dict[str, object]:
        """Fetch the verified detail item for one active or archived alarm."""
        return await self._async_send_local_message(
            message_type=_GET_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: "alarmDetail",
                _COMMAND_VALUE_KEY: {"alarmID": alarm_id},
            },
            target=DEFAULT_INIT_TARGET,
        )

    async def _async_send_alarm_command(
        self, item: str, value: dict[str, object] | None = None
    ) -> dict[str, object]:
        """Send one verified alarm or exception command."""
        return await self._async_send_local_message(
            message_type=_COMMAND_MESSAGE_TYPE,
            data={_COMMAND_ITEM_KEY: item, _COMMAND_VALUE_KEY: value or {}},
            target=DEFAULT_INIT_TARGET,
        )

    async def async_archive_alarm(self, alarm_id: str) -> dict[str, object]:
        """Archive one active alarm."""
        return await self._async_send_alarm_command(
            _COMMAND_ALARM_ARCHIVE, {"alarmID": alarm_id}
        )

    async def async_archive_all_alarms(self) -> dict[str, object]:
        """Archive every active alarm."""
        return await self._async_send_alarm_command(_COMMAND_ALARM_ARCHIVE_ALL)

    async def async_delete_alarm(self, alarm_id: str) -> dict[str, object]:
        """Permanently delete one alarm."""
        return await self._async_send_alarm_command(
            _COMMAND_ALARM_DELETE, {"alarmID": alarm_id}
        )

    async def async_delete_all_alarms(self, *, archived: bool) -> dict[str, object]:
        """Permanently delete all active or all archived alarms."""
        command = (
            _COMMAND_ALARM_DELETE_ARCHIVED_ALL
            if archived
            else _COMMAND_ALARM_DELETE_ACTIVE_ALL
        )
        return await self._async_send_alarm_command(command)

    async def async_mute_alarm(self, value: dict[str, object]) -> dict[str, object]:
        """Mute one active alarm using the app's alarm-scoped command."""
        return await self._async_send_alarm_command(_COMMAND_ALARM_MUTE, value)

    async def async_create_alarm_exception(
        self, value: dict[str, object]
    ) -> dict[str, object]:
        """Create a standalone alarm silence exception."""
        return await self._async_send_alarm_command(_COMMAND_EXCEPTION_CREATE, value)

    async def async_delete_alarm_exception(
        self, exception_id: str
    ) -> dict[str, object]:
        """Delete one silence by its exception ID."""
        return await self._async_send_alarm_command(
            _COMMAND_EXCEPTION_DELETE, {"exceptionID": exception_id}
        )

    async def async_unmute_alarm(self, alarm_id: str) -> dict[str, object]:
        """Remove the silence associated with one alarm ID."""
        return await self._async_send_alarm_command(
            _COMMAND_ALARM_UNMUTE, {"alarmID": alarm_id}
        )

    async def async_get_pairing_runtime_init_payload(
        self, *, log_as_info: bool = False
    ) -> dict[str, object]:
        """Run the staged local init sequence observed during phone pairing."""
        log_level = logging.INFO if log_as_info else logging.DEBUG
        LOGGER.log(
            log_level,
            "Requesting Firewalla pairing init sequence from host %s",
            self.host,
        )
        if log_as_info:
            LOGGER.info(
                "Firewalla pairing init request metadata for host %s: aid "
                "present=%s, device name=%s, timezone=%s",
                self.host,
                bool(self.aid),
                self.device_name,
                self.timezone_name,
            )

        await self._async_send_local_message(
            message_type=_INIT_MESSAGE_TYPE,
            data={
                _PAIRING_COMMAND_TIMEOUT_KEY: _PAIRING_TIMEOUT_SECONDS,
                _COMMAND_GET_KEY: DEFAULT_INIT_TARGET,
            },
            force_close=True,
            target=DEFAULT_INIT_TARGET,
            log_level=log_level,
        )

        detailed_pairing_data: dict[str, object] = {
            _PAIRING_DAP_OPS_KEY: [
                {
                    _PAIRING_HTTP_BODY_KEY: {},
                    _PAIRING_HTTP_RESULT_KEY: "dapInfo",
                    _PAIRING_HTTP_METHOD_KEY: "GET",
                    _PAIRING_HTTP_PATH_KEY: "/info",
                }
            ],
            _PAIRING_FWAPC_OPS_KEY: _build_fwapc_ops(_PAIRING_FWAPC_OPS),
            _PAIRING_EMBEDDED_OPS_KEY: [
                {
                    "item": _PAIRING_EMBEDDED_OPS_ITEM_EVENTS,
                    _PAIRING_HTTP_RESULT_KEY: (_PAIRING_EMBEDDED_OPS_KEY_EVENTS),
                    "target": DEFAULT_INIT_TARGET,
                    _PAIRING_VALUE_KEY: {
                        "min": int(time.time() * 1000) - 86400000,
                        "reverse": True,
                        "parse_json": True,
                        "filters": [
                            {
                                "event_type": (_PAIRING_EMBEDDED_OPS_EVENT_TYPE_ACTION),
                                "sub_type": (
                                    _PAIRING_EMBEDDED_OPS_SUB_TYPE_SYSTEM_REBOOT
                                ),
                            },
                            {
                                "event_type": (_PAIRING_EMBEDDED_OPS_EVENT_TYPE_STATE),
                                "sub_type": (
                                    _PAIRING_EMBEDDED_OPS_SUB_TYPE_DUALWAN_STATE
                                ),
                            },
                            {
                                "event_type": (_PAIRING_EMBEDDED_OPS_EVENT_TYPE_STATE),
                                "sub_type": (_PAIRING_EMBEDDED_OPS_SUB_TYPE_WAN_STATE),
                            },
                        ],
                    },
                }
            ],
            _COMMAND_GET_KEY: DEFAULT_INIT_TARGET,
            _PAIRING_VALUE_KEY: {},
        }

        await self._async_send_local_message(
            message_type=_INIT_MESSAGE_TYPE,
            data=detailed_pairing_data,
            force_close=True,
            target=DEFAULT_INIT_TARGET,
            log_level=log_level,
        )

        return await self._async_send_local_message(
            message_type=_INIT_MESSAGE_TYPE,
            data=detailed_pairing_data,
            force_close=True,
            target=DEFAULT_INIT_TARGET,
            log_level=log_level,
        )

    async def async_create_rule(self, template: FirewallaRuleTemplate) -> str | None:
        """Create one persistent rule from a stored template.

        Returns the new rule id when the box reports it, so the caller can undo
        the creation.
        """
        response = await self._async_send_local_message(
            message_type=_COMMAND_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: _COMMAND_POLICY_CREATE,
                _COMMAND_VALUE_KEY: template.build_create_value(
                    updated_time=time.time()
                ),
            },
            target=DEFAULT_INIT_TARGET,
        )
        return _extract_created_rule_id(response)

    async def async_delete_rule(self, rule_id: str) -> None:
        """Delete one existing policy rule by ID."""
        await self._async_send_local_message(
            message_type=_COMMAND_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: _COMMAND_POLICY_DELETE,
                _COMMAND_VALUE_KEY: {_COMMAND_POLICY_ID_KEY: rule_id},
            },
            target=DEFAULT_INIT_TARGET,
        )

    async def async_update_rule(
        self,
        rule: FirewallaPolicyRule,
        *,
        enabled: bool,
        idle_ts: int | None = None,
    ) -> None:
        """Update one existing policy rule in place."""
        value = dict(rule.raw_update_payload)
        value[_RAW_RULE_ID_KEY] = rule.rule_id
        value[_RAW_RULE_DISABLED_KEY] = (
            _RAW_RULE_DISABLED_FALSE_VALUE if enabled else _RAW_RULE_DISABLED_TRUE_VALUE
        )
        value[_RAW_RULE_UPDATED_TIME_KEY] = time.time()

        if enabled:
            value[_RAW_RULE_IDLE_TS_KEY] = _RAW_RULE_IDLE_TS_EMPTY_VALUE
        elif idle_ts is not None:
            value[_RAW_RULE_IDLE_TS_KEY] = idle_ts
        elif _RAW_RULE_IDLE_TS_KEY in value:
            value[_RAW_RULE_IDLE_TS_KEY] = _RAW_RULE_IDLE_TS_EMPTY_VALUE

        await self._async_send_local_message(
            message_type=_COMMAND_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: _COMMAND_POLICY_UPDATE,
                _COMMAND_VALUE_KEY: value,
            },
            target=DEFAULT_INIT_TARGET,
        )

    async def async_update_rule_control_only(
        self,
        rule_id: str,
        *,
        enabled: bool,
        idle_ts: int | None = None,
    ) -> None:
        """Update only the control fields used for pause or resume."""
        value: dict[str, object] = {
            _RAW_RULE_ID_KEY: rule_id,
            _RAW_RULE_DISABLED_KEY: (
                _RAW_RULE_DISABLED_FALSE_VALUE
                if enabled
                else _RAW_RULE_DISABLED_TRUE_VALUE
            ),
            _RAW_RULE_UPDATED_TIME_KEY: time.time(),
            _RAW_RULE_IDLE_TS_KEY: (
                _RAW_RULE_IDLE_TS_EMPTY_VALUE if enabled or idle_ts is None else idle_ts
            ),
        }

        await self._async_send_local_message(
            message_type=_COMMAND_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: _COMMAND_POLICY_UPDATE,
                _COMMAND_VALUE_KEY: value,
            },
            target=DEFAULT_INIT_TARGET,
        )

    async def async_run_internet_speed_test(self, wan_uuid: str) -> dict[str, object]:
        """Run one internet speed test for the requested WAN interface."""
        return await self._async_send_local_message(
            message_type=_COMMAND_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: _COMMAND_RUN_INTERNET_SPEED_TEST,
                _COMMAND_VALUE_KEY: {_RAW_SPEED_TEST_WAN_UUID_KEY: wan_uuid},
            },
            target=DEFAULT_INIT_TARGET,
        )

    async def async_wake_host(self, host_mac: str) -> dict[str, object]:
        """Send one Wake-on-LAN command to the requested host."""
        return await self._async_send_local_message(
            message_type=_COMMAND_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: _COMMAND_WAKE_HOST,
            },
            target=host_mac,
        )

    async def async_delete_host(self, host_mac: str) -> dict[str, object]:
        """Delete one MAC-identified host device from the Firewalla inventory."""
        return await self._async_send_local_message(
            message_type=_COMMAND_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: _COMMAND_DELETE_HOST,
                _COMMAND_VALUE_KEY: {_RAW_HOST_MAC_KEY: host_mac},
            },
            target=DEFAULT_INIT_TARGET,
        )

    async def async_set_host_policy(
        self, host_mac: str, policy_value: dict[str, object]
    ) -> dict[str, object]:
        """Write one host-scoped policy payload to the requested host."""
        return await self._async_send_local_message(
            message_type=_SET_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: _COMMAND_SET_POLICY,
                _COMMAND_VALUE_KEY: policy_value,
            },
            target=host_mac,
        )

    async def async_set_host_name(
        self,
        host_mac: str,
        host_name: str,
    ) -> dict[str, object]:
        """Write one host-scoped custom name to the requested host."""
        return await self._async_send_nullable_set_response(
            data={
                _COMMAND_ITEM_KEY: _COMMAND_SET_HOST,
                _COMMAND_VALUE_KEY: {_RAW_NAME_KEY: host_name},
            },
            target=host_mac,
            error_message=(
                "Firewalla host rename response did not include "
                "a JSON object or null data payload"
            ),
        )

    async def async_set_host_dns_hostname(
        self,
        host_mac: str,
        dns_hostname: str,
    ) -> dict[str, object]:
        """Write one host-scoped DNS hostname override to the requested host."""
        return await self._async_send_nullable_set_response(
            data={
                _COMMAND_ITEM_KEY: _COMMAND_SET_HOST_DOMAIN,
                _COMMAND_VALUE_KEY: {
                    _RAW_HOST_CUSTOMIZE_DOMAIN_NAME_KEY: dns_hostname,
                },
            },
            target=host_mac,
            error_message=(
                "Firewalla host DNS hostname response did not include "
                "a JSON object or null data payload"
            ),
        )

    async def async_set_host_device_type(
        self,
        host_mac: str,
        device_type: str,
    ) -> dict[str, object]:
        """Write one host-scoped device type through the feedback path."""
        return await self._async_send_nullable_set_response(
            data={
                _COMMAND_ITEM_KEY: _COMMAND_SET_FEEDBACK,
                _COMMAND_VALUE_KEY: {
                    "key": "device.detect",
                    "target": host_mac,
                    _COMMAND_VALUE_KEY: {_RAW_HOST_TYPE_KEY: device_type},
                },
            },
            target=DEFAULT_INIT_TARGET,
            error_message=(
                "Firewalla host device type response did not include "
                "a JSON object or null data payload"
            ),
        )

    async def _async_send_nullable_set_response(
        self,
        *,
        data: dict[str, object],
        target: str,
        error_message: str,
    ) -> dict[str, object]:
        """Send one set command that may acknowledge with null response data."""
        data_payload = await self._async_send_local_message_data(
            message_type=_SET_MESSAGE_TYPE,
            data=data,
            target=target,
        )
        if data_payload is None:
            return {}
        if isinstance(data_payload, dict):
            return data_payload
        raise FirewallaProtocolError(error_message)

    async def async_set_ssid_paused(
        self,
        *,
        network_config_payload: dict[str, object],
    ) -> dict[str, object]:
        """Write the paused state for one SSID profile.

        The confirmed write contract (from packet capture 2026-09-03) is a
        ``set`` message with ``item: "networkConfig"`` carrying the **full**
        ``networkConfig`` object wrapped in ``value.config``, plus
        ``COMMAND_TIMEOUT`` and ``LAN_ONLY`` in ``data``. ``network_config_payload``
        is the current ``networkConfig`` value with the target profile's
        ``paused`` field already applied and a fresh ``ts``.
        """
        return await self._async_send_local_message(
            message_type=_SET_MESSAGE_TYPE,
            data={
                _PAIRING_COMMAND_TIMEOUT_KEY: _WIRELESS_WRITE_TIMEOUT_SECONDS,
                _WIRELESS_WRITE_LAN_ONLY_KEY: _WIRELESS_WRITE_LAN_ONLY_VALUE,
                _COMMAND_ITEM_KEY: "networkConfig",
                _COMMAND_VALUE_KEY: {"config": network_config_payload},
            },
            target=DEFAULT_INIT_TARGET,
        )

    async def async_get_monthly_wan_usage_payload(self) -> dict[str, object]:
        """Fetch the current-month WAN usage payload from the local runtime."""
        return await self._async_send_local_message(
            message_type=_GET_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: _RAW_MONTHLY_WAN_USAGE_KEY,
            },
            target=DEFAULT_INIT_TARGET,
        )

    async def async_get_last12_monthly_wan_usage_payload(self) -> dict[str, object]:
        """Fetch the last-12-month WAN usage payload from the local runtime."""
        return await self._async_send_local_message(
            message_type=_GET_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: _RAW_LAST12_WAN_USAGE_KEY,
                _COMMAND_VALUE_KEY: {},
            },
            target=DEFAULT_INIT_TARGET,
        )

    async def async_get_usage_history_payload(
        self,
        *,
        scope_type: str,
        target: str,
        begin_timestamp: int,
        end_timestamp: int,
        granularity: str,
        app_ids: tuple[str, ...] | None,
    ) -> dict[str, object]:
        """Fetch one scoped usage-history payload from the local runtime."""
        data: dict[str, object] = {
            _COMMAND_ITEM_KEY: _RAW_APP_TIME_USAGE_KEY,
            _RAW_USER_TYPE_KEY: scope_type,
            "begin": begin_timestamp,
            "end": end_timestamp,
            "granularity": granularity,
        }
        if app_ids is not None:
            data["apps"] = list(app_ids)

        return await self._async_send_local_message(
            message_type=_GET_MESSAGE_TYPE,
            data=data,
            target=target,
        )

    async def async_get_wan_events_payload(
        self,
        *,
        limit_count: int,
        limit_offset: int,
        min_timestamp_ms: int | None = None,
        filters: list[dict[str, str]] | None = None,
    ) -> list[dict[str, object]]:
        """Fetch the WAN events timeline payload from the local runtime.

        ``filters`` and ``min_timestamp_ms`` are required for a meaningful read
        and mirror the app's WAN events view. Without them, ``item=events``
        returns an event firehose dominated by the box's own DNS health probes
        (the DNS family fires roughly every three minutes), and a count-limited
        read returns almost nothing else. See
        ``REVERSE_ENGINEERING_WORKFLOW.md`` Finding 40.
        """
        value: dict[str, object] = {
            "limit_count": limit_count,
            "limit_offset": limit_offset,
            "parse_json": True,
            "reverse": True,
        }
        if filters is not None:
            value["filters"] = filters
        if min_timestamp_ms is not None:
            value["min"] = min_timestamp_ms

        data_payload = await self._async_send_local_message_data(
            message_type=_GET_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: "events",
                _COMMAND_VALUE_KEY: value,
            },
            target=DEFAULT_INIT_TARGET,
        )
        if not isinstance(data_payload, list):
            raise FirewallaProtocolError(
                "Firewalla local runtime payload did not include an events list"
            )

        return [item for item in data_payload if isinstance(item, dict)]

    async def async_get_network_interface_payload(
        self,
        *,
        network_uuid: str,
    ) -> dict[str, object]:
        """Fetch one network-interface summary payload from the local runtime.

        **Two requests, because the box returns two disjoint family sets.** With a
        bare ``item=intf`` the response carries ``appDetails`` and
        ``categoryDetails`` and **no** ``download`` / ``upload``; adding
        ``apiVer: 2`` and ``local: true`` swaps them for the eleven traffic
        families (``download``, ``upload``, ``dnsB``, ``ipB:*``, ``local:*``) and
        drops the app families entirely. Measured on VLAN10 CORE: bare returned 3
        families, ``apiVer: 2`` returned 11, and neither returned both. So one call
        cannot answer "what is using the most bandwidth on this network" -- the
        ranking families are simply absent from the v1 response.

        This is why top talkers read empty for networks whose app families were
        populated: the per-request ``download`` list was never requested. A bare v1
        read is also *inconsistent* -- polling VLAN20 CORE-AUX at 20-second
        intervals returned ``download`` present, present, absent, present -- so
        relying on it is not merely incomplete, it is unreliable.

        **Do not send ``start`` / ``end`` / ``hourblock``.** The app's own request
        carries them, but measured here they reduce the response to **3 families**,
        the same as a bare read. The window is what breaks it, not what improves it.

        The v2 read is best-effort: a failure keeps the v1 result rather than
        failing the refresh, since the app and category families are still useful
        on their own.
        """
        data_payload = await self._async_send_local_message_data(
            message_type=_GET_MESSAGE_TYPE,
            data={_COMMAND_ITEM_KEY: "intf"},
            target=network_uuid,
        )
        if not isinstance(data_payload, dict):
            raise FirewallaProtocolError(
                "Firewalla local runtime payload did not include an intf object"
            )

        try:
            traffic_payload = await self._async_send_local_message_data(
                message_type=_GET_MESSAGE_TYPE,
                data={
                    _COMMAND_ITEM_KEY: "intf",
                    _RAW_FLOW_API_VER_KEY: _FLOW_API_VERSION,
                    _RAW_FLOW_LOCAL_KEY: True,
                },
                target=network_uuid,
            )
        except FirewallaApiError as err:
            LOGGER.debug(
                "Traffic ranking families unavailable for %s: %s",
                network_uuid,
                err,
            )
            return data_payload

        if not isinstance(traffic_payload, dict):
            return data_payload

        return _merge_network_interface_payloads(data_payload, traffic_payload)

    async def async_get_internet_quality_payload(self) -> dict[str, object]:
        """Fetch the internet-quality payload for all WANs from the local runtime."""
        data_payload = await self._async_send_local_message_data(
            message_type=_GET_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: _RAW_INTERNET_QUALITY_ITEM_KEY,
                _COMMAND_VALUE_KEY: {},
            },
            target=DEFAULT_INIT_TARGET,
        )
        if not isinstance(data_payload, dict):
            raise FirewallaProtocolError(
                "Firewalla local runtime payload did not include a "
                "networkMonitorData object"
            )

        return data_payload

    async def async_get_live_throughput_payload(
        self, *, stream_id: str
    ) -> dict[str, object]:
        """Fetch live per-interface and per-device throughput from the local runtime.

        Rates are bytes per second (`iftop` with `use-bytes`, 2 s average). The
        first request for a ``stream_id`` answers zeros while `iftop` starts.
        """
        data_payload = await self._async_send_local_message_data(
            message_type=_GET_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: _LIVE_STATS_ITEM,
                _COMMAND_VALUE_KEY: {
                    "type": _LIVE_STATS_SCOPE_SYSTEM,
                    "target": DEFAULT_INIT_TARGET,
                    "queries": {"throughput": {"devices": True}},
                    "streaming": {"id": stream_id},
                },
            },
            target=DEFAULT_INIT_TARGET,
        )
        if not isinstance(data_payload, dict):
            raise FirewallaProtocolError(
                "Firewalla local runtime payload did not include a liveStats object"
            )

        return data_payload

    async def async_get_host_live_throughput_payload(
        self, *, mac: str, stream_id: str
    ) -> dict[str, object]:
        """Fetch one host's live throughput from the local runtime.

        The answer is a single ``throughput`` row keyed by ``mac``, with no
        interface counters. Its counters are box-centric, the opposite of the
        system answer's per-host map, so the caller must not compare the two.

        The box rejects a MAC it does not know with an error code rather than an
        empty row, so callers resolve the host from the snapshot first.
        """
        data_payload = await self._async_send_local_message_data(
            message_type=_GET_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: _LIVE_STATS_ITEM,
                _COMMAND_VALUE_KEY: {
                    "type": _LIVE_STATS_SCOPE_HOST,
                    "target": mac,
                    "queries": {"throughput": {"devices": True}},
                    "streaming": {"id": stream_id},
                },
            },
            target=DEFAULT_INIT_TARGET,
        )
        if not isinstance(data_payload, dict):
            raise FirewallaProtocolError(
                "Firewalla local runtime host payload did not include a liveStats "
                "object"
            )

        return data_payload

    async def async_get_flow_rollup_payload(
        self,
        *,
        target_type: str,
        target: str,
        start_timestamp: int,
        end_timestamp: int,
        hourblock: int,
    ) -> dict[str, object]:
        """Fetch the windowed flow rollup for one tag or host target.

        The window actually covered must be read from the returned rows'
        ``begin`` and ``end``. The box **silently clamps** rather than rejecting:
        measured, requests for 1h, 24h, 25h, 48h and 168h windows all returned
        identical data spanning 24.00h with code 200 and no indication of the
        difference.

        ``local: True`` is what the app sends, and it is required for
        completeness: a live comparison showed it adds the four LAN-to-LAN
        families (``local:download`` / ``upload`` / ``in`` / ``out``), taking the
        response from 7 families to 11.

        ``hourblock`` is **clamped to at least 2**, and despite its name it is not
        a granularity: measured over a fixed 24h window, ``0`` and ``1`` return an
        empty response while ``2`` and every value above it return identical data
        (592 rows, 11 families, span 24.00h). Passing 1 therefore yields silence
        rather than an error, which is why it is clamped here.
        """
        self._validate_flow_target_type(target_type)
        data_payload = await self._async_send_local_message_data(
            message_type=_GET_MESSAGE_TYPE,
            data={
                _COMMAND_ITEM_KEY: target_type,
                _RAW_FLOW_API_VER_KEY: _FLOW_API_VERSION,
                _RAW_FLOW_LOCAL_KEY: True,
                _RAW_FLOW_START_KEY: start_timestamp,
                _RAW_FLOW_END_KEY: end_timestamp,
                _RAW_FLOW_HOURBLOCK_KEY: max(_MIN_FLOW_HOURBLOCK, hourblock),
            },
            target=target,
        )
        if not isinstance(data_payload, dict):
            raise FirewallaProtocolError(
                "Firewalla flow rollup response did not include a JSON object"
            )

        return data_payload

    async def async_get_flow_log_payload(
        self,
        *,
        target_type: str,
        target: str,
        count: int,
        since_timestamp: float | None = None,
        include_blocked: bool = False,
    ) -> FlowLogPage:
        """Fetch one page of flow-log records for one tag or host target.

        This is the **flow** log, not the block log. ``include_blocked`` *adds*
        blocked records to the page rather than filtering to them: measured, one
        300-record page carried 26 blocked and 274 regular records. Use
        :meth:`async_get_block_log_payload` for blocked records alone.

        A record is identified by ``ltype`` -- ``"audit"`` for blocked, ``"flow"``
        for regular -- and ``pid`` is present only when blocked.
        """
        self._validate_flow_target_type(target_type)
        data: dict[str, object] = {
            _COMMAND_ITEM_KEY: _FLOW_LOG_ITEM,
            _RAW_FLOW_TARGET_TYPE_KEY: target_type,
            _RAW_FLOW_AUDIT_KEY: include_blocked,
            _RAW_FLOW_COUNT_KEY: self._resolve_flow_log_page_size(count),
            _RAW_FLOW_EXCLUDE_KEY: [],
        }
        if since_timestamp is not None:
            data[_RAW_FLOW_TS_KEY] = since_timestamp

        return await self._async_get_flow_records(
            data=data,
            target=target,
            records_key=_RAW_FLOW_RECORDS_KEY,
            description="flow log",
        )

    async def async_get_block_log_payload(
        self,
        *,
        target_type: str,
        target: str,
        count: int,
        since_timestamp: float | None = None,
        category: str | None = None,
        end_timestamp: int | None = None,
    ) -> FlowLogPage:
        """Fetch one page of blocked-only records for one tag or host target.

        This is the query that returns blocked records alone, and the record key
        is ``logs`` rather than ``flows``. It takes no ``audit`` parameter -- the
        app does not send one, and the rollup ignores one entirely.

        ``category`` and ``end_timestamp`` (``ets``) narrow the result on the box,
        which this query accepts and the flow log does not.
        """
        self._validate_flow_target_type(target_type)
        data: dict[str, object] = {
            _COMMAND_ITEM_KEY: _FLOW_BLOCK_LOG_ITEM,
            _RAW_FLOW_TARGET_TYPE_KEY: target_type,
            _RAW_FLOW_COUNT_KEY: self._resolve_flow_log_page_size(count),
            _RAW_FLOW_EXCLUDE_KEY: [],
        }
        if since_timestamp is not None:
            data[_RAW_FLOW_TS_KEY] = since_timestamp
        if category is not None:
            data[_RAW_FLOW_CATEGORY_KEY] = category
        if end_timestamp is not None:
            data[_RAW_FLOW_ETS_KEY] = end_timestamp

        return await self._async_get_flow_records(
            data=data,
            target=target,
            records_key=_RAW_FLOW_BLOCK_RECORDS_KEY,
            description="block log",
        )

    async def _async_get_flow_records(
        self,
        *,
        data: dict[str, object],
        target: str,
        records_key: str,
        description: str,
    ) -> FlowLogPage:
        """Send one flow-log or block-log query and narrow its page envelope."""
        data_payload = await self._async_send_local_message_data(
            message_type=_GET_MESSAGE_TYPE,
            data=data,
            target=target,
        )
        if not isinstance(data_payload, dict):
            raise FirewallaProtocolError(
                f"Firewalla {description} response did not include a JSON object"
            )

        raw_records = data_payload.get(records_key)
        if not isinstance(raw_records, list):
            raise FirewallaProtocolError(
                f"Firewalla {description} response did not include a {records_key} list"
            )

        return FlowLogPage(
            records=tuple(item for item in raw_records if isinstance(item, dict)),
            reported_count=normalized_int(data_payload.get(_RAW_FLOW_COUNT_KEY)),
            next_cursor=normalized_float(data_payload.get(_RAW_FLOW_NEXT_CURSOR_KEY)),
        )

    @staticmethod
    def _resolve_flow_log_page_size(count: int) -> int:
        """Clamp a requested page size into the range the box answers predictably."""
        return max(MIN_FLOW_LOG_PAGE_SIZE, min(count, MAX_FLOW_LOG_PAGE_SIZE))

    @staticmethod
    def _validate_flow_target_type(target_type: str) -> None:
        """Reject a flow target type the box does not accept."""
        if target_type not in _FLOW_TARGET_TYPES:
            raise FirewallaValidationError(
                "Firewalla flow queries accept a target type of "
                f"{' or '.join(_FLOW_TARGET_TYPES)}, not {target_type!r}"
            )

    def _extract_appliance_identity(
        self, data: dict[str, object]
    ) -> FirewallaApplianceIdentityInput:
        """Extract the protocol-facing appliance identity input."""
        model = data.get(_RAW_SYSTEM_MODEL_KEY)
        serial_number = data.get(_RAW_SYSTEM_CPU_ID_KEY)
        software_version = data.get(_RAW_SYSTEM_LONG_VERSION_KEY)

        return FirewallaApplianceIdentityInput(
            host=self.host,
            group_name=(
                group_name
                if isinstance((group_name := data.get(_RAW_SYSTEM_GROUP_NAME_KEY)), str)
                and group_name
                else None
            ),
            device_name=(
                device_name
                if isinstance(
                    (device_name := data.get(_RAW_SYSTEM_DEVICE_NAME_KEY)), str
                )
                and device_name
                else None
            ),
            model=model if isinstance(model, str) else None,
            serial_number=serial_number if isinstance(serial_number, str) else None,
            software_version=(
                software_version if isinstance(software_version, str) else None
            ),
        )

    def _extract_appliance_runtime(
        self, data: dict[str, object]
    ) -> FirewallaApplianceRuntimeInput:
        """Extract the protocol-facing appliance runtime input."""
        raw_sys_metrics = data.get(_RAW_SYSTEM_SYS_METRICS_KEY)
        sys_metrics = raw_sys_metrics if isinstance(raw_sys_metrics, dict) else {}
        raw_public_ips = data.get(_RAW_SYSTEM_PUBLIC_IPS_KEY)
        public_ips = (
            {
                interface_name: public_ip
                for interface_name, public_ip in raw_public_ips.items()
                if isinstance(interface_name, str)
                and interface_name
                and isinstance(public_ip, str)
                and public_ip
            }
            if isinstance(raw_public_ips, dict)
            else {}
        )

        raw_disk_info = sys_metrics.get(_RAW_SYSTEM_SYS_METRICS_DISK_INFO_KEY)
        disk_info = raw_disk_info if isinstance(raw_disk_info, list) else []
        disk_usages = tuple(
            FirewallaDiskUsageInput(
                mount=mount,
                capacity_ratio=self._coerce_float(
                    raw_disk.get(_RAW_SYSTEM_SYS_METRICS_DISK_CAPACITY_KEY)
                ),
                used_bytes=self._coerce_float(
                    raw_disk.get(_RAW_SYSTEM_SYS_METRICS_DISK_USED_KEY)
                ),
                size_bytes=self._coerce_float(
                    raw_disk.get(_RAW_SYSTEM_SYS_METRICS_DISK_SIZE_KEY)
                ),
            )
            for raw_disk in disk_info
            if isinstance(raw_disk, dict)
            and isinstance(
                (mount := raw_disk.get(_RAW_SYSTEM_SYS_METRICS_DISK_MOUNT_KEY)), str
            )
            and mount
        )

        return FirewallaApplianceRuntimeInput(
            booting_complete=self._coerce_boolish(
                data.get(_RAW_SYSTEM_BOOTING_COMPLETE_KEY)
            ),
            dist_codename=(
                dist_codename
                if isinstance(
                    (dist_codename := data.get(_RAW_SYSTEM_DIST_CODENAME_KEY)),
                    str,
                )
                and dist_codename
                else None
            ),
            cloud_connected=self._coerce_boolish(
                data.get(_RAW_SYSTEM_CLOUD_CONNECTED_KEY)
            ),
            ddns=(
                ddns
                if isinstance((ddns := data.get(_RAW_SYSTEM_DDNS_KEY)), str) and ddns
                else None
            ),
            firmware_release_type=(
                firmware_release_type
                if isinstance(
                    (
                        firmware_release_type := data.get(
                            _RAW_SYSTEM_FIRMWARE_RELEASE_TYPE_KEY
                        )
                    ),
                    str,
                )
                and firmware_release_type
                else None
            ),
            timezone_name=(
                timezone_name
                if isinstance(
                    (timezone_name := data.get(_RAW_SYSTEM_TIMEZONE_KEY)),
                    str,
                )
                and timezone_name
                else None
            ),
            public_ip=(
                public_ip
                if isinstance((public_ip := data.get(_RAW_SYSTEM_PUBLIC_IP_KEY)), str)
                and public_ip
                else None
            ),
            public_ips=public_ips or None,
            cpu_usage_1m=self._extract_cpu_usage_1m(sys_metrics),
            memory_usage_ratio=self._coerce_float(
                sys_metrics.get(_RAW_SYSTEM_SYS_METRICS_MEMORY_USAGE_KEY)
            ),
            total_memory_mb=self._coerce_float(
                sys_metrics.get(_RAW_SYSTEM_SYS_METRICS_TOTAL_MEMORY_KEY)
            ),
            uptime_seconds=self._coerce_int(data.get(_RAW_SYSTEM_OS_UPTIME_KEY)),
            fan_speed_rpm=self._coerce_non_negative_int(
                data.get(_RAW_SYSTEM_FAN_SPEED_KEY)
            ),
            disk_usages=disk_usages,
        )

    def _extract_cpu_usage_1m(self, sys_metrics: dict[str, object]) -> float | None:
        """Extract a 1-minute average CPU usage percent from cpuUsage1 samples."""
        raw_samples = sys_metrics.get(_RAW_SYSTEM_SYS_METRICS_CPU_USAGE_1_KEY)
        if not isinstance(raw_samples, list):
            return None

        used_percent_samples: list[float] = []
        for raw_sample in raw_samples:
            if not isinstance(raw_sample, dict):
                continue

            user_percent = self._coerce_float(raw_sample.get("user"))
            sys_percent = self._coerce_float(raw_sample.get("sys"))
            iowait_percent = self._coerce_float(raw_sample.get("iowait"))
            if user_percent is None or sys_percent is None or iowait_percent is None:
                continue

            used_percent_samples.append(user_percent + sys_percent + iowait_percent)

        if not used_percent_samples:
            return None

        return round(sum(used_percent_samples) / len(used_percent_samples), 1)

    def _extract_speed_test_records(
        self, data: dict[str, object]
    ) -> tuple[FirewallaSpeedTestRecord, ...]:
        """Extract protocol-facing speed-test records from the payload."""
        raw_results = data.get(_RAW_SPEED_TEST_RESULTS_KEY)
        if not isinstance(raw_results, list):
            return ()

        records: list[FirewallaSpeedTestRecord] = []
        for raw_result in raw_results:
            if not isinstance(raw_result, dict):
                continue

            raw_client = raw_result.get(_RAW_SPEED_TEST_CLIENT_KEY)
            raw_measurement = raw_result.get(_RAW_SPEED_TEST_RESULT_KEY)
            raw_server = raw_result.get(_RAW_SPEED_TEST_SERVER_KEY)

            client = raw_client if isinstance(raw_client, dict) else {}
            measurement = raw_measurement if isinstance(raw_measurement, dict) else {}
            server = raw_server if isinstance(raw_server, dict) else {}

            records.append(
                FirewallaSpeedTestRecord(
                    tested_at_timestamp=self._coerce_float(
                        raw_result.get(_RAW_SPEED_TEST_TIMESTAMP_KEY)
                    ),
                    download_mbps=self._coerce_float(
                        measurement.get(_RAW_SPEED_TEST_DOWNLOAD_KEY)
                    ),
                    upload_mbps=self._coerce_float(
                        measurement.get(_RAW_SPEED_TEST_UPLOAD_KEY)
                    ),
                    latency_ms=self._coerce_float(
                        measurement.get(_RAW_SPEED_TEST_LATENCY_KEY)
                    ),
                    jitter_ms=self._coerce_float(
                        measurement.get(_RAW_SPEED_TEST_JITTER_KEY)
                    ),
                    packet_loss_percent=normalized_packet_loss_percent(
                        measurement.get(_RAW_SPEED_TEST_PACKET_LOSS_KEY)
                    ),
                    download_megabytes=self._coerce_float(
                        measurement.get(_RAW_SPEED_TEST_DOWNLOAD_MBYTES_KEY)
                    ),
                    upload_megabytes=self._coerce_float(
                        measurement.get(_RAW_SPEED_TEST_UPLOAD_MBYTES_KEY)
                    ),
                    isp=(
                        isp
                        if isinstance((isp := client.get(_RAW_SPEED_TEST_ISP_KEY)), str)
                        and isp
                        else None
                    ),
                    public_ip=(
                        public_ip
                        if isinstance(
                            (public_ip := client.get(_RAW_SPEED_TEST_PUBLIC_IP_KEY)),
                            str,
                        )
                        and public_ip
                        else None
                    ),
                    server_country=(
                        server_country
                        if isinstance(
                            (
                                server_country := server.get(
                                    _RAW_SPEED_TEST_SERVER_COUNTRY_KEY
                                )
                            ),
                            str,
                        )
                        and server_country
                        else None
                    ),
                    server_host=(
                        server_host
                        if isinstance(
                            (
                                server_host := server.get(
                                    _RAW_SPEED_TEST_SERVER_HOST_KEY
                                )
                            ),
                            str,
                        )
                        and server_host
                        else None
                    ),
                    server_id=(
                        server_id
                        if isinstance(
                            (server_id := server.get(_RAW_SPEED_TEST_SERVER_ID_KEY)),
                            str,
                        )
                        and server_id
                        else None
                    ),
                    server_location=(
                        server_location
                        if isinstance(
                            (
                                server_location := server.get(
                                    _RAW_SPEED_TEST_SERVER_LOCATION_KEY
                                )
                            ),
                            str,
                        )
                        and server_location
                        else None
                    ),
                    server_sponsor=(
                        server_sponsor
                        if isinstance(
                            (
                                server_sponsor := server.get(
                                    _RAW_SPEED_TEST_SERVER_SPONSOR_KEY
                                )
                            ),
                            str,
                        )
                        and server_sponsor
                        else None
                    ),
                    manual=self._coerce_boolish(
                        raw_result.get(_RAW_SPEED_TEST_MANUAL_KEY)
                    ),
                    success=self._coerce_boolish(
                        raw_result.get(_RAW_SPEED_TEST_SUCCESS_KEY)
                    ),
                    vendor=(
                        vendor
                        if isinstance(
                            (vendor := raw_result.get(_RAW_SPEED_TEST_VENDOR_KEY)), str
                        )
                        and vendor
                        else None
                    ),
                    wan_uuid=(
                        wan_uuid
                        if isinstance(
                            (wan_uuid := raw_result.get(_RAW_UUID_KEY)),
                            str,
                        )
                        and wan_uuid
                        else None
                    ),
                )
            )

        return tuple(records)

    def _extract_internet_quality_samples(
        self, data: dict[str, object]
    ) -> tuple[FirewallaInternetQualitySample, ...]:
        """Extract protocol-facing internet-quality samples from the payload.

        The payload is keyed by ``metric:monitor:raw:ping:<target>:<wan_uuid>``
        with each value a dict of epoch-second buckets whose ``stat`` holds
        ``lossrate`` (a fraction) and latency fields in milliseconds.
        """
        if not isinstance(data, dict):
            return ()

        samples: list[FirewallaInternetQualitySample] = []
        for raw_key, raw_buckets in data.items():
            if not isinstance(raw_key, str) or not raw_key.startswith(
                _RAW_INTERNET_QUALITY_METRIC_PREFIX
            ):
                continue
            if not isinstance(raw_buckets, dict):
                continue

            key_parts = raw_key.split(":")
            if len(key_parts) < 2:
                continue
            target = key_parts[-2]
            wan_uuid = key_parts[-1]

            for raw_timestamp, raw_bucket in raw_buckets.items():
                if not isinstance(raw_bucket, dict):
                    continue
                raw_stat = raw_bucket.get(_RAW_INTERNET_QUALITY_STAT_KEY)
                if not isinstance(raw_stat, dict):
                    continue

                timestamp = self._coerce_float(raw_timestamp)
                if timestamp is None:
                    continue

                lossrate = self._coerce_float(
                    raw_stat.get(_RAW_INTERNET_QUALITY_LOSS_KEY)
                )
                mean_latency = self._coerce_float(
                    raw_stat.get(_RAW_INTERNET_QUALITY_MEAN_KEY)
                )
                max_latency = self._coerce_float(
                    raw_stat.get(_RAW_INTERNET_QUALITY_MAX_KEY)
                )
                median_latency = self._coerce_float(
                    raw_stat.get(_RAW_INTERNET_QUALITY_MEDIAN_KEY)
                )
                min_latency = self._coerce_float(
                    raw_stat.get(_RAW_INTERNET_QUALITY_MIN_KEY)
                )

                samples.append(
                    FirewallaInternetQualitySample(
                        timestamp=timestamp,
                        target=target if target else None,
                        ping_latency_ms=mean_latency,
                        ping_latency_max_ms=max_latency,
                        ping_latency_median_ms=median_latency,
                        ping_latency_min_ms=min_latency,
                        ping_packet_loss_percent=(
                            normalized_packet_loss_percent(round(lossrate * 100, 2))
                            if lossrate is not None
                            else None
                        ),
                        wan_uuid=wan_uuid if wan_uuid else None,
                    )
                )

        return tuple(samples)

    def _build_category_lookup(self, data: dict[str, object]) -> dict[str, str]:
        """Build a lookup of category identifiers to human-readable names."""
        raw_categories = data.get(_RAW_CUSTOMIZED_CATEGORIES_KEY)
        if not isinstance(raw_categories, dict):
            return {}

        category_lookup: dict[str, str] = {}
        for category_id, raw_category in raw_categories.items():
            if not isinstance(category_id, str) or not category_id:
                continue
            if not isinstance(raw_category, dict):
                continue

            app_name = raw_category.get("app")
            if isinstance(app_name, str) and app_name.startswith(_QOS_PREFIX):
                category_lookup[category_id] = (
                    f"{_QOS_LABEL_PREFIX}"
                    f"{app_name.removeprefix(_QOS_PREFIX).replace('_', ' ').title()}"
                )
                continue

            category_name = raw_category.get(_RAW_NAME_KEY)
            if isinstance(category_name, str) and category_name:
                category_lookup[category_id] = category_name

        return category_lookup

    def _build_app_category_lookup(self, data: dict[str, object]) -> dict[str, str]:
        """Build a lookup of app identifiers to their reported category names."""
        raw_user_tags = data.get(_RAW_USER_TAGS_KEY)
        if not isinstance(raw_user_tags, dict):
            return {}

        app_category_lookup: dict[str, str] = {}
        for raw_user in raw_user_tags.values():
            if not isinstance(raw_user, dict):
                continue

            raw_app_usage_today = raw_user.get(_RAW_USER_APP_TIME_USAGE_TODAY_KEY)
            if not isinstance(raw_app_usage_today, dict):
                continue

            for app_id, raw_app_usage in raw_app_usage_today.items():
                if app_id in {_RAW_USER_TOTAL_MINS_KEY, _RAW_USER_UNIQUE_MINS_KEY}:
                    continue
                if not isinstance(app_id, str) or not app_id:
                    continue
                if not isinstance(raw_app_usage, dict):
                    continue
                if app_id in app_category_lookup:
                    continue

                category = self._normalized_optional_string(
                    raw_app_usage.get(_RAW_USER_CATEGORY_KEY)
                )
                if category is not None:
                    app_category_lookup[app_id] = category

        return app_category_lookup

    def _build_network_lookup(self, data: dict[str, object]) -> dict[str, str]:
        """Build a lookup of network UUIDs/interface names to readable names."""
        network_lookup: dict[str, str] = {}
        for network in build_network_inventory(data):
            network_lookup[network.uuid] = network.name
            if network.interface_name is not None:
                network_lookup[network.interface_name] = network.name

        return network_lookup

    def _extract_allowed_ip_address(self, raw_allowed_ips: object) -> str | None:
        """Return the first peer address from one allowed-IPs list."""
        if not isinstance(raw_allowed_ips, list):
            return None

        for raw_allowed_ip in raw_allowed_ips:
            if not (allowed_ip := self._normalized_optional_string(raw_allowed_ip)):
                continue
            host_ip, _, _ = allowed_ip.partition("/")
            if host_ip:
                return host_ip

        return None

    def _build_named_lookup(self, data: dict[str, object], key: str) -> dict[str, str]:
        """Build a uid-to-name lookup for Firewalla tag collections."""
        raw_collection = data.get(key)
        if not isinstance(raw_collection, dict):
            return {}

        named_lookup: dict[str, str] = {}
        for item_id, raw_item in raw_collection.items():
            if not isinstance(item_id, str) or not item_id:
                continue
            if not isinstance(raw_item, dict):
                continue

            item_name = raw_item.get(_RAW_NAME_KEY)
            if isinstance(item_name, str) and item_name:
                named_lookup[item_id] = item_name

        return named_lookup

    def _build_affiliated_user_lookup(
        self, data: dict[str, object]
    ) -> dict[str, tuple[str, ...]]:
        """Build a lookup of group tags to affiliated user names."""
        raw_user_tags = data.get(_RAW_USER_TAGS_KEY)
        if not isinstance(raw_user_tags, dict):
            return {}

        affiliated_users: dict[str, list[str]] = {}
        for raw_user_tag in raw_user_tags.values():
            if not isinstance(raw_user_tag, dict):
                continue

            affiliated_tag = raw_user_tag.get("affiliatedTag")
            user_name = raw_user_tag.get(_RAW_NAME_KEY)
            if (
                not isinstance(affiliated_tag, str)
                or not affiliated_tag
                or not isinstance(user_name, str)
                or not user_name
            ):
                continue

            affiliated_users.setdefault(affiliated_tag, []).append(user_name)

        return {
            tag_id: tuple(sorted(user_names))
            for tag_id, user_names in affiliated_users.items()
        }

    def _build_host_lookup(self, data: dict[str, object]) -> dict[str, str]:
        """Build a lookup of host MAC addresses to host names."""
        return {
            host.mac: host.host_name for host in self._normalize_host_inventory(data)
        }

    def _build_host_domain_lookup(self, data: dict[str, object]) -> dict[str, str]:
        """Build a lookup of interface UUIDs to one primary search domain."""
        raw_network_profiles = data.get(_RAW_NETWORK_PROFILES_KEY)
        raw_network_config = data.get(_RAW_NETWORK_CONFIG_KEY)
        if not isinstance(raw_network_profiles, dict) or not isinstance(
            raw_network_config, dict
        ):
            return {}

        raw_dhcp = raw_network_config.get("dhcp")
        if not isinstance(raw_dhcp, dict):
            return {}

        domain_lookup: dict[str, str] = {}
        for interface_id, raw_profile in raw_network_profiles.items():
            if not isinstance(interface_id, str) or not isinstance(raw_profile, dict):
                continue

            interface_name = self._normalized_optional_string(
                raw_profile.get(_RAW_INTF_KEY)
            )
            if interface_name is None:
                continue

            raw_interface_dhcp = raw_dhcp.get(interface_name)
            if not isinstance(raw_interface_dhcp, dict):
                continue

            raw_search_domains = raw_interface_dhcp.get("searchDomain")
            if not isinstance(raw_search_domains, list):
                continue

            for raw_search_domain in raw_search_domains:
                if search_domain := self._normalized_optional_string(raw_search_domain):
                    domain_lookup[interface_id] = search_domain
                    break

        return domain_lookup

    @staticmethod
    def _normalized_optional_string(value: object) -> str | None:
        """Return a stripped string when one is present."""
        if not isinstance(value, str):
            return None
        stripped_value = value.strip()
        return stripped_value or None

    def _resolve_host_identity(
        self,
        raw_host: dict[str, object],
        *,
        dns_domain: str | None,
    ) -> tuple[str, str | None, str | None, str | None, str | None]:
        """Resolve user-facing and DNS-oriented identity fields for a host."""
        raw_name = self._normalized_optional_string(raw_host.get(_RAW_NAME_KEY))
        raw_backup_name = self._normalized_optional_string(
            raw_host.get(_RAW_HOST_BACKUP_NAME_KEY)
        )
        dhcp_name = self._normalized_optional_string(
            raw_host.get(_RAW_HOST_DHCP_NAME_KEY)
        )
        bonjour_name = self._normalized_optional_string(
            raw_host.get(_RAW_HOST_BONJOUR_NAME_KEY)
        )
        effective_dns_hostname = self._normalized_optional_string(
            raw_host.get(_RAW_HOST_LOCAL_DOMAIN_KEY)
        )
        customized_dns_hostname = self._normalized_optional_string(
            raw_host.get(_RAW_HOST_USER_LOCAL_DOMAIN_KEY)
        )
        dns_hostname = customized_dns_hostname or effective_dns_hostname or raw_name
        dns_fqdn = (
            f"{dns_hostname}.{dns_domain}"
            if dns_hostname is not None and dns_domain is not None
            else dns_hostname
        )

        raw_candidates = (
            raw_name,
            raw_backup_name,
            dhcp_name,
            bonjour_name,
            dns_fqdn,
        )
        candidates = [
            candidate
            for raw_candidate in raw_candidates
            if (candidate := self._normalized_optional_string(raw_candidate))
        ]
        unique_candidates = tuple(dict.fromkeys(candidates))

        if unique_candidates:
            return (
                unique_candidates[0],
                dns_hostname,
                dns_fqdn,
                dns_domain,
                dhcp_name,
            )

        if ip_address := self._normalized_optional_string(
            raw_host.get(_RAW_HOST_IP_KEY)
        ):
            return ip_address, dns_hostname, dns_fqdn, dns_domain, dhcp_name

        host_mac = self._normalized_optional_string(raw_host.get(_RAW_HOST_MAC_KEY))
        return (
            host_mac or _DEFAULT_BOX_NAME,
            dns_hostname,
            dns_fqdn,
            dns_domain,
            dhcp_name,
        )

    def _resolve_host_device_type(self, raw_host: dict[str, object]) -> str | None:
        """Resolve one normalized host device type from feedback or detect data."""
        raw_detect = raw_host.get(_RAW_HOST_DETECT_KEY)
        if not isinstance(raw_detect, dict):
            return None

        raw_feedback = raw_detect.get(_RAW_HOST_FEEDBACK_KEY)
        if isinstance(raw_feedback, dict) and (
            feedback_type := self._normalized_optional_string(
                raw_feedback.get(_RAW_HOST_TYPE_KEY)
            )
        ):
            return feedback_type

        return self._normalized_optional_string(raw_detect.get(_RAW_HOST_TYPE_KEY))

    def _resolve_host_membership(
        self,
        raw_host: dict[str, object],
        *,
        tags: dict[str, str],
        affiliated_users: dict[str, tuple[str, ...]],
    ) -> tuple[str | None, MembershipKind | None]:
        """Resolve a host's membership label and which kind it names.

        A group and a user assignment are the same protocol object — a host tag — so
        the label alone cannot say which. This resolver already knows, because it looks
        the tag up in `affiliated_users` before `tags`; that branch is the kind.
        """
        raw_tags = raw_host.get("tags")
        if not isinstance(raw_tags, list):
            return None, None

        label_names: list[str] = []
        kinds: list[MembershipKind] = []
        for raw_tag_id in raw_tags:
            if not isinstance(raw_tag_id, str) or not raw_tag_id:
                continue
            if user_names := affiliated_users.get(raw_tag_id):
                label_names.append(", ".join(user_names))
                kinds.append("user")
                continue
            if tag_name := tags.get(raw_tag_id):
                label_names.append(tag_name)
                kinds.append("group")

        if not label_names:
            return None, None

        label = ", ".join(dict.fromkeys(label_names))
        # A host holds exactly one membership, so a single kind is the normal case. A
        # mixed pair is not expected, and reporting no kind is honest where picking one
        # would assert which of two labels the kind belongs to.
        distinct = set(kinds)
        kind = distinct.pop() if len(distinct) == 1 else None
        return label, kind

    def _resolve_host_network_fields(
        self, interface_id: str | None, network_lookup: dict[str, str]
    ) -> tuple[str | None, str | None]:
        """Return one host's `(network_name, network_uuid)` from its interface.

        The name is display-only and the uuid is the deterministic match, so both are
        resolved together: they come from the same interface id and a caller that took
        one without the other would publish a name from a different network.
        """
        return (
            network_lookup.get(interface_id) if interface_id is not None else None,
            interface_id,
        )

    def _resolve_host_flow_bytes(
        self, flowsummary: object
    ) -> tuple[int | None, int | None]:
        """Return one host's `(download_bytes, upload_bytes)` from its flow summary.

        A peer and an ordinary host carry the same flow-summary shape, so the same
        extraction serves both.
        """
        if not isinstance(flowsummary, dict):
            return None, None
        return (
            self._coerce_int(flowsummary.get("inbytes")),
            self._coerce_int(flowsummary.get("outbytes")),
        )

    @staticmethod
    def _sorted_raw_ids(value: object) -> tuple[str, ...]:
        """Return the non-empty strings in one raw id list, deduplicated and sorted.

        Used for the tag references on both an ordinary host and a VPN peer, which
        hold the same kind of list and were otherwise read by two copies of this
        expression.
        """
        if not isinstance(value, list):
            return ()
        return tuple(sorted({item for item in value if isinstance(item, str) and item}))

    def _resolve_host_connection_type(
        self,
        raw_host: dict[str, object],
        *,
        device_tags: dict[str, str],
    ) -> str | None:
        """Resolve one readable connection-type label from host device tags."""
        raw_device_tags = raw_host.get(_RAW_DEVICE_TAGS_KEY)
        if not isinstance(raw_device_tags, list):
            return None

        resolved_types = [
            device_tag_name
            for raw_device_tag in raw_device_tags
            if isinstance(raw_device_tag, str)
            and (device_tag_name := device_tags.get(raw_device_tag))
        ]
        if not resolved_types:
            return None
        return ", ".join(dict.fromkeys(resolved_types))

    def _resolve_host_monitoring(self, raw_host: dict[str, object]) -> bool | None:
        """Resolve the app's per-host Monitoring toggle from the host policy."""
        return resolve_host_policy_monitoring(raw_host.get(_RAW_HOST_POLICY_KEY))

    def _resolve_host_emergency_access(
        self, raw_host: dict[str, object]
    ) -> tuple[bool | None, int | None]:
        """Resolve the app's per-host Emergency Access from the host policy."""
        return resolve_host_policy_emergency_access(raw_host.get(_RAW_HOST_POLICY_KEY))

    def _normalize_host_vpn_client(
        self, raw_host: dict[str, object]
    ) -> FirewallaHostVpnClient | None:
        """Normalize the minimal VPN client reference exposed on one host."""
        raw_policy = raw_host.get(_RAW_HOST_POLICY_KEY)
        if not isinstance(raw_policy, dict):
            return None

        raw_vpn_client = raw_policy.get(_RAW_HOST_VPN_CLIENT_KEY)
        if not isinstance(raw_vpn_client, dict):
            return None

        profile_id = self._normalized_optional_string(
            raw_vpn_client.get(_RAW_HOST_PROFILE_ID_KEY)
        )
        state = self._coerce_boolish(raw_vpn_client.get(_RAW_HOST_STATE_KEY))

        if profile_id is None and state is None:
            return None

        return FirewallaHostVpnClient(profile_id=profile_id, state=state)

    def _normalize_wireguard_peer_inventory(
        self,
        data: dict[str, object],
        *,
        network_lookup: dict[str, str],
        tags: dict[str, str],
        affiliated_users: dict[str, tuple[str, ...]],
    ) -> tuple[FirewallaHostRuntime, ...]:
        """Normalize standalone WireGuard peers into watched-device hosts."""
        return self._normalize_vpn_peer_inventory(
            data,
            raw_key=_RAW_WG_PEERS_KEY,
            mac_prefix="wg_peer",
            network_lookup=network_lookup,
            tags=tags,
            affiliated_users=affiliated_users,
        )

    def _normalize_amnezia_peer_inventory(
        self,
        data: dict[str, object],
        *,
        network_lookup: dict[str, str],
        tags: dict[str, str],
        affiliated_users: dict[str, tuple[str, ...]],
    ) -> tuple[FirewallaHostRuntime, ...]:
        """Normalize standalone Amnezia WG peers into watched-device hosts."""
        return self._normalize_vpn_peer_inventory(
            data,
            raw_key=_RAW_AWG_PEERS_KEY,
            mac_prefix="awg_peer",
            network_lookup=network_lookup,
            tags=tags,
            affiliated_users=affiliated_users,
        )

    def _normalize_vpn_peer_inventory(
        self,
        data: dict[str, object],
        *,
        raw_key: str,
        mac_prefix: str,
        network_lookup: dict[str, str],
        tags: dict[str, str],
        affiliated_users: dict[str, tuple[str, ...]],
    ) -> tuple[FirewallaHostRuntime, ...]:
        """Normalize standalone VPN peers into watched-device hosts."""
        raw_peers = data.get(raw_key)
        if not isinstance(raw_peers, list):
            return ()

        normalized_peers: list[FirewallaHostRuntime] = []
        for raw_peer in raw_peers:
            if not isinstance(raw_peer, dict):
                continue

            peer_uid = self._normalized_optional_string(raw_peer.get(_RAW_USER_UID_KEY))
            if peer_uid is None:
                continue

            raw_policy = raw_peer.get(_RAW_HOST_POLICY_KEY)
            raw_tags = raw_policy.get("tags") if isinstance(raw_policy, dict) else None
            peer_ip_address = self._extract_allowed_ip_address(
                raw_peer.get(_RAW_HOST_ALLOWED_IPS_KEY)
            )
            interface_id = self._normalized_optional_string(raw_peer.get(_RAW_INTF_KEY))
            flowsummary = raw_peer.get(_RAW_HOST_FLOWSUMMARY_KEY)
            membership_name, membership_kind = self._resolve_host_membership(
                {"tags": raw_tags} if isinstance(raw_tags, list) else {},
                tags=tags,
                affiliated_users=affiliated_users,
            )
            network_name, network_uuid = self._resolve_host_network_fields(
                interface_id, network_lookup
            )
            download_bytes, upload_bytes = self._resolve_host_flow_bytes(flowsummary)

            normalized_peers.append(
                FirewallaHostRuntime(
                    mac=f"{mac_prefix}:{peer_uid}",
                    host_name=(
                        self._normalized_optional_string(raw_peer.get(_RAW_NAME_KEY))
                        or peer_ip_address
                        or f"{mac_prefix}:{peer_uid}"
                    ),
                    ip_address=peer_ip_address,
                    group_name=membership_name,
                    membership_kind=membership_kind,
                    network_name=network_name,
                    network_uuid=network_uuid,
                    connection_type="vpn",
                    last_active=self._coerce_float(
                        raw_peer.get(_RAW_HOST_LAST_ACTIVE_TIMESTAMP_KEY)
                    ),
                    download_bytes=download_bytes,
                    upload_bytes=upload_bytes,
                    stale=None,
                    group_ids=self._sorted_raw_ids(raw_tags),
                )
            )

        return tuple(normalized_peers)

    def _normalize_host_inventory(
        self, data: dict[str, object]
    ) -> tuple[FirewallaHostRuntime, ...]:
        """Normalize the minimal host inventory used by watched-device surfaces."""
        raw_hosts = data.get(_RAW_HOSTS_KEY)
        if not isinstance(raw_hosts, list):
            raw_hosts = []

        network_lookup = self._build_network_lookup(data)
        host_domain_lookup = self._build_host_domain_lookup(data)
        tag_lookup = self._build_named_lookup(data, "tags")
        device_tag_lookup = self._build_named_lookup(data, _RAW_DEVICE_TAGS_KEY)
        affiliated_user_lookup = self._build_affiliated_user_lookup(data)

        normalized_hosts: list[FirewallaHostRuntime] = []
        for raw_host in raw_hosts:
            if not isinstance(raw_host, dict):
                continue

            host_mac = self._normalized_optional_string(raw_host.get(_RAW_HOST_MAC_KEY))
            if host_mac is None:
                continue

            interface_id = self._normalized_optional_string(raw_host.get(_RAW_INTF_KEY))
            (
                host_name,
                dns_hostname,
                dns_fqdn,
                dns_domain,
                dhcp_name,
            ) = self._resolve_host_identity(
                raw_host,
                dns_domain=(
                    host_domain_lookup.get(interface_id)
                    if interface_id is not None
                    else None
                ),
            )
            flowsummary = raw_host.get(_RAW_HOST_FLOWSUMMARY_KEY)
            membership_name, membership_kind = self._resolve_host_membership(
                raw_host,
                tags=tag_lookup,
                affiliated_users=affiliated_user_lookup,
            )
            network_name, network_uuid = self._resolve_host_network_fields(
                interface_id, network_lookup
            )
            download_bytes, upload_bytes = self._resolve_host_flow_bytes(flowsummary)
            emergency_access, emergency_access_until = (
                self._resolve_host_emergency_access(raw_host)
            )
            normalized_hosts.append(
                FirewallaHostRuntime(
                    mac=host_mac,
                    host_name=host_name,
                    ip_address=self._normalized_optional_string(
                        raw_host.get(_RAW_HOST_IP_KEY)
                    ),
                    dns_hostname=dns_hostname,
                    dns_domain=dns_domain,
                    dns_fqdn=dns_fqdn,
                    dhcp_name=dhcp_name,
                    group_name=membership_name,
                    membership_kind=membership_kind,
                    network_name=network_name,
                    network_uuid=network_uuid,
                    connection_type=self._resolve_host_connection_type(
                        raw_host,
                        device_tags=device_tag_lookup,
                    ),
                    last_active=self._coerce_float(
                        raw_host.get(_RAW_HOST_LAST_ACTIVE_KEY)
                    ),
                    first_found=normalized_epoch_seconds(
                        raw_host.get(_RAW_HOST_FIRST_FOUND_KEY)
                    ),
                    download_bytes=download_bytes,
                    upload_bytes=upload_bytes,
                    stale=self._coerce_boolish(raw_host.get(_RAW_HOST_STALE_KEY)),
                    host_device_type=self._resolve_host_device_type(raw_host),
                    vpn_client=self._normalize_host_vpn_client(raw_host),
                    group_ids=self._sorted_raw_ids(raw_host.get("tags")),
                    user_ids=self._sorted_raw_ids(raw_host.get(_RAW_USER_TAGS_KEY)),
                    monitoring=self._resolve_host_monitoring(raw_host),
                    emergency_access=emergency_access,
                    emergency_access_until=emergency_access_until,
                )
            )

        if not any(host.mac.startswith("wg_peer:") for host in normalized_hosts):
            normalized_hosts.extend(
                self._normalize_wireguard_peer_inventory(
                    data,
                    network_lookup=network_lookup,
                    tags=tag_lookup,
                    affiliated_users=affiliated_user_lookup,
                )
            )

        if not any(host.mac.startswith("awg_peer:") for host in normalized_hosts):
            normalized_hosts.extend(
                self._normalize_amnezia_peer_inventory(
                    data,
                    network_lookup=network_lookup,
                    tags=tag_lookup,
                    affiliated_users=affiliated_user_lookup,
                )
            )

        return tuple(normalized_hosts)

    def _normalize_user_inventory(
        self, data: dict[str, object]
    ) -> tuple[FirewallaUserRuntime, ...]:
        """Normalize watched-user data from the local runtime payload."""
        raw_user_tags = data.get(_RAW_USER_TAGS_KEY)
        if not isinstance(raw_user_tags, dict):
            return ()

        normalized_users: list[FirewallaUserRuntime] = []
        for raw_user_id, raw_user in raw_user_tags.items():
            if not isinstance(raw_user_id, str) or not raw_user_id:
                continue
            if not isinstance(raw_user, dict):
                continue

            user_type = self._normalized_optional_string(
                raw_user.get(_RAW_USER_TYPE_KEY)
            )
            if user_type is not None and user_type != "user":
                continue

            user_id = self._normalized_optional_string(raw_user.get(_RAW_USER_UID_KEY))
            if user_id is None:
                user_id = raw_user_id

            user_name = self._normalized_optional_string(raw_user.get(_RAW_NAME_KEY))
            if user_name is None:
                user_name = user_id

            affiliated_group_id = self._normalized_optional_string(
                raw_user.get(_RAW_USER_AFFILIATED_TAG_KEY)
            )
            raw_app_usage_today = raw_user.get(_RAW_USER_APP_TIME_USAGE_TODAY_KEY)
            raw_internet_usage_today = raw_user.get(
                _RAW_USER_INTERNET_TIME_USAGE_TODAY_KEY
            )
            app_usage_today = (
                self._normalize_user_app_usage_today(raw_app_usage_today)
                if isinstance(raw_app_usage_today, dict)
                else ()
            )
            raw_total_minutes_today = (
                self._coerce_int(raw_internet_usage_today.get(_RAW_USER_TOTAL_MINS_KEY))
                if isinstance(raw_internet_usage_today, dict)
                else None
            )
            raw_unique_minutes_today = (
                self._coerce_int(
                    raw_internet_usage_today.get(_RAW_USER_UNIQUE_MINS_KEY)
                )
                if isinstance(raw_internet_usage_today, dict)
                else None
            )

            if raw_total_minutes_today is None and isinstance(
                raw_app_usage_today, dict
            ):
                raw_total_minutes_today = self._coerce_int(
                    raw_app_usage_today.get(_RAW_USER_TOTAL_MINS_KEY)
                )

            if raw_unique_minutes_today is None and isinstance(
                raw_app_usage_today, dict
            ):
                raw_unique_minutes_today = self._coerce_int(
                    raw_app_usage_today.get(_RAW_USER_UNIQUE_MINS_KEY)
                )

            total_minutes_today = raw_total_minutes_today
            if total_minutes_today is None and app_usage_today:
                total_minutes_today = sum(
                    usage.total_minutes for usage in app_usage_today
                )

            unique_minutes_today = raw_unique_minutes_today
            if unique_minutes_today is None and app_usage_today:
                unique_minutes_today = sum(
                    usage.unique_minutes for usage in app_usage_today
                )

            normalized_users.append(
                FirewallaUserRuntime(
                    user_id=user_id,
                    name=user_name,
                    affiliated_group_id=affiliated_group_id,
                    affiliated_group_name=(
                        user_name if affiliated_group_id is not None else None
                    ),
                    total_minutes_today=total_minutes_today,
                    unique_minutes_today=unique_minutes_today,
                    app_usage_today=app_usage_today,
                )
            )

        return tuple(
            sorted(
                normalized_users,
                key=lambda user: (user.name.casefold(), user.user_id),
            )
        )

    def _normalize_group_inventory(
        self,
        data: dict[str, object],
        *,
        users: tuple[FirewallaUserRuntime, ...],
    ) -> tuple[FirewallaGroupRuntime, ...]:
        """Normalize the Firewalla host-tag collection into groups and users.

        A plain group and a user assignment are the same protocol object — a
        host tag — so they share one collection and are told apart by linkage,
        never by name: a tag is a user entry when a normalized user record names
        it as its ``affiliatedTag``. The backing tag's own name is discarded for
        user entries, because it may be a bare UUID or a stale legacy label.

        The affiliation map is built from the already-normalized users so the
        two collections can never disagree about which tag belongs to a user.
        """
        tag_lookup = self._build_named_lookup(data, "tags")
        affiliated_users = {
            user.affiliated_group_id: user
            for user in users
            if user.affiliated_group_id is not None
        }

        normalized_groups: list[FirewallaGroupRuntime] = []
        for group_id, tag_name in tag_lookup.items():
            affiliated_user = affiliated_users.get(group_id)
            if affiliated_user is None:
                normalized_groups.append(
                    FirewallaGroupRuntime(
                        group_id=group_id,
                        name=tag_name,
                        kind="group",
                    )
                )
                continue
            normalized_groups.append(
                FirewallaGroupRuntime(
                    group_id=group_id,
                    name=affiliated_user.name,
                    kind="user",
                    user_id=affiliated_user.user_id,
                )
            )

        return tuple(
            sorted(
                normalized_groups,
                key=lambda group: (group.name.casefold(), group.group_id),
            )
        )

    def _normalize_user_app_usage_today(
        self, raw_app_usage_today: dict[str, object]
    ) -> tuple[FirewallaUserAppUsage, ...]:
        """Normalize per-app usage buckets from one user payload."""
        normalized_usage: list[FirewallaUserAppUsage] = []
        for app_id, raw_app_usage in raw_app_usage_today.items():
            if app_id in {_RAW_USER_TOTAL_MINS_KEY, _RAW_USER_UNIQUE_MINS_KEY}:
                continue
            if not isinstance(app_id, str) or not app_id:
                continue
            if not isinstance(raw_app_usage, dict):
                continue

            total_minutes = self._coerce_int(
                raw_app_usage.get(_RAW_USER_TOTAL_MINS_KEY)
            )
            unique_minutes = self._coerce_int(
                raw_app_usage.get(_RAW_USER_UNIQUE_MINS_KEY)
            )
            if total_minutes is None and unique_minutes is None:
                continue

            normalized_usage.append(
                FirewallaUserAppUsage(
                    app_id=app_id,
                    category=self._normalized_optional_string(
                        raw_app_usage.get(_RAW_USER_CATEGORY_KEY)
                    ),
                    total_minutes=0 if total_minutes is None else total_minutes,
                    unique_minutes=0 if unique_minutes is None else unique_minutes,
                )
            )

        return tuple(
            sorted(
                normalized_usage,
                key=lambda usage: (-usage.total_minutes, usage.app_id.casefold()),
            )
        )

    def _resolve_tag_reference_name(
        self,
        tag_reference: str,
        *,
        tags: dict[str, str],
        device_tags: dict[str, str],
        user_tags: dict[str, str],
        networks: dict[str, str],
        affiliated_users: dict[str, tuple[str, ...]],
    ) -> tuple[str, str] | None:
        """Resolve a Firewalla tag reference into a readable name and kind."""
        tag_prefix, _, tag_value = tag_reference.partition(_RAW_TAG_SEPARATOR)
        if not tag_value:
            return None

        if tag_prefix == _RAW_TAG_PREFIX_GROUP:
            if user_names := affiliated_users.get(tag_value):
                return ", ".join(user_names), "user"
            if tag_name := tags.get(tag_value):
                return tag_name, "group"
            return None
        if tag_prefix == _RAW_TAG_PREFIX_DEVICE:
            if tag_name := device_tags.get(tag_value):
                # The machine register: a device tag names a host, and `device` is
                # reserved for the Firewalla box itself.
                return tag_name, "host"
            return None
        if tag_prefix in {_RAW_TAG_PREFIX_USER, _RAW_TAG_PREFIX_USER_ALT}:
            if tag_name := user_tags.get(tag_value):
                return tag_name, "user"
            return None
        if tag_prefix == _RAW_TAG_PREFIX_NETWORK:
            if tag_name := networks.get(tag_value):
                return tag_name, "network"
            return None
        return None

    def _resolve_rule_applicability(
        self,
        raw_rule: dict[str, object],
        *,
        tags: dict[str, str],
        device_tags: dict[str, str],
        user_tags: dict[str, str],
        networks: dict[str, str],
        affiliated_users: dict[str, tuple[str, ...]],
    ) -> tuple[tuple[str, str], ...]:
        """Resolve tag-based rule applicability into readable labels and kinds."""
        raw_tags = raw_rule.get(_RAW_RULE_TAGS_KEY)
        if not isinstance(raw_tags, list):
            return ()

        resolved_tags = [
            resolved_entry
            for tag_reference in raw_tags
            if isinstance(tag_reference, str)
            and (
                resolved_entry := self._resolve_tag_reference_name(
                    tag_reference,
                    tags=tags,
                    device_tags=device_tags,
                    user_tags=user_tags,
                    networks=networks,
                    affiliated_users=affiliated_users,
                )
            )
        ]
        return tuple(dict.fromkeys(resolved_tags))

    def _resolve_target_name(
        self,
        raw_rule: dict[str, object],
        *,
        target: str,
        target_type: str,
        categories: dict[str, str],
        networks: dict[str, str],
        tags: dict[str, str],
        device_tags: dict[str, str],
        user_tags: dict[str, str],
        hosts: dict[str, str],
        affiliated_users: dict[str, tuple[str, ...]],
    ) -> str | None:
        """Resolve a human-readable target name for one policy rule."""
        explicit_target_name = raw_rule.get(_RAW_RULE_TARGET_NAME_KEY)
        if isinstance(explicit_target_name, str) and explicit_target_name:
            return explicit_target_name

        if target_type == _RULE_TARGET_TYPE_MAC:
            if target == _RULE_TARGET_TAG:
                raw_tags = raw_rule.get(_RAW_RULE_TAGS_KEY)
                if isinstance(raw_tags, list):
                    resolved_tags = [
                        resolved_entry[0]
                        for tag_reference in raw_tags
                        if isinstance(tag_reference, str)
                        and (
                            resolved_entry := self._resolve_tag_reference_name(
                                tag_reference,
                                tags=tags,
                                device_tags=device_tags,
                                user_tags=user_tags,
                                networks=networks,
                                affiliated_users=affiliated_users,
                            )
                        )
                    ]
                    if resolved_tags:
                        return ", ".join(resolved_tags)

                # A host-scoped Internet Block carries the TAG sentinel with
                # the host MACs in `scope` and no `tag`, so the host lookup is
                # the remaining way to name it.
                if scope_name := self._resolve_host_scope_name(raw_rule, hosts=hosts):
                    return scope_name
                return None

            mac_key = normalize_mac_address(target) or target
            return hosts.get(mac_key)

        if target_type == _RULE_TARGET_TYPE_NETWORK:
            return networks.get(target)

        if target_type == _RULE_TARGET_TYPE_CATEGORY:
            app_name = raw_rule.get(_RAW_RULE_APP_NAME_KEY)
            if isinstance(app_name, str) and app_name:
                return app_name.replace("_", " ").title()
            if target in categories:
                return categories[target]
            if target.startswith(_RULE_TARGET_LIST_PREFIX):
                trimmed_target = target.removeprefix(_RULE_TARGET_LIST_PREFIX)
                if trimmed_target in categories:
                    return categories[trimmed_target]
            if target.replace("_", "").isalnum() and not target.startswith(
                _RULE_TARGET_LIST_PREFIX
            ):
                return target.replace("_", " ")
            if "_" in target and not target.startswith(_RULE_TARGET_LIST_PREFIX):
                return target.replace("_", " ")

        return None

    def _resolve_host_scope_name(
        self,
        raw_rule: dict[str, object],
        *,
        hosts: dict[str, str],
    ) -> str | None:
        """Build a readable label for a rule scoped by host MACs in `scope`.

        The box expresses a per-host Internet Block as the `TAG` sentinel target
        with the host MACs in `scope` and no `tag` list. Each MAC resolves to
        `host_name [MAC]` so the host name and stable identity both appear;
        an unknown host, or one whose name is its own MAC, renders as the MAC
        alone rather than dropping the label back to a bare action.
        """
        raw_scope = raw_rule.get(_RAW_RULE_SCOPE_KEY)
        if not isinstance(raw_scope, list):
            return None

        labels: list[str] = []
        for raw_mac in raw_scope:
            if not isinstance(raw_mac, str):
                continue
            mac_key = normalize_mac_address(raw_mac)
            if mac_key is None:
                continue
            host_name = hosts.get(mac_key)
            display = (
                f"{host_name} [{mac_key}]"
                if host_name is not None and host_name.casefold() != mac_key.casefold()
                else mac_key
            )
            labels.append(display)

        return ", ".join(dict.fromkeys(labels)) or None

    def _coerce_float(self, value: object) -> float | None:
        """Coerce a Firewalla numeric-like value to float.

        Delegates to the shared coercion policy; the API layer owns parsing but
        not the numeric policy, which every layer now shares.
        """
        return normalized_float(value)

    def _coerce_int(self, value: object) -> int | None:
        """Coerce a Firewalla numeric-like value to int.

        Delegates to the shared coercion policy. Unlike the previous local
        implementation this no longer reads ``True`` as ``1``: a boolean where a
        count belongs is a protocol anomaly, and a wrong number is worse than an
        absent one.
        """
        return normalized_int(value)

    def _coerce_non_negative_int(self, value: object) -> int | None:
        """Coerce a non-negative integer, treating negative sentinels as absent.

        Uses the shared integral policy so a fractional float is absent
        rather than silently floored.
        """
        parsed = normalized_integral_int(value)
        return parsed if parsed is not None and parsed >= 0 else None

    def _coerce_boolish(self, value: object) -> bool | None:
        """Coerce a Firewalla bool-like value to bool.

        Delegates to the shared boolean policy. That policy rejects the empty
        string; this method previously read it as ``False``, which is wrong for
        the one field that actually sends it (``useBf``, see the policy
        docstring). No field routed through here sends an empty string today, so
        the change is a latent-trap removal rather than a behaviour change.
        """
        return normalized_bool(value)

    def _normalize_policy_rules(
        self,
        data: dict[str, object],
        *,
        host_lookup: dict[str, str],
    ) -> tuple[FirewallaPolicyRule, ...]:
        """Normalize Firewalla policy rules into a stable typed MVP shape."""
        raw_rules = data.get(_RAW_POLICY_RULES_KEY)
        if not isinstance(raw_rules, list):
            return ()

        category_lookup = self._build_category_lookup(data)
        app_category_lookup = self._build_app_category_lookup(data)
        network_lookup = self._build_network_lookup(data)
        tag_lookup = self._build_named_lookup(data, "tags")
        device_tag_lookup = self._build_named_lookup(data, _RAW_DEVICE_TAGS_KEY)
        user_tag_lookup = self._build_named_lookup(data, _RAW_USER_TAGS_KEY)
        affiliated_user_lookup = self._build_affiliated_user_lookup(data)
        normalized_rules: list[FirewallaPolicyRule] = []
        for raw_rule in raw_rules:
            if not isinstance(raw_rule, dict):
                continue

            raw_rule_id = raw_rule.get(_RAW_RULE_ID_KEY)
            raw_action = raw_rule.get(_RAW_RULE_ACTION_KEY)
            raw_target = raw_rule.get(_RAW_RULE_TARGET_KEY)
            raw_target_type = raw_rule.get(_RAW_RULE_TYPE_KEY)
            if not isinstance(raw_rule_id, str) or not raw_rule_id:
                continue
            if not isinstance(raw_action, str) or not raw_action:
                continue
            if not isinstance(raw_target, str) or not raw_target:
                continue
            if not isinstance(raw_target_type, str) or not raw_target_type:
                continue

            direction = raw_rule.get(_RAW_RULE_DIRECTION_KEY)
            purpose = raw_rule.get(_RAW_RULE_PURPOSE_KEY)
            scope_value = raw_rule.get(_RAW_RULE_SCOPE_KEY)
            scope = (
                tuple(item for item in scope_value if isinstance(item, str) and item)
                if isinstance(scope_value, list)
                else ()
            )
            raw_tag_refs = raw_rule.get(_RAW_RULE_TAGS_KEY)
            tag_refs = (
                tuple(item for item in raw_tag_refs if isinstance(item, str) and item)
                if isinstance(raw_tag_refs, list)
                else ()
            )

            disabled = raw_rule.get(_RAW_RULE_DISABLED_KEY)
            enabled = disabled not in _DISABLED_TRUE_VALUES
            if isinstance(disabled, bool):
                enabled = not disabled

            activated_time = self._coerce_float(
                raw_rule.get(_RAW_RULE_ACTIVATED_TIME_KEY)
            )
            updated_time = self._coerce_float(raw_rule.get(_RAW_RULE_UPDATED_TIME_KEY))
            last_activated_time = self._coerce_float(
                raw_rule.get(_RAW_RULE_LAST_ACTIVATED_TIME_KEY)
            )
            expire_seconds = self._coerce_int(raw_rule.get(_RAW_RULE_EXPIRE_KEY))
            auto_delete_when_expires = self._coerce_boolish(
                raw_rule.get(_RAW_RULE_AUTO_DELETE_WHEN_EXPIRES_KEY)
            )
            dnsmasq_only = self._coerce_boolish(
                raw_rule.get(_RAW_RULE_DNSMASQ_ONLY_KEY)
            )
            expires_at = (
                activated_time + expire_seconds
                if activated_time is not None and expire_seconds is not None
                else None
            )

            target_name = self._resolve_target_name(
                raw_rule,
                target=raw_target,
                target_type=raw_target_type,
                categories=category_lookup,
                networks=network_lookup,
                tags=tag_lookup,
                device_tags=device_tag_lookup,
                user_tags=user_tag_lookup,
                hosts=host_lookup,
                affiliated_users=affiliated_user_lookup,
            )
            app_name = self._normalized_optional_string(
                raw_rule.get(_RAW_RULE_APP_NAME_KEY)
            )
            applies_to = self._resolve_rule_applicability(
                raw_rule,
                tags=tag_lookup,
                device_tags=device_tag_lookup,
                user_tags=user_tag_lookup,
                networks=network_lookup,
                affiliated_users=affiliated_user_lookup,
            )
            category = (
                app_category_lookup.get(app_name)
                if (
                    raw_target_type == _RULE_TARGET_TYPE_CATEGORY
                    and app_name is not None
                )
                else None
            )

            normalized_rules.append(
                FirewallaPolicyRule(
                    rule_id=raw_rule_id,
                    action=raw_action,
                    target=raw_target,
                    target_type=raw_target_type,
                    direction=direction if isinstance(direction, str) else None,
                    enabled=enabled,
                    purpose=purpose if isinstance(purpose, str) else None,
                    scope=scope,
                    tag_refs=tag_refs,
                    target_name=target_name,
                    applies_to=tuple(name for name, _kind in applies_to),
                    applies_to_kind=tuple(kind for _name, kind in applies_to),
                    activated_time=activated_time,
                    updated_time=updated_time,
                    last_activated_time=last_activated_time,
                    expire_seconds=expire_seconds,
                    expires_at=expires_at,
                    auto_delete_when_expires=auto_delete_when_expires,
                    dnsmasq_only=dnsmasq_only,
                    category=category,
                    hit_count=self._coerce_int(raw_rule.get(_RAW_RULE_HIT_COUNT_KEY))
                    or 0,
                    last_hit=self._normalize_rule_hit(raw_rule),
                    raw_update_payload=dict(raw_rule),
                )
            )

        return tuple(normalized_rules)

    def _normalize_rule_hit(
        self, raw_rule: dict[str, object]
    ) -> FirewallaFlowRecord | None:
        """Normalize the last flow a rule matched, when the box reports one.

        Firewalla keeps only the most recent match per rule, so an absent value
        means "never matched", not "no data available".

        Read with the shared flow-record reader rather than locally: measured,
        ``lastHitFlow`` is the *same shape* a flow-log record is -- all 32 fields
        a live flow-log record carried appear here too -- so a local reader would
        be a second subset that silently drops whatever it did not list.
        """
        raw_flow = raw_rule.get(_RAW_RULE_LAST_HIT_FLOW_KEY)
        if not isinstance(raw_flow, dict):
            return None

        return build_flow_record(raw_flow)

    def _count_exception_rules(self, data: dict[str, object]) -> int:
        """Return the number of exception rules exposed by the init payload."""
        raw_exception_rules = data.get(_RAW_EXCEPTION_RULES_KEY)
        if not isinstance(raw_exception_rules, list):
            return 0
        return len(raw_exception_rules)

    @classmethod
    def _normalize_alarm_exceptions(
        cls, data: dict[str, object]
    ) -> tuple[FirewallaAlarmException, ...]:
        """Normalize exception records while retaining their raw payload."""
        raw_exceptions = data.get(_RAW_EXCEPTION_RULES_KEY)
        if not isinstance(raw_exceptions, list):
            return ()

        exceptions: list[FirewallaAlarmException] = []
        for raw_exception in raw_exceptions:
            if not isinstance(raw_exception, dict):
                continue
            exception_id = cls._normalize_alarm_string(raw_exception.get("eid"))
            if exception_id is None:
                continue
            raw_expiry = raw_exception.get("expireTs")
            try:
                expires_at = int(raw_expiry) if raw_expiry is not None else None
            except (TypeError, ValueError):
                expires_at = None
            exceptions.append(
                FirewallaAlarmException(
                    exception_id=exception_id,
                    alarm_id=cls._normalize_alarm_string(raw_exception.get("aid")),
                    alarm_type=cls._normalize_alarm_string(
                        raw_exception.get("alarm_type")
                    ),
                    target_type=cls._normalize_alarm_string(
                        raw_exception.get("if.type")
                    ),
                    target=cls._normalize_alarm_string(raw_exception.get("if.target")),
                    target_name=cls._normalize_alarm_string(
                        raw_exception.get("target_name")
                    ),
                    expires_at=expires_at,
                    raw_payload=dict(raw_exception),
                )
            )
        return tuple(exceptions)

    @staticmethod
    def _normalize_alarm_string(value: object) -> str | None:
        """Return a non-empty alarm string value."""
        if not isinstance(value, str):
            return None
        return value.strip() or None

    @classmethod
    def normalize_alarm_record(
        cls, raw_alarm: dict[str, object], *, is_archived: bool = False
    ) -> FirewallaAlarm | None:
        """Normalize one alarm without exposing raw protocol keys as fields."""
        alarm_id = cls._normalize_alarm_string(raw_alarm.get(_RAW_ALARM_ID_KEY))
        if alarm_id is None:
            return None
        raw_timestamp = raw_alarm.get(_RAW_ALARM_TIMESTAMP_KEY)
        try:
            fired_at = (
                float(raw_timestamp)
                if isinstance(raw_timestamp, (float, int, str))
                else None
            )
        except (TypeError, ValueError):
            fired_at = None
        return FirewallaAlarm(
            alarm_id=alarm_id,
            alarm_type=cls._normalize_alarm_string(raw_alarm.get(_RAW_ALARM_TYPE_KEY)),
            device_name=cls._normalize_alarm_string(
                raw_alarm.get(_RAW_ALARM_DEVICE_KEY)
            ),
            message=cls._normalize_alarm_string(raw_alarm.get(_RAW_ALARM_MESSAGE_KEY)),
            state=cls._normalize_alarm_string(raw_alarm.get(_RAW_ALARM_STATE_KEY)),
            is_archived=is_archived,
            fired_at=fired_at,
            remote_category=cls._normalize_alarm_string(
                raw_alarm.get(_RAW_ALARM_REMOTE_CATEGORY_KEY)
            ),
            remote_host=cls._normalize_alarm_string(
                raw_alarm.get(_RAW_ALARM_REMOTE_HOST_KEY)
            ),
            remote_ip=cls._normalize_alarm_string(
                raw_alarm.get(_RAW_ALARM_REMOTE_IP_KEY)
            ),
            remote_app=cls._normalize_alarm_string(
                raw_alarm.get(_RAW_ALARM_REMOTE_APP_KEY)
            ),
            remote_region=cls._normalize_alarm_string(
                raw_alarm.get(_RAW_ALARM_REMOTE_REGION_KEY)
            ),
            remote_latitude=cls._normalize_alarm_string(
                raw_alarm.get(_RAW_ALARM_REMOTE_LATITUDE_KEY)
            ),
            remote_longitude=cls._normalize_alarm_string(
                raw_alarm.get(_RAW_ALARM_REMOTE_LONGITUDE_KEY)
            ),
            interface_name=cls._normalize_alarm_string(
                raw_alarm.get(_RAW_ALARM_INTERFACE_NAME_KEY)
            ),
            protocol=cls._normalize_alarm_string(
                raw_alarm.get(_RAW_ALARM_PROTOCOL_KEY)
            ),
            severity=cls._normalize_alarm_string(
                raw_alarm.get(_RAW_ALARM_SEVERITY_KEY)
            ),
            raw_payload=dict(raw_alarm),
        )

    @classmethod
    def _normalize_alarms(cls, data: dict[str, object]) -> tuple[FirewallaAlarm, ...]:
        """Normalize active alarms in one init payload."""
        raw_alarms = data.get(_RAW_ALARMS_KEY)
        if not isinstance(raw_alarms, list):
            return ()
        return tuple(
            alarm
            for raw_alarm in raw_alarms
            if isinstance(raw_alarm, dict)
            and (alarm := cls.normalize_alarm_record(raw_alarm)) is not None
        )

    @staticmethod
    def _alarm_count(data: dict[str, object], key: str) -> int:
        """Return a non-negative integer alarm count from the init payload.

        Uses the shared coercion policy rather than a bare ``isinstance`` check:
        the box sends several other counts as numeric strings, so an inline
        integer test would silently report zero if these ever followed suit.
        """
        return normalized_int(data.get(key)) or 0

    def build_runtime_snapshot(
        self, data: dict[str, object]
    ) -> FirewallaRuntimeSnapshot:
        """Build a coordinator-ready snapshot from one raw init payload."""
        hosts = self._normalize_host_inventory(data)
        users = self._normalize_user_inventory(data)
        groups = self._normalize_group_inventory(data, users=users)
        return FirewallaRuntimeSnapshot(
            appliance_identity=self._extract_appliance_identity(data),
            appliance_runtime=self._extract_appliance_runtime(data),
            policy_rules=self._normalize_policy_rules(
                data,
                host_lookup={
                    normalize_mac_address(host.mac) or host.mac: host.host_name
                    for host in hosts
                },
            ),
            exception_rule_count=self._count_exception_rules(data),
            hosts=hosts,
            groups=groups,
            users=users,
            speed_tests=self._extract_speed_test_records(data),
            alarms=self._normalize_alarms(data),
            alarm_exceptions=self._normalize_alarm_exceptions(data),
            active_alarm_count=self._alarm_count(data, _RAW_ACTIVE_ALARM_COUNT_KEY),
            archived_alarm_count=self._alarm_count(data, _RAW_ARCHIVED_ALARM_COUNT_KEY),
            pending_alarm_count=self._alarm_count(data, _RAW_PENDING_ALARM_COUNT_KEY),
        )

    async def async_get_runtime_snapshot(self) -> FirewallaRuntimeSnapshot:
        """Fetch the runtime snapshot used by the coordinator."""
        return self.build_runtime_snapshot(await self.async_get_runtime_init_payload())
