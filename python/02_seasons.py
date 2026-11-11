"""Part 1: which fouls and violations are called most, season by season.
Definitions in python/lib.py; reads data/calls/ (python/01_calls.py).

Each call has a class: foul, or violation (Violation rows and the turnover
rule violations together). Families rank within their class.

Writes (committed):
  output/season_families.csv  league-season by class and family: n,
                              per_game (calls per game, both teams) with an
                              exact 95% Poisson interval, share_class (of
                              the class's calls), share_all (of every
                              call), rank (within the class)
  output/season_labels.csv    the same counts by the feed's raw actionType
                              and subType, with the family each maps to
  output/season_top.csv       per league-season: calls per game, the top
                              foul, the top foul other than shooting and
                              personal, and the top violation, each with its
                              count and share of its class
--check recomputes everything and fails on any difference.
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
NAMES = ["season_families", "season_labels", "season_top"]
ROUTINE = ["Shooting", "Personal"]


def load() -> tuple[pl.DataFrame, pl.DataFrame]:
    v = pl.read_csv(OUT / "validation.csv").select("league", "year", "season", "games")
    frames = [pl.read_parquet(CALLS / f"{lg}_{y}.parquet")
                .select("actionType", "subType", "kind", "family")
                .with_columns(league=pl.lit(lg), year=pl.lit(y, pl.Int64))
              for lg, ys in lib.YEARS.items() for y in ys]
    c = pl.concat(frames).with_columns(
        cls=pl.when(pl.col("kind") == "foul").then(pl.lit("foul")).otherwise(pl.lit("violation")))
    return c, v


def build() -> dict[str, pl.DataFrame]:
    c, v = load()
    keys = ["league", "year"]
    fam = (c.group_by(*keys, "cls", "family").agg(n=pl.len())
             .join(v, on=keys, how="left"))
    fam = fam.with_columns(
        per_game=pl.col("n") / pl.col("games"),
        share_class=pl.col("n") / pl.col("n").sum().over(*keys, "cls"),
        share_all=pl.col("n") / pl.col("n").sum().over(keys))
    ci = [lib.garwood(n, g) for n, g in zip(fam["n"], fam["games"])]
    fam = fam.with_columns(lo=pl.Series([a for a, _ in ci]), hi=pl.Series([b for _, b in ci]))
    fam = fam.sort([*keys, "cls", "n", "family"], descending=[False, False, False, True, False])
    fam = fam.with_columns(rank=pl.int_range(1, pl.len() + 1).over(*keys, "cls").cast(pl.Int64))
    fam = fam.select("league", "year", "season", "games", pl.col("cls").alias("class"), "family",
                     "rank", "n", "per_game", "lo", "hi", "share_class", "share_all")

    labels = (c.group_by(*keys, "actionType", "subType", "family").agg(n=pl.len())
                .join(v.select(*keys, "season"), on=keys, how="left")
                .select("league", "year", "season", "actionType", "subType", "family", "n")
                .sort(["league", "year", "actionType", "n", "subType"],
                      descending=[False, False, False, True, False]))

    def top(df: pl.DataFrame, name: str) -> pl.DataFrame:
        t = df.sort([*keys, "n", "family"], descending=[False, False, True, False]) \
              .group_by(keys, maintain_order=True).first()
        return t.select(*keys, pl.col("family").alias(name), pl.col("n").alias(f"{name}_n"),
                        pl.col("share_class").alias(f"{name}_share"))

    fouls = fam.filter(pl.col("class") == "foul")
    viols = fam.filter(pl.col("class") == "violation")
    per = fam.group_by(keys).agg(calls=pl.col("n").sum())
    t = (v.join(per, on=keys, how="left")
          .with_columns(calls_per_game=pl.col("calls") / pl.col("games"))
          .join(top(fouls, "top_foul"), on=keys, how="left")
          .join(top(fouls.filter(~pl.col("family").is_in(ROUTINE)), "top_other_foul"), on=keys, how="left")
          .join(top(viols, "top_violation"), on=keys, how="left")
          .sort(keys))
    return {"season_families": fam, "season_labels": labels, "season_top": t}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    out = build()
    if args.check:
        bad = [n for n in NAMES if not lib.frames_match(out[n], pl.read_csv(OUT / f"{n}.csv", infer_schema_length=None))]
        for n in bad:
            print(f"FAIL {n}.csv differs from a rebuild")
        print("SEASONS", "FAILED" if bad else f"PASSED: {len(NAMES)} tables reproduce")
        return 1 if bad else 0
    for n in NAMES:
        out[n].write_csv(OUT / f"{n}.csv")
    with pl.Config(tbl_rows=70, tbl_cols=14, tbl_width_chars=220, fmt_str_lengths=30):
        print(out["season_top"].drop("year", "games", "calls"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
