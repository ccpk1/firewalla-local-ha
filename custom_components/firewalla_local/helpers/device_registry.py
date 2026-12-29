"""Device-registry helpers that work across supported Home Assistant versions."""

from __future__ import annotations

import inspect
from typing import Any, Final

from homeassistant.helpers import device_registry as dr

_MISSING: Final = object()

# Core 2026.8 replaced `via_device` — a device identifier tuple — with
# `via_device_id`, and deprecates the old name until 2027.8. The parameter name
# and the value it expects differ, so the running Core decides both.
_VIA_DEVICE_TAKES_ID: Final = (
    "via_device_id"
    in inspect.signature(dr.DeviceRegistry.async_get_or_create).parameters
)


def via_device_kwargs(device_id: str, identifier: tuple[str, str]) -> dict[str, Any]:
    """Return the keyword that links a child device to its parent.

    ``device_id`` is the parent's registry id and ``identifier`` its
    ``(domain, value)`` pair; callers pass both because only one is used.
    """
    if _VIA_DEVICE_TAKES_ID:
        return {"via_device_id": device_id}
    return {"via_device": identifier}


def async_get_entry_device(
    registry: dr.DeviceRegistry,
    identifier: tuple[str, str],
    config_entry_id: str,
) -> dr.DeviceEntry | None:
    """Return the device with ``identifier`` that belongs to one config entry.

    Core 2026.8 added :meth:`async_get_device_by_identifier` and deprecated the
    unfiltered :meth:`async_get_device` that older Core requires, so neither name
    covers the supported range. Feature detection picks whichever is there.
    """
    found: dr.DeviceEntry | None
    if hasattr(registry, "async_get_device_by_identifier"):
        found = registry.async_get_device_by_identifier(identifier, config_entry_id)
        return found
    found = registry.async_get_device(identifiers={identifier})
    if found is not None and device_belongs_to_entry(found, config_entry_id):
        return found
    return None


def async_get_entry_device_by_connection(
    registry: dr.DeviceRegistry,
    connection: tuple[str, str],
    config_entry_id: str,
) -> dr.DeviceEntry | None:
    """Return the device with ``connection`` that belongs to one config entry.

    Core 2026.8 added :meth:`async_get_device_by_connection` and deprecated the
    unfiltered :meth:`async_get_device` that older Core requires. Feature
    detection picks whichever is there.
    """
    found: dr.DeviceEntry | None
    if hasattr(registry, "async_get_device_by_connection"):
        found = registry.async_get_device_by_connection(connection, config_entry_id)
        return found
    found = registry.async_get_device(connections={connection})
    if found is not None and device_belongs_to_entry(found, config_entry_id):
        return found
    return None


def find_other_device_with_connection(
    registry: dr.DeviceRegistry,
    connection: tuple[str, str],
    device_id: str,
    config_entry_id: str | None = None,
) -> dr.DeviceEntry | None:
    """Return another device that already claims ``connection``, if any.

    On the single-entry device model (Core 2026.10+) when ``config_entry_id``
    is provided, only devices owned by that config entry can collide, so
    devices from other entries are ignored. On the multi-entry model (or when
    ``config_entry_id`` is omitted), Core 2026.8+ checks all entries via
    :meth:`async_get_devices` and older Core falls back to
    :meth:`async_get_device`.
    """
    existing: dr.DeviceEntry | None
    if config_entry_id is not None and hasattr(dr.DeviceEntry, "config_entry_id"):
        if hasattr(registry, "async_get_device_by_connection"):
            existing = registry.async_get_device_by_connection(
                connection, config_entry_id
            )
            if existing is not None and existing.id != device_id:
                return existing
            return None
        if hasattr(registry, "async_get_devices"):
            for candidate in registry.async_get_devices(
                connections={connection}, config_entry_id=config_entry_id
            ):
                if candidate.id != device_id and device_belongs_to_entry(
                    candidate, config_entry_id
                ):
                    existing = candidate
                    return existing
            return None
        existing = registry.async_get_device(connections={connection})
        if (
            existing is not None
            and existing.id != device_id
            and device_belongs_to_entry(existing, config_entry_id)
        ):
            return existing
        return None

    if hasattr(registry, "async_get_devices"):
        for candidate in registry.async_get_devices(connections={connection}):
            if candidate.id != device_id:
                existing = candidate
                return existing
        return None
    existing = registry.async_get_device(connections={connection})
    if existing is not None and existing.id != device_id:
        return existing
    return None


def device_belongs_to_entry(device: object, entry_id: str) -> bool:
    """Return whether ``device`` belongs to ``entry_id``.

    Core 2026.10 moved devices to a single ``config_entry_id`` and deprecated
    ``DeviceEntry.config_entries``. Feature detection keeps both models working.
    """
    config_entry_id = getattr(device, "config_entry_id", _MISSING)
    if config_entry_id is not _MISSING:
        return bool(config_entry_id == entry_id)
    config_entries = getattr(device, "config_entries", ())
    return entry_id in config_entries


def async_remove_entry_device(
    registry: dr.DeviceRegistry,
    device_id: str,
    config_entry_id: str,
) -> None:
    """Remove ``config_entry_id`` from ``device_id`` across HA device models.

    Core 2026.10 moved devices to a single config entry and deprecated
    ``remove_config_entry_id`` in favor of :meth:`async_remove_device`. Older
    multi-entry Core requires ``remove_config_entry_id`` so shared devices are
    only unlinked rather than deleted for other integrations.
    """
    if hasattr(dr.DeviceEntry, "config_entry_id"):
        registry.async_remove_device(device_id)
        return
    registry.async_update_device(
        device_id,
        remove_config_entry_id=config_entry_id,
    )
