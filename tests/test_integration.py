"""Intégration complète dans Home Assistant."""

import base64
import json
import time
from pathlib import Path

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.ws90.const import DOMAIN, UUID_BTHOME
from homeassistant.components.bluetooth import BluetoothServiceInfoBleak
from homeassistant.components.bluetooth.api import _get_manager
from homeassistant.config_entries import SOURCE_BLUETOOTH, SOURCE_USER
from homeassistant.const import CONF_ADDRESS, CONF_HOST, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from .conftest import MAC, PAQUET_1, PAQUET_2

RACINE = Path(__file__).parent.parent / "custom_components" / "ws90"
HOTE = "192.168.1.42"


def annonce(paquet: bytes, nom: str = "SBWS-90CM") -> BluetoothServiceInfoBleak:
    from bleak.backends.device import BLEDevice
    from bleak.backends.scanner import AdvertisementData

    donnees = {UUID_BTHOME: paquet}
    return BluetoothServiceInfoBleak(
        name=nom,
        address=MAC,
        rssi=-65,
        manufacturer_data={},
        service_data=donnees,
        service_uuids=[],
        source="local",
        device=BLEDevice(MAC, nom, {}),
        advertisement=AdvertisementData(nom, {}, donnees, [], None, -65, ()),
        connectable=False,
        time=time.monotonic(),
        tx_power=None,
    )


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


async def test_par_bluetooth(hass: HomeAssistant) -> None:
    recevoir = _get_manager(hass).scanner_adv_received
    await installer(hass)
    assert etat(hass, "sensor", "temperature").state == STATE_UNAVAILABLE
    assert etat(hass, "binary_sensor", "online").state == "off"
    for paquet in (PAQUET_1, PAQUET_2):
        recevoir(annonce(paquet))
        await hass.async_block_till_done()
    assert float(etat(hass, "sensor", "temperature").state) == -1.5
    assert float(etat(hass, "sensor", "rssi").state) == -65
    recevoir(annonce(bytes.fromhex("4000033a01")))
    await hass.async_block_till_done()
    assert etat(hass, "event", "button").attributes["event_type"] == "press"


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


async def test_decouverte_bluetooth(hass: HomeAssistant) -> None:
    r = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=annonce(PAQUET_2, "")
    )
    assert r["step_id"] == "confirm"
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    thermometre = annonce(bytes.fromhex("40000501642e3245d200"), "SBHT-003C")
    r = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_BLUETOOTH}, data=thermometre)
    assert r["reason"] == "not_supported"


async def test_options(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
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
