"""Calls, team-games, and possessions for every league-season (NBA 1996-97 to
2025-26, WNBA 1997 to 2026), regular season, games with finals status ok.
Definitions in python/lib.py.

Writes (local, gitignored: event-level NBA.com data):
  data/calls/<league>_<year>.parquet          one row per call, classified
  data/team_games/<league>_<year>.parquet     one row per team-game: gameId,
                                              team, opp, abbr, PF (LeagueGameLog)
  data/raw_possessions/<league>_<year>.parquet  pbpstats rows (GAMEID, PERIOD,
                                              STARTTIME, ENDTIME, OPPONENT), duplicates dropped, where the
                                              archive covers the season
Writes (committed): output/validation.csv, one row per league-season:
  games, fouls, violations, turnover_calls, unassigned (calls with no team),
  turnover_rows_excluded (turnover rows that are not calls), pbp_pf (fouls
  in the PF set), gamelog_pf, pf_diff_pct, team_games_exact (share of
  team-games whose PF-set fouls equal PF), poss_games (games with
  possessions), abbr_unmatched (possession rows whose OPPONENT matches
  neither team).
--check rebuilds in memory and fails if any season's play-by-play fouls are
more than 2% from PF, or anything differs from validation.csv.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

DATA = lib.ROOT / "data"
VALID = lib.ROOT / "output" / "validation.csv"
PF_TOL = 2.0


def team_games(league: str, year: int, ok: pl.DataFrame) -> pl.DataFrame:
    gl = pl.read_csv(lib.pbp_history.gamelog_path(league, year), infer_schema_length=0)
    tg = gl.select(gameId=pl.col("GAME_ID").str.zfill(10), team=pl.col("TEAM_ID").cast(pl.Int64),
                   abbr=pl.col("TEAM_ABBREVIATION"), PF=pl.col("PF").cast(pl.Int64))
    tg = tg.join(ok.select("gameId", "home_id", "away_id"), on="gameId", how="inner")
    return (tg.with_columns(opp=pl.when(pl.col("team") == pl.col("home_id")).then(pl.col("away_id"))
                                  .otherwise(pl.col("home_id")))
              .select("gameId", "team", "opp", "abbr", "PF").sort("gameId", "team"))


def season(league: str, year: int, write: bool) -> dict:
    fin = lib.pbp_history.load_finals(league, [year])
    ok = fin.filter(pl.col("status") == "ok")
    ev = (pl.read_parquet(lib.pbp_history.events_path(league, year), columns=lib.CANDIDATE_COLS)
            .filter(pl.col("actionType").is_in(["Foul", "Violation", "Turnover"]))
            .join(ok.select("gameId"), on="gameId", how="semi"))
    d = lib.classify(ev)
    calls = d.filter(pl.col("kind").is_not_null()).sort("gameId", "actionNumber")
    excluded = d.filter(pl.col("kind").is_null()).height
    tg = team_games(league, year, ok)
    pf = (calls.filter(pl.col("pf") & pl.col("team").is_not_null())
               .group_by("gameId", "team").agg(n=pl.len()))
    cmp = tg.join(pf, on=["gameId", "team"], how="left").with_columns(pl.col("n").fill_null(0))
    pbp_pf = int(calls["pf"].sum())
    gl_pf = int(tg["PF"].sum())
    row = {"league": league, "year": year, "season": lib.pbp_history.season_label(league, year),
           "games": ok.height,
           "fouls": int((calls["kind"] == "foul").sum()),
           "violations": int((calls["kind"] == "violation").sum()),
           "turnover_calls": int((calls["kind"] == "turnover").sum()),
           "unassigned": int(calls["team"].is_null().sum()),
           "turnover_rows_excluded": excluded,
           "pbp_pf": pbp_pf, "gamelog_pf": gl_pf,
           "pf_diff_pct": 100.0 * (pbp_pf - gl_pf) / gl_pf,
           "team_games_exact": float((cmp["n"] == cmp["PF"]).mean()),
           "poss_games": 0, "abbr_unmatched": 0}
    raw = None
    if year in lib.POSS_YEARS[league]:
        # The archive repeats possession rows; one row per possession, as in
        # kills-study's archive_possessions.
        raw = lib.pbp_history.read_archive(lib.pbp_history.dataset(league, "pbpstats", year)) \
                 .select(lib.POSS_COLS).unique(maintain_order=True)
        pc = lib.possession_counts(raw, ok)
        row["poss_games"] = pc.filter(pl.col("team").is_not_null())["gameId"].n_unique()
        row["abbr_unmatched"] = int(pc.filter(pl.col("team").is_null())["poss"].sum())
    if write:
        for sub, df in [("calls", calls), ("team_games", tg), ("raw_possessions", raw)]:
            if df is None:
                continue
            (DATA / sub).mkdir(parents=True, exist_ok=True)
            df.write_parquet(DATA / sub / f"{league}_{year}.parquet")
    return row


def build(write: bool) -> pl.DataFrame:
    rows = []
    for league, years in lib.YEARS.items():
        for y in years:
            rows.append(season(league, y, write))
            print(f"{league} {y}: {rows[-1]['pf_diff_pct']:+.3f}% vs PF", file=sys.stderr, flush=True)
    return pl.DataFrame(rows)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    v = build(write=not args.check)
    bad = v.filter(pl.col("pf_diff_pct").abs() > PF_TOL)
    for r in bad.iter_rows(named=True):
        print(f"FAIL {r['league']} {r['season']}: play-by-play fouls {r['pf_diff_pct']:+.2f}% from PF")
    if args.check:
        same = VALID.exists() and lib.frames_match(v, pl.read_csv(VALID))
        if not same:
            print("FAIL validation.csv differs from a rebuild")
        print("CALLS", "FAILED" if (bad.height or not same) else
              f"PASSED: {v.height} league-seasons, worst PF gap {v['pf_diff_pct'].abs().max():.3f}%")
        return 1 if (bad.height or not same) else 0
    VALID.parent.mkdir(exist_ok=True)
    v.write_csv(VALID)
    print(v)
    return 1 if bad.height else 0


if __name__ == "__main__":
    sys.exit(main())
