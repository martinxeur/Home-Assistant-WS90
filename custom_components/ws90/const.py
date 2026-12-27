"""Constantes de l'intégration WS90."""

from typing import Final

DOMAIN: Final = "ws90"
CONF_ALTITUDE: Final = "altitude"
FABRICANT: Final = "Shelly / Ecowitt"
MODELE: Final = "WS90 (SBWS-90CM)"
SUJET_SERVEUR: Final = "meteo-ws90/+/etat"  # publié par le logiciel « Météo WS90 »
PORT_SERVEUR: Final = 8190  # logiciel « Météo WS90 »
MUETTE_APRES: Final = 600  # secondes sans donnée avant de déclarer la station hors ligne
URL_FRONTEND: Final = "/ws90_frontend"
