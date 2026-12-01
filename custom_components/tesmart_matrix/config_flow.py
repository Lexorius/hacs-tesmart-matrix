"""Config-Flow für die TESmart-HDMI-Matrix."""
from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)

from .const import (
    CONF_ALL_BUTTONS,
    CONF_BAUDRATE,
    CONF_CONNECTION_TYPE,
    CONF_HOST,
    CONF_INPUT_COUNT,
    CONF_INPUT_NAMES,
    CONF_MODEL,
    CONF_MULTIVIEWER,
    CONF_OUTPUT_COUNT,
    CONF_OUTPUT_NAMES,
    CONF_PORT,
    CONF_QUAD_NAME,
    CONF_ROUTE_BUTTONS,
    CONF_SCAN_INTERVAL,
    CONF_SERIAL_PORT,
    CONNECTION_SERIAL,
    CONNECTION_TCP,
    DEFAULT_BAUDRATE,
    DEFAULT_INPUT_COUNT,
    DEFAULT_MODEL,
    DEFAULT_OUTPUT_COUNT,
    DEFAULT_QUAD_NAME,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TCP_PORT,
    DOMAIN,
    INPUT_NAME_KEY,
    MAX_PORTS,
    MIN_SCAN_INTERVAL,
    OUTPUT_NAME_KEY,
)
from .matrix import (
    TesmartConnectionError,
    TesmartMatrix,
    TesmartTimeoutError,
    build_url,
)

_LOGGER = logging.getLogger(__name__)

DEFAULT_TITLE = "TESmart HDMI Matrix"

_PORT_COUNT = NumberSelector(
    NumberSelectorConfig(min=1, max=MAX_PORTS, step=1, mode=NumberSelectorMode.BOX)
)

GEOMETRY_SCHEMA = {
    vol.Required(CONF_INPUT_COUNT, default=DEFAULT_INPUT_COUNT): _PORT_COUNT,
    vol.Required(CONF_OUTPUT_COUNT, default=DEFAULT_OUTPUT_COUNT): _PORT_COUNT,
    vol.Required(CONF_MULTIVIEWER, default=True): BooleanSelector(),
    vol.Optional(CONF_MODEL, default=DEFAULT_MODEL): TextSelector(TextSelectorConfig()),
}


def _list_serial_ports() -> list[tuple[str, str]]:
    """Verfügbare serielle Ports ermitteln (blockierend, im Executor aufrufen)."""
    ports: list[tuple[str, str]] = []
    try:
        from serial.tools import list_ports

        for info in list_ports.comports(include_links=True):
            label = info.device
            if info.description and info.description != "n/a":
                label = f"{info.device} – {info.description}"
            ports.append((info.device, label))
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Serial port listing failed: %s", err)
    return ports


async def _async_test_connection(hass: HomeAssistant, data: dict[str, Any]) -> str | None:
    """Verbindung testen; gibt Fehlerschlüssel oder None (ok) zurück."""
    url = build_url(data.get(CONF_SERIAL_PORT), data.get(CONF_HOST), data.get(CONF_PORT))
    matrix = TesmartMatrix(
        url,
        baudrate=int(data.get(CONF_BAUDRATE, DEFAULT_BAUDRATE)),
        inputs=int(data[CONF_INPUT_COUNT]),
        outputs=int(data[CONF_OUTPUT_COUNT]),
    )
    try:
        await matrix.connect()
        await matrix.query_status()
    except TesmartConnectionError as err:
        _LOGGER.warning("TESmart connection test failed for %s: %s", url, err)
        return "cannot_connect"
    except TesmartTimeoutError:
        _LOGGER.warning("TESmart matrix at %s did not answer status request", url)
        return "no_response"
    finally:
        await matrix.disconnect()
    return None


def _names_schema(
    input_count: int,
    output_count: int,
    input_names: dict[str, str] | None = None,
    output_names: dict[str, str] | None = None,
) -> dict:
    """Formularfelder für die Namen aller Ein- und Ausgänge."""
    input_names = input_names or {}
    output_names = output_names or {}
    schema: dict = {}
    for i in range(1, input_count + 1):
        schema[vol.Required(INPUT_NAME_KEY.format(index=i), default=input_names.get(str(i), f"Input {i}"))] = (
            TextSelector(TextSelectorConfig())
        )
    for o in range(1, output_count + 1):
        schema[vol.Required(OUTPUT_NAME_KEY.format(index=o), default=output_names.get(str(o), f"Output {o}"))] = (
            TextSelector(TextSelectorConfig())
        )
    return schema


