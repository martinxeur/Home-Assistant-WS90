"""Intégration complète dans Home Assistant."""

import asyncio
import base64
import json
import time
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_mqtt_message,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.ws90.const import DOMAIN
from homeassistant.config_entries import SOURCE_MQTT, SOURCE_USER, ConfigEntryState
from homeassistant.const import CONF_ADDRESS, CONF_HOST, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.service_info.mqtt import MqttServiceInfo
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

from .conftest import MAC, PAQUET_1, PAQUET_2

RACINE = Path(__file__).parent.parent / "custom_components" / "ws90"
HOTE = "192.168.1.42"


@pytest.fixture
def expected_lingering_timers() -> bool:
    """Le faux client MQTT de Home Assistant laisse une minuterie derrière lui."""
    return True


class FauxShelly:
    """Répond aux questions posées en MQTT, comme un appareil Shelly."""

    def __init__(self, hass: HomeAssistant, mqtt_mock, prefixe: str, reponses: dict) -> None:
        self.hass, self.prefixe, self.reponses = hass, prefixe, reponses
        self.questions: list[str] = []
        self._suite = mqtt_mock.async_publish.side_effect
        mqtt_mock.async_publish.side_effect = self._publier

    async def _publier(self, sujet: str, texte: str, *args, **kwargs) -> None:
        if sujet == f"{self.prefixe}/rpc":
            q = json.loads(texte)
            self.questions.append(q["method"])
            r = self.reponses.get(q["method"])
            suite = {"result": r} if r is not None else {"error": {"code": 404, "message": "No handler"}}
            async_fire_mqtt_message(self.hass, f"{q['src']}/rpc", json.dumps({"id": q["id"], "src": "x"} | suite))
        elif self._suite:
            await self._suite(sujet, texte, *args, **kwargs)

    def en_ligne(self, etat: bool = True) -> None:
        async_fire_mqtt_message(self.hass, f"{self.prefixe}/online", json.dumps(etat))


INFOS = {"id": "shellyplus1-aabbcc", "name": "Prise jardin", "gen": 3}


def liste(*paquets: bytes) -> dict:
    return {
        "devices": [
            {MAC.lower(): {"rssi": -70, "last_seen": int(time.time()), "sdata": {"fcd2": base64.b64encode(p).decode()}}}
            for p in paquets
        ]
    }


async def avancer(hass: HomeAssistant, secondes: float) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=secondes))
    await hass.async_block_till_done(wait_background_tasks=True)


def relais(mock: AiohttpClientMocker, *paquets: bytes) -> None:
    mock.clear_requests()
    mock.get(f"http://{HOTE}/shelly", json={"mac": "AABBCC", "name": "Prise jardin", "gen": 3})
    mock.get(
        f"http://{HOTE}/rpc/BLE.CloudRelay.ListInfos",
        json={
            "devices": [
                {"11:22:33:44:55:66": {"sdata": {"fcd2": "QAAF"}}},
                *(
                    {
                        MAC.lower(): {
                            "rssi": -70,
                            "last_seen": int(time.time()),
                            "sdata": {"fcd2": base64.b64encode(p).decode()},
                        }
                    }
                    for p in paquets
                ),
            ]
        },
    )


async def installer(hass: HomeAssistant, options: dict | None = None) -> MockConfigEntry:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={CONF_ADDRESS: MAC}, options=options or {})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def etat(hass: HomeAssistant, plateforme: str, cle: str):
    entite = er.async_get(hass).async_get_entity_id(plateforme, DOMAIN, f"{MAC}_{cle}")
    assert entite, cle
    return hass.states.get(entite)


