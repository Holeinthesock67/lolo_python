"""Déménagement des données vers le dossier unique `~/OpenRide` (lot J9-R4, cahier J9 §5.7).

Fait une seule fois, automatiquement, au lancement par `openride` (avant le core), dans cet ordre :

1. **sauvegarde des profils vérifiée** : une copie SV1 de chaque profil de joueur (raison `dossier-unique`),
   puis contrôle « même nombre de fichiers et même taille » entre chaque profil et sa copie. Sans copie
   vérifiée, rien ne bouge ;
2. pour chaque ancien emplacement encore présent (`install_paths.moves`) dont le nouveau n'existe pas :
   inventaire (nombre de fichiers, taille), **déplacement** (`os.rename`, même disque : instantané), nouvel
   inventaire ; s'il diffère, retour à l'ancien emplacement. Sur un autre disque : copie dans un dossier
   temporaire, contrôle, puis mise en place ; l'ancien dossier est alors **laissé tel quel** (rien n'est effacé) ;
3. à l'ancien emplacement, un **lien** vers le nouveau : une version plus ancienne du jeu (retour en arrière)
   et les outils du dépôt retrouvent leurs fichiers ;
4. marque `~/OpenRide/.dossier_unique.json` (date, ce qui a bougé) et message en mots.

Règles qui ne se discutent pas : `~/OpenRide/Cache/monde` n'est ni lu pour être déplacé, ni écrit, ni effacé
(son empreinte est relevée avant et après, et tout écart est dit) ; si une étape échoue, rien n'est supprimé de
l'ancien emplacement et le jeu démarre comme avant (`install_paths` lit alors l'ancien emplacement). Rien ne se
fait pendant une séance (un profil verrouillé) ni si `OPENRIDE_DOSSIER_UNIQUE=0` (report volontaire).
"""

from __future__ import annotations

import errno
import hashlib
import json
import os
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import install_paths

ENV_OFF = "OPENRIDE_DOSSIER_UNIQUE"
BACKUP_REASON = "dossier-unique"
TMP_SUFFIX = ".demenagement-tmp"


class MoveError(Exception):
    """Une étape du déménagement a échoué ; message lisible, rien n'a été supprimé."""


@dataclass
class Inventory:
    files: int = 0
    size: int = 0
    links: int = 0

    def same(self, other: "Inventory") -> bool:
        return (self.files, self.size, self.links) == (other.files, other.size, other.links)

    def words(self) -> str:
        return f"{self.files} fichiers, {_size_words(self.size)}"


@dataclass
class Report:
    moved: list[str] = field(default_factory=list)       # lignes en mots, une par dossier déplacé
    copied_kept: list[str] = field(default_factory=list)  # copiés depuis un autre disque, ancien gardé
    skipped: list[str] = field(default_factory=list)      # déjà fait ou absent
    failed: list[str] = field(default_factory=list)
    backup: str = ""
    world_cache_same: bool = True

    @property
    def ok(self) -> bool:
        return not self.failed and self.world_cache_same

    def message(self) -> str:
        """Bilan en mots pour la fenêtre du lanceur (jamais une couleur ni un code seul)."""
        if not self.moved and not self.copied_kept and not self.failed:
            return ""
        lines = []
        if self.ok:
            lines.append("Les données d'OpenRide sont maintenant toutes dans le dossier ~/OpenRide.")
        else:
            lines.append("Le regroupement des données dans ~/OpenRide n'est pas complet. Rien n'a été effacé : "
                         "le jeu marche comme avant.")
        if self.backup:
            lines.append(self.backup)
        lines += [f"Déplacé : {m}" for m in self.moved]
        lines += [f"Copié (l'ancien dossier est gardé, vous pourrez l'effacer) : {m}" for m in self.copied_kept]
        lines += [f"Pas fait : {m}" for m in self.failed]
        if not self.world_cache_same:
            lines.append("Attention : ~/OpenRide/Cache/monde a changé pendant le regroupement. Ne rien effacer et "
                         "le signaler.")
        return "\n".join(lines)


def _size_words(n: float) -> str:
    for unit in ("octets", "Ko", "Mo", "Go"):
        if n < 1024 or unit == "Go":
            return f"{n:.0f} {unit}" if unit == "octets" else f"{n:.1f} {unit}".replace(".", ",")
        n /= 1024
    return ""


