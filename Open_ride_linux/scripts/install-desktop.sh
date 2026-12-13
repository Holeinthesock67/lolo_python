#!/usr/bin/env bash
# Installation (ou désinstallation) des raccourcis de bureau OpenRide pour l'utilisateur :
# OpenRide, OpenRide – Libérer le trainer et OpenRide – Mettre à jour (lots L8 et N14) ;
# OpenRide – Réinstaller et OpenRide – Sauvegarder tout sur le disque externe (lot J9-R1, J9-R2) : le programme
# scripts/Reinstaller-OpenRide est copié dans ~/OpenRide/Outils/ (il doit marcher même si le dépôt est abîmé).
# L'icône OpenRide passe par scripts/lancer-openride.sh (sauvegarde rapide des profils, puis le jeu).
# Usage : scripts/install-desktop.sh [--uninstall] [--prefix DOSSIER]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DESKTOP_DIR_IN="${SCRIPT_DIR}/desktop"
UPDATE_SH="${SCRIPT_DIR}/update.sh"
LANCER_SH="${SCRIPT_DIR}/lancer-openride.sh"
REINSTALLER_SRC="${SCRIPT_DIR}/Reinstaller-OpenRide"
REINSTALLER="${HOME}/OpenRide/Outils/Reinstaller-OpenRide"
ENTRIES=(openride openride-release openride-update openride-reinstaller openride-sauvegarde)
ICON_SRC="${SCRIPT_DIR}/desktop/openride.svg"

PREFIX="${HOME}/.local/share"
UNINSTALL=0

