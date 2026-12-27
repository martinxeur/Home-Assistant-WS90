"""État de la station : fusion des paquets, cumuls, extrêmes, tendances et records.

Ce module ne dépend pas de Home Assistant.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any

from . import meteo
from .const import MUETTE_APRES, MUETTE_APRES_ZIGBEE

HEURE = 3600
JOUR = 86400
FENETRE_VENT = 600
FENETRE_AVERSE = 600  # il pleut si le cumul a augmenté dans les 10 dernières minutes
FIN_EPISODE = 3 * HEURE  # 3 h au sec : l'averse suivante est un nouvel épisode
TROU = 600  # au-delà, la pluie mesurée est tombée à un moment inconnu

# clé -> suivre (minimum, maximum) du jour
_EXTREMES = {
    "temperature": (True, True),
    "feels_like": (True, True),
    "humidity": (True, True),
    "pressure_sea": (True, True),
    "wind_speed": (False, True),
    "wind_gust": (False, True),
    "uv_index": (False, True),
    "illuminance": (False, True),
    "rain_rate": (False, True),
}
_HORS_MESURES = {"packet_id", "button", "firmware"}


class Station:
    """Reçoit les lectures et calcule toutes les valeurs exposées."""

    def __init__(
        self,
        altitude: float = 0,
        elevation_soleil: Callable[[datetime], float] | None = None,
        *,
        sur_changement: bool = False,
    ) -> None:
        """`sur_changement` : la station n'émet que si une valeur change (Zigbee), un silence est donc normal."""
        self._sur_changement = sur_changement
        self._muette_apres = MUETTE_APRES_ZIGBEE if sur_changement else MUETTE_APRES
        self._trou_pluie = HEURE if sur_changement else TROU
        self._trou_soleil = 900 if sur_changement else 120
        self.altitude = altitude
        self._elevation = elevation_soleil or (lambda _: 0.0)
        self.valeurs: dict[str, float] = {}
        self.derniere: datetime | None = None
        self.source: str | None = None
        self.rssi: int | None = None
        self.firmware: str | None = None
        self.paquets = 0
        self._empreintes: deque[str] = deque(maxlen=12)
        self._vent: deque[tuple[float, float | None, float | None, float | None]] = deque()
        self._pression: deque[tuple[float, float]] = deque()
        self._temp: deque[tuple[float, float]] = deque()
        self._pluie: deque[tuple[float, float, bool]] = deque()  # (heure, mm, datée précisément)
        self._compteur: tuple[float, float] | None = None  # (heure, cumul)
        self._soleil_vu: float | None = None
        self._ciel_jour: str | None = None
        self.cumuls: dict[str, float] = {}
        self.jour: date | None = None
        self.extremes: dict[str, list[float]] = {}  # « temperature_min » -> [valeur, heure]
        self.hier: dict[str, float] = {}
        self.records: dict[str, list[float]] = {}
        self.derniere_pluie: float | None = None

    # ---- réception ----

    def recevoir(
        self,
        lecture: dict[str, Any],
        quand: datetime,
        source: str,
        rssi: int | None = None,
        empreinte: str | None = None,
    ) -> bool:
        """Fusionne une lecture. Renvoie False si ce paquet a déjà été reçu ou s'il est périmé."""
        if empreinte is not None:
            if empreinte in self._empreintes:
                return False
            self._empreintes.append(empreinte)
        if self.derniere and quand < self.derniere - timedelta(seconds=30):
            return False
        ts = quand.timestamp()
        self.changer_jour(quand)
        lecture = {k: v for k, v in lecture.items() if not self._aberrante(k, v)}
        self.paquets += 1
        self.derniere = max(self.derniere, quand) if self.derniere else quand
        self.source = source
        if rssi:
            self.rssi = rssi
        if firmware := lecture.get("firmware"):
            self.firmware = str(firmware)
        # La WS90 alterne deux types de paquets : une mesure absente garde sa valeur.
        self.valeurs.update({k: float(v) for k, v in lecture.items() if k not in _HORS_MESURES})
        if "rain_total" in lecture:
            self._noter_pluie(ts, float(lecture["rain_total"]))
        if "wind_speed" in lecture or "wind_gust" in lecture:
            self._vent.append((ts, lecture.get("wind_speed"), lecture.get("wind_gust"), lecture.get("wind_direction")))
            self._oublier(self._vent, ts - FENETRE_VENT)
        for cle, file in (("pressure", self._pression), ("temperature", self._temp)):
            if cle in lecture and (not file or ts - file[-1][0] >= 120):
                file.append((ts, float(lecture[cle])))
                self._oublier(file, ts - 25 * HEURE)
        if "illuminance" in lecture:
            self._noter_soleil(quand, float(lecture["illuminance"]))
        self._noter_extremes(quand, lecture)
        return True

    def _aberrante(self, cle: str, valeur: Any) -> bool:
        """La station envoie parfois une trame « tout à zéro », suivie des vraies valeurs.

        Prise au sérieux, elle ferait recompter toute la pluie depuis l'installation.
        """
        if cle == "rain_total":
            return valeur == 0 and self._compteur is not None and self._compteur[1] > 1
        if cle == "pressure":
            return valeur < 300
        if cle == "humidity":
            return valeur < 1
        if cle == "temperature":
            return valeur == 0 and abs(self.valeurs.get("temperature", 0)) > 5
        return False

    @staticmethod
    def _oublier(file: deque, limite: float) -> None:
        while file and file[0][0] < limite:
            file.popleft()

    def _noter_pluie(self, ts: float, total: float) -> None:
        precedent, self._compteur = self._compteur, (ts, total)
        if precedent is None:
            return
        delta = round(total - precedent[1], 2)
        if -1 <= delta < 0:
            # Paquet un peu ancien arrivé par une autre source : on garde le plus grand cumul.
            self._compteur = (ts, precedent[1])
            return
        if delta < 0:  # compteur remis à zéro
            delta = total
        if delta <= 0:
            return
        if self.derniere_pluie is None or ts - self.derniere_pluie > FIN_EPISODE:
            self.cumuls["rain_event"] = 0
        for cle in ("rain_today", "rain_week", "rain_month", "rain_year", "rain_event"):
            self.cumuls[cle] = round(self.cumuls.get(cle, 0) + delta, 2)
        self.derniere_pluie = ts
        self._pluie.append((ts, delta, ts - precedent[0] <= self._trou_pluie))
        self._oublier(self._pluie, ts - 25 * HEURE)
        self._record("rain_day_max", self.cumuls["rain_today"], ts, max)

    def _noter_soleil(self, quand: datetime, lux: float) -> None:
        """Cumule la durée d'ensoleillement et l'énergie solaire (estimées depuis les lux)."""
        ts = quand.timestamp()
        duree = ts - self._soleil_vu if self._soleil_vu else 0
        self._soleil_vu = ts
        elevation = self._elevation(quand)
        if elevation >= 5:
            self._ciel_jour = meteo.etat_ciel(lux, elevation)
        if not 0 < duree <= self._trou_soleil:
            return
        watts = lux / meteo.LUX_PAR_WATT
        self.cumuls["solar_energy_today"] = self.cumuls.get("solar_energy_today", 0) + watts * duree / 3.6e6
        seuil = meteo.seuil_soleil(elevation, quand.timetuple().tm_yday)
        if seuil is not None and watts > seuil:
            self.cumuls["sunshine_today"] = self.cumuls.get("sunshine_today", 0) + duree / 60

    def _noter_extremes(self, quand: datetime, lecture: dict[str, Any]) -> None:
        if quand.date() != self.jour:
            return  # paquet de la veille reçu après minuit
        ts = quand.timestamp()
        v = self.valeurs
        actuelles = {k: v[k] for k in _EXTREMES if k in lecture}
        if "temperature" in lecture:
            if "humidity" in v and "wind_speed" in v:
                actuelles["feels_like"] = round(meteo.ressenti(v["temperature"], v["humidity"], v["wind_speed"]), 1)
            if "pressure" in v:
                actuelles["pressure_sea"] = round(meteo.pression_mer(v["pressure"], v["temperature"], self.altitude), 1)
        if "rain_total" in lecture:
            actuelles["rain_rate"] = self._intensite(ts)
        for cle, valeur in actuelles.items():
            bas, haut = _EXTREMES[cle]
            for actif, suffixe, mieux in ((bas, "min", min), (haut, "max", max)):
                nom = f"{cle}_{suffixe}"
                if actif:
                    self._retenir(self.extremes, nom, valeur, ts, mieux)
        if "temperature" in actuelles:
            self._record("temperature_max", actuelles["temperature"], ts, max)
            self._record("temperature_min", actuelles["temperature"], ts, min)
        if "wind_gust" in actuelles:
            self._record("wind_gust_max", actuelles["wind_gust"], ts, max)

    def _record(self, cle: str, valeur: float, ts: float, mieux: Callable[..., float]) -> None:
        self._retenir(self.records, cle, valeur, ts, mieux)

    @staticmethod
    def _retenir(ou: dict[str, list[float]], cle: str, valeur: float, ts: float, mieux: Callable[..., float]) -> None:
        if cle not in ou or mieux(valeur, ou[cle][0]) != ou[cle][0]:
            ou[cle] = [valeur, ts]

    def changer_jour(self, quand: datetime) -> None:
        """Remet les cumuls à zéro à minuit, heure locale (`quand` doit être en heure locale)."""
        nouveau = quand.date()
        ancien, self.jour = self.jour, nouveau
        if ancien is None or nouveau <= ancien:
            self.jour = ancien if ancien and nouveau < ancien else nouveau
            return
        veille = nouveau - ancien == timedelta(days=1)
        self.hier = {}
        if veille:
            self.hier["rain_yesterday"] = self.cumuls.get("rain_today", 0)
            for cle in ("temperature_min", "temperature_max", "wind_gust_max"):
                if cle in self.extremes:
                    self.hier[f"{cle}_yesterday"] = self.extremes[cle][0]
        self.extremes = {}
        for cle in ("rain_today", "sunshine_today", "solar_energy_today"):
            self.cumuls[cle] = 0
        if nouveau.isocalendar()[:2] != ancien.isocalendar()[:2]:
            self.cumuls["rain_week"] = 0
        if (nouveau.year, nouveau.month) != (ancien.year, ancien.month):
            self.cumuls["rain_month"] = 0
        if nouveau.year != ancien.year:
            self.cumuls["rain_year"] = 0

    def remettre_a_zero_jour(self) -> None:
        self.extremes = {}

    def remettre_a_zero_records(self) -> None:
        self.records = {}

    # ---- calculs ----

    def _intensite(self, ts: float) -> float:
        """Intensité en mm/h, sur les 10 dernières minutes."""
        mm = sum(d for t, d, datee in self._pluie if datee and t > ts - FENETRE_AVERSE)
        return round(mm * HEURE / FENETRE_AVERSE, 1)

    @staticmethod
    def _il_y_a(file: deque[tuple[float, float]], ts: float, duree: float) -> float | None:
        """Valeur d'il y a `duree` secondes, à 20 minutes près."""
        cible = ts - duree
        proche = min(file, key=lambda p: abs(p[0] - cible), default=None)
        return proche[1] if proche and abs(proche[0] - cible) <= 1200 else None

    def en_ligne(self, maintenant: datetime) -> bool:
        return self.derniere is not None and (maintenant - self.derniere).total_seconds() < self._muette_apres

    def calculer(self, maintenant: datetime) -> dict[str, Any]:
        """Toutes les valeurs, par clé d'entité. Une clé absente = donnée pas encore connue."""
        self.changer_jour(maintenant)
        ts = maintenant.timestamp()
        v = self.valeurs
        r: dict[str, Any] = dict(v)
        t, hum, p = v.get("temperature"), v.get("humidity"), v.get("pressure")
        vent, rafale, direction = v.get("wind_speed"), v.get("wind_gust"), v.get("wind_direction")
        rosee = v.get("dew_point")

        if t is not None and hum is not None:
            if rosee is None:
                rosee = r["dew_point"] = meteo.point_rosee(t, hum)
            r["frost_point"] = meteo.point_gelee(t, rosee)
            r["wet_bulb"] = meteo.thermometre_mouille(t, hum)
            r["humidex"] = meteo.humidex(t, hum)
            r["heat_index"] = meteo.indice_chaleur(t, hum)
            r["absolute_humidity"] = meteo.humidite_absolue(t, hum)
            r["vapour_pressure"] = meteo.pression_vapeur(t, hum)
            r["vapour_pressure_deficit"] = meteo.deficit_vapeur(t, hum)
            r["cloud_base"] = meteo.base_nuages(t, rosee)
            r["humidex_level"] = meteo.niveau_humidex(r["humidex"])
            r["dew_point_level"] = meteo.niveau_rosee(rosee)
            r["frost_risk"] = t <= 3 and rosee <= 0
            r["fog_risk"] = t - rosee <= 1 and (vent or 0) < 3
            r["high_heat"] = r["humidex"] >= 40
            if vent is not None:
                r["feels_like"] = meteo.ressenti(t, hum, vent)
                r["apparent_temperature"] = meteo.temperature_apparente(t, hum, vent)
        if t is not None:
            r["freezing"] = t <= 0
            if vent is not None:
                r["wind_chill"] = meteo.refroidissement_eolien(t, vent)
            for cle, duree in (("temperature_change_1h", HEURE), ("temperature_change_24h", JOUR)):
                if (avant := self._il_y_a(self._temp, ts, duree)) is not None:
                    r[cle] = t - avant

        if p is not None:
            p_mer = r["pressure_sea"] = meteo.pression_mer(p, 15 if t is None else t, self.altitude)
            if t is not None and hum is not None:
                r["air_density"] = meteo.densite_air(p, t, hum)
            if (avant := self._il_y_a(self._pression, ts, HEURE)) is not None:
                r["pressure_change_1h"] = p - avant
            if (avant := self._il_y_a(self._pression, ts, 3 * HEURE)) is not None:
                delta = r["pressure_change_3h"] = p - avant
                r["pressure_trend"] = meteo.tendance(delta)
                r["forecast"] = meteo.zambretti(p_mer, delta)
                r["pressure_drop"] = delta <= -3

        if vent is not None:
            r["beaufort"] = meteo.beaufort(vent)
            r["beaufort_description"] = f"b{r['beaufort']}"
            if rafale is not None and vent >= 0.5:
                r["gust_factor"] = rafale / vent
        if direction is not None:
            r["wind_cardinal"] = meteo.point_cardinal(direction)
        self._oublier(self._vent, ts - FENETRE_VENT)
        if not self._vent and self._sur_changement and vent is not None and self.en_ligne(maintenant):
            self._vent.append((ts, vent, rafale, direction))  # pas de nouvelle : le vent n'a pas changé
        vitesses = [x[1] for x in self._vent if x[1] is not None]
        if vitesses:
            r["wind_speed_10m"] = sum(vitesses) / len(vitesses)
        rafales = [x[2] for x in self._vent if x[2] is not None]
        if rafales:
            r["wind_gust_10m"] = max(rafales)
            r["strong_wind"] = r["wind_gust_10m"] >= 50 / 3.6
            r["storm"] = r["wind_gust_10m"] >= 90 / 3.6
        angles = [(x[3], x[1] or 0) for x in self._vent if x[3] is not None]
        if (moyenne := meteo.moyenne_angles(angles)) is not None:
            r["wind_direction_10m"] = moyenne % 360

        if (lux := v.get("illuminance")) is not None:
            elevation = self._elevation(maintenant)
            r["irradiance"] = lux / meteo.LUX_PAR_WATT
            r["sky"] = meteo.etat_ciel(lux, elevation)
            r["daylight"] = lux >= 400
        if (uv := v.get("uv_index")) is not None:
            r["uv_level"] = meteo.niveau_uv(uv)
            r["high_uv"] = uv >= 6

        if "rain_total" in v:
            for cle in ("rain_today", "rain_week", "rain_month", "rain_year", "rain_event"):
                r[cle] = self.cumuls.get(cle, 0)
            self._oublier(self._pluie, ts - 25 * HEURE)
            r["rain_1h"] = sum(d for a, d, datee in self._pluie if datee and a > ts - HEURE)
            r["rain_24h"] = sum(d for a, d, _ in self._pluie if a > ts - JOUR)
            r["rain_rate"] = self._intensite(ts)
            r["rain_level"] = meteo.niveau_pluie(r["rain_rate"])
            # Le capteur « mouillé » reste actif bien après l'averse : seul le cumul prouve qu'il pleut.
            r["raining"] = r["rain_rate"] > 0
        if self.derniere_pluie is not None:
            r["last_rain"] = self.derniere_pluie
            fin = datetime.fromtimestamp(self.derniere_pluie, maintenant.tzinfo).date()
            r["dry_days"] = max(0, (maintenant.date() - fin).days)
        if "illuminance" in v:
            r["sunshine_today"] = self.cumuls.get("sunshine_today", 0)
            r["solar_energy_today"] = self.cumuls.get("solar_energy_today", 0)

        for cle, (valeur, _) in self.extremes.items():
            r[f"{cle}_today"] = valeur
        if "temperature_min" in self.extremes:
            r["temperature_range_today"] = self.extremes["temperature_max"][0] - self.extremes["temperature_min"][0]
        r.update(self.hier)
        for cle, (valeur, _) in self.records.items():
            r[f"record_{cle}"] = valeur

        r["condition"] = self._condition(r, maintenant)
        r["online"] = self.en_ligne(maintenant)
        if "battery" in v:
            r["battery_low"] = v["battery"] <= 20
        if self.derniere:
            r["last_seen"] = self.derniere.timestamp()
            r["source"] = self.source
            r["packets"] = self.paquets
        if self.rssi is not None:
            r["rssi"] = self.rssi
        return r

    def heure_de(self, cle: str) -> float | None:
        """Heure d'un extrême du jour ou d'un record."""
        if cle.startswith("record_"):
            entree = self.records.get(cle.removeprefix("record_"))
        else:
            entree = self.extremes.get(cle.removesuffix("_today"))
        return entree[1] if entree else None

    def _condition(self, r: dict[str, Any], maintenant: datetime) -> str | None:
        """Condition au format des entités météo de Home Assistant."""
        if r.get("raining"):
            if r.get("temperature", 10) <= 0.5:
                return "snowy-rainy"
            return "pouring" if r["rain_rate"] >= 7.6 else "rainy"
        if r.get("wind_speed_10m", 0) >= 10.8:
            return "windy"
        ciel = r.get("sky")
        if ciel is None:
            return None
        nuit = self._elevation(maintenant) < -0.833
        if ciel in ("nuit", "crepuscule"):
            # La station ne voit pas les nuages la nuit : on garde le dernier état du jour.
            ciel = self._ciel_jour or "soleil"
        return {
            "soleil": "clear-night" if nuit else "sunny",
            "eclaircies": "partlycloudy",
        }.get(ciel, "cloudy")

    # ---- sauvegarde ----

    def exporter(self) -> dict[str, Any]:
        return {
            "jour": self.jour.isoformat() if self.jour else None,
            "cumuls": self.cumuls,
            "extremes": self.extremes,
            "hier": self.hier,
            "records": self.records,
            "derniere_pluie": self.derniere_pluie,
            "compteur": self._compteur,
            "pluie": list(self._pluie),
            "pression": list(self._pression),
            "temperature": list(self._temp),
            "ciel": self._ciel_jour,
            "firmware": self.firmware,
        }

    def importer(self, d: dict[str, Any]) -> None:
        self.jour = date.fromisoformat(d["jour"]) if d.get("jour") else None
        self.cumuls = dict(d.get("cumuls", {}))
        self.extremes = {k: list(x) for k, x in d.get("extremes", {}).items()}
        self.hier = dict(d.get("hier", {}))
        self.records = {k: list(x) for k, x in d.get("records", {}).items()}
        self.derniere_pluie = d.get("derniere_pluie")
        self._compteur = tuple(d["compteur"]) if d.get("compteur") else None
        self._pluie = deque(tuple(x) for x in d.get("pluie", []))
        self._pression = deque(tuple(x) for x in d.get("pression", []))
        self._temp = deque(tuple(x) for x in d.get("temperature", []))
        self._ciel_jour = d.get("ciel")
        self.firmware = d.get("firmware")
