#!/usr/bin/env bash
# Banc des routes générées : captures de TOUS les autres parcours sur relief réel (packs Cols célèbres et Tours
# célèbres, hors les 4 parcours de référence qui ont leur étape avec roulage), même script des deux côtés :
#   bash routes_autres.sh COTE SORTIE
# Demande du propriétaire du 3/12 (« revérifie toutes les routes générées à partir d'une topographie réelle »),
# après la route absente du Tour du lac d'Annecy. Captures en medium aux points tirés du parcours (tour_visuel --auto).
set -u
COTE="$1"; OUT="$2"
BASE="${ROUTES_PILE:-$HOME/mesures-2026-11-01-auto/routes-pile}"
GODOT="${GODOT:-$HOME/Applications/godot/Godot_v4.7.2-stable_linux.x86_64}"
mkdir -p "$OUT"
echo "Côté : $COTE ; tête : $(git rev-parse --short HEAD)" | tee "$OUT/parcours.txt"
n=0; env=0; ko=0
for W in "$BASE/mondes-$COTE"/*.world; do
  id=$(basename "$W" .world)
  case "$id" in alpe-d-huez|ballon-d-alsace|tour-du-lac-d-annecy|biomes-paysages) continue ;; esac
  n=$((n + 1))
  python engine/tests/tour_visuel.py --godot "$GODOT" --world "$W" --auto --quality medium --native \
    --out "$OUT/captures/$id" > "$OUT/$id.log" 2>&1
  rc=$?
  echo "$id : captures code $rc ($(ls "$OUT/captures/$id"/*.jpg "$OUT/captures/$id"/*/*.jpg 2>/dev/null | wc -l) images)" \
    | tee -a "$OUT/parcours.txt"
  [ $rc -eq 2 ] && env=$((env + 1))
  [ $rc -eq 1 ] && ko=$((ko + 1))
done
echo "parcours : $n ; en échec : $ko ; environnement : $env" | tee -a "$OUT/parcours.txt"
[ $n -eq 0 ] && { echo "ENVIRONNEMENT : aucun autre parcours compilé dans mondes-$COTE"; exit 2; }
[ $ko -gt 0 ] && exit 1
[ $env -eq $n ] && exit 2
exit 0
