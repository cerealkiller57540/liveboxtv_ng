"""MediaRenderer UPnP du décodeur : volume, sourdine et transport."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

import aiohttp
from async_upnp_client.aiohttp import AiohttpSessionRequester
from async_upnp_client.client import UpnpDevice
from async_upnp_client.client_factory import UpnpFactory
from async_upnp_client.exceptions import UpnpError

from .api import LiveboxError
from .const import HTTP_TIMEOUT, UPNP_AVTRANSPORT, UPNP_RENDERING

# Le volume lu est figé tant que ni le volume ni la sourdine ne sont écrits par UPnP :
# les appuis sur VOL+ et VOL- n'y apparaissent pas. Réécrire la sourdine telle quelle
# le remet à jour, sans effet audible, après un court délai (0,3 s mesurées).
REFRESH_DELAY = 0.5


class LiveboxUpnpError(LiveboxError):
    """Le MediaRenderer ne répond pas ou refuse la commande."""


@dataclass(frozen=True, slots=True)
class RendererState:
    """Ce que le MediaRenderer annonce."""

    volume: int | None = None
    muted: bool | None = None
    transport_state: str | None = None


class LiveboxUpnp:
    """Client du MediaRenderer, connecté au premier besoin."""

    def __init__(self, session: aiohttp.ClientSession, host: str, port: int) -> None:
        self._url = f"http://{host}:{port}/description.xml"
        self._factory = UpnpFactory(
            AiohttpSessionRequester(session, with_sleep=True, timeout=HTTP_TIMEOUT)
        )
        self._device: UpnpDevice | None = None
        # la réécriture de la sourdine ne doit pas annuler une commande simultanée
        self._mute_lock = asyncio.Lock()

    async def _call(self, service: str, action: str, **args: Any) -> dict[str, Any]:
        """Appelle une action ; toute erreur oblige à relire la description ensuite."""
        try:
            if self._device is None:
                self._device = await self._factory.async_create_device(self._url)
            return dict(
                await self._device.service(service)
                .action(action)
                .async_call(InstanceID=0, **args)
            )
        except (UpnpError, aiohttp.ClientError, TimeoutError, KeyError, ValueError) as err:
            self._device = None
            raise LiveboxUpnpError(f"{action} : {err!r}") from err

    async def async_get_state(self) -> RendererState:
        """Lit le volume, la sourdine et l'état du transport."""
        async with self._mute_lock:
            mute = await self._call(UPNP_RENDERING, "GetMute", Channel="Master")
            if (muted := mute.get("CurrentMute")) is not None:
                await self._write_mute(muted)
        await asyncio.sleep(REFRESH_DELAY)
        volume = await self._call(UPNP_RENDERING, "GetVolume", Channel="Master")
        transport = await self._call(UPNP_AVTRANSPORT, "GetTransportInfo")
        return RendererState(
            volume=volume.get("CurrentVolume"),
            muted=muted,
            transport_state=transport.get("CurrentTransportState"),
        )

    async def async_set_volume(self, volume: int) -> None:
        """Règle le volume, de 0 à 100."""
        await self._call(
            UPNP_RENDERING, "SetVolume", Channel="Master", DesiredVolume=volume
        )

    async def async_set_mute(self, mute: bool) -> None:
        """Coupe ou rétablit le son."""
        async with self._mute_lock:
            await self._write_mute(mute)

    async def _write_mute(self, mute: bool) -> None:
        await self._call(UPNP_RENDERING, "SetMute", Channel="Master", DesiredMute=mute)
