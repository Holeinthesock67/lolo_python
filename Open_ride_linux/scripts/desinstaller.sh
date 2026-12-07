#!/usr/bin/env bash
# Désinstallation d'OpenRide (audit des écarts de production v6, point I2). Mode d'emploi : LISEZMOI
# (docs/INSTALLATION.md, chapitre 3, « Désinstaller OpenRide »).
#
# Usage : scripts/desinstaller.sh [--essai] [--oui] [--jeu]
#
# Sans option : retire ce qui fait « tourner » OpenRide sur le PC, et rien d'autre :
#   - le rappel de la ligue (minuteur systemd de l'utilisateur, scripts/install-rappel-ligue.sh --uninstall) ;
#   - les icônes du menu des applications et l'icône du jeu (scripts/install-desktop.sh --uninstall) ;
#   - l'icône « Construire les routes » (scripts/install-icone-routes.sh --uninstall) ;
#   - les commandes openride, openride-core et openride-compiler de ~/.local/bin, seulement si ce sont des liens
#     vers CE dossier du jeu ;
#   - le jeton GitHub en lecture seule (~/.config/openride/github-jeton), s'il a été posé.
# --jeu    : en plus, archive datée de la version installée (Reinstaller-OpenRide --archiver), puis dossier du jeu
#            mis à la corbeille (gio trash), jamais effacé ; refusé s'il a des modifications ou des commits non
#            poussés.
# --essai  : affiche ce qui serait fait, sans rien changer.
# --oui    : pas de question (sinon une question dans le terminal, ou une fenêtre zenity sans terminal).
#
# Jamais touchés, avec ou sans option : ~/OpenRide (profils, séances FIT, GPX, entraînements, thèmes, sauvegardes,
# Cache et surtout Cache/monde, Outils/Reinstaller-OpenRide), les parcours compilés, les caches du compilateur,
# Godot (~/Applications/godot) et le disque externe. Le script dit où ils sont et combien ils pèsent ; les effacer
# reste un geste à la main, après une grosse sauvegarde (LISEZMOI).
# Pour remettre le jeu : scripts/install.sh (dossier du jeu gardé) ou « Réinstaller OpenRide ».

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
GAME_DIR="$(cd "${PROJECT_DIR}/.." && pwd)"
VENV="${OPENRIDE_VENV:-${PROJECT_DIR}/core/.venv}"
OPENRIDE_DIR="${HOME}/OpenRide"
LOG="${OPENRIDE_DIR}/Logs/desinstallation.log"
BIN_DIR="${HOME}/.local/bin"
TOKEN_FILE="${XDG_CONFIG_HOME:-${HOME}/.config}/openride/github-jeton"
UNIT_DIR="${XDG_CONFIG_HOME:-${HOME}/.config}/systemd/user"
TITLE="OpenRide – Désinstaller"

ESSAI=0
OUI=0
JEU=0
while [[ $# -gt 0 ]]; do
    case "$1" in
        --essai) ESSAI=1 ;;
        --oui) OUI=1 ;;
        --jeu) JEU=1 ;;
        -h|--help) sed -n '2,24p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "desinstaller.sh : option inconnue : $1 (voir --help)" >&2; exit 2 ;;
    esac
    shift
done

log() {
    [[ "${ESSAI}" -eq 1 ]] && return 0
    [[ -d "${OPENRIDE_DIR}" ]] || return 0   # ~/OpenRide n'est jamais créé par ce script
    mkdir -p "$(dirname "${LOG}")" 2>/dev/null || return 0
    printf '%s %s\n' "$(date '+%F %T')" "$*" >>"${LOG}" 2>/dev/null || true
}

say() { echo "$*"; log "$*"; }

fail() {
    echo "Désinstallation refusée : $1" >&2
    log "refusée : $1"
    exit 1
}

