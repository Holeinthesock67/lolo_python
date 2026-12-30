#!/usr/bin/env python3
"""Écrit les scripts des podcasts avec l'API Gemini (remplace la tâche planifiée Claude).

Pour chaque émission dont c'est le jour (colonne « Jour » du Sheet) :
  1. lit la compilation de la semaine déjà présente sur le Pi (~/podcast-data/<id>/weekly/) ;
  2. envoie à Gemini les consignes (PROMPT_ecriture.md), les caractéristiques de l'émission,
     le début des scripts précédents et la source ;
  3. contrôle le script reçu (format, sections, longueur, règles d'écriture) et demande
     une correction à Gemini si besoin (3 essais au plus) ;
  4. dépose le script sur le Drive, où podcast.py le prend pour fabriquer le MP3.

Deux modes (réglés par MODE dans ~/.ecriture.env, ou --test / --live) :
  test  (défaut) : le script va dans « <dossier>/scripts_gemini » : podcast.py l'ignore,
                   on peut le comparer à celui de Claude sans rien risquer ;
  live           : le script va dans « <dossier>/scripts » : il devient l'épisode.

Usage :
  ecriture.py                       émissions du jour (cron, chaque heure : sans effet si déjà fait)
  ecriture.py --emission ia         une émission, quel que soit le jour
  ecriture.py --emission ia --force nouvelle version même si la source n'a pas changé
  ecriture.py --emission ia --dry-run   montre le message envoyé, sans appeler Gemini

Configuration : ~/.ecriture.env (chmod 600), jamais sur GitHub :
  GEMINI_API_KEY=AIza...
  GEMINI_MODEL=gemini-3.8-flash
  MODE=test
"""
import argparse
import datetime as dt
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from commun import (DATA, HOME, alerte, load_emissions, load_json, log, publier_etat, rclone,
                    run, save_json, select, today_name)

DIR = Path(__file__).resolve().parent
PROMPT_FILE = DIR / "PROMPT_ecriture.md"
ENV_FILE = HOME / ".ecriture.env"
DEFAULT_MODEL = "gemini-3.8-flash"
DEFAULT_FALLBACK_MODEL = "gemini-3.5-flash-lite"
API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
HTTP_TIMEOUT = 900          # secondes : un long script avec une grosse source peut prendre plusieurs minutes
HTTP_TRIES = 3
TEMPERATURE = 0.8
MAX_OUTPUT_TOKENS = 32768

WORDS_PER_MIN = 150
MAX_ATTEMPTS = 3            # script initial + 2 corrections
TOL_RETRY = 0.15            # écart de longueur qui déclenche une correction
TOL_ACCEPT = 0.25           # écart toléré au dernier essai
MAX_REPLIQUE = 120          # mots par réplique
SECTIONS = {"debat": ["OUVERTURE", "DEBAT", "REVUE", "CLOTURE"],
            "revue": ["OUVERTURE", "REVUE", "CLOTURE"]}
BANNED = re.compile(r"\b(par ailleurs|en outre|néanmoins|cependant|ainsi|en effet)\b", re.I)
PREVIOUS_WEEKS = 4
PREVIOUS_CHARS = 1800
END_MARK = "## FIN DE LA SOURCE"


# ---------- configuration ----------

def read_config():
    cfg = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip().strip("\"'")
    for k in ("GEMINI_API_KEY", "GEMINI_MODEL", "GEMINI_FALLBACK_MODEL", "MODE"):
        if os.environ.get(k) is not None:
            cfg[k] = os.environ[k]
    model = cfg.get("GEMINI_MODEL", DEFAULT_MODEL)
    fallback = cfg.get("GEMINI_FALLBACK_MODEL", DEFAULT_FALLBACK_MODEL)
    return {"key": cfg.get("GEMINI_API_KEY", ""), "model": model,
            "fallback_model": fallback if fallback and fallback != model else "",
            "mode": cfg.get("MODE", "test").lower()}


# ---------- appel à Gemini ----------

