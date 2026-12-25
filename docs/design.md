# Design and decisions

Made by Chester Ismay on November 10, 2026:

1. **Build this study next**, for the weekly release on Monday, November 16,
   2026 (calendar event "Release fouls-study"). Chosen over the
   availability study and the heave-shirking tax.
2. **Three parts**, from the backlog entry of the same day: the most called
   foul and violation in every season, fouls committed and drawn by team,
   and calls by referee.
3. **Its own private repo** in the family layout, made public on release
   day.

Data limits found before building (November 10, 2026), which set the scope:

4. **The referee cut is NBA 2015-16 to 2025-26 only.** On the shared
   PlayByPlayV3 layer, the share of foul rows whose description ends with an
   official's name is 0% in NBA 1996-97, 2000-01, 2005-06, 2010-11, and
   every season from 2011-12 to 2014-15, and 100% (to within 0.1%) in
   2015-16, 2020-21, and 2024-25. WNBA foul rows name no official in 1997,
   2005, 2015, or 2024.

Made by Chester Ismay on November 10, 2026, before parts 1 and 2 were built
(answers to three questions in plan mode):

5. **Turnover rule violations count as calls.** Traveling, shot clock,
   offensive three seconds, backcourt, and the other rule violations the
   feed records as turnovers (`lib.TURNOVER_CALLS`). Bad passes, lost balls,
   and balls out of bounds do not. Chosen over adding out-of-bounds
   turnovers, and over Foul and Violation rows only.
6. **Rankings use harmonized families** (`lib.FAMILY_MAP`); the raw labels
   are published beside them in `output/season_labels.csv`. Chosen over raw
   labels only.
7. **Team rates per game for every season, and per 100 possessions where
   the pbpstats archive covers the season** (NBA 2000-01 to 2024-25, WNBA
   2009 to 2025). Chosen over a box-score possession estimate and over per
   game only.

Made while building (November 10, 2026):

8. **Offensive-foul turnovers are not calls.** Each one repeats a Foul row
   ("Foul", "Offensive Foul Turnover", "Illegal Screen Turnover", "Illegal
   Pick", "Double Personal Turnover").
9. **"Drawn" is the opponent's committed count** in the same game, since the
   feed names no player who drew a foul.
10. **Team attribution:** `teamId`, else `personId` when it is one of the
    game's team IDs, else the `location` side. Calls with none of the three
    (6,289, mostly coach and bench technicals) count in league totals only.

Made by Chester Ismay on November 10, 2026, before part 3 was built
(answers to four questions in plan mode):

11. **"J.Goble" gets no referee row, but its games stay**, so crewmates'
    comparisons do not change. Chosen over dropping those games and over
    one combined row.
12. **Fouls only** in the referee cut, in families that name an official in
    99% or more of rows (`lib.REF_FAMILIES`). Chosen over adding kicked ball
    and defensive goaltending (named in 79% to 100% of rows by season).
13. **Referee-season and referee-career grains.**
14. **Home tilt and technical fouls** are added to totals and families.

Made while building part 3 (November 10, 2026):

15. **Crews come from the descriptions.** No regular-season crew lists exist
    locally (playoff-series-study harvested playoff games only), so a game's
    crew is the officials its in-scope fouls name; games with other than
    three are dropped (28 of 13,177).
16. **Between-official variance by DerSimonian-Laird with a fixed center.**
    An unweighted moment estimate let officials with few games drive it.
17. **Home tilt counts only fouls charged to a team.** Coach and bench
    technicals name an official but no team; counting them as away fouls
    biased the tilt (found when R and Python disagreed).

Made by Chester Ismay on November 11, 2026:

18. **Split "J.Goble" into John Goble and Jacyn Goble**, game by game, from
    the NBA's officials list (BoxScoreSummaryV3, one call per game,
    `python/08_harvest_officials.py`, raw lists local in `data/officials/`).
    This replaces decision 11 for every game the list resolves; a game
    whose list names both officials or neither keeps the bare name, under
    decision 11. Chosen over fetching all 13,177 games (which would also
    check every crew) and over leaving the name unsplit. The study's crews
    still come from the descriptions; in the harvested games, the NBA list
    must include every official the descriptions name (`crew_mismatch` in
    `output/ref_validation.csv`, a `07_referees.py --check` gate).

