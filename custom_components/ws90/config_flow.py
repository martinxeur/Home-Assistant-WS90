"""Assistant de configuration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.const import CONF_ADDRESS, CONF_HOST, CONF_PASSWORD
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
from homeassistant.helpers.service_info.mqtt import MqttServiceInfo

from .const import CONF_ALTITUDE, DOMAIN, NOM_ZIGBEE
from .source_mqtt import SourceMqtt
from .sources import (
    ErreurAuth,
    ErreurConnexion,
    SourceReseau,
    StationAbsente,
    est_zigbee,
    nettoyer_hote,
)

MANUEL = "manuel"
_MOT_DE_PASSE = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


async def _stations_reseau(
    hass: HomeAssistant, hote: str, mot_de_passe: str | None, mac: str | None = None
) -> tuple[list[str], str | None]:
    """Renvoie les adresses des WS90 vues par l'hôte, et une clé d'erreur éventuelle."""
    source = SourceReseau(async_get_clientsession(hass), hote, mot_de_passe or None)
    try:
        return sorted({r.mac for r in await source.lire(mac)}), None
    except ErreurAuth:
        return [], "invalid_auth"
    except ErreurConnexion:
        return [], "cannot_connect"
    except StationAbsente:
        return [], "no_station"


async def _stations_mqtt(hass: HomeAssistant) -> tuple[list[str], str | None]:
    """Cherche les WS90 visibles sur le broker ; renvoie aussi l'étape à montrer s'il n'y en a pas."""
    source = SourceMqtt(hass)
    try:
        await source.demarrer()
        await source.attendre_annonces()
        return sorted({r.mac for r in await source.lire()}), None
    except ErreurConnexion:
        return [], "mqtt_absent"
    except StationAbsente:
        return [], "rien"
    finally:
        source.arreter()


