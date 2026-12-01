"""Koordinator: hält die Verbindung zur Matrix und den Routing-Status."""
from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_ALL_BUTTONS,
    CONF_INPUT_NAMES,
    CONF_MODEL,
    CONF_MULTIVIEWER,
    CONF_OUTPUT_NAMES,
    CONF_QUAD_NAME,
    CONF_ROUTE_BUTTONS,
    CONF_SCAN_INTERVAL,
    DEFAULT_MODEL,
    DEFAULT_QUAD_NAME,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MANUFACTURER,
)
from .matrix import TesmartError, TesmartMatrix
from .protocol import QUAD, InputRef

_LOGGER = logging.getLogger(__name__)

type TesmartConfigEntry = ConfigEntry[TesmartCoordinator]


class TesmartCoordinator(DataUpdateCoordinator[dict[int, InputRef]]):
    """Fragt die Matrix zyklisch ab und verteilt Push-Updates vom Reader."""

    config_entry: TesmartConfigEntry

    def __init__(self, hass: HomeAssistant, entry: TesmartConfigEntry, matrix: TesmartMatrix) -> None:
        scan_interval = int(entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=timedelta(seconds=scan_interval),
        )
        self.matrix = matrix
        self._remove_callback = matrix.add_callback(self._handle_push)

        options = entry.options
        data = entry.data
        self.multiviewer: bool = bool(options.get(CONF_MULTIVIEWER, data.get(CONF_MULTIVIEWER, True)))
        self.quad_name: str = str(options.get(CONF_QUAD_NAME) or DEFAULT_QUAD_NAME)
        self.route_buttons: bool = bool(options.get(CONF_ROUTE_BUTTONS, True))
        self.all_buttons: bool = bool(options.get(CONF_ALL_BUTTONS, True))

        raw_in: dict[str, str] = options.get(CONF_INPUT_NAMES, {}) or {}
        raw_out: dict[str, str] = options.get(CONF_OUTPUT_NAMES, {}) or {}
        self.input_names: dict[int, str] = {
            i: (raw_in.get(str(i)) or f"Input {i}") for i in range(1, matrix.inputs + 1)
        }
        self.output_names: dict[int, str] = {
            o: (raw_out.get(str(o)) or f"Output {o}") for o in range(1, matrix.outputs + 1)
        }

        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer=MANUFACTURER,
            model=str(data.get(CONF_MODEL) or DEFAULT_MODEL),
            configuration_url=None,
        )

    # ── Namen / Referenzen ─────────────────────────────────────────────────
    @property
    def input_refs(self) -> list[InputRef]:
        """Alle wählbaren Eingänge (Nummern, optional QUAD) in Anzeige-Reihenfolge."""
        refs: list[InputRef] = list(range(1, self.matrix.inputs + 1))
        if self.multiviewer:
            refs.append(QUAD)
        return refs

    def input_name(self, input_ref: InputRef | None) -> str | None:
        """Anzeigename eines Eingangs (None, wenn unbekannt)."""
        if input_ref is None:
            return None
        if input_ref == QUAD:
            return self.quad_name
        return self.input_names.get(int(input_ref), f"Input {input_ref}")

    def output_name(self, output_no: int) -> str:
        """Anzeigename eines Ausgangs."""
        return self.output_names.get(output_no, f"Output {output_no}")

    @property
    def input_options(self) -> list[str]:
        """Options-Liste für Select-Entities."""
        return [self.input_name(ref) or "" for ref in self.input_refs]

    def resolve_input(self, value: InputRef | str) -> InputRef:
        """Nutzereingabe (Nummer, Name, 'quad'/'+') in einen Eingang auflösen."""
        if isinstance(value, int):
            return value
        text = str(value).strip()
        if text.lower() in ("quad", "+", self.quad_name.lower()):
            return QUAD
        if text.isdigit():
            return int(text)
        for number, name in self.input_names.items():
            if name.lower() == text.lower():
                return number
        raise ValueError(f"Unknown input {value!r}")

    def resolve_output(self, value: int | str) -> int:
        """Nutzereingabe (Nummer oder Name) in eine Ausgangsnummer auflösen."""
        if isinstance(value, int):
            return value
        text = str(value).strip()
        if text.isdigit():
            return int(text)
        for number, name in self.output_names.items():
            if name.lower() == text.lower():
                return number
        raise ValueError(f"Unknown output {value!r}")

    # ── Aktualisierung ─────────────────────────────────────────────────────
    @callback
    def _handle_push(self, state: dict[int, InputRef]) -> None:
        self.async_set_updated_data(state)

    async def _async_update_data(self) -> dict[int, InputRef]:
        try:
            if not self.matrix.connected:
                await self.matrix.connect()
            return await self.matrix.query_status()
        except TesmartError as err:
            raise UpdateFailed(str(err)) from err

    async def async_switch(self, input_ref: InputRef, output_no: int) -> None:
        """Eingang auf einen Ausgang schalten und Status sofort verteilen."""
        try:
            if not self.matrix.connected:
                await self.matrix.connect()
            await self.matrix.switch(input_ref, output_no)
        except TesmartError as err:
            raise UpdateFailed(str(err)) from err
        self.async_set_updated_data(self.matrix.state)

    async def async_switch_all(self, input_ref: InputRef) -> None:
        """Eingang auf alle Ausgänge schalten."""
        try:
            if not self.matrix.connected:
                await self.matrix.connect()
            await self.matrix.switch_all(input_ref)
        except TesmartError as err:
            raise UpdateFailed(str(err)) from err
        self.async_set_updated_data(self.matrix.state)

    async def async_mirror(self) -> None:
        """1→1, 2→2, … schalten."""
        try:
            if not self.matrix.connected:
                await self.matrix.connect()
            await self.matrix.mirror()
        except TesmartError as err:
            raise UpdateFailed(str(err)) from err
        self.async_set_updated_data(self.matrix.state)

    async def async_shutdown(self) -> None:
        """Koordinator stoppen und Verbindung trennen."""
        self._remove_callback()
        await super().async_shutdown()
        await self.matrix.disconnect()
