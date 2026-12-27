"""Assistant de configuration."""

from __future__ import annotations

import asyncio
from typing import Any

import voluptuous as vol

from homeassistant.components.bluetooth import BluetoothServiceInfoBleak, async_discovered_service_info
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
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
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .const import CONF_ALTITUDE, DOMAIN, UUID_BTHOME
from .decode import decoder, est_ws90
from .sources import (
    ErreurAuth,
    ErreurConnexion,
    SourceReseau,
    StationAbsente,
    nettoyer_hote,
    normaliser_mac,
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


def _est_station(infos: BluetoothServiceInfoBleak) -> bool:
    brut = infos.service_data.get(UUID_BTHOME)
    return est_ws90(infos.name, (decoder(brut) if brut else None) or {})


class WS90ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Trouve la station en Bluetooth ou par un appareil du réseau."""

    VERSION = 1

    def __init__(self) -> None:
        self._mac = ""
        self._hote: str | None = None
        self._mot_de_passe: str | None = None
        self._trouvees: dict[str, str | None] = {}  # adresse -> hôte (None : Bluetooth)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> WS90OptionsFlow:
        return WS90OptionsFlow()

    # ---- découverte automatique ----

    async def async_step_bluetooth(self, discovery_info: BluetoothServiceInfoBleak) -> ConfigFlowResult:
        if not _est_station(discovery_info):
            return self.async_abort(reason="not_supported")
        self._mac = normaliser_mac(discovery_info.address)
        await self.async_set_unique_id(self._mac)
        self._abort_if_unique_id_configured()
        return await self.async_step_confirm()

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        """Un appareil Shelly est apparu sur le réseau : relaie-t-il une WS90 ?"""
        self._async_abort_entries_match({CONF_HOST: discovery_info.host})
        stations, _ = await _stations_reseau(self.hass, discovery_info.host, None)
        if not stations:
            return self.async_abort(reason="no_station")
        self._mac, self._hote = stations[0], discovery_info.host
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
            description_placeholders={"mac": self._mac, "source": self._hote or "Bluetooth"},
        )

    # ---- ajout manuel ----

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Cherche partout, puis propose ce qui a été trouvé."""
        if user_input is not None:
            if user_input[CONF_ADDRESS] == MANUEL:
                return await self.async_step_host()
            self._mac = user_input[CONF_ADDRESS]
            self._hote = self._trouvees[self._mac]
            return await self._terminer()

        hotes = {
            hote for entry in self.hass.config_entries.async_entries("shelly") if (hote := entry.data.get(CONF_HOST))
        }
        resultats = await asyncio.gather(*(_stations_reseau(self.hass, h, None) for h in hotes))
        for hote, (stations, _) in zip(hotes, resultats, strict=True):
            self._trouvees.update(dict.fromkeys(stations, hote))
        for infos in async_discovered_service_info(self.hass, False):
            if _est_station(infos):  # le Bluetooth direct est préféré au relais
                self._trouvees[normaliser_mac(infos.address)] = None
        deja = self._async_current_ids(include_ignore=False)
        self._trouvees = {mac: hote for mac, hote in self._trouvees.items() if mac not in deja}
        if not self._trouvees:
            return await self.async_step_host()
        options = [
            SelectOptionDict(value=mac, label=f"WS90 {mac} ({hote or 'Bluetooth'})")
            for mac, hote in self._trouvees.items()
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


class WS90OptionsFlow(OptionsFlow):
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
