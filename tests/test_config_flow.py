"""Assistant d'ajout."""
import pytest
from homeassistant.config_entries import SOURCE_DHCP, SOURCE_SSDP, SOURCE_USER
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.helpers.service_info.ssdp import SsdpServiceInfo

from custom_components.liveboxtv_ng.const import DOMAIN

from .conftest import API, HOST, MAC, status

NEW = "192.0.2.99"
NEW_API = API.replace(HOST, NEW)


@pytest.fixture(autouse=True)
def _env(online, upnp):
    """Aucun accès réseau réel."""


async def start(hass, source, data=None):
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": source}, data=data)


async def test_user(hass, aioclient_mock):
    result = await start(hass, SOURCE_USER)
    submit = hass.config_entries.flow.async_configure
    aioclient_mock.get(API, exc=TimeoutError)
    result = await submit(result["flow_id"], {"host": HOST, "port": 8080})
    assert result["errors"] == {"base": "cannot_connect"}
    aioclient_mock.clear_requests()
    aioclient_mock.get(API, json=status())
    result = await submit(result["flow_id"], {"host": f" {HOST} ", "port": 8080})
    assert result["type"] == "create_entry"
    assert result["data"] == {"host": HOST, "port": 8080, "name": "Salon"}
    assert result["result"].unique_id == MAC


async def test_ssdp(hass, aioclient_mock):
    aioclient_mock.get(API, json=status())
    info = SsdpServiceInfo(ssdp_usn="u", ssdp_st="s", upnp={}, ssdp_location=f"http://{HOST}:8080/x.xml")
    result = await start(hass, SOURCE_SSDP, info)
    assert result["step_id"] == "discovery_confirm"
    assert (await start(hass, SOURCE_SSDP, info))["reason"] == "already_in_progress"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] == "create_entry"


async def test_dhcp_follows_ip(hass, aioclient_mock, entry):
    aioclient_mock.get(NEW_API, json=status())
    info = DhcpServiceInfo(ip=NEW, hostname="", macaddress="209a7d000000")
    result = await start(hass, SOURCE_DHCP, info)
    assert result["reason"] == "already_configured"
    assert entry.data["host"] == NEW


@pytest.mark.parametrize(("mac", "reason", "host"), [
    (MAC, "reconfigure_successful", NEW), ("20:9A:7D:00:00:02", "wrong_device", HOST)])
async def test_reconfigure(hass, aioclient_mock, entry, mac, reason, host):
    aioclient_mock.get(NEW_API, json=status(macAddress=mac))
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"host": NEW, "port": 8080}
    )
    assert result["reason"] == reason
    assert entry.data["host"] == host
    await hass.async_block_till_done(wait_background_tasks=True)
