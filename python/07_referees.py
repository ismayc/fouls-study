"""Part 3: calls by referee, NBA 2015-16 to 2025-26, each official compared
with the crewmates who worked the same games. Definitions in python/lib.py;
reads data/calls/ (python/01_calls.py).

Calls in scope are fouls in lib.REF_FAMILIES (families that name an official
in 99% or more of rows). A game's crew is the set of officials its in-scope
fouls name; only games with exactly three (crew games) are used. Unnamed
in-scope fouls in crew games are counted and left out of every comparison.

Rate measures (lib.REF_MEASURES): in crew game g, with C the crew's calls of
the measure, each official's expected count is C / 3. Over a unit (an
official's season or career), O is the official's calls and E the sum of
C / 3. The model works on the one-third share s = O / E: sampling variance
phi (2/3) / E, where phi is the Pearson dispersion of per-game counts around
C / 3 (each term has expectation 1 under equal shares), shrunk by
lib.eb_shrink toward 1. Because C includes the official's own calls, s is
not the ratio to the crewmates: the published raw, shrunk, lo, and hi are
mapped by lib.to_crewmates to the official's calls over the mean of the two
crewmates' calls, crewmates = (3 E - O) / 2, so raw = O / crewmates exactly
(null when crewmates = 0) (review finding FS-1, November 28, 2026). tau2
stays on the share scale; spread_sd is the published sd, lib.SPREAD_SCALE
sqrt(tau2) for rates (delta method at 1), sqrt(tau2) for home tilt.
excluding_raw counts unshrunk 95% intervals, raw +- Z sqrt(var), that
exclude the center; for home tilt only whether each excludes zero is
published (excludes_raw). Home tilt: in each crew game, h
is the home team's share of the two crewmates' fouls; expected home fouls
are N h for an official with N fouls in the game; raw = 100 (observed -
expected) / N in percentage points, variance phi_h 100^2 sum N h (1 - h) /
N^2. Every measure is shrunk by lib.eb_shrink toward 1 (rates) or 0 (tilt),
per measure and grain. An AMBIGUOUS name ("J.Goble") is split game by game
by the NBA's officials list (lib.read_splits, from
python/08_harvest_officials.py); where the list does not resolve it, its
calls count toward crew totals and crewmates' home shares, and get no row.

Writes (committed):
  output/ref_validation.csv  per season: games, crew_games, dropped_games,
                             scope_fouls, unnamed (in crew games),
                             ambiguous_calls, officials, max_calls (most calls
                             by one unambiguous official), clash_names
                             (unambiguous names with two games on one date),
                             split_games and unsplit_games (games of an
                             AMBIGUOUS name that its game's NBA officials
                             list does and does not resolve), crew_mismatch
                             (of those games, how many name an official in
                             the descriptions whose surname is not in the
                             NBA list)
  output/ref_naming.csv      per family in REF_FAMILIES: rows and the share
                             that name an official, all seasons pooled
  output/ref_seasons.csv     official-season by measure: games, observed,
                             expected (one-third share), crewmates (mean of
                             the two crewmates' calls), share (O / E, the
                             model scale; null for home tilt), raw, shrunk,
                             lo, hi, raw_lo, raw_hi (home tilt only)
  output/ref_careers.csv     the same, 2015-16 to 2025-26 pooled
  output/ref_summary.csv     per grain and measure: units, phi, tau2,
                             spread_sd, excluding (shrunk intervals that
                             exclude the center), excluding_raw (unshrunk
                             intervals that do); for seasons, the
                             year-to-year correlation of unshrunk values,
                             the share for rates (officials with 20 or more
                             games in both seasons) with a 95% official-cluster bootstrap
                             interval (lib.cluster_boot_cor; review finding
                             FS-6)
  output/ref_leaders.csv     per rate measure, the 10 highest and lowest
                             career shrunk values among officials with 100
                             or more crew games, with mate_pg (the
                             crewmates' mean calls per game) and extra_pg,
                             extra_lo, extra_hi ((shrunk, lo, hi) - 1 times
                             mate_pg: the official's calls per game beyond
                             the crewmates' mean; review finding FS-4)
  output/ref_home_tilt.csv   career home tilt of every official with 100 or
                             more crew games, without names or game counts:
                             rank (by shrunk value), shrunk, excludes and
                             excludes_raw (1 when the shrunk or the
                             unshrunk interval excludes zero). No raw value
                             or interval endpoints: interval width and the
                             shrinkage weight (shrunk / raw) track each
                             official's call volume, which ref_careers
                             publishes by name, so either one paired the
                             rows with names (decision 19 amendment,
                             November 29, 2026)
ref_seasons and ref_careers carry the rate measures only. Named home tilt
(seasons and careers) is written to data/ref_home_tilt_seasons_named.csv and
data/ref_home_tilt_careers_named.csv, which stay local (decision 19).
--check recomputes everything, fails on any difference, and fails if a
REF_FAMILIES family names an official in under 99% of rows, an unambiguous
name has a same-date clash, a split game's description crew is not in the
NBA list, or an official-season reaches 2,000 calls.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

CALLS = lib.ROOT / "data" / "calls"
OUT = lib.ROOT / "output"
NAMES = ["ref_validation", "ref_naming", "ref_seasons", "ref_careers", "ref_summary", "ref_leaders",
         "ref_home_tilt"]
# Home tilt is published without names (decision 19 in docs/design.md); the
# named values stay local.
PRIVATE = lib.ROOT / "data"
CAREER = "2015-16 to 2025-26"
MIN_PAIR_GAMES = 20
MIN_LEADER_GAMES = 100
N_LEAD = 10


def load(year: int) -> tuple[pl.DataFrame, pl.DataFrame]:
    """(in-scope fouls of the season, its ok games with dates)."""
    c = pl.read_parquet(CALLS / f"nba_{year}.parquet").filter(
        (pl.col("kind") == "foul") & pl.col("family").is_in(lib.REF_FAMILIES))
    fin = lib.pbp_history.load_finals("nba", [year]).filter(pl.col("status") == "ok")
    return c.with_columns(year=pl.lit(year, pl.Int64)), fin.select("gameId", "game_date")


def crew_rows(c: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    """(named in-scope fouls in crew games with home flag, crew games)."""
    named = c.filter(pl.col("official").is_not_null())
    crew = named.group_by("gameId").agg(k=pl.col("official").n_unique()).filter(pl.col("k") == 3)
    rows = named.join(crew.select("gameId"), on="gameId", how="semi").with_columns(
        home=(pl.col("team") == pl.col("home_id")).cast(pl.Int64))
    return rows, crew


def game_counts(rows: pl.DataFrame) -> pl.DataFrame:
    """One row per official-game: calls per measure, and home calls."""
    aggs = [pl.len().alias("m_total")]
    for m, fams in lib.REF_MEASURES.items():
        if fams is not None:
            aggs.append(pl.col("family").is_in(fams).sum().cast(pl.Int64).alias(f"m_{m}"))
    # Home tilt counts only fouls charged to a team (coach and bench
    # technicals name an official but no team).
    aggs.append(pl.col("team").is_not_null().sum().cast(pl.Int64).alias("team_n"))
    aggs.append(pl.col("home").fill_null(0).sum().cast(pl.Int64).alias("home_n"))
    g = rows.group_by("year", "gameId", "official").agg(aggs)
    return g.with_columns(pl.col("m_total").cast(pl.Int64))


def rate_terms(g: pl.DataFrame) -> pl.DataFrame:
    """Per official-game and measure: obs, exp (C / 3), and the Pearson term
    (obs - C/3)^2 / (C 2/9), null when C = 0."""
    out = []
    for m in lib.REF_MEASURES:
        col = f"m_{m}"
        t = g.select("year", "gameId", "official", obs=pl.col(col)).with_columns(
            C=pl.col("obs").sum().over("gameId"))
        t = t.with_columns(exp=pl.col("C") / 3.0, measure=pl.lit(m))
        t = t.with_columns(pear=pl.when(pl.col("C") > 0)
                           .then((pl.col("obs") - pl.col("exp")) ** 2 / (pl.col("C") * 2.0 / 9.0)))
        out.append(t)
    return pl.concat(out)


def home_terms(g: pl.DataFrame) -> pl.DataFrame:
    """Per official-game: N (fouls charged to a team), home calls, h
    (crewmates' home share), and the Pearson term. Games whose crewmates
    charged no team fouls are left out."""
    t = g.select("year", "gameId", "official", N="team_n", H="home_n").with_columns(
        N_crew=pl.col("N").sum().over("gameId") - pl.col("N"),
        H_crew=pl.col("H").sum().over("gameId") - pl.col("H"))
    t = t.filter(pl.col("N_crew") > 0).with_columns(h=pl.col("H_crew") / pl.col("N_crew"))
    t = t.with_columns(exp=pl.col("N") * pl.col("h"), V=pl.col("N") * pl.col("h") * (1 - pl.col("h")))
    t = t.with_columns(pear=pl.when(pl.col("V") > 0).then((pl.col("H") - pl.col("exp")) ** 2 / pl.col("V")))
    return t.with_columns(measure=pl.lit("home_tilt"))


def summarize(rt: pl.DataFrame, ht: pl.DataFrame, keys: list[str]) -> tuple[pl.DataFrame, list[dict]]:
    """Units (keys + official) for every measure, shrunk; and summary rows."""
    rows, summ = [], []
    grain = "season" if "year" in keys else "career"
    for m in [*lib.REF_MEASURES, "home_tilt"]:
        if m == "home_tilt":
            t = ht
            phi = float(t["pear"].drop_nulls().mean())
            u = t.group_by(*keys, "official").agg(
                games=pl.col("gameId").n_unique(), observed=pl.col("H").sum().cast(pl.Float64),
                expected=pl.col("exp").sum(), N=pl.col("N").sum(), V=pl.col("V").sum())
            u = u.filter(~pl.col("official").is_in(lib.AMBIGUOUS) & (pl.col("N") > 0))
            u = u.with_columns(raw=100 * (pl.col("observed") - pl.col("expected")) / pl.col("N"),
                               var=phi * 100 ** 2 * pl.col("V") / pl.col("N") ** 2)
            center = 0.0
        else:
            t = rt.filter(pl.col("measure") == m)
            phi = float(t["pear"].drop_nulls().mean())
            u = t.group_by(*keys, "official").agg(
                games=pl.col("gameId").n_unique(), observed=pl.col("obs").sum().cast(pl.Float64),
                expected=pl.col("exp").sum())
            u = u.filter(~pl.col("official").is_in(lib.AMBIGUOUS) & (pl.col("expected") > 0))
            u = u.with_columns(raw=pl.col("observed") / pl.col("expected"),
                               var=phi * (2.0 / 3.0) / pl.col("expected"))
            center = 1.0
        u = u.sort(*keys, "official")
        eb = lib.eb_shrink(u["raw"].to_list(), u["var"].to_list(), center)
        u = u.with_columns(shrunk=pl.Series(eb["shrunk"]), lo=pl.Series(eb["lo"]),
                           hi=pl.Series(eb["hi"]), measure=pl.lit(m), share=pl.col("raw"),
                           raw_lo=pl.col("raw") - lib.Z * pl.col("var").sqrt(),
                           raw_hi=pl.col("raw") + lib.Z * pl.col("var").sqrt())
        excl = int(((u["lo"] > center) | (u["hi"] < center)).sum())
        excl_raw = int(((u["raw_lo"] > center) | (u["raw_hi"] < center)).sum())
        if m == "home_tilt":
            u = u.with_columns(crewmates=pl.lit(None, pl.Float64), share=pl.lit(None, pl.Float64))
            spread = eb["tau2"] ** 0.5
        else:
            # Publish against the two crewmates' mean (FS-1). The map is
            # monotone below a share of 3, so the counts above hold on
            # either scale. raw is undefined (null) when the crewmates made
            # none of the unit's calls; unshrunk intervals are given for
            # home tilt only (a normal interval on the share can pass 3).
            u = u.with_columns(
                *[lib.to_crewmates(pl.col(c)).alias(c) for c in ["shrunk", "lo", "hi"]],
                raw=pl.when(pl.col("observed") < 3.0 * pl.col("expected"))
                      .then(lib.to_crewmates(pl.col("raw"))),
                raw_lo=pl.lit(None, pl.Float64), raw_hi=pl.lit(None, pl.Float64),
                crewmates=(3.0 * pl.col("expected") - pl.col("observed")) / 2.0)
            spread = lib.SPREAD_SCALE * eb["tau2"] ** 0.5
        summ.append({"grain": grain, "measure": m, "units": u.height, "phi": phi,
                     "tau2": eb["tau2"], "spread_sd": spread, "excluding": excl,
                     "excluding_raw": excl_raw})
        rows.append(u.select(*keys, "official", "measure", pl.col("games").cast(pl.Int64),
                             "observed", "expected", "crewmates", "share", "raw", "shrunk", "lo",
                             "hi", "raw_lo", "raw_hi"))
    return pl.concat(rows), summ


def split(c: pl.DataFrame, splits: pl.DataFrame) -> pl.DataFrame:
    """Replace each AMBIGUOUS name by its game's split, where there is one."""
    c = c.join(splits.select("gameId", "split"), on="gameId", how="left")
    return c.with_columns(official=pl.when(pl.col("official").is_in(lib.AMBIGUOUS) & pl.col("split").is_not_null())
                          .then(pl.col("split")).otherwise(pl.col("official"))).drop("split")


def crew_mismatch(c: pl.DataFrame, splits: pl.DataFrame) -> list[str]:
    """Games in splits where an official named in the descriptions has no
    surname match in the NBA's list (a check on the descriptions' crews)."""
    named = (c.filter(pl.col("official").is_not_null()).join(splits, on="gameId", how="semi")
              .group_by("gameId").agg(pl.col("official").unique()))
    names = dict(zip(splits["gameId"], splits["names"]))
    bad = []
    for g, offs in named.iter_rows():
        full = names[g].split("; ")
        if not all(any(n.endswith(" " + o.split(".", 1)[1]) for n in full) for o in offs):
            bad.append(g)
    return sorted(bad)


def build() -> dict[str, pl.DataFrame]:
    seasons = [load(y) for y in lib.REF_YEARS]
    # Split each ambiguous name by the NBA's officials list of its game.
    amb = pl.concat([c.filter(pl.col("official").is_in(lib.AMBIGUOUS)).select("gameId") for c, _ in seasons])
    splits = lib.read_splits(amb["gameId"].unique().to_list())
    mismatch = crew_mismatch(pl.concat([c for c, _ in seasons]), splits)
    seasons = [(split(c, splits), fin) for c, fin in seasons]
    allc = pl.concat([c for c, _ in seasons])
    dates = pl.concat([f for _, f in seasons])

    naming = (allc.group_by("family").agg(rows=pl.len(), named=pl.col("official").is_not_null().mean())
                  .sort("family"))

    val, rts, hts = [], [], []
    for (c, fin), y in zip(seasons, lib.REF_YEARS):
        rows, crew = crew_rows(c)
        g = game_counts(rows)
        rts.append(rate_terms(g))
        hts.append(home_terms(g))
        in_crew = c.join(crew.select("gameId"), on="gameId", how="semi")
        per = rows.group_by("official").agg(n=pl.len(), games=pl.col("gameId").n_unique())
        clean = per.filter(~pl.col("official").is_in(lib.AMBIGUOUS))
        od = (c.filter(pl.col("official").is_not_null() & ~pl.col("official").is_in(lib.AMBIGUOUS))
               .select("official", "gameId").unique().join(fin, on="gameId")
               .group_by("official", "game_date").len().filter(pl.col("len") > 1))
        sg = splits.join(c.select("gameId").unique(), on="gameId", how="semi")
        val.append({"year": y, "season": lib.pbp_history.season_label("nba", y),
                    "games": fin.height, "crew_games": crew.height,
                    "dropped_games": c["gameId"].n_unique() - crew.height,
                    "scope_fouls": c.height,
                    "unnamed": int(in_crew["official"].is_null().sum()),
                    "ambiguous_calls": int(rows["official"].is_in(lib.AMBIGUOUS).sum()),
                    "officials": clean.height, "max_calls": int(clean["n"].max()),
                    "clash_names": od["official"].n_unique(),
                    "split_games": int(sg["split"].is_not_null().sum()),
                    "unsplit_games": int(sg["split"].is_null().sum()),
                    "crew_mismatch": int(sg["gameId"].is_in(mismatch).sum())})
    rt, ht = pl.concat(rts), pl.concat(hts)

    s_units, s_summ = summarize(rt, ht, ["year"])
    c_units, c_summ = summarize(rt, ht, [])
    s_units = s_units.with_columns(
        season=pl.col("year").map_elements(lambda y: lib.pbp_history.season_label("nba", y),
                                           return_dtype=pl.Utf8))
    s_units = s_units.select("year", "season", *[c for c in s_units.columns if c not in ("year", "season")])
    c_units = c_units.with_columns(season=pl.lit(CAREER)).select(
        "season", *[c for c in c_units.columns if c != "season"])

    # Persistence: the same official's unshrunk value in consecutive seasons,
    # on the one-third share for rates (finite even when a season's
    # crewmates made none of a rare call) and on the tilt itself for home
    # tilt. Intervals resample officials (lib.cluster_boot_cor).
    a = (s_units.filter(pl.col("games") >= MIN_PAIR_GAMES)
                .with_columns(v=pl.coalesce("share", "raw")))
    b = a.select("official", "measure", year=pl.col("year") - 1, v1="v")
    pairs = a.join(b, on=["official", "measure", "year"], how="inner")
    for row in s_summ:
        p = pairs.filter(pl.col("measure") == row["measure"])
        r = float(p.select(pl.corr("v", "v1")).item())
        lo, hi = lib.cluster_boot_cor(p["v"].to_list(), p["v1"].to_list(), p["official"].to_list())
        row.update(pairs=p.height, persist_r=r, persist_lo=lo, persist_hi=hi)
    for row in c_summ:
        row.update(pairs=None, persist_r=None, persist_lo=None, persist_hi=None)
    summary = pl.DataFrame(s_summ + c_summ, schema_overrides={
        "pairs": pl.Int64, "persist_r": pl.Float64, "persist_lo": pl.Float64, "persist_hi": pl.Float64})

    lead = []
    big = c_units.filter(pl.col("games") >= MIN_LEADER_GAMES)
    for m in lib.REF_MEASURES:
        d = big.filter(pl.col("measure") == m)
        for side, desc in [("highest", True), ("lowest", False)]:
            top = d.sort(["shrunk", "official"], descending=[desc, False]).head(N_LEAD)
            mate = pl.col("crewmates") / pl.col("games")
            lead.append(top.with_columns(side=pl.lit(side),
                                         rank=pl.int_range(1, pl.len() + 1).cast(pl.Int64),
                                         mate_pg=mate, extra_pg=(pl.col("shrunk") - 1) * mate,
                                         extra_lo=(pl.col("lo") - 1) * mate,
                                         extra_hi=(pl.col("hi") - 1) * mate)
                           .select("measure", "side", "rank", "official", "games", "observed",
                                   "expected", "crewmates", "raw", "shrunk", "lo", "hi",
                                   "mate_pg", "extra_pg", "extra_lo", "extra_hi"))
    tilt = pl.col("measure") == "home_tilt"
    anon = (big.filter(tilt).sort("shrunk", "official")
               .with_columns(rank=pl.int_range(1, pl.len() + 1).cast(pl.Int64))
               .with_columns(excludes=((pl.col("lo") > 0) | (pl.col("hi") < 0)).cast(pl.Int64),
                             excludes_raw=((pl.col("raw_lo") > 0) | (pl.col("raw_hi") < 0)).cast(pl.Int64))
               .select("rank", "shrunk", "excludes", "excludes_raw"))
    return {"ref_validation": pl.DataFrame(val), "ref_naming": naming,
            "ref_seasons": s_units.filter(~tilt).sort("year", "official", "measure"),
            "ref_careers": c_units.filter(~tilt).sort("official", "measure"),
            "ref_summary": summary, "ref_leaders": pl.concat(lead), "ref_home_tilt": anon,
            "private_tilt_seasons": s_units.filter(tilt).sort("year", "official"),
            "private_tilt_careers": c_units.filter(tilt).sort("official")}


def gates(out: dict[str, pl.DataFrame]) -> list[str]:
    fails = []
    for r in out["ref_naming"].iter_rows(named=True):
        if r["named"] < 0.99:
            fails.append(f"{r['family']} names an official in {100 * r['named']:.1f}% of rows")
    v = out["ref_validation"]
    for r in v.filter(pl.col("clash_names") > 0).iter_rows(named=True):
        fails.append(f"{r['season']}: {r['clash_names']} unambiguous names with two games on one date")
    for r in v.filter(pl.col("crew_mismatch") > 0).iter_rows(named=True):
        fails.append(f"{r['season']}: {r['crew_mismatch']} split games whose crew is not in the NBA list")
    for r in v.filter(pl.col("max_calls") >= 2000).iter_rows(named=True):
        fails.append(f"{r['season']}: an official with {r['max_calls']} calls")
    return fails


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    out = build()
    fails = gates(out)
    if args.check:
        fails += [f"{n}.csv differs from a rebuild" for n in NAMES
                  if not lib.frames_match(out[n], pl.read_csv(OUT / f"{n}.csv", infer_schema_length=None))]
        for f in fails:
            print("FAIL", f)
        print("REFEREES", "FAILED" if fails else f"PASSED: {len(NAMES)} tables reproduce, gates hold")
        return 1 if fails else 0
    for n in NAMES:
        out[n].write_csv(OUT / f"{n}.csv")
    for n in ("private_tilt_seasons", "private_tilt_careers"):
        out[n].write_csv(PRIVATE / f"ref_home_{n.removeprefix('private_')}_named.csv")
    for f in fails:
        print("FAIL", f)
    with pl.Config(tbl_rows=40, tbl_cols=14, tbl_width_chars=200):
        print(out["ref_validation"])
        print(out["ref_summary"])
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
