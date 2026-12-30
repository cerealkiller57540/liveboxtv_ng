"""Ajout d'un décodeur : saisie manuelle ou découverte SSDP / DHCP.

L'identité d'un décodeur est l'adresse MAC donnée par son API. Quand son adresse IP
change, l'annonce SSDP ou le nouveau bail DHCP relance la découverte, qui met à jour
l'entrée existante. La MAC du bail diffère de celle de l'API : le décodeur est donc
toujours interrogé.
"""
from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.helpers.service_info.ssdp import SsdpServiceInfo

from .api import LiveboxApiError, LiveboxTvApi
from .const import DEFAULT_NAME, DEFAULT_PORT, DOMAIN

ADDRESS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): vol.All(cv.string, vol.Strip),
        vol.Required(CONF_PORT, default=DEFAULT_PORT): cv.port,
    }
)
USER_SCHEMA = ADDRESS_SCHEMA.extend({vol.Optional(CONF_NAME): cv.string})


class LiveboxConfigFlow(ConfigFlow, domain=DOMAIN):
    """Assistant d'ajout d'un décodeur."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovered: dict[str, Any] = {}

    async def _async_probe(self, host: str, port: int) -> tuple[str | None, str]:
        """Adresse MAC et nom annoncés par le décodeur."""
        api = LiveboxTvApi(async_get_clientsession(self.hass), host, port)
        info = await api.async_get_information()
        mac = info.get("macAddress")
        return (None if mac == "NA" else mac or None), info.get("friendlyName") or DEFAULT_NAME

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ajout manuel par adresse IP."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host, port = user_input[CONF_HOST], user_input[CONF_PORT]
            try:
                mac, name = await self._async_probe(host, port)
            except LiveboxApiError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(
                    mac or f"{host}:{port}", raise_on_progress=False
                )
                self._abort_if_unique_id_configured(
                    updates={CONF_HOST: host, CONF_PORT: port}
                )
                name = user_input.get(CONF_NAME) or name
                return self.async_create_entry(
                    title=name,
                    data={CONF_HOST: host, CONF_PORT: port, CONF_NAME: name},
                )
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Changement d'adresse d'un décodeur déjà ajouté."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                mac, _ = await self._async_probe(
                    user_input[CONF_HOST], user_input[CONF_PORT]
                )
            except LiveboxApiError:
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(mac or entry.unique_id)
                self._abort_if_unique_id_mismatch(reason="wrong_device")
                return self.async_update_reload_and_abort(entry, data_updates=user_input)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                ADDRESS_SCHEMA, user_input or entry.data
            ),
            errors=errors,
        )

    async def async_step_ssdp(self, discovery_info: SsdpServiceInfo) -> ConfigFlowResult:
        """Annonce SSDP d'un décodeur."""
        return await self._async_discovered(
            urlparse(discovery_info.ssdp_location or "").hostname
        )

    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> ConfigFlowResult:
        """Bail DHCP accordé à un décodeur."""
        return await self._async_discovered(discovery_info.ip)

    async def _async_discovered(self, host: str | None) -> ConfigFlowResult:
        """Identifie le décodeur, puis met à jour son entrée ou propose l'ajout."""
        if not host:
            return self.async_abort(reason="cannot_connect")
        try:
            mac, name = await self._async_probe(host, DEFAULT_PORT)
        except LiveboxApiError:
            return self.async_abort(reason="cannot_connect")
        await self.async_set_unique_id(mac or f"{host}:{DEFAULT_PORT}")
        self._abort_if_unique_id_configured(updates={CONF_HOST: host})

        self._discovered = {CONF_HOST: host, CONF_PORT: DEFAULT_PORT, CONF_NAME: name}
        self.context["title_placeholders"] = {"name": f"{name} ({host})"}
        return await self.async_step_discovery_confirm()

    async def async_step_discovery_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirmation de l'ajout d'un décodeur découvert."""
        if user_input is not None:
            return self.async_create_entry(
                title=self._discovered[CONF_NAME], data=self._discovered
            )
        self._set_confirm_only()
        return self.async_show_form(
            step_id="discovery_confirm",
            description_placeholders={
                "name": self._discovered[CONF_NAME],
                "host": self._discovered[CONF_HOST],
            },
        )
