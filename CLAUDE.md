# Fouls study

Which fouls and violations are called most, by season, by team, and by
referee? NBA 1996-97 to 2025-26 and WNBA 1997 to 2026. Personal research in
the basketball-data-science family (backlog: `../hub/ideas/historical-analysis-ideas.md`,
"the most called fouls and violations, by team and by referee"), and the
basketball twin of the sunbirds.ai NFL penalties post. Decisions and their
dates: `docs/design.md`. Public repo from its release (planned for
November 16, 2026, held until the home-tilt fix of November 29, 2026),
started from one squashed commit. Findings, working notes, the
report that names officials beside home tilt, and the full history before
the squash live in the private `ismayc/fouls-study-private`, checked out
locally as the gitignored worktree `private/` (branch `private`); keep
them out of this repo.

## Data context

- **Sources:** the shared PlayByPlayV3 layer (`../basketball-analysis-tools/pbp_history.py`,
  events in `../.pbp-archive/events/`), regular season, only finals status
  `ok` games. Possessions for per-100 rates come from the pbpstats possession
  archive, as in kills-study.
- **Grain:** call rows: one foul or violation event (`gameId`, `actionNumber`,
  `actionType`, `subType`, team, player, `description`). Outputs: league
  season by subtype, team-season by subtype, official by subtype.
- **Keys:** `gameId` 10-character text; archive years are season start years.
- **Definitions:** `python/lib.py` and its R twin `R/functions.R`. A foul is
  `actionType == "Foul"`; a violation is `actionType == "Violation"`. Travels
  and other ball-handling violations are turnover subtypes, not Violation
  rows, so they need their own pass. The calling official is the last
  parenthesized name in an NBA foul description, for example
  "Wade P.FOUL (P1.T1) (T.Ford)".
- **Known issues:** official names exist in NBA foul rows from 2015-16 on
  only (0% in every season checked from 1996-97 to 2014-15, 100% from
  2015-16; checked November 10, 2026). WNBA rows never name an official
  (1997, 2005, 2015, and 2024 checked). NBA Violation rows name an official
  from 2015-16 on in 65% to 77% of rows (kicked ball, defensive goaltending,
  lane, jump ball; delay of game never), 0% in 2014-15 (corrected November
  10, 2026). The subtype taxonomy changes over time ("Offensive Charge" and
  "Personal Take" from 2010-11, "Shooting Block" and "Personal Block" only
  2010-11 to 2017-18, "Transition Take" from 2022-23, "Flopping" from
  2023-24), so a new label can look like a new behavior; rankings use the
  families in `python/lib.py`. Team ID sits in `personId` on NBA 2017-18
  and 2018-19 delay-of-game rows. Official names are abbreviations:
  "J.Goble" is two officials, John and Jacyn Goble (two games on one date
  on 205 dates, 2015-16 to 2025-26); each game is split by the NBA's
  officials list (`python/08_harvest_officials.py`, `lib.read_splits`),
  and unresolved games keep the bare name, which gets no referee row
  (`lib.AMBIGUOUS`);
  "J.VanDuyne" (2015-16, 2016-17) is "J.Van Duyne" (`lib.OFFICIAL_ALIASES`).
  `07_referees.py --check` fails if any other name works two games on one
  date.
- **Sources of truth:** team foul totals per game from LeagueGameLog `PF`,
  which counts every foul but the technical class (`lib.TECHNICAL`:
  technicals, defensive three seconds, bench, flopping).
- **Suspicious results:** a season's play-by-play fouls more than 2% away
  from LeagueGameLog `PF`, or an official with more than 2,000 calls in a
  season, means stop and check.

Data sources and licenses: `DATA_SOURCES.md`. Raw rows stay local.

## How work is done here

- Family layout: `python/NN_*.py`, `python/lib.py` with its R twin,
  `R/fouls.R` for the full R pipeline, tests in both languages, `output/`
  committed, `run_checks.sh` as the gate. Python uses polars and plotly; the
  shared venv is `../.venv`.
- Python and R agree on every reconciled cell within 1e-9.
- Rates carry intervals; referee rates are compared with crewmates in the
  same games and shrunk toward the league mean.
- README results are generated; never type a number into them.
- Home tilt is never published with officials' names (decision 19):
  committed outputs, README, and figures carry it anonymously; named values
  stay in `data/` (R-reconciled by `04_reconcile.py`), and the named report
  is `private/named/`.
- **Plan mode first** for any step that drops games or calls, changes a
  subtype grouping, or joins tables. Label anything not checked against data
  as unverified.
