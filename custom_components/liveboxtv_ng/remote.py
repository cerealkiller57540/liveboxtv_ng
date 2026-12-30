"""Télécommande du décodeur."""
from __future__ import annotations

import asyncio
from collections.abc import Iterable
from typing import Any

from homeassistant.components.remote import (
    ATTR_DELAY_SECS,
    ATTR_NUM_REPEATS,
    DEFAULT_DELAY_SECS,
    DEFAULT_NUM_REPEATS,
    RemoteEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN, KEYS
from .coordinator import LiveboxConfigEntry, LiveboxCoordinator
from .entity import LiveboxEntity, command_errors

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LiveboxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Crée la télécommande."""
    async_add_entities([LiveboxRemote(entry.runtime_data)])


class LiveboxRemote(LiveboxEntity, RemoteEntity):
    """Envoi de touches au décodeur."""

    _attr_translation_key = "remote"

    def __init__(self, coordinator: LiveboxCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.unique_id}_remote"

    @property
    def is_on(self) -> bool:
        """Vrai si le décodeur est allumé."""
        return self.coordinator.data.powered

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Allume le décodeur."""
        await self._async_set_power(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Met le décodeur en veille."""
        await self._async_set_power(False)

    async def async_send_command(self, command: Iterable[str], **kwargs: Any) -> None:
        """Envoie une suite de touches (noms dans KEYS)."""
        keys = [key.strip().upper() for key in command]
        # tout est vérifié avant l'envoi, pour ne pas s'arrêter au milieu d'une suite
        if unknown := [key for key in keys if key not in KEYS]:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_key",
                translation_placeholders={
                    "keys": ", ".join(unknown),
                    "available": ", ".join(KEYS),
                },
            )
        delay = kwargs.get(ATTR_DELAY_SECS, DEFAULT_DELAY_SECS)
        presses = keys * kwargs.get(ATTR_NUM_REPEATS, DEFAULT_NUM_REPEATS)
        with command_errors():
            for index, key in enumerate(presses):
                if index:
                    await asyncio.sleep(delay)
                await self.coordinator.api.async_press_key(key)
        await self.coordinator.async_request_refresh()
