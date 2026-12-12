# SPDX-FileCopyrightText: 2026 ha-timelimit contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Aktionen für Skripte und Automationen."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import timedelta

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_DEVICE_ID
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import TimeLimitCoordinator

ATTR_DURATION = "duration"
ATTR_ONLY_TODAY = "only_today"

ZERO = timedelta()
ONE_SECOND = timedelta(seconds=1)
ONE_DAY = timedelta(days=1)
ONE_MONTH = timedelta(days=30)

DEVICES = {vol.Required(ATTR_DEVICE_ID): vol.All(cv.ensure_list, [cv.string])}


def _duration(minimum: timedelta, maximum: timedelta) -> vol.All:
    return vol.All(cv.time_period, vol.Range(min=minimum, max=maximum))


GRANT_SCHEMA = vol.Schema(
    {
        **DEVICES,
        vol.Required(ATTR_DURATION): _duration(ONE_SECOND, ONE_DAY),
        vol.Optional(ATTR_ONLY_TODAY, default=True): cv.boolean,
    }
)
SET_SCHEMA = vol.Schema(
    {
        **DEVICES,
        vol.Required(ATTR_DURATION): _duration(ZERO, ONE_DAY),
        vol.Optional(ATTR_ONLY_TODAY, default=True): cv.boolean,
    }
)
BLOCK_SCHEMA = vol.Schema(
    {**DEVICES, vol.Optional(ATTR_DURATION): _duration(ONE_SECOND, ONE_MONTH)}
)
UNBLOCK_SCHEMA = vol.Schema(DEVICES)
DISABLE_LIMITS_SCHEMA = vol.Schema(
    {**DEVICES, vol.Required(ATTR_DURATION): _duration(ZERO, ONE_MONTH)}
)


def _milliseconds(duration: timedelta) -> int:
    return int(duration.total_seconds() * 1000)


def _until(duration: timedelta) -> int:
    return int((dt_util.utcnow() + duration).timestamp() * 1000)


@callback
def _resolve(
    call: ServiceCall, allow_child: bool
) -> list[tuple[TimeLimitCoordinator, str]]:
    """Ausgewählte Geräte in Kategorien (oder Kinder) auflösen."""
    registry = dr.async_get(call.hass)
    coordinators: list[TimeLimitCoordinator] = [
        entry.runtime_data
        for entry in call.hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
    ]
    targets: list[tuple[TimeLimitCoordinator, str]] = []
    for device_id in dict.fromkeys(call.data[ATTR_DEVICE_ID]):
        device = registry.async_get(device_id)
        identifiers = device.identifiers if device else set()
        match = next(
            (
                (coordinator, key)
                for coordinator in coordinators
                for key in (
                    *coordinator.data.categories,
                    *(coordinator.data.children if allow_child else ()),
                )
                if coordinator.device_key(key) in identifiers
            ),
            None,
        )
        if match is None:
            name = (device.name_by_user or device.name) if device else None
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_target" if allow_child else "unknown_category",
                translation_placeholders={"device": name or device_id},
            )
        targets.append(match)
    return targets


async def _run(
    call: ServiceCall,
    action: Callable[[TimeLimitCoordinator, str], Awaitable[None]],
    allow_child: bool = False,
) -> None:
    targets = _resolve(call, allow_child)
    try:
        for coordinator, item_id in targets:
            await action(coordinator, item_id)
    finally:
        # Auch nach einem Fehler: frühere Ziele können schon geändert sein.
        for coordinator in {id(target[0]): target[0] for target in targets}.values():
            await coordinator.async_refresh()


async def _grant_extra_time(call: ServiceCall) -> None:
    duration = _milliseconds(call.data[ATTR_DURATION])
    only_today = call.data[ATTR_ONLY_TODAY]
    await _run(
        call, lambda c, item: c.async_grant_extra_time(item, duration, only_today)
    )


async def _set_extra_time(call: ServiceCall) -> None:
    duration = _milliseconds(call.data[ATTR_DURATION])
    only_today = call.data[ATTR_ONLY_TODAY]
    await _run(call, lambda c, item: c.async_set_extra_time(item, duration, only_today))


async def _block(call: ServiceCall) -> None:
    duration = call.data.get(ATTR_DURATION)
    until = _until(duration) if duration else None
    await _run(call, lambda c, item: c.async_set_blocked(item, True, until))


async def _unblock(call: ServiceCall) -> None:
    await _run(call, lambda c, item: c.async_set_blocked(item, False))


async def _disable_limits(call: ServiceCall) -> None:
    duration = call.data[ATTR_DURATION]
    until = _until(duration) if duration else 0
    await _run(
        call, lambda c, item: c.async_disable_limits(item, until), allow_child=True
    )


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Aktionen registrieren."""
    for name, handler, schema in (
        ("grant_extra_time", _grant_extra_time, GRANT_SCHEMA),
        ("set_extra_time", _set_extra_time, SET_SCHEMA),
        ("block_category", _block, BLOCK_SCHEMA),
        ("unblock_category", _unblock, UNBLOCK_SCHEMA),
        ("disable_limits", _disable_limits, DISABLE_LIMITS_SCHEMA),
    ):
        hass.services.async_register(DOMAIN, name, handler, schema)
