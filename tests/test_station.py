"""Décodage, formules et cumuls."""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from custom_components.ws90 import meteo
from custom_components.ws90.decode import decoder, est_ws90
from custom_components.ws90.station import Station

from .conftest import PAQUET_1, PAQUET_2

PARIS = ZoneInfo("Europe/Paris")
MIDI = datetime(2026, 12, 23, 12, 0, tzinfo=PARIS)  # mercredi


def test_decodage() -> None:
    assert decoder(PAQUET_1) == {
        "packet_id": 1,
        "illuminance": 12345.67,
        "rain_sensor": 0,
        "wind_speed": 3.5,
        "wind_gust": 7.2,
        "uv_index": 5.3,
        "wind_direction": 270,
    }
    assert decoder(PAQUET_2) == {
        "packet_id": 2,
        "battery": 90,
        "pressure": 1013.25,
        "dew_point": -2.5,
        "voltage": 3.284,
        "humidity": 65,
        "temperature": -1.5,
        "rain_total": 210,
    }
    assert decoder(b"\x40\xf2\x03\x00\x01") == {"firmware": "1.0.3"}
    assert decoder(bytes([0x40, 0x5E, 0x10, 0x27, 0x5E, 0x20, 0x4E])) == {
        "wind_direction": 100,
        "gust_direction": 200,
    }


@pytest.mark.parametrize("paquet", [b"", b"\x40", b"\x41\x00\x01", b"\x20\x00\x01"])
def test_paquets_refuses(paquet: bytes) -> None:
    """Vide, chiffré ou d'une autre version."""
    assert decoder(paquet) is None


def test_paquet_tronque() -> None:
    for n in range(len(PAQUET_2)):
        decoder(PAQUET_2[:n])  # ne doit jamais lever


def test_reconnaissance() -> None:
    assert est_ws90(None, decoder(PAQUET_1))
    assert est_ws90(None, decoder(PAQUET_2))
    assert est_ws90("SBWS-90CM", {})
    assert not est_ws90("SBHT-003C", decoder(bytes.fromhex("40000501642e3245d200")))


def test_formules() -> None:
    """Valeurs de référence des tables usuelles."""
    assert meteo.refroidissement_eolien(0, 20 / 3.6) == pytest.approx(-5.2, abs=0.1)
    assert meteo.humidex(30, 70) == pytest.approx(41, abs=1)
    assert meteo.indice_chaleur(32, 70) == pytest.approx(41, abs=1)
    assert meteo.thermometre_mouille(20, 50) == pytest.approx(13.7, abs=0.1)
    assert meteo.point_rosee(20, 50) == pytest.approx(9.3, abs=0.1)
    assert meteo.point_gelee(-10, -12) == pytest.approx(-10.7, abs=0.2)
    assert meteo.humidite_absolue(20, 50) == pytest.approx(8.6, abs=0.1)
    assert meteo.densite_air(1013.25, 15, 0) == pytest.approx(1.225, abs=0.001)
    assert meteo.pression_mer(950, 15, 500) == pytest.approx(1008, abs=1.5)
    assert [meteo.beaufort(v) for v in (0, 10, 40)] == [0, 5, 12]
    assert [meteo.point_cardinal(d) for d in (0, 359, 45, 270, 337.5)] == ["n", "n", "ne", "o", "nno"]
    assert meteo.moyenne_angles([(350, 1), (10, 1)]) % 360 == pytest.approx(0, abs=1e-6)
    assert meteo.zambretti(1040, 0) == "beau_stable"
    assert meteo.zambretti(985, -3) == "tres_instable"
    assert meteo.zambretti(1010, 2) == "amelioration"
    for p in range(930, 1060):  # aucune pression ne doit sortir des tables
        for d in (-5, 0, 5):
            assert meteo.zambretti(p, d)


def _pluie(s: Station, total: float, quand: datetime) -> None:
    s.recevoir({"rain_total": total}, quand, "test")


def test_pluie() -> None:
    s = Station()
    for i, total in enumerate([210, 210.4, 210.3, 210.4, 211]):  # dont un paquet en retard
        _pluie(s, total, MIDI + timedelta(minutes=i))
    r = s.calculer(MIDI + timedelta(minutes=5))
    for cle in ("rain_today", "rain_1h", "rain_24h", "rain_week", "rain_month", "rain_year", "rain_event"):
        assert r[cle] == pytest.approx(1), cle
    assert r["rain_rate"] == pytest.approx(6)
    assert r["raining"] is True
    assert r["rain_level"] == "moderee"
    assert r["condition"] == "rainy" or r["condition"] is None

    r = s.calculer(MIDI + timedelta(minutes=30))
    assert r["raining"] is False
    assert r["rain_1h"] == pytest.approx(1)

    _pluie(s, 0.5, MIDI + timedelta(minutes=31))  # pile changée : compteur remis à zéro
    assert s.calculer(MIDI + timedelta(minutes=31))["rain_today"] == pytest.approx(1.5)

    _pluie(s, 0.7, MIDI + timedelta(hours=5))  # nouvel épisode, après un trou de données
    r = s.calculer(MIDI + timedelta(hours=5))
    assert r["rain_event"] == pytest.approx(0.2)
    assert r["raining"] is False  # tombée à un moment inconnu pendant la coupure
    assert r["rain_today"] == pytest.approx(1.7)


