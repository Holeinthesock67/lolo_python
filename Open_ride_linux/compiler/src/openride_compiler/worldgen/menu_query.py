"""Recherche de lieux du globe (lot W11 ; lot MO3, 4/12 : sélecteur de parcours, carte et régions retirées).

Le core ne dépend pas du compilateur : il lance `python -m openride_compiler.worldgen.menu_query search`
et lit une ligne JSON sur la sortie standard (`docs/contracts/ipc_v1.md`, message `places`). Commande :

    search  --text T [--limit N]            lieux des bases locales dont le nom contient T

Options communes : `--config chemin` (config.toml du cœur). Une erreur donne `{"error": "..."}` et le code 1.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

from ..errors import CompileError
from .osmdb import OsmDb
from .store import WorldCache

MAX_PLACES = 50


def _databases(cache: WorldCache, lat: float | None = None, lon: float | None = None) -> list[tuple[str, Path]]:
    """Bases locales présentes ; avec un point, seulement celles dont la boîte le contient (ou sans boîte)."""
    out = []
    for r in cache.regions():
        path = cache.osm_db_path(r["id"])
        if not path.is_file():
            continue
        box = r.get("bbox")
        if lat is not None and lon is not None and box and len(box) == 4 \
                and not (box[0] <= lon <= box[2] and box[1] <= lat <= box[3]):
            continue
        out.append((r["id"], path))
    return out


def search(cache: WorldCache, text: str, limit: int = MAX_PLACES) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for _region, path in _databases(cache):
        with OsmDb(path) as db:
            for p in db.search_places(text, limit):
                items.append({"name": p.name, "kind": p.kind, "lat": round(p.lat, 5), "lon": round(p.lon, 5),
                              "cached": True, "source": "base"})
        if len(items) >= limit:
            break
    return items[:limit]


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="menu_query", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", type=Path)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("search")
    s.add_argument("--text", required=True)
    s.add_argument("--limit", type=int, default=MAX_PLACES)
    args = ap.parse_args(argv)
    try:
        cache = WorldCache.from_config(args.config)
        try:
            out: dict[str, Any] = {"items": search(cache, args.text, args.limit)}
        finally:
            cache.close()
    except (CompileError, OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False))
        return 1
    print(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
