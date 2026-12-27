"""Base commune des entités."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, FABRICANT, MODELE
from .coordinator import WS90Coordinator


class WS90Entity(CoordinatorEntity[WS90Coordinator]):
    """Entité rattachée à l'appareil WS90."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: WS90Coordinator, description: EntityDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_translation_key = description.key
        self._attr_unique_id = f"{coordinator.mac}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.mac)},
            connections={(CONNECTION_BLUETOOTH, coordinator.mac)},
            name="Station WS90",
            manufacturer=FABRICANT,
            model=MODELE,
            sw_version=coordinator.station.firmware,
        )

    @property
    def cle(self) -> str:
        return self.entity_description.key