async def test_par_relais_shelly(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    relais(aioclient_mock, PAQUET_1, PAQUET_2)
    entry = await installer(hass, {CONF_HOST: HOTE})
    assert float(etat(hass, "sensor", "temperature").state) == -1.5
    assert float(etat(hass, "sensor", "wind_gust").state) == pytest.approx(25.92)
    assert etat(hass, "sensor", "wind_gust").attributes["unit_of_measurement"] == "km/h"
    assert etat(hass, "sensor", "wind_cardinal").state == "o"
    assert etat(hass, "sensor", "source").state == "Prise jardin"
    assert etat(hass, "binary_sensor", "online").state == "on"
    assert etat(hass, "binary_sensor", "freezing").state == "on"
    assert etat(hass, "weather", "weather").attributes["temperature"] == -1.5

    # toutes les entités existent et sont activées ; celles qui attendent un historique sont « inconnues »
    entites = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert not [e.entity_id for e in entites if e.disabled_by]
    assert not [e.entity_id for e in entites if hass.states.get(e.entity_id).state == STATE_UNAVAILABLE]
    assert len(entites) == 99

    assert await hass.config_entries.async_unload(entry.entry_id)
    assert await hass.config_entries.async_remove(entry.entry_id)


async def test_par_mqtt(hass: HomeAssistant, mqtt_mock) -> None:
    reponses = {"Shelly.GetDeviceInfo": INFOS, "BLE.CloudRelay.ListInfos": liste(PAQUET_1)}
    shelly = FauxShelly(hass, mqtt_mock, "shellyplus1-aabbcc", reponses)
    autre = FauxShelly(hass, mqtt_mock, "shellies/salon", {"Shelly.GetDeviceInfo": {"name": None}})
    await installer(hass)
    assert etat(hass, "sensor", "temperature").state == STATE_UNAVAILABLE
    autre.en_ligne()
    shelly.en_ligne()
    await avancer(hass, 6)
    assert float(etat(hass, "sensor", "uv_index").state) == 5.3
    assert etat(hass, "sensor", "source").state == "Prise jardin (MQTT)"
    assert float(etat(hass, "sensor", "rssi").state) == -70
    assert autre.questions  # interrogé une fois, puis laissé tranquille
    autre.questions.clear()
    reponses["BLE.CloudRelay.ListInfos"] = liste(PAQUET_2)
    await avancer(hass, 12)
    assert float(etat(hass, "sensor", "temperature").state) == -1.5
    assert float(etat(hass, "sensor", "uv_index").state) == 5.3
    assert not autre.questions
    reponses["BLE.CloudRelay.ListInfos"] = liste(bytes.fromhex("4000033a01"))
    await avancer(hass, 18)
    assert etat(hass, "event", "button").attributes["event_type"] == "press"
    shelly.questions.clear()
    shelly.en_ligne(False)
    await avancer(hass, 24)
    assert not shelly.questions


async def test_deux_stations(hass: HomeAssistant, mqtt_mock) -> None:
    """Un autre exemplaire de WS90 dans le voisinage ne doit pas se mélanger."""
    voisine = {
        "devices": [{"11:22:33:44:55:66": {"rssi": -80, "sdata": {"fcd2": base64.b64encode(PAQUET_2).decode()}}}]
    }
    reponses = {"Shelly.GetDeviceInfo": INFOS, "BLE.CloudRelay.ListInfos": voisine}
    shelly = FauxShelly(hass, mqtt_mock, "shellyplus1-aabbcc", reponses)
    await installer(hass)
    shelly.en_ligne()
    await avancer(hass, 6)
    assert etat(hass, "sensor", "temperature").state == STATE_UNAVAILABLE


async def test_composants_mqtt(hass: HomeAssistant, mqtt_mock) -> None:
    """Firmware qui n'expose que les capteurs ajoutés dans l'application."""

    def capteur(n: int, objet: int, valeur: float) -> dict:
        return {
            "key": f"bthomesensor:{n}",
            "status": {"value": valeur, "last_updated_ts": time.time()},
            "config": {"addr": MAC.lower(), "obj_id": objet, "idx": 0},
        }

    composants = [capteur(200, 0x45, 7.5), capteur(201, 0x46, 2), capteur(202, 0x44, 3), capteur(203, 0x5E, 90)]
    composants += [capteur(204, 0x5F, 12), capteur(205, 0x04, 1001)]
    shelly = FauxShelly(
        hass,
        mqtt_mock,
        "shellyplus1-aabbcc",
        {"Shelly.GetDeviceInfo": INFOS, "Shelly.GetComponents": {"components": composants, "total": 6}},
    )
    await installer(hass)
    shelly.en_ligne()
    await avancer(hass, 6)
    assert float(etat(hass, "sensor", "temperature").state) == 7.5
    assert float(etat(hass, "sensor", "wind_speed").state) == pytest.approx(10.8)


async def test_serveur_mqtt(hass: HomeAssistant, mqtt_mock) -> None:
    await installer(hass)

    def publier(heure: float, temperature: float) -> None:
        message = {"mac": MAC.lower(), "heure": heure, "rssi": -60, "nom": "", "val": {"temp": temperature}}
        async_fire_mqtt_message(hass, "meteo-ws90/aabbccddeeff/etat", json.dumps(message))

    async_fire_mqtt_message(hass, "meteo-ws90/x/etat", "pas du json")
    publier(time.time() - 3600, 1.0)  # vieux message gardé par le broker
    await hass.async_block_till_done()
    assert etat(hass, "binary_sensor", "online").state == "off"
    publier(time.time(), 4.2)
    await hass.async_block_till_done()
    assert float(etat(hass, "sensor", "temperature").state) == 4.2
    assert etat(hass, "binary_sensor", "online").state == "on"


ZIGBEE = "0x90ab96fffe123456"
SUJET_Z = "zigbee2mqtt/Station Météo"
ETAT_Z = {
    "battery": 100, "battery_voltage": None, "capacitor_voltage": 2.6, "gust_speed": 1.9, "humidity": 85,
    "illuminance": 17203, "linkquality": 120, "precipitation": 208.9, "pressure": 1009, "rain_status": True,
    "temperature": 9.7, "uv_index": 1, "voltage": None, "weather_condition": "partlycloudy",
    "wind_direction": 194, "wind_speed": 1.9,
}  # fmt: skip


def pont(nom: str = "Station Météo") -> str:
    return json.dumps(
        [
            {"ieee_address": "0x0000000000000001", "type": "Coordinator", "friendly_name": "Coordinator"},
            {
                "ieee_address": ZIGBEE,
                "friendly_name": nom,
                "definition": {"model": "WS90", "vendor": "Shelly"},
                "software_build_id": "251015/v1.1.6@62",
            },
        ]
    )


def etat_z(hass: HomeAssistant, plateforme: str, cle: str):
    entite = er.async_get(hass).async_get_entity_id(plateforme, DOMAIN, f"{ZIGBEE}_{cle}")
    return entite and hass.states.get(entite)


async def test_zigbee2mqtt(hass: HomeAssistant, mqtt_mock) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=ZIGBEE, data={CONF_ADDRESS: ZIGBEE})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    async_fire_mqtt_message(hass, "zigbee2mqtt/bridge/devices", pont())
    await hass.async_block_till_done(wait_background_tasks=True)
    await avancer(hass, 6)
    mqtt_mock.async_publish.assert_any_call(
        f"{SUJET_Z}/get", '{"temperature": ""}', 0, False, message_expiry_interval=None
    )

    async_fire_mqtt_message(hass, SUJET_Z, json.dumps(ETAT_Z))
    await hass.async_block_till_done()
    assert float(etat_z(hass, "sensor", "temperature").state) == 9.7
    assert float(etat_z(hass, "sensor", "wind_gust").state) == pytest.approx(6.84)
    assert float(etat_z(hass, "sensor", "rain_total").state) == 208.9
    assert float(etat_z(hass, "sensor", "voltage").state) == 2.6
    assert float(etat_z(hass, "sensor", "linkquality").state) == 120
    assert etat_z(hass, "sensor", "source").state == "Zigbee2MQTT"
    assert etat_z(hass, "binary_sensor", "rain_sensor").state == "on"
    assert etat_z(hass, "weather", "weather").attributes["temperature"] == 9.7
    assert etat_z(hass, "sensor", "rssi") is None
    assert entry.runtime_data.station.firmware == "251015/v1.1.6@62"

    # trame « tout à zéro » puis retour des vraies valeurs : la pluie n'est pas recomptée
    faux = dict.fromkeys(("pressure", "humidity", "temperature", "precipitation"), 0)
    for suite in (faux, {"precipitation": 209.3}):
        async_fire_mqtt_message(hass, SUJET_Z, json.dumps(ETAT_Z | suite))
        await hass.async_block_till_done()
        assert float(etat_z(hass, "sensor", "temperature").state) == 9.7
        assert float(etat_z(hass, "sensor", "pressure").state) == 1009
    assert float(etat_z(hass, "sensor", "rain_today").state) == pytest.approx(0.4)

    # station renommée dans Zigbee2MQTT
    async_fire_mqtt_message(hass, "zigbee2mqtt/bridge/devices", pont("jardin/météo"))
    await hass.async_block_till_done(wait_background_tasks=True)
    async_fire_mqtt_message(hass, SUJET_Z, json.dumps(ETAT_Z | {"temperature": 1}))
    async_fire_mqtt_message(hass, "zigbee2mqtt/jardin/météo", json.dumps(ETAT_Z | {"temperature": 11}))
    await hass.async_block_till_done()
    assert float(etat_z(hass, "sensor", "temperature").state) == 11
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_decouverte_zigbee(hass: HomeAssistant, mqtt_mock) -> None:
    async def decouvrir(texte: str) -> dict:
        infos = MqttServiceInfo("zigbee2mqtt/bridge/devices", texte, 0, True, "", 0.0)
        return await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_MQTT}, data=infos)

    assert (await decouvrir("[]"))["reason"] == "no_station"
    assert (await decouvrir("illisible"))["reason"] == "no_station"
    r = await decouvrir(pont())
    assert r["step_id"] == "confirm"
    assert r["description_placeholders"]["source"] == "Zigbee2MQTT"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert r["data"] == {CONF_ADDRESS: ZIGBEE}
    assert (await decouvrir(pont()))["reason"] == "already_configured"


