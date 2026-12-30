"""Interrogation périodique d'un décodeur."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util.hass_dict import HassKey

from .api import LiveboxApiError, LiveboxTvApi
from .const import (
    CONF_UPNP_PORT,
    DEFAULT_PORT,
    DEFAULT_UPNP_PORT,
    DOMAIN,
    SCAN_INTERVAL,
    STANDBY_ON,
)
from .epg import OrangeEpg
from .upnp import LiveboxUpnp, LiveboxUpnpError

_LOGGER = logging.getLogger(__name__)

# La grille pèse plus d'un mégaoctet : un seul exemplaire pour tous les décodeurs
DATA_EPG: HassKey[OrangeEpg] = HassKey(f"{DOMAIN}_epg")

# Budget UPnP par cycle, pour que le MediaRenderer ne retarde pas l'état du décodeur
UPNP_BUDGET = 4

type LiveboxConfigEntry = ConfigEntry[LiveboxCoordinator]


def _clean(value: str | None) -> str | None:
    """L'API renvoie "NA" pour un champ sans valeur."""
    return None if value in (None, "", "NA") else value


@dataclass
class LiveboxData:
    """État d'un décodeur à l'issue d'un cycle."""

    available: bool = False
    powered: bool = False
    osd_context: str | None = None
    mac_address: str | None = None
    friendly_name: str | None = None
    epg_id: str | None = None
    media_type: str | None = None
    media_state: str | None = None
    # services en ligne d'Orange
    channel_name: str | None = None
    program: dict[str, Any] | None = None
    source_list: list[str] = field(default_factory=list)
    # UPnP
    volume: int | None = None
    muted: bool | None = None
    transport_state: str | None = None


class LiveboxCoordinator(DataUpdateCoordinator[LiveboxData]):
    """Rassemble l'API locale, l'UPnP et les services en ligne d'Orange."""

    config_entry: LiveboxConfigEntry

    def __init__(self, hass: HomeAssistant, entry: LiveboxConfigEntry) -> None:
        host: str = entry.data[CONF_HOST]
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{host}",
            update_interval=SCAN_INTERVAL,
        )
        session = async_get_clientsession(hass)
        self.unique_id: str = entry.unique_id or host
        self.api = LiveboxTvApi(session, host, entry.data.get(CONF_PORT, DEFAULT_PORT))
        self.upnp = LiveboxUpnp(
            session, host, entry.data.get(CONF_UPNP_PORT, DEFAULT_UPNP_PORT)
        )
        if DATA_EPG not in hass.data:
            hass.data[DATA_EPG] = OrangeEpg(session)
        self.epg = hass.data[DATA_EPG]
        self._epg_task: asyncio.Task[None] | None = None

    async def _async_update_data(self) -> LiveboxData:
        """Lit l'état du décodeur ; injoignable = indisponible, sans lever d'erreur."""
        try:
            info = await self.api.async_get_information()
        except LiveboxApiError as err:
            if self.data is None or self.data.available:
                _LOGGER.info("Décodeur injoignable : %s", err)
            return LiveboxData()
        if self.data is not None and not self.data.available:
            _LOGGER.info("Décodeur de nouveau joignable : %s", self.name)

        data = LiveboxData(
            available=True,
            powered=info.get("activeStandbyState") == STANDBY_ON,
            osd_context=_clean(info.get("osdContext")),
            mac_address=_clean(info.get("macAddress")),
            friendly_name=_clean(info.get("friendlyName")),
            epg_id=_clean(info.get("playedMediaId")),
            media_type=_clean(info.get("playedMediaType")),
            # l'API renvoie l'état en majuscules ("PLAY")
            media_state=(_clean(info.get("playedMediaState")) or "").lower() or None,
        )
        # en veille, une liste de chaînes déjà chargée suffit
        if self.epg.stale and (data.powered or not self.epg.loaded):
            self._start_epg_refresh()
        if data.powered:
            await self._async_read_upnp(data)
        self._apply_epg(data)
        return data

    async def _async_read_upnp(self, data: LiveboxData) -> None:
        """Volume, sourdine et transport ; facultatifs."""
        try:
            async with asyncio.timeout(UPNP_BUDGET):
                state = await self.upnp.async_get_state()
        except (LiveboxUpnpError, TimeoutError) as err:
            _LOGGER.debug("UPnP indisponible : %r", err)
            return
        data.volume = state.volume
        data.muted = state.muted
        data.transport_state = state.transport_state

    @callback
    def _start_epg_refresh(self) -> None:
        """Recharge les données d'Orange sans retarder l'état du décodeur."""
        if self._epg_task is None or self._epg_task.done():
            self._epg_task = self.config_entry.async_create_background_task(
                self.hass, self._async_refresh_epg(), f"{self.name}_epg"
            )

    async def _async_refresh_epg(self) -> None:
        await self.epg.async_refresh()
        if self.data is not None and self.data.available:
            self._apply_epg(self.data)
            self.async_update_listeners()

    def _apply_epg(self, data: LiveboxData) -> None:
        data.source_list = self.epg.source_list()
        if data.epg_id:
            data.channel_name = self.epg.name_from_epg_id(data.epg_id)
            data.program = self.epg.current_program(data.epg_id)

    async def async_set_power(self, powered: bool) -> None:
        """Allume ou met en veille.

        POWER est une bascule : l'état est relu juste avant, car celui du dernier
        cycle peut avoir changé à la télécommande.
        """
        info = await self.api.async_get_information()
        if (info.get("activeStandbyState") == STANDBY_ON) != powered:
            await self.api.async_press_key("POWER")
