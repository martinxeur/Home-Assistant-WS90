"""Entité météo : conditions actuelles mesurées par la station (sans prévisions)."""

from __future__ import annotations

from homeassistant.components.weather import WeatherEntity, WeatherEntityDescription
from homeassistant.const import UnitOfPressure, UnitOfSpeed, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import WS90ConfigEntry
from .entity import WS90Entity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant, entry: WS90ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([WS90Meteo(entry.runtime_data, WeatherEntityDescription(key="weather"))])


class WS90Meteo(WS90Entity, WeatherEntity):
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_native_pressure_unit = UnitOfPressure.HPA
    _attr_native_wind_speed_unit = UnitOfSpeed.METERS_PER_SECOND

    @property
    def available(self) -> bool:
        return self.coordinator.data["online"]

    def _valeur(self, cle: str, decimales: int = 1) -> float | None:
        valeur = self.coordinator.data.get(cle)
        return None if valeur is None else round(valeur, decimales)

    @property
    def condition(self) -> str | None:
        return self.coordinator.data.get("condition")

    @property
    def native_temperature(self) -> float | None:
        return self._valeur("temperature")

    @property
    def native_apparent_temperature(self) -> float | None:
        return self._valeur("feels_like")

    @property
    def native_dew_point(self) -> float | None:
        return self._valeur("dew_point")

    @property
    def humidity(self) -> float | None:
        return self._valeur("humidity", 0)

    @property
    def native_pressure(self) -> float | None:
        return self._valeur("pressure_sea")

    @property
    def native_wind_speed(self) -> float | None:
        return self._valeur("wind_speed", 2)

    @property
    def native_wind_gust_speed(self) -> float | None:
        return self._valeur("wind_gust", 2)

    @property
    def wind_bearing(self) -> float | None:
        return self._valeur("wind_direction", 0)

    @property
    def uv_index(self) -> float | None:
        return self._valeur("uv_index")
