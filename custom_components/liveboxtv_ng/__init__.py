"""Intégration Livebox TV NG : décodeurs TV UHD d'Orange."""
from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .coordinator import LiveboxConfigEntry, LiveboxCoordinator

PLATFORMS: list[Platform] = [Platform.MEDIA_PLAYER, Platform.REMOTE]


async def async_setup_entry(hass: HomeAssistant, entry: LiveboxConfigEntry) -> bool:
    """Configure un décodeur."""
    coordinator = LiveboxCoordinator(hass, entry)
    # Un décodeur injoignable ne fait pas échouer ce premier cycle : les entités sont
    # créées indisponibles et reviennent d'elles-mêmes.
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: LiveboxConfigEntry) -> bool:
    """Décharge un décodeur."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
