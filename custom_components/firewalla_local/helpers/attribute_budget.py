"""Bounded serialization for published attribute dictionaries (D9).

Every integration attribute dictionary is budgeted at 12,288 UTF-8 bytes of
compact JSON, and the complete Home Assistant state dictionary (attributes
plus HA-added fields) must stay below 16,384 bytes. Lists shed in a fixed
priority order -- bounded detail lists first, then trailing port records in
stable order -- and any shedding sets ``details_truncated`` so a consumer can
tell a complete dictionary from a shed one.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from typing import Any, Final

#: Byte budget for one integration attribute dictionary, measured as compact
#: JSON in UTF-8.
ATTRIBUTE_BUDGET_BYTES: Final = 12_288
#: Byte budget for the complete HA state dictionary including HA-added fields.
HA_STATE_BUDGET_BYTES: Final = 16_384
#: Marker set when shedding removed detail; its own bytes count toward the fit.
TRUNCATION_MARKER: Final = "details_truncated"
#: Default cap for bounded detail lists (host, weak-host and mapping lists).
DEFAULT_LIST_CAP: Final = 20
#: Bound for new display text, applied at a character boundary.
DISPLAY_TEXT_BOUND_BYTES: Final = 128

#: Fit predicate: receives a candidate dictionary and reports whether it fits
#: the budget with the truncation marker counted.
FitCheck = Callable[[Mapping[str, Any]], bool]

#: One shedding pass: receives a copy of the working dictionary plus the fit
#: predicate, and returns the shed copy, or an unchanged dictionary when it
#: has nothing left to shed. Converging steps (port prefix selection) shed
#: everything they can in one call; single-shot steps shed once.
BudgetStep = Callable[[dict[str, Any], FitCheck], dict[str, Any]]


def measure_bytes(attributes: Mapping[str, Any]) -> int:
    """Return the compact-JSON UTF-8 byte size of one attribute dictionary.

    Multibyte text measures as UTF-8, matching the Home Assistant encoder:
    ``ensure_ascii`` stays off so ``é`` counts two bytes, not six. Key order
    is sorted so repeated polls of the same content measure the same,
    regardless of the order the payload delivered its maps in; key order
    never changes the byte length.
    """
    return len(
        json.dumps(
            attributes,
            separators=(",", ":"),
            sort_keys=True,
            default=str,
            ensure_ascii=False,
        ).encode("utf-8")
    )


def fits_attribute_budget(attributes: Mapping[str, Any]) -> bool:
    """Return whether one attribute dictionary fits the per-entity budget."""
    return measure_bytes(attributes) <= ATTRIBUTE_BUDGET_BYTES


def cap_list(
    values: list[Any], limit: int = DEFAULT_LIST_CAP
) -> tuple[list[Any], bool]:
    """Cap one detail list, reporting whether entries were shed."""
    if len(values) <= limit:
        return values, False
    return values[:limit], True


def bound_text(
    text: str, limit_bytes: int = DISPLAY_TEXT_BOUND_BYTES
) -> tuple[str, bool]:
    """Bound display text to a byte limit at a character boundary."""
    raw = text.encode("utf-8")
    if len(raw) <= limit_bytes:
        return text, False
    return raw[:limit_bytes].decode("utf-8", errors="ignore"), True


def drop_trailing_records(ports_key: str) -> BudgetStep:
    """Return a step shedding trailing records of one ports map.

    The numerically- or lexically-last records shed first via bounded prefix
    selection: the candidate keys sort once into canonical order and a binary
    search keeps the largest fitting prefix, so one call converges instead of
    re-serializing the whole dictionary per dropped record. The surviving
    records keep their original relative order.
    """

    def _step(attributes: dict[str, Any], fits: FitCheck) -> dict[str, Any]:
        ports = attributes.get(ports_key)
        if not isinstance(ports, dict) or not ports:
            return attributes
        if fits(attributes):
            return attributes
        ordered = sorted(ports, key=_record_order_key)
        lo, hi = 0, len(ordered)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            candidate = {
                **attributes,
                ports_key: {key: ports[key] for key in ordered[:mid]},
            }
            if fits(candidate):
                lo = mid
            else:
                hi = mid - 1
        if lo == len(ordered):
            return attributes
        return {
            **attributes,
            ports_key: {key: ports[key] for key in ordered[:lo]},
        }

    return _step


def _record_order_key(name: object) -> tuple[int, int, str]:
    """Order port records numerically for digit keys, lexically otherwise.

    Switch ports are decimal strings, so a lexicographic sort would shed
    ``"9"`` before ``"10"``. Digit keys compare by value first; anything
    else (``"eth0"``, unexpected shapes) keeps lexical order after them.
    """
    if isinstance(name, str):
        try:
            return (0, int(name), name)
        except ValueError:
            pass
    return (1, 0, str(name))


#: Original Gold port row contract: these keys are never shed from System
#: Status. Extensions shed as a group first; additions suppress next.
GOLD_PORT_ORIGINAL_KEYS: Final = frozenset({"link", "speed_mbps", "mac"})


def drop_gold_port_extensions(ports_key: str) -> BudgetStep:
    """Return a step stripping Gold port extension fields as one group.

    ``duplex``, ``link_drops`` and ``errors`` shed together across every port
    record while the original ``{link, speed_mbps, mac}`` rows survive
    untouched.
    """

    def _step(attributes: dict[str, Any], _fits: FitCheck) -> dict[str, Any]:
        ports = attributes.get(ports_key)
        if not isinstance(ports, dict):
            return attributes
        changed = False
        stripped: dict[str, Any] = {}
        for name, record in ports.items():
            if isinstance(record, dict) and any(
                key not in GOLD_PORT_ORIGINAL_KEYS for key in record
            ):
                stripped[name] = {
                    key: value
                    for key, value in record.items()
                    if key in GOLD_PORT_ORIGINAL_KEYS
                }
                changed = True
            else:
                stripped[name] = record
        if not changed:
            return attributes
        return {**attributes, ports_key: stripped}

    return _step


def suppress_keys(*keys: str) -> BudgetStep:
    """Return a step removing the listed keys as one atomic group.

    Paired keys (a timestamp and its epoch twin) are passed together so a
    pair is never split: either the whole group publishes or none of it does.
    """

    def _step(attributes: dict[str, Any], _fits: FitCheck) -> dict[str, Any]:
        if not any(key in attributes for key in keys):
            return attributes
        return {key: value for key, value in attributes.items() if key not in keys}

    return _step


def cap_vlan_lists(ports_key: str, limit: int = DEFAULT_LIST_CAP) -> BudgetStep:
    """Return a step capping tagged/untagged VLAN lists inside one ports map.

    VLAN membership lists are optional settings lists: they shed before port
    records do, and only when the dictionary is over budget, so ordinary
    trunks publish complete membership.
    """

    def _step(attributes: dict[str, Any], _fits: FitCheck) -> dict[str, Any]:
        ports = attributes.get(ports_key)
        if not isinstance(ports, dict):
            return attributes
        changed = False
        trimmed: dict[str, Any] = {}
        for name, record in ports.items():
            if not isinstance(record, dict):
                trimmed[name] = record
                continue
            new_record = dict(record)
            for list_key in ("tagged", "untagged"):
                values = new_record.get(list_key)
                if isinstance(values, list) and len(values) > limit:
                    new_record[list_key] = values[:limit]
                    changed = True
            trimmed[name] = new_record
        if not changed:
            return attributes
        return {**attributes, ports_key: trimmed}

    return _step


def apply_budget(
    attributes: Mapping[str, Any],
    steps: tuple[BudgetStep, ...],
    *,
    marker_key: str = TRUNCATION_MARKER,
    force_truncated: bool = False,
) -> dict[str, Any]:
    """Shed detail until one attribute dictionary fits the budget.

    Steps run in priority order and repeat until the dictionary (including
    the marker's own bytes) fits or no step sheds anything further. The
    marker is set when a step shed detail, or whenever ``force_truncated``
    reports out-of-band truncation (bounded display text, skipped records).
    A dictionary that already fits with no forced truncation returns
    untouched and unmarked.
    """
    working = dict(attributes)
    if not force_truncated and _fits_with_marker(working, False, marker_key):
        return working
    shed = force_truncated

    def _fits(candidate: Mapping[str, Any]) -> bool:
        return _fits_with_marker(candidate, True, marker_key)

    while not _fits(working):
        progressed = False
        for step in steps:
            stepped = step(dict(working), _fits)
            if stepped != working:
                working = stepped
                shed = True
                progressed = True
                break
        if not progressed:
            break
    if shed:
        working[marker_key] = True
    return working


def _fits_with_marker(working: Mapping[str, Any], shed: bool, marker_key: str) -> bool:
    """Return whether the working dictionary fits, counting the marker."""
    if shed:
        working = {**working, marker_key: True}
    return measure_bytes(working) <= ATTRIBUTE_BUDGET_BYTES
