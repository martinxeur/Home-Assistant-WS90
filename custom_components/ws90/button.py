"""Boutons de remise à zéro (aucun effet sur la station elle-même)."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import WS90ConfigEntry
from .entity import WS90Entity

PARALLEL_UPDATES = 0
BOUTONS = [
    ButtonEntityDescription(key="reset_today", entity_category=EntityCategory.CONFIG),
    ButtonEntityDescription(key="reset_records", entity_category=EntityCategory.CONFIG),
]


async def async_setup_entry(
    hass: HomeAssistant, entry: WS90ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(WS90Bouton(entry.runtime_data, d) for d in BOUTONS)


class WS90Bouton(WS90Entity, ButtonEntity):
    async def async_press(self) -> None:
        station = self.coordinator.station
        if self.cle == "reset_today":
            station.remettre_a_zero_jour()
        else:
            station.remettre_a_zero_records()
        await self.coordinator.async_request_refresh()
