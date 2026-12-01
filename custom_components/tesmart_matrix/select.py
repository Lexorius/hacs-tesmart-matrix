"""Select-Entity je Ausgang: welcher Eingang liegt auf diesem Ausgang?"""
from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import TesmartConfigEntry, TesmartCoordinator
from .protocol import QUAD


async def async_setup_entry(
    hass: HomeAssistant, entry: TesmartConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Ein Select je Ausgang anlegen."""
    coordinator = entry.runtime_data
    async_add_entities(
        TesmartOutputSelect(coordinator, output_no) for output_no in range(1, coordinator.matrix.outputs + 1)
    )


class TesmartOutputSelect(CoordinatorEntity[TesmartCoordinator], SelectEntity):
    """Quelle eines Ausgangs auswählen."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:video-input-hdmi"
    _attr_translation_key = "output"

    def __init__(self, coordinator: TesmartCoordinator, output_no: int) -> None:
        super().__init__(coordinator)
        self._output_no = output_no
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_output_{output_no}"
        self._attr_translation_placeholders = {"output": coordinator.output_name(output_no)}
        self._attr_device_info = coordinator.device_info

    @property
    def options(self) -> list[str]:
        """Alle Eingangsnamen (plus Quad-Ansicht, falls aktiviert)."""
        return self.coordinator.input_options

    @property
    def current_option(self) -> str | None:
        """Name des aktuell geschalteten Eingangs."""
        data = self.coordinator.data or {}
        return self.coordinator.input_name(data.get(self._output_no))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Rohwerte für Automationen."""
        data = self.coordinator.data or {}
        current = data.get(self._output_no)
        return {
            "output_number": self._output_no,
            "input_number": None if current == QUAD else current,
            "quad_view": current == QUAD,
        }

    async def async_select_option(self, option: str) -> None:
        """Gewählten Eingang auf diesen Ausgang schalten."""
        input_ref = self.coordinator.resolve_input(option)
        await self.coordinator.async_switch(input_ref, self._output_no)
