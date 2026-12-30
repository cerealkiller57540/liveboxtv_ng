"""Client du MediaRenderer."""
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from async_upnp_client.exceptions import UpnpConnectionError

from custom_components.liveboxtv_ng.upnp import LiveboxUpnp, LiveboxUpnpError


@pytest.fixture(autouse=True)
def _no_delay():
    with patch("custom_components.liveboxtv_ng.upnp.REFRESH_DELAY", 0):
        yield


async def test_reconnects_after_error():
    device = MagicMock()
    action = device.service.return_value.action.return_value
    action.async_call = AsyncMock(return_value={"CurrentVolume": 15, "CurrentMute": True,
                                                "CurrentTransportState": "PLAYING"})
    with patch("custom_components.liveboxtv_ng.upnp.UpnpFactory") as factory:
        create = factory.return_value.async_create_device = AsyncMock(return_value=device)
        client = LiveboxUpnp(MagicMock(), "192.0.2.10", 42300)
        state = await client.async_get_state()
        assert (state.volume, state.muted, state.transport_state) == (15, True, "PLAYING")
        assert create.await_count == 1
        action.async_call.side_effect = UpnpConnectionError("coupé")
        with pytest.raises(LiveboxUpnpError):
            await client.async_set_volume(20)
        action.async_call.side_effect = None
        await client.async_set_mute(False)
        assert create.await_count == 2


@pytest.mark.parametrize("muted", [True, False])
async def test_refreshes_volume_before_reading(muted):
    """Le volume n'est à jour qu'après une écriture de la sourdine, à valeur identique."""
    calls = []
    volume = {"CurrentVolume": 15}

    async def call(service, action, **args):
        calls.append(action)
        if action == "GetMute":
            return {"CurrentMute": muted}
        if action == "SetMute":
            assert args["DesiredMute"] is muted
            volume["CurrentVolume"] = 81
        return dict(volume)

    client = LiveboxUpnp(MagicMock(), "192.0.2.10", 42300)
    with patch.object(client, "_call", side_effect=call):
        state = await client.async_get_state()
    assert calls == ["GetMute", "SetMute", "GetVolume", "GetTransportInfo"]
    assert (state.volume, state.muted) == (81, muted)


async def test_refresh_keeps_concurrent_mute():
    """Une sourdine demandée pendant le rafraîchissement n'est pas annulée."""
    device = {"mute": False}
    reading = asyncio.Event()

    async def call(service, action, **args):
        if action == "GetMute":
            value = device["mute"]
            reading.set()
            await asyncio.sleep(0.01)
            return {"CurrentMute": value}
        if action == "SetMute":
            device["mute"] = args["DesiredMute"]
        return {}

    client = LiveboxUpnp(MagicMock(), "192.0.2.10", 42300)
    with patch.object(client, "_call", side_effect=call):
        refresh = asyncio.create_task(client.async_get_state())
        await reading.wait()
        await client.async_set_mute(True)
        await refresh
    assert device["mute"] is True
