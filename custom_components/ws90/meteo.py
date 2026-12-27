"""Formules météo. Températures en °C, vent en m/s, pressions en hPa, pluie en mm."""

from __future__ import annotations

import math

POINTS = ["n", "nne", "ne", "ene", "e", "ese", "se", "sse", "s", "sso", "so", "oso", "o", "ono", "no", "nno"]
_BEAUFORT = [0.3, 1.6, 3.4, 5.5, 8.0, 10.8, 13.9, 17.2, 20.8, 24.5, 28.5, 32.7]
LUX_PAR_WATT = 126.7  # conversion usuelle pour la lumière du soleil


def pression_saturante(t: float) -> float:
    """Pression de vapeur saturante (Magnus)."""
    return 6.112 * math.exp(17.62 * t / (243.12 + t))


def pression_vapeur(t: float, hum: float) -> float:
    return hum / 100 * pression_saturante(t)


def deficit_vapeur(t: float, hum: float) -> float:
    """Déficit de pression de vapeur, en kPa."""
    return (pression_saturante(t) - pression_vapeur(t, hum)) / 10


def humidite_absolue(t: float, hum: float) -> float:
    """En g/m³."""
    return 216.7 * pression_vapeur(t, hum) / (273.15 + t)


def point_rosee(t: float, hum: float) -> float:
    a = math.log(max(hum, 1) / 100) + 17.62 * t / (243.12 + t)
    return 243.12 * a / (17.62 - a)


def point_gelee(t: float, rosee: float) -> float:
    """Température de dépôt du givre ; égale au point de rosée au-dessus de 0 °C."""
    if rosee >= 0:
        return rosee
    e = math.log(pression_saturante(rosee) / 6.112)
    return 272.62 * e / (22.46 - e)


def thermometre_mouille(t: float, hum: float) -> float:
    """Approximation de Stull (2011)."""
    return (
        t * math.atan(0.151977 * math.sqrt(hum + 8.313659))
        + math.atan(t + hum)
        - math.atan(hum - 1.676331)
        + 0.00391838 * hum**1.5 * math.atan(0.023101 * hum)
        - 4.686035
    )


def refroidissement_eolien(t: float, vent: float) -> float:
    kmh = vent * 3.6
    if t > 10 or kmh < 4.8:
        return t
    f = kmh**0.16
    return min(t, 13.12 + 0.6215 * t - 11.37 * f + 0.3965 * t * f)


def humidex(t: float, hum: float) -> float:
    if t < 20:
        return t
    return max(t, t + 5 / 9 * (pression_vapeur(t, hum) - 10))


def indice_chaleur(t: float, hum: float) -> float:
    """Heat index de la NOAA ; égal à la température sous 27 °C."""
    if t < 27 or hum < 40:
        return t
    f = t * 9 / 5 + 32
    hi = (
        -42.379
        + 2.04901523 * f
        + 10.14333127 * hum
        - 0.22475541 * f * hum
        - 6.83783e-3 * f * f
        - 5.481717e-2 * hum * hum
        + 1.22874e-3 * f * f * hum
        + 8.5282e-4 * f * hum * hum
        - 1.99e-6 * f * f * hum * hum
    )
    return max(t, (hi - 32) * 5 / 9)


def ressenti(t: float, hum: float, vent: float) -> float:
    """Refroidissement éolien par temps froid, humidex par temps chaud."""
    return refroidissement_eolien(t, vent) if t <= 10 else humidex(t, hum)


def temperature_apparente(t: float, hum: float, vent: float) -> float:
    """Température apparente de Steadman (service météo australien)."""
    return t + 0.33 * pression_vapeur(t, hum) - 0.7 * vent - 4


def pression_mer(p: float, t: float, altitude: float) -> float:
    return p * (1 - 0.0065 * altitude / (t + 0.0065 * altitude + 273.15)) ** -5.257


def densite_air(p: float, t: float, hum: float) -> float:
    e = pression_vapeur(t, hum)
    return ((p - e) * 100 / 287.058 + e * 100 / 461.495) / (t + 273.15)


