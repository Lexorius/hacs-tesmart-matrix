"""Button-Entities: ein Knopf je Eingang→Ausgang, Eingang→alle, Spiegeln, Aktualisieren.

Die Eingang→Ausgang-Buttons sind für Wandtableaus / Dashboards gedacht: unter
der HDMI-Dose im Besprechungsraum liegen z. B. die Buttons
"Besprechungsraum → TV 1" und "Besprechungsraum → TV 2".
"""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import TesmartConfigEntry, TesmartCoordinator
from .protocol import QUAD, InputRef


def _ref_slug(input_ref: InputRef) -> str:
    return "quad" if input_ref == QUAD else f"in{int(input_ref)}"


async def async_setup_entry(
    hass: HomeAssistant, entry: TesmartConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Buttons entsprechend der Optionen anlegen."""
    coordinator = entry.runtime_data
    entities: list[ButtonEntity] = []

    if coordinator.route_buttons:
        for input_ref in coordinator.input_refs:
            for output_no in range(1, coordinator.matrix.outputs + 1):
                entities.append(TesmartRouteButton(coordinator, input_ref, output_no))

    if coordinator.all_buttons:
        for input_ref in coordinator.input_refs:
            entities.append(TesmartRouteAllButton(coordinator, input_ref))

    entities.append(TesmartMirrorButton(coordinator))
    entities.append(TesmartRefreshButton(coordinator))
    async_add_entities(entities)


class _TesmartButton(CoordinatorEntity[TesmartCoordinator], ButtonEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator: TesmartCoordinator, suffix: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{suffix}"
        self._attr_device_info = coordinator.device_info


class TesmartRouteButton(_TesmartButton):
    """Schaltet genau einen Eingang auf genau einen Ausgang."""

    _attr_translation_key = "route"

    def __init__(self, coordinator: TesmartCoordinator, input_ref: InputRef, output_no: int) -> None:
        super().__init__(coordinator, f"route_{_ref_slug(input_ref)}_out{output_no}")
        self._input_ref = input_ref
        self._output_no = output_no
        self._attr_icon = "mdi:view-grid" if input_ref == QUAD else "mdi:swap-horizontal"
        self._attr_translation_placeholders = {
            "input": coordinator.input_name(input_ref) or "",
            "output": coordinator.output_name(output_no),
        }

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        """Rohwerte für Automationen und Dashboards."""
        data = self.coordinator.data or {}
        return {
            "input_number": None if self._input_ref == QUAD else self._input_ref,
            "output_number": self._output_no,
            "active": data.get(self._output_no) == self._input_ref,
        }

    async def async_press(self) -> None:
        await self.coordinator.async_switch(self._input_ref, self._output_no)


class TesmartRouteAllButton(_TesmartButton):
    """Schaltet einen Eingang auf alle Ausgänge."""

    _attr_translation_key = "route_all"

    def __init__(self, coordinator: TesmartCoordinator, input_ref: InputRef) -> None:
        super().__init__(coordinator, f"route_{_ref_slug(input_ref)}_all")
        self._input_ref = input_ref
        self._attr_icon = "mdi:view-grid" if input_ref == QUAD else "mdi:arrow-expand-horizontal"
        self._attr_translation_placeholders = {"input": coordinator.input_name(input_ref) or ""}

    async def async_press(self) -> None:
        await self.coordinator.async_switch_all(self._input_ref)


class TesmartMirrorButton(_TesmartButton):
    """1→1, 2→2, 3→3, 4→4."""

    _attr_translation_key = "mirror"
    _attr_icon = "mdi:mirror"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator: TesmartCoordinator) -> None:
        super().__init__(coordinator, "mirror")

    async def async_press(self) -> None:
        await self.coordinator.async_mirror()


class TesmartRefreshButton(_TesmartButton):
    """Status der Matrix neu abfragen."""

    _attr_translation_key = "refresh"
    _attr_icon = "mdi:refresh"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: TesmartCoordinator) -> None:
        super().__init__(coordinator, "refresh")

    async def async_press(self) -> None:
        await self.coordinator.async_request_refresh()
