"""Pure value coercion for Firewalla payloads.

Firewalla payloads are loosely typed. The same logical field arrives as an
``int``, a ``float``, or a string depending on the endpoint and the box's
firmware version: rule hit counts come back as either ``54`` or ``"54"``, byte
totals as JSON numbers, an event ``ts`` as a fractional ``1791035437.587``, and
a VLAN id as ``"20"``.

Seven near-identical integer coercers had accumulated across the client, the
integration manager, the services module, and the network utilities, and they
disagreed on three inputs: whether ``True`` is ``1`` or absent, whether a
``float`` is accepted, and whether surrounding whitespace is stripped. Those
disagreements were invisible at the call site -- ``self._optional_int(...)`` and
``_normalized_int(...)`` look like the same operation and were not.

There are two policies here, chosen deliberately rather than by averaging:

- :func:`normalized_int` for counts, byte totals, and timestamps.
- :func:`normalized_number` for measurements that are genuinely fractional,
  such as event state values.

Both reject ``bool``. Python makes ``True`` an ``int``, so a payload sending
``true`` where a count belongs would otherwise be read as ``1`` -- a wrong
number rather than a missing one, which is the worse failure for a measurement
because nothing downstream can tell it apart from real data.

Both accept ``float`` and truncate it for :func:`normalized_int`. These payloads
carry epoch timestamps as fractional seconds, so rejecting floats would silently
drop real values.

Both strip strings before conversion, so ``" 443"`` and ``"443"`` read the same.

A value that cannot be converted is not an error. These are optional protocol
fields, and ``None`` is how the rest of the integration represents absent data;
raising would turn a cosmetic payload change into an unavailable entity.
"""

from __future__ import annotations

from datetime import UTC, datetime
from math import isfinite
from typing import Final

# Threshold above which an epoch value is treated as milliseconds rather than
# seconds (~year 33,658 in seconds, ~2001-09-09 in milliseconds).
_EPOCH_MILLISECONDS_THRESHOLD: Final = 1_000_000_000_000.0

# Representations of a boolean the box actually puts on the wire. Measured
# across 259 rules and the network and host inventories.
_BOOL_TRUE_STRINGS: Final = frozenset({"1", "true", "yes"})
_BOOL_FALSE_STRINGS: Final = frozenset({"0", "false", "no"})


def normalized_int(value: object) -> int | None:
    """Return an integer when one can be honestly derived.

    Accepts an ``int``, a ``float`` (truncated), or a numeric string. Rejects
    ``bool`` so a payload's ``true`` is absent rather than ``1``.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if isfinite(value) else None
    if isinstance(value, str):
        stripped_value = value.strip()
        if not stripped_value:
            return None
        try:
            return int(stripped_value)
        except ValueError:
            return None
    return None


def normalized_number(value: object) -> int | float | None:
    """Return an ``int`` or ``float`` when one can be honestly derived.

    An integral value stays an ``int`` and a fractional one stays a ``float``,
    so callers can tell a count from a measurement. Rejects ``bool`` for the
    same reason as :func:`normalized_int`.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        stripped_value = value.strip()
        if not stripped_value:
            return None
        try:
            return int(stripped_value)
        except ValueError:
            try:
                return float(stripped_value)
            except ValueError:
                return None
    return None


