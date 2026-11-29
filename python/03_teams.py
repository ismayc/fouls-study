"""Part 2: fouls committed and drawn by team. Definitions in python/lib.py;
reads data/calls/, data/team_games/, and data/raw_possessions/
(python/01_calls.py).

A team draws a call when its opponent is charged with it in the same game.
"Fouls" here are the PF set (every foul but the technical class), so a
team's committed fouls are its play-by-play count of LeagueGameLog PF.

Writes (committed):
  output/team_seasons.csv   one row per team-season: games; committed and
                            drawn fouls, technicals, and violations
                            (violation rows plus turnover rule violations);
                            pf_gamelog (LeagueGameLog PF, for comparison);
                            committed_pg and drawn_pg (per game) with exact
                            95% Poisson intervals; net_pg (drawn minus
                            committed per game) with a normal 95% interval
                            that treats the two counts as independent
                            Poisson counts; committed_z, drawn_z, net_z
                            (within the league-season); poss_games,
                            committed_p100, drawn_p100, net_p100 (per 100
                            possessions over the games the pbpstats archive
                            covers; a team's possessions in a game are the
                            mean of its and its opponent's offensive
                            possessions; blank where the archive has none)
  output/team_families.csv  team-season by class and family: committed,
                            drawn, per game
  output/team_leaders.csv   per league, the 10 highest and lowest team-seasons
                            by net_z and by committed_z
  output/summary.csv        per league: year-to-year correlation of the same
                            team's committed_z, drawn_z, and net_z (is a
                            team's foul profile a lasting trait?), with a
                            95% interval from a team-cluster bootstrap
                            (lib.cluster_boot_cor: a team's consecutive
                            pairs overlap, so pairs are not independent;
                            review finding FS-6, November 28, 2026)
--check recomputes everything and fails on any difference.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

DATA = lib.ROOT / "data"
OUT = lib.ROOT / "output"
NAMES = ["team_seasons", "team_families", "team_leaders", "summary"]
N_LEAD = 10


def team_game_table(league: str, year: int) -> tuple[pl.DataFrame, pl.DataFrame]:
    """(one row per team-game with committed and drawn counts and
    possessions, the season's calls with team and opp)."""
    tg = pl.read_parquet(DATA / "team_games" / f"{league}_{year}.parquet")
    c = pl.read_parquet(DATA / "calls" / f"{league}_{year}.parquet").filter(pl.col("team").is_not_null())
    c = c.with_columns(cat=pl.when(pl.col("pf")).then(pl.lit("fouls"))
                             .when(pl.col("kind") == "foul").then(pl.lit("tech"))
                             .otherwise(pl.lit("viol")))
    by = c.group_by("gameId", "team", "cat").agg(n=pl.len())
    wide = by.pivot(on="cat", index=["gameId", "team"], values="n")
    for k in ["fouls", "tech", "viol"]:
        if k not in wide.columns:
            wide = wide.with_columns(pl.lit(0, pl.UInt32).alias(k))
    wide = wide.select("gameId", "team", "fouls", "tech", "viol")
    t = (tg.join(wide.rename({"fouls": "c_f", "tech": "c_t", "viol": "c_v"}), on=["gameId", "team"], how="left")
           .join(wide.rename({"team": "opp", "fouls": "d_f", "tech": "d_t", "viol": "d_v"}),
                 on=["gameId", "opp"], how="left")
           .with_columns(pl.col("c_f", "c_t", "c_v", "d_f", "d_t", "d_v").fill_null(0).cast(pl.Int64)))
    raw = DATA / "raw_possessions" / f"{league}_{year}.parquet"
    if raw.exists():
        fin = lib.pbp_history.load_finals(league, [year]).filter(pl.col("status") == "ok")
        pc = lib.possession_counts(pl.read_parquet(raw), fin).filter(pl.col("team").is_not_null())
        t = (t.join(pc.rename({"poss": "own"}), on=["gameId", "team"], how="left")
              .join(pc.rename({"team": "opp", "poss": "opp_poss"}), on=["gameId", "opp"], how="left")
              .with_columns(poss=(pl.col("own") + pl.col("opp_poss")) / 2.0)
              .drop("own", "opp_poss"))
    else:
        t = t.with_columns(poss=pl.lit(None, pl.Float64))
    return t, c


def zscore(col: str) -> pl.Expr:
    g = ["league", "year"]
    return ((pl.col(col) - pl.col(col).mean().over(g)) / pl.col(col).std().over(g)).alias(
        col.replace("_pg", "_z"))


def build() -> dict[str, pl.DataFrame]:
    seasons, fams = [], []
    for league, years in lib.YEARS.items():
        for y in years:
            t, c = team_game_table(league, y)
            has = pl.col("poss").is_not_null()
            s = t.group_by("team").agg(
                abbr=pl.col("abbr").mode().sort().first(), games=pl.len(),
                committed=pl.col("c_f").sum(), drawn=pl.col("d_f").sum(),
                tech_committed=pl.col("c_t").sum(), tech_drawn=pl.col("d_t").sum(),
                viol_committed=pl.col("c_v").sum(), viol_drawn=pl.col("d_v").sum(),
                pf_gamelog=pl.col("PF").sum(),
                poss_games=has.sum().cast(pl.Int64),
                poss=pl.col("poss").sum(),
                c_poss=pl.col("c_f").filter(has).sum(), d_poss=pl.col("d_f").filter(has).sum())
            seasons.append(s.with_columns(league=pl.lit(league), year=pl.lit(y, pl.Int64),
                                          season=pl.lit(lib.pbp_history.season_label(league, y))))
            g = t.group_by("team").agg(games=pl.len())
            cls = pl.when(pl.col("kind") == "foul").then(pl.lit("foul")).otherwise(pl.lit("violation"))
            cm = c.group_by("team", cls.alias("class"), "family").agg(committed=pl.len())
            dr = c.group_by(pl.col("opp").alias("team"), cls.alias("class"), "family").agg(drawn=pl.len())
            f = (cm.join(dr, on=["team", "class", "family"], how="full", coalesce=True)
                   .join(g, on="team", how="inner")
                   .join(s.select("team", "abbr"), on="team", how="left")
                   .with_columns(pl.col("committed", "drawn").fill_null(0).cast(pl.Int64)))
            fams.append(f.with_columns(league=pl.lit(league), year=pl.lit(y, pl.Int64)))

    ts = pl.concat(seasons).with_columns(
        committed_pg=pl.col("committed") / pl.col("games"),
        drawn_pg=pl.col("drawn") / pl.col("games"))
    ci_c = [lib.garwood(k, n) for k, n in zip(ts["committed"], ts["games"])]
    ci_d = [lib.garwood(k, n) for k, n in zip(ts["drawn"], ts["games"])]
    net = [lib.net_interval(d, k, n) for d, k, n in zip(ts["drawn"], ts["committed"], ts["games"])]
    ts = ts.with_columns(
        committed_lo=pl.Series([a for a, _ in ci_c]), committed_hi=pl.Series([b for _, b in ci_c]),
        drawn_lo=pl.Series([a for a, _ in ci_d]), drawn_hi=pl.Series([b for _, b in ci_d]),
        net_pg=pl.Series([e for e, _, _ in net]),
        net_lo=pl.Series([lo for _, lo, _ in net]), net_hi=pl.Series([hi for _, _, hi in net]))
    ts = ts.with_columns(zscore("committed_pg"), zscore("drawn_pg"), zscore("net_pg"))
    ok = pl.col("poss_games") > 0
    ts = ts.with_columns(
        committed_p100=pl.when(ok).then(100 * pl.col("c_poss") / pl.col("poss")),
        drawn_p100=pl.when(ok).then(100 * pl.col("d_poss") / pl.col("poss")))
    ts = ts.with_columns(net_p100=pl.col("drawn_p100") - pl.col("committed_p100"))
    ts = ts.select(
        "league", "year", "season", "team", "abbr", "games", "committed", "drawn", "pf_gamelog",
        "tech_committed", "tech_drawn", "viol_committed", "viol_drawn",
        "committed_pg", "committed_lo", "committed_hi", "drawn_pg", "drawn_lo", "drawn_hi",
        "net_pg", "net_lo", "net_hi", "committed_z", "drawn_z", "net_z",
        "poss_games", "committed_p100", "drawn_p100", "net_p100").sort("league", "year", "team")

    tf = pl.concat(fams).with_columns(
        committed_pg=pl.col("committed") / pl.col("games"), drawn_pg=pl.col("drawn") / pl.col("games"))
    tf = tf.select("league", "year", "team", "abbr", "class", "family", "games", "committed", "drawn",
                   "committed_pg", "drawn_pg").sort("league", "year", "team", "class", "family")

    lead = []
    for league in lib.YEARS:
        d = ts.filter(pl.col("league") == league)
        for col in ["net_z", "committed_z"]:
            for side, desc in [("highest", True), ("lowest", False)]:
                top = d.sort([col, "year", "team"], descending=[desc, False, False]).head(N_LEAD)
                lead.append(top.with_columns(ranked_by=pl.lit(f"{col}_{side}"),
                                             rank=pl.int_range(1, pl.len() + 1).cast(pl.Int64))
                               .select("ranked_by", "rank", "league", "season", "abbr", "games",
                                       "committed_pg", "drawn_pg", "net_pg", "net_lo", "net_hi",
                                       "committed_z", "drawn_z", "net_z"))
    leaders = pl.concat(lead)

    rows = []
    nxt = ts.select("league", "team", year=pl.col("year") - 1,
                    c1="committed_z", d1="drawn_z", n1="net_z")
    pairs = ts.join(nxt, on=["league", "team", "year"], how="inner")
    for league in lib.YEARS:
        p = pairs.filter(pl.col("league") == league)
        row = {"league": league, "pairs": p.height}
        for a, b, name in [("committed_z", "c1", "committed"), ("drawn_z", "d1", "drawn"),
                           ("net_z", "n1", "net")]:
            r = float(p.select(pl.corr(a, b)).item())
            row[f"{name}_r"] = r
            row[f"{name}_lo"], row[f"{name}_hi"] = lib.cluster_boot_cor(
                p[a].to_list(), p[b].to_list(), p["team"].cast(pl.Utf8).to_list())
        rows.append(row)
    summary = pl.DataFrame(rows)
    return {"team_seasons": ts, "team_families": tf, "team_leaders": leaders, "summary": summary}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    out = build()
    if args.check:
        bad = [n for n in NAMES if not lib.frames_match(out[n], pl.read_csv(OUT / f"{n}.csv", infer_schema_length=None))]
        for n in bad:
            print(f"FAIL {n}.csv differs from a rebuild")
        print("TEAMS", "FAILED" if bad else f"PASSED: {len(NAMES)} tables reproduce")
        return 1 if bad else 0
    for n in NAMES:
        out[n].write_csv(OUT / f"{n}.csv")
    with pl.Config(tbl_rows=50, tbl_cols=16, tbl_width_chars=220):
        print(out["summary"])
        print(out["team_leaders"].filter(pl.col("ranked_by").str.starts_with("net")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
