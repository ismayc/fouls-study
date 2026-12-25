"""Figures, from committed outputs only. Every number drawn, titled, or
annotated is read from output/ or computed from it here. Plotly originals
go to figures/, drawn only with what the family's famplot engine supports
(scatter markers, lines, bars, text annotations without arrows).

Figures:
  fig1_foul_mix_nba_py   share of NBA fouls by family, every season: the four
                         largest families and the rest as Other
                         (season_families.csv)
  fig2_foul_mix_wnba_py  the same for the WNBA
  fig3_team_fouls_py     committed against drawn fouls per game for every
                         team in the latest NBA season, with the line where
                         the two are equal and the teams furthest from it
                         named (team_seasons.csv)
  fig4_ref_total_py      every NBA official with 100 or more crew games,
                         2015-16 to 2025-26: fouls called per crewmate
                         average, shrunk, with 95% intervals (ref_careers.csv)
  fig5_ref_home_py       the home-team share of each official's fouls
                         against crewmates', in percentage points, shrunk:
                         points only, colored by whether the shrunk
                         interval excludes zero, with no intervals or names
                         (ref_home_tilt.csv; decision 19)

Run:  python python/05_figures.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import plotly.graph_objects as go
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

OUT = lib.ROOT / "output"
FIG = lib.ROOT / "figures"
LEAGUES = {"nba": "NBA", "wnba": "WNBA"}
# Reference palette slots 1 to 4 in fixed order, then grey for Other.
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]
GREY = "#898781"
INK2 = "#52514e"
MAIN = ["Shooting", "Personal", "Offensive", "Loose Ball"]


def base_layout(title: str, xtitle: str, ytitle: str, height: int = 460) -> dict:
    return dict(title=title, xaxis_title=xtitle, yaxis_title=ytitle, template="plotly_white",
                height=height, margin=dict(l=70, r=130, t=60, b=60),
                legend=dict(orientation="h", y=-0.2))


def note(f: go.Figure, x, y, text: str, color: str = INK2, **kw) -> None:
    f.add_annotation(x=x, y=y, text=text, showarrow=False, font=dict(color=color, size=12), **kw)


def fig_mix(fam: pl.DataFrame, league: str) -> go.Figure:
    d = fam.filter((pl.col("league") == league) & (pl.col("class") == "foul"))
    d = d.with_columns(group=pl.when(pl.col("family").is_in(MAIN)).then(pl.col("family"))
                              .otherwise(pl.lit("Other")))
    s = d.group_by("year", "season", "group").agg(share=pl.col("share_class").sum()).sort("year")
    f = go.Figure()
    last_year = s["year"].max()
    for name, color in zip([*MAIN, "Other"], [*SERIES, GREY]):
        r = s.filter(pl.col("group") == name)
        # No end labels on the plot: at phone width they land on the lines or
        # on each other. The last season's value goes in the legend instead.
        end_share = r.filter(pl.col("year") == last_year)["share"][0] * 100
        # x is the season's start year; ticks show the season label, because
        # plotly reads "1996-97" as a date and "1997" text as one category.
        f.add_trace(go.Scatter(
            x=r["year"], y=r["share"] * 100, mode="lines+markers",
            name=f"{name} (latest {end_share:.1f}%)",
            line=dict(color=color, width=2), marker=dict(size=8, color=color),
            text=r["season"],
            hovertemplate="%{text}: %{y:.1f}% of fouls<extra>" + name + "</extra>"))
    lab = s.select("year", "season").unique().sort("year")
    ticks = lab.filter((pl.col("year") - lab["year"].min()) % 4 == 0)
    f.update_layout(**base_layout(
        f"Share of {LEAGUES[league]} fouls by kind, {lab['season'][0]} to {lab['season'][-1]}",
        "Season", "Share of all fouls (%)", height=500))
    f.update_layout(margin=dict(l=70, r=30, t=60, b=110), legend=dict(orientation="h", y=-0.3))
    f.update_xaxes(tickmode="array", tickvals=ticks["year"].to_list(),
                   ticktext=ticks["season"].to_list(), tickangle=-45)
    f.update_yaxes(rangemode="tozero")
    return f


def fig_teams(ts: pl.DataFrame) -> go.Figure:
    year = ts.filter(pl.col("league") == "nba")["year"].max()
    d = ts.filter((pl.col("league") == "nba") & (pl.col("year") == year))
    season = d["season"][0]
    f = go.Figure()
    lo = min(d["committed_pg"].min(), d["drawn_pg"].min()) - 0.5
    hi = max(d["committed_pg"].max(), d["drawn_pg"].max()) + 0.5
    f.add_trace(go.Scatter(x=[lo, hi], y=[lo, hi], mode="lines", name="Drawn equals committed",
                           line=dict(color=GREY, width=1, dash="dot"), hoverinfo="skip"))
    f.add_trace(go.Scatter(
        x=d["committed_pg"], y=d["drawn_pg"], mode="markers", name="Team",
        marker=dict(size=10, color=SERIES[0], line=dict(color="#fcfcfb", width=2)),
        text=d["abbr"], customdata=d.select("net_pg", "net_lo", "net_hi").to_numpy(),
        hovertemplate=("%{text}: committed %{x:.1f}, drawn %{y:.1f} per game<br>"
                       "net %{customdata[0]:+.1f} (95% CI %{customdata[1]:+.1f} to "
                       "%{customdata[2]:+.1f})<extra></extra>")))
    named = pl.concat([d.sort("net_pg").head(3), d.sort("net_pg").tail(3)])
    pts = list(zip(d["committed_pg"], d["drawn_pg"]))
    for r in named.iter_rows(named=True):
        x, y = r["committed_pg"], r["drawn_pg"]
        # A label goes left of its point when any team sits just to its right.
        crowded = any(0 < px - x < 1.0 and abs(py - y) < 0.3 for px, py in pts)
        note(f, x, y, f"{r['abbr']} {r['net_pg']:+.1f}", xanchor="right" if crowded else "left",
             xshift=-10 if crowded else 10)
    f.update_layout(**base_layout(
        f"NBA {season}: fouls committed and drawn per game, by team",
        "Fouls committed per game", "Fouls drawn per game (opponent's fouls)", height=560))
    f.update_layout(margin=dict(l=70, r=40, t=60, b=60))
    f.update_xaxes(range=[lo, hi])
    f.update_yaxes(range=[lo, hi])
    return f


REF_MIN_GAMES = 100  # as python/07_referees.py MIN_LEADER_GAMES


def fig_refs(d: pl.DataFrame, center: float, title: str, xtitle: str, fmt: str) -> go.Figure:
    """Every official in d (one row each: official, games, shrunk, lo, hi,
    raw): shrunk value and 95% interval, sorted, with the three highest and
    lowest marked in their own colors. Home tilt is drawn by fig_tilt."""
    d = d.sort("shrunk", "official")
    rank = list(range(1, d.height + 1))
    f = go.Figure()
    xs, ys = [], []
    for r, lo, hi in zip(rank, d["lo"], d["hi"]):
        xs += [lo, hi, None]
        ys += [r, r, None]
    f.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="95% interval",
                           line=dict(color="#a9c8ee", width=2), hoverinfo="skip"))
    hover = ("%{x:" + fmt + "} (95% interval %{customdata[1]:" + fmt + "} to %{customdata[2]:" +
             fmt + "}), raw %{customdata[0]:" + fmt + "}")
    f.add_trace(go.Scatter(
        x=d["shrunk"], y=rank, mode="markers", name="Shrunk estimate",
        marker=dict(size=8, color=SERIES[0]),
        customdata=d.select("raw", "lo", "hi", "games").to_numpy(),
        text=d["official"],
        hovertemplate=("%{text}: " + hover + ", %{customdata[3]} games") + "<extra></extra>"))
    f.add_vline(x=center, line=dict(color=GREY, width=1, dash="dot"))
    # The three highest (orange) and lowest (green) are marked, not labeled:
    # they sit on adjacent rows, and at phone width any label column lands on
    # the intervals or the rank ticks. Each gets its own trace, so the legend
    # names it from the data; the hover text names every official.
    for idx, color in ((list(range(d.height - 1, d.height - 4, -1)), SERIES[1]),
                       (list(range(3)), SERIES[2])):
        for i in idx:
            r = d.row(i, named=True)
            f.add_trace(go.Scatter(
                x=[r["shrunk"]], y=[rank[i]], mode="markers", name=r["official"],
                marker=dict(size=10, color=color),
                customdata=[[r["raw"], r["lo"], r["hi"], r["games"]]], text=[r["official"]],
                hovertemplate=("%{text}: " + hover + ", %{customdata[3]} games") + "<extra></extra>"))
    f.update_layout(**base_layout(title, xtitle, "Officials, sorted", height=640))
    f.update_layout(margin=dict(l=70, r=40, t=60, b=60))
    f.update_yaxes(showticklabels=False)
    span = max(d["hi"].max() - center, center - d["lo"].min()) * 1.15
    f.update_xaxes(range=[center - span, center + span])
    return f


def fig_tilt(d: pl.DataFrame, title: str, xtitle: str) -> go.Figure:
    """Home tilt (decision 19 and its November 29, 2026 amendment): one point
    per official at the shrunk value, sorted, colored by whether the shrunk
    interval excludes zero. No intervals, unshrunk values, or names: interval
    width and shrinkage track call volume, which the named tables publish."""
    d = d.sort("rank")
    f = go.Figure()
    for flag, name, color in ((0, "Shrunk interval includes zero", "#a9c8ee"),
                              (1, "Shrunk interval excludes zero", SERIES[1])):
        s = d.filter(pl.col("excludes") == flag)
        f.add_trace(go.Scatter(
            x=s["shrunk"], y=s["rank"], mode="markers", name=name,
            marker=dict(size=8, color=color),
            hovertemplate="%{x:+.1f} points<extra></extra>"))
    f.add_vline(x=0.0, line=dict(color=GREY, width=1, dash="dot"))
    f.update_layout(**base_layout(title, xtitle, "Officials, sorted", height=640))
    f.update_layout(margin=dict(l=70, r=40, t=60, b=60))
    f.update_yaxes(showticklabels=False)
    span = max(abs(d["shrunk"].max()), abs(d["shrunk"].min())) * 1.25
    f.update_xaxes(range=[-span, span])
    return f


def main() -> None:
    FIG.mkdir(exist_ok=True)
    fam = pl.read_csv(OUT / "season_families.csv", infer_schema_length=None)
    ts = pl.read_csv(OUT / "team_seasons.csv", infer_schema_length=None)
    car = pl.read_csv(OUT / "ref_careers.csv", infer_schema_length=None)
    tilt = pl.read_csv(OUT / "ref_home_tilt.csv", infer_schema_length=None)
    span = car["season"][0]
    tot = car.filter((pl.col("measure") == "total") & (pl.col("games") >= REF_MIN_GAMES))
    figs = [("fig1_foul_mix_nba_py", fig_mix(fam, "nba")),
            ("fig2_foul_mix_wnba_py", fig_mix(fam, "wnba")),
            ("fig3_team_fouls_py", fig_teams(ts)),
            ("fig4_ref_total_py", fig_refs(
                tot, 1.0, f"NBA officials, {span}: fouls called against crewmates",
                "Fouls called per crewmate average (1 = same as crewmates)", ".3f")),
            ("fig5_ref_home_py", fig_tilt(
                tilt,
                f"NBA officials, {span}: home share of fouls against crewmates (names not shown)",
                "Home-team share of the official's fouls minus crewmates' (percentage points)"))]
    for name, fig in figs:
        fig.write_html(FIG / f"{name}.html", include_plotlyjs="cdn", full_html=True)
        print("wrote", f"{name}.html")
    # PNGs need kaleido's headless Chrome, which a sandboxed shell cannot start.
    try:
        for name, fig in figs:
            fig.write_image(FIG / f"{name}.png", width=900, height=fig.layout.height or 460, scale=2)
            print("wrote", f"{name}.png")
    except Exception as e:  # noqa: BLE001
        sys.exit(f"PNG export failed ({type(e).__name__}); run outside the sandbox")


if __name__ == "__main__":
    main()
