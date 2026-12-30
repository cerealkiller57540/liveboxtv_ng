"""Chaînes et programmes, lus dans les services en ligne d'Orange (France).

Deux sources complémentaires, reliées par l'identifiant EPG de la chaîne :
- l'annuaire des chaînes donne les noms officiels et les numéros ; il change rarement ;
- la grille donne les programmes du moment et les chaînes réellement proposées.

Chacune peut manquer sans bloquer l'autre, et la dernière version reçue est conservée.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
import time
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

_BASE_URL = "https://rp-ott-mediation-tv.woopic.com/api-gw"
DIRECTORY_URL = f"{_BASE_URL}/pds/v1/live/ew"
DIRECTORY_PARAMS = {"everywherePopulation": "OTT_Metro"}
GRID_URL = f"{_BASE_URL}/live/v3/applications/STB4PC/programs"
GRID_PARAMS = {"mco": "OFR"}

DIRECTORY_TTL = 24 * 3600
GRID_TTL = 5 * 60
RETRY_DELAY = 60  # après un échec, pour ne pas solliciter Orange à chaque cycle
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=10)
# Le serveur coupe la connexion si l'en-tête contient "aiohttp", comme celui de
# la session de Home Assistant.
HEADERS = {"User-Agent": "HomeAssistant liveboxtv_ng"}

# réseau, ou réponse dont le format a changé
_FETCH_ERRORS = (
    aiohttp.ClientError,
    TimeoutError,
    ValueError,
    KeyError,
    TypeError,
    AttributeError,
)

_LAST = 99999  # rang d'une chaîne sans numéro


@dataclass(frozen=True, slots=True)
class Channel:
    """Une chaîne et sa place dans le bouquet."""

    epg_id: str
    name: str
    number: int = _LAST


def parse_directory(payload: Any) -> dict[str, Channel]:
    """Annuaire des chaînes, indexé par identifiant EPG."""
    channels: dict[str, Channel] = {}
    for item in payload["channels"]:
        if item.get("idEPG") and item.get("name"):
            epg_id = str(item["idEPG"])
            channels[epg_id] = Channel(
                epg_id, item["name"].strip(), item.get("displayOrder") or _LAST
            )
    if not channels:
        raise ValueError("annuaire des chaînes vide")
    return channels


def parse_grid(payload: Any) -> dict[str, list[dict[str, Any]]]:
    """Programmes regroupés par identifiant EPG de chaîne."""
    grid: dict[str, list[dict[str, Any]]] = {}
    for program in payload:
        if channel_id := program.get("channelId"):
            grid.setdefault(str(channel_id), []).append(program)
    if not grid:
        raise ValueError("grille des programmes vide")
    return grid


def _name_from_external_id(external_id: str | None, epg_id: str) -> str:
    """Nom lisible d'une chaîne absente de l'annuaire (livetv_tf1_ctv -> TF1)."""
    words = (external_id or "").removeprefix("livetv_").split("_")
    if len(words) > 1:
        words.pop()  # suffixe technique
    return " ".join(words).strip().upper() or f"CH {epg_id}"


class OrangeEpg:
    """Garde en mémoire l'annuaire et la grille, et répond aux questions des entités."""

    def __init__(self, session: aiohttp.ClientSession) -> None:
        self._session = session
        self._directory: dict[str, Channel] = {}
        self._grid: dict[str, list[dict[str, Any]]] = {}
        # -inf : l'horloge monotone peut démarrer à 0
        self._directory_due = float("-inf")
        self._grid_due = float("-inf")
        self._lock = asyncio.Lock()
        self._channels: dict[str, Channel] = {}
        self._failing: set[str] = set()

    async def async_refresh(self) -> None:
        """Recharge ce qui est périmé."""
        # un seul téléchargement à la fois : les décodeurs partagent cet objet
        async with self._lock:
            now = time.monotonic()
            jobs = []
            if now >= self._directory_due:
                jobs.append(self._async_load_directory())
            if now >= self._grid_due:
                jobs.append(self._async_load_grid())
            if jobs:
                await asyncio.gather(*jobs)
                self._channels = self._merge()

    @property
    def stale(self) -> bool:
        """Vrai si l'annuaire ou la grille est à recharger."""
        return time.monotonic() >= min(self._directory_due, self._grid_due)

    @property
    def loaded(self) -> bool:
        """Vrai si une liste de chaînes est disponible."""
        return bool(self._channels)

    async def _async_fetch(self, url: str, params: dict[str, str]) -> Any:
        async with self._session.get(
            url,
            params=params,
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT,
            raise_for_status=True,
        ) as response:
            return await response.json(content_type=None)

    def _log_failure(self, what: str, err: Exception) -> None:
        """Signale une panne une seule fois, jusqu'au prochain succès."""
        level = logging.DEBUG if what in self._failing else logging.WARNING
        self._failing.add(what)
        _LOGGER.log(level, "%s d'Orange indisponible : %r", what, err)

    async def _async_load_directory(self) -> None:
        delay = RETRY_DELAY
        try:
            self._directory = parse_directory(
                await self._async_fetch(DIRECTORY_URL, DIRECTORY_PARAMS)
            )
            delay = DIRECTORY_TTL
            self._failing.discard("Annuaire")
        except _FETCH_ERRORS as err:
            self._log_failure("Annuaire", err)
        self._directory_due = time.monotonic() + delay

    async def _async_load_grid(self) -> None:
        delay = RETRY_DELAY
        try:
            self._grid = parse_grid(await self._async_fetch(GRID_URL, GRID_PARAMS))
            delay = GRID_TTL
            self._failing.discard("Grille")
        except _FETCH_ERRORS as err:
            self._log_failure("Grille", err)
        self._grid_due = time.monotonic() + delay

    def _merge(self) -> dict[str, Channel]:
        """Chaînes proposées : celles de la grille, ou l'annuaire si elle manque."""
        if not self._grid:
            return dict(self._directory)
        merged: dict[str, Channel] = {}
        for epg_id, programs in self._grid.items():
            first = programs[0]
            merged[epg_id] = self._directory.get(epg_id) or Channel(
                epg_id,
                _name_from_external_id(first.get("externalId"), epg_id),
                first.get("channelZappingNumber") or _LAST,
            )
        return merged

    def source_list(self) -> list[str]:
        """Noms des chaînes, dans l'ordre du bouquet."""
        ordered = sorted(self._channels.values(), key=lambda channel: channel.number)
        return [channel.name for channel in ordered]

    def name_from_epg_id(self, epg_id: str) -> str | None:
        """Nom d'une chaîne, même si elle n'a pas de programme dans la grille."""
        channel = self._channels.get(epg_id) or self._directory.get(epg_id)
        return channel.name if channel else None

    def epg_id_from_name(self, name: str) -> str | None:
        """Identifiant EPG d'une chaîne, sans tenir compte de la casse."""
        wanted = name.strip().casefold()
        for channels in (self._channels, self._directory):
            for channel in channels.values():
                if channel.name.casefold() == wanted:
                    return channel.epg_id
        return None

    def current_program(self, epg_id: str) -> dict[str, Any] | None:
        """Titre et image du programme en cours sur une chaîne."""
        now = time.time()
        for program in self._grid.get(epg_id, ()):
            elapsed = now - (program.get("diffusionDate") or 0)
            if 0 <= elapsed < (program.get("duration") or 0):
                images = (cover.get("url") for cover in program.get("covers") or ())
                return {
                    "title": program.get("title"),
                    "image": next(filter(None, images), None),
                }
        return None
