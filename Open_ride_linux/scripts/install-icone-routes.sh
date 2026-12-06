#!/usr/bin/env bash
# Icône « Construire les routes » sur le bureau et dans le menu des applications (lot MR1).
# Crée aussi le pack local vide ~/OpenRide/MesRoutes/ (sans rien écraser).
# Usage : scripts/install-icone-routes.sh [--uninstall] [--prefix DOSSIER] [--bureau DOSSIER]
# Pas de minuteur ni de tâche programmée : le programme ne tourne que sur un clic.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PREFIX="${HOME}/.local/share"
BUREAU="$(xdg-user-dir DESKTOP 2>/dev/null || echo "${HOME}/Bureau")"
UNINSTALL=0
while [[ $# -gt 0 ]]; do
    case "$1" in
        --uninstall) UNINSTALL=1; shift ;;
        --prefix) PREFIX="$2"; shift 2 ;;
        --bureau) BUREAU="$2"; shift 2 ;;
        -h|--help) sed -n '2,6p' "$0"; exit 0 ;;
        *) echo "install-icone-routes.sh : option inconnue : $1" >&2; exit 1 ;;
    esac
done
APP="${PREFIX}/applications/openride-mes-routes.desktop"
ON_DESK="${BUREAU}/openride-mes-routes.desktop"

if [[ "${UNINSTALL}" -eq 1 ]]; then
    rm -f "${APP}" "${ON_DESK}"
    echo "Icône « Construire les routes » retirée (le dossier ~/OpenRide/MesRoutes est gardé)."
    exit 0
fi

PYTHON="$(command -v python3)"
DOSSIER="${MES_ROUTES_DOSSIER:-${HOME}/OpenRide/MesRoutes}"
"${PYTHON}" "${SCRIPT_DIR}/mes_routes.py" --dossier "${DOSSIER}" init
mkdir -p "$(dirname "${APP}")"
sed -e "s|@PYTHON@|${PYTHON}|g" -e "s|@MES_ROUTES@|${SCRIPT_DIR}/mes_routes.py|g" -e "s|@DOSSIER@|${DOSSIER}|g" \
    "${SCRIPT_DIR}/desktop/openride-mes-routes.desktop.in" > "${APP}"
chmod 0644 "${APP}"
WHERE="${APP}"
if [[ -d "${BUREAU}" ]]; then
    WHERE="${APP} et ${ON_DESK}"
    cp -f "${APP}" "${ON_DESK}"
    chmod 0755 "${ON_DESK}"
    # GNOME : lanceur du bureau marqué « de confiance », sinon il faut « Autoriser le lancement » au clic droit.
    command -v gio >/dev/null 2>&1 && gio set "${ON_DESK}" metadata::trusted true 2>/dev/null || true
fi
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$(dirname "${APP}")" >/dev/null 2>&1 || true
echo "Icône « Construire les routes » installée : ${WHERE}"
