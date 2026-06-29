"""Config flow for Hoxter HOS A / ABRA."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.components import bluetooth
from homeassistant.components.bluetooth import BluetoothServiceInfoBleak
from homeassistant.const import CONF_ADDRESS, CONF_NAME
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult

from .const import DEFAULT_SCAN_INTERVAL, DOMAIN, NAME, SERVICE_UUID

_LOGGER = logging.getLogger(__name__)


def _is_hoxter_service_info(service_info: BluetoothServiceInfoBleak) -> bool:
    """Return true if a Bluetooth discovery looks like ABRACU."""
    name = service_info.name or getattr(service_info, "local_name", None) or ""
    service_uuids = [uuid.lower() for uuid in service_info.service_uuids]
    return "ABRACU" in name.upper() or SERVICE_UUID in service_uuids


class HoxterHosConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Hoxter HOS A / ABRA."""

    VERSION = 1

    _discovery_info: BluetoothServiceInfoBleak | None = None

    async def async_step_bluetooth(self, discovery_info: BluetoothServiceInfoBleak) -> FlowResult:
        """Handle Bluetooth discovery."""
        if not _is_hoxter_service_info(discovery_info):
            return self.async_abort(reason="not_hoxter")

        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()

        self._discovery_info = discovery_info
        self.context["title_placeholders"] = {
            "name": discovery_info.name or getattr(discovery_info, "local_name", None) or NAME,
        }
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Confirm Bluetooth discovery."""
        assert self._discovery_info is not None

        if user_input is not None:
            title = self._discovery_info.name or getattr(self._discovery_info, "local_name", None) or NAME
            return self.async_create_entry(
                title=title,
                data={
                    CONF_ADDRESS: self._discovery_info.address,
                    CONF_NAME: title,
                },
            )

        self._set_confirm_only()
        return self.async_show_form(
            step_id="bluetooth_confirm",
            description_placeholders={
                "name": self._discovery_info.name or getattr(self._discovery_info, "local_name", None) or NAME,
                "address": self._discovery_info.address,
            },
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Handle manual setup from the UI."""
        errors: dict[str, str] = {}

        discovered = {
            info.address: f"{info.name or getattr(info, 'local_name', None) or 'ABRACU'} ({info.address})"
            for info in bluetooth.async_discovered_service_info(self.hass, connectable=True)
            if _is_hoxter_service_info(info)
        }

        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            name = user_input.get(CONF_NAME) or discovered.get(address) or NAME
            await self.async_set_unique_id(address)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=name,
                data={CONF_ADDRESS: address, CONF_NAME: name},
            )

        if discovered:
            schema = vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): vol.In(discovered),
                    vol.Optional(CONF_NAME, default=NAME): str,
                }
            )
        else:
            schema = vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): str,
                    vol.Optional(CONF_NAME, default=NAME): str,
                }
            )
            errors["base"] = "no_devices_found"

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: config_entries.ConfigEntry) -> HoxterHosOptionsFlow:
        """Return the options flow."""
        return HoxterHosOptionsFlow(config_entry)


class HoxterHosOptionsFlow(config_entries.OptionsFlow):
    """Handle options for Hoxter HOS A / ABRA."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self.config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Manage options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_interval = self.config_entry.options.get("scan_interval", DEFAULT_SCAN_INTERVAL)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required("scan_interval", default=current_interval): vol.All(
                        vol.Coerce(int), vol.Range(min=10, max=300)
                    ),
                }
            ),
        )
