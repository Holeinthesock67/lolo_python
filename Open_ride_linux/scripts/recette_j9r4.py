#!/usr/bin/env python3
"""Recette PC du lot J9-R4 : le vrai déménagement des données dans ~/OpenRide, avec relevé, contrôle et retour
en arrière. Mode d'emploi complet : `docs/RECETTE_J9_R4.md`.

Lancé depuis un dossier de travail de la branche (git worktree), avec le Python du jeu installé : le jeu
installé n'est pas changé ; il continue de lire ses données par les liens laissés aux anciens emplacements.

    recette_j9r4.py releve   [--paquet CHEMIN]   relevé avant (lecture seule) → ~/OpenRide/Journaux/recette-j9r4-avant.json
    recette_j9r4.py deplacer [--paquet CHEMIN]   le déménagement, exactement celui du lanceur (dossier_unique.migrate)
    recette_j9r4.py verifier [--paquet CHEMIN]   contrôle après : liens, mêmes fichiers et tailles, Cache/monde, copies
    recette_j9r4.py annuler  [--paquet CHEMIN]   retour en arrière : chaque dossier remis à son ancien emplacement

`--paquet` : l'ancien dossier du paquet du jeu installé (défaut ~/Games/lolo_python/Open_ride_linux/paquet).
Une ligne [OK] ou [ÉCHEC] par contrôle, puis « RÉSULTAT : … ». Rien n'est jamais effacé ; `Cache/monde` n'est
jamais ouvert en écriture.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "src"))

from openride_core import dossier_unique, install_paths  # noqa: E402

RELEVE = install_paths.openride_dir() / "Journaux" / "recette-j9r4-avant.json"
echecs = 0


def check(ok: bool, texte: str, detail: str = "") -> None:
    global echecs
    echecs += 0 if ok else 1
    print(f"[{'OK' if ok else 'ÉCHEC'}] {texte}" + (f" : {detail}" if detail else ""), flush=True)


def fin() -> int:
    print("RÉSULTAT : " + ("tout est bon" if echecs == 0 else f"{echecs} contrôle(s) en échec"))
    return 0 if echecs == 0 else 1


def releve(paquet: Path) -> int:
    data: dict = {"cache_monde": dossier_unique.world_cache_print(), "dossiers": {}}
    for nom, old, new in install_paths.moves(paquet):
        src = old if old.is_dir() and not old.is_symlink() else new
        inv = dossier_unique.inventory(src) if src.is_dir() else dossier_unique.Inventory()
        data["dossiers"][nom] = {"ancien": str(old), "nouveau": str(new), "lu_dans": str(src),
                                 "fichiers": inv.files, "octets": inv.size, "liens": inv.links}
        print(f"{nom} : {src} ({inv.words()})")
    print(f"Cache/monde : empreinte {data['cache_monde'][:16]}…")
    check(bool(dossier_unique.pending(paquet)), "déménagement à faire",
          ", ".join(n for n, _, _ in dossier_unique.pending(paquet)) or "rien (déjà fait ?)")
    RELEVE.parent.mkdir(parents=True, exist_ok=True)
    RELEVE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Relevé écrit : {RELEVE}")
    return fin()


def deplacer(paquet: Path) -> int:
    if not RELEVE.is_file():
        check(False, "relevé avant présent", f"lancer d'abord « releve » ({RELEVE})")
        return fin()
    report = dossier_unique.migrate(paquet)
    print(report.message() or "Rien à déplacer.")
    check(report.ok, "déménagement sans échec", "; ".join(report.failed))
    return fin()


def verifier(paquet: Path) -> int:
    avant = json.loads(RELEVE.read_text(encoding="utf-8")) if RELEVE.is_file() else {"dossiers": {}}
    check(dossier_unique.world_cache_print() == avant.get("cache_monde"), "Cache/monde inchangé (même empreinte)")
    for nom, old, new in install_paths.moves(paquet):
        a = avant["dossiers"].get(nom)
        if not a or a["fichiers"] == 0 and not new.exists():
            print(f"(rien à vérifier pour {nom} : absent avant)")
            continue
        inv = dossier_unique.inventory(new)
        check(new.is_dir() and not new.is_symlink(), f"{nom} dans {new}")
        check((inv.files, inv.size) == (a["fichiers"], a["octets"]), f"{nom} : mêmes fichiers et même taille",
              f"{inv.words()} (avant : {a['fichiers']} fichiers, {a['octets']} octets)")
        lien_ok = old.is_symlink() and old.resolve() == new.resolve()
        check(lien_ok or old.is_dir(), f"{nom} : lien {old} → {new}",
              "" if lien_ok else "ancien dossier gardé (autre disque)")
    check(install_paths.routes_dir() == install_paths.new_routes_dir(), "le jeu lit ~/OpenRide/Parcours")
    check(install_paths.cache_dir() == install_paths.new_cache_dir(), "le jeu lit ~/OpenRide/Cache/compilateur")
    marque = install_paths.openride_dir() / install_paths.MARQUE
    check(marque.is_file(), "marque ~/OpenRide/.dossier_unique.json")
    copies = sorted((install_paths.openride_dir() / "Sauvegardes" / "profils").glob(f"*/*_{dossier_unique.BACKUP_REASON}"))
    check(bool(copies), "copie vérifiée des profils avant le déménagement", ", ".join(c.parent.name for c in copies))
    return fin()


def annuler(paquet: Path) -> int:
    """Retour en arrière : chaque nouveau dossier revient à l'ancien emplacement (le lien est retiré d'abord).
    Rien n'est effacé ; Cache/monde n'est pas concerné."""
    monde = dossier_unique.world_cache_print()
    for nom, old, new in install_paths.moves(paquet):
        if not new.is_dir() or new.is_symlink():
            print(f"(rien à remettre pour {nom})")
            continue
        if old.is_dir() and not old.is_symlink():
            check(False, f"{nom} : l'ancien emplacement est un vrai dossier, rien n'est fait",
                  f"comparer {old} et {new} à la main")
            continue
        if old.is_symlink():
            old.unlink()
        old.parent.mkdir(parents=True, exist_ok=True)
        os.rename(new, old)
        check(old.is_dir() and not new.exists(), f"{nom} remis dans {old}")
    marque = install_paths.openride_dir() / install_paths.MARQUE
    if marque.is_file():
        os.rename(marque, marque.with_name(marque.name + ".annule"))
    check(dossier_unique.world_cache_print() == monde, "Cache/monde inchangé")
    print("Pour ne pas redéménager au prochain lancement d'une version J9-R4 : OPENRIDE_DOSSIER_UNIQUE=0.")
    return fin()


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("action", choices=["releve", "deplacer", "verifier", "annuler"])
    p.add_argument("--paquet", type=Path,
                   default=Path.home() / "Games" / "lolo_python" / "Open_ride_linux" / "paquet")
    a = p.parse_args()
    return {"releve": releve, "deplacer": deplacer, "verifier": verifier, "annuler": annuler}[a.action](a.paquet)


if __name__ == "__main__":
    raise SystemExit(main())