def normalized_float(value: object) -> float | None:
    """Return a float when one can be honestly derived.

    Every accepted numeric input becomes a ``float``, including an ``int``, so
    the return type is uniform for callers doing fractional arithmetic.
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        stripped_value = value.strip()
        if not stripped_value:
            return None
        try:
            return float(stripped_value)
        except ValueError:
            return None
    return None


def normalized_packet_loss_percent(value: object) -> float | None:
    """Return a packet-loss percentage, treating the box's negative sentinel as absent.

    Firewalla reports ``-1`` (and ``-0.01`` as a rate) for "not measured", so a
    live box published ``packet_loss_percent: -1.0``. A negative loss is
    impossible, and a reader takes the number at face value -- which is how a
    measurement that was never taken becomes a reported one. Absent is ``None``,
    the same representation every other unmeasured value here uses.
    """
    percentage = normalized_float(value)
    if percentage is None or percentage < 0:
        return None
    return percentage


def iso_instant(value: object) -> str | None:
    """Return the ISO 8601 form of one instant, in UTC.

    Every instant this integration publishes appears **twice**: an ISO form to
    read and an epoch form to do arithmetic with. This is the single conversion,
    so the format cannot drift between call sites -- which is how the same
    operation came to be written two different ways across 14 places, leaving one
    published field as a raw float while the field beside it was a date.

    Accepts epoch seconds (``int``/``float``), an existing ISO string, or a
    ``datetime``, and is idempotent: feeding an ISO value back returns the same
    instant in the same shape. A naive ``datetime`` or an offset-less string is
    read as UTC, because every instant here is UTC-based -- the alternative,
    letting ``timestamp()`` assume local time, would make the same value mean
    different things on different machines.
    """
    if isinstance(value, datetime):
        moment = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        return moment.isoformat()

    if isinstance(value, str):
        parsed = _parse_instant(value)
        if parsed is not None:
            return parsed.isoformat()
        # Not a date. It may still be an epoch in string form -- the box sends
        # numbers as strings on several endpoints -- so fall through to the numeric
        # path rather than reporting a present instant as absent.

    seconds = _finite_seconds(value)
    if seconds is None:
        return None
    return datetime.fromtimestamp(seconds, UTC).isoformat()


def epoch_instant(value: object) -> float | None:
    """Return one instant as epoch seconds, from an ISO string or epoch seconds.

    The inverse of :func:`iso_instant`, and idempotent for the same reason: a
    caller may hold either form and should not have to know which.
    """
    if isinstance(value, str):
        parsed = _parse_instant(value)
        if parsed is not None:
            return parsed.timestamp()
        # Same fall-through as `iso_instant`: a numeric string is a valid epoch.

    if isinstance(value, datetime):
        moment = value if value.tzinfo is not None else value.replace(tzinfo=UTC)
        return moment.timestamp()

    return _finite_seconds(value)


def _finite_seconds(value: object) -> float | None:
    """Return finite epoch seconds, treating a non-finite number as absent.

    ``normalized_float`` accepts ``nan`` and ``inf`` because it only checks the
    type, and both are floats. They are not instants: ``fromtimestamp`` raises on
    either, so a payload sending one would crash an entity update rather than
    report a missing value. Rejected here, once, for both conversions.
    """
    seconds = normalized_float(value)
    if seconds is None or not isfinite(seconds):
        return None
    return seconds


def normalized_epoch_seconds(value: object) -> float | None:
    """Return finite positive epoch seconds, scaling millisecond timestamps.

    Accepts ``int``, ``float``, or numeric strings; rejects ``bool``,
    non-finite floats, and non-positive sentinel values (``<= 0``). Values
    above ``1e12`` are divided by ``1000`` to convert milliseconds to seconds.
    """
    seconds = _finite_seconds(value)
    if seconds is None or seconds <= 0:
        return None
    if seconds > _EPOCH_MILLISECONDS_THRESHOLD:
        seconds /= 1000.0
    return seconds


def normalized_integral_int(value: object) -> int | None:
    """Return an integer only when no fractional part would be truncated.

    Counts, ports and VLAN ids must be integral: a fractional float the
    truncating coercer would silently floor is absent instead of wrong.
    Accepts ints, integral floats (``3.0``) and integral numeric strings;
    rejects ``bool``, non-finite floats and non-integral floats (``2.5``).
    """
    if isinstance(value, bool):
        return None
    if isinstance(value, float):
        if not isfinite(value) or not value.is_integer():
            return None
        return int(value)
    return normalized_int(value)


def _parse_instant(value: str) -> datetime | None:
    """Return an aware UTC datetime for one ISO 8601 string, or ``None``.

    Uses the stdlib rather than Home Assistant's parser because this module is
    pure, which is what lets the entity and service layers share it.
    """
    stripped_value = value.strip()
    if not stripped_value:
        return None
    try:
        parsed = datetime.fromisoformat(stripped_value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=UTC)


def normalized_string(value: object) -> str | None:
    """Return a non-empty stripped string when one is present.

    Four identical copies of this existed across the integration manager, the
    services module, and the network utilities under three different names.
    """
    if not isinstance(value, str):
        return None
    stripped_value = value.strip()
    return stripped_value or None


def normalized_bool(value: object) -> bool | None:
    """Return a boolean when one can be honestly derived.

    The box encodes a boolean four different ways, all observed live:

    - a real JSON ``bool``
    - an integer ``0`` / ``1``
    - a string ``"1"`` / ``"0"`` (``autoDeleteWhenExpires``)
    - a string ``"true"`` / ``"false"``

    so all four are accepted. Six separate helpers previously handled this, and
    they split into two camps that each read only one of those encodings: three
    accepted integers and no strings, three accepted ``"true"`` / ``"false"``
    and no integers. A field was therefore readable by whichever camp happened
    to be wired to it, not by what the box sent.

    **An empty string is not a representation of a boolean** and returns
    ``None``. It is an opaque marker whose meaning is per-field: on ``useBf`` it
    marks a DNS-only rule where the flag is *set*, so reading it as ``False``
    would invert the flag on rule creation. A caller that needs to know whether
    a field was present should test for the empty string itself.

    A value that is not one of the four encodings returns ``None`` rather than
    raising, matching how the rest of the integration represents absent data.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().casefold()
        if lowered in _BOOL_TRUE_STRINGS:
            return True
        if lowered in _BOOL_FALSE_STRINGS:
            return False
    return None
