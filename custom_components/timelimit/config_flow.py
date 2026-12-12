# SPDX-FileCopyrightText: 2026 ha-timelimit contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Einrichtung über die Oberfläche."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from yarl import URL

from homeassistant.config_entries import (
    SOURCE_REAUTH,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_PASSWORD, CONF_URL, CONF_VERIFY_SSL
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    TimeLimitApi,
    TimeLimitAuthError,
    TimeLimitError,
    check_password,
    hash_password,
)
from .const import (
    CONF_DEVICE_ID,
    CONF_PARENT_HASH,
    CONF_PARENT_ID,
    CONF_PARENT_SALT,
    CONF_QUICK_MINUTES,
    CONF_REGISTER_CODE,
    CONF_SCAN_INTERVAL,
    CONF_TOKEN,
    DEFAULT_QUICK_MINUTES,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    LOGGER,
)
from .coordinator import TimeLimitConfigEntry
from .models import Parent, parse_parents

READ_ONLY = "read_only"
PARENT_KEYS = (CONF_PARENT_ID, CONF_PARENT_SALT, CONF_PARENT_HASH)

SERVER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_URL): TextSelector(
            TextSelectorConfig(type=TextSelectorType.URL)
        ),
        vol.Required(CONF_VERIFY_SSL, default=True): bool,
    }
)
REGISTER_SCHEMA = vol.Schema({vol.Required(CONF_REGISTER_CODE): TextSelector()})


