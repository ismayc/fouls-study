"""Harvest the NBA's officials list for every game whose play-by-play names
"J.Goble", so the name can be split into John Goble and Jacyn Goble
(decision 18 in docs/design.md). Reads data/calls/ (python/01_calls.py).

One BoxScoreSummaryV3 call per game, as in playoff-series-study's
10_harvest_officials.py. Each game is written as
data/officials/<GAME_ID>.json holding the API's officials list exactly
as returned (gitignored, resumable: files that already exist are skipped).
A game whose call fails three times is logged as FAILED and left for the
next run; after FAIL_STREAK failed games in a row the harvest exits with
status 3 (STALLED), and a fresh process picks up where it left off:

    until python python/08_harvest_officials.py; [ $? -ne 3 ]; do :; done
    python python/08_harvest_officials.py [--limit N]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import polars as pl
from nba_api.stats.library import http

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

# The stats API refuses the library's default User-Agent.
http.STATS_HEADERS["User-Agent"] = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"

from nba_api.stats.endpoints import boxscoresummaryv3  # noqa: E402

OUT = lib.ROOT / "data" / "officials"
DELAY = 1.5
# One process can stop getting answers after a few hundred calls while a
# fresh one is answered at once (playoff-series-study, October 19, 2026).
FAIL_STREAK = 2
STALLED = 3


def wanted_games() -> list[str]:
    """Distinct NBA game ids, 2015-16 on, with a foul naming an ambiguous official."""
    ids: set[str] = set()
    for y in lib.REF_YEARS:
        c = pl.read_parquet(lib.ROOT / "data" / "calls" / f"nba_{y}.parquet", columns=["gameId", "official"])
        ids |= set(c.filter(pl.col("official").is_in(lib.AMBIGUOUS))["gameId"].to_list())
    return sorted(ids)


def fetch(game_id: str) -> list[dict]:  # pragma: no cover - network
    d = boxscoresummaryv3.BoxScoreSummaryV3(game_id=game_id, timeout=60).get_dict()
    return d["boxScoreSummary"].get("officials", [])


def save(game_id: str) -> bool | None:  # pragma: no cover - network
    """False when already on disk, True when saved, None when it failed."""
    dest = OUT / f"{game_id}.json"
    if dest.exists():
        return False
    for attempt in range(3):
        try:
            officials = fetch(game_id)
            break
        except Exception as e:  # noqa: BLE001  network errors surface under several types
            print(f"ERR {game_id} attempt {attempt + 1}: {type(e).__name__}", flush=True)
            time.sleep(15 * (attempt + 1))
    else:
        print(f"FAILED {game_id}", flush=True)
        return None
    dest.write_text(json.dumps(officials))
    print(f"OK  {game_id} officials={len(officials)}", flush=True)
    time.sleep(DELAY)
    return True


def main() -> int:  # pragma: no cover - network
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    ids = wanted_games()
    have = sum((OUT / f"{g}.json").exists() for g in ids)
    print(f"{len(ids)} games wanted, {have} on disk", flush=True)
    asked = streak = 0
    for gid in ids:
        if args.limit and asked >= args.limit:
            break
        result = save(gid)
        asked += result is not False
        streak = streak + 1 if result is None else 0
        if streak >= FAIL_STREAK:
            print(f"STALLED after {streak} failed games; restart for a fresh process", flush=True)
            return STALLED
    return 0


if __name__ == "__main__":
    sys.exit(main())
