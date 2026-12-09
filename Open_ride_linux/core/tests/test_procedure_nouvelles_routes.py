"""Fiche docs/PROCEDURE_NOUVELLES_ROUTES.md (lot MR1) : chaque commande citée existe.

Comme test_docs_coherence.py pour le guide : un agent qui suit la fiche ne doit jamais tomber sur un script,
une sous-commande ou une option disparus. Lit les textes entre accents graves de la fiche, de CLAUDE.md et
d'AGENTS.md qui lancent `scripts/…` ou `python3 -m openride_compiler …`.
"""

import importlib.util
import re
import shlex
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FICHE = ROOT / "docs" / "PROCEDURE_NOUVELLES_ROUTES.md"
CLI = ROOT / "compiler" / "src" / "openride_compiler" / "cli.py"
# Sous-commandes du chantier A1 (pré-contrôle et cache réseau), citées avant leur fusion : la fiche donne le repli.
A_VENIR = {"route-precheck", "route-prefetch"}


def _mes_routes():
    spec = importlib.util.spec_from_file_location("mes_routes_fiche", ROOT / "scripts" / "mes_routes.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["mes_routes_fiche"] = mod
    spec.loader.exec_module(mod)
    return mod


def _commands(text: str) -> list[list[str]]:
    out = []
    for code in re.findall(r"`([^`\n]+)`", text):
        if code.startswith(("python3 scripts/", "scripts/", "python3 -m openride_compiler ")):
            out.append(shlex.split(code))
    return out


def _compiler_commands() -> set[str]:
    block = CLI.read_text(encoding="utf-8").split("COMMANDS = {", 1)[1].split("}", 1)[0]
    names = set(re.findall(r'"([a-z0-9-]+)"\s*:', block))
    # route-precheck et route-prefetch (NR1, NR2) sont branchées à part par route_precheck.add_parsers
    precheck = (CLI.parent / "route_precheck.py").read_text(encoding="utf-8")
    if "def add_parsers" in precheck:
        names |= set(re.findall(r'\("(route-[a-z]+)", "', precheck.split("def add_parsers", 1)[1]))
    return names


def _subparsers(parser):
    for action in parser._actions:
        if action.__class__.__name__ == "_SubParsersAction":
            return action.choices
    return {}


def test_fiche_cited_by_claude_md_and_agents_md():
    for name in ("CLAUDE.md", "AGENTS.md"):
        assert "docs/PROCEDURE_NOUVELLES_ROUTES.md" in (ROOT / name).read_text(encoding="utf-8"), name


def test_fiche_cites_commands():
    cmds = _commands(FICHE.read_text(encoding="utf-8"))
    assert len(cmds) >= 6
    assert any(c[:2] == ["python3", "scripts/mes_routes.py"] and "construire" in c for c in cmds)


def test_every_cited_command_exists():
    mr = _mes_routes()
    subs = _subparsers(mr.build_parser())
    compiler = _compiler_commands()
    missing = []
    for name in ("PROCEDURE_NOUVELLES_ROUTES.md", "../AGENTS.md", "../CLAUDE.md"):
        path = (ROOT / "docs" / name).resolve()
        for cmd in _commands(path.read_text(encoding="utf-8")):
            if cmd[0] == "python3" and cmd[1] == "-m":
                sub = cmd[3] if len(cmd) > 3 else ""
                if sub not in compiler and sub not in A_VENIR:
                    missing.append(f"{path.name} : openride_compiler {sub}")
                continue
            script = cmd[1] if cmd[0] == "python3" else cmd[0]
            if not (ROOT / script).is_file():
                missing.append(f"{path.name} : {script}")
                continue
            if script == "scripts/mes_routes.py":
                rest = [a for a in cmd[2:] if not a.startswith("--")]
                if rest and rest[0] not in subs:
                    missing.append(f"{path.name} : mes_routes.py {rest[0]}")
                elif rest:
                    known = {o for a in subs[rest[0]]._actions for o in a.option_strings}
                    known |= {"--dossier"}
                    missing += [f"{path.name} : mes_routes.py {rest[0]} {o}" for o in cmd[2:]
                                if o.startswith("--") and o not in known]
    assert not missing, "commandes citées introuvables : " + ", ".join(missing)


def test_a_venir_still_has_fallback_in_fiche():
    """Tant qu'une sous-commande d'A1 manque, la fiche doit donner la commande de repli."""
    text = FICHE.read_text(encoding="utf-8")
    for sub in A_VENIR - _compiler_commands():
        if sub in text:
            assert "Tant qu'il n'existe pas" in text, sub
