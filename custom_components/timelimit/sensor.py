# SPDX-FileCopyrightText: 2026 ha-timelimit contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Sensoren."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import TimeLimitConfigEntry
from .entity import TimeLimitCategoryEntity, TimeLimitChildEntity, async_add_dynamic
from .models import STATUSES, Category, Child, day_to_date

PARALLEL_UPDATES = 0

type Value = float | str | datetime | None


def _minutes(milliseconds: int | None) -> float | None:
    return None if milliseconds is None else round(milliseconds / 60000, 1)


def _timestamp(milliseconds: int) -> datetime | None:
    return dt_util.utc_from_timestamp(milliseconds / 1000) if milliseconds else None


@dataclass(frozen=True, kw_only=True)
class ChildSensorDescription(SensorEntityDescription):
    """Sensor eines Kindes."""

    value: Callable[[Child], Value]


@dataclass(frozen=True, kw_only=True)
class CategorySensorDescription(SensorEntityDescription):
    """Sensor einer Kategorie."""

    value: Callable[[Category], Value]


USED: dict[str, Any] = {
    "device_class": SensorDeviceClass.DURATION,
    "native_unit_of_measurement": UnitOfTime.MINUTES,
    "state_class": SensorStateClass.TOTAL_INCREASING,
    "suggested_display_precision": 0,
}
DURATION: dict[str, Any] = {**USED, "state_class": SensorStateClass.MEASUREMENT}

CHILD_SENSORS = (
    ChildSensorDescription(
        key="used_today",
        translation_key="used_today",
        value=lambda child: _minutes(child.used_today),
        **USED,
    ),
    ChildSensorDescription(
        key="used_week",
        translation_key="used_week",
        value=lambda child: _minutes(child.used_week),
        **USED,
    ),
    ChildSensorDescription(
        key="limits_disabled_until",
        translation_key="limits_disabled_until",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda child: _timestamp(child.limits_disabled_until),
    ),
)

CATEGORY_SENSORS = (
    CategorySensorDescription(
        key="used_today",
        translation_key="used_today",
        value=lambda category: _minutes(category.used_today),
        **USED,
    ),
    CategorySensorDescription(
        key="used_week",
        translation_key="used_week",
        value=lambda category: _minutes(category.used_week),
        **USED,
    ),
    CategorySensorDescription(
        key="remaining",
        translation_key="remaining",
        value=lambda category: _minutes(category.remaining),
        **DURATION,
    ),
    CategorySensorDescription(
        key="extra_time",
        translation_key="extra_time",
        value=lambda category: _minutes(category.extra_time),
        **DURATION,
    ),
    CategorySensorDescription(
        key="daily_limit",
        translation_key="daily_limit",
        value=lambda category: _minutes(category.daily_limit),
        **DURATION,
    ),
    CategorySensorDescription(
        key="status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        options=STATUSES,
        value=lambda category: category.status,
    ),
    CategorySensorDescription(
        key="limits_disabled_until",
        translation_key="limits_disabled_until",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda category: _timestamp(category.limits_disabled_until),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TimeLimitConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Sensoren anlegen."""
    coordinator = entry.runtime_data
    async_add_dynamic(
        entry,
        async_add_entities,
        lambda key: [
            ChildSensor(coordinator, description, key) for description in CHILD_SENSORS
        ],
        lambda key: [
            CategorySensor(coordinator, description, key)
            for description in CATEGORY_SENSORS
        ],
    )


class ChildSensor(TimeLimitChildEntity, SensorEntity):
    """Sensor eines Kindes."""

    entity_description: ChildSensorDescription

    @property
    def native_value(self) -> Value:
        """Wert."""
        return self.entity_description.value(self.child)


class CategorySensor(TimeLimitCategoryEntity, SensorEntity):
    """Sensor einer Kategorie."""

    entity_description: CategorySensorDescription
    _unrecorded_attributes = frozenset({"last_days"})

    @property
    def native_value(self) -> Value:
        """Wert."""
        return self.entity_description.value(self.category)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Zusatzinformationen, u. a. Verlauf von vor der Einrichtung."""
        key = self.entity_description.key
        if key == "used_today":
            today = self.coordinator.data.children[self.category.child_id].today
            return {
                "last_days": {
                    day_to_date(day).isoformat(): _minutes(
                        self.category.used_by_day.get(day, 0)
                    )
                    for day in range(today - 6, today + 1)
                }
            }
        if key == "status":
            return {
                "has_rules": self.category.has_rules,
                "blocked_until": _timestamp(self.category.blocked_until),
            }
        return None
