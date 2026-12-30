"""Base commune aux entités d'un décodeur."""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import CONNECTION_NETWORK_MAC, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import LiveboxError
from .const import DEFAULT_NAME, DOMAIN
from .coordinator import LiveboxCoordinator


@contextmanager
def command_errors() -> Iterator[None]:
    """Présente l'échec d'une commande à l'utilisateur."""
    try:
        yield
    except LiveboxError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="command_failed",
            translation_placeholders={"error": str(err)},
        ) from err


class LiveboxEntity(CoordinatorEntity[LiveboxCoordinator]):
    """Entité rattachée à un décodeur."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: LiveboxCoordinator) -> None:
        super().__init__(coordinator)
        data = coordinator.data
        connections = set()
        if data.mac_address:
            connections.add((CONNECTION_NETWORK_MAC, data.mac_address))
        self._attr_device_info = DeviceInfo(
            connections=connections,
            identifiers={(DOMAIN, coordinator.unique_id)},
            name=data.friendly_name or coordinator.config_entry.title or DEFAULT_NAME,
            manufacturer="Orange / SoftAtHome",
            model="Décodeur TV UHD",
        )

    @property
    def available(self) -> bool:
        """Disponible tant que le décodeur répond, même en veille."""
        return super().available and self.coordinator.data.available

    async def _async_press(self, key: str) -> None:
        with command_errors():
            await self.coordinator.api.async_press_key(key)
        await self.coordinator.async_request_refresh()

    async def _async_set_power(self, powered: bool) -> None:
        with command_errors():
            await self.coordinator.async_set_power(powered)
        await self.coordinator.async_request_refresh()
