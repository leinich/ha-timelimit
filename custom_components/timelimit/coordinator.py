# SPDX-FileCopyrightText: 2026 ha-timelimit contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Regelmäßiger Abruf und Eltern-Aktionen."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import (
    TimeLimitActionRejected,
    TimeLimitApi,
    TimeLimitAuthError,
    TimeLimitError,
)
from .const import (
    CONF_PARENT_HASH,
    CONF_PARENT_ID,
    CONF_PARENT_SALT,
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    LOGGER,
    MANUFACTURER,
    MODEL_CATEGORY,
    MODEL_CHILD,
)
from .models import FamilyData, build_family, epoch_day

type TimeLimitConfigEntry = ConfigEntry[TimeLimitCoordinator]


class TimeLimitCoordinator(DataUpdateCoordinator[FamilyData]):
    """Hält den Stand einer Familie aktuell."""

    config_entry: TimeLimitConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: TimeLimitConfigEntry, api: TimeLimitApi
    ) -> None:
        """Koordinator anlegen."""
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(
                seconds=entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            ),
        )
        self.api = api

    @property
    def can_write(self) -> bool:
        """Ob ein Elternteil für Aktionen hinterlegt ist."""
        return CONF_PARENT_HASH in self.config_entry.data

    def device_key(self, item_id: str) -> tuple[str, str]:
        """Geräte-Kennung für ein Kind oder eine Kategorie."""
        return (DOMAIN, f"{self.config_entry.entry_id}_{item_id}")

    async def _async_update_data(self) -> FamilyData:
        try:
            status = await self.api.async_get_status()
        except TimeLimitAuthError as err:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN, translation_key="token_invalid"
            ) from err
        except TimeLimitError as err:
            raise UpdateFailed(str(err)) from err

        names = {user["timeZone"] for user in status.get("users", {}).get("data", [])}
        fallback = dt_util.get_default_time_zone()
        timezones = {
            name: await dt_util.async_get_time_zone(name) or fallback for name in names
        }
        data = build_family(status, dt_util.utcnow(), timezones)

        if self.can_write and not self._is_parent_valid(data):
            # Passwort geändert oder Elternteil gelöscht: Lesen geht weiter.
            self.config_entry.async_start_reauth(self.hass)

        self._update_devices(data)
        return data

    def _is_parent_valid(self, data: FamilyData) -> bool:
        parent = data.parents.get(self.config_entry.data[CONF_PARENT_ID])
        return (
            parent is not None
            and parent.second_salt == self.config_entry.data[CONF_PARENT_SALT]
        )

    @callback
    def _update_devices(self, data: FamilyData) -> None:
        """Geräte für Kinder und Kategorien anlegen, umbenennen und entfernen."""
        registry = dr.async_get(self.hass)
        entry_id = self.config_entry.entry_id
        current: set[tuple[str, str]] = set()
        for child in data.children.values():
            child_key = self.device_key(child.id)
            current.add(child_key)
            child_device = registry.async_get_or_create(
                config_entry_id=entry_id,
                identifiers={child_key},
                name=child.name,
                manufacturer=MANUFACTURER,
                model=MODEL_CHILD,
            )
            for category in child.categories.values():
                key = self.device_key(category.id)
                current.add(key)
                registry.async_get_or_create(
                    config_entry_id=entry_id,
                    identifiers={key},
                    name=f"{child.name} {category.title}",
                    manufacturer=MANUFACTURER,
                    model=MODEL_CATEGORY,
                    via_device_id=child_device.id,
                )
        for device in dr.async_entries_for_config_entry(registry, entry_id):
            if not device.identifiers & current:
                registry.async_remove_device(device.id)

    async def async_send_action(self, action: dict[str, Any]) -> None:
        """Eltern-Aktion senden. Danach async_refresh aufrufen."""
        if not self.can_write:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="read_only"
            )
        if not self._is_parent_valid(self.data):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="parent_invalid"
            )
        entry = self.config_entry.data
        try:
            await self.api.async_parent_action(
                entry[CONF_PARENT_ID], entry[CONF_PARENT_HASH], action
            )
        except TimeLimitActionRejected as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="action_rejected"
            ) from err
        except TimeLimitError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="connection_failed",
                translation_placeholders={"error": str(err)},
            ) from err

    async def async_grant_extra_time(
        self, category_id: str, milliseconds: int, only_today: bool = True
    ) -> None:
        """Extrazeit zur vorhandenen addieren."""
        await self.async_send_action(
            {
                "type": "INCREMENT_CATEGORY_EXTRATIME",
                "categoryId": category_id,
                "addedExtraTime": milliseconds,
                "day": self._today(category_id) if only_today else -1,
            }
        )

    async def async_set_extra_time(
        self, category_id: str, milliseconds: int, only_today: bool = True
    ) -> None:
        """Extrazeit auf einen festen Wert setzen."""
        await self.async_send_action(
            {
                "type": "SET_CATEGORY_EXTRA_TIME",
                "categoryId": category_id,
                "newExtraTime": milliseconds,
                "day": self._today(category_id) if only_today else -1,
            }
        )

    async def async_set_blocked(
        self, category_id: str, blocked: bool, until: int | None = None
    ) -> None:
        """Kategorie vorübergehend sperren oder entsperren."""
        action: dict[str, Any] = {
            "type": "UPDATE_CATEGORY_TEMPORARILY_BLOCKED",
            "categoryId": category_id,
            "blocked": blocked,
        }
        if until is not None:
            action["endTime"] = until
        await self.async_send_action(action)

    async def async_disable_limits(self, item_id: str, until: int) -> None:
        """Zeitlimits einer Kategorie oder eines Kindes aussetzen (0 = beenden)."""
        if item_id in self.data.children:
            action = {
                "type": "SET_USER_DISABLE_LIMITS_UNTIL",
                "childId": item_id,
                "time": until,
            }
        else:
            action = {
                "type": "UPDATE_CATEGORY_DISABLE_LIMITS",
                "categoryId": item_id,
                "endTime": until,
            }
        await self.async_send_action(action)

    def _today(self, category_id: str) -> int:
        child = self.data.children[self.data.categories[category_id].child_id]
        return epoch_day(dt_util.utcnow(), child.timezone)