19. **Home tilt is published without officials' names** (option B,
    November 11, 2026). Foul-volume measures keep their names. Home tilt
    goes only to `output/ref_home_tilt.csv` (rank, raw, shrunk, lo, hi; no
    name, no game count), the README states its spread, persistence, count
    excluding zero, and extremes without names, and fig5 names no one. The
    named values stay local in `data/ref_home_tilt_{seasons,careers}_named.csv`.
    Why: a per-official home share against crewmates reads as bias, which
    the data cannot show (no floor positions; about 4 of 89 intervals would
    exclude zero by chance). Basketball-Reference and Kalshi already name
    every referee beside home splits, but theirs are whole-game crew totals
    with an assignment caveat; this study's measure attributes calls to one
    official, so it is closer to a claim about the person. Chosen over
    naming in both measures (A), no names anywhere (C), and spread only (D).

    **Amended November 29, 2026 (approved by Chester Ismay): no per-official
    intervals or unshrunk values.** The anonymous table could be matched to
    names. Interval width tracks an official's call volume, and
    `output/ref_careers.csv` publishes every official's calls by name: with
    the rows sorted by unshrunk interval width (widest first) and the
    named `total` rows (100 or more games) sorted by calls (fewest first),
    pairing them by position named 77 of 89 rows correctly, including the
    largest positive tilt (scored against the local named table). The
    shrunk interval width and the shrinkage weight (shrunk / raw) also
    named 77 of 89 each, so dropping the endpoints alone was not enough.
    `output/ref_home_tilt.csv` now has rank, shrunk, excludes, and
    excludes_raw only; the unshrunk value (raw) and lo, hi, raw_lo, and
    raw_hi are dropped, and fig5 shows points only, colored by whether
    the shrunk interval excludes zero. With every remaining column (or the
    old ones alone) as the sort key, the best pairing named 0 to 5 of 89:
    |raw - shrunk| 5, |raw| 4, |shrunk| 2, rank 0, excludes then |shrunk|
    4, excludes_raw then |shrunk| 3, against a mean of 1.0 for a random
    pairing (best of both sort directions, so slightly above chance by
    construction). The aggregate spread (sd), year-to-year r, and the
    counts of intervals that exclude zero stay published. The README and
    story give the two extreme shrunk values without their intervals. No
    seasons-level home tilt is published (only the aggregate row in
    `output/ref_summary.csv`). Chosen over rounding raw, because shrunk /
    raw recovers the shrinkage weight at any useful precision.
20. **The public repo starts from one squashed commit** (November 11,
    2026). The history before it held the named home tilt, so it stays in
    the private `ismayc/fouls-study-private`, with the working findings and
    a report naming every official beside home tilt (for sharing
    privately). Chosen with: the old repo renamed to `fouls-study-private`
    so the public repo keeps the family name, and the flip to public on
    the release day.
