"""Lecture de la station par un appareil Shelly ou par le serveur « Météo WS90 ».

Uniquement des lectures : aucun réglage des appareils n'est modifié.
"""

from __future__ import annotations

import base64
import binascii
import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

import aiohttp

from .const import NOM_ZIGBEE, PORT_SERVEUR
from .decode import cle_objet, decoder, est_ws90

DELAI = aiohttp.ClientTimeout(total=8)


class ErreurConnexion(Exception):
    """L'appareil ne répond pas."""


class ErreurAuth(Exception):
    """Mot de passe absent ou refusé."""


class StationAbsente(Exception):
    """L'appareil répond, mais il ne relaie pas de WS90."""


@dataclass
class Releve:
    """Une lecture obtenue par le réseau."""

    mac: str
    lecture: dict[str, Any]
    empreinte: str | None  # identifie le paquet, pour écarter les doublons
    source: str
    horodatage: float | None = None  # heure Unix donnée par l'appareil
    age: float | None = None  # secondes, donné par le serveur
    rssi: int | None = None
    nom: str | None = None


# mesure du serveur « Météo WS90 » -> clé de l'intégration
_SERVEUR = {
    "temp": "temperature",
    "hum": "humidity",
    "rosee": "dew_point",
    "pression": "pressure",
    "vent": "wind_speed",
    "rafale": "wind_gust",
    "direction": "wind_direction",
    "direction_rafale": "gust_direction",
    "lux": "illuminance",
    "uv": "uv_index",
    "pluie_total": "rain_total",
    "batterie": "battery",
    "tension": "voltage",
    "mouille": "rain_sensor",
}


# mesure publiée par Zigbee2MQTT -> clé de l'intégration
_ZIGBEE = {
    "temperature": "temperature",
    "humidity": "humidity",
    "pressure": "pressure",
    "wind_speed": "wind_speed",
    "gust_speed": "wind_gust",
    "wind_direction": "wind_direction",
    "illuminance": "illuminance",
    "uv_index": "uv_index",
    "precipitation": "rain_total",
    "rain_status": "rain_sensor",
    "battery": "battery",
    "battery_voltage": "battery_voltage",
    "capacitor_voltage": "voltage",
    "linkquality": "linkquality",
}


def nettoyer_hote(texte: str) -> str:
    """Accepte « 192.168.1.42 », « http://192.168.1.42/ » ou « 192.168.1.42:8190 »."""
    return texte.strip().removeprefix("http://").split("/")[0].strip()


def est_zigbee(mac: str) -> bool:
    """Une adresse Zigbee s'écrit « 0x… » ; les autres sources donnent l'adresse Bluetooth."""
    return mac.startswith("0x")


def normaliser_mac(mac: str) -> str:
    return mac.upper().replace("-", ":")


type Appel = Callable[[str, dict[str, Any] | None], Awaitable[Any]]


def releve_serveur(d: Any, source: str) -> Releve | None:
    """Traduit l'état donné par le serveur « Météo WS90 », en HTTP (âge) ou en MQTT (heure)."""
    if not isinstance(d, dict) or not d.get("mac"):
        return None
    heure = d.get("heure")
    if heure is None and d.get("age") is None:
        return None
    return Releve(
        normaliser_mac(d["mac"]),
        {_SERVEUR[k]: v for k, v in d.get("val", {}).items() if k in _SERVEUR},
        str(heure) if heure is not None else None,  # sinon l'âge des données suffit à repérer les doublons
        source,
        age=float(d["age"]) if heure is None else max(0.0, time.time() - float(heure)),
        rssi=d.get("rssi") or None,
        nom=d.get("nom") or None,
    )


def stations_zigbee(d: Any) -> dict[str, tuple[str, str | None]]:
    """WS90 de la liste d'appareils de Zigbee2MQTT : adresse -> (nom, firmware)."""
    stations = {}
    for a in d if isinstance(d, list) else []:
        if (a.get("definition") or {}).get("model") == "WS90" or a.get("model_id") == "Ecowitt WS90":
            stations[a["ieee_address"].lower()] = (a["friendly_name"], a.get("software_build_id"))
    return stations


def releve_zigbee(mac: str, d: Any, firmware: str | None) -> Releve | None:
    """Traduit l'état publié par Zigbee2MQTT. Une mesure pas encore reçue y vaut « null »."""
    if not isinstance(d, dict):
        return None
    lecture: dict[str, Any] = {_ZIGBEE[k]: v for k, v in d.items() if k in _ZIGBEE and isinstance(v, (int, float))}
    if not lecture:
        return None
    if firmware:
        lecture["firmware"] = firmware
    return Releve(mac, lecture, f"zigbee {time.time()}", NOM_ZIGBEE)


async def lire_shelly(appel: Appel, source: str, mac: str | None) -> list[Releve]:
    """Lit la station à travers un appareil Shelly, quel que soit le moyen de l'interroger."""
    return await _lire_relais(appel, source, mac) or await _lire_composants(appel, source, mac)


