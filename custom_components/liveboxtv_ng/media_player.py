"""Décodeur vu comme un lecteur multimédia."""
from __future__ import annotations

from typing import Any

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import LiveboxConfigEntry, LiveboxCoordinator, LiveboxData
from .entity import LiveboxEntity, command_errors

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LiveboxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Crée le lecteur."""
    async_add_entities([LiveboxMediaPlayer(entry.runtime_data)])


class LiveboxMediaPlayer(LiveboxEntity, MediaPlayerEntity):
    """État, chaînes et son du décodeur."""

    _attr_name = None  # l'entité porte le nom de l'appareil
    _attr_device_class = MediaPlayerDeviceClass.TV
    _attr_supported_features = (
        MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.NEXT_TRACK
        | MediaPlayerEntityFeature.PREVIOUS_TRACK
        | MediaPlayerEntityFeature.SELECT_SOURCE
        | MediaPlayerEntityFeature.PLAY
        | MediaPlayerEntityFeature.PAUSE
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_MUTE
    )

    def __init__(self, coordinator: LiveboxCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = coordinator.unique_id

    @property
    def _data(self) -> LiveboxData:
        return self.coordinator.data

    @property
    def state(self) -> MediaPlayerState | None:
        d = self._data
        if not d.powered:
            return MediaPlayerState.OFF
        # transport UPnP si dispo, sinon état média de l'API
        if d.transport_state == "PLAYING":
            return MediaPlayerState.PLAYING
        if d.transport_state == "PAUSED_PLAYBACK":
            return MediaPlayerState.PAUSED
        if d.media_state == "play":
            return MediaPlayerState.PLAYING
        if d.media_state == "pause":
            return MediaPlayerState.PAUSED
        return MediaPlayerState.ON

    @property
    def source(self) -> str | None:
        return self._data.channel_name

    @property
    def source_list(self) -> list[str]:
        return self._data.source_list

    @property
    def media_content_type(self) -> MediaType | None:
        return MediaType.CHANNEL

    @property
    def media_title(self) -> str | None:
        d = self._data
        if d.program and d.program.get("title"):
            return f"{d.channel_name or ''} — {d.program['title']}".strip(" —")
        return d.channel_name

    @property
    def media_image_url(self) -> str | None:
        if self._data.program:
            return self._data.program.get("image")
        return None

    @property
    def volume_level(self) -> float | None:
        v = self._data.volume
        return v / 100 if v is not None else None

    @property
    def is_volume_muted(self) -> bool | None:
        return self._data.muted

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Contexte brut du décodeur, tel que l'API :8080 le renvoie.

        Permet de distinguer en automatisation une chaîne en direct d'une
        application ou d'un menu, ce que `source` seul ne dit pas.
        """
        d = self._data
        attrs = {
            "osd_context": d.osd_context,
            "played_media_type": d.media_type,
            "epg_id": d.epg_id,
        }
        return {k: v for k, v in attrs.items() if v is not None}

    async def async_turn_on(self) -> None:
        """Allume le décodeur."""
        await self._async_set_power(True)

    async def async_turn_off(self) -> None:
        """Met le décodeur en veille."""
        await self._async_set_power(False)

    async def async_media_next_track(self) -> None:
        """Chaîne suivante."""
        await self._async_press("CH+")

    async def async_media_previous_track(self) -> None:
        """Chaîne précédente."""
        await self._async_press("CH-")

    async def async_media_play(self) -> None:
        """Bascule lecture / pause : le décodeur n'a qu'une touche."""
        await self._async_press("PLAY/PAUSE")

    async def async_media_pause(self) -> None:
        """Bascule lecture / pause : le décodeur n'a qu'une touche."""
        await self._async_press("PLAY/PAUSE")

    async def async_volume_up(self) -> None:
        """Monte le son d'un cran."""
        await self._async_press("VOL+")

    async def async_volume_down(self) -> None:
        """Baisse le son d'un cran."""
        await self._async_press("VOL-")

    async def async_set_volume_level(self, volume: float) -> None:
        """Règle le volume."""
        with command_errors():
            await self.coordinator.upnp.async_set_volume(round(volume * 100))
        await self.coordinator.async_request_refresh()

    async def async_mute_volume(self, mute: bool) -> None:
        """Coupe ou rétablit le son."""
        with command_errors():
            await self.coordinator.upnp.async_set_mute(mute)
        await self.coordinator.async_request_refresh()

    async def async_select_source(self, source: str) -> None:
        """Affiche une chaîne."""
        epg_id = self.coordinator.epg.epg_id_from_name(source)
        if epg_id is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_channel",
                translation_placeholders={"channel": source},
            )
        with command_errors():
            await self.coordinator.api.async_tune(epg_id)
        await self.coordinator.async_request_refresh()
