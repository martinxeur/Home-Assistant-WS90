<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/ws90/brand/dark_logo@2x.png">
    <img src="custom_components/ws90/brand/logo@2x.png" alt="WS90, station météo" width="420">
  </picture>
</p>

<p align="center">
  Relie la station météo <b>Shelly Ecowitt WS90</b> à Home Assistant, sans cloud :<br>
  une centaine d'entités, une carte animée et un tableau de bord prêt à l'emploi.
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=martinxeur&repository=Home-Assistant-WS90&category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Ouvrir ce dépôt dans HACS"></a>
</p>

![Tableau de bord par temps ensoleillé](docs/tableau-de-bord.png)

| Il pleut | La nuit |
|---|---|
| ![Carte par temps de pluie](docs/pluie.png) | ![Carte la nuit](docs/nuit.png) |

*Captures faites avec des données d'exemple.*

## Installation

Il faut Home Assistant **2026.10** ou plus récent.

Il faut aussi [HACS](https://hacs.xyz/docs/use/). Fais les étapes **dans l'ordre** :

1. **Ajoute le dépôt dans HACS**, avec ce bouton :

   [![Ouvrir ce dépôt dans HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=martinxeur&repository=Home-Assistant-WS90&category=integration)

   Ou à la main : **HACS** → menu ⋮ → **Dépôts personnalisés** → colle `https://github.com/martinxeur/Home-Assistant-WS90`, type **Intégration**. L'adresse se colle dans HACS, pas dans la boutique des modules complémentaires.
2. Sur la page « Shelly Ecowitt WS90 » dans HACS, clique sur **Télécharger**.
3. **Redémarre Home Assistant.**
4. **Ajoute la station**, avec ce bouton :

   [![Ajouter l'intégration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=ws90)

   Ou à la main : **Paramètres → Appareils et services → Ajouter une intégration → Shelly Ecowitt WS90**. La station est souvent déjà proposée dans « Découvert ».

> Le message « Cette intégration ne prend pas en charge la configuration via l'interface utilisateur » veut dire que les étapes 1 à 3 ne sont pas terminées.

<details>
<summary>Sans HACS</summary>

Copie le dossier `custom_components/ws90` de ce dépôt dans le dossier `custom_components` de Home Assistant (à côté de `configuration.yaml`), puis redémarre.
</details>

## D'où viennent les mesures

Un seul de ces moyens suffit. On peut combiner le Bluetooth et une adresse réseau : les doublons sont écartés.

| Moyen | Ce qu'il faut |
|---|---|
| **Bluetooth** | Un adaptateur Bluetooth sur Home Assistant, ou un relais Bluetooth ESPHome ou Shelly, à portée de la station. Rien à régler. |
| **Appareil Shelly** | Un Shelly Plus, Pro, Gen3, Gen4 ou BLU Gateway auquel la WS90 est ajoutée dans l'application Shelly. Donne son adresse IP. |
| **Serveur « Météo WS90 »** | L'adresse de la machine où il tourne, par exemple `192.168.1.50:8190`. |

L'adresse, le mot de passe éventuel du Shelly et l'altitude se changent dans **Paramètres → Appareils et services → WS90 → Configurer**.

> Home Assistant peut aussi proposer la station sous le nom **BTHome**. Tu peux l'ignorer : cette intégration lit les mêmes données et en tire davantage.

## Le tableau de bord

**Paramètres → Tableaux de bord → Ajouter un tableau de bord → Station WS90**. Il se construit tout seul, avec trois pages : la météo, toutes les mesures et les graphiques.

Pour mettre seulement la carte dans un tableau de bord existant, choisis **Station WS90** dans la liste des cartes, ou :

```yaml
type: custom:ws90-card
# charts: false      # sans les graphiques
```

<p align="center"><img src="docs/mobile.png" alt="La carte sur téléphone" width="300"></p>

## Toutes les entités

![Toutes les mesures](docs/mesures.png)

<details>
<summary><b>Alertes</b> (9)</summary>

- Il pleut
- Vent fort
- Tempête
- Risque de givre
- Il gèle
- Risque de brouillard
- Forte chaleur
- UV élevés
- Chute rapide de la pression
</details>

<details>
<summary><b>Température</b> (17)</summary>

- Température
- Température ressentie
- Température mini du jour
- Température maxi du jour
- Amplitude thermique du jour
- Ressenti mini du jour
- Ressenti maxi du jour
- Évolution de température sur 1 h
- Évolution de température sur 24 h
- Température mini d'hier
- Température maxi d'hier
- Refroidissement éolien
- Humidex
- Confort (humidex)
- Indice de chaleur
- Température apparente (Steadman)
- Thermomètre mouillé
</details>

<details>
<summary><b>Humidité</b> (9)</summary>

- Humidité
- Point de rosée
- Sensation d'humidité
- Point de gelée
- Humidité mini du jour
- Humidité maxi du jour
- Humidité absolue
- Pression de vapeur
- Déficit de pression de vapeur
</details>

<details>
<summary><b>Vent</b> (14)</summary>

- Vent
- Rafale
- Direction du vent
- Provenance du vent
- Force du vent (Beaufort)
- Description du vent
- Vent moyen sur 10 min
- Rafale maxi sur 10 min
- Direction moyenne sur 10 min
- Direction de la rafale (si la station l’envoie)
- Facteur de rafale
- Vent maxi du jour
- Rafale maxi du jour
- Rafale maxi d'hier
</details>

<details>
<summary><b>Pluie</b> (15)</summary>

- Capteur de pluie mouillé
- Intensité de la pluie
- Type de pluie
- Pluie aujourd'hui
- Pluie sur 1 h
- Pluie sur 24 h
- Pluie du dernier épisode
- Pluie d'hier
- Pluie cette semaine
- Pluie ce mois-ci
- Pluie cette année
- Cumul total de pluie
- Intensité maxi du jour
- Dernière pluie
- Jours sans pluie
</details>

<details>
<summary><b>Pression et prévision</b> (9)</summary>

- Prévision locale (Zambretti)
- Tendance de la pression
- Pression au niveau de la mer
- Pression à la station
- Évolution de pression sur 1 h
- Évolution de pression sur 3 h
- Pression mini du jour
- Pression maxi du jour
- Densité de l'air
</details>

<details>
<summary><b>Soleil et ciel</b> (11)</summary>

- État du ciel (estimé)
- Il fait jour
- Luminosité
- Rayonnement solaire (estimé)
- Indice UV
- Niveau UV
- Indice UV maxi du jour
- Luminosité maxi du jour
- Ensoleillement du jour (estimé)
- Énergie solaire du jour (estimée)
- Base des nuages (estimée)
</details>

<details>
<summary><b>Records</b> (6)</summary>

- Record de chaleur
- Record de froid
- Record de rafale
- Record de pluie en un jour
- Remettre à zéro les records
- Remettre à zéro les extrêmes du jour
</details>

<details>
<summary><b>Station</b> (9)</summary>

- Station connectée
- Batterie
- Batterie faible
- Tension du supercondensateur
- Signal Bluetooth
- Dernières données reçues
- Source des données
- Paquets reçus
- Bouton de la station
</details>

Plus une entité **Météo**, utilisable avec les cartes météo de Home Assistant et les assistants vocaux.

## À savoir

- **Certaines mesures ont besoin de temps.** Tendances et prévision : jusqu'à 3 h. Valeurs d'hier : le lendemain. D'ici là, elles affichent « Inconnu ».
- **Les cumuls de pluie commencent à l'installation**, sauf « Cumul total », qui est le compteur de la station.
- **« Il pleut » se base sur le compteur de pluie**, car le capteur de la WS90 reste mouillé longtemps après l'averse.
- **Les mesures marquées « estimé » sont calculées**, à partir de la luminosité surtout. Elles donnent un bon ordre de grandeur, pas une valeur de laboratoire.
- **La prévision (Zambretti) est locale** : elle vient seulement de la pression et de sa tendance. L'entité météo n'a donc pas de prévision jour par jour.
- Sans données pendant 10 minutes, les mesures instantanées passent en « Indisponible » et la carte le signale.

## Un problème ?

- **La station n'est pas trouvée** : vérifie qu'elle apparaît dans l'application Shelly, puis donne l'adresse du Shelly qui la reçoit.
- **La carte n'apparaît pas** : recharge la page avec Ctrl + F5. Sur téléphone, ferme et rouvre l'application.
- **Autre chose** : ouvre un [ticket](https://github.com/martinxeur/Home-Assistant-WS90/issues) avec le fichier de diagnostic (WS90 → ⋮ → Télécharger les diagnostics). L'adresse de la station, l'adresse réseau et le mot de passe y sont masqués.
