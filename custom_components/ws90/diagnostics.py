"""Diagnostic téléchargeable depuis Home Assistant."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_ADDRESS, CONF_HOST, CONF_PASSWORD
from homeassistant.core import HomeAssistant

from .coordinator import WS90ConfigEntry


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: WS90ConfigEntry) -> dict[str, Any]:
    c = entry.runtime_data
    return {
        "configuration": async_redact_data({**entry.data, **entry.options}, {CONF_ADDRESS, CONF_HOST, CONF_PASSWORD}),
        "mqtt": {
            "appareils": len(c.mqtt.appareils),
            "relais": len(c.mqtt.utiles),
            "zigbee": len(c.mqtt.zigbee),
            "probleme": c.problemes.get("MQTT"),
        },
        "source_reseau": {"type": c.reseau.type, "probleme": c.problemes.get(c.reseau.hote)} if c.reseau else None,
        "valeurs": c.data,
        "memoire": c.station.exporter(),
    }
