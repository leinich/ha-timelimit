# SPDX-FileCopyrightText: 2026 ha-timelimit contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Binärsensoren."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import TimeLimitConfigEntry
from .entity import TimeLimitCategoryEntity, async_add_dynamic
from .models import USABLE

PARALLEL_UPDATES = 0

USABLE_SENSOR = BinarySensorEntityDescription(key="usable", translation_key="usable")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TimeLimitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Binärsensoren anlegen."""
    async_add_dynamic(
        entry,
        async_add_entities,
        lambda key: [],
        lambda key: [UsableSensor(entry.runtime_data, USABLE_SENSOR, key)],
    )


class UsableSensor(TimeLimitCategoryEntity, BinarySensorEntity):
    """An, solange die Kategorie gerade genutzt werden darf."""

    @property
    def is_on(self) -> bool:
        """Zustand."""
        return self.category.status in USABLE
