"""Réglages proposés au menu (lots O3 et O4) : liste fermée, valeurs, pas au Click, écriture.

Chaque réglage est une clé `section.clé` de `config.toml`. Les bornes et les choix viennent de
`config.py` (`BOUNDS`, `CHOICES`), jamais recopiés ici ; les thèmes proposés sont `default` et les
dossiers de `~/OpenRide/Themes/` qui contiennent un `theme.json` (lot N10).

`current(cfg)` donne la liste pour le message IPC `settings` (contrat révision 1.3) et pour
`openride-core settings --json` ; chaque élément :

    {"key": "rider.ftp_w", "label": "FTP", "group": "rider", "type": "int", "value": 250, "min": 50,
     "max": 600, "step": 5, "unit": "W", "applies": "next_session"}

`group` range le réglage dans un sous-écran de « Réglages » (`GROUPS` : cycliste, séance, graphisme,
son, vent, avancé) ; l'engine donne les titres. Lot NI2 (audit des éléments inutiles du 21 novembre) : `screen`
pour un réglage de son propre écran (une seule place par réglage), et `when` pour une ligne qui dépend d'un
autre choix (règle commune : l'engine la cache quand elle est sans effet). `help` (facultatif) : légende d'un réglage dont les choix ne
se comprennent pas seuls, montrée par l'engine sur la carte de détail (lot U16). Le message est envoyé en parties comme `routes` (lot O27).

`type` vaut `int` ou `choice` (avec `choices`) ; `applies` vaut `next_session` (prise en compte à
la séance suivante, sans relancer), `now` (qualité, thème, biome, mode d'affichage, courbes, images/s,
jauge d'abri et volumes : l'engine les applique tout de suite ; le lanceur passe aussi la qualité, le niveau des
textures (retiré du menu au lot NI2, toujours lu dans le fichier), le thème, le biome, le gravel et le mode d'affichage à l'engine aux lancements suivants) ou `relaunch` (relief ; décor vivant jusqu'au lot NI4 :
passés par le lanceur à l'engine ;
progression : lue au démarrage du core ; pris au prochain lancement, l'engine propose de relancer, lot O26).

Deux règles de forme valent pour toutes les clés (lot O26) : un booléen du fichier est un choix `on` /
`off` au menu ; `Setting.scale` multiplie un nombre du fichier pour l'afficher en entier au menu (relief
2,5 affiché 250 %), et le divise à l'écriture.
`apply(cfg, changes, path)` valide, écrit chaque réglage dans son fichier (commentaires et reste du
fichier gardés, copie `.bak`) puis met à jour `cfg` en mémoire.

Portée (série MJ, lot MJ4) : `Setting.scope` vaut `profil` pour les réglages qui suivent le joueur
(`config.PROFILE_KEYS` : cycliste, séance, vent, caméra, courbes) et `machine` pour les autres
(graphisme, affichage, volumes) ; un réglage `profil` s'écrit dans le `profil.toml` du profil en
cours, ou dans `config.toml` sans profil. L'engine n'en sait rien.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import config as config_mod
from . import config_edit

THEMES_DIR = Path.home() / "OpenRide" / "Themes"


@dataclass(frozen=True)
class Setting:
    key: str
    label: str
    group: str
    step: float = 1
    unit: str = ""
    applies: str = "next_session"
    scale: float = 1   # valeur du menu = valeur du fichier × scale (lot O26)
    help: str = ""

    @property
    def section(self) -> str:
        return self.key.split(".", 1)[0]

    @property
    def name(self) -> str:
        return self.key.split(".", 1)[1]

    @property
    def menu_group(self) -> str:
        """Groupe envoyé à l'engine : `screen` pour un réglage qui a son propre écran (lot NI2), sinon `group`."""
        return SCREEN_GROUP if self.section in SCREEN_SECTIONS or self.key in SCREEN_KEYS else self.group

    @property
    def scope(self) -> str:
        """« profil » (suit le joueur) ou « machine » ; tiré de `config.PROFILE_KEYS`."""
        return "profil" if config_mod.is_profile_key(self.section, self.name) else "machine"


