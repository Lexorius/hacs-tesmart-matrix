"""TESmart HDMI Matrix – Steuerung per RS232 oder TCP aus Home Assistant."""
from __future__ import annotations

import logging

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import (
    ConfigEntryNotReady,
    HomeAssistantError,
    ServiceValidationError,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.typing import ConfigType

from .const import (
    ATTR_COMMAND,
    ATTR_DEVICE_ID,
    ATTR_ENABLED,
    ATTR_INPUT,
    ATTR_OUTPUT,
    ATTR_PRESET,
    CONF_BAUDRATE,
    CONF_HOST,
    CONF_INPUT_COUNT,
    CONF_OUTPUT_COUNT,
    CONF_PORT,
    CONF_SERIAL_PORT,
    DEFAULT_BAUDRATE,
    DEFAULT_INPUT_COUNT,
    DEFAULT_OUTPUT_COUNT,
    DOMAIN,
    SERVICE_LOAD_PRESET,
    SERVICE_MIRROR,
    SERVICE_QUAD,
    SERVICE_REFRESH,
    SERVICE_SAVE_PRESET,
    SERVICE_SEND_RAW,
    SERVICE_SET_BUZZER,
    SERVICE_SWITCH,
    SERVICE_SWITCH_ALL,
)
from .coordinator import TesmartConfigEntry, TesmartCoordinator
from .frontend import async_register_card
from .matrix import TesmartConnectionError, TesmartError, TesmartMatrix, build_url
from .protocol import QUAD

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SELECT, Platform.BUTTON]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_DEVICE = {vol.Optional(ATTR_DEVICE_ID): cv.string}

SCHEMA_SWITCH = vol.Schema(
    {
        **_DEVICE,
        vol.Required(ATTR_INPUT): vol.Any(cv.positive_int, cv.string),
        vol.Required(ATTR_OUTPUT): vol.Any(cv.positive_int, cv.string),
    }
)
SCHEMA_SWITCH_ALL = vol.Schema({**_DEVICE, vol.Required(ATTR_INPUT): vol.Any(cv.positive_int, cv.string)})
SCHEMA_DEVICE_ONLY = vol.Schema(_DEVICE)
SCHEMA_QUAD = vol.Schema({**_DEVICE, vol.Optional(ATTR_OUTPUT): vol.Any(cv.positive_int, cv.string)})
SCHEMA_PRESET = vol.Schema({**_DEVICE, vol.Required(ATTR_PRESET): vol.All(cv.positive_int, vol.Range(1, 8))})
SCHEMA_BUZZER = vol.Schema({**_DEVICE, vol.Required(ATTR_ENABLED): cv.boolean})
SCHEMA_RAW = vol.Schema({**_DEVICE, vol.Required(ATTR_COMMAND): cv.string})


