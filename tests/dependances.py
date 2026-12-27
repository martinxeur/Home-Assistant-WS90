"""Affiche les paquets demandés par les composants Home Assistant utilisés, aux versions attendues."""

import json
from pathlib import Path

import homeassistant

COMPOSANTS = Path(homeassistant.__file__).parent / "components"
A_VOIR = json.loads((Path(__file__).parent.parent / "custom_components/ws90/manifest.json").read_text())["dependencies"]
A_VOIR.append("bluetooth")  # l'outil de test de Home Assistant le simule toujours, même si on ne l'utilise pas

vus: set[str] = set()
paquets: set[str] = set()
while A_VOIR:
    nom = A_VOIR.pop()
    if nom not in vus:
        vus.add(nom)
        manifeste = json.loads((COMPOSANTS / nom / "manifest.json").read_text())
        paquets.update(manifeste.get("requirements", []))
        A_VOIR += manifeste.get("dependencies", [])
print("\n".join(sorted(paquets)))
