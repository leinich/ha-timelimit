# SPDX-FileCopyrightText: 2026 ha-timelimit contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Client für die Sync-API des TimeLimit-Servers."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import struct
import time
from typing import Any

import aiohttp
import bcrypt

# Level 3: Aufgaben und zeitfensterbezogene Nutzungszeiten, aber keine Schlüsselanfragen.
CLIENT_LEVEL = 3
EMPTY_STATUS = {
    "devices": "",
    "apps": {},
    "categories": {},
    "users": "",
    "clientLevel": CLIENT_LEVEL,
}
TIMEOUT = aiohttp.ClientTimeout(total=20)


class TimeLimitError(Exception):
    """Allgemeiner Fehler."""


class TimeLimitConnectionError(TimeLimitError):
    """Server nicht erreichbar oder unerwartete Antwort."""


class TimeLimitAuthError(TimeLimitError):
    """Token oder Registrierungscode ungültig."""


class TimeLimitActionRejected(TimeLimitError):
    """Der Server hat eine Aktion nicht übernommen."""


def hash_password(password: str, salt: str) -> str:
    """Zweiten Passwort-Hash wie die Android-App (jBCrypt) berechnen. Blockiert."""
    return bcrypt.hashpw(password.encode()[:72], salt.encode()).decode()


def check_password(password: str, hashed: str) -> bool:
    """Eltern-Passwort prüfen. Blockiert."""
    try:
        return bcrypt.checkpw(password.encode()[:72], hashed.encode())
    except ValueError:
        return False


def sign_action(encoded: str, sequence: int, device_id: str, second_hash: str) -> str:
    """Eltern-Aktion signieren (HMAC-SHA256, siehe integrity.ts im Server)."""
    device = device_id.encode()
    action = encoded.encode()
    message = (
        struct.pack(">Q", sequence)
        + struct.pack(">I", len(device))
        + device
        + struct.pack(">I", len(action))
        + action
    )
    digest = hmac.new(second_hash.encode(), message, hashlib.sha256).digest()
    return "password:" + base64.b64encode(digest).decode()


class TimeLimitApi:
    """Spricht mit einem TimeLimit-Server."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        url: str,
        token: str | None = None,
        device_id: str | None = None,
    ) -> None:
        self._session = session
        self._url = url.rstrip("/")
        self._token = token
        self._device_id = device_id
        self._last_sequence = 0
        self._lock = asyncio.Lock()

    async def _request(self, method: str, path: str, body: Any = None) -> Any:
        try:
            async with self._session.request(
                method, self._url + path, json=body, timeout=TIMEOUT
            ) as response:
                if response.status == 401:
                    raise TimeLimitAuthError("Unauthorized")
                response.raise_for_status()
                data = await response.json()
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise TimeLimitConnectionError(str(err) or type(err).__name__) from err
        if not isinstance(data, dict):
            raise TimeLimitConnectionError("Unexpected response")
        return data

    async def async_check_server(self) -> None:
        """Prüfen, ob unter der Adresse ein TimeLimit-Server antwortet."""
        if "ms" not in await self._request("GET", "/time"):
            raise TimeLimitConnectionError("Not a TimeLimit server")

    async def async_register(self, code: str, name: str) -> dict[str, Any]:
        """Mit dem Code aus der App als Gerät registrieren."""
        result = await self._request(
            "POST",
            "/child/add-device",
            {
                "registerToken": " ".join(code.split()),
                "deviceName": name,
                "childDevice": {"model": "Home Assistant"},
                "clientLevel": CLIENT_LEVEL,
            },
        )
        self._token = result["deviceAuthToken"]
        self._device_id = result["ownDeviceId"]
        return result

    async def async_get_status(self) -> dict[str, Any]:
        """Vollständigen Stand der Familie abrufen."""
        return await self._request(
            "POST",
            "/sync/pull-status",
            {"deviceAuthToken": self._token, "status": EMPTY_STATUS},
        )

    async def async_parent_action(
        self, parent_id: str, second_hash: str, action: dict[str, Any]
    ) -> None:
        """Eine Eltern-Aktion signiert senden."""
        encoded = json.dumps(action, separators=(",", ":"))
        async with self._lock:
            # Der Server verwirft Nummern, die nicht größer als die letzte sind. Die Uhrzeit
            # als Basis bleibt auch nach Neustart oder Wiederherstellung eines Backups gültig.
            sequence = max(self._last_sequence + 1, int(time.time()))
            self._last_sequence = sequence
            result = await self._request(
                "POST",
                "/sync/push-actions",
                {
                    "deviceAuthToken": self._token,
                    "actions": [
                        {
                            "encodedAction": encoded,
                            "sequenceNumber": sequence,
                            "integrity": sign_action(
                                encoded, sequence, self._device_id or "", second_hash
                            ),
                            "type": "parent",
                            "userId": parent_id,
                        }
                    ],
                },
            )
        # Abgelehnte Aktionen liefern HTTP 200, aber verlangen einen vollständigen Abgleich.
        if result.get("shouldDoFullSync"):
            raise TimeLimitActionRejected(action["type"])