async def _lire_relais(appel: Appel, source: str, voulue: str | None) -> list[Releve]:
    """Annonces Bluetooth brutes que l'appareil Shelly relaie."""
    d = await appel("BLE.CloudRelay.ListInfos")
    liste = d.get("devices") if isinstance(d, dict) else None
    if isinstance(liste, dict):  # selon le firmware : objet ou liste d'objets
        liste = [liste]
    releves = []
    for mac, infos in ((m, i) for groupe in liste or [] for m, i in groupe.items()):
        mac = normaliser_mac(mac)
        for uuid, texte in (infos.get("sdata") or {}).items():
            if uuid.lower() != "fcd2":
                continue
            try:
                brut = base64.b64decode(texte)
            except binascii.Error, ValueError:
                continue
            lecture = decoder(brut)
            nom = infos.get("local_name")
            if lecture is None or (mac != voulue and not est_ws90(nom, lecture)):
                continue
            releves.append(
                Releve(mac, lecture, brut.hex(), source, infos.get("last_seen"), rssi=infos.get("rssi"), nom=nom)
            )
    return releves


async def _lire_composants(appel: Appel, source: str, voulue: str | None) -> list[Releve]:
    """Capteurs BTHome associés à l'appareil dans l'application Shelly."""
    lectures: dict[str, dict[str, Any]] = {}
    heures: dict[str, float] = {}
    position = 0
    while True:
        d = await appel(
            "Shelly.GetComponents",
            {"dynamic_only": True, "include": ["status", "config"], "offset": position},
        )
        composants = d.get("components") if isinstance(d, dict) else None
        if not composants:
            break
        for c in composants:
            config, statut = c.get("config") or {}, c.get("status") or {}
            valeur = statut.get("value")
            if not str(c.get("key", "")).startswith("bthomesensor:") or not isinstance(valeur, (int, float)):
                continue
            cle = cle_objet(config.get("obj_id", -1), config.get("idx") or 0)
            if cle is None or cle in ("firmware", "packet_id") or not config.get("addr"):
                continue
            mac = normaliser_mac(config["addr"])
            lectures.setdefault(mac, {})[cle] = float(valeur)
            heures[mac] = max(heures.get(mac, 0), statut.get("last_updated_ts") or 0)
        position += len(composants)
        if position >= d.get("total", 0):
            break
    return [
        Releve(mac, lecture, f"{heures[mac]}{sorted(lecture.items())}", source, heures[mac] or None)
        for mac, lecture in lectures.items()
        if mac == voulue or est_ws90(None, lecture)
    ]


@dataclass
class SourceReseau:
    """Interroge un hôte ; son type est détecté au premier accès."""

    session: aiohttp.ClientSession
    hote: str
    mot_de_passe: str | None = None
    type: str | None = None  # « shelly » ou « serveur »
    nom: str = ""
    _base: str = ""
    _middlewares: tuple = field(default=(), repr=False)

    def __post_init__(self) -> None:
        self.hote = nettoyer_hote(self.hote)
        if self.mot_de_passe:
            self._middlewares = (aiohttp.DigestAuthMiddleware("admin", self.mot_de_passe),)

    async def _json(self, base: str, chemin: str, parametres: dict[str, str] | None = None) -> Any:
        """Renvoie le JSON, ou None si l'appareil ne connaît pas ce chemin."""
        try:
            async with self.session.get(
                f"http://{base}{chemin}", params=parametres, timeout=DELAI, middlewares=self._middlewares
            ) as r:
                if r.status == 401:
                    raise ErreurAuth
                if r.status != 200:
                    return None
                return json.loads(await r.read())
        except (aiohttp.ClientError, TimeoutError, OSError) as err:
            raise ErreurConnexion(str(err) or type(err).__name__) from err
        except ValueError:
            return None

    async def detecter(self) -> None:
        """Détermine si l'hôte est un appareil Shelly ou le serveur « Météo WS90 »."""
        bases = [self.hote] if ":" in self.hote else [self.hote, f"{self.hote}:{PORT_SERVEUR}"]
        erreur: ErreurConnexion | None = None
        repond = False
        for base in bases:
            try:
                infos = await self._json(base, "/shelly")
                if isinstance(infos, dict) and infos.get("mac"):
                    self.type, self._base = "shelly", base
                    self.nom = infos.get("name") or infos.get("id") or base
                    return
                infos = await self._json(base, "/api/maintenant")
                if isinstance(infos, dict) and "val" in infos and "en_ligne" in infos:
                    self.type, self._base, self.nom = "serveur", base, "Serveur Météo WS90"
                    return
                repond = True
            except ErreurConnexion as err:
                erreur = err
        if repond or erreur is None:
            raise StationAbsente
        raise erreur

    async def lire(self, mac: str | None = None) -> list[Releve]:
        """Relève la station `mac`, ou toutes les WS90 visibles. Lève StationAbsente s'il n'y en a pas."""
        if self.type is None:
            await self.detecter()
        if self.type == "serveur":
            releves = await self._lire_serveur()
        else:
            releves = await lire_shelly(self._rpc, self.nom, mac)
        releves = [r for r in releves if mac is None or r.mac == mac]
        if not releves:
            raise StationAbsente
        return releves

    async def _lire_serveur(self) -> list[Releve]:
        releve = releve_serveur(await self._json(self._base, "/api/maintenant"), self.nom)
        return [releve] if releve else []

    async def _rpc(self, methode: str, parametres: dict[str, Any] | None = None) -> Any:
        """Par HTTP, les paramètres qui ne sont pas du texte s'écrivent en JSON."""
        textes = {k: v if isinstance(v, str) else json.dumps(v) for k, v in (parametres or {}).items()}
        return await self._json(self._base, f"/rpc/{methode}", textes or None)