def _coordinator_for_call(hass: HomeAssistant, call: ServiceCall) -> TesmartCoordinator:
    """Koordinator anhand von device_id finden (oder den einzigen Eintrag nehmen)."""
    entries: list[TesmartConfigEntry] = [
        e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED
    ]
    device_id = call.data.get(ATTR_DEVICE_ID)
    if device_id:
        device = dr.async_get(hass).async_get(device_id)
        if device is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="device_not_found"
            )
        for entry in entries:
            if entry.entry_id in device.config_entries:
                return entry.runtime_data
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="device_not_found")
    if len(entries) == 1:
        return entries[0].runtime_data
    raise ServiceValidationError(translation_domain=DOMAIN, translation_key="device_required")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Services registrieren (einmalig, unabhängig von Config-Entries)."""

    async def _run(call: ServiceCall, action) -> None:
        coordinator = _coordinator_for_call(hass, call)
        try:
            await action(coordinator)
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        except TesmartError as err:
            raise HomeAssistantError(str(err)) from err

    async def handle_switch(call: ServiceCall) -> None:
        async def action(c: TesmartCoordinator) -> None:
            await c.async_switch(c.resolve_input(call.data[ATTR_INPUT]), c.resolve_output(call.data[ATTR_OUTPUT]))

        await _run(call, action)

    async def handle_switch_all(call: ServiceCall) -> None:
        async def action(c: TesmartCoordinator) -> None:
            await c.async_switch_all(c.resolve_input(call.data[ATTR_INPUT]))

        await _run(call, action)

    async def handle_mirror(call: ServiceCall) -> None:
        await _run(call, lambda c: c.async_mirror())

    async def handle_quad(call: ServiceCall) -> None:
        async def action(c: TesmartCoordinator) -> None:
            if ATTR_OUTPUT in call.data:
                await c.async_switch(QUAD, c.resolve_output(call.data[ATTR_OUTPUT]))
            else:
                await c.async_switch_all(QUAD)

        await _run(call, action)

    async def handle_save_preset(call: ServiceCall) -> None:
        await _run(call, lambda c: c.matrix.save_preset(int(call.data[ATTR_PRESET])))

    async def handle_load_preset(call: ServiceCall) -> None:
        async def action(c: TesmartCoordinator) -> None:
            await c.matrix.load_preset(int(call.data[ATTR_PRESET]))
            await c.async_request_refresh()

        await _run(call, action)

    async def handle_set_buzzer(call: ServiceCall) -> None:
        await _run(call, lambda c: c.matrix.set_buzzer(bool(call.data[ATTR_ENABLED])))

    async def handle_send_raw(call: ServiceCall) -> None:
        async def action(c: TesmartCoordinator) -> None:
            await c.matrix.send_raw(str(call.data[ATTR_COMMAND]))
            await c.async_request_refresh()

        await _run(call, action)

    async def handle_refresh(call: ServiceCall) -> None:
        await _run(call, lambda c: c.async_request_refresh())

    for name, handler, schema in (
        (SERVICE_SWITCH, handle_switch, SCHEMA_SWITCH),
        (SERVICE_SWITCH_ALL, handle_switch_all, SCHEMA_SWITCH_ALL),
        (SERVICE_MIRROR, handle_mirror, SCHEMA_DEVICE_ONLY),
        (SERVICE_QUAD, handle_quad, SCHEMA_QUAD),
        (SERVICE_SAVE_PRESET, handle_save_preset, SCHEMA_PRESET),
        (SERVICE_LOAD_PRESET, handle_load_preset, SCHEMA_PRESET),
        (SERVICE_SET_BUZZER, handle_set_buzzer, SCHEMA_BUZZER),
        (SERVICE_SEND_RAW, handle_send_raw, SCHEMA_RAW),
        (SERVICE_REFRESH, handle_refresh, SCHEMA_DEVICE_ONLY),
    ):
        if not hass.services.has_service(DOMAIN, name):
            hass.services.async_register(DOMAIN, name, handler, schema=schema)
    await async_register_card(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: TesmartConfigEntry) -> bool:
    """Matrix verbinden, Koordinator starten, Plattformen laden."""
    data = entry.data
    url = build_url(data.get(CONF_SERIAL_PORT), data.get(CONF_HOST), data.get(CONF_PORT))
    matrix = TesmartMatrix(
        url,
        baudrate=int(data.get(CONF_BAUDRATE, DEFAULT_BAUDRATE)),
        inputs=int(data.get(CONF_INPUT_COUNT, DEFAULT_INPUT_COUNT)),
        outputs=int(data.get(CONF_OUTPUT_COUNT, DEFAULT_OUTPUT_COUNT)),
    )
    try:
        await matrix.connect()
    except TesmartConnectionError as err:
        raise ConfigEntryNotReady(f"Cannot connect to TESmart matrix at {matrix.display_url}: {err}") from err

    coordinator = TesmartCoordinator(hass, entry, matrix)
    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryNotReady:
        await matrix.disconnect()
        raise

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Optionen geändert → Eintrag neu laden (Namen, Buttons, Intervall)."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: TesmartConfigEntry) -> bool:
    """Plattformen entladen und Verbindung trennen."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        await entry.runtime_data.async_shutdown()
    return unload_ok
