# SPDX-FileCopyrightText: 2026 ha-timelimit contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Konstanten der TimeLimit-Integration."""

from __future__ import annotations

import logging

from homeassistant.const import Platform

DOMAIN = "timelimit"
LOGGER = logging.getLogger(__package__)

PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SENSOR, Platform.SWITCH]

CONF_TOKEN = "device_auth_token"
CONF_DEVICE_ID = "own_device_id"
CONF_REGISTER_CODE = "register_code"
CONF_PARENT_ID = "parent_id"
CONF_PARENT_SALT = "parent_salt"
CONF_PARENT_HASH = "parent_second_hash"

CONF_SCAN_INTERVAL = "scan_interval"
CONF_QUICK_MINUTES = "quick_minutes"
DEFAULT_SCAN_INTERVAL = 60
DEFAULT_QUICK_MINUTES = 15

MANUFACTURER = "TimeLimit"
# Wird in services.yaml als Filter benutzt, daher nicht übersetzen.
MODEL_CHILD = "TimeLimit Child"
MODEL_CATEGORY = "TimeLimit Category"
