"""Préparation commune des tests."""

import pytest

MAC = "AA:BB:CC:DD:EE:FF"
# lux 12345.67, pluie non, vent 3.5 m/s, rafale 7.2 m/s, UV 5.3, direction 270°
PAQUET_1 = bytes.fromhex("4000010587d6122000445e0144d00246355e7869")
# batterie 90 %, 1013.25 hPa, rosée -2.5 °C, 3.284 V, 65 %, -1.5 °C, cumul 210 mm
PAQUET_2 = bytes.fromhex("400002015a04cd8b010806ff0cd40c2e4145f1ff5f3408")


@pytest.fixture(autouse=True)
def integrations_perso(enable_custom_integrations):
    """Autorise le dossier custom_components."""


@pytest.fixture(autouse=True)
def bluetooth_factice(enable_bluetooth):
    """Bluetooth simulé."""
