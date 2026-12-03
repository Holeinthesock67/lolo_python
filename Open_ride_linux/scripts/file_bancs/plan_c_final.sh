#!/usr/bin/env bash
# Plan C « Routes du monde » : passage final, une seule entrée de file (nuit du 10 au 11/12 visée).
# Lancé par plan_c_final.toml dans le worktree de la branche (Open_ride_linux/), PYTHONPATH sur ses sources.
# Ne touche ni au jeu installé, ni aux profils, ni à ~/OpenRide/Cache/monde : tout va dans ~/mesures-plan-c.
#   plan_c_final.sh construire SORTIE   # 28 routes : 21 cols, Tour du lac d'Annecy, 6 routes du monde (réseau)
#   plan_c_final.sh controler SORTIE    # pack-check des 3 packs (lot PC1) puis sol sous la chaussée (Godot)
#   plan_c_final.sh presence SORTIE     # route à l'image sur les 28 routes : tour visuel medium tous les 2 km,
#                                         # aux ponts et aux points du paysage (dont Annecy 07 village, 09 arrivée)
#   plan_c_final.sh captures SORTIE     # captures medium des 7 routes (Annecy + 6) en roulant, à 25, 50 et 75 %
set -uo pipefail
shopt -s nullglob   # pack absent (fumée) : aucune route, pas un motif laissé tel quel
ETAPE=$1; SORTIE=$2
# Fumée (PLANC_ONLY="id1,id2", identifiants des recettes) : ces routes seulement, dans un dossier à part pour ne
# jamais mélanger un paquet partiel avec celui de la nuit.
ONLY_IDS=${PLANC_ONLY:-}
BASE=${PLANC_DOSSIER:-~/mesures-plan-c${ONLY_IDS:+-fumee}}   # PLANC_DOSSIER : complément (plan_c_complement.toml)
PAQUET=$BASE/paquet
PACKS_C="cols_celebres tours_celebres routes_du_monde"
SPEED=${PLANC_SPEED_KMH:-60}
mkdir -p "$BASE" "$SORTIE"

construire() {
  # Paquet complet reconstruit hors du jeu ; un parcours refusé est listé, les autres continuent.
  # Compilateur et core de la branche (PYTHONPATH posé par file_bancs), jamais ceux du jeu installé.
  rm -rf "$PAQUET"   # un paquet de la même sorte, jamais un reste d'un passage précédent
  ONLY="$ONLY_IDS" PACKS="$PACKS_C" OPENRIDE_COMPILER="python3 -m openride_compiler" OPENRIDE_PYTHON="$(command -v python3)" bash scripts/build_pack_base.sh "$PAQUET" \
    >"$SORTIE/construction.log" 2>&1
  local rc=$?
  grep -E "REFUSÉ|ÉCHEC|refusé|rangé dans|durée totale" "$SORTIE/construction.log" | tee -a "$SORTIE/resume.txt"
  return $rc
}

