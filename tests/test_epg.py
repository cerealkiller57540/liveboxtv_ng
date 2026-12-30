"""Services en ligne d'Orange."""
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from custom_components.liveboxtv_ng import epg


async def test_user_agent_accepted_by_orange(hass, aioclient_mock) -> None:
    """Le serveur coupe la connexion quand l'en-tête contient "aiohttp"."""
    aioclient_mock.get(epg.DIRECTORY_URL, json={"channels": []})
    aioclient_mock.get(epg.GRID_URL, json=[])
    await epg.OrangeEpg(async_get_clientsession(hass)).async_refresh()
    agents = [call[3]["User-Agent"] for call in aioclient_mock.mock_calls]
    assert len(agents) == 2
    assert not any("aiohttp" in agent.lower() for agent in agents)


async def test_failure_logged_once(hass, aioclient_mock, caplog, monkeypatch) -> None:
    """Une panne qui dure ne remplit pas le journal."""
    monkeypatch.setattr(epg, "RETRY_DELAY", 0)
    aioclient_mock.get(epg.DIRECTORY_URL, status=500)
    aioclient_mock.get(epg.GRID_URL, status=500)
    source = epg.OrangeEpg(async_get_clientsession(hass))
    await source.async_refresh()
    await source.async_refresh()
    assert aioclient_mock.call_count == 4
    warnings = [rec for rec in caplog.records if rec.levelname == "WARNING"]
    assert len(warnings) == 2
