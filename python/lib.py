"""Shared definitions for the fouls study. Every function here has a twin in
R/functions.R, pinned to the same fixtures in tests/python and tests/R.

Calls
-----
A call is one row of the shared PlayByPlayV3 layer, in a regular-season game
whose final passes the layer's check (status ok), of one of three kinds:
  foul       actionType "Foul"
  violation  actionType "Violation"
  turnover   actionType "Turnover" with a subType in TURNOVER_CALLS: the rule
             violations the feed records as turnovers (traveling, offensive
             three seconds, shot clock, backcourt, and so on).
Bad passes, lost balls, and balls thrown or knocked out of bounds are not
calls. Offensive-foul turnovers ("Foul", "Offensive Foul Turnover", "Illegal
Screen Turnover", "Illegal Pick", "Double Personal Turnover") repeat a Foul
row, so they are left out to avoid counting one whistle twice (decided
November 10, 2026).

Families
--------
The feed's labels change over time: "Offensive Charge" appears in 2010-11,
"Shooting Block" and "Personal Block" exist only from 2010-11 to 2017-18.
Rankings use families that merge those into Offensive, Shooting, and
Personal (FAMILY_MAP); turnover labels lose their "Turnover" and "Violation"
suffixes. The raw labels are kept beside the family.

Personal fouls
--------------
LeagueGameLog PF counts every foul but the technical class (TECHNICAL):
technicals of every kind, defensive three seconds, bench, and flopping.
Checked November 10, 2026: with that set, play-by-play team-game fouls match
PF exactly in 88.7% (WNBA 1999) to 100% (WNBA 2021) of team-games, and
every league-season's total is within 0.83% of PF (output/validation.csv).

Teams
-----
A call belongs to teamId when it is positive; else to personId when that is
one of the game's two team IDs (NBA 2017-18 and 2018-19 delay-of-game rows,
found November 10, 2026); else to the side the feed's location marks (h or
v, so home_id or away_id): other delay-of-game violations carry no teamId
but a side. Rows with neither (mostly coach and bench
technicals) count in league totals and belong to no team. A team draws a
call when its opponent in the same game is charged with it: the feed does
not name the player who drew a foul.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import polars as pl
from scipy.stats import chi2

ROOT = Path(__file__).resolve().parents[1]
FAMILY = ROOT.parent
sys.path.insert(0, str(FAMILY / "basketball-analysis-tools"))
import pbp_history  # noqa: E402

YEARS = {"nba": range(1996, 2026), "wnba": range(1997, 2027)}
# Seasons the pbpstats possession archive covers (pbp_history.YEARS).
POSS_YEARS = {"nba": range(2000, 2025), "wnba": range(2009, 2026)}
POSS_COLS = ["GAMEID", "PERIOD", "STARTTIME", "ENDTIME", "OPPONENT"]
Z = 1.959963984540054

TECHNICAL = [
    "Technical", "Double Technical", "Delay Technical", "Hanging Technical",
    "Taunting Technical", "Non-Unsportsmanlike Technical", "Excess Timeout Technical",
    "Too Many Players Technical", "Defense 3 Second", "Bench", "Indirect Technical",
    "Flopping",
]

# Turnover subtype -> family. The feed spells "10 Second Violaton".
TURNOVER_CALLS = {
    "Traveling": "Traveling",
    "3 Second Violation": "Offensive 3 seconds",
    "Shot Clock Turnover": "Shot clock",
    "Backcourt Turnover": "Backcourt",
    "Offensive Goaltending": "Offensive goaltending",
    "Discontinue Dribble": "Discontinued dribble",
    "Double Dribble": "Double dribble",
    "Palming Turnover": "Palming",
    "5 Second Violation": "5 seconds",
    "5 Second Inbound Turnover": "5 seconds",
    "8 Second Violation": "8 seconds",
    "10 Second Violaton": "10 seconds",
    "Step Out of Bounds Turnover": "Stepped out of bounds",
    "Player Out of Bounds Violation Turnover": "Stepped out of bounds",
    "Inbound Turnover": "Inbound",
    "Lane Violation": "Lane (turnover)",
    "Kicked Ball Violation": "Kicked ball (turnover)",
    "Jump Ball Violation": "Jump ball (turnover)",
    "Illegal Assist Turnover": "Illegal assist",
    "Basket from Below Turnover": "Basket from below",
    "Punched Ball Turnover": "Punched ball",
    "Swinging Elbows Turnover": "Swinging elbows",
    "Isolation Violation": "Isolation",
    "Opposite Basket Turnover": "Opposite basket",
    "Too Many Players Turnover": "Too many players",
    "Excess Timeout Turnover": "Excess timeout",
}
# Foul and Violation subtypes that change name; all others keep their label.
FAMILY_MAP = {
    ("Foul", "Offensive Charge"): "Offensive",
    ("Foul", "Shooting Block"): "Shooting",
    ("Foul", "Personal Block"): "Personal",
    ("Violation", "Kicked Ball"): "Kicked ball",
    ("Violation", "Lane"): "Lane",
    ("Violation", "Double Lane"): "Double lane",
    ("Violation", "Jump Ball"): "Jump ball",
    ("Violation", "Delay Of Game"): "Delay of game",
    ("Violation", "Defensive Goaltending"): "Defensive goaltending",
}
CANDIDATE_COLS = ["gameId", "actionNumber", "teamId", "personId", "location", "actionType", "subType",
                  "description", "home_id", "away_id"]

# Referees (part 3). The calling official is the last parenthesized "X.Name"
# at the end of an NBA description, from 2015-16 on.
REF_YEARS = range(2015, 2026)
OFFICIAL_RX = r"\(([A-Z][A-Za-z]*\.\s?[A-Za-z][A-Za-z'\- ]*?)\)\s*$"
# Spelling variants of one official (2015-16 and 2016-17 rows drop the space).
OFFICIAL_ALIASES = {"J.VanDuyne": "J.Van Duyne"}
# Names that stand for more than one official: two games on one date in
# different cities on 205 dates, 2015-16 to 2025-26 (checked November 10,
# 2026). "J.Goble" is John Goble and Jacyn Goble. In each of its games the
# NBA's officials list (python/08_harvest_officials.py, data/officials/)
# says which of the two worked it (split_official); a game where the list
# names both or neither keeps the bare name, whose calls count toward crew
# totals and get no referee row.
AMBIGUOUS = ["J.Goble"]
OFFICIALS_DIR = ROOT / "data" / "officials"
# Foul families that name an official in 99% or more of rows, 2015-16 to
# 2025-26 pooled. Double Technical (97.8%), Delay / Excess Timeout / Too Many
# Players Technical, Bench (0%), and every violation are out.
REF_FAMILIES = [
    "Shooting", "Personal", "Offensive", "Loose Ball", "Personal Take", "Technical",
    "Defense 3 Second", "Flagrant Type 1", "Away From Play", "Transition Take", "Clear Path",
    "Double Personal", "Inbound", "Flagrant Type 2", "Flopping", "Hanging Technical",
    "Non-Unsportsmanlike Technical", "Taunting Technical", "Punching",
]
CONDUCT_TECHNICAL = ["Technical", "Hanging Technical", "Taunting Technical",
                     "Non-Unsportsmanlike Technical", "Flopping"]
# Rate measures: name -> families counted (None = every REF_FAMILIES foul).
REF_MEASURES = {
    "total": None, "Shooting": ["Shooting"], "Personal": ["Personal"],
    "Offensive": ["Offensive"], "Loose Ball": ["Loose Ball"],
    "Personal Take": ["Personal Take"], "Defense 3 Second": ["Defense 3 Second"],
    "technical": CONDUCT_TECHNICAL,
}


def official(desc: pl.Expr) -> pl.Expr:
    """The calling official named at the end of a description, aliases
    resolved; null when the description names none."""
    return desc.str.extract(OFFICIAL_RX, 1).replace(OFFICIAL_ALIASES)


def split_official(abbrev: str, names: list[str]) -> str | None:
    """The one official in a game's full-name list that an abbreviated name
    ("J.Goble") stands for, as "J.Goble (John)": same surname, same first
    initial. None when no name or more than one name matches."""
    initial, surname = abbrev.split(".", 1)
    hits = [n for n in names if n.split()[-1] == surname and n.startswith(initial)]
    return f"{abbrev} ({hits[0].split()[0]})" if len(hits) == 1 else None


def read_splits(game_ids: list[str]) -> pl.DataFrame:
    """gameId, split (split_official of the first AMBIGUOUS name, null when
    unresolved), and names (the NBA list, "; "-joined) for each game, read
    from OFFICIALS_DIR. A game with no file is an error."""
    rows = []
    for g in sorted(game_ids):
        f = OFFICIALS_DIR / f"{g}.json"
        if not f.exists():
            raise FileNotFoundError(f"{f} missing: run python/08_harvest_officials.py")
        names = [o["name"] for o in json.loads(f.read_text())]
        rows.append({"gameId": g, "split": split_official(AMBIGUOUS[0], names), "names": "; ".join(names)})
    return pl.DataFrame(rows, schema={"gameId": pl.Utf8, "split": pl.Utf8, "names": pl.Utf8})


def eb_shrink(est: list[float], var: list[float], center: float) -> dict:
    """Normal-normal empirical Bayes. est: raw estimates; var: their sampling
    variances; center: the value they shrink toward. tau2 (between-unit
    variance) by the DerSimonian-Laird moment estimator with the center
    fixed, floored at 0: with w = 1 / var and Q = sum w (est - center)^2,
    E[Q] = n + tau2 sum w, so tau2 = (Q - n) / sum w. Weighting by 1 / var
    keeps officials with few games from driving tau2. Returns tau2 and, per
    unit, shrunk = center + B (est - center) and its 95% interval from the
    posterior sd sqrt(B var), with B = tau2 / (tau2 + var)."""
    n = len(est)
    w = [1.0 / v for v in var]
    q = sum(wi * (e - center) ** 2 for wi, e in zip(w, est))
    tau2 = max(0.0, (q - n) / sum(w))
    shrunk, lo, hi = [], [], []
    for e, v in zip(est, var):
        b = tau2 / (tau2 + v) if (tau2 + v) > 0 else 0.0
        s = center + b * (e - center)
        sd = math.sqrt(b * v)
        shrunk.append(s)
        lo.append(s - Z * sd)
        hi.append(s + Z * sd)
    return {"tau2": tau2, "shrunk": shrunk, "lo": lo, "hi": hi}


def to_crewmates(share_ratio: float) -> float:
    """An official's calls over a one-third share of the crew's calls (s =
    O / (C / 3), the crew total C including the official) -> the official's
    calls over the mean of the two crewmates' calls, (C - O) / 2. With
    O = s C / 3 this is 2 s / (3 - s). Monotone, and 1 maps to 1, so a
    shrunk value or an interval endpoint maps the same way (decided November
    28, 2026, review finding FS-1)."""
    return 2.0 * share_ratio / (3.0 - share_ratio)


# The derivative of to_crewmates at 1: a spread (sd) on the one-third share
# scale is SPREAD_SCALE times as wide on the crewmate scale (delta method).
SPREAD_SCALE = 1.5

BOOT_DRAWS = 4000
BOOT_SEED = 20261128


def cluster_boot_cor(x: list[float], y: list[float], cluster: list[str],
                     draws: int = BOOT_DRAWS, seed: int = BOOT_SEED) -> tuple[float, float]:
    """95% percentile interval for the Pearson correlation of paired (x, y)
    rows, resampling clusters (a team or an official, whose consecutive-season
    pairs overlap) with replacement: each draw takes as many clusters as
    there are, keeps every pair of each drawn cluster, and weights it by the
    number of times its cluster was drawn. Draws do not match R's draw for
    draw; R/functions.R cluster_boot_cor is the same procedure."""
    import numpy as np
    x, y = np.asarray(x, float), np.asarray(y, float)
    keys, idx = np.unique(np.asarray(cluster), return_inverse=True)
    k = len(keys)
    rng = np.random.default_rng(seed)
    out = np.empty(draws)
    for d in range(draws):
        w = np.bincount(rng.integers(0, k, k), minlength=k)[idx].astype(float)
        sw = w.sum()
        mx, my = (w * x).sum() / sw, (w * y).sum() / sw
        dx, dy = x - mx, y - my
        out[d] = (w * dx * dy).sum() / math.sqrt((w * dx * dx).sum() * (w * dy * dy).sum())
    lo, hi = np.quantile(out, [0.025, 0.975])
    return float(lo), float(hi)


def classify(ev: pl.DataFrame) -> pl.DataFrame:
    """Candidate rows (any actionType) -> rows with kind (foul, violation,
    turnover, or null when the row is not a call), family, pf (the foul
    counts toward LeagueGameLog PF), team, and opp (null when the row names
    no team and no side)."""
    fam = pl.DataFrame({"actionType": [k[0] for k in FAMILY_MAP],
                        "subType": [k[1] for k in FAMILY_MAP],
                        "mapped": list(FAMILY_MAP.values())})
    tov = pl.DataFrame({"actionType": ["Turnover"] * len(TURNOVER_CALLS),
                        "subType": list(TURNOVER_CALLS), "mapped_t": list(TURNOVER_CALLS.values())})
    d = (ev.join(fam, on=["actionType", "subType"], how="left")
           .join(tov, on=["actionType", "subType"], how="left"))
    at = pl.col("actionType")
    d = d.with_columns(
        kind=pl.when(at == "Foul").then(pl.lit("foul"))
               .when(at == "Violation").then(pl.lit("violation"))
               .when((at == "Turnover") & pl.col("mapped_t").is_not_null()).then(pl.lit("turnover"))
               .otherwise(pl.lit(None, pl.Utf8)),
    )
    d = d.with_columns(
        family=pl.when(pl.col("kind") == "turnover").then(pl.col("mapped_t"))
                 .when(pl.col("kind").is_null()).then(pl.lit(None, pl.Utf8))
                 .when(pl.col("mapped").is_not_null()).then(pl.col("mapped"))
                 .when(pl.col("subType") == "").then(pl.lit("Unlabeled"))
                 .otherwise(pl.col("subType")),
        pf=(at == "Foul") & ~pl.col("subType").is_in(TECHNICAL),
        team=pl.when(pl.col("teamId") > 0).then(pl.col("teamId"))
               .when(pl.col("personId") == pl.col("home_id")).then(pl.col("home_id"))
               .when(pl.col("personId") == pl.col("away_id")).then(pl.col("away_id"))
               .when(pl.col("location") == "h").then(pl.col("home_id"))
               .when(pl.col("location") == "v").then(pl.col("away_id"))
               .otherwise(pl.lit(None, pl.Int64)),
    )
    d = d.with_columns(
        opp=pl.when(pl.col("team") == pl.col("home_id")).then(pl.col("away_id"))
              .when(pl.col("team") == pl.col("away_id")).then(pl.col("home_id"))
              .otherwise(pl.lit(None, pl.Int64)))
    if "description" in d.columns:
        d = d.with_columns(official=official(pl.col("description"))).drop("description")
    return d.drop("mapped", "mapped_t")


def possession_counts(raw: pl.DataFrame, ok: pl.DataFrame) -> pl.DataFrame:
    """Offensive possessions per team-game: OPPONENT is the defense's
    abbreviation, so the offense is the other team. Also returns rows whose
    abbreviation matches neither team (team null)."""
    p = raw.select(gameId=pl.col("GAMEID").str.zfill(10), opp=pl.col("OPPONENT"))
    p = p.join(ok.select("gameId", "home_id", "away_id", "abbr_h", "abbr_a"), on="gameId", how="inner")
    p = p.with_columns(team=pl.when(pl.col("opp") == pl.col("abbr_h")).then(pl.col("away_id"))
                             .when(pl.col("opp") == pl.col("abbr_a")).then(pl.col("home_id")))
    return p.group_by("gameId", "team").agg(poss=pl.len()).sort("gameId", "team", nulls_last=True)


def garwood(k: float, exposure: float) -> tuple[float, float]:
    """Exact (Garwood) 95% interval for a Poisson rate: k events over
    exposure units."""
    if exposure <= 0:
        return math.nan, math.nan
    lo = 0.0 if k == 0 else chi2.ppf(0.025, 2 * k) / 2
    hi = chi2.ppf(0.975, 2 * (k + 1)) / 2
    return lo / exposure, hi / exposure


def net_interval(drawn: float, committed: float, exposure: float) -> tuple[float, float, float]:
    """Drawn minus committed per unit of exposure with a normal 95% interval
    that treats the two counts as independent Poisson counts."""
    if exposure <= 0:
        return math.nan, math.nan, math.nan
    est = (drawn - committed) / exposure
    se = math.sqrt(drawn + committed) / exposure
    return est, est - Z * se, est + Z * se


def per(k: float, n: float, scale: float = 1.0) -> float:
    return scale * k / n if n else math.nan


def frames_match(new: pl.DataFrame, old: pl.DataFrame, tol: float = 1e-9) -> bool:
    """The --check comparison: same columns and rows, text and integers
    exact, floats within tol (polars aggregates in thread order, so a rerun
    can move the last bit of a mean)."""
    if new.columns != old.columns or new.height != old.height:
        return False
    for c in new.columns:
        a, b = new[c], old[c]
        if (a.is_null() != b.is_null()).any():
            return False
        if a.dtype.is_float() or b.dtype.is_float():
            d = (a.cast(pl.Float64) - b.cast(pl.Float64)).abs().max()
            if d is not None and d > tol:
                return False
        elif not (a.cast(pl.Utf8) == b.cast(pl.Utf8)).fill_null(True).all():
            return False
    return True