def inventory(root: Path) -> Inventory:
    """Fichiers ordinaires et liens de `root` (liens non suivis) ; la taille est celle des fichiers."""
    inv = Inventory()
    for base, dirs, files in os.walk(root, followlinks=False):
        for name in dirs:
            if os.path.islink(os.path.join(base, name)):
                inv.links += 1
        for name in files:
            p = os.path.join(base, name)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            if os.path.islink(p):
                inv.links += 1
            else:
                inv.files += 1
                inv.size += st.st_size
    return inv


def world_cache_print(home: Path | None = None) -> str:
    """Empreinte de `~/OpenRide/Cache/monde` (noms, tailles, dates ; rien n'est ouvert) : la même avant et
    après, ou « absent »."""
    root = install_paths.world_cache_dir(home)
    if not root.is_dir():
        return "absent"
    h = hashlib.sha256()
    for base, dirs, files in os.walk(root, followlinks=False):
        dirs.sort()
        for name in sorted(files):
            p = os.path.join(base, name)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            h.update(f"{os.path.relpath(p, root)}|{st.st_size}|{st.st_mtime_ns}\n".encode())
    return h.hexdigest()


def _real_dir(p: Path) -> bool:
    return p.is_dir() and not p.is_symlink()


def pending(paquet_old: Path, home: Path | None = None) -> list[tuple[str, Path, Path]]:
    """Déplacements à faire : ancien emplacement présent (vrai dossier, pas un lien) et nouveau absent."""
    out = []
    for name, old, new in install_paths.moves(paquet_old, home):
        if _real_dir(old) and not new.exists() and not new.is_symlink():
            out.append((name, old, new))
    return out


def needed(paquet_old: Path, home: Path | None = None) -> bool:
    if os.environ.get(ENV_OFF, "").strip() == "0":
        return False
    return bool(pending(paquet_old, home))


def _guard_world_cache(path: Path, home: Path | None) -> None:
    """Refuse tout chemin dans `Cache/monde` (défense en profondeur : `moves` n'en donne jamais)."""
    monde = install_paths.world_cache_dir(home)
    try:
        path.resolve().relative_to(monde.resolve())
    except ValueError:
        return
    raise MoveError(f"{path} est dans ~/OpenRide/Cache/monde, qui ne se touche jamais")


def _files_of(root: Path, skipped: tuple[str, ...]) -> dict[str, int]:
    out: dict[str, int] = {}
    for base, dirs, files in os.walk(root, followlinks=False):
        rel_base = os.path.relpath(base, root)
        if rel_base == ".":
            dirs[:] = [d for d in dirs if d not in skipped]
        for name in files:
            if rel_base == "." and name in skipped:
                continue
            if name.endswith(".tmp"):
                continue
            p = os.path.join(base, name)
            if os.path.islink(p):
                continue
            out[os.path.normpath(os.path.join(rel_base, name))] = os.lstat(p).st_size
    return out


def backup_profiles(home: Path | None = None) -> str:
    """Copie SV1 de chaque profil de joueur, vérifiée (mêmes fichiers, mêmes tailles). Renvoie une phrase ;
    lève `MoveError` si une copie manque ou diffère."""
    from . import profile_backups, profiles

    base = install_paths.openride_dir(home) / profiles.PROFILES_DIRNAME
    contexts = [c for c in profiles.list_contexts(base) if c.id is not None and not c.is_trial]
    if not contexts:
        return "Aucun profil de joueur à sauvegarder avant le regroupement."
    done = []
    for ctx in contexts:
        try:
            dest = profile_backups.create(ctx, BACKUP_REASON, base)
        except profile_backups.BackupError as exc:
            raise MoveError(f"sauvegarde du profil « {ctx.name or ctx.id} » impossible : {exc}") from None
        src = _files_of(ctx.root, profile_backups.SKIPPED)
        copy = _files_of(dest, (profile_backups.MANIFEST,))
        if src != copy:
            missing = sorted(set(src) - set(copy))[:3] or sorted(k for k in src if src[k] != copy.get(k))[:3]
            raise MoveError(f"la sauvegarde du profil « {ctx.name or ctx.id} » ne correspond pas au profil "
                            f"(par exemple : {', '.join(missing) or 'fichiers en trop'})")
        done.append(f"« {ctx.name or ctx.id} » ({len(src)} fichiers)")
    return ("Profils sauvegardés et vérifiés avant le regroupement, dans ~/OpenRide/Sauvegardes/profils : "
            + ", ".join(done) + ".")


