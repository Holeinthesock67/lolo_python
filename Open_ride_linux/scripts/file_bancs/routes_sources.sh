#!/usr/bin/env bash
# Banc de la pile « routes générées » (#984, #1026, #1120, #1073, #1119) : sources communes, préparées UNE FOIS par la
# fumée, puis lues à l'identique par main et par la pile.
#   - traces GPX d'Alpe d'Huez et du Ballon d'Alsace (pack Cols célèbres) et du Tour du lac d'Annecy (recette de #943,
#     reprise de main si #943 y est, sinon de sa branche) : route-pack-build, réseau (Overpass, relief) ;
#   - caches OSM et relief dans un dossier FIXE (OPENRIDE_OSM_CACHE, OPENRIDE_DEM_CACHE) : les compilations des deux
#     côtés tournent ensuite en --offline sur exactement les mêmes données.
# Rien n'est écrit dans ~/OpenRide ni dans ~/OpenRide/Cache/monde. Déjà préparé : gardé.
set -u
BASE="${ROUTES_PILE:-$HOME/mesures-2026-11-01-auto/routes-pile}"
export OPENRIDE_OSM_CACHE="$BASE/cache/osm" OPENRIDE_DEM_CACHE="$BASE/cache/dem"
mkdir -p "$BASE/gpx" "$OPENRIDE_OSM_CACHE" "$OPENRIDE_DEM_CACHE"
PY="${PYTHON:-python}"
rc=0
# Mêmes couches que routes_mondes.sh : la requête Overpass (et donc le nom du fichier en cache) dépend des couches.
LAYERS="route,terrain,biome,segments,water,buildings,vegetation,roads,bridges"

# Cache OSM et relief rempli avec les couches EXACTES des compilations (banc j30a du 30/11 : route-pack-build ne
# demande que les couches du pack, d'où « réponse Overpass absente du cache » en --offline sur les trois traces).
# Une compilation en ligne par trace, une seule fois (repère .cache-rempli-<trace>), monde jeté.
# ROUTES_IDS (facultatif, noms des traces séparés par des espaces, ex. « alpe-d-huez tour-du-lac-d-annecy ») : seulement
# ces parcours (recette courte du 3/12, banc intermédiaire) ; sans lui, tous les parcours des packs.
liste_gpx() {
  if [ -n "${ROUTES_IDS:-}" ]; then
    for id in $ROUTES_IDS; do [ -f "$BASE/gpx/$id.gpx" ] && echo "$BASE/gpx/$id.gpx"; done
  else
    ls "$BASE"/gpx/*.gpx 2>/dev/null
  fi
}

remplir_cache() {
  local g n r=0
  for g in $(liste_gpx); do
    n=$(basename "$g" .gpx)
    [ -f "$BASE/cache/.cache-rempli-$n" ] && { echo "cache déjà rempli : $n"; continue; }
    # Overpass en 502 le 30/11 (j30e) : jusqu'à 3 essais espacés de 5 min ; les parties déjà reçues restent en cache,
    # chaque essai ne redemande que ce qui manque.
    local essai ok=0
    for essai in 1 2 3; do
      if "$PY" -m openride_compiler build "$g" --out "$BASE/build/remplissage" --force --layers "$LAYERS" \
           > "$BASE/build/remplissage-$n.log" 2>&1; then
        ok=1; break
      fi
      echo "cache de $n : essai $essai en échec : $(tail -n 1 "$BASE/build/remplissage-$n.log")"
      [ $essai -lt 3 ] && sleep "${ROUTES_PAUSE_S:-300}"
    done
    if [ $ok -eq 1 ]; then
      touch "$BASE/cache/.cache-rempli-$n"; echo "cache rempli : $n"
    else
      echo "ENVIRONNEMENT : cache non rempli pour $n : $(tail -n 1 "$BASE/build/remplissage-$n.log")"; r=2
    fi
  done
  rm -rf "$BASE/build/remplissage"
  return $r
}

# 3/12, demande du propriétaire « revérifie toutes les routes générées à partir d'une topographie réelle » :
# TOUS les parcours des packs Cols célèbres et Tours célèbres (plus seulement Alpe d'Huez et Ballon d'Alsace).
COLS=compiler/src/openride_compiler/route_packs/cols_celebres
if [ -n "${ROUTES_IDS:-}" ]; then
  ATTENDUES=$(echo $ROUTES_IDS | wc -w)
  ONLY="--only $(echo $ROUTES_IDS | tr ' ' '\n' | grep -v '^tour-du-lac-d-annecy$' | tr '-' '_' | paste -sd, -)"
else
  ATTENDUES=$(( $(ls "$COLS"/*.toml | grep -vc '/pack.toml$') + 1 ))
  ONLY=""
fi
if [ "$(liste_gpx | wc -l)" -ge "$ATTENDUES" ]; then
  echo "traces déjà prêtes ($ATTENDUES) : $(ls "$BASE"/gpx | tr '\n' ' ')"
  mkdir -p "$BASE/build"; remplir_cache; exit $?
fi
# Cols célèbres : tout le pack (une recette en échec n'arrête pas les autres)
"$PY" -m openride_compiler route-pack-build cols_celebres $ONLY --out "$BASE/build/cols" || rc=2
# Tours célèbres (#943) : recette de main si présente, sinon de la branche de #943
REC="$BASE/recettes/tours_celebres"
mkdir -p "$REC"
SRC=compiler/src/openride_compiler/route_packs/tours_celebres
if [ -f "$SRC/tour_du_lac_d_annecy.toml" ]; then
  cp "$SRC/pack.toml" "$SRC/tour_du_lac_d_annecy.toml" "$REC/"
else
  for f in pack.toml tour_du_lac_d_annecy.toml; do
    git show "origin/claude/project-thread-jyojdk:Open_ride_linux/$SRC/$f" > "$REC/$f" || rc=2
  done
fi
"$PY" -m openride_compiler route-pack-build "$REC" --out "$BASE/build/tours" || rc=2
find "$BASE/build" -name '*.gpx' -exec cp {} "$BASE/gpx/" \;
echo "traces : $(ls "$BASE"/gpx 2>/dev/null | tr '\n' ' ')"
echo "traces construites : $(liste_gpx | wc -l) sur $ATTENDUES"
for ref in alpe-d-huez ballon-d-alsace tour-du-lac-d-annecy; do
  [ -f "$BASE/gpx/$ref.gpx" ] || { echo "ENVIRONNEMENT : trace de référence $ref absente"; exit 2; }
done
remplir_cache || rc=2
exit $rc
