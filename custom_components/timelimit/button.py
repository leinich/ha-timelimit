# SPDX-FileCopyrightText: 2026 ha-timelimit contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Taster für die Schnellfreigabe."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import CONF_QUICK_MINUTES, DEFAULT_QUICK_MINUTES
from .coordinator import TimeLimitConfigEntry, TimeLimitCoordinator
from .entity import TimeLimitCategoryEntity, async_add_dynamic

PARALLEL_UPDATES = 1

GRANT_BUTTON = ButtonEntityDescription(key="quick_grant", translation_key="quick_grant")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TimeLimitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Taster anlegen, sofern ein Elternteil hinterlegt ist."""
    if not entry.runtime_data.can_write:
        return
    async_add_dynamic(
        entry,
        async_add_entities,
        lambda key: [],
        lambda key: [QuickGrantButton(entry.runtime_data, key)],
    )


class QuickGrantButton(TimeLimitCategoryEntity, ButtonEntity):
    """Gibt für heute Extrazeit frei (Minuten in den Optionen)."""

    def __init__(self, coordinator: TimeLimitCoordinator, item_id: str) -> None:
        """Taster anlegen."""
        super().__init__(coordinator, GRANT_BUTTON, item_id)
        self._minutes = int(
            coordinator.config_entry.options.get(
                CONF_QUICK_MINUTES, DEFAULT_QUICK_MINUTES
            )
        )
        self._attr_translation_placeholders = {"minutes": str(self._minutes)}

    async def async_press(self) -> None:
        """Extrazeit freigeben."""
        await self.coordinator.async_grant_extra_time(
            self.item_id, self._minutes * 60000
        )
        await self.coordinator.async_refresh()