def _session_running(home: Path | None) -> bool:
    from . import profiles

    base = install_paths.openride_dir(home) / profiles.PROFILES_DIRNAME
    for ctx in profiles.list_contexts(base):
        lock = profiles.ProfileLock(ctx)
        try:
            lock.acquire()
        except profiles.ProfileContextError:
            return True
        lock.release()
    return False


def _link_back(old: Path, new: Path) -> None:
    """Lien de l'ancien emplacement vers le nouveau (retour en arrière, outils du dépôt)."""
    if not old.exists() and not old.is_symlink():
        old.parent.mkdir(parents=True, exist_ok=True)
        os.symlink(new, old, target_is_directory=True)


def move_one(name: str, old: Path, new: Path, home: Path | None = None) -> tuple[str, str]:
    """Déplace un dossier ; renvoie (« moved » ou « copied », ligne en mots). Lève `MoveError` (l'ancien
    dossier est alors intact et le nouveau absent)."""
    _guard_world_cache(old, home)
    _guard_world_cache(new, home)
    before = inventory(old)
    new.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.rename(old, new)
    except OSError as exc:
        if exc.errno != errno.EXDEV:
            raise MoveError(f"{name} : déplacement de {old} impossible ({exc.strerror or exc})") from None
        return _copy_other_disk(name, old, new, before)
    after = inventory(new)
    if not after.same(before):
        try:
            os.rename(new, old)
        except OSError as exc:   # pragma: no cover - le dossier vient d'être déplacé dans l'autre sens
            raise MoveError(f"{name} : contrôle faux après le déplacement, et retour impossible ({exc}) ; "
                            f"les fichiers sont dans {new}") from None
        raise MoveError(f"{name} : contrôle faux après le déplacement ({before.words()} avant, "
                        f"{after.words()} après) ; remis à sa place")
    try:
        _link_back(old, new)
    except OSError:
        pass   # le lien est un confort : le jeu lit déjà le nouvel emplacement
    return "moved", f"{name} ({before.words()}) : {old} → {new}"


def _copy_other_disk(name: str, old: Path, new: Path, before: Inventory) -> tuple[str, str]:
    tmp = new.with_name(new.name + TMP_SUFFIX)
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        shutil.copytree(old, tmp, symlinks=True)
    except (OSError, shutil.Error) as exc:
        shutil.rmtree(tmp, ignore_errors=True)
        raise MoveError(f"{name} : copie depuis un autre disque impossible ({exc})") from None
    after = inventory(tmp)
    if not after.same(before):
        shutil.rmtree(tmp, ignore_errors=True)
        raise MoveError(f"{name} : contrôle faux après la copie ({before.words()} avant, {after.words()} après)")
    os.rename(tmp, new)
    return "copied", f"{name} ({before.words()}) : {old} → {new}"


def migrate(paquet_old: Path, home: Path | None = None, now: datetime | None = None) -> Report:
    """Le déménagement complet (voir l'en-tête). Ne lève pas : tout est dans le `Report`."""
    report = Report()
    todo = pending(paquet_old, home)
    if not todo:
        return report
    if _session_running(home):
        report.failed.append("une séance est en cours ; ce sera fait au prochain lancement")
        return report
    world_before = world_cache_print(home)
    try:
        report.backup = backup_profiles(home)
    except (MoveError, OSError) as exc:
        report.failed.append(f"{exc} ; rien n'a été déplacé, ce sera retenté au prochain lancement")
        return report
    for name, old, new in todo:
        try:
            kind, line = move_one(name, old, new, home)
        except MoveError as exc:
            report.failed.append(str(exc))
            continue
        (report.moved if kind == "moved" else report.copied_kept).append(line)
    report.world_cache_same = world_cache_print(home) == world_before
    if report.moved or report.copied_kept:
        _write_mark(report, home, now)
    return report


def _write_mark(report: Report, home: Path | None, now: datetime | None) -> None:
    mark = install_paths.openride_dir(home) / install_paths.MARQUE
    data: dict = {}
    try:
        data = json.loads(mark.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    history = data.get("historique", []) if isinstance(data.get("historique"), list) else []
    history.append({"le": (now or datetime.now()).isoformat(timespec="seconds"), "deplaces": report.moved,
                    "copies_ancien_garde": report.copied_kept, "pas_faits": report.failed,
                    "cache_monde_inchange": report.world_cache_same})
    data = {"dossier_unique": 1, "historique": history}
    tmp = mark.with_name(mark.name + ".tmp")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, mark)
    except OSError:
        pass