usage() {
    cat <<'EOF'
Usage : scripts/install-desktop.sh [--uninstall] [--prefix DOSSIER]

Options :
  --prefix DOSSIER   Dossier cible (défaut : ~/.local/share)
  --uninstall        Supprime les fichiers .desktop et l'icône installés
  -h, --help         Affiche cette aide
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --uninstall)
            UNINSTALL=1
            shift
            ;;
        --prefix)
            if [[ $# -lt 2 || -z "$2" ]]; then
                echo "install-desktop.sh : --prefix attend un dossier." >&2
                exit 1
            fi
            PREFIX="$2"
            shift 2
            ;;
        --prefix=*)
            PREFIX="${1#--prefix=}"
            if [[ -z "${PREFIX}" ]]; then
                echo "install-desktop.sh : --prefix attend un dossier." >&2
                exit 1
            fi
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "install-desktop.sh : option inconnue : $1" >&2
            exit 1
            ;;
    esac
done

APP_DIR="${PREFIX}/applications"
ICON_DIR="${PREFIX}/icons/hicolor/scalable/apps"
ICON_DEST="${ICON_DIR}/openride.svg"

refresh_caches() {
    if command -v update-desktop-database >/dev/null 2>&1 && [[ -d "${APP_DIR}" ]]; then
        update-desktop-database "${APP_DIR}" >/dev/null 2>&1 || true
    fi
    if command -v gtk-update-icon-cache >/dev/null 2>&1 && [[ -d "${PREFIX}/icons/hicolor" ]]; then
        gtk-update-icon-cache -f -t "${PREFIX}/icons/hicolor" >/dev/null 2>&1 || true
    fi
}

if [[ "${UNINSTALL}" -eq 1 ]]; then
    for entry in "${ENTRIES[@]}"; do
        rm -f "${APP_DIR}/${entry}.desktop"
    done
    rm -f "${ICON_DEST}"
    refresh_caches
    echo "Raccourcis OpenRide désinstallés de ${PREFIX}."
    exit 0
fi

OPENRIDE_BIN=""
if command -v openride >/dev/null 2>&1; then
    OPENRIDE_BIN="$(command -v openride)"
elif [[ -x "${HOME}/.local/bin/openride" ]]; then
    OPENRIDE_BIN="${HOME}/.local/bin/openride"
else
    echo "install-desktop.sh : commande « openride » introuvable dans le PATH ni dans ~/.local/bin/openride." >&2
    echo "Installez d'abord le core (pip install -e core) ou ajoutez son environnement au PATH." >&2
    exit 1
fi

# Résolution en chemin absolu si nécessaire.
if [[ "${OPENRIDE_BIN}" != /* ]]; then
    OPENRIDE_BIN="$(cd "$(dirname "${OPENRIDE_BIN}")" && pwd)/$(basename "${OPENRIDE_BIN}")"
fi

mkdir -p "${APP_DIR}" "${ICON_DIR}" "$(dirname "${REINSTALLER}")"
revision() { local r; r="$(sed -n 's/^REVISION = \([0-9][0-9]*\).*/\1/p' "$1" 2>/dev/null | head -n 1)"; echo "${r:-0}"; }
# lot J9-R1 : copie hors du dépôt, gardée par la grosse sauvegarde ; jamais remplacée par une copie plus ancienne
if [[ -f "${REINSTALLER_SRC}" ]] && { [[ ! -f "${REINSTALLER}" ]] \
        || (( $(revision "${REINSTALLER_SRC}") >= $(revision "${REINSTALLER}") )); }; then
    cp -f "${REINSTALLER_SRC}" "${REINSTALLER}"
    chmod 0755 "${REINSTALLER}"
fi
# lot J9-R6 : LISEZMOI à côté du programme, lu par l'aide du jeu (« Réglages › Sauvegarde et réinstallation »)
if [[ -f "${SCRIPT_DIR}/../docs/INSTALLATION.md" ]]; then
    cp -f "${SCRIPT_DIR}/../docs/INSTALLATION.md" "$(dirname "${REINSTALLER}")/LISEZMOI.txt"
    chmod 0644 "$(dirname "${REINSTALLER}")/LISEZMOI.txt"
fi
# lot J9-R5 : fiche pour une IA et copie des skills de création de parcours, à côté du programme
if [[ -f "${SCRIPT_DIR}/../docs/PROCEDURE_IA_REINSTALLATION.md" ]]; then
    cp -f "${SCRIPT_DIR}/../docs/PROCEDURE_IA_REINSTALLATION.md" "$(dirname "${REINSTALLER}")/PROCEDURE_IA.md"
fi
# Même règle que sources_skills de Reinstaller-OpenRide (lot AG1) : parmi la copie du compte Claude synchronisée sur ce
# PC (~/.claude/skills) et celle du dépôt, la plus récente (date du SKILL.md) ; à date égale, celle du compte.
for skill in nouvelle-route revue-captures; do
    src=""
    src_date=-1
    for cand in "${HOME}/.claude/skills/${skill}" "${HOME}"/.claude/skills/*/*/"${skill}" "${SCRIPT_DIR}/../docs/skills/${skill}"; do
        [[ -f "${cand}/SKILL.md" ]] || continue
        d="$(stat -c %Y "${cand}/SKILL.md" 2>/dev/null || echo 0)"
        if (( d > src_date )); then
            src="${cand}"
            src_date="${d}"
        fi
    done
    if [[ -n "${src}" ]]; then
        mkdir -p "$(dirname "${REINSTALLER}")/skills/${skill}"
        cp -f "${src}/"* "$(dirname "${REINSTALLER}")/skills/${skill}/"
    fi
done
for entry in "${ENTRIES[@]}"; do
    sed -e "s|@OPENRIDE@|${OPENRIDE_BIN}|g" -e "s|@UPDATE@|${UPDATE_SH}|g" -e "s|@LANCER@|${LANCER_SH}|g" \
        -e "s|@REINSTALLER@|${REINSTALLER}|g" \
        "${DESKTOP_DIR_IN}/${entry}.desktop.in" > "${APP_DIR}/${entry}.desktop"
    chmod 0644 "${APP_DIR}/${entry}.desktop"
done
cp -f "${ICON_SRC}" "${ICON_DEST}"
chmod 0644 "${ICON_DEST}"

refresh_caches
echo "Raccourcis OpenRide installés dans ${APP_DIR} (Exec=${OPENRIDE_BIN})."