# Lot NI2 (audit des éléments inutiles du 21/11, R1 : une seule place par réglage) : les réglages d'un mode ou
# d'un écran qui a les siens (écran Prêt du Dernier survivant, du Grand Prix et de la Course, écran de la séance
# conseillée) vont dans le groupe `screen`, que l'écran « Réglages » ne montre pas ; ils restent dans la liste
# `settings` pour ces écrans et pour `set_setting`.
SCREEN_GROUP = "screen"
SCREEN_SECTIONS = ("survivor", "grandprix", "race", "coach")
# Lot NI3 : réglages d'une ligne d'écran hors de ces sections ; `bots.objective` est la ligne « Intensité du
# jour » des écrans Prêt à bots (lot R1), plus dans « Réglages › Séance ».
SCREEN_KEYS = ("bots.objective",)

SETTINGS: tuple[Setting, ...] = (
    # Cycliste
    Setting("rider.ftp_w", "FTP", "rider", 5, "W"),
    Setting("rider.mass_kg", "Poids", "rider", 1, "kg"),
    Setting("rider.hr_max_bpm", "FC max", "rider", 1, "bpm"),
    Setting("bike.mass_kg", "Poids du vélo", "rider", 1, "kg"),
    # Séance ; bonus et niveau des bots du mode classique (série T, lots T7, T10 et T13)
    Setting("trainer.difficulty_pct", "Difficulté", "ride", 10, "%",
            help="Part de la pente envoyée au trainer en SIM : à 50 %, une côte de 6 % se roule à 3 %. "
                 "Sans effet en ERG."),
    Setting("gearing.start_gear", "Braquet de départ", "ride", 1),
    # Trois jeux de bonus (série TT, lots TT1 et TT7) ; détail de chaque bonus au guide, section 4
    Setting("powerups.mode", "Bonus", "ride",
            help="Non : aucun bonus. Classiques : Plume, Casque aéro, Puissance. Tactiques : les sept, "
                 "avec Enclume, Aspiration +, Échappée et Rouleau, tirés selon le terrain devant. "
                 "Z lance le bonus en réserve ; refusé en ERG."),
    # Lot NI3 (un seul réglage de difficulté des bots) : « Niveau des bots » (`bots.level_pct`) retiré du menu
    # (`migration_reglages.RETIRED`) ; l'objectif se choisit sur la ligne « Intensité du jour » des écrans Prêt
    # (lot R1), sa seule place (`SCREEN_KEYS`).
    Setting("bots.objective", "Objectif des bots", "ride",   # lot BT1
            help="Part de l'effort tenable sur la durée de la course que visent les bots : Tempo, une course "
                 "qu'on peut gagner sans se mettre dans le rouge. Au vélodrome, l'objectif suit l'épreuve."),
    Setting("bots.elo", "Bots selon ta cote", "ride",   # lot BOT-elo ; libellé court (lot NI3)
            help="Oui : ta cote et celle de chaque bot changent après chaque course à classement (Grand Prix, "
                 "Course, Dernier survivant, piste en groupe) ; le peloton gagne 2,5 % de puissance par 100 points "
                 "de ta cote, et le perd quand tu perds. Non : les bots suivent l'Intensité du jour seule."),
    # Option « gravel » (lot U16, partie gravel) : coupée par défaut, roulement du core et rendu de l'engine
    Setting("gravel.mode", "Gravel", "ride",
            help="Coupé : bitume partout. Chemins réels : seules les portions non revêtues du parcours. "
                 "Chemin compact, gravier ou terre : toute la route. Roulement 2 à 3 fois plus dur, "
                 "dans la limite de la pente ajoutée maximale."),
    # Pilotage du trainer hors ERG (lots RC1-RC3, choix du propriétaire du 1er novembre) : résistance calculée
    # par le core (aucun lâcher après le sprint aux essais 7rc2) ou SIM du trainer ; choix d'essai rangé en
    # Avancé au lot NI2 (R7)
    Setting("trainer.control", "Pilotage du trainer", "advanced"),
    Setting("depart.mode", "Départ", "ride"),   # lot O36 : au pédalage ou immédiat
    Setting("depart.cadence_rpm", "Cadence de départ", "ride", 5, "tr/min"),
    Setting("depart.echauffement_min", "Échauffement avant une course", "ride", 5, "min",   # demande du 21/11
            help="Avant le Dernier survivant, le Grand Prix et les épreuves du vélodrome : échauffement sur place "
                 "en ERG, en watts, montée douce puis deux accélérations. Z le passe ; 0 : aucun."),
    Setting("ride.auto_draft", "Placement dans la roue", "ride"),   # lot AS2
    Setting("ride.vehicle_draft", "Abri derrière les véhicules", "ride"),   # lot AS6
    Setting("ride.fil_rouge", "Fil rouge en séance libre", "ride",   # lot FIL1, optionnel (choix du 14/12)
            help="Oui : en séance libre, une petite mission toutes les 2 à 3 minutes (cadence, sprint, "
                 "récupération, montée, descente, rattraper un bot), jamais deux fois la même. Réussie ou "
                 "ratée, la suivante arrive. Coupé en ERG."),
    # Dernier survivant (série DS, lot DS2) ; écran du mode au lot DS7
    Setting("survivor.opponents", "Survivant : adversaires", "ride"),
    Setting("survivor.spacing_km", "Survivant : écart des arches", "ride", 1, "km"),
    Setting("survivor.spread", "Survivant : écart de niveau", "ride"),
    Setting("survivor.after_out", "Survivant : si éliminé", "ride"),
    # Grand Prix des objets (série GP, lot GP2) ; écran du mode et entrée à l'accueil au lot GP9
    Setting("grandprix.opponents", "Grand Prix : adversaires", "ride"),
    Setting("grandprix.laps", "Grand Prix : tours du circuit", "ride"),
    Setting("grandprix.chaos", "Grand Prix : chaos", "ride"),
    Setting("grandprix.box_every_m", "Grand Prix : écart des boîtes", "ride", 500, "m"),
    # Course classique contre les bots (lot CR1) : écran du mode à l'accueil
    Setting("race.opponents", "Course : adversaires", "ride"),
    Setting("race.laps", "Course : tours de la boucle", "ride"),
    # Séance conseillée (série CO, lot CO3) : aussi réglés depuis l'écran du conseil (lot CO5)
    Setting("coach.objectif", "Conseil : objectif", "ride",
            help="Endurance : surtout de l'aérobie léger. Courses : plus d'intensité. Grimpeur : plus "
                 "d'efforts longs au seuil. Change seulement la répartition visée par la séance conseillée."),
    Setting("coach.temps_disponible_min", "Conseil : temps disponible", "ride", 15, "min"),
    Setting("coach.seances_semaine", "Objectif de la semaine", "ride", 1, "séances",   # lot OS1
            help="Séances d'au moins 20 min à rouler du lundi au dimanche, montrées à l'accueil : "
                 "« Semaine : 1 séance sur 2 ». 0 : pas d'objectif, la ligne disparaît."),
    # Graphisme
    Setting("render.quality", "Qualité graphique", "graphics", applies="now",   # aide : lot QG1
            # espaces insécables (\u00a0) : « 80 % » ou « GTX 1060 » jamais coupés en fin de ligne de la carte
            help="Haute : on voit à 8\u00a0km, toute la végétation, brume complète, ombres jusqu'à 600\u00a0m. "
                 "Moyenne : 5\u00a0km, 80\u00a0% de la végétation, brume légère, faite pour une GTX\u00a01060. "
                 "Basse : 3\u00a0km, 30\u00a0% de la végétation, sans brume ni halo : à choisir si l'image saccade."),
    # Style graphique (lot CS1, décisions du propriétaire du 23 novembre : dessin animé complet, « vif », hors Cyber-Rogue)
    Setting("render.style", "Style graphique", "graphics", applies="now",
            help="Réaliste : l'image habituelle. Dessin animé : couleurs vives, ombres en trois tons, contours "
                 "sombres, sol et feuillage en aplats. Ne change pas Cyber-Rogue."),
    # « Textures du décor » (lot P20) retiré du menu au lot NI2 (R5) : « auto » suit la Qualité graphique ;
    # une valeur choisie avant est remise à « auto » par `migration_reglages.py`.
    Setting("render.theme", "Thème", "graphics", applies="now"),
    Setting("render.chart", "Courbes de la séance", "graphics", applies="now"),
    Setting("render.display", "Mode d'affichage", "graphics", applies="now"),
    Setting("render.fps", "Afficher les images/s", "graphics", applies="now"),
    Setting("render.auto_photos", "Photos automatiques", "graphics", applies="now",
            help="Oui : une photo de l'écran à l'arrivée et à chaque record de montée ou de sprint, six au plus "
                 "par séance, rangées dans ~/OpenRide/Captures/ ; le bilan dit combien et où. Elles restent sur le PC."),
    Setting("render.camera", "Vue de caméra", "graphics", applies="now"),
    Setting("render.biome", "Biome du décor", "graphics", applies="now",   # lot U16
            help="Automatique : les biomes du parcours, ou de la région en monde ouvert (prairie tempérée sans "
                 "données). Un autre choix met ce biome sur tout le parcours : sol, végétation, faune et ciel."),
    # Jour et nuit, saisons (lot P19, décision du propriétaire du 8 novembre : coupables séparément, coupés par défaut)
    Setting("render.day_night", "Jour et nuit", "graphics", applies="now",
            help="Coupé : soleil fixe, comme avant. Heure du thème, heure du PC, ou une journée en une heure : "
                 "aube, coucher orangé et nuit étoilée, route toujours lisible."),
    Setting("render.seasons", "Saisons", "graphics", applies="now",
            help="Coupées : l'été, comme avant. Selon le thème, selon la date (mois ci-dessous, hémisphère du "
                 "parcours, calendrier de chaque biome), au hasard à chaque parcours (hiver deux fois moins "
                 "souvent) ou une saison au choix : feuillages d'automne, arbres nus et neige plus bas l'hiver."),
    Setting("render.month", "Mois", "graphics", applies="now",   # lot U13b
            help="Date du PC, ou un mois au choix (le 15) : saisons « selon la date » et longueur du jour."),
    # « Décor vivant » (lot O26) retiré du menu au lot NI4 (R10) : toujours actif, son coût réglé par la Qualité
    # graphique ; « Son » (groupe Son) coupe tous les sons d'un seul choix.
    # « Relief exagéré » retiré du menu au lot RP4 (relief perçu, version courte, choix du propriétaire du 3/12) :
    # 150 % pour tous ; la clé reste pour les bancs et les vitrines.
    # Son : volumes par catégorie (docs/AUDIO.md, bus audio de l'engine), curseur de 0 à 100 %
    # Lot NI4 : « Son » coupe tout d'un seul choix (les volumes gardent leur valeur et se cachent, règle WHEN)
    Setting("audio.enabled", "Son", "sound", applies="now"),
    Setting("audio.master_pct", "Général", "sound", 10, "%", "now"),
    Setting("audio.ride_pct", "Vent et roue libre", "sound", 10, "%", "now"),
    Setting("audio.ambience_pct", "Ambiance", "sound", 10, "%", "now"),
    Setting("audio.events_pct", "Bips et événements", "sound", 10, "%", "now"),
    Setting("audio.rogue_sfx_pct", "Cyber-Rogue : bruitages", "sound", 10, "%", "now"),   # lot R18
    Setting("audio.rogue_music_pct", "Cyber-Rogue : musique", "sound", 10, "%", "now"),
    # Vent (lot P16, décisions du propriétaire du 25 octobre : coupé par défaut, plafond de 4 points)
    # Météo du jour (lot P33, décision du propriétaire du 8 novembre : coupée par défaut, activée ici)
    Setting("wind.mode", "Vent", "wind",
            help="Constant ou en rafales : force et direction réglées ci-dessous. Celui du thème : vent du "
                 "thème. Météo du jour : vent réel au départ du parcours, lu par le lanceur chez Open-Meteo "
                 "(position arrondie à 10 km) ; sans réseau, séance sans vent."),
    Setting("wind.speed_kmh", "Force du vent", "wind", 5, "km/h"),
    Setting("wind.from_deg", "Direction du vent", "wind", 45, "°"),
    Setting("wind.gust_pct", "Rafales", "wind", 10, "%"),
    # Lot NI2 (R8, R9) : choix d'essai et plafond commun (vent, abri, gravel) rangés en Avancé
    Setting("wind.max_grade_offset_pct", "Pente ajoutée max", "advanced", 1, "pts",
            help="Points de pente au plus ajoutés à la pente du parcours, pour tout ce qui s'y ajoute : vent, "
                 "abri derrière un coureur ou un véhicule, et roulement du gravel."),
    Setting("wind.feel", "Ressenti du vent", "advanced"),   # lot O26
    # Avancé (lot O27) : plafond de disque des thèmes, progression du Garage. « Télécharger les cartes » et « Cache du
    # monde » retirés du menu au lot MN1 (6.0.1) : sans effet pour le joueur depuis le retrait du monde ouvert ; les
    # clés restent lues dans le fichier (config.EXPERT_KEYS) et ~/OpenRide/Cache/monde n'est jamais touché.
    Setting("render.theme_library_gb", "Place pour les thèmes", "advanced", 1, "Go"),
    Setting("progression.enabled", "Progression et Garage", "advanced", applies="relaunch"),
    Setting("privacy.hide_start", "Zone privée au départ", "advanced",   # lot PZ1
            help="Oui : les fichiers FIT enregistrés ne gardent aucune position "
                 "à moins de 500 m du départ. Temps, distance, puissance et totaux ne changent pas."),
)
BOOL_CHOICES = ("on", "off")
# Sous-écrans de « Réglages », dans l'ordre d'affichage (champ `group` de chaque élément), puis `screen`
# (réglages de leur propre écran, lot NI2). `SETTINGS` est rangé par groupe dans cet ordre, l'ordre d'écriture
# gardé dans un groupe : un réglage changé de groupe (lot NI2) reste écrit près de ses voisins.
GROUPS = ("rider", "ride", "graphics", "sound", "wind", "advanced", SCREEN_GROUP)
SETTINGS = tuple(sorted(SETTINGS, key=lambda s: GROUPS.index(s.menu_group)))
# Règle commune des lignes sans effet (lot NI2, R3) : clé → ((clé dont elle dépend, valeurs du menu), …). La ligne
# n'agit que si l'une de ces clés a une de ses valeurs ; l'engine la cache sinon, sa valeur gardée (champ `when`).
# Une seule table pour tous les réglages : un réglage qui dépend d'un autre choix s'ajoute ici, sans exception.
_WIND_SET = ("wind.mode", ("fixed", "gusty"))
_SOUND_ON = ("audio.enabled", ("on",))   # volumes : sans effet quand le son est coupé (lot NI4)   # force et direction : vent constant ou en rafales seulement
WHEN: dict[str, tuple[tuple[str, tuple[str, ...]], ...]] = {
    "depart.cadence_rpm": (("depart.mode", ("pedalage",)),),
    "render.month": (("render.seasons", ("date",)), ("render.day_night", ("theme", "real", "accelerated"))),
    **{f"audio.{k}_pct": (_SOUND_ON,) for k in ("master", "ride", "ambience", "events", "rogue_sfx", "rogue_music")},
    "wind.speed_kmh": (_WIND_SET,),
    "wind.from_deg": (_WIND_SET,),
    "wind.gust_pct": (("wind.mode", ("gusty",)),),
    "wind.feel": (("wind.mode", ("fixed", "gusty", "theme", "local")),),
}
KEYS = tuple(s.key for s in SETTINGS)


