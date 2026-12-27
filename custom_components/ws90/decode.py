"""Décodage des annonces Bluetooth BTHome v2 de la WS90 (https://bthome.io/format/)."""

from __future__ import annotations

from typing import NamedTuple


class _Objet(NamedTuple):
    cle: str | None  # None : objet reconnu mais inutilisé ; sa taille permet de lire la suite
    taille: int
    signe: bool = False
    facteur: float = 1


OBJETS: dict[int, _Objet] = {
    0x00: _Objet("packet_id", 1),
    0x01: _Objet("battery", 1),
    0x02: _Objet("temperature", 2, True, 0.01),
    0x03: _Objet("humidity", 2, False, 0.01),
    0x04: _Objet("pressure", 3, False, 0.01),
    0x05: _Objet("illuminance", 3, False, 0.01),
    0x08: _Objet("dew_point", 2, True, 0.01),
    0x0C: _Objet("voltage", 2, False, 0.001),
    0x20: _Objet("rain_sensor", 1),
    0x2E: _Objet("humidity", 1),
    0x3A: _Objet("button", 1),
    0x44: _Objet("wind_speed", 2, False, 0.01),
    0x45: _Objet("temperature", 2, True, 0.1),
    0x46: _Objet("uv_index", 1, False, 0.1),
    0x5E: _Objet("wind_direction", 2, False, 0.01),
    0x5F: _Objet("rain_total", 2, False, 0.1),
    0xF0: _Objet(None, 2),
    0xF1: _Objet("firmware", 4),
    0xF2: _Objet("firmware", 3),
}

# La WS90 envoie deux fois ces objets dans un même paquet : moyenne puis rafale.
_SECONDE = {0x44: "wind_gust", 0x5E: "gust_direction"}


def cle_objet(identifiant: int, occurrence: int = 0) -> str | None:
    """Donne le nom de mesure d'un objet BTHome."""
    if occurrence:
        return _SECONDE.get(identifiant) if occurrence == 1 else None
    objet = OBJETS.get(identifiant)
    return objet.cle if objet else None


def decoder(donnees: bytes) -> dict[str, float | str] | None:
    """Décode les données de service 0xFCD2 ; None si chiffrées ou d'une autre version."""
    if len(donnees) < 2 or donnees[0] & 0x01 or donnees[0] >> 5 != 2:
        return None
    lecture: dict[str, float | str] = {}
    vus: dict[int, int] = {}
    i = 1
    while i < len(donnees):
        identifiant = donnees[i]
        i += 1
        objet = OBJETS.get(identifiant)
        if objet is None or i + objet.taille > len(donnees):
            break  # taille inconnue ou paquet tronqué : on garde ce qui est déjà lu
        brut = donnees[i : i + objet.taille]
        i += objet.taille
        cle = cle_objet(identifiant, vus.get(identifiant, 0))
        vus[identifiant] = vus.get(identifiant, 0) + 1
        if cle is None:
            continue
        if cle == "firmware":
            lecture[cle] = ".".join(str(o) for o in reversed(brut))
        else:
            valeur = int.from_bytes(brut, "little", signed=objet.signe)
            lecture[cle] = round(valeur * objet.facteur, 3)
    return lecture


def est_ws90(nom: str | None, lecture: dict) -> bool:
    """Reconnaît la station à son nom, ou à des mesures qu'aucun autre capteur n'envoie."""
    if (nom or "").upper().startswith("SBWS"):
        return True
    return "rain_total" in lecture or ("wind_speed" in lecture and "wind_gust" in lecture)
