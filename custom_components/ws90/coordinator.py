"""Coordinateur : réunit MQTT et la source réseau éventuelle."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from astral import Observer
from astral.sun import elevation

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, CONF_HOST, CONF_PASSWORD
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import CONF_ALTITUDE, DOMAIN
from .source_mqtt import SourceMqtt
from .sources import ErreurAuth, ErreurConnexion, Releve, SourceReseau, StationAbsente, est_zigbee
from .station import Station

_LOGGER = logging.getLogger(__name__)

type WS90ConfigEntry = ConfigEntry[WS90Coordinator]


def stockage(hass: HomeAssistant, entry: ConfigEntry) -> Store[dict[str, Any]]:
    return Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")


def signal_bouton(entry: ConfigEntry) -> str:
    return f"{DOMAIN}_bouton_{entry.entry_id}"


class WS90Coordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Reçoit les lectures, tient l'état à jour et le sauvegarde."""

    config_entry: WS90ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: WS90ConfigEntry) -> None:
        hote = entry.options.get(CONF_HOST)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"WS90 {entry.data[CONF_ADDRESS]}",
            # La station alterne deux paquets, un toutes les 8,8 s : il faut lire plus souvent pour n'en rater aucun.
            update_interval=timedelta(seconds=5),
        )
        self.mac: str = entry.data[CONF_ADDRESS]
        lieu = Observer(hass.config.latitude, hass.config.longitude)
        self.station = Station(
            entry.options.get(CONF_ALTITUDE, hass.config.elevation),
            lambda quand: elevation(lieu, quand),
            sur_changement=est_zigbee(self.mac),
        )
        self.reseau = (
            SourceReseau(async_get_clientsession(hass), hote, entry.options.get(CONF_PASSWORD)) if hote else None
        )
        self.mqtt = SourceMqtt(hass, self._serveur_recu)
        self.problemes: dict[str, str | None] = {}
        self._sauvegarde_prevue = 0.0
        self._premier_releve = True
        self._store = stockage(hass, entry)

    async def async_demarrer(self) -> None:
        if donnees := await self._store.async_load():
            try:
                self.station.importer(donnees)
            except KeyError, TypeError, ValueError:
                _LOGGER.warning("Historique WS90 illisible, les cumuls repartent de zéro")
        try:
            await self.mqtt.demarrer()
        except ErreurConnexion as err:
            if not self.reseau:
                raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key="mqtt_absent") from err
        self.config_entry.async_on_unload(self.mqtt.arreter)
        await self.async_config_entry_first_refresh()

    async def async_arreter(self) -> None:
        await self._store.async_save(self.station.exporter())

    @callback
    def _serveur_recu(self) -> None:
        """Zigbee2MQTT ou le serveur Météo WS90 vient de publier : inutile d'attendre la prochaine lecture."""
        if releve := self.mqtt.serveurs.get(self.mac):
            self._ingerer(releve, self._heure(releve), releve.rssi)
            self.async_set_updated_data(self.station.calculer(dt_util.now()))

    @callback
    def _ingerer(self, releve: Releve, quand: datetime, rssi: int | None) -> None:
        derniere = self.station.derniere
        if releve.empreinte is None and derniere and quand < derniere + timedelta(seconds=3):
            return  # mêmes données que la dernière fois
        if not self.station.recevoir(releve.lecture, quand, releve.source, rssi, releve.empreinte):
            return
        if bouton := int(releve.lecture.get("button") or 0):
            async_dispatcher_send(self.hass, signal_bouton(self.config_entry), bouton)
        # Un délai repoussé à chaque paquet ne se terminerait jamais : un seul à la fois.
        if quand.timestamp() >= self._sauvegarde_prevue:
            self._sauvegarde_prevue = quand.timestamp() + 120
            self._store.async_delay_save(self.station.exporter, 120)

    async def _async_update_data(self) -> dict[str, Any]:
        """Interroge les sources et recalcule les valeurs qui dépendent de l'heure.

        Une panne ne rend pas les entités indisponibles d'un coup : une autre source peut
        continuer, et la station passe hors ligne d'elle-même faute de données.
        """
        if self.mqtt.actif:
            await self._lire("MQTT", self.mqtt)
        if self.reseau:
            await self._lire(self.reseau.hote, self.reseau)
        return self.station.calculer(dt_util.now())

    async def _lire(self, nom: str, source: SourceMqtt | SourceReseau) -> None:
        try:
            for releve in await source.lire(self.mac):
                self._ingerer(releve, self._heure(releve), releve.rssi)
            self._signaler(nom, None)
        except ErreurAuth:
            self._signaler(nom, "mot de passe refusé")
        except ErreurConnexion as err:
            self._signaler(nom, f"ne répond pas ({err})")
        except StationAbsente:
            self._signaler(
                nom,
                "station absente de Zigbee2MQTT" if est_zigbee(self.mac) else "aucun appareil ne relaie la WS90",
            )

    def _heure(self, releve: Releve) -> datetime:
        """Date un relevé. L'horloge des appareils n'est utilisée qu'au premier, pour ne pas
        prendre pour neuf le dernier paquet d'une station éteinte."""
        maintenant = dt_util.now()
        if releve.age is not None:
            return maintenant - timedelta(seconds=releve.age)
        premier, self._premier_releve = self._premier_releve, False
        if premier and releve.horodatage and 1.6e9 < releve.horodatage < maintenant.timestamp():
            return dt_util.as_local(dt_util.utc_from_timestamp(releve.horodatage))
        return maintenant

    def _signaler(self, nom: str, probleme: str | None) -> None:
        if probleme != self.problemes.get(nom):
            if probleme:
                # Avec deux sources, une seule suffit : l'autre n'a pas à alarmer.
                _LOGGER.log(logging.INFO if self.reseau else logging.WARNING, "%s : %s", nom, probleme)
            else:
                _LOGGER.info("%s : lecture de la WS90 rétablie", nom)
        self.problemes[nom] = probleme
