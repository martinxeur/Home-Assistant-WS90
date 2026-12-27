"""Appuis sur le bouton de la station."""

from __future__ import annotations

from homeassistant.components.event import EventDeviceClass, EventEntity, EventEntityDescription
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import WS90ConfigEntry, signal_bouton
from .entity import WS90Entity
from .sources import est_zigbee

PARALLEL_UPDATES = 0
APPUIS = {1: "press", 2: "double_press", 3: "triple_press", 4: "long_press", 0x80: "hold_press"}


async def async_setup_entry(
    hass: HomeAssistant, entry: WS90ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    if est_zigbee(entry.runtime_data.mac):
        return  # Zigbee2MQTT ne transmet pas les appuis sur le bouton
    async_add_entities(
        [
            WS90Evenement(
                entry.runtime_data,
                EventEntityDescription(
                    key="button", device_class=EventDeviceClass.BUTTON, event_types=list(APPUIS.values())
                ),
            )
        ]
    )


class WS90Evenement(WS90Entity, EventEntity):
    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, signal_bouton(self.coordinator.config_entry), self._appui)
        )

    @callback
    def _appui(self, code: int) -> None:
        if type_appui := APPUIS.get(code):
            self._trigger_event(type_appui)
            self.async_write_ha_state()
