"""Diagnostic téléchargeable, sans donnée personnelle."""
from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import HomeAssistant

from .coordinator import LiveboxConfigEntry

TO_REDACT = {CONF_HOST, CONF_NAME, "mac_address", "friendly_name"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: LiveboxConfigEntry
) -> dict[str, Any]:
    """Configuration et dernier état connu."""
    state = asdict(entry.runtime_data.data)
    state["source_list"] = len(state["source_list"])
    return {
        "config": async_redact_data(dict(entry.data), TO_REDACT),
        "state": async_redact_data(state, TO_REDACT),
    }
