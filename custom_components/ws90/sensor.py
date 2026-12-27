"""Capteurs : mesures de la station et valeurs calculées."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass as Classe,
)
from homeassistant.components.sensor import (
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.components.sensor import (
    SensorStateClass as Etat,
)
from homeassistant.const import (
    DEGREE,
    LIGHT_LUX,
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfElectricPotential,
    UnitOfIrradiance,
    UnitOfLength,
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
    UnitOfTime,
    UnitOfVolumetricFlux,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import CONF_ALTITUDE
from .coordinator import WS90ConfigEntry
from .entity import WS90Entity
from .meteo import POINTS
from .sources import est_zigbee

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class Description(SensorEntityDescription):
    """Capteur ; `durable` : garde sa valeur quand la station ne répond plus."""

    durable: bool = False


def _temp(key: str, **k: Any) -> Description:
    return Description(
        key=key,
        device_class=Classe.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
        **{"state_class": Etat.MEASUREMENT, **k},
    )


def _ecart(key: str) -> Description:
    return Description(
        key=key,
        device_class=Classe.TEMPERATURE_DELTA,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=1,
        state_class=Etat.MEASUREMENT,
    )


def _vent(key: str, **k: Any) -> Description:
    return Description(
        key=key,
        device_class=Classe.WIND_SPEED,
        native_unit_of_measurement=UnitOfSpeed.METERS_PER_SECOND,
        suggested_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        suggested_display_precision=1,
        **{"state_class": Etat.MEASUREMENT, **k},
    )


def _angle(key: str) -> Description:
    return Description(
        key=key,
        device_class=Classe.WIND_DIRECTION,
        native_unit_of_measurement=DEGREE,
        state_class=Etat.MEASUREMENT_ANGLE,
        suggested_display_precision=0,
    )


def _pression(key: str, **k: Any) -> Description:
    return Description(
        key=key,
        device_class=Classe.ATMOSPHERIC_PRESSURE,
        native_unit_of_measurement=UnitOfPressure.HPA,
        suggested_display_precision=1,
        **{"state_class": Etat.MEASUREMENT, **k},
    )


def _pluie(key: str, etat: Etat | None = Etat.TOTAL_INCREASING) -> Description:
    return Description(
        key=key,
        device_class=Classe.PRECIPITATION,
        native_unit_of_measurement=UnitOfPrecipitationDepth.MILLIMETERS,
        state_class=etat,
        suggested_display_precision=1,
        durable=True,
    )


def _brut(key: str, unite: str | None = None, decimales: int = 0, **k: Any) -> Description:
    return Description(
        key=key,
        native_unit_of_measurement=unite,
        suggested_display_precision=decimales,
        **{"state_class": Etat.MEASUREMENT, **k},
    )


def _choix(key: str, options: str | list[str], **k: Any) -> Description:
    return Description(
        key=key,
        device_class=Classe.ENUM,
        options=options.split() if isinstance(options, str) else options,
        **k,
    )


def _heure(key: str, **k: Any) -> Description:
    return Description(key=key, device_class=Classe.TIMESTAMP, durable=True, **k)


_JOUR = {"state_class": None, "durable": True}
_DIAG = {"entity_category": EntityCategory.DIAGNOSTIC}

CAPTEURS: list[Description] = [
    # Température
    _temp("temperature"),
    _temp("feels_like"),
    _temp("apparent_temperature"),
    _temp("wind_chill"),
    _temp("humidex"),
    _choix("humidex_level", "confortable inconfort fort_inconfort danger"),
    _temp("heat_index"),
    _temp("wet_bulb"),
    _temp("temperature_min_today", **_JOUR),
    _temp("temperature_max_today", **_JOUR),
    _ecart("temperature_range_today"),
    _temp("feels_like_min_today", **_JOUR),
    _temp("feels_like_max_today", **_JOUR),
    _temp("temperature_min_yesterday", **_JOUR),
    _temp("temperature_max_yesterday", **_JOUR),
    _ecart("temperature_change_1h"),
    _ecart("temperature_change_24h"),
    # Humidité
    _brut("humidity", PERCENTAGE, device_class=Classe.HUMIDITY),
    _temp("dew_point"),
    _choix("dew_point_level", "sec confortable lourd etouffant"),
    _temp("frost_point"),
    _brut("absolute_humidity", "g/m³", 1, device_class=Classe.ABSOLUTE_HUMIDITY),
    _brut("vapour_pressure", UnitOfPressure.HPA, 1, device_class=Classe.PRESSURE),
    _brut("vapour_pressure_deficit", UnitOfPressure.KPA, 2, device_class=Classe.PRESSURE),
    _brut("humidity_min_today", PERCENTAGE, device_class=Classe.HUMIDITY, **_JOUR),
    _brut("humidity_max_today", PERCENTAGE, device_class=Classe.HUMIDITY, **_JOUR),
    # Vent
    _vent("wind_speed"),
    _vent("wind_gust"),
    _angle("wind_direction"),
    _choix("wind_cardinal", POINTS),
    _brut("beaufort"),
    _choix("beaufort_description", [f"b{i}" for i in range(13)]),
    _vent("wind_speed_10m"),
    _vent("wind_gust_10m"),
    _angle("wind_direction_10m"),
    _brut("gust_factor", None, 1),
    _vent("wind_speed_max_today", **_JOUR),
    _vent("wind_gust_max_today", **_JOUR),
    _vent("wind_gust_max_yesterday", **_JOUR),
    # Pluie
    _brut(
        "rain_rate",
        UnitOfVolumetricFlux.MILLIMETERS_PER_HOUR,
        1,
        device_class=Classe.PRECIPITATION_INTENSITY,
    ),
    _choix("rain_level", "aucune faible moderee forte violente"),
    _pluie("rain_1h", Etat.MEASUREMENT),
    _pluie("rain_24h", Etat.MEASUREMENT),
    _pluie("rain_today"),
    _pluie("rain_yesterday", None),
    _pluie("rain_week"),
    _pluie("rain_month"),
    _pluie("rain_year"),
    _pluie("rain_event"),
    _pluie("rain_total"),
    _brut(
        "rain_rate_max_today",
        UnitOfVolumetricFlux.MILLIMETERS_PER_HOUR,
        1,
        device_class=Classe.PRECIPITATION_INTENSITY,
        **_JOUR,
    ),
    _heure("last_rain"),
    _brut("dry_days", UnitOfTime.DAYS, device_class=Classe.DURATION, durable=True),
    # Pression et prévision
    _pression("pressure"),
    _pression("pressure_sea"),
    _choix("pressure_trend", "baisse_rapide baisse stable hausse hausse_rapide"),
    _brut("pressure_change_1h", UnitOfPressure.HPA, 1),
    _brut("pressure_change_3h", UnitOfPressure.HPA, 1),
    _pression("pressure_sea_min_today", **_JOUR),
    _pression("pressure_sea_max_today", **_JOUR),
    _choix(
        "forecast",
        "beau_stable beau beau_degradation amelioration averses_a_venir averses variable "
        "pluie_a_venir instable tres_instable tempete",
    ),
    _brut("air_density", "kg/m³", 3),
    # Soleil et ciel
    _brut("illuminance", LIGHT_LUX, device_class=Classe.ILLUMINANCE),
    _brut("irradiance", UnitOfIrradiance.WATTS_PER_SQUARE_METER, device_class=Classe.IRRADIANCE),
    _choix("sky", "nuit crepuscule tres_sombre couvert eclaircies soleil"),
    _brut("uv_index", "UV index", 1),
    _choix("uv_level", "faible modere eleve tres_eleve extreme"),
    _brut("uv_index_max_today", "UV index", 1, **_JOUR),
    _brut("illuminance_max_today", LIGHT_LUX, device_class=Classe.ILLUMINANCE, **_JOUR),
    Description(
        key="sunshine_today",
        device_class=Classe.DURATION,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        suggested_unit_of_measurement=UnitOfTime.HOURS,
        suggested_display_precision=1,
        state_class=Etat.TOTAL_INCREASING,
        durable=True,
    ),
    _brut(
        "solar_energy_today",
        "kWh/m²",
        2,
        state_class=Etat.TOTAL_INCREASING,
        durable=True,
    ),
    _brut("cloud_base", UnitOfLength.METERS, device_class=Classe.DISTANCE),
    # Records
    _temp("record_temperature_max", **_JOUR),
    _temp("record_temperature_min", **_JOUR),
    _vent("record_wind_gust_max", **_JOUR),
    _pluie("record_rain_day_max", None),
    # Station
    _brut("battery", PERCENTAGE, device_class=Classe.BATTERY, **_DIAG),
    _brut("voltage", UnitOfElectricPotential.VOLT, 2, device_class=Classe.VOLTAGE, **_DIAG),
    _brut("rssi", SIGNAL_STRENGTH_DECIBELS_MILLIWATT, device_class=Classe.SIGNAL_STRENGTH, **_DIAG),
    _heure("last_seen", **_DIAG),
    Description(key="source", durable=True, **_DIAG),
    _brut("packets", None, state_class=Etat.TOTAL_INCREASING, durable=True, **_DIAG),
]
# Dépend du firmware ou du mode de réception : créées seulement quand elles arrivent.
SI_RECUE = [
    _angle("gust_direction"),
    _brut("battery_voltage", UnitOfElectricPotential.VOLT, 1, device_class=Classe.VOLTAGE, **_DIAG),
    _brut("linkquality", "lqi", **_DIAG),
]


async def async_setup_entry(
    hass: HomeAssistant, entry: WS90ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    async_add_entities(
        WS90Capteur(coordinator, d) for d in CAPTEURS if d.key != "rssi" or not est_zigbee(coordinator.mac)
    )
    attendus = list(SI_RECUE)

    def verifier() -> None:
        for description in [d for d in attendus if d.key in coordinator.data]:
            attendus.remove(description)
            async_add_entities([WS90Capteur(coordinator, description)])

    verifier()
    entry.async_on_unload(coordinator.async_add_listener(verifier))


class WS90Capteur(WS90Entity, SensorEntity):
    entity_description: Description

    @property
    def available(self) -> bool:
        return self.entity_description.durable or self.coordinator.data["online"]

    @property
    def native_value(self) -> float | str | datetime | None:
        valeur = self.coordinator.data.get(self.cle)
        if valeur is None or isinstance(valeur, str):
            return valeur
        if self.device_class is Classe.TIMESTAMP:
            return dt_util.utc_from_timestamp(int(valeur))
        return round(valeur, 3)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.cle.startswith("record_") or self.cle.endswith(("_min_today", "_max_today")):
            heure = self.coordinator.station.heure_de(self.cle)
            return {"heure": dt_util.as_local(dt_util.utc_from_timestamp(int(heure))).isoformat()} if heure else None
        if self.cle == "pressure_sea":
            return {CONF_ALTITUDE: self.coordinator.station.altitude}
        if self.cle == "source":
            return {nom: probleme or "ok" for nom, probleme in self.coordinator.problemes.items()}
        return None