def _collect_names(
    user_input: dict[str, Any], input_count: int, output_count: int
) -> tuple[dict[str, str], dict[str, str], str | None]:
    """Namen aus dem Formular einsammeln; Fehlerschlüssel bei Duplikaten/Leerwerten."""
    inputs = {str(i): str(user_input.get(INPUT_NAME_KEY.format(index=i), "")).strip() for i in range(1, input_count + 1)}
    outputs = {
        str(o): str(user_input.get(OUTPUT_NAME_KEY.format(index=o), "")).strip() for o in range(1, output_count + 1)
    }
    if any(not v for v in inputs.values()) or any(not v for v in outputs.values()):
        return inputs, outputs, "name_empty"
    if len({v.lower() for v in inputs.values()}) != len(inputs):
        return inputs, outputs, "input_names_not_unique"
    if len({v.lower() for v in outputs.values()}) != len(outputs):
        return inputs, outputs, "output_names_not_unique"
    return inputs, outputs, None


class TesmartConfigFlow(ConfigFlow, domain=DOMAIN):
    """Einrichtung: Verbindungsart → Verbindung/Geometrie → Namen."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Schritt 1: Verbindungsart wählen."""
        if user_input is not None:
            if user_input[CONF_CONNECTION_TYPE] == CONNECTION_TCP:
                return await self.async_step_tcp()
            return await self.async_step_serial()

        schema = vol.Schema(
            {
                vol.Required(CONF_CONNECTION_TYPE, default=CONNECTION_SERIAL): SelectSelector(
                    SelectSelectorConfig(
                        options=[CONNECTION_SERIAL, CONNECTION_TCP],
                        mode=SelectSelectorMode.LIST,
                        translation_key=CONF_CONNECTION_TYPE,
                    )
                )
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    async def async_step_serial(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Schritt 2a: Serieller Port + Geometrie."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {
                CONF_CONNECTION_TYPE: CONNECTION_SERIAL,
                CONF_SERIAL_PORT: str(user_input[CONF_SERIAL_PORT]).strip(),
                CONF_BAUDRATE: int(user_input[CONF_BAUDRATE]),
                CONF_INPUT_COUNT: int(user_input[CONF_INPUT_COUNT]),
                CONF_OUTPUT_COUNT: int(user_input[CONF_OUTPUT_COUNT]),
                CONF_MULTIVIEWER: bool(user_input[CONF_MULTIVIEWER]),
                CONF_MODEL: str(user_input.get(CONF_MODEL) or DEFAULT_MODEL).strip(),
            }
            await self.async_set_unique_id(f"serial:{data[CONF_SERIAL_PORT]}")
            self._abort_if_unique_id_configured()
            error = await _async_test_connection(self.hass, data)
            if error:
                errors["base"] = error
            else:
                self._data = data
                return await self.async_step_names()

        ports = await self.hass.async_add_executor_job(_list_serial_ports)
        options = [SelectOptionDict(value=dev, label=label) for dev, label in ports]
        default_port = user_input.get(CONF_SERIAL_PORT) if user_input else (ports[0][0] if ports else "/dev/ttyUSB0")
        schema = vol.Schema(
            {
                vol.Required(CONF_SERIAL_PORT, default=default_port): SelectSelector(
                    SelectSelectorConfig(options=options, custom_value=True, mode=SelectSelectorMode.DROPDOWN)
                ),
                vol.Required(CONF_BAUDRATE, default=DEFAULT_BAUDRATE): NumberSelector(
                    NumberSelectorConfig(min=1200, max=115200, step=1, mode=NumberSelectorMode.BOX)
                ),
                **GEOMETRY_SCHEMA,
            }
        )
        return self.async_show_form(
            step_id="serial",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    async def async_step_tcp(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Schritt 2b: TCP-Verbindung (LAN-Port der Matrix oder ser2net) + Geometrie."""
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {
                CONF_CONNECTION_TYPE: CONNECTION_TCP,
                CONF_HOST: str(user_input[CONF_HOST]).strip(),
                CONF_PORT: int(user_input[CONF_PORT]),
                CONF_INPUT_COUNT: int(user_input[CONF_INPUT_COUNT]),
                CONF_OUTPUT_COUNT: int(user_input[CONF_OUTPUT_COUNT]),
                CONF_MULTIVIEWER: bool(user_input[CONF_MULTIVIEWER]),
                CONF_MODEL: str(user_input.get(CONF_MODEL) or DEFAULT_MODEL).strip(),
            }
            await self.async_set_unique_id(f"tcp:{data[CONF_HOST]}:{data[CONF_PORT]}")
            self._abort_if_unique_id_configured()
            error = await _async_test_connection(self.hass, data)
            if error:
                errors["base"] = error
            else:
                self._data = data
                return await self.async_step_names()

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): TextSelector(TextSelectorConfig()),
                vol.Required(CONF_PORT, default=DEFAULT_TCP_PORT): NumberSelector(
                    NumberSelectorConfig(min=1, max=65535, step=1, mode=NumberSelectorMode.BOX)
                ),
                **GEOMETRY_SCHEMA,
            }
        )
        return self.async_show_form(
            step_id="tcp",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    async def async_step_names(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Schritt 3: Namen der Ein- und Ausgänge (z. B. 'Besprechungsraum' → 'TV 1')."""
        errors: dict[str, str] = {}
        input_count = int(self._data[CONF_INPUT_COUNT])
        output_count = int(self._data[CONF_OUTPUT_COUNT])

        if user_input is not None:
            inputs, outputs, error = _collect_names(user_input, input_count, output_count)
            if error:
                errors["base"] = error
            else:
                options = {
                    CONF_INPUT_NAMES: inputs,
                    CONF_OUTPUT_NAMES: outputs,
                    CONF_QUAD_NAME: str(user_input.get(CONF_QUAD_NAME) or DEFAULT_QUAD_NAME).strip(),
                    CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
                    CONF_ROUTE_BUTTONS: True,
                    CONF_ALL_BUTTONS: True,
                    CONF_MULTIVIEWER: self._data[CONF_MULTIVIEWER],
                }
                return self.async_create_entry(title=DEFAULT_TITLE, data=self._data, options=options)

        schema_dict = _names_schema(input_count, output_count)
        if self._data.get(CONF_MULTIVIEWER):
            schema_dict[vol.Required(CONF_QUAD_NAME, default=DEFAULT_QUAD_NAME)] = TextSelector(TextSelectorConfig())
        schema = vol.Schema(schema_dict)
        return self.async_show_form(
            step_id="names",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Options-Flow bereitstellen."""
        return TesmartOptionsFlow()


class TesmartOptionsFlow(OptionsFlow):
    """Optionen: Namen, Quad-Name, Abfrageintervall, Button-Erzeugung."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Einziger Schritt."""
        errors: dict[str, str] = {}
        entry = self.config_entry
        input_count = int(entry.data.get(CONF_INPUT_COUNT, DEFAULT_INPUT_COUNT))
        output_count = int(entry.data.get(CONF_OUTPUT_COUNT, DEFAULT_OUTPUT_COUNT))
        current = entry.options

        if user_input is not None:
            inputs, outputs, error = _collect_names(user_input, input_count, output_count)
            if error:
                errors["base"] = error
            else:
                options = {
                    CONF_INPUT_NAMES: inputs,
                    CONF_OUTPUT_NAMES: outputs,
                    CONF_QUAD_NAME: str(user_input.get(CONF_QUAD_NAME) or DEFAULT_QUAD_NAME).strip(),
                    CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                    CONF_ROUTE_BUTTONS: bool(user_input[CONF_ROUTE_BUTTONS]),
                    CONF_ALL_BUTTONS: bool(user_input[CONF_ALL_BUTTONS]),
                    CONF_MULTIVIEWER: bool(user_input[CONF_MULTIVIEWER]),
                }
                return self.async_create_entry(title="", data=options)

        schema_dict = _names_schema(
            input_count,
            output_count,
            current.get(CONF_INPUT_NAMES),
            current.get(CONF_OUTPUT_NAMES),
        )
        schema_dict[vol.Required(CONF_MULTIVIEWER, default=current.get(CONF_MULTIVIEWER, entry.data.get(CONF_MULTIVIEWER, True)))] = BooleanSelector()
        schema_dict[vol.Required(CONF_QUAD_NAME, default=current.get(CONF_QUAD_NAME, DEFAULT_QUAD_NAME))] = TextSelector(
            TextSelectorConfig()
        )
        schema_dict[vol.Required(CONF_SCAN_INTERVAL, default=current.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))] = (
            NumberSelector(
                NumberSelectorConfig(
                    min=MIN_SCAN_INTERVAL, max=3600, step=1, mode=NumberSelectorMode.BOX, unit_of_measurement="s"
                )
            )
        )
        schema_dict[vol.Required(CONF_ROUTE_BUTTONS, default=current.get(CONF_ROUTE_BUTTONS, True))] = BooleanSelector()
        schema_dict[vol.Required(CONF_ALL_BUTTONS, default=current.get(CONF_ALL_BUTTONS, True))] = BooleanSelector()

        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(vol.Schema(schema_dict), user_input),
            errors=errors,
        )
