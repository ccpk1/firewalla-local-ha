"""Pure parsing of host policy toggles shared by the API and manager layers.

The API normalizer and the manager's optimistic update both read the app's
per-host Monitoring and Emergency Access values from a host policy block. They
must decode a value the same way, or a write shows one value until the next poll
replaces it with the box's.
"""

from __future__ import annotations

from typing import Final

from .values import normalized_bool

HOST_POLICY_MONITOR_KEY: Final = "monitor"
HOST_POLICY_ACL_KEY: Final = "acl"
HOST_POLICY_ACL_TIMER_KEY: Final = "aclTimer"


def resolve_host_policy_monitoring(policy: object) -> bool | None:
    """Return the app's per-host Monitoring toggle from one host policy block.

    The box writes `policy.monitor` only once monitoring has been changed, and it
    treats an absent key as monitored, so a missing key or a missing policy
    resolves to True. A value present but unreadable resolves to None rather than
    to the default, because it is not an absent key.
    """
    if not isinstance(policy, dict) or HOST_POLICY_MONITOR_KEY not in policy:
        return True
    return normalized_bool(policy[HOST_POLICY_MONITOR_KEY])


def resolve_host_policy_emergency_access(
    policy: object,
) -> tuple[bool | None, int | None]:
    """Return the app's per-host Emergency Access from one host policy block.

    Emergency Access is `policy.acl: false`; the box enforces rules on a host
    unless `acl` is false, so a missing key or policy means it is off. A timed
    one also carries `aclTimer: {state: true, time: <epoch s>}`, the moment the
    box turns `acl` back on by itself.
    """
    if not isinstance(policy, dict) or HOST_POLICY_ACL_KEY not in policy:
        return False, None
    acl = normalized_bool(policy[HOST_POLICY_ACL_KEY])
    if acl is None:
        return None, None
    if acl:
        return False, None
    timer = policy.get(HOST_POLICY_ACL_TIMER_KEY)
    until: int | None = None
    if isinstance(timer, dict) and normalized_bool(timer.get("state")):
        raw_time = timer.get("time")
        if isinstance(raw_time, (int, float)) and not isinstance(raw_time, bool):
            until = int(raw_time) if raw_time > 0 else None
    return True, until
