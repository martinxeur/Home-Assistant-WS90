"""Constantes de l'intégration WS90."""

from typing import Final

DOMAIN: Final = "ws90"
CONF_ALTITUDE: Final = "altitude"
FABRICANT: Final = "Shelly / Ecowitt"
MODELE: Final = "WS90 (SBWS-90CM)"
SUJET_SERVEUR: Final = "meteo-ws90/+/etat"  # publié par le logiciel « Météo WS90 »
PORT_SERVEUR: Final = 8190  # logiciel « Météo WS90 »
NOM_ZIGBEE: Final = "Zigbee2MQTT"
MUETTE_APRES: Final = 600  # secondes sans donnée avant de déclarer la station hors ligne
MUETTE_APRES_ZIGBEE: Final = 7500  # en Zigbee, une mesure stable n'est renvoyée qu'une fois par heure
URL_FRONTEND: Final = "/ws90_frontend"
