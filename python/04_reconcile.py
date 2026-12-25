"""Python against R, every committed output, cell by cell.

R/fouls.R classifies every call from the shared prepared events itself and
recomputes every table. Each pair must have the same rows (after sorting on
its key columns) and agree within 1e-9 on every numeric cell and exactly on
every text and integer cell; a missing value must be missing in both (an
empty text cell counts as missing: polars writes a blank subType as "",
readr as an empty field).
Exit status 1 on any difference.

The one exception is the cluster-bootstrap interval endpoints of the
year-to-year correlations (BOOT_COLS): numpy and R draw different random
numbers, so those endpoints agree within BOOT_TOL, not 1e-9 (4,000 draws;
the largest gap seen on November 28, 2026 was 0.0054). The correlations
themselves still agree within 1e-9.
"""
from __future__ import annotations

import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
TOL = 1e-9
BOOT_TOL = 0.01
BOOT_COLS = {
    "summary": [f"{m}_{e}" for m in ("committed", "drawn", "net") for e in ("lo", "hi")],
    "ref_summary": ["persist_lo", "persist_hi"],
}

PAIRS = {
    "validation": ["league", "year"],
    "season_families": ["league", "year", "class", "family"],
    "season_labels": ["league", "year", "actionType", "subType"],
    "season_top": ["league", "year"],
    "team_seasons": ["league", "year", "team"],
    "team_families": ["league", "year", "team", "class", "family"],
    "team_leaders": ["ranked_by", "league", "rank"],
    "summary": ["league"],
    "ref_validation": ["year"],
    "ref_naming": ["family"],
    "ref_seasons": ["year", "official", "measure"],
    "ref_careers": ["official", "measure"],
    "ref_summary": ["grain", "measure"],
    "ref_leaders": ["measure", "side", "rank"],
    "ref_home_tilt": ["rank"],
}
# Named home tilt, written to the gitignored data/ folder (decision 19).
LOCAL = OUT.parent / "data"
LOCAL_PAIRS = {
    "ref_home_tilt_seasons_named": ["year", "official"],
    "ref_home_tilt_careers_named": ["official"],
}


def blank_to_null(df: pl.DataFrame) -> pl.DataFrame:
    return df.with_columns([pl.when(pl.col(c) == "").then(None).otherwise(pl.col(c)).alias(c)
                            for c, t in zip(df.columns, df.dtypes) if t == pl.Utf8])


def compare(name: str, keys: list[str], d: Path = OUT) -> list[str]:
    py = pl.read_csv(d / f"{name}.csv", infer_schema_length=None)
    r = pl.read_csv(d / f"{name}_r.csv", infer_schema_length=None, null_values=["NA"])
    py, r = blank_to_null(py), blank_to_null(r)
    if py.columns != r.columns:
        return [f"{name}: columns differ: {py.columns} vs {r.columns}"]
    if py.height != r.height:
        return [f"{name}: {py.height} rows vs {r.height}"]
    py = py.sort(keys, nulls_last=True)
    r = r.sort(keys, nulls_last=True)
    fails = []
    for c in py.columns:
        a, b = py[c], r[c]
        if (a.is_null() != b.is_null()).any():
            fails.append(f"{name}.{c}: missing in one language only")
            continue
        if a.dtype.is_float() or b.dtype.is_float():
            d = (a.cast(pl.Float64) - b.cast(pl.Float64)).abs().max()
            tol = BOOT_TOL if c in BOOT_COLS.get(name, []) else TOL
            if d is not None and d > tol:
                fails.append(f"{name}.{c}: max difference {d:.3g}")
        elif not (a.cast(pl.Utf8) == b.cast(pl.Utf8)).fill_null(True).all():
            fails.append(f"{name}.{c}: values differ")
    return fails


def main() -> int:
    fails = []
    cells = 0
    tables = [(n, k, OUT) for n, k in PAIRS.items()] + [(n, k, LOCAL) for n, k in LOCAL_PAIRS.items()]
    for name, keys, d in tables:
        fails += compare(name, keys, d)
        df = pl.read_csv(d / f"{name}.csv")
        cells += df.height * df.width
    for f in fails:
        print("FAIL", f)
    print("RECONCILE", "FAILED" if fails else
          f"PASSED: {len(PAIRS)} published and {len(LOCAL_PAIRS)} local tables, {cells:,} cells "
          f"(within {TOL:g}; {sum(map(len, BOOT_COLS.values()))} bootstrap endpoint columns "
          f"within {BOOT_TOL:g})")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
