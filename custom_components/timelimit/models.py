# SPDX-FileCopyrightText: 2026 ha-timelimit contributors
# SPDX-FileCopyrightText: 2019 - 2026 Jonas Lochmann (TimeLimit für Android, Vorlage der Berechnung)
# SPDX-License-Identifier: GPL-3.0-only
"""Aufbereitung der Serverdaten.

Die Berechnung von Restzeit und Status folgt der Android-App
(RemainingTime.kt, RemainingSessionDuration.kt, CategoryItselfHandling.kt).
Alle Zeiten sind Millisekunden.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, tzinfo
from typing import Any

EPOCH_ORDINAL = date(1970, 1, 1).toordinal()
LAST_MINUTE = 24 * 60 - 1

STATUS_AVAILABLE = "available"
STATUS_EXTRA_TIME = "extra_time"
STATUS_LIMITS_DISABLED = "limits_disabled"
STATUS_BLOCKED = "blocked"
STATUS_BLOCKED_TIME = "blocked_time"
STATUS_TIME_OVER = "time_over"
STATUS_SESSION_PAUSE = "session_pause"
STATUSES = [
    STATUS_AVAILABLE,
    STATUS_EXTRA_TIME,
    STATUS_LIMITS_DISABLED,
    STATUS_BLOCKED,
    STATUS_BLOCKED_TIME,
    STATUS_TIME_OVER,
    STATUS_SESSION_PAUSE,
]
USABLE = {STATUS_AVAILABLE, STATUS_EXTRA_TIME, STATUS_LIMITS_DISABLED}


@dataclass
class Category:
    """Eine Kategorie eines Kindes, ausgewertet für einen Zeitpunkt."""

    id: str
    child_id: str
    title: str
    parent_id: str
    used_by_day: dict[int, int] = field(default_factory=dict)
    used_today: int = 0
    used_week: int = 0
    extra_time: int = 0
    remaining: int | None = None
    daily_limit: int | None = None
    status: str = STATUS_AVAILABLE
    blocked: bool = False
    blocked_until: int = 0
    limits_disabled_until: int = 0
    has_rules: bool = False


@dataclass
class Child:
    """Ein Kind mit seinen Kategorien."""

    id: str
    name: str
    timezone: tzinfo
    today: int
    used_today: int = 0
    used_week: int = 0
    limits_disabled_until: int = 0
    categories: dict[str, Category] = field(default_factory=dict)


@dataclass
class Parent:
    """Ein Elternteil."""

    id: str
    name: str
    password_hash: str
    second_salt: str


@dataclass
class FamilyData:
    """Aufbereiteter Stand der Familie."""

    children: dict[str, Child]
    parents: dict[str, Parent]

    @property
    def categories(self) -> dict[str, Category]:
        """Alle Kategorien aller Kinder."""
        return {
            category.id: category
            for child in self.children.values()
            for category in child.categories.values()
        }


def parse_parents(status: dict[str, Any]) -> dict[str, Parent]:
    """Elternteile aus der Serverantwort lesen."""
    return {
        user["id"]: Parent(
            user["id"], user["name"], user["password"], user["secondPasswordSalt"]
        )
        for user in status.get("users", {}).get("data", [])
        if user["type"] == "parent"
    }


def _used_for_rule(
    times: Iterable[dict[str, int]], rule: dict[str, Any], weekday: int, monday: int
) -> int:
    by_day = [0] * 7
    for item in times:
        index = item["day"] - monday
        if not 0 <= index <= 6:
            continue
        if not (rule["perDay"] or rule["dayMask"] & (1 << index)):
            continue
        if rule["start"] <= item["start"] and rule["end"] >= item["end"]:
            by_day[index] = max(by_day[index], item["time"])
    return by_day[weekday] if rule["perDay"] else sum(by_day)


def _remaining_time(
    times: list[dict[str, int]],
    rules: list[dict[str, Any]],
    extra: int,
    weekday: int,
    monday: int,
) -> tuple[int, int] | None:
    """(Restzeit inklusive Extrazeit, reguläre Restzeit) oder None ohne Regel."""
    if not rules:
        return None

    def left(rule: dict[str, Any]) -> int:
        return max(0, rule["maxTime"] - _used_for_rule(times, rule, weekday, monday))

    regular = min(left(rule) for rule in rules)
    capped = [left(rule) for rule in rules if rule["extraTime"]]
    if capped:
        extra = min(extra, min(capped) - regular)
    return regular + extra, regular


def _remaining_session(
    rules: list[dict[str, Any]], sessions: list[dict[str, int]], now_ms: int
) -> int | None:
    result: int | None = None
    for rule in rules:
        if not (rule["session"] > 0 and rule["pause"] > 0):
            continue
        matching = [
            max(0, item["md"] - item["d"])
            for item in sessions
            if item["sm"] >= rule["start"]
            and item["em"] <= rule["end"]
            and item["md"] >= rule["session"]
            and item["spd"] <= rule["pause"]
            and item["l"] + rule["pause"] > now_ms
        ]
        remaining = min(matching, default=rule["session"])
        result = remaining if result is None else min(result, remaining)
    return result


def _in_blocked_minutes(serialized: str, minute_of_week: int) -> bool:
    """Format der Sperrzeiten: Start,Ende,Start,Ende,... (Ende exklusiv)."""
    values = [int(value) for value in serialized.split(",") if value.strip()]
    return any(
        start <= minute_of_week < end
        for start, end in zip(values[::2], values[1::2], strict=False)
    )


def _evaluate(
    base: dict[str, Any],
    rules: list[dict[str, Any]],
    times: list[dict[str, int]],
    sessions: list[dict[str, int]],
    child: Child,
    now: datetime,
) -> Category:
    """Eine Kategorie ohne Berücksichtigung ihrer Oberkategorie auswerten."""
    now_ms = int(now.timestamp() * 1000)
    local = now.astimezone(child.timezone)
    weekday = local.weekday()
    monday = child.today - weekday
    minute = local.hour * 60 + local.minute

    by_day: dict[int, int] = {}
    for item in times:
        by_day[item["day"]] = max(by_day.get(item["day"], 0), item["time"])

    extra = base["extraTime"] if base["extraTimeDay"] in (-1, child.today) else 0
    blocked_until = base["tempBlockTime"]
    blocked = base["tempBlocked"] and (blocked_until == 0 or blocked_until >= now_ms)
    disabled_until = max(base["dlu"], child.limits_disabled_until)
    limits_disabled = now_ms < disabled_until

    rules = [rule for rule in rules if not rule.get("e") or rule["e"] > now_ms]
    today_rules = [rule for rule in rules if rule["dayMask"] & (1 << weekday)]
    active = [rule for rule in today_rules if rule["start"] <= minute <= rule["end"]]
    # "0 Minuten, gilt auch für Extrazeit" behandelt die App wie eine Sperrzeit.
    block_rules = [rule for rule in active if rule["extraTime"] and rule["maxTime"] == 0]
    regular = [rule for rule in active if rule not in block_rules]
    daily = [
        rule["maxTime"]
        for rule in regular
        if rule["perDay"] or rule["dayMask"].bit_count() == 1
    ]

    remaining = None
    regular_left = None
    if not limits_disabled:
        result = _remaining_time(times, regular, extra, weekday, monday)
        if result is not None:
            remaining, regular_left = result
        session = _remaining_session(regular, sessions, now_ms)
    else:
        session = None

    if blocked:
        status = STATUS_BLOCKED
    elif limits_disabled:
        status = STATUS_LIMITS_DISABLED
    elif block_rules or _in_blocked_minutes(
        base["blockedTimes"], weekday * 24 * 60 + minute
    ):
        status = STATUS_BLOCKED_TIME
    elif remaining == 0:
        status = STATUS_TIME_OVER
    elif session == 0:
        status = STATUS_SESSION_PAUSE
    elif remaining is not None and regular_left == 0:
        status = STATUS_EXTRA_TIME
    else:
        status = STATUS_AVAILABLE

    return Category(
        id=base["categoryId"],
        child_id=base["childId"],
        title=base["title"],
        parent_id=base["parentCategoryId"],
        used_by_day=by_day,
        used_today=by_day.get(child.today, 0),
        used_week=sum(v for day, v in by_day.items() if monday <= day <= child.today),
        extra_time=extra,
        remaining=remaining,
        daily_limit=min(daily) if daily else None,
        status=status,
        blocked=blocked,
        blocked_until=blocked_until if blocked else 0,
        limits_disabled_until=base["dlu"] if base["dlu"] > now_ms else 0,
        has_rules=bool(rules),
    )


def _ancestors(
    category: Category, categories: dict[str, Category]
) -> Iterable[Category]:
    seen = {category.id}
    current = categories.get(category.parent_id)
    while current and current.id not in seen:
        seen.add(current.id)
        yield current
        current = categories.get(current.parent_id)


def _child_used(child: Child, day: int) -> int:
    """Gesamtzeit eines Tages, ohne Unterkategorien doppelt zu zählen.

    Die App zählt Ober- und Unterkategorie getrennt und jeweils nur, wenn dort eine
    Regel gilt. Deshalb zählt je Zweig der größere der beiden Werte.
    """

    def total(category: Category, seen: frozenset[str]) -> int:
        nested = sum(
            total(sub, seen | {sub.id})
            for sub in child.categories.values()
            if sub.parent_id == category.id and sub.id not in seen
        )
        return max(category.used_by_day.get(day, 0), nested)

    return sum(
        total(category, frozenset({category.id}))
        for category in child.categories.values()
        if category.parent_id not in child.categories
    )


def build_family(
    status: dict[str, Any], now: datetime, timezones: dict[str, tzinfo]
) -> FamilyData:
    """Serverantwort für den Zeitpunkt now auswerten."""
    now_ms = int(now.timestamp() * 1000)
    rules = {item["categoryId"]: item["rules"] for item in status.get("rules", [])}
    used = {item["categoryId"]: item for item in status.get("usedTimes", [])}

    children: dict[str, Child] = {}
    for user in status.get("users", {}).get("data", []):
        if user["type"] != "child":
            continue
        timezone = timezones[user["timeZone"]]
        until = user["disableLimitsUntil"]
        children[user["id"]] = Child(
            id=user["id"],
            name=user["name"],
            timezone=timezone,
            today=epoch_day(now, timezone),
            limits_disabled_until=until if until > now_ms else 0,
        )

    for base in status.get("categoryBase", []):
        if (child := children.get(base["childId"])) is None:
            continue
        usage = used.get(base["categoryId"], {})
        child.categories[base["categoryId"]] = _evaluate(
            base,
            rules.get(base["categoryId"], []),
            usage.get("times", []),
            usage.get("sessionDurations", []),
            child,
            now,
        )

    for child in children.values():
        # Erst alles berechnen, dann schreiben: Oberkategorien begrenzen ihre Unterkategorien.
        combined: dict[str, tuple[int | None, str]] = {}
        for category in child.categories.values():
            chain = [category, *_ancestors(category, child.categories)]
            limits = [item.remaining for item in chain if item.remaining is not None]
            blocking = next(
                (item.status for item in chain if item.status not in USABLE), None
            )
            combined[category.id] = (
                min(limits) if limits else None,
                blocking or category.status,
            )
        for category_id, (remaining, state) in combined.items():
            child.categories[category_id].remaining = remaining
            child.categories[category_id].status = state

        monday = child.today - (child.today + 3) % 7  # 1.1.1970 war ein Donnerstag
        child.used_today = _child_used(child, child.today)
        child.used_week = sum(
            _child_used(child, day) for day in range(monday, child.today + 1)
        )

    return FamilyData(children=children, parents=parse_parents(status))


def epoch_day(now: datetime, timezone: tzinfo) -> int:
    """Tag seit dem 1.1.1970 in der Zeitzone des Kindes."""
    return now.astimezone(timezone).date().toordinal() - EPOCH_ORDINAL


def day_to_date(day: int) -> date:
    """Umkehrung von epoch_day."""
    return date(1970, 1, 1) + timedelta(days=day)