# Processus de cette installation (même règle que scripts/update.sh) : Python du venv ou Godot sur ce projet.
game_open() {
    local d args a prev
    for d in /proc/[0-9]*; do
        [[ "${d#/proc/}" == "$$" || "${d#/proc/}" == "${BASHPID}" ]] && continue
        [[ -O "${d}" ]] || continue
        mapfile -d '' -t args <"${d}/cmdline" 2>/dev/null || continue
        ((${#args[@]})) || continue
        [[ "${args[0]}" == "${VENV}/"* ]] && return 0
        prev=""
        for a in "${args[@]}"; do
            [[ "${prev}" == "--path" && "${a}" == "${PROJECT_DIR}/engine" ]] && return 0
            prev="${a}"
        done
    done
    return 1
}

# Lien de ~/.local/bin vers ce dossier du jeu (les autres copies d'OpenRide ne sont pas touchées).
our_link() {
    local f="$1" cible
    [[ -L "${f}" ]] || return 1
    cible="$(readlink -f "${f}" 2>/dev/null || readlink "${f}")"
    [[ "${cible}" == "${PROJECT_DIR}/"* || "$(readlink "${f}")" == "${PROJECT_DIR}/"* ]]
}

size_of() { du -sh "$1" 2>/dev/null | cut -f1; }

confirm() {   # confirm TEXTE : 0 si oui
    [[ "${OUI}" -eq 1 ]] && return 0
    if [[ -t 0 ]]; then
        local rep
        printf '%s\n\nTapez « oui » pour continuer : ' "$1"
        read -r rep || return 1
        [[ "${rep}" == "oui" ]]
        return
    fi
    if command -v zenity >/dev/null 2>&1 && [[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]]; then
        zenity --question --no-wrap --title="${TITLE}" --ok-label="Désinstaller" --cancel-label="Annuler" \
            --text="$1" >/dev/null 2>&1
        return
    fi
    echo "Sans terminal ni fenêtre : relancez avec --oui pour confirmer." >&2
    return 1
}

main() {
    local plan=() garde=() f n

    if [[ -f "${UNIT_DIR}/openride-rappel-ligue.timer" || -f "${UNIT_DIR}/openride-rappel-ligue.service" ]]; then
        plan+=("retirer le rappel de la ligue (samedi 18 h, dimanche midi)")
    fi
    local apps="${HOME}/.local/share/applications"
    n=0
    for f in openride openride-release openride-update openride-reinstaller openride-sauvegarde openride-mes-routes; do
        [[ -e "${apps}/${f}.desktop" ]] && n=$((n + 1))
    done
    ((n)) && plan+=("retirer les ${n} icône(s) OpenRide du menu des applications (et celle du bureau)")
    for f in openride openride-core openride-compiler; do
        our_link "${BIN_DIR}/${f}" && plan+=("retirer la commande ${BIN_DIR}/${f}")
    done
    [[ -f "${TOKEN_FILE}" ]] && plan+=("effacer le jeton GitHub ${TOKEN_FILE} (pensez à le révoquer sur GitHub)")
    if [[ "${JEU}" -eq 1 ]]; then
        plan+=("faire l'archive datée de la version installée (pour la réinstaller sans réseau)")
        plan+=("mettre le dossier du jeu ${GAME_DIR} à la corbeille ($(size_of "${GAME_DIR}"))")
    fi

    garde+=("${OPENRIDE_DIR} : profils, séances FIT, parcours, thèmes, sauvegardes, Cache/monde ($(size_of "${OPENRIDE_DIR}"))")
    for f in "${HOME}/.local/share/openride/routes" "${HOME}/.cache/openride"; do
        [[ -e "${f}" ]] && garde+=("${f} ($(size_of "${f}"))")
    done
    [[ -d "${HOME}/Applications/godot" ]] && garde+=("${HOME}/Applications/godot : Godot ($(size_of "${HOME}/Applications/godot"))")
    [[ "${JEU}" -eq 0 ]] && garde+=("${GAME_DIR} : le dossier du jeu (option --jeu pour le mettre à la corbeille)")

    local texte
    if ((${#plan[@]} == 0)); then
        texte="OpenRide n'a plus rien d'installé à retirer (icônes, rappel, commandes)."
    else
        texte="Désinstallation d'OpenRide : ce qui sera fait"
        for f in "${plan[@]}"; do texte+=$'\n'"  - ${f}"; done
    fi
    texte+=$'\n\n'"Gardé, jamais touché par ce script :"
    for f in "${garde[@]}"; do texte+=$'\n'"  - ${f}"; done

    if [[ "${ESSAI}" -eq 1 ]]; then
        echo "${texte}"
        echo
        echo "Essai : rien n'a été changé."
        return 0
    fi
    if ((${#plan[@]} == 0)); then
        echo "${texte}"
        return 0
    fi

    game_open && fail "OpenRide est ouvert. Fermez le jeu, puis relancez. Rien n'a été changé."
    if [[ "${JEU}" -eq 1 ]]; then
        command -v gio >/dev/null 2>&1 \
            || fail "la commande gio (corbeille) est absente : le dossier du jeu n'est jamais effacé directement. Relancez sans --jeu. Rien n'a été changé."
        if git -C "${GAME_DIR}" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
            [[ -z "$(git -C "${GAME_DIR}" status --porcelain --untracked-files=no 2>/dev/null)" ]] \
                || fail "le dossier du jeu a des modifications locales (git status dans ${GAME_DIR}). Rien n'a été changé."
            n="$(git -C "${GAME_DIR}" rev-list --count '@{u}..HEAD' 2>/dev/null || echo 0)"
            [[ "${n}" == "0" ]] \
                || fail "le dossier du jeu a ${n} commit(s) non poussé(s) sur GitHub. Rien n'a été changé."
        fi
    fi
    confirm "${texte}" || { echo "Annulé : rien n'a été changé."; return 1; }
    log "--- désinstallation de ${PROJECT_DIR}"

    if [[ -f "${UNIT_DIR}/openride-rappel-ligue.timer" || -f "${UNIT_DIR}/openride-rappel-ligue.service" ]]; then
        bash "${SCRIPT_DIR}/install-rappel-ligue.sh" --uninstall >/dev/null 2>&1 \
            || fail "le retrait du rappel de la ligue a échoué (scripts/install-rappel-ligue.sh --uninstall)."
        say "Rappel de la ligue retiré."
    fi
    bash "${SCRIPT_DIR}/install-desktop.sh" --uninstall >/dev/null 2>&1 \
        || fail "le retrait des icônes a échoué (scripts/install-desktop.sh --uninstall)."
    bash "${SCRIPT_DIR}/install-icone-routes.sh" --uninstall >/dev/null 2>&1 || true
    say "Icônes retirées."
    for f in openride openride-core openride-compiler; do
        if our_link "${BIN_DIR}/${f}"; then
            rm -f "${BIN_DIR}/${f}" && say "Commande ${BIN_DIR}/${f} retirée."
        fi
    done
    if [[ -f "${TOKEN_FILE}" ]]; then
        rm -f "${TOKEN_FILE}" && say "Jeton GitHub effacé du PC : révoquez-le aussi sur GitHub (LISEZMOI, chapitre 3)."
    fi
    if [[ "${JEU}" -eq 1 ]]; then
        local reinst="${OPENRIDE_DIR}/Outils/Reinstaller-OpenRide"
        [[ -x "${reinst}" ]] || reinst="${SCRIPT_DIR}/Reinstaller-OpenRide"
        OPENRIDE_JEU_DIR="${GAME_DIR}" python3 "${reinst}" --archiver >>"${LOG}" 2>&1 \
            || fail "l'archive datée de la version installée a échoué (journal : ${LOG}). Le dossier du jeu est gardé."
        say "Archive datée faite dans ${OPENRIDE_DIR}/Sauvegardes/versions."
        cd "${HOME}" || true
        gio trash "${GAME_DIR}" \
            || fail "la mise à la corbeille du dossier du jeu a échoué. Le dossier est gardé : ${GAME_DIR}."
        say "Dossier du jeu mis à la corbeille (récupérable depuis la corbeille tant qu'elle n'est pas vidée)."
    fi
    say "OpenRide est désinstallé. Vos données sont gardées dans ${OPENRIDE_DIR}."
    return 0
}

# Tout dans une fonction : bash la lit en entier avant que --jeu ne mette ce fichier à la corbeille.
main "$@"
exit $?