class SettingError(Exception):
    """Réglage inconnu ou valeur refusée ; message lisible qui cite la clé et les bornes."""


def get(key: str) -> Setting:
    for s in SETTINGS:
        if s.key == key:
            return s
    raise SettingError(f"réglage inconnu : {key} (réglages : {', '.join(KEYS)})")


def installed_themes(themes_dir: Path | None = None) -> list[str]:
    base = THEMES_DIR if themes_dir is None else themes_dir
    names = ["default"]
    if base.is_dir():
        names += sorted(d.name for d in base.iterdir()
                        if d.is_dir() and d.name != "default" and (d / "theme.json").is_file())
    return names


def _is_bool(s: Setting) -> bool:
    return isinstance(getattr(config_mod.Config(), s.section).__dict__[s.name], bool)


def choices(s: Setting, themes_dir: Path | None = None) -> list[str] | None:
    if s.key == "render.theme":
        return installed_themes(themes_dir)
    if _is_bool(s):
        return list(BOOL_CHOICES)
    found = config_mod.CHOICES.get((s.section, s.name))
    return list(found) if found else None


def bounds(s: Setting, cfg: config_mod.Config) -> tuple[float, float] | None:
    if s.key == "gearing.start_gear":
        return (1, cfg.gearing.n_gears)
    found = config_mod.BOUNDS.get((s.section, s.name))
    return (found[0] * s.scale, found[1] * s.scale) if found else None