def test_changement_de_jour() -> None:
    s = Station()
    soir = datetime(2026, 12, 31, 23, 50, tzinfo=PARIS)  # jeudi, fin d'année
    _pluie(s, 10, soir)
    _pluie(s, 12, soir + timedelta(minutes=5))
    s.recevoir({"temperature": 4.0, "wind_gust": 9.0}, soir + timedelta(minutes=6), "test")
    r = s.calculer(soir + timedelta(minutes=15))
    assert r["rain_today"] == 0
    assert r["rain_yesterday"] == 2
    assert r["temperature_max_yesterday"] == 4
    assert r["wind_gust_max_yesterday"] == 9
    assert "temperature_max_today" not in r
    assert r["rain_month"] == r["rain_year"] == 0
    assert r["rain_week"] == 2  # la semaine continue
    assert r["rain_24h"] == 2
    assert r["record_rain_day_max"] == 2
    r = s.calculer(soir + timedelta(days=4))
    assert r["rain_week"] == 0
    assert "rain_yesterday" not in r  # la veille n'a pas été mesurée
    assert r["dry_days"] == 4


def test_tendances_et_vent() -> None:
    s = Station()
    for m in range(0, 181, 5):
        s.recevoir(
            {"pressure": 1010 - m / 45, "temperature": 5.0, "humidity": 80, "wind_speed": 4, "wind_gust": 14}
            | {"wind_direction": 350 if m % 10 else 10},
            MIDI + timedelta(minutes=m),
            "test",
        )
    r = s.calculer(MIDI + timedelta(minutes=180))
    assert r["pressure_change_3h"] == pytest.approx(-4)
    assert r["pressure_trend"] == "baisse_rapide"
    assert r["pressure_drop"] is True
    assert r["wind_speed_10m"] == 4
    assert r["strong_wind"] is True
    assert r["storm"] is False
    assert min(r["wind_direction_10m"], 360 - r["wind_direction_10m"]) < 11
    assert r["feels_like"] < 5


def test_doublons_et_retards() -> None:
    s = Station()
    assert s.recevoir({"temperature": 5}, MIDI, "a", empreinte="x")
    assert not s.recevoir({"temperature": 5}, MIDI + timedelta(seconds=9), "b", empreinte="x")
    assert not s.recevoir({"temperature": 9}, MIDI - timedelta(hours=1), "b", empreinte="y")
    assert s.valeurs["temperature"] == 5
    assert s.en_ligne(MIDI + timedelta(minutes=9))
    assert not s.en_ligne(MIDI + timedelta(minutes=11))


def test_soleil() -> None:
    s = Station(elevation_soleil=lambda _: 40)
    for i in range(61):
        s.recevoir({"illuminance": 90000}, MIDI + timedelta(minutes=i), "test")
    r = s.calculer(MIDI + timedelta(minutes=60))
    assert r["sunshine_today"] == pytest.approx(60)
    assert r["solar_energy_today"] == pytest.approx(90000 / 126.7 / 1000)
    assert r["sky"] == "soleil"
    assert r["condition"] == "sunny"


def test_sauvegarde() -> None:
    s = Station()
    _pluie(s, 10, MIDI)
    _pluie(s, 11, MIDI + timedelta(minutes=5))
    s.recevoir({"temperature": 3.0}, MIDI + timedelta(minutes=5), "test")
    copie = Station()
    copie.importer(s.exporter())
    assert copie.exporter() == s.exporter()
    _pluie(copie, 11.5, MIDI + timedelta(minutes=10))  # le cumul continue après un redémarrage
    assert copie.calculer(MIDI + timedelta(minutes=10))["rain_today"] == pytest.approx(1.5)


def test_zigbee_silencieux() -> None:
    """En Zigbee, sans changement, rien n'est envoyé : les valeurs restent valables."""
    s = Station(sur_changement=True)
    debut = MIDI
    s.recevoir({"temperature": 20.0, "wind_speed": 2.0, "wind_gust": 3.0}, debut, "x")
    r = s.calculer(debut + timedelta(minutes=50))
    assert r["online"]
    assert r["wind_speed_10m"] == 2
    assert not s.calculer(debut + timedelta(hours=3))["online"]