controler() {
  local rc=0 p
  # Le sol est contrôlé au relief réel et au relief de séance de l'engine joué (test_herbe_route.gd lit
  # DEFAULT_VISUAL_GRADE) : il doit valoir 1,5 depuis RP1 (#1250), pas l'ancien ×2,5.
  local k; k=$(sed -nE 's/^const DEFAULT_VISUAL_GRADE := ([0-9.]+).*/\1/p' engine/scripts/engine_args.gd)
  echo "relief de séance du code joué : ×$k (attendu ×${PLANC_RELIEF:-1.5})" | tee -a "$SORTIE/resume.txt"
  if [ "$k" != "${PLANC_RELIEF:-1.5}" ]; then
    echo "contrôle arrêté : relief de séance ×$k ; jouer la pile avec #1250 (ou PLANC_RELIEF=$k pour forcer)" \
      | tee -a "$SORTIE/resume.txt"
    return 1
  fi
  for p in $PACKS_C; do
    if [ ! -d "$PAQUET/packs/$p" ]; then
      [ -n "$ONLY_IDS" ] && continue   # fumée : pack sans aucune des routes demandées
      echo "$p : pack absent du paquet" | tee -a "$SORTIE/resume.txt"; rc=1; continue
    fi
    python3 -m openride_compiler pack-check "$p" "$PAQUET/packs/$p" --out "$SORTIE/controle/$p" ${ONLY_IDS:+--only "$ONLY_IDS"} \
      >>"$SORTIE/controle.log" 2>&1 || rc=1
    tail -n 1 "$SORTIE/controle.log" | sed "s/^/$p : /" | tee -a "$SORTIE/resume.txt"
  done
  # Sol : un Godot et un délai de 30 min par route (rPLANC du 3/12 : un seul appel pour les 24 routes a fini sur
  # son délai pendant la Corniche basque, Madère jamais contrôlée, « compte absent »).
  local w name r
  for p in $PACKS_C; do
    for w in "$PAQUET"/packs/"$p"/routes/*.world; do
      [ -f "$w/manifest.json" ] || continue
      name=$(basename "$w" .world)
      python3 scripts/controle_sol_route.py --out "$SORTIE/sol/$name" "$w" >>"$SORTIE/controle.log" 2>&1 || rc=1
      r=$(grep -m1 '^résultat' "$SORTIE/sol/$name/resume.txt" 2>/dev/null || echo "résultat absent")
      echo "sol : $name : $r" | tee -a "$SORTIE/resume.txt"
      grep '^\[ÉCHEC\]' "$SORTIE/sol/$name/resume.txt" 2>/dev/null | cut -c1-300 | sed "s/^/sol : $name : /" \
        | tee -a "$SORTIE/resume.txt"
    done
  done
  return $rc
}

presence() {
  # Tronçons chargés et route devant la caméra, sur tout le tracé de chaque route (Annecy 07 et 09 du 3/12).
  local rc=0 w p
  for p in $PACKS_C; do
    for w in "$PAQUET"/packs/"$p"/routes/*.world; do
      [ -f "$w/manifest.json" ] || continue
      local name; name=$(basename "$w" .world)
      local dir="$SORTIE/presence/$name"; mkdir -p "$dir"
      python3 -I scripts/file_bancs/plan_c_tour.py points "$w" "$dir/tour.json" >/dev/null || { rc=1; continue; }
      python3 engine/tests/tour_visuel.py --native --world "$w" --auto --tour "$dir/tour.json" --quality medium \
        --size 1280x720 --out "$dir" >>"$SORTIE/presence.log" 2>&1 || rc=1
      local v; v=$(python3 -I scripts/file_bancs/plan_c_tour.py verdict "$dir/points.json" 2>&1) || rc=1
      echo "$name : $v" | tee -a "$SORTIE/resume.txt"
    done
  done
  return $rc
}

captures() {
  local rc=0 w
  for w in "$PAQUET"/packs/tours_celebres/routes/*.world "$PAQUET"/packs/routes_du_monde/routes/*.world; do
    [ -f "$w/manifest.json" ] || continue
    local name; name=$(basename "$w" .world)
    local at; at=$(python3 -I -c "import json,sys; L=json.load(open(sys.argv[1]+'/route.json'))['length_m']; \
print(','.join(str(int(L*f)) for f in (0.25,0.5,0.75)))" "$w")
    if ! [[ "$at" =~ ^[0-9]+(,[0-9]+)*$ ]]; then
      echo "$name : longueur illisible, parcours sauté" | tee -a "$SORTIE/resume.txt"; rc=1; continue
    fi
    local last=${at##*,}
    local dur; dur=$(python3 -c "print(round(90 + 1.3 * ($last + 200) / ($SPEED / 3.6)))")
    echo "$name : captures à $at m, $dur s" | tee -a "$SORTIE/resume.txt"
    python3 engine/tests/sim_bench.py --native --scenario nominal --world "$w" --quality medium \
      --speed-kmh "$SPEED" --duration "$dur" --size 1920x1080 --at-m "$at" --out "$SORTIE/captures/$name" \
      >>"$SORTIE/bancs.log" 2>&1 || { rc=1; echo "captures $name en échec" | tee -a "$SORTIE/resume.txt"; }
  done
  return $rc
}

case "$ETAPE" in
  construire) construire ;;
  controler) controler ;;
  presence) presence ;;
  captures) captures ;;
  *) echo "étape inconnue : $ETAPE" >&2; exit 2 ;;
esac