async def test_sans_mqtt(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, unique_id=MAC, data={CONF_ADDRESS: MAC})
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_par_serveur(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    aioclient_mock.get(f"http://{HOTE}:8190/shelly", status=404)
    aioclient_mock.get(
        f"http://{HOTE}:8190/api/maintenant",
        json={"mac": MAC.lower(), "age": 3, "en_ligne": True, "rssi": -60, "nom": "", "val": {"temp": 7.1, "vent": 2}},
    )
    await installer(hass, {CONF_HOST: f"{HOTE}:8190"})
    assert float(etat(hass, "sensor", "temperature").state) == 7.1
    assert float(etat(hass, "sensor", "wind_speed").state) == pytest.approx(7.2)


async def test_ajout_manuel(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert r["type"] is FlowResultType.MENU
    assert r["step_id"] == "mqtt_absent"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {"next_step_id": "host"})
    assert r["step_id"] == "host"
    aioclient_mock.get(f"http://{HOTE}/shelly", status=401)
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {CONF_HOST: HOTE})
    assert r["errors"] == {"base": "invalid_auth"}
    relais(aioclient_mock)
    aioclient_mock.get(f"http://{HOTE}/rpc/Shelly.GetComponents", json={"components": [], "total": 0})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {CONF_HOST: HOTE})
    assert r["errors"] == {"base": "no_station"}
    relais(aioclient_mock, PAQUET_1)
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {CONF_HOST: f"http://{HOTE}/"})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert r["data"] == {CONF_ADDRESS: MAC}
    assert r["options"] == {CONF_HOST: HOTE}
    await hass.async_block_till_done()