class TimeLimitConfigFlow(ConfigFlow, domain=DOMAIN):
    """Server, Geräte-Code und Elternteil abfragen."""

    VERSION = 1

    def __init__(self) -> None:
        """Ablauf beginnen."""
        self._data: dict[str, Any] = {}
        self._parents: dict[str, Parent] = {}

    @staticmethod
    @callback
    def async_get_options_flow(entry: TimeLimitConfigEntry) -> TimeLimitOptionsFlow:
        """Optionen."""
        return TimeLimitOptionsFlow()

    def _api(self, data: Mapping[str, Any]) -> TimeLimitApi:
        return TimeLimitApi(
            async_get_clientsession(self.hass, verify_ssl=data[CONF_VERIFY_SSL]),
            data[CONF_URL],
            data.get(CONF_TOKEN),
            data.get(CONF_DEVICE_ID),
        )

    async def _async_check_server(self, user_input: dict[str, Any]) -> str | None:
        """Adresse bereinigen und prüfen; gibt einen Fehlerschlüssel zurück."""
        try:
            url = URL(user_input[CONF_URL].strip())
        except ValueError:
            return "invalid_url"
        if url.scheme not in ("http", "https") or not url.host:
            return "invalid_url"
        user_input[CONF_URL] = str(url.with_query(None).with_fragment(None)).rstrip("/")
        try:
            await self._api(user_input).async_check_server()
        except TimeLimitError as err:
            LOGGER.debug("Server check failed: %s", err)
            return "cannot_connect"
        return None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Schritt 1: Server-Adresse."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if error := await self._async_check_server(user_input):
                errors["base"] = error
            else:
                self._data = user_input
                return await self.async_step_register()
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(SERVER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_register(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Schritt 2: Code aus „Gerät hinzufügen“."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                result = await self._api(self._data).async_register(
                    user_input[CONF_REGISTER_CODE], "Home Assistant"
                )
            except TimeLimitAuthError:
                errors[CONF_REGISTER_CODE] = "invalid_code"
            except TimeLimitError as err:
                LOGGER.debug("Registration failed: %s", err)
                errors["base"] = "cannot_connect"
            else:
                self._data[CONF_TOKEN] = result["deviceAuthToken"]
                self._data[CONF_DEVICE_ID] = result["ownDeviceId"]
                self._parents = parse_parents(result["data"])
                if self.source == SOURCE_REAUTH:
                    return await self._async_reauth_registered()
                await self.async_set_unique_id(min(self._parents))
                self._abort_if_unique_id_configured()
                return await self.async_step_parent()
        return self.async_show_form(
            step_id="register", data_schema=REGISTER_SCHEMA, errors=errors
        )

    async def async_step_parent(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Schritt 3: Elternteil für Aktionen (optional)."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {k: v for k, v in self._data.items() if k not in PARENT_KEYS}
            if user_input[CONF_PARENT_ID] == READ_ONLY:
                return self._async_finish(data)
            parent = self._parents[user_input[CONF_PARENT_ID]]
            password = user_input.get(CONF_PASSWORD, "")
            if await self.hass.async_add_executor_job(
                check_password, password, parent.password_hash
            ):
                # Nur der abgeleitete Hash wird gespeichert, nicht das Passwort.
                data[CONF_PARENT_ID] = parent.id
                data[CONF_PARENT_SALT] = parent.second_salt
                data[CONF_PARENT_HASH] = await self.hass.async_add_executor_job(
                    hash_password, password, parent.second_salt
                )
                return self._async_finish(data)
            errors[CONF_PASSWORD] = "invalid_password"

        options = [
            SelectOptionDict(value=parent.id, label=parent.name)
            for parent in self._parents.values()
        ]
        options.append(SelectOptionDict(value=READ_ONLY, label=READ_ONLY))
        default = self._data.get(CONF_PARENT_ID)
        if default not in self._parents:
            default = options[0]["value"]
        schema = vol.Schema(
            {
                vol.Required(CONF_PARENT_ID, default=default): SelectSelector(
                    SelectSelectorConfig(options=options, translation_key="parent")
                ),
                vol.Optional(CONF_PASSWORD): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD)
                ),
            }
        )
        return self.async_show_form(step_id="parent", data_schema=schema, errors=errors)

    @callback
    def _async_finish(self, data: dict[str, Any]) -> ConfigFlowResult:
        if self.source == SOURCE_REAUTH:
            return self.async_update_reload_and_abort(
                self._get_reauth_entry(), data=data
            )
        return self.async_create_entry(title="TimeLimit", data=data)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Token ungültig oder Eltern-Passwort geändert."""
        self._data = dict(entry_data)
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Feststellen, was erneuert werden muss."""
        if user_input is None:
            return self.async_show_form(step_id="reauth_confirm")
        try:
            status = await self._api(self._data).async_get_status()
        except TimeLimitAuthError:
            return await self.async_step_register()
        except TimeLimitError:
            return self.async_show_form(
                step_id="reauth_confirm", errors={"base": "cannot_connect"}
            )
        self._parents = parse_parents(status)
        return await self.async_step_parent()

    async def _async_reauth_registered(self) -> ConfigFlowResult:
        if self._get_reauth_entry().unique_id not in self._parents:
            return self.async_abort(reason="wrong_family")
        parent = self._parents.get(self._data.get(CONF_PARENT_ID, ""))
        if CONF_PARENT_ID in self._data and (
            parent is None or parent.second_salt != self._data[CONF_PARENT_SALT]
        ):
            return await self.async_step_parent()
        return self._async_finish(self._data)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Server-Adresse ändern, z. B. von http auf https."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            error = await self._async_check_server(user_input)
            if error is None:
                try:
                    await self._api({**entry.data, **user_input}).async_get_status()
                except TimeLimitAuthError:
                    error = "wrong_server"
                except TimeLimitError:
                    error = "cannot_connect"
            if error is None:
                return self.async_update_reload_and_abort(
                    entry, data_updates=user_input
                )
            errors["base"] = error
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                SERVER_SCHEMA, user_input or entry.data
            ),
            errors=errors,
        )


class TimeLimitOptionsFlow(OptionsFlowWithReload):
    """Abrufintervall und Schnellfreigabe."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Optionen bearbeiten."""
        if user_input is not None:
            return self.async_create_entry(
                data={key: int(value) for key, value in user_input.items()}
            )

        def number(minimum: int, maximum: int, unit: str) -> NumberSelector:
            return NumberSelector(
                NumberSelectorConfig(
                    min=minimum,
                    max=maximum,
                    step=1,
                    unit_of_measurement=unit,
                    mode=NumberSelectorMode.BOX,
                )
            )

        options = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): number(15, 3600, "s"),
                vol.Required(
                    CONF_QUICK_MINUTES,
                    default=options.get(CONF_QUICK_MINUTES, DEFAULT_QUICK_MINUTES),
                ): number(1, 240, "min"),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
