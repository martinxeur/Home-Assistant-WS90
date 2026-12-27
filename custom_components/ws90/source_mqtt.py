"""Lecture de la station par MQTT : appareils Shelly reliés au broker, ou serveur « Météo WS90 ».

Les appareils Shelly s'annoncent sur « <préfixe>/online » et répondent aux questions posées sur
« <préfixe>/rpc ». Uniquement des lectures : aucun réglage des appareils n'est modifié.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Callable
from itertools import count
from typing import Any
from uuid import uuid4

from homeassistant.components import mqtt
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .const import SUJET_SERVEUR
from .sources import ErreurAuth, ErreurConnexion, Releve, StationAbsente, lire_shelly, releve_serveur

_LOGGER = logging.getLogger(__name__)

DELAI_REPONSE = 5
NOUVELLE_RECHERCHE = 60  # secondes entre deux recherches parmi tous les appareils
NOM_SERVEUR = "Serveur Météo WS90 (MQTT)"


class SourceMqtt:
    """Trouve et interroge ce qui, sur le broker, connaît la station."""

    def __init__(self, hass: HomeAssistant, nouveau: Callable[[], None] | None = None) -> None:
        self.hass = hass
        self.appareils: dict[str, str | None] = {}  # préfixe -> nom, None tant qu'il est inconnu
        self.utiles: set[str] = set()  # préfixes qui relaient la station
        self.serveurs: dict[str, Releve] = {}
        self._nouveau = nouveau
        self._moi = f"ws90-{uuid4().hex[:12]}"
        self._numeros = count(1)
        self._attentes: dict[int, asyncio.Future[dict[str, Any]]] = {}
        self._desabonner: list[Callable[[], None]] = []
        self._debut = self._recherche = 0.0
        self._annonce = asyncio.Event()

    @property
    def actif(self) -> bool:
        return bool(self._desabonner)

    async def demarrer(self, prefixe: str | None = None) -> None:
        """S'abonne au broker, pour un seul appareil ou pour tous.

        Lève ErreurConnexion si MQTT n'est pas configuré dans Home Assistant.
        """
        if not await mqtt.async_wait_for_mqtt_client(self.hass):
            raise ErreurConnexion("MQTT n'est pas configuré")
        abonnements = [(f"{self._moi}/rpc", self._reponse)]
        if prefixe:
            abonnements.append((f"{prefixe}/online", self._presence))
        else:
            abonnements += [
                ("+/online", self._presence),
                ("+/+/online", self._presence),
                (SUJET_SERVEUR, self._serveur),
            ]
        try:
            for sujet, fonction in abonnements:
                self._desabonner.append(await mqtt.async_subscribe(self.hass, sujet, fonction))
        except HomeAssistantError as err:
            self.arreter()
            raise ErreurConnexion(str(err)) from err
        self._debut = time.monotonic()

    @callback
    def arreter(self) -> None:
        while self._desabonner:
            self._desabonner.pop()()
        for attente in self._attentes.values():
            attente.cancel()

    async def attendre_annonces(self) -> None:
        """Laisse le temps au broker d'envoyer les annonces qu'il garde en mémoire."""
        try:
            async with asyncio.timeout(5):
                await self._annonce.wait()
        except TimeoutError:
            return
        await asyncio.sleep(0.5)

    # ---- messages reçus ----

    @callback
    def _presence(self, message: mqtt.ReceiveMessage) -> None:
        prefixe = message.topic.removesuffix("/online")
        if message.payload == "true":
            self.appareils.setdefault(prefixe, None)
            self._recherche = 0  # un appareil de plus : on cherche tout de suite
            self._annonce.set()
        elif message.payload == "false":
            self.appareils.pop(prefixe, None)
            self.utiles.discard(prefixe)

    @callback
    def _serveur(self, message: mqtt.ReceiveMessage) -> None:
        self.recevoir_serveur(message.payload)
        self._annonce.set()

    @callback
    def recevoir_serveur(self, texte: Any) -> str | None:
        """Retient un message du serveur ; renvoie l'adresse de la station."""
        try:
            releve = releve_serveur(json.loads(texte), NOM_SERVEUR)
        except ValueError, TypeError, AttributeError:
            _LOGGER.debug("Message illisible du serveur Météo WS90")
            return None
        if releve is None:
            return None
        self.serveurs[releve.mac] = releve
        if self._nouveau:
            self._nouveau()
        return releve.mac

    @callback
    def _reponse(self, message: mqtt.ReceiveMessage) -> None:
        try:
            d = json.loads(message.payload)
            attente = self._attentes.get(d["id"])
        except ValueError, TypeError, KeyError:
            return
        if attente and not attente.done():
            attente.set_result(d)

    # ---- lecture ----

    async def _rpc(self, prefixe: str, methode: str, parametres: dict[str, Any] | None = None) -> Any:
        """Interroge un appareil ; None s'il ne connaît pas cette méthode."""
        numero = next(self._numeros)
        attente = self._attentes[numero] = self.hass.loop.create_future()
        question: dict[str, Any] = {"id": numero, "src": self._moi, "method": methode}
        if parametres:
            question["params"] = parametres
        try:
            await mqtt.async_publish(self.hass, f"{prefixe}/rpc", json.dumps(question))
            async with asyncio.timeout(DELAI_REPONSE):
                d = await attente
        except TimeoutError as err:
            raise ErreurConnexion(f"{prefixe} ne répond pas en MQTT") from err
        except HomeAssistantError as err:
            raise ErreurConnexion(str(err)) from err
        finally:
            del self._attentes[numero]
        if (d.get("error") or {}).get("code") == 401:
            raise ErreurAuth
        return d.get("result")

    async def _lire_appareil(self, prefixe: str, mac: str | None) -> list[Releve]:
        async def appel(methode: str, parametres: dict[str, Any] | None = None) -> Any:
            return await self._rpc(prefixe, methode, parametres)

        try:
            nom = self.appareils.get(prefixe)
            if nom is None:
                infos = await appel("Shelly.GetDeviceInfo")
                nom = (infos.get("name") if isinstance(infos, dict) else None) or prefixe
                if prefixe in self.appareils:
                    self.appareils[prefixe] = nom
            releves = await lire_shelly(appel, f"{nom} (MQTT)", mac)
            return [r for r in releves if mac in (None, r.mac)]
        except ErreurConnexion, ErreurAuth:
            return []

    async def lire(self, mac: str | None = None) -> list[Releve]:
        """Relève la station `mac`, ou toutes les WS90 visibles. Lève StationAbsente s'il n'y en a pas."""
        cibles = set(self.utiles)
        maintenant = time.monotonic()
        if not cibles and (not self._recherche or maintenant >= self._recherche + NOUVELLE_RECHERCHE):
            self._recherche = maintenant
            cibles = set(self.appareils)
        lus = dict(zip(cibles, await asyncio.gather(*(self._lire_appareil(p, mac) for p in cibles)), strict=True))
        if cibles:
            self.utiles = {p for p, releves in lus.items() if releves and p in self.appareils}
        releves = [r for liste in lus.values() for r in liste]
        releves += [r for m, r in self.serveurs.items() if mac in (None, m)]
        if not releves and (mac is None or maintenant > self._debut + NOUVELLE_RECHERCHE):
            raise StationAbsente
        return releves
