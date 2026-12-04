#!/usr/bin/env bash
# Lancement d'OpenRide par son icône (lot J9-R2, cahier J9 §5.3) : sauvegarde rapide des données du joueur
# (profils, traces, entraînements, plans, config.toml) dans ~/OpenRide/Sauvegardes/rapides/, 10 gardées,
# fichiers inchangés en liens durs, puis le jeu. Une sauvegarde ratée ne bloque jamais le jeu (journal
# ~/OpenRide/Logs/sauvegarde-rapide.log). Les bancs et les essais lancent `openride` directement, sans copie.
# Usage : scripts/lancer-openride.sh [options de openride]

OPENRIDE_DIR="${HOME}/OpenRide"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REINSTALLER="${OPENRIDE_DIR}/Outils/Reinstaller-OpenRide"
[[ -f "${REINSTALLER}" ]] || REINSTALLER="${SCRIPT_DIR}/Reinstaller-OpenRide"
OPENRIDE_BIN="${OPENRIDE_BIN:-$(command -v openride || echo "${HOME}/.local/bin/openride")}"

if [[ -f "${REINSTALLER}" ]] && command -v python3 >/dev/null 2>&1; then
    mkdir -p "${OPENRIDE_DIR}/Logs" 2>/dev/null
    { printf '%s ' "$(date '+%F %T')"; timeout 120 python3 "${REINSTALLER}" --sauvegarde-rapide lancement 2>&1; } \
        >>"${OPENRIDE_DIR}/Logs/sauvegarde-rapide.log" 2>/dev/null || true
fi
exec "${OPENRIDE_BIN}" "$@"
