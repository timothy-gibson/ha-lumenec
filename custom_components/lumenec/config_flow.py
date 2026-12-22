"""Config flow for Lumenec: zeroconf discovery, manual host entry and reauth."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_API_KEY, CONF_HOST, CONF_PORT
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .api import LumenecAuthError, LumenecClient, LumenecError
from .const import DEFAULT_PORT, DOMAIN

_LOGGER = logging.getLogger(__name__)

KEY_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _clean_host(value: str) -> str:
    """Accept a pasted URL such as http://kitchen.local/ as well as a bare host."""
    host = value.strip()
    if "://" in host:
        host = host.split("://", 1)[1]
    return host.split("/", 1)[0]


def _clean_key(value: str | None) -> str | None:
    return (value or "").strip() or None


class LumenecConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Lumenec."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize."""
        self._host: str | None = None
        self._port: int = DEFAULT_PORT
        self._name: str | None = None
        self._needs_key = False

    async def _fetch_info(self, host: str, port: int, api_key: str | None) -> dict[str, Any]:
        client = LumenecClient(async_get_clientsession(self.hass), host, port, api_key)
        return await client.get_info()

    def _entry_data(self, api_key: str | None) -> dict[str, Any]:
        data: dict[str, Any] = {CONF_HOST: self._host, CONF_PORT: self._port}
        if api_key:
            data[CONF_API_KEY] = api_key
        return data

    # ---------------------------------------------------------------- manual

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Add a device by host name / IP."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self._host = _clean_host(user_input[CONF_HOST])
            self._port = user_input.get(CONF_PORT, DEFAULT_PORT)
            api_key = _clean_key(user_input.get(CONF_API_KEY))
            try:
                info = await self._fetch_info(self._host, self._port, api_key)
            except LumenecAuthError:
                errors["base"] = "invalid_auth" if api_key else "api_key_required"
            except LumenecError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(info["id"])
                self._abort_if_unique_id_configured(updates={CONF_HOST: self._host, CONF_PORT: self._port})
                return self.async_create_entry(title=info.get("name") or self._host, data=self._entry_data(api_key))

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=self._host or vol.UNDEFINED): str,
                vol.Optional(CONF_PORT, default=DEFAULT_PORT): vol.All(int, vol.Range(min=1, max=65535)),
                vol.Optional(CONF_API_KEY): KEY_SELECTOR,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    # ---------------------------------------------------------------- zeroconf

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        """Handle a device announcing _lumenec._tcp."""
        device_id = discovery_info.properties.get("id")
        if not device_id:
            return self.async_abort(reason="invalid_discovery")
        self._host = discovery_info.host
        self._port = discovery_info.port or DEFAULT_PORT
        self._name = discovery_info.properties.get("name") or discovery_info.hostname.removesuffix(".local.")

        await self.async_set_unique_id(device_id)
        self._abort_if_unique_id_configured(updates={CONF_HOST: self._host, CONF_PORT: self._port})

        try:
            info = await self._fetch_info(self._host, self._port, None)
        except LumenecAuthError:
            self._needs_key = True
        except LumenecError:
            return self.async_abort(reason="cannot_connect")
        else:
            self._name = info.get("name") or self._name

        self.context["title_placeholders"] = {"name": self._name}
        return await self.async_step_zeroconf_confirm()

    async def async_step_zeroconf_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Confirm a discovered device (asking for the API key if it has one)."""
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = _clean_key(user_input.get(CONF_API_KEY))
            if self._needs_key:
                try:
                    await self._fetch_info(self._host, self._port, api_key)
                except LumenecAuthError:
                    errors["base"] = "invalid_auth"
                except LumenecError:
                    errors["base"] = "cannot_connect"
            if not errors:
                return self.async_create_entry(title=self._name or self._host, data=self._entry_data(api_key))

        schema = vol.Schema({vol.Required(CONF_API_KEY): KEY_SELECTOR}) if self._needs_key else vol.Schema({})
        return self.async_show_form(
            step_id="zeroconf_confirm",
            data_schema=schema,
            errors=errors,
            description_placeholders={"name": self._name or "", "host": self._host or ""},
        )

    # ---------------------------------------------------------------- reauth

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The stored API key stopped working (e.g. a new key was generated on the device)."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the new API key."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            api_key = _clean_key(user_input.get(CONF_API_KEY))
            try:
                await self._fetch_info(entry.data[CONF_HOST], entry.data.get(CONF_PORT, DEFAULT_PORT), api_key)
            except LumenecAuthError:
                errors["base"] = "invalid_auth"
            except LumenecError:
                errors["base"] = "cannot_connect"
            else:
                data = {k: v for k, v in entry.data.items() if k != CONF_API_KEY}
                if api_key:
                    data[CONF_API_KEY] = api_key
                return self.async_update_reload_and_abort(entry, data=data)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_API_KEY): KEY_SELECTOR}),
            errors=errors,
            description_placeholders={"name": entry.title},
        )
