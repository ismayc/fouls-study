"""The README's Results block, generated from committed outputs. Every number
in it is read from output/; nothing is typed by hand.

Writes the text between the README's results markers.
--check fails if the README differs from a fresh build.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

OUT = lib.ROOT / "output"
README = lib.ROOT / "README.md"
START, END = "<!-- gen:results -->", "<!-- /gen:results -->"
ABBR = re.compile(r"<abbr title=\"[^\"]*\">(.*?)</abbr>")
LEAGUES = {"nba": "NBA", "wnba": "WNBA"}


def read(name: str) -> pl.DataFrame:
    return pl.read_csv(OUT / f"{name}.csv", infer_schema_length=None)


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def series(items: list[str]) -> str:
    if len(items) <= 2:
        return " and ".join(items)
    return ", ".join(items[:-1]) + ", and " + items[-1]


def runs(rows: list[tuple[str, str]]) -> list[tuple[str, str, str, int]]:
    """Consecutive seasons with the same leader: (leader, first, last, n)."""
    out = []
    for season, top in rows:
        if out and out[-1][0] == top:
            out[-1] = (top, out[-1][1], season, out[-1][3] + 1)
        else:
            out.append((top, season, season, 1))
    return out


def part1(top: pl.DataFrame, fam: pl.DataFrame) -> list[str]:
    L = ["### 1. The most called foul and violation, season by season", ""]
    for lg, name in LEAGUES.items():
        t = top.filter(pl.col("league") == lg).sort("year")
        n = t.height
        first, last = t.row(0, named=True), t.row(-1, named=True)
        fr = runs(list(zip(t["season"], t["top_foul"])))
        foul_txt = series([f"{a} in {b}" if b == c else f"{a} from {b} to {c}" for a, b, c, _ in fr])
        cnt = t.group_by("top_violation").len().sort(["len", "top_violation"], descending=[True, False])
        viol_txt = series([f"{r['top_violation']} in {r['len']}" for r in cnt.iter_rows(named=True)])
        L.append(f"**{name}, {first['season']} to {last['season']} ({n} seasons).** The most called "
                 f"foul was {foul_txt}. The most called violation was {viol_txt} of the {n} seasons. "
                 f"Officials made {first['calls_per_game']:.1f} calls per game (both teams, fouls and "
                 f"violations) in {first['season']} and {last['calls_per_game']:.1f} in "
                 f"{last['season']}.")
        close = t.with_columns(
            gap=pl.col("top_foul_share")).join(
            fam.filter((pl.col("league") == lg) & (pl.col("class") == "foul") & (pl.col("rank") == 2))
               .select("year", second="family", second_n="n"), on="year")
        tight = close.filter((pl.col("top_foul_n") - pl.col("second_n")) / pl.col("top_foul_n") < 0.01)
        for r in tight.iter_rows(named=True):
            L.append(f"In {r['season']} the top two were within 1%: {r['top_foul']} "
                     f"{r['top_foul_n']:,} and {r['second']} {r['second_n']:,}.")
        L.append("")
        f = fam.filter((pl.col("league") == lg) & (pl.col("year") == last["year"]))
        L.append(f"{name} {last['season']}, the five most called fouls and violations "
                 f"(per game, both teams, with exact 95% Poisson intervals):")
        L.append("")
        L.append("| Class | Rank | Call | Calls | Per game | 95% interval | Share of class |")
        L.append("|---|---|---|---|---|---|---|")
        for r in f.filter(pl.col("rank") <= 5).sort("class", "rank").iter_rows(named=True):
            L.append(f"| {r['class']} | {r['rank']} | {r['family']} | {r['n']:,} | {r['per_game']:.2f} | "
                     f"{r['lo']:.2f} to {r['hi']:.2f} | {pct(r['share_class'])} |")
        L.append("")
        sh = fam.filter((pl.col("league") == lg) & (pl.col("class") == "foul")
                        & (pl.col("family") == "Shooting")).sort("year")
        L.append(f"Shooting fouls were {pct(sh['share_class'][0])} of {name} fouls in "
                 f"{sh['season'][0]} and {pct(sh['share_class'][-1])} in {sh['season'][-1]}.")
        # Share against count (review finding FS-5): a share can rise because
        # other fouls fell. The clause depends on the data.
        pg0, pg1 = sh["per_game"][0], sh["per_game"][-1]
        s0, s1 = sh["share_class"][0], sh["share_class"][-1]
        g_pg, g_sh = pg1 / pg0 - 1, s1 / s0 - 1
        why = (", so most of the rise in share came from fewer fouls of other kinds"
               if abs(g_pg) < g_sh / 2 else "")
        L.append(f"Per game, shooting fouls went from {pg0:.2f} to {pg1:.2f} ({100 * g_pg:+.0f}%), "
                 f"while their share rose by {100 * g_sh:.0f}%{why}.")
        j = sh.with_columns(prev=pl.col("share_class").shift(1)).with_columns(
            jump=pl.col("share_class") - pl.col("prev")).sort("jump", descending=True,
                                                                nulls_last=True).row(0, named=True)
        two = (fam.filter((pl.col("league") == lg) & (pl.col("class") == "foul")
                          & pl.col("year").is_in([j["year"] - 1, j["year"]]))
                  .pivot(on="year", index="family", values="share_class")
                  .fill_null(0.0))
        two = two.with_columns(fall=pl.col(str(j["year"])) - pl.col(str(j["year"] - 1))).sort("fall")
        f0 = two.row(0, named=True)
        L.append(f"The largest one-season rise in the shooting share was {pct(j['prev'])} to "
                 f"{pct(j['share_class'])} in {j['season']}; in that season the {f0['family']} "
                 f"share fell the most, from {pct(f0[str(j['year'] - 1)])} to "
                 f"{pct(f0[str(j['year'])])}.")
        L.append("")
    return L


def part2(ts: pl.DataFrame, summ: pl.DataFrame) -> list[str]:
    L = ["### 2. Fouls committed and drawn, by team", "",
         "A team draws a foul when its opponent is charged with one in the same game; the "
         "play-by-play does not name the player who drew it. Fouls here are those that count "
         "toward the box score's personal fouls (technicals, defensive three seconds, and "
         "flopping excluded). Net is drawn minus committed per game.", ""]
    for lg, name in LEAGUES.items():
        y = ts.filter(pl.col("league") == lg)["year"].max()
        d = ts.filter((pl.col("league") == lg) & (pl.col("year") == y)).sort("net_pg", descending=True)
        hi, lo = d.row(0, named=True), d.row(-1, named=True)
        clear = d.filter((pl.col("net_lo") > 0) | (pl.col("net_hi") < 0)).height
        L.append(f"**{name} {hi['season']}.** {hi['abbr']} drew the most fouls relative to its own: "
                 f"{hi['drawn_pg']:.1f} drawn and {hi['committed_pg']:.1f} committed per game, net "
                 f"{hi['net_pg']:+.1f} (95% interval {hi['net_lo']:+.1f} to {hi['net_hi']:+.1f}). "
                 f"{lo['abbr']} was lowest at {lo['net_pg']:+.1f} ({lo['net_lo']:+.1f} to "
                 f"{lo['net_hi']:+.1f}). {clear} of {d.height} teams have a net interval that "
                 f"excludes zero.")
        s = summ.filter(pl.col("league") == lg).row(0, named=True)
        L.append(f"Across every pair of consecutive {name} seasons ({s['pairs']} pairs), a team's "
                 f"within-season z-score carries over: r = {s['committed_r']:.2f} for fouls committed "
                 f"(95% interval {s['committed_lo']:.2f} to {s['committed_hi']:.2f}), "
                 f"{s['drawn_r']:.2f} for fouls drawn ({s['drawn_lo']:.2f} to {s['drawn_hi']:.2f}), "
                 f"and {s['net_r']:.2f} for net ({s['net_lo']:.2f} to {s['net_hi']:.2f}). The "
                 f"intervals resample teams, since a team's consecutive pairs overlap.")
        # Per game against per possession (review finding FS-5).
        p = (ts.filter((pl.col("league") == lg) & pl.col("committed_p100").is_not_null())
               .group_by("year", "season").agg(pl.col("committed_p100").mean(),
                                               pl.col("committed_pg").mean()).sort("year"))
        a, b = p.row(0, named=True), p.row(-1, named=True)
        pace = (b["committed_p100"] < a["committed_p100"]
                and b["committed_p100"] / a["committed_p100"] < b["committed_pg"] / a["committed_pg"])
        L.append(f"Per 100 possessions, over the seasons the pbpstats archive covers, the average "
                 f"{name} team committed {a['committed_p100']:.1f} fouls in {a['season']} and "
                 f"{b['committed_p100']:.1f} in {b['season']}, against {a['committed_pg']:.1f} and "
                 f"{b['committed_pg']:.1f} per game"
                 + ("; games had more possessions, so the fall per possession is larger."
                    if pace else "."))
        L.append("")
    return L


def checks(v: pl.DataFrame) -> list[str]:
    worst = v.sort(pl.col("pf_diff_pct").abs(), descending=True).row(0, named=True)
    return ["### Data checks", "",
            f"Every league-season's play-by-play fouls are within {abs(worst['pf_diff_pct']):.2f}% of "
            f"LeagueGameLog personal fouls (worst: {LEAGUES[worst['league']]} {worst['season']}); "
            f"the study's stop line is 2%. Games: {v['games'].sum():,}, all with a final score that "
            f"matches LeagueGameLog. Calls with no team (mostly coach and bench technicals): "
            f"{v['unassigned'].sum():,}. R and Python agree on every output cell within 1e-9, "
            f"except the cluster-bootstrap interval endpoints, which agree within a stated "
            f"tolerance (`BOOT_TOL` in `python/04_reconcile.py`) because the two languages draw "
            f"different random numbers; an endpoint's second decimal can differ between them.", ""]


REF_MIN_GAMES = 100  # as python/07_referees.py MIN_LEADER_GAMES
MEASURE_LABEL = {"total": "all fouls", "Shooting": "shooting fouls", "Personal": "personal fouls",
                 "Offensive": "offensive fouls", "Loose Ball": "loose-ball fouls",
                 "Personal Take": "take fouls", "Defense 3 Second": "defensive three seconds",
                 "technical": "technical fouls"}


def part3(rv: pl.DataFrame, car: pl.DataFrame, rs: pl.DataFrame, lead: pl.DataFrame,
          tilt: pl.DataFrame) -> list[str]:
    span = car["season"][0]
    L = ["### 3. Calls by referee", "",
         f"NBA {span}, the only seasons whose play-by-play names the calling official. Each "
         f"official is compared with the two crewmates who worked the same games, so the "
         f"teams, the score, and the pace of each game are the same for all three. Values are "
         f"shrunk toward the crewmate average (empirical Bayes) and carry 95% intervals.", ""]
    split, unsplit = int(rv["split_games"].sum()), int(rv["unsplit_games"].sum())
    L.append(f"{rv['crew_games'].sum():,} of {rv['games'].sum():,} games have a three-official "
             f"crew in the play-by-play. The play-by-play writes two officials, John Goble and "
             f"Jacyn Goble, as \"J.Goble\"; the NBA's officials list for each of its games says "
             f"which one worked it, which splits "
             + (f"all {split:,} games " if not unsplit else f"{split:,} of {split + unsplit:,} games ")
             + f"(\"J.Goble (John)\" and \"J.Goble (Jacyn)\" below). "
             + (f"The other {unsplit:,} games' {rv['ambiguous_calls'].sum():,} \"J.Goble\" fouls "
                f"count toward crew totals but get no row. " if unsplit else "")
             + f"{car.filter(pl.col('measure') == 'total').height} officials in all.")
    mm = int(rv["crew_mismatch"].sum())
    L.append(f"As a check on crews read from the descriptions: in "
             + (f"all {split + unsplit:,} of these games" if mm == 0 else
                f"{split + unsplit - mm:,} of these {split + unsplit:,} games")
             + ", the NBA list includes every official the descriptions name.")
    L.append("")
    s = rs.filter(pl.col("grain") == "career")
    ss = rs.filter(pl.col("grain") == "season")
    L.append(f"How much officials differ ({span} pooled), each official's fouls against the "
             f"mean of the two crewmates in the same games, with how well one season predicts "
             f"the next (officials with 20 or more games in both; intervals resample officials, "
             f"since an official's consecutive pairs overlap):")
    L.append("")
    L.append("| Calls | Spread between officials, against crewmates (sd) | Year-to-year r | "
             "95% interval |")
    L.append("|---|---|---|---|")
    for m, lab in MEASURE_LABEL.items():
        k = s.filter(pl.col("measure") == m).row(0, named=True)
        y = ss.filter(pl.col("measure") == m).row(0, named=True)
        L.append(f"| {lab} | {100 * k['spread_sd']:.1f}% | {y['persist_r']:.2f} | "
                 f"{y['persist_lo']:.2f} to {y['persist_hi']:.2f} |")
    L.append("")
    lt = lead.filter(pl.col("measure") == "total")
    side = {k: lt.filter(pl.col("side") == k).sort("rank") for k in ("highest", "lowest")}
    hi, hi2 = side["highest"].row(0, named=True), side["highest"].row(1, named=True)
    lo, lo2 = side["lowest"].row(0, named=True), side["lowest"].row(1, named=True)

    def per_game(r: dict) -> str:
        word = "more" if r["extra_pg"] > 0 else "fewer"
        a, b = sorted([abs(r["extra_lo"]), abs(r["extra_hi"])])
        return (f"about {abs(r['extra_pg']):.1f} {word} fouls a game ({a:.1f} to {b:.1f}) than "
                f"the crewmates' average of {r['mate_pg']:.1f}")

    def next_one(first: dict, second: dict) -> str:
        # Whether the runner-up's estimate sits inside the leader's interval
        # decides the wording: inside, the order of the two is not shown.
        inside = first["lo"] <= second["shrunk"] <= first["hi"]
        return (f"The next, {second['official']} at {second['shrunk']:.3f} "
                f"({second['lo']:.3f} to {second['hi']:.3f}), is "
                + ("inside that interval, so the order of the two is not established."
                   if inside else "outside that interval."))
    L.append(f"Among officials with {REF_MIN_GAMES} or more crew games, the highest shrunk value "
             f"is {hi['official']}'s: {hi['shrunk']:.3f} times the average of the "
             f"two crewmates in the same games (95% interval {hi['lo']:.3f} to {hi['hi']:.3f}, "
             f"{hi['games']} games), {per_game(hi)}. {next_one(hi, hi2)} The lowest is "
             f"{lo['official']}'s: {lo['shrunk']:.3f} ({lo['lo']:.3f} to {lo['hi']:.3f}, "
             f"{lo['games']} games), {per_game(lo)}. {next_one(lo, lo2)} These compare officials "
             f"within the same games; they do not say how many fouls a whole game has when an "
             f"official works it.")
    L.append("")
    hk = s.filter(pl.col("measure") == "home_tilt").row(0, named=True)
    hy = ss.filter(pl.col("measure") == "home_tilt").row(0, named=True)
    excl = tilt.filter(pl.col("excludes") == 1)
    excl_raw = tilt.filter(pl.col("excludes_raw") == 1)
    top, bot = tilt.row(tilt.height - 1, named=True), tilt.row(0, named=True)
    both = ("both of their shrunk intervals exclude zero"
            if top["excludes"] == 1 and bot["excludes"] == 1
            else "not both of their shrunk intervals exclude zero")
    L.append(f"**Home tilt.** The home team's share of an official's fouls, minus the home "
             f"share of the crewmates' fouls in the same games: above zero, the official calls "
             f"a larger share of fouls on the home team than the crewmates do. Officials differ "
             f"by {hk['spread_sd']:.1f} percentage points (sd), and the tilt carries over from "
             f"one season to the next (r = {hy['persist_r']:.2f}, {hy['persist_lo']:.2f} to "
             f"{hy['persist_hi']:.2f}). Before shrinkage, {excl_raw.height} of {tilt.height} "
             f"officials with {REF_MIN_GAMES} or more games have an interval that excludes zero; "
             f"if no official had a tilt, about {0.05 * tilt.height:.0f} would by chance. After "
             f"shrinkage, {excl.height} do (shrinkage pulls intervals toward zero, so a chance "
             f"exclusion is rarer than one in 20). The largest shrunk values are "
             f"{top['shrunk']:+.1f} points and {bot['shrunk']:+.1f}, and {both}. Home tilt is "
             f"published without officials' names (`output/ref_home_tilt.csv`): it is relative "
             f"to crewmates, positions on the floor are not in the data, and any one interval "
             f"that excludes zero can be chance, so it is not a measure of any official's bias. "
             f"The table gives each official's rank, shrunk value, and whether each interval "
             f"excludes zero, but no unshrunk value or interval endpoints: an interval's width "
             f"and the amount of shrinkage depend on how many fouls the official calls, which "
             f"`output/ref_careers.csv` publishes by name, so they would match the rows to "
             f"names.")
    L.append("")
    return L


def build() -> str:
    top, fam = read("season_top"), read("season_families")
    ts, summ, v = read("team_seasons"), read("summary"), read("validation")
    rv, car = read("ref_validation"), read("ref_careers")
    rs, lead, tilt = read("ref_summary"), read("ref_leaders"), read("ref_home_tilt")
    lines = part1(top, fam) + part2(ts, summ) + part3(rv, car, rs, lead, tilt) + checks(v)
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    text = README.read_text()
    if START not in text:
        text = text.replace("## Results\n\nNot built yet.\n", f"## Results\n\n{START}\n{END}\n")
    i, j = text.index(START) + len(START), text.index(END)
    new = text[:i] + "\n" + build() + text[j:]
    if args.check:
        # The family glossary (basketball-analysis-tools/glossary.py --sync)
        # adds <abbr> hover tags to the prose, inside this region too, and
        # its own --check keeps them current; compare the text without them.
        ok = ABBR.sub(r"\1", new) == ABBR.sub(r"\1", text)
        print("REPORT", "PASSED: README results match the outputs" if ok else "FAILED: README is stale")
        return 0 if ok else 1
    README.write_text(new)
    print(build())
    return 0


if __name__ == "__main__":
    sys.exit(main())
