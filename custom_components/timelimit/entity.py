# SPDX-FileCopyrightText: 2026 ha-timelimit contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Gemeinsame Basis der Entitäten."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity, EntityDescription
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import TimeLimitConfigEntry, TimeLimitCoordinator
from .models import Category, Child


class TimeLimitEntity(CoordinatorEntity[TimeLimitCoordinator]):
    """Entität eines Kindes oder einer Kategorie."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: TimeLimitCoordinator,
        description: EntityDescription,
        item_id: str,
    ) -> None:
        """Entität anlegen."""
        super().__init__(coordinator)
        self.entity_description = description
        self.item_id = item_id
        self._attr_unique_id = (
            f"{coordinator.config_entry.entry_id}_{item_id}_{description.key}"
        )
        # Name und Modell pflegt der Koordinator.
        self._attr_device_info = DeviceInfo(
            identifiers={coordinator.device_key(item_id)}
        )

    @property
    def available(self) -> bool:
        """Verfügbar, solange Server und Kind bzw. Kategorie vorhanden sind."""
        data = self.coordinator.data
        return super().available and (
            self.item_id in data.children or self.item_id in data.categories
        )


class TimeLimitChildEntity(TimeLimitEntity):
    """Entität eines Kindes."""

    @property
    def child(self) -> Child:
        """Aktueller Stand."""
        return self.coordinator.data.children[self.item_id]


class TimeLimitCategoryEntity(TimeLimitEntity):
    """Entität einer Kategorie."""

    @property
    def category(self) -> Category:
        """Aktueller Stand."""
        return self.coordinator.data.categories[self.item_id]


@callback
def async_add_dynamic(
    entry: TimeLimitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    child_entities: Callable[[str], Iterable[Entity]],
    category_entities: Callable[[str], Iterable[Entity]],
) -> None:
    """Entitäten anlegen, auch für später hinzugefügte Kinder und Kategorien."""
    coordinator = entry.runtime_data
    known: set[str] = set()

    @callback
    def _add_new() -> None:
        children = set(coordinator.data.children)
        categories = set(coordinator.data.categories)
        new = [
            *(e for key in children - known for e in child_entities(key)),
            *(e for key in categories - known for e in category_entities(key)),
        ]
        known.clear()
        known.update(children, categories)
        if new:
            async_add_entities(new)

    _add_new()
    entry.async_on_unload(coordinator.async_add_listener(_add_new))
