#!/usr/bin/env python3
"""Plan C, passage final : points du tour visuel d'une route et verdict « route présente à l'image ».

    plan_c_tour.py points MONDE.world TOUR.json [--pas 2000]   # tous les 2 km, chaque pont, l'arrivée
    plan_c_tour.py verdict POINTS.json                          # points.json écrit par tour_visuel.py

Demande du 3/12 (Annecy 07 et 09 refusées : « route sous l'herbe », tronçons jamais chargés) : la route doit être
à l'image sur tout le tracé, pas seulement aux points du paysage. `tour_visuel.py --auto` ajoute départ, arrivée,
montées, village, forêt, eau et frontières de biome ; ce script ajoute un point tous les `--pas` mètres et le milieu
de chaque pont, en vue subjective (la route devant le cycliste). Verdict : ÉCHEC si un point n'a pas de capture ou
si des tuiles restent en attente (tronçons pas chargés : la route ou son décor manquent à l'image).
Bibliothèque standard seulement.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def tour_points(world: Path, step_m: float) -> list[dict]:
    route = json.loads((world / "route.json").read_text(encoding="utf-8"))
    length = float(route["length_m"])
    pts = [{"id": f"km_{int(s // 1000):03d}", "s": float(s), "label": f"Route à {s / 1000:.1f} km"}
           for s in range(int(step_m), int(length), int(step_m))]
    for f in sorted((world / "bridges").glob("chunk_*.json")) if (world / "bridges").is_dir() else []:
        for b in json.loads(f.read_text(encoding="utf-8")).get("bridges", []):
            if isinstance(b.get("s0_m"), (int, float)) and isinstance(b.get("s1_m"), (int, float)):
                mid = (float(b["s0_m"]) + float(b["s1_m"])) / 2.0
                pts.append({"id": f"pont_{b.get('id', len(pts))}", "s": round(mid, 1),
                            "label": f"Pont de {float(b['s1_m']) - float(b['s0_m']):.0f} m"})
    pts.append({"id": "fin", "s": max(0.0, length - 20.0), "label": "Fin du tracé"})
    return [{**p, "camera": "subjective"} for p in sorted(pts, key=lambda p: p["s"])]


def verdict(points_json: Path) -> tuple[bool, list[str]]:
    done = json.loads(points_json.read_text(encoding="utf-8"))
    bad = []
    for p in done:
        pending = (p.get("mesures") or {}).get("pending")
        if not p.get("file"):
            bad.append(f"{p['id']} à {p['s']:.0f} m : pas de capture")
        elif pending is None or int(pending) > 0:
            keys = (p.get("mesures") or {}).get("pending_keys") or []
            bad.append(f"{p['id']} à {p['s']:.0f} m : {pending} tuile(s) en attente (route ou décor pas chargés)"
                       + (f" : {', '.join(map(str, keys))}" if keys else ""))
    return not bad and bool(done), bad or ([] if done else ["aucun point joué"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("points")
    p.add_argument("world", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--pas", type=float, default=2000.0)
    v = sub.add_parser("verdict")
    v.add_argument("points", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "points":
        pts = tour_points(a.world, a.pas)
        a.out.write_text(json.dumps({"description": f"Plan C : {a.world.name}", "world": a.world.name,
                                     "points": pts}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(pts)} point(s)")
        return 0
    ok, bad = verdict(a.points)
    print("route présente à tous les points" if ok else "ÉCHEC : " + " ; ".join(bad))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