def _value(cfg: config_mod.Config, s: Setting) -> Any:
    v = getattr(getattr(cfg, s.section), s.name)
    if isinstance(v, bool):
        return BOOL_CHOICES[0] if v else BOOL_CHOICES[1]
    return int(round(v * s.scale)) if isinstance(v, float) else v


def _to_file(s: Setting, value: Any) -> Any:
    """Valeur du menu vers la valeur du fichier : booléen pour `on` / `off`, division par `scale`."""
    if _is_bool(s):
        return value == BOOL_CHOICES[0]
    if s.scale != 1:
        return value / s.scale
    return value


def current(cfg: config_mod.Config, themes_dir: Path | None = None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for s in SETTINGS:
        item: dict[str, Any] = {"key": s.key, "label": s.label, "group": s.menu_group, "value": _value(cfg, s),
                                "applies": s.applies}
        if s.help:
            item["help"] = s.help
        if s.key in WHEN:
            item["when"] = [{"key": k, "in": list(v)} for k, v in WHEN[s.key]]
        if s.key == "wind.mode" and cfg.wind.mode == "local":   # état de la dernière lecture (lot P33)
            from . import local_weather

            item["help"] = f"{s.help} {local_weather.status()}"
        ch = choices(s, themes_dir)
        if ch is not None:
            item.update(type="choice", choices=ch)
        else:
            lo, hi = bounds(s, cfg) or (0, 0)
            item.update(type="int", min=math.ceil(lo), max=math.floor(hi), step=int(s.step), unit=s.unit)
        out.append(item)
    return out


def step(cfg: config_mod.Config, key: str, value: Any, direction: int, themes_dir: Path | None = None) -> Any:
    """Valeur suivante (direction +1) ou précédente (−1) : bornée pour un nombre, en boucle pour un choix."""
    s = get(key)
    ch = choices(s, themes_dir)
    if ch is not None:
        i = ch.index(value) if value in ch else 0
        return ch[(i + (1 if direction > 0 else -1)) % len(ch)]
    lo, hi = bounds(s, cfg) or (float("-inf"), float("inf"))
    return int(max(lo, min(hi, value + (s.step if direction > 0 else -s.step))))


def check(cfg: config_mod.Config, key: str, value: Any, themes_dir: Path | None = None) -> Any:
    """Valeur validée (entier pour un nombre) ; `SettingError` sinon."""
    s = get(key)
    ch = choices(s, themes_dir)
    if ch is not None:
        if not isinstance(value, str) or value not in ch:
            raise SettingError(f"{key} : « {value} » refusé (choix : {', '.join(ch)})")
        return value
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        try:
            value = float(str(value).replace(",", "."))
        except ValueError:
            raise SettingError(f"{key} : nombre attendu, reçu « {value} »") from None
    lo, hi = bounds(s, cfg) or (float("-inf"), float("inf"))
    if not lo <= value <= hi:
        raise SettingError(f"{key} : {value:g} hors bornes ({lo:g} à {hi:g})")
    return int(round(value))


def apply(cfg: config_mod.Config, changes: dict[str, Any], path: Path | None = None,
          themes_dir: Path | None = None) -> list[str]:
    """Valide et écrit les réglages, chacun dans le fichier de sa portée ; met `cfg` à jour ;
    renvoie les lignes changées."""
    clean = {k: _to_file(get(k), check(cfg, k, v, themes_dir)) for k, v in changes.items()}
    values = [(get(k).section, get(k).name, v) for k, v in clean.items()]
    try:
        changed = config_edit.update_layers(values, path)
    except config_edit.ConfigEditError as exc:
        raise SettingError(str(exc)) from None
    for k, v in clean.items():
        s = get(k)
        section = getattr(cfg, s.section)
        old = getattr(section, s.name)
        setattr(section, s.name, float(v) if isinstance(old, float) else v)
    return changed


def run(as_json: bool, config_path: Path | None, set_args: list[str] | None = None) -> int:
    """`openride-core settings [--json]` et `openride-core settings set CLÉ VALEUR`."""
    try:
        cfg = config_mod.load(config_path)
    except config_mod.ConfigError as exc:
        print(f"openride-core settings : configuration invalide : {exc}")
        return 1
    if set_args:
        key, raw = set_args
        try:
            changed = apply(cfg, {key: raw}, config_path)   # texte converti en nombre par check()
        except SettingError as exc:
            print(f"openride-core settings : {exc}")
            return 1
        print("; ".join(changed) if changed else "inchangé")
        return 0
    items = current(cfg)
    if as_json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return 0
    for it in items:
        unit = f" {it['unit']}" if it.get("unit") else ""
        when = {"next_session": "séance suivante", "now": "tout de suite", "relaunch": "prochain lancement"}[it["applies"]]
        print(f"{it['key']:<24} {it['label']:<20} {it['value']}{unit}  ({when})")
    return 0

