# SPDX-FileCopyrightText: 2026 ha-timelimit contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Schalter."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import TimeLimitConfigEntry
from .entity import TimeLimitCategoryEntity, async_add_dynamic

PARALLEL_UPDATES = 1

BLOCKED_SWITCH = SwitchEntityDescription(key="blocked", translation_key="blocked")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TimeLimitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Schalter anlegen, sofern ein Elternteil hinterlegt ist."""
    if not entry.runtime_data.can_write:
        return
    async_add_dynamic(
        entry,
        async_add_entities,
        lambda key: [],
        lambda key: [BlockedSwitch(entry.runtime_data, BLOCKED_SWITCH, key)],
    )


class BlockedSwitch(TimeLimitCategoryEntity, SwitchEntity):
    """Sperrt eine Kategorie, bis der Schalter wieder ausgeschaltet wird."""

    @property
    def is_on(self) -> bool:
        """Zustand."""
        return self.category.blocked

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Sperren."""
        await self.coordinator.async_set_blocked(self.item_id, True)
        await self.coordinator.async_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Entsperren."""
        await self.coordinator.async_set_blocked(self.item_id, False)
        await self.coordinator.async_refresh()
