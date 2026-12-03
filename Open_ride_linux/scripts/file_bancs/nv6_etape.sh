#!/usr/bin/env bash
# Une étape du banc NV6 (#1089, ville néon, « Avenue de la Lagune ») :
#   bash nv6_etape.sh QUALITE SORTIE [MONDE]
# QUALITE : low, medium ou high. MONDE : chemin d'un .world (défaut : l'Avenue de la Lagune du jeu, 15 km, écrite
# une fois par la fumée dans le dossier fixe). Roulage à chaud : sim_bench, scénario nominal explicite, 15 min à
# 50 km/h (12,5 km : avenue, front de mer, port, vieux quartier, tours, et la nuit qui tombe), sonde.
# Monde absent : code 2, ENVIRONNEMENT.
set -u
Q="$1"
OUT="$2"
MONDES="${NV6_MONDES:-$HOME/mesures-2026-11-01-auto/mondes-nv6}"
W="${3:-$MONDES/lagune.world}"
if [ -z "$Q" ] || [ ! -d "$W" ]; then
  echo "ENVIRONNEMENT : monde absent ($W) ; lancer d'abord la fumée (nv6_mondes.sh)"
  exit 2
fi
mkdir -p "$OUT"
echo "Parcours : $W ; qualité : $Q ; tête : $(git rev-parse --short HEAD)" | tee "$OUT/parcours.txt"
python engine/tests/sim_bench.py --native --scenario nominal --world "$W" --quality "$Q" --probe \
  --speed-kmh 50 --duration 900 --every 60 --out "$OUT/roule"
