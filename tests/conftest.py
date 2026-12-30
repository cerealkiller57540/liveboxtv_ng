"""Décodeur et services Orange simulés."""
import time
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.liveboxtv_ng.const import DOMAIN
from custom_components.liveboxtv_ng.epg import DIRECTORY_URL, GRID_URL
from custom_components.liveboxtv_ng.upnp import RendererState

HOST = "192.0.2.10"
MAC = "20:9A:7D:00:00:01"
API = f"http://{HOST}:8080/remoteControl/cmd"
UPNP = "custom_components.liveboxtv_ng.coordinator.LiveboxUpnp"


@pytest.fixture(autouse=True)
def _integration(enable_custom_integrations):
    """Charge custom_components/."""


def status(**changes):
    """Réponse à operation=10."""
    data = {
        "osdContext": "LIVE", "playedMediaType": "LIVE", "playedMediaState": "PLAY",
        "playedMediaId": "192", "macAddress": MAC, "friendlyName": "Salon",
        "activeStandbyState": "0",
    } | changes
    return {"result": {"responseCode": "0", "message": "ok", "data": data}}


DIRECTORY = {"channels": [
    {"idEPG": 4, "name": "FRANCE 2", "displayOrder": 2},
    {"idEPG": 192, "name": "TF1", "displayOrder": 1},
    {"idEPG": 999, "name": "SANS GRILLE", "displayOrder": 900},
]}


def grid():
    now = time.time()
    return [
        {"channelId": "4", "channelZappingNumber": 2, "externalId": "livetv_france2_ctv",
         "diffusionDate": now - 60, "duration": 3600, "title": "Film", "covers": []},
        {"channelId": "192", "channelZappingNumber": 1, "externalId": "livetv_tf1_ctv",
         "diffusionDate": now - 60, "duration": 3600, "title": "Journal",
         "covers": [{"url": "https://example.test/a.jpg"}]},
        {"channelId": "55", "channelZappingNumber": 55, "externalId": "livetv_nouvelle_ctv",
         "diffusionDate": now - 60, "duration": 3600, "title": "X"},
    ]


@pytest.fixture
def online(aioclient_mock):
    """Services Orange disponibles."""
    aioclient_mock.get(DIRECTORY_URL, json=DIRECTORY)
    aioclient_mock.get(GRID_URL, json=grid())


@pytest.fixture
def upnp():
    with patch(UPNP) as cls:
        client = cls.return_value
        client.async_get_state = AsyncMock(
            return_value=RendererState(15, False, "NO_MEDIA_PRESENT")
        )
        client.async_set_volume = AsyncMock()
        client.async_set_mute = AsyncMock()
        yield client


@pytest.fixture
def entry(hass):
    # "country" : clé laissée par les versions 0.x
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, title="Salon",
                            data={"host": HOST, "port": 8080, "name": "Salon", "country": "france"})
    entry.add_to_hass(hass)
    return entry


async def setup(hass, entry):
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


def calls(aioclient_mock, operation):
    queries = [call[1].query for call in aioclient_mock.mock_calls]
    return [query for query in queries if query.get("operation") == operation]
