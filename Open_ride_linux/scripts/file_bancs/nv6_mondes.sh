#!/usr/bin/env bash
# Banc NV6 (#1089) : écrit UNE FOIS l'Avenue de la Lagune du jeu (15 km) dans un dossier fixe, et y copie le « Tour
# des nouveaux paysages » installé (référence de main, lecture seule de ~/.local/share/openride/routes). Monde périmé
# (autre longueur que celle de la branche) : réécrit. Rien ne touche ~/OpenRide/Cache/monde.
set -u
MONDES="${NV6_MONDES:-$HOME/mesures-2026-11-01-auto/mondes-nv6}"
ROUTES="${NV6_ROUTES:-$HOME/.local/share/openride/routes}"
mkdir -p "$MONDES"
long() { python3 -c "import json,sys; print(round(json.load(open(sys.argv[1]))['length_m']))" "$1/route.json" 2>/dev/null; }
if [ "$(long "$MONDES/lagune.world")" != "15000" ]; then
  rm -rf "$MONDES/lagune.world"
  python -m openride_compiler.demo_biomes --lagune --title "Avenue de la Lagune" --out "$MONDES" || exit 1
fi
echo "Lagune : $(long "$MONDES/lagune.world") m"
[ "$(long "$MONDES/lagune.world")" = "15000" ] || exit 1
if [ ! -d "$MONDES/demo-biomes-paysages.world" ]; then
  if [ -d "$ROUTES/demo-biomes-paysages.world" ]; then
    cp -a "$ROUTES/demo-biomes-paysages.world" "$MONDES/demo-biomes-paysages.world"
  else
    echo "ABSENT : $ROUTES/demo-biomes-paysages.world : l'étape de référence sortira en ENVIRONNEMENT"
  fi
fi
exit 0