def _call_model(key, model, system, messages):
    """Un appel API sur un modèle donné, avec nouvelles tentatives sur erreurs temporaires."""
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": messages,
            "generationConfig": {"temperature": TEMPERATURE, "maxOutputTokens": MAX_OUTPUT_TOKENS}}
    req = urllib.request.Request(
        API_URL.format(model=model), data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key})
    for attempt in range(1, HTTP_TRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
                data = json.load(resp)
            break
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300]
            if exc.code in (429, 500, 502, 503, 504) and attempt < HTTP_TRIES:
                log(f"  Gemini ({model}) HTTP {exc.code}, nouvel essai dans {60 * attempt} s")
                time.sleep(60 * attempt)
                continue
            raise RuntimeError(f"Gemini ({model}) HTTP {exc.code} : {detail}")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if attempt < HTTP_TRIES:
                log(f"  Gemini ({model}) injoignable ({str(exc)[:80]}), nouvel essai dans {60 * attempt} s")
                time.sleep(60 * attempt)
                continue
            raise RuntimeError(f"Gemini ({model}) injoignable : {str(exc)[:200]}")
    cand = (data.get("candidates") or [{}])[0]
    parts = (cand.get("content") or {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts)
    if not text.strip():
        raise RuntimeError(f"réponse vide de Gemini ({model} : {data.get('promptFeedback') or cand.get('finishReason')})")
    return text, cand.get("finishReason")


def call_gemini(cfg, system, messages):
    """Renvoie (texte, finishReason). Bascule sur GEMINI_FALLBACK_MODEL si le modèle principal est saturé."""
    try:
        return _call_model(cfg["key"], cfg["model"], system, messages)
    except RuntimeError as exc:
        fb = cfg.get("fallback_model")
        if fb and any(code in str(exc) for code in ("HTTP 429", "HTTP 500", "HTTP 502", "HTTP 503", "HTTP 504", "injoignable")):
            log(f"  modèle {cfg['model']} indisponible, repli sur {fb}")
            return _call_model(cfg["key"], fb, system, messages)
        raise


# ---------- construction du message ----------

def previous_openings(d, current_week):
    """Début des scripts des dernières semaines (écrits par Gemini ou par Claude)."""
    files = {}
    for folder in (d / "ecriture" / "test", d / "ecriture" / "live", d / "scripts"):
        for f in folder.glob("*_script*.txt") if folder.exists() else []:
            m = re.match(r"^(\d{4}-W\d{2})_script", f.name)
            if m and m.group(1) != current_week:
                files[m.group(1)] = f
    out = []
    for week in sorted(files, reverse=True)[:PREVIOUS_WEEKS]:
        txt = files[week].read_text(encoding="utf-8", errors="replace")
        out.append(f"### Semaine {week}\n{txt[:PREVIOUS_CHARS].rstrip()}\n[…]")
    return out


def build_message(em, source, openings, today, week):
    target = em["duree"] * WORDS_PER_MIN
    parts = [
        "# Émission à écrire",
        f"- Nom : {em['nom']}",
        f"- Format : {em['format']}",
        f"- Semaine : {week} (aujourd'hui : {today.isoformat()})",
        f"- Durée visée : {em['duree']} minutes, soit environ {target} mots "
        f"(entre {int(target * 0.9)} et {int(target * 1.1)})",
        f"- Voix A : {em['prenom_a']} ; voix B : {em['prenom_b']}",
        f"- Consignes propres à l'émission (elles l'emportent en cas de contradiction) : "
        f"{em['consignes'] or 'aucune'}",
        "",
        "# Débuts des scripts précédents (pour ne pas refaire les mêmes sujets)",
        "\n\n".join(openings) if openings else "Aucun script précédent.",
        "",
        "# Fichier source de la semaine",
        source,
        "",
        "# Demande",
        f"Écris maintenant le script complet de l'émission « {em['nom']} », format {em['format']}. "
        "Réponds uniquement avec le script, du premier marqueur ## jusqu'à la ligne FIN.",
    ]
    return "\n".join(parts)


# ---------- contrôle du script ----------

def clean(text):
    """Remet en forme ce que Gemini écrit parfois (gras, balises de code, marqueurs mal espacés)."""
    lines = []
    for l in text.replace("\r", "").splitlines():
        l = l.strip().lstrip("﻿")
        if not l or l.startswith("```"):
            continue
        l = re.sub(r"^\*{0,2}(A|B)\*{0,2}\s*:\s*\*{0,2}\s*", r"\1: ", l)
        l = re.sub(r"^#{2,}\s*", "## ", l)
        if re.fullmatch(r"\W*FIN\W*", l):
            l = "FIN"
        lines.append(l)
    return lines


def validate(lines, em):
    """Renvoie (erreurs de structure, remarques d'écriture, nombre de mots, écart à la cible)."""
    hard, soft = [], []
    target = em["duree"] * WORDS_PER_MIN
    ended = bool(lines) and lines[-1] == "FIN"
    if not ended:
        hard.append("la dernière ligne doit être exactement FIN")
    body = lines[:-1] if ended else lines
    sections = [l[3:].strip() for l in body if l.startswith("## ")]
    if sections != SECTIONS[em["format"]]:
        hard.append(f"sections attendues {SECTIONS[em['format']]} dans cet ordre, trouvées {sections}")
    words = n = 0
    for i, l in enumerate(body, start=1):
        if l.startswith("## "):
            continue
        m = re.match(r"^(A|B): (.+)$", l)
        if not m:
            hard.append(f"la ligne {i} ne commence ni par « A: », ni par « B: », ni par « ## » : « {l[:50]} »")
            continue
        txt = m.group(2)
        w = len(txt.split())
        words += w
        n += 1
        if w > MAX_REPLIQUE:
            soft.append(f"ligne {i} : réplique de {w} mots (maximum {MAX_REPLIQUE}), à couper")
        if re.search(r"\d", txt):
            soft.append(f"ligne {i} : chiffres à écrire en toutes lettres")
        c = BANNED.search(txt)
        if c:
            soft.append(f"ligne {i} : connecteur de l'écrit « {c.group(0)} » à remplacer par un connecteur de l'oral")
        if re.search(r"[()\[\]*_#<>]|https?://", txt):
            soft.append(f"ligne {i} : parenthèses, markdown ou URL interdits")
    if n < 10:
        hard.append("script beaucoup trop court (moins de dix répliques)")
    gap = (words - target) / target if target else 0
    return hard, soft, words, gap


def feedback(hard, soft, words, gap, target, truncated):
    msgs = list(hard[:6]) + list(soft[:10])
    if len(soft) > 10:
        msgs.append(f"… et {len(soft) - 10} autres remarques du même genre")
    if abs(gap) > TOL_RETRY:
        verb = "rallonge" if gap < 0 else "raccourcis"
        msgs.append(f"le script fait {words} mots, la cible est {target} à dix pour cent près : {verb}-le")
    if truncated:
        msgs.append("ta réponse a été coupée avant la fin : écris un script plus concis, qui se termine par FIN")
    return ("Le script a ces défauts :\n- " + "\n- ".join(msgs) +
            "\nRenvoie le script complet corrigé, rien d'autre, de `## OUVERTURE` à `FIN`.")


def write_script(cfg, system, em, message):
    """Boucle d'essais. Renvoie (lignes, erreurs de structure, remarques, mots, écart) du meilleur essai."""
    target = em["duree"] * WORDS_PER_MIN
    messages = [{"role": "user", "parts": [{"text": message}]}]
    best = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        log(f"  [{em['id']}] essai {attempt}/{MAX_ATTEMPTS} (modèle {cfg['model']})")
        try:
            text, finish = call_gemini(cfg, system, messages)
        except RuntimeError:
            if best is not None and not best[2] and abs(best[5]) <= TOL_ACCEPT:
                log(f"  [{em['id']}] essai {attempt} échoué, conservation du meilleur essai précédent")
                break
            raise
        lines = clean(text)
        hard, soft, words, gap = validate(lines, em)
        truncated = finish == "MAX_TOKENS"
        log(f"  [{em['id']}] {words} mots (cible {target}), {len(hard)} erreur(s) de structure, "
            f"{len(soft)} remarque(s)")
        score = len(hard) * 1000 + len(soft) + abs(gap) * 100
        if best is None or score < best[0]:
            best = (score, lines, hard, soft, words, gap)
        if not hard and not soft and abs(gap) <= TOL_RETRY and not truncated:
            break
        if attempt < MAX_ATTEMPTS:
            messages += [{"role": "model", "parts": [{"text": text}]},
                         {"role": "user", "parts": [{"text": feedback(hard, soft, words, gap, target, truncated)}]}]
    return best[1:]


# ---------- dépôt ----------

def remote_names(path):
    try:
        res = run(["rclone", "lsf", "--contimeout", "30s", "--timeout", "60s", path], timeout=120)
        return set(res.stdout.split())
    except Exception:
        return set()


def free_name(week, taken):
    name = f"{week}_script.txt"
    n = 1
    while name in taken:
        n += 1
        name = f"{week}_script_v{n}.txt"
    return name


def process(em, cfg, args, today):
    d = DATA / em["id"]
    year, wk, _ = today.isocalendar()
    week = f"{year}-W{wk:02d}"
    mode = "live" if args.live else "test" if args.test else cfg["mode"]
    if mode not in ("live", "test"):
        alerte(f"[{em['id']}] MODE « {mode} » inconnu (live ou test)")
        return
    source_file = d / "weekly" / f"{week}_source.md"
    if not source_file.exists():
        alerte(f"[{em['id']}] pas de compilation {week}_source.md sur le Pi (veille.py build-week pas encore passé ?)")
        return
    source = source_file.read_text(encoding="utf-8")
    if END_MARK not in source[-200:]:
        log(f"[{em['id']}] ancienne compilation sans marqueur de fin : lue telle quelle")
    out_dir = d / "ecriture" / mode
    out_dir.mkdir(parents=True, exist_ok=True)
    state_file = d / "ecriture" / "etat.json"
    state = load_json(state_file, {})
    prev = state.get(mode, {}).get(week)
    mtime = int(source_file.stat().st_mtime)
    dest = f"{em['remote']}/" + ("scripts" if mode == "live" else "scripts_gemini")

    if prev and not args.force and not args.dry_run:
        if prev["source_mtime"] >= mtime and prev.get("uploaded"):
            log(f"[{em['id']}] script de {week} déjà écrit ({mode}), rien à faire")
            return
        if prev["source_mtime"] >= mtime and not prev.get("uploaded"):
            local = out_dir / prev["file"]
            if local.exists():
                try:
                    rclone("copyto", str(local), f"{dest}/{prev['file']}")
                    prev["uploaded"] = True
                    save_json(state_file, state)
                    log(f"[{em['id']}] {prev['file']} envoyé sur le Drive ({mode})")
                except Exception as exc:
                    alerte(f"[{em['id']}] envoi de {prev['file']} raté : {str(exc)[:200]}. Nouvel essai au prochain passage")
                return

    system = PROMPT_FILE.read_text(encoding="utf-8")
    message = build_message(em, source, previous_openings(d, week), today, week)
    log(f"[{em['id']}] {week} : message de {len(message) // 1000} Ko (environ {len(message) // 4000} k jetons), mode {mode}")
    if args.dry_run:
        print(message[:1500] + "\n[…]\n" + message[-600:])
        return
    if not cfg["key"]:
        alerte(f"[{em['id']}] clé Gemini absente (fichier {ENV_FILE} ou variable GEMINI_API_KEY)")
        return

    lines, hard, soft, words, gap = write_script(cfg, system, em, message)
    if hard or abs(gap) > TOL_ACCEPT:
        reasons = "; ".join(hard[:3]) or f"longueur {words} mots pour {em['duree'] * WORDS_PER_MIN} visés"
        alerte(f"[{em['id']}] script {week} rejeté après {MAX_ATTEMPTS} essais ({reasons}). Rien n'a été déposé")
        (out_dir / f"{week}_rejete.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return
    if soft:
        alerte(f"[{em['id']}] script {week} déposé avec {len(soft)} remarque(s) d'écriture non corrigée(s), "
               f"par exemple : {soft[0]}")
    taken = remote_names(dest) | {f.name for f in out_dir.glob("*_script*.txt")}
    name = free_name(week, taken)
    local = out_dir / name
    local.write_text("\n".join(lines) + "\n", encoding="utf-8")
    state.setdefault(mode, {})[week] = {"file": name, "source_mtime": mtime, "uploaded": False,
                                        "date": f"{dt.datetime.now():%Y-%m-%d %H:%M}", "mots": words}
    save_json(state_file, state)
    try:
        rclone("copyto", str(local), f"{dest}/{name}")
        state[mode][week]["uploaded"] = True
        save_json(state_file, state)
        log(f"[{em['id']}] {name} écrit ({words} mots) et envoyé : {dest.replace(em['remote'], em['dossier'])}")
    except Exception as exc:
        alerte(f"[{em['id']}] {name} écrit mais envoi raté : {str(exc)[:200]}. Nouvel essai au prochain passage")


def main():
    ap = argparse.ArgumentParser(description="Écrit les scripts des podcasts avec Gemini")
    ap.add_argument("--emission", help="identifiant d'une émission (quel que soit son jour)")
    ap.add_argument("--force", action="store_true", help="nouvelle version même si la source n'a pas changé")
    ap.add_argument("--dry-run", action="store_true", help="affiche le message, n'appelle pas Gemini")
    grp = ap.add_mutually_exclusive_group()
    grp.add_argument("--live", action="store_true", help="dépose dans « scripts » (devient l'épisode)")
    grp.add_argument("--test", action="store_true", help="dépose dans « scripts_gemini » (comparaison)")
    args = ap.parse_args()
    cfg = read_config()
    today = dt.date.today()
    try:
        emissions, warnings = load_emissions()
    except RuntimeError as exc:
        alerte(f"configuration illisible : {exc}")
        publier_etat("ecriture")
        return
    for w in warnings:
        alerte(f"CONFIGURATION : {w}")
    todo = select(emissions, args.emission)
    if not args.emission:
        todo = [e for e in todo if e["jour"] == today_name()]
    if not todo:
        log("Aucune émission à écrire aujourd'hui.")
    for em in todo:
        try:   # une émission en panne ne bloque pas les suivantes
            process(em, cfg, args, today)
        except Exception as exc:
            alerte(f"[{em['id']}] erreur inattendue : {type(exc).__name__} : {str(exc)[:300]}")
    if not (args.emission or args.dry_run):
        publier_etat("ecriture")


if __name__ == "__main__":
    main()