async def test_ajout_par_mqtt(hass: HomeAssistant, mqtt_mock) -> None:
    with patch("custom_components.ws90.source_mqtt.asyncio.sleep"):
        with patch("custom_components.ws90.source_mqtt.SourceMqtt.attendre_annonces"):
            r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
        assert r["step_id"] == "rien"
        shelly = FauxShelly(
            hass,
            mqtt_mock,
            "shellyplus1-aabbcc",
            {"Shelly.GetDeviceInfo": INFOS, "BLE.CloudRelay.ListInfos": liste(PAQUET_1)},
        )
        suite = hass.async_create_task(hass.config_entries.flow.async_configure(r["flow_id"], {"next_step_id": "user"}))
        for _ in range(20):
            shelly.en_ligne()
            await asyncio.sleep(0)
        r = await suite
    assert r["step_id"] == "user"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {CONF_ADDRESS: MAC})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    assert r["options"] == {}
    await hass.async_block_till_done()


async def test_decouverte_mqtt(hass: HomeAssistant, mqtt_mock) -> None:
    def message(sujet: str, texte: str) -> MqttServiceInfo:
        return MqttServiceInfo(sujet, texte, 0, True, "", 0.0)

    async def decouvrir(sujet: str, texte: str) -> dict:
        suite = hass.async_create_task(
            hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_MQTT}, data=message(sujet, texte))
        )
        while not suite.done():  # le broker renvoie l'annonce gardée à chaque abonnement
            async_fire_mqtt_message(hass, sujet, texte)
            await asyncio.sleep(0.05)
        return await suite

    FauxShelly(hass, mqtt_mock, "shelly-salon", {"Shelly.GetDeviceInfo": INFOS})
    FauxShelly(
        hass,
        mqtt_mock,
        "shelly-jardin",
        {"Shelly.GetDeviceInfo": INFOS, "BLE.CloudRelay.ListInfos": liste(PAQUET_2)},
    )
    assert (await decouvrir("shelly-salon/online", "true"))["reason"] == "no_station"
    assert (await decouvrir("shelly-jardin/online", "false"))["reason"] == "not_supported"
    assert (await decouvrir("meteo-ws90/x/etat", "{}"))["reason"] == "not_supported"
    r = await decouvrir("shelly-jardin/online", "true")
    assert r["step_id"] == "confirm"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert (await decouvrir("shelly-jardin/online", "true"))["reason"] == "already_configured"


async def test_options(hass: HomeAssistant, mqtt_mock, aioclient_mock: AiohttpClientMocker) -> None:
    entry = await installer(hass)
    relais(aioclient_mock, PAQUET_2)
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {CONF_HOST: HOTE, "altitude": 500})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert float(etat(hass, "sensor", "pressure_sea").state) > 1070


async def test_carte_servie(hass: HomeAssistant, hass_client_no_auth) -> None:
    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_client_no_auth()
    r = await client.get("/ws90_frontend/ws90-card.js")
    assert r.status == 200
    assert "customElements.define" in await r.text()


def test_traductions() -> None:
    """Chaque état possible a son nom dans les deux langues."""
    from custom_components.ws90.binary_sensor import CAPTEURS as BINAIRES
    from custom_components.ws90.sensor import CAPTEURS, SI_RECUE

    for langue in ("fr", "en"):
        t = json.loads((RACINE / "translations" / f"{langue}.json").read_text())["entity"]
        assert {d.key for d in CAPTEURS + SI_RECUE} == set(t["sensor"])
        assert {d.key for d in BINAIRES} == set(t["binary_sensor"])
        for d in CAPTEURS:
            if d.options:
                assert set(d.options) == set(t["sensor"][d.key]["state"]), d.key
