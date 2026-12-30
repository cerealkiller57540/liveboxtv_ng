"""Client du MediaRenderer."""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from async_upnp_client.exceptions import UpnpConnectionError

from custom_components.liveboxtv_ng.upnp import LiveboxUpnp, LiveboxUpnpError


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