class WS90ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Trouve la station par MQTT, ou à une adresse du réseau."""

    VERSION = 1

    def __init__(self) -> None:
        self._mac = ""
        self._hote: str | None = None
        self._mot_de_passe: str | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> WS90OptionsFlow:
        return WS90OptionsFlow()

    # ---- découverte automatique ----

    async def async_step_mqtt(self, discovery_info: MqttServiceInfo) -> ConfigFlowResult:
        """Zigbee2MQTT, un appareil Shelly ou le serveur Météo WS90 s'annonce : connaît-il une WS90 ?"""
        source = SourceMqtt(self.hass)
        if discovery_info.topic.endswith("/online"):
            if discovery_info.payload != "true":
                return self.async_abort(reason="not_supported")
            prefixe = discovery_info.topic.removesuffix("/online")
            try:
                await source.demarrer(prefixe)
                # Son annonce, renvoyée par le broker, prouve que l'abonnement aux réponses est actif.
                await source.attendre_annonces()
                self._mac = (await source.lire())[0].mac
            except ErreurConnexion, StationAbsente:
                return self.async_abort(reason="no_station")
            finally:
                source.arreter()
        elif discovery_info.topic.endswith("/bridge/devices"):
            trouvees = source.recevoir_zigbee(discovery_info.topic, discovery_info.payload)
            if not trouvees:
                return self.async_abort(reason="no_station")
            deja = self._async_current_ids()
            self._mac = next((mac for mac in trouvees if mac not in deja), trouvees[0])
        elif mac := source.recevoir_serveur(discovery_info.payload):
            self._mac = mac
        else:
            return self.async_abort(reason="not_supported")
        await self.async_set_unique_id(self._mac)
        self._abort_if_unique_id_configured()
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self._creer()
        self._set_confirm_only()
        self.context["title_placeholders"] = {"name": f"WS90 {self._mac[-5:]}"}
        return self.async_show_form(
            step_id="confirm",
            description_placeholders={"mac": self._mac, "source": NOM_ZIGBEE if est_zigbee(self._mac) else "MQTT"},
        )

    # ---- ajout manuel ----

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Cherche sur le broker, puis propose ce qui a été trouvé."""
        if user_input is not None:
            if user_input[CONF_ADDRESS] == MANUEL:
                return await self.async_step_host()
            self._mac = user_input[CONF_ADDRESS]
            return await self._terminer()

        trouvees, etape = await _stations_mqtt(self.hass)
        if not trouvees:
            return await (self.async_step_mqtt_absent() if etape == "mqtt_absent" else self.async_step_rien())
        deja = self._async_current_ids(include_ignore=False)
        trouvees = [mac for mac in trouvees if mac not in deja]
        if not trouvees:
            return self.async_abort(reason="already_configured")
        options = [
            SelectOptionDict(value=mac, label=f"WS90 {mac}{f' ({NOM_ZIGBEE})' if est_zigbee(mac) else ''}")
            for mac in trouvees
        ]
        options.append(SelectOptionDict(value=MANUEL, label=MANUEL))
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ADDRESS, default=options[0]["value"]): SelectSelector(
                        SelectSelectorConfig(options=options, mode=SelectSelectorMode.LIST, translation_key="station")
                    )
                }
            ),
        )

    async def async_step_mqtt_absent(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="mqtt_absent", menu_options=["user", "host"])

    async def async_step_rien(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="rien", menu_options=["user", "host"])

    async def async_step_host(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Adresse d'un appareil Shelly relais, ou du serveur « Météo WS90 »."""
        erreurs: dict[str, str] = {}
        if user_input is not None:
            hote = nettoyer_hote(user_input[CONF_HOST])
            self._mot_de_passe = user_input.get(CONF_PASSWORD)
            stations, erreur = await _stations_reseau(self.hass, hote, self._mot_de_passe)
            if stations:
                deja = self._async_current_ids(include_ignore=False)
                self._mac = next((s for s in stations if s not in deja), stations[0])
                self._hote = hote
                return await self._terminer()
            erreurs["base"] = erreur or "no_station"
        return self.async_show_form(
            step_id="host",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_HOST): str, vol.Optional(CONF_PASSWORD): _MOT_DE_PASSE}),
                user_input,
            ),
            errors=erreurs,
        )

    async def _terminer(self) -> ConfigFlowResult:
        entry = await self.async_set_unique_id(self._mac, raise_on_progress=False)
        if entry and self._hote and entry.options.get(CONF_HOST) != self._hote:
            # Station déjà ajoutée : on lui donne cette source réseau en plus.
            self.hass.config_entries.async_update_entry(entry, options={**entry.options, **self._options()})
            self.hass.config_entries.async_schedule_reload(entry.entry_id)
            return self.async_abort(reason="host_added")
        self._abort_if_unique_id_configured()
        return self._creer()

    def _options(self) -> dict[str, Any]:
        options: dict[str, Any] = {}
        if self._hote:
            options[CONF_HOST] = self._hote
        if self._mot_de_passe:
            options[CONF_PASSWORD] = self._mot_de_passe
        return options

    def _creer(self) -> ConfigFlowResult:
        return self.async_create_entry(title="Station WS90", data={CONF_ADDRESS: self._mac}, options=self._options())


class WS90OptionsFlow(OptionsFlowWithReload):
    """Source réseau et altitude, modifiables à tout moment."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        erreurs: dict[str, str] = {}
        if user_input is not None:
            if hote := nettoyer_hote(user_input.get(CONF_HOST) or ""):
                user_input[CONF_HOST] = hote
                _, erreur = await _stations_reseau(
                    self.hass, hote, user_input.get(CONF_PASSWORD), self.config_entry.data[CONF_ADDRESS]
                )
                if erreur:
                    erreurs["base"] = erreur
            else:
                user_input.pop(CONF_HOST, None)
                user_input.pop(CONF_PASSWORD, None)
            if not erreurs:
                return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {
                        vol.Optional(CONF_HOST): str,
                        vol.Optional(CONF_PASSWORD): _MOT_DE_PASSE,
                        vol.Required(CONF_ALTITUDE, default=self.hass.config.elevation): NumberSelector(
                            NumberSelectorConfig(
                                min=-450, max=6000, step=1, unit_of_measurement="m", mode=NumberSelectorMode.BOX
                            )
                        ),
                    }
                ),
                user_input or dict(self.config_entry.options),
            ),
            errors=erreurs,
        )
