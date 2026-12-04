"""Emplacements des données du jeu : un seul dossier, `~/OpenRide` (lot J9-R4, cahier J9 §5.7).

Ce module est le seul endroit du code qui dit où sont les parcours compilés, le paquet des packs et les
caches du compilateur. Il est recopié octet pour octet dans le compilateur
(`compiler/src/openride_compiler/install_paths.py`, qui ne dépend pas du core) : `compiler/tests/test_install_paths.py`
compare les deux copies, et `core/tests/test_install_paths.py` refuse tout autre chemin vers les anciens
emplacements dans le code du core, du compilateur et de l'engine.

| Donnée | Nouvel emplacement | Ancien emplacement (avant J9-R4) |
| --- | --- | --- |
| parcours compilés, démos comprises | `~/OpenRide/Parcours` | `~/.local/share/openride/routes` |
| caches du compilateur (relief, WorldCover, OSM…) | `~/OpenRide/Cache/compilateur` | `~/.cache/openride` |
| packs livrés construits sur le PC | `~/OpenRide/Paquet` | `Open_ride_linux/paquet/` (hors git) |
| cache du monde généré | `~/OpenRide/Cache/monde` (inchangé, **jamais touché**) | — |

Règle de choix, la même pour tous : le nouvel emplacement s'il existe, sinon l'ancien s'il existe encore
(déménagement pas encore fait, ou refusé : le jeu marche comme avant), sinon le nouveau (PC neuf). Le
déménagement (`dossier_unique.py`) laisse à l'ancien emplacement un lien vers le nouveau, pour qu'une version
plus ancienne du jeu (retour en arrière) et les outils du dépôt retrouvent leurs fichiers.

Bibliothèque standard seulement, sans entrée-sortie à l'import autre que deux `stat`.
"""

from __future__ import annotations

from pathlib import Path

OPENRIDE_DIRNAME = "OpenRide"
PARCOURS = "Parcours"
PAQUET = "Paquet"
CACHE = "Cache"
CACHE_COMPILATEUR = "compilateur"
CACHE_MONDE = "monde"           # ~/OpenRide/Cache/monde : jamais modifié, déplacé ni effacé
MARQUE = ".dossier_unique.json"  # écrit par le déménagement (date, ce qui a bougé)


def home_dir(home: Path | None = None) -> Path:
    """Dossier personnel (celui du processus par défaut)."""
    return Path(home) if home is not None else Path.home()


def openride_dir(home: Path | None = None) -> Path:
    return home_dir(home) / OPENRIDE_DIRNAME


def old_routes_dir(home: Path | None = None) -> Path:
    return home_dir(home) / ".local" / "share" / "openride" / "routes"


def old_cache_dir(home: Path | None = None) -> Path:
    return home_dir(home) / ".cache" / "openride"


def new_routes_dir(home: Path | None = None) -> Path:
    return openride_dir(home) / PARCOURS


def new_cache_dir(home: Path | None = None) -> Path:
    return openride_dir(home) / CACHE / CACHE_COMPILATEUR


def new_paquet_dir(home: Path | None = None) -> Path:
    return openride_dir(home) / PAQUET


def world_cache_dir(home: Path | None = None) -> Path:
    """`~/OpenRide/Cache/monde` : lu seulement par le déménagement et les sauvegardes, jamais écrit."""
    return openride_dir(home) / CACHE / CACHE_MONDE


def choose(new: Path, old: Path) -> Path:
    """Le nouvel emplacement s'il existe, sinon l'ancien s'il existe, sinon le nouveau."""
    if new.is_dir():
        return new
    if old.is_dir():
        return old
    return new


def routes_dir(home: Path | None = None) -> Path:
    """Parcours compilés (`.world`)."""
    return choose(new_routes_dir(home), old_routes_dir(home))


def cache_dir(home: Path | None = None) -> Path:
    """Racine des caches du compilateur et du core (relief `dem/`, `landcover/`, `osm/`, `route_packs/`…)."""
    return choose(new_cache_dir(home), old_cache_dir(home))


def paquet_dir(old: Path, home: Path | None = None) -> Path:
    """Paquet des packs livrés ; `old` est l'ancien `Open_ride_linux/paquet/` du dépôt (donné par l'appelant,
    qui seul sait où est le dépôt)."""
    return choose(new_paquet_dir(home), old)


def moves(paquet_old: Path, home: Path | None = None) -> list[tuple[str, Path, Path]]:
    """Ce que déplace le déménagement : (nom en mots, ancien, nouveau). `Cache/monde` n'y est jamais."""
    return [("parcours compilés", old_routes_dir(home), new_routes_dir(home)),
            ("caches du compilateur", old_cache_dir(home), new_cache_dir(home)),
            ("paquet des packs", Path(paquet_old), new_paquet_dir(home))]
