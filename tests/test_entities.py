"""Entités : état, commandes et pannes."""
import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.liveboxtv_ng.const import DOMAIN
from custom_components.liveboxtv_ng.diagnostics import async_get_config_entry_diagnostics
from custom_components.liveboxtv_ng.epg import DIRECTORY_URL, GRID_URL
from custom_components.liveboxtv_ng.upnp import LiveboxUpnpError

from .conftest import API, HOST, MAC, calls, grid, setup, status

TV = "media_player.salon"


async def call(hass, domain, service, **data):
    entity = data.pop("entity_id", TV)
    await hass.services.async_call(domain, service, {"entity_id": entity, **data}, blocking=True)


def remote_id(hass):
    return er.async_get(hass).async_get_entity_id("remote", DOMAIN, f"{MAC}_remote")


async def test_state(hass, aioclient_mock, online, upnp, entry):
    aioclient_mock.get(API, json=status())
    await setup(hass, entry)
    state = hass.states.get(TV)
    assert state.state == "playing"
    assert state.attributes["source"] == "TF1"
    assert state.attributes["source_list"] == ["TF1", "FRANCE 2", "NOUVELLE"]
    assert state.attributes["media_title"] == "TF1 — Journal"
    assert state.attributes["volume_level"] == 0.15
    assert state.attributes["osd_context"] == "LIVE"
    assert er.async_get(hass).async_get(TV).unique_id == MAC
    assert hass.states.get(remote_id(hass)).state == "on"


async def test_unreachable_then_back(hass, aioclient_mock, online, upnp, entry):
    aioclient_mock.get(API, exc=TimeoutError)
    await setup(hass, entry)
    assert hass.states.get(TV).state == "unavailable"
    aioclient_mock.clear_requests()
    aioclient_mock.get(API, json=status(activeStandbyState="1", playedMediaId="NA"))
    aioclient_mock.get(DIRECTORY_URL, exc=TimeoutError)
    aioclient_mock.get(GRID_URL, json=grid())
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)
    state = hass.states.get(TV)
    assert state.state == "off"
    assert state.attributes["source_list"] == ["TF1", "FRANCE2", "NOUVELLE"]


async def test_orange_and_upnp_down(hass, aioclient_mock, upnp, entry):
    aioclient_mock.get(API, json=status())
    aioclient_mock.get(DIRECTORY_URL, text="<html>")
    aioclient_mock.get(GRID_URL, status=503)
    upnp.async_get_state.side_effect = LiveboxUpnpError("x")
    await setup(hass, entry)
    assert hass.states.get(TV).state == "playing"
    count = aioclient_mock.call_count
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done(wait_background_tasks=True)
    assert aioclient_mock.call_count == count + 1  # pas de nouvel essai immédiat


async def test_two_boxes_share_epg(hass, aioclient_mock, online, upnp, entry):
    aioclient_mock.get(API, json=status())
    aioclient_mock.get(API.replace(HOST, "192.0.2.11"), json=status(friendlyName="Chambre"))
    MockConfigEntry(domain=DOMAIN, unique_id="b", data={"host": "192.0.2.11"}).add_to_hass(hass)
    await setup(hass, entry)
    assert sum(str(c[1]).startswith(GRID_URL) for c in aioclient_mock.mock_calls) == 1
    assert hass.states.get("media_player.chambre").attributes["source"] == "TF1"


async def test_power_rereads_state(hass, aioclient_mock, online, upnp, entry):
    aioclient_mock.get(API, json=status(activeStandbyState="1"))
    await setup(hass, entry)
    aioclient_mock.clear_requests()
    aioclient_mock.get(API, json=status())  # allumé entre-temps à la télécommande
    await call(hass, "media_player", "turn_on")
    assert not calls(aioclient_mock, "01")
    await call(hass, "media_player", "turn_off")
    assert calls(aioclient_mock, "01")[0]["key"] == "116"


async def test_commands(hass, aioclient_mock, online, upnp, entry):
    aioclient_mock.get(API, json=status())
    await setup(hass, entry)
    await call(hass, "media_player", "select_source", source="france 2")
    assert calls(aioclient_mock, "09")[0]["epg_id"] == "*********4"
    with pytest.raises(ServiceValidationError):
        await call(hass, "media_player", "select_source", source="ZZZ")
    await call(hass, "media_player", "volume_set", volume_level=0.29)
    upnp.async_set_volume.assert_awaited_with(29)
    upnp.async_set_mute.side_effect = LiveboxUpnpError("x")
    with pytest.raises(HomeAssistantError):
        await call(hass, "media_player", "volume_mute", is_volume_muted=True)
    remote = remote_id(hass)
    with pytest.raises(ServiceValidationError):
        await call(hass, "remote", "send_command", entity_id=remote, command=["OK", "NOPE"])
    assert not calls(aioclient_mock, "01")
    await call(hass, "remote", "send_command", entity_id=remote, command=["1", "vol+"],
               num_repeats=2, delay_secs=0)
    assert [c["key"] for c in calls(aioclient_mock, "01")] == ["513", "115", "513", "115"]


async def test_command_failure_and_diagnostics(hass, aioclient_mock, online, upnp, entry):
    aioclient_mock.get(API, json=status())
    await setup(hass, entry)
    diag = str(await async_get_config_entry_diagnostics(hass, entry))
    assert HOST not in diag and MAC not in diag and "Salon" not in diag
    aioclient_mock.clear_requests()
    aioclient_mock.get(API, json=["inattendu"])
    with pytest.raises(HomeAssistantError):
        await call(hass, "media_player", "media_next_track")
    assert await hass.config_entries.async_unload(entry.entry_id)
