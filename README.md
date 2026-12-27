<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="custom_components/ws90/brand/dark_logo@2x.png">
    <img src="custom_components/ws90/brand/logo@2x.png" alt="WS90, station météo" width="420">
  </picture>
</p>

<p align="center">
  Relie la station météo <b>Shelly Ecowitt WS90</b> à Home Assistant par MQTT, sans cloud :<br>
  une centaine d'entités, une carte animée et un tableau de bord prêt à l'emploi.
</p>

![Tableau de bord par temps ensoleillé](docs/tableau-de-bord.png)

| Il pleut | La nuit |
|---|---|
| ![Carte par temps de pluie](docs/pluie.png) | ![Carte la nuit](docs/nuit.png) |

*Captures faites avec des données d'exemple.*

## Installation

Il faut Home Assistant **2026.10** ou plus récent.

### 1. Fais arriver la station en MQTT

Un seul de ces moyens suffit.

- **Zigbee2MQTT (conseillé)** : si ta WS90 est déjà dans Zigbee2MQTT, il n'y a rien à préparer, passe à l'étape 2.
- **Un appareil Shelly** (Plus, Pro, Gen3, Gen4 ou BLU Gateway) auquel la WS90 est ajoutée en Bluetooth dans l'application Shelly. Ouvre sa page web (son adresse IP dans un navigateur), va dans les réglages **MQTT**, active-le, mets l'adresse de Home Assistant suivie de `:1883`, un utilisateur et son mot de passe, puis enregistre et redémarre l'appareil. L'option « RPC » de cette page doit rester activée.
- **Le serveur « Météo WS90 »**, version 1.2 ou plus récente : sur sa page, **Connexion et réglages → MQTT**.

Il faut aussi l'intégration **MQTT** de Home Assistant et un broker, par exemple **Mosquitto broker** (**Paramètres → Applications**). Avec Zigbee2MQTT, tu les as normalement déjà.

### 2. Installe l'intégration

1. **Paramètres → Marketplace → Ajouter grâce à un lien**, puis colle :

   ```
   https://github.com/martinxeur/Home-Assistant-WS90
   ```

   Type : **Intégration**. Home Assistant demande de connecter un compte GitHub la première fois : c'est obligatoire pour ajouter un dépôt par son lien.
2. **Installer**, puis **redémarre Home Assistant**.
3. **Paramètres → Appareils et services** : la station apparaît toute seule dans « Découvert ». Sinon : **Ajouter une intégration → Shelly Ecowitt WS90**.

Sur une version sans Marketplace, le même dépôt s'ajoute dans HACS : ⋮ → **Dépôts personnalisés**, type **Intégration**.

> Le message « Cette intégration ne prend pas en charge la configuration via l'interface utilisateur » veut dire que l'intégration n'est pas encore installée, ou que Home Assistant n'a pas été redémarré.

<details>
<summary>Installation à la main</summary>

Copie le dossier `custom_components/ws90` de ce dépôt dans le dossier `custom_components` de Home Assistant (à côté de `configuration.yaml`), puis redémarre.
</details>

## D'où viennent les mesures

Home Assistant lit la station par **MQTT**, sans jamais utiliser son propre Bluetooth :

- **avec Zigbee2MQTT**, l'intégration suit directement les messages de la station, même si tu la renommes. Une valeur qui ne change pas n'est renvoyée qu'environ une fois par heure : la station n'est donc déclarée hors ligne qu'après 2 h de silence. Les appuis sur son bouton et la puissance du signal en dBm n'existent pas dans ce mode ; la qualité du lien Zigbee les remplace ;
- **avec un appareil Shelly**, elle repère ceux qui reçoivent la station et les interroge toutes les 5 secondes, sans changer leurs réglages.

L'appareil créé par Zigbee2MQTT reste en place : l'intégration en ajoute un second, « Station WS90 », avec les cumuls, les records, la prévision et la carte.

Dans **Paramètres → Appareils et services → WS90 → Configurer**, on peut corriger l'altitude, et donner l'adresse IP d'un appareil Shelly ou du serveur « Météo WS90 » pour le lire directement si MQTT n'est pas disponible.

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
- Signal radio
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

- **La station n'est pas trouvée** : en Zigbee, vérifie qu'elle apparaît dans Zigbee2MQTT avec le modèle « WS90 ». Avec un appareil Shelly, vérifie que la station est dans l'application Shelly et que l'appareil indique « connecté » dans ses réglages MQTT.
- **La carte n'apparaît pas** : recharge la page avec Ctrl + F5. Sur téléphone, ferme et rouvre l'application.
- **Autre chose** : ouvre un [ticket](https://github.com/martinxeur/Home-Assistant-WS90/issues) avec le fichier de diagnostic (WS90 → ⋮ → Télécharger les diagnostics). L'adresse de la station, l'adresse réseau et le mot de passe y sont masqués.
