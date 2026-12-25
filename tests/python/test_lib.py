"""python/lib.py against hand-built fixtures. tests/R/test_functions.R
asserts the same results for R/functions.R."""
from __future__ import annotations

import importlib.util
import math
import sys
from pathlib import Path

import polars as pl
import pytest

REPO = Path(__file__).resolve().parents[2]
H, A = 1610612738, 1610612752


@pytest.fixture(scope="module")
def lib():
    spec = importlib.util.spec_from_file_location("fouls_lib", REPO / "python" / "lib.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["fouls_lib"] = mod
    spec.loader.exec_module(mod)
    return mod


def fixture() -> pl.DataFrame:
    rows = [
        # actionType, subType, teamId, personId, location
        ("Foul", "Shooting", H, 1, "h"),
        ("Foul", "Offensive Charge", A, 2, "v"),
        ("Foul", "Shooting Block", A, 3, "v"),
        ("Foul", "Technical", 0, 0, ""),           # coach technical: no team
        ("Foul", "Defense 3 Second", H, 4, "h"),   # technical class
        ("Foul", "Flopping", A, 5, "v"),           # technical class
        ("Foul", "", A, 6, "v"),                   # blank subtype
        ("Violation", "Delay Of Game", 0, 0, "v"),  # side only
        ("Violation", "Delay Of Game", 0, H, ""),   # team ID in personId
        ("Violation", "Kicked Ball", H, 7, "h"),
        ("Turnover", "Traveling", A, 8, "v"),
        ("Turnover", "5 Second Inbound Turnover", H, 9, "h"),
        ("Turnover", "Bad Pass", H, 10, "h"),       # not a call
        ("Turnover", "Offensive Foul Turnover", A, 2, "v"),  # repeats a foul
    ]
    return pl.DataFrame(rows, schema=["actionType", "subType", "teamId", "personId", "location"],
                        orient="row").with_columns(
        gameId=pl.lit("0022400001"), actionNumber=pl.int_range(pl.len()).cast(pl.Int64),
        home_id=pl.lit(H, pl.Int64), away_id=pl.lit(A, pl.Int64),
        teamId=pl.col("teamId").cast(pl.Int64), personId=pl.col("personId").cast(pl.Int64))


def test_classify(lib):
    d = lib.classify(fixture())
    assert d["kind"].to_list() == ["foul"] * 7 + ["violation"] * 3 + ["turnover"] * 2 + [None, None]
    assert d["family"].to_list() == [
        "Shooting", "Offensive", "Shooting", "Technical", "Defense 3 Second", "Flopping",
        "Unlabeled", "Delay of game", "Delay of game", "Kicked ball", "Traveling", "5 seconds",
        None, None]
    assert d["pf"].to_list() == [True, True, True, False, False, False, True] + [False] * 7
    assert d["team"].to_list() == [H, A, A, None, H, A, A, A, H, H, A, H, H, A]
    assert d["opp"].to_list() == [A, H, H, None, A, H, H, H, A, A, H, A, A, H]


def test_possession_counts(lib):
    raw = pl.DataFrame({"GAMEID": ["22400001"] * 5, "OPPONENT": ["BOS", "NYK", "BOS", "XXX", "NYK"]})
    ok = pl.DataFrame({"gameId": ["0022400001"], "home_id": [H], "away_id": [A],
                       "abbr_h": ["BOS"], "abbr_a": ["NYK"]})
    pc = lib.possession_counts(raw, ok)
    assert pc.to_dicts() == [{"gameId": "0022400001", "team": H, "poss": 2},
                             {"gameId": "0022400001", "team": A, "poss": 2},
                             {"gameId": "0022400001", "team": None, "poss": 1}]


def test_garwood(lib):
    lo, hi = lib.garwood(0, 1)
    assert lo == 0 and hi == pytest.approx(3.688879454113936, abs=1e-12)
    # The definition: at the bounds, P(X >= k) and P(X <= k) are each 2.5%.
    from scipy.stats import poisson
    lo, hi = lib.garwood(10, 2)
    assert poisson.sf(9, 2 * lo) == pytest.approx(0.025, abs=1e-12)
    assert poisson.cdf(10, 2 * hi) == pytest.approx(0.025, abs=1e-12)


def test_net_interval(lib):
    est, lo, hi = lib.net_interval(30, 20, 2)
    assert est == 5
    assert hi - est == pytest.approx(lib.Z * math.sqrt(50) / 2, abs=1e-12)
    assert est - lo == pytest.approx(hi - est, abs=1e-12)


def test_official(lib):
    desc = ["Wade P.FOUL (P1.T1) (T.Ford)", "Payton II S.FOUL (P1.T4) (T.Ricks)",
            "Smith S.FOUL (P1.T2) (J.VanDuyne)", "Jones P.FOUL (P2.T3) (J.Van Duyne)",
            "Murphy III Violation:Kicked Ball (S.Wright)", "PELICANS T.FOUL",
            "Gooden P.FOUL (P1.T1)", "Ime Udoka Foul:T.FOUL (N.Sago)",
            "Ross OFF.Foul (P2) (A.Moyer-Gleich)"]
    got = pl.DataFrame({"d": desc}).select(lib.official(pl.col("d")))["d"].to_list()
    assert got == ["T.Ford", "T.Ricks", "J.Van Duyne", "J.Van Duyne", "S.Wright", None, None,
                   "N.Sago", "A.Moyer-Gleich"]


def test_split_official(lib):
    assert lib.split_official("J.Goble", ["John Goble", "Derek Richardson", "Kane Fitzgerald"]) == "J.Goble (John)"
    assert lib.split_official("J.Goble", ["Bill Kennedy", "Jacyn Goble", "Leon Wood"]) == "J.Goble (Jacyn)"
    # Both officials listed (one as the alternate), or neither: unresolved.
    assert lib.split_official("J.Goble", ["John Goble", "Jacyn Goble", "Eric Lewis", "Leon Wood"]) is None
    assert lib.split_official("J.Goble", ["Eric Lewis", "Leon Wood", "Tony Brothers"]) is None
    # Same surname, other initial: no match.
    assert lib.split_official("J.Goble", ["Kevin Goble", "Leon Wood", "Eric Lewis"]) is None


def test_eb_shrink(lib):
    # Q = 4 (0.2^2) + 4 (0.4^2) + 1 (0.1^2) = 0.81; tau2 = (0.81 - 3) / 9 < 0 -> 0
    eb = lib.eb_shrink([1.2, 0.6, 1.1], [0.25, 0.25, 1.0], 1.0)
    assert eb["tau2"] == 0 and eb["shrunk"] == [1.0, 1.0, 1.0]
    # Q = 100 (0.5^2) + 100 (0.5^2) = 50; tau2 = (50 - 2) / 200 = 0.24
    eb = lib.eb_shrink([1.5, 0.5], [0.01, 0.01], 1.0)
    assert eb["tau2"] == pytest.approx(0.24, abs=1e-12)
    b = 0.24 / 0.25
    assert eb["shrunk"][0] == pytest.approx(1 + b * 0.5, abs=1e-12)
    assert eb["hi"][0] - eb["shrunk"][0] == pytest.approx(lib.Z * math.sqrt(b * 0.01), abs=1e-12)


def test_to_crewmates(lib):
    # 12 calls beside crewmates with 8 and 10: the crew made 30, so the
    # one-third share is 12 / 10 and the ratio to the crewmates' mean is 12 / 9.
    assert lib.to_crewmates(12 / 10) == pytest.approx(12 / 9, abs=1e-12)
    assert lib.to_crewmates(1.0) == 1.0
    h = 1e-6
    assert (lib.to_crewmates(1 + h) - lib.to_crewmates(1 - h)) / (2 * h) == pytest.approx(
        lib.SPREAD_SCALE, abs=1e-6)


def test_cluster_boot_cor(lib):
    # Exact linear pairs give r = 1 in every draw.
    lo, hi = lib.cluster_boot_cor([1, 2, 3, 4, 5, 6], [2, 4, 6, 8, 10, 12], list("aabbcc"), draws=50)
    assert lo == pytest.approx(1.0) and hi == pytest.approx(1.0)
    # Same seed, same interval; the interval brackets the sample r.
    x = [0.1, 0.5, 0.2, 0.9, 0.4, 0.7, 0.3, 0.8]
    y = [0.2, 0.4, 0.1, 0.8, 0.6, 0.5, 0.2, 0.9]
    cl = list("aabbccdd")
    a = lib.cluster_boot_cor(x, y, cl, draws=200)
    assert a == lib.cluster_boot_cor(x, y, cl, draws=200)
    r = float(pl.DataFrame({"x": x, "y": y}).select(pl.corr("x", "y")).item())
    assert a[0] <= r <= a[1]
