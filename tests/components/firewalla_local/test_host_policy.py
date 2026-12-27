"""Tests for the shared host policy parsing.

The API normalizer and the manager's optimistic update both call these helpers,
so the encodings the box actually writes are pinned here rather than in either
caller.
"""

from __future__ import annotations

import pytest

from custom_components.firewalla_local.utils.host_policy import (
    resolve_host_policy_emergency_access,
    resolve_host_policy_monitoring,
)


@pytest.mark.parametrize(
    ("policy", "expected"),
    [
        pytest.param(None, True, id="no_policy"),
        pytest.param({"tags": ["10"]}, True, id="missing_key"),
        pytest.param({"monitor": True}, True, id="true"),
        pytest.param({"monitor": False}, False, id="false"),
        pytest.param({"monitor": "false"}, False, id="string_false"),
        pytest.param({"monitor": 0}, False, id="int_zero"),
        pytest.param({"monitor": "maybe"}, None, id="unreadable"),
    ],
)
def test_resolve_host_policy_monitoring(policy: object, expected: bool | None) -> None:
    """A missing Monitor key is the box default; an unreadable one is not."""
    assert resolve_host_policy_monitoring(policy) is expected


@pytest.mark.parametrize(
    ("policy", "expected"),
    [
        pytest.param(None, (False, None), id="no_policy"),
        pytest.param({"tags": ["10"]}, (False, None), id="missing_acl"),
        pytest.param({"acl": True}, (False, None), id="acl_true_off"),
        pytest.param(
            {
                "acl": True,
                "aclTimer": {"state": True, "time": 1796188308},
            },
            (False, None),
            id="timer_ignored_when_acl_true",
        ),
        pytest.param({"acl": False}, (True, None), id="acl_false_no_timer"),
        pytest.param(
            {"acl": False, "aclTimer": {}},
            (True, None),
            id="acl_false_empty_timer",
        ),
        pytest.param(
            {
                "acl": False,
                "aclTimer": {"state": True, "time": 1796188308},
            },
            (True, 1796188308),
            id="timed",
        ),
        pytest.param(
            {
                "acl": False,
                "aclTimer": {"state": "true", "time": 1796188308.9},
            },
            (True, 1796188308),
            id="boolish_state_float_time",
        ),
        pytest.param(
            {
                "acl": False,
                "aclTimer": {"state": False, "time": 1796188308},
            },
            (True, None),
            id="timer_state_off",
        ),
        pytest.param(
            {
                "acl": False,
                "aclTimer": {"state": True, "time": 0},
            },
            (True, None),
            id="non_positive_time",
        ),
        pytest.param(
            {
                "acl": False,
                "aclTimer": {"state": True, "time": True},
            },
            (True, None),
            id="bool_time_rejected",
        ),
        pytest.param({"acl": "maybe"}, (None, None), id="unreadable_acl"),
    ],
)
def test_resolve_host_policy_emergency_access(
    policy: object, expected: tuple[bool | None, int | None]
) -> None:
    """Emergency Access is `acl: false` with an optional box-run timer."""
    assert resolve_host_policy_emergency_access(policy) == expected