21. **Referee ratios are published against the two crewmates' mean**
    (November 28, 2026, outside review finding FS-1). The model still works
    on the one-third share O / (C / 3), whose crew total C includes the
    official, but the share is not a ratio to the crewmates: it pulls every
    value toward 1 by about a third. Each published ratio, shrunk value,
    and interval endpoint is mapped by `lib.to_crewmates` (2s / (3 - s),
    monotone, 1 to 1), so the raw value is exactly O over the crewmates'
    mean; spreads are scaled by its slope at 1 (1.5, delta method).
    Chosen over relabeling the share ("share of the crew's calls against an
    equal third"), because the text promised a crewmate comparison.
    Rankings and exclusion counts do not change. Year-to-year correlations
    use the share, which stays finite when a season's crewmates call none
    of a rare foul.
22. **Year-to-year correlations carry cluster-bootstrap intervals**
    (November 28, 2026, review finding FS-6), resampling teams or
    officials, since one team's or official's consecutive pairs overlap.
    The intervals are wider than the Fisher intervals they replace.
23. **The home-tilt chance benchmark is stated on unshrunk intervals**
    (November 28, 2026, review finding FS-2). About 5% of unshrunk
    intervals exclude zero by chance; shrunk intervals do so far less
    often (a simulation of the null through the study's own procedure gave
    a mean of about 0.01 of 89), so the old "13 of 89 against about 4" mixed
    two scales.

## Data checks

Run by `run_checks.sh`; results as of November 10, 2026.

- **Play-by-play fouls against LeagueGameLog PF.** With the technical class
  removed (`lib.TECHNICAL`), every one of the 60 league-seasons is within
  0.83% of PF (worst WNBA 1999, -0.83%; NBA worst 1997-98, -0.39%), and
  88.7% (WNBA 1999) to 100% (WNBA 2021) of team-games match exactly
  (`output/validation.csv`). Flopping is in the class: removing it raised
  the NBA 2024-25 exact team-game match from 98.7% to 99.4%. Team-seasons:
  4 of 1,272 are more than 1% from PF, worst WNBA 1999 Detroit (-2.3%).
- **Possessions.** The pbpstats archive repeats possession rows; the study
  drops duplicates on game, period, start, end, and opponent, as
  kills-study does. Without that, rates per 100 came out at about half
  their true size (10.6 committed fouls per 100 NBA possessions instead of
  21.8). Every OPPONENT abbreviation matches one of the game's two teams;
  12 ok games have no archive possessions.
- **Label checks.** Shooting and Personal labels agree with the
  description text ("S.FOUL", "P.FOUL") in every season sampled, so the NBA
  1999-00 near tie (Personal 22,851, Shooting 22,697) and the WNBA's
  Personal-to-Shooting change in 2006 are in the feed, not in this code.
- **Officials (part 3).** Every `lib.REF_FAMILIES` family names an official
  in 99% or more of rows, 2015-16 to 2025-26 (`output/ref_naming.csv`).
  Three officials are named in 13,149 of 13,177 games. "J.Goble" works two
  games on one date on 205 dates and 87 to 127 games a season (median
  official 44 to 60); no other name has a same-date clash. On November 11,
  2026 the NBA officials list of every one of its 1,159 games named
  exactly three officials and exactly one Goble, so every game split
  (John Goble 613 crew games, Jacyn Goble 545); after the split no name
  has a same-date clash, and in all 1,159 games the list includes every
  official the descriptions name. The most calls
  by one unambiguous official in a season is 1,161, under the 2,000 stop
  line (`output/ref_validation.csv`). Dispersion of per-game counts around
  one third of the crew's calls is 0.98 to 1.05 for rate measures and 1.34
  for home tilt (`output/ref_summary.csv`).
- **R against Python.** `R/fouls.R` reclassifies every call and reads every
  official from the shared events, and rebuilds all 14 tables;
  `python/04_reconcile.py` finds 643,517 cells equal within 1e-9 (as of
  November 29, 2026, after the home-tilt columns were dropped).

## Second review fixes (December 25, 2026)

An outside review and a verifier checked the published study. Each finding
was checked against `output/` before any edit.

1. **R and Python "agree on every cell" (overclaim, fixed).** Confirmed: the
   cluster-bootstrap interval endpoints in `output/summary.csv` and
   `output/ref_summary.csv` differ from their `_r` twins by up to 0.0054,
   inside `BOOT_TOL`, which can change a published endpoint's second
   decimal. The story and the generated README data-checks line
   (`python/06_report.py`) now name that exception, as the README method
   section already did. No method change: the draw count stays at 4,000.
2. **Outside facts without a source (nit, fixed by rewording).** The story
   now says 2022-23 is the first season the feed uses the Transition Take
   label (a fact of the data), not the first season of the NBA's rule.
   "Two brothers" is now "two officials" in the story, the README notes,
   and the generator; the officials lists show two names, not a family tie.
3. **WNBA 2006 rule change not named (nit, not applied).** Naming the shot
   clock and quarter-length changes needs a league source checked and added
   to `DATA_SOURCES.md`; none was checked in this pass, so the paragraph is
   unchanged. It still says the study cannot separate labeling from play.
4. **Team net intervals treat drawn and committed as independent Poisson
   counts (nit, not applied).** The reviewer found the per-game net variance
   at about 0.5 to 0.6 of the Poisson value, so the intervals are wider than
   needed and the count of teams that exclude zero is understated. The README
   states the method correctly. Switching to a per-game standard error is a
   method change and is left for Chester.

### Second review fixes, round 2

A checker reviewed the round 1 fix and found one problem: decision 18 still
described the two J.Goble officials as relatives, which no committed source
supports and which item 2 above had removed elsewhere. Decision 18 now says
"both officials", and the matching comments in `python/lib.py` and
`tests/python/test_lib.py` say the same. No number, output, or story text
changed. Items 3 and 4 above are still open for Chester.
