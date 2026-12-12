# SPDX-FileCopyrightText: 2026 ha-timelimit contributors
# SPDX-License-Identifier: GPL-3.0-only
"""TimeLimit für Home Assistant."""

from __future__ import annotations

from homeassistant.const import CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import TimeLimitApi
from .const import CONF_DEVICE_ID, CONF_TOKEN, DOMAIN, PLATFORMS
from .coordinator import TimeLimitConfigEntry, TimeLimitCoordinator
from .services import async_setup_services

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Aktionen registrieren."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: TimeLimitConfigEntry) -> bool:
    """Eine TimeLimit-Familie einrichten."""
    api = TimeLimitApi(
        async_get_clientsession(hass, verify_ssl=entry.data[CONF_VERIFY_SSL]),
        entry.data[CONF_URL],
        entry.data[CONF_TOKEN],
        entry.data[CONF_DEVICE_ID],
    )
    coordinator = TimeLimitCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: TimeLimitConfigEntry) -> bool:
    """Eintrag entladen."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
