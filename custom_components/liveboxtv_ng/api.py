"""Client asynchrone de l'API remoteControl (port 8080) du décodeur."""
from __future__ import annotations

from typing import Any

import aiohttp

from .const import HTTP_TIMEOUT, KEYS, Operation

# Le décodeur attend un identifiant de chaîne sur 10 caractères, complété par des "*"
EPG_ID_WIDTH = 10


class LiveboxError(Exception):
    """Erreur de base de l'intégration."""


class LiveboxApiError(LiveboxError):
    """Erreur de communication avec le décodeur."""


class LiveboxTvApi:
    """Accès à l'API locale d'un décodeur."""

    def __init__(self, session: aiohttp.ClientSession, host: str, port: int) -> None:
        self._session = session
        self._url = f"http://{host}:{port}/remoteControl/cmd"
        self._timeout = aiohttp.ClientTimeout(total=HTTP_TIMEOUT)

    async def _call(self, operation: Operation, **params: str | int) -> dict[str, Any]:
        """Exécute une opération et renvoie le bloc `result` de la réponse."""
        query = {"operation": operation.value, **params}
        try:
            async with self._session.get(
                self._url, params=query, timeout=self._timeout, raise_for_status=True
            ) as response:
                # le type MIME annoncé par le décodeur n'est pas fiable
                payload = await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise LiveboxApiError(f"{self._url}: {err!r}") from err
        result = payload.get("result") if isinstance(payload, dict) else None
        if not isinstance(result, dict):
            raise LiveboxApiError(f"{self._url}: réponse inattendue")
        return result

    async def async_get_information(self) -> dict[str, Any]:
        """État du décodeur : veille, contexte affiché, média, adresse MAC…"""
        status = (await self._call(Operation.STATUS)).get("data")
        if not isinstance(status, dict):
            raise LiveboxApiError(f"{self._url}: état absent de la réponse")
        return status

    async def async_press_key(self, key: str) -> None:
        """Appui bref sur une touche de la télécommande (noms dans KEYS)."""
        try:
            code = KEYS[key.upper()]
        except KeyError:
            raise LiveboxApiError(f"touche inconnue : {key}") from None
        await self._call(Operation.KEY, key=code, mode=0)

    async def async_tune(self, epg_id: str) -> None:
        """Affiche la chaîne dont l'identifiant EPG est donné."""
        await self._call(Operation.TUNE, epg_id=f"{epg_id:*>{EPG_ID_WIDTH}}", uui=1)