def base_nuages(t: float, rosee: float) -> float:
    """Hauteur estimée de la base des cumulus au-dessus de la station, en m."""
    return max(0.0, 125 * (t - rosee))


def beaufort(vent: float) -> int:
    return next((i for i, seuil in enumerate(_BEAUFORT) if vent < seuil), 12)


def point_cardinal(degres: float) -> str:
    return POINTS[round(degres % 360 / 22.5) % 16]


def moyenne_angles(angles: list[tuple[float, float]]) -> float | None:
    """Moyenne vectorielle de (angle, poids) ; None si le vent n'a pas de direction nette."""
    x = sum(p * math.cos(math.radians(a)) for a, p in angles)
    y = sum(p * math.sin(math.radians(a)) for a, p in angles)
    if math.hypot(x, y) < 1e-6:
        return None
    return math.degrees(math.atan2(y, x)) % 360


def niveau(valeur: float, seuils: list[tuple[float, str]], dernier: str) -> str:
    return next((nom for seuil, nom in seuils if valeur < seuil), dernier)


def niveau_uv(uv: float) -> str:
    return niveau(uv, [(3, "faible"), (6, "modere"), (8, "eleve"), (11, "tres_eleve")], "extreme")


def niveau_humidex(h: float) -> str:
    return niveau(h, [(30, "confortable"), (40, "inconfort"), (45, "fort_inconfort")], "danger")


def niveau_rosee(r: float) -> str:
    return niveau(r, [(10, "sec"), (16, "confortable"), (21, "lourd")], "etouffant")


def niveau_pluie(mmh: float) -> str:
    return niveau(mmh, [(0.05, "aucune"), (2.5, "faible"), (7.6, "moderee"), (50, "forte")], "violente")


def irradiance_ciel_clair(elevation: float) -> float:
    """Rayonnement global théorique par ciel clair, en W/m²."""
    if elevation <= 0:
        return 0.0
    return 1080 * math.sin(math.radians(elevation)) ** 1.25


def seuil_soleil(elevation: float, jour_annee: int) -> float | None:
    """Rayonnement au-delà duquel « il fait soleil » (méthode Météo-France) ; None si soleil trop bas."""
    if elevation < 3:
        return None
    return (0.73 + 0.06 * math.cos(math.radians(360 * jour_annee / 365))) * irradiance_ciel_clair(elevation)


def etat_ciel(lux: float, elevation: float) -> str:
    if elevation < -0.833:
        return "nuit"
    if elevation < 5:
        return "crepuscule"
    part = lux / LUX_PAR_WATT / irradiance_ciel_clair(elevation)
    return niveau(part, [(0.12, "tres_sombre"), (0.35, "couvert"), (0.65, "eclaircies")], "soleil")


def tendance(delta: float) -> str:
    return niveau(
        delta,
        [(-3, "baisse_rapide"), (-1, "baisse"), (1, "stable"), (3, "hausse")],
        "hausse_rapide",
    )


# Tables de Zambretti (1915), regroupées en dix prévisions courtes.
_BAISSE = (
    "beau_stable beau beau_degradation averses_a_venir averses_a_venir "
    "pluie_a_venir pluie_a_venir instable tres_instable"
)
_STABLE = "beau_stable beau beau averses averses variable instable instable tres_instable tempete"
_HAUSSE = (
    "beau_stable beau amelioration amelioration amelioration amelioration variable "
    "instable instable instable tres_instable tempete tempete"
)


def zambretti(p_mer: float, delta_3h: float) -> str:
    """Prévision empirique à 12 h, d'après la pression au niveau de la mer et sa tendance."""
    if delta_3h <= -1.6:
        table, z = _BAISSE.split(), 127 - 0.12 * p_mer - 1
    elif delta_3h >= 1.6:
        table, z = _HAUSSE.split(), 185 - 0.16 * p_mer - 20
    else:
        table, z = _STABLE.split(), 144 - 0.13 * p_mer - 10
    return table[min(max(round(z), 0), len(table) - 1)]
