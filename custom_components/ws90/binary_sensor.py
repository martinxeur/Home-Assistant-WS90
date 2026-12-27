"""Capteurs binaires : pluie, alertes et état de la station."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass as Classe,
)
from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import WS90ConfigEntry
from .entity import WS90Entity

PARALLEL_UPDATES = 0
_D = BinarySensorEntityDescription
CAPTEURS = [
    _D(key="raining"),
    _D(key="rain_sensor", device_class=Classe.MOISTURE),
    _D(key="daylight", device_class=Classe.LIGHT),
    _D(key="freezing", device_class=Classe.COLD),
    _D(key="frost_risk"),
    _D(key="fog_risk"),
    _D(key="high_heat", device_class=Classe.HEAT),
    _D(key="high_uv"),
    _D(key="strong_wind"),
    _D(key="storm"),
    _D(key="pressure_drop"),
    _D(key="battery_low", device_class=Classe.BATTERY, entity_category=EntityCategory.DIAGNOSTIC),
    _D(key="online", device_class=Classe.CONNECTIVITY, entity_category=EntityCategory.DIAGNOSTIC),
]


async def async_setup_entry(
    hass: HomeAssistant, entry: WS90ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(WS90CapteurBinaire(entry.runtime_data, d) for d in CAPTEURS)


class WS90CapteurBinaire(WS90Entity, BinarySensorEntity):
    @property
    def available(self) -> bool:
        return self.cle == "online" or self.coordinator.data["online"]

    @property
    def is_on(self) -> bool | None:
        valeur = self.coordinator.data.get(self.cle)
        return None if valeur is None else bool(valeur)
