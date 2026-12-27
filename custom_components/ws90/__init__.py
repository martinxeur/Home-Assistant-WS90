"""Intégration Home Assistant de la station météo Shelly Ecowitt WS90."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import DOMAIN, URL_FRONTEND
from .coordinator import WS90ConfigEntry, WS90Coordinator, stockage

PLATEFORMES = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.EVENT,
    Platform.SENSOR,
    Platform.WEATHER,
]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Met à disposition la carte et le tableau de bord."""
    version = (await async_get_integration(hass, DOMAIN)).version
    dossier = Path(__file__).parent / "frontend"
    await hass.http.async_register_static_paths([StaticPathConfig(URL_FRONTEND, str(dossier), True)])
    # Le numéro de version force les navigateurs à recharger la carte après une mise à jour.
    add_extra_js_url(hass, f"{URL_FRONTEND}/ws90-card.js?v={version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: WS90ConfigEntry) -> bool:
    coordinator = WS90Coordinator(hass, entry)
    await coordinator.async_demarrer()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATEFORMES)
    entry.async_on_unload(entry.add_update_listener(_recharger))
    return True


async def _recharger(hass: HomeAssistant, entry: WS90ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: WS90ConfigEntry) -> bool:
    if ok := await hass.config_entries.async_unload_platforms(entry, PLATEFORMES):
        await entry.runtime_data.async_arreter()
    return ok


async def async_remove_entry(hass: HomeAssistant, entry: WS90ConfigEntry) -> None:
    await stockage(hass, entry).async_remove()
