# Fouls study

Which fouls and violations do officials call most, and has that changed?
This study counts every foul and violation in the NBA play-by-play from
1996-97 and the WNBA's from 1997, ranks them by season, measures fouls
committed and drawn by each team, and, for the NBA seasons whose
play-by-play names the calling official (2015-16 on), compares each referee
with the crewmates who worked the same games.

Design, decisions, and data checks: `docs/design.md`. Data sources and
licenses: `DATA_SOURCES.md`. Family page: https://ismayc.github.io/fouls-study/

<!-- terms -->
> **Terms used in this analysis.** Dotted-underlined terms anywhere below repeat these definitions on hover ([full glossary](https://github.com/ismayc/basketball-data-science/blob/main/docs/glossary.md)).
>
> - **empirical Bayes**: Estimate the spread of true skill across the league from the data, then pull each individual's noisy estimate toward the league mean in proportion to its noise.
> - **shrinkage weight**: The fraction of an observed number that survives empirical-Bayes regression: 1 means fully trusted, 0 means replaced by the league mean.
<!-- /terms -->

## Method

- **Games:** regular season, NBA 1996-97 to 2025-26 and WNBA 1997 to 2026,
  every game whose play-by-play final matches LeagueGameLog.
- **Calls:** every Foul and Violation row, plus the rule violations the feed
  records as turnovers (traveling, shot clock, offensive three seconds,
  backcourt, and so on). Bad passes, lost balls, and balls out of bounds are
  not calls. Offensive-foul turnovers repeat a foul row and are not counted
  twice.
- **Families:** labels the feed renamed are merged (Offensive Charge into
  Offensive; Shooting Block and Personal Block, used only from 2010-11 to
  2017-18, into Shooting and Personal). The raw labels are in
  `output/season_labels.csv`.
- **Uncertainty:** per-game rates carry exact 95% Poisson intervals; a team's
  net (drawn minus committed per game) carries a normal 95% interval that
  treats the two counts as independent Poisson counts; year-to-year
  correlations carry percentile intervals from a cluster bootstrap that
  resamples teams or officials, since one team's or official's consecutive
  pairs overlap. Python and R draw different random numbers, so the
  correlations agree exactly and the bootstrap interval endpoints agree
  within a stated tolerance (`BOOT_TOL` in `python/04_reconcile.py`).
- **Referees (part 3):** the calling official is the name at the end of an
  NBA foul description (2015-16 on). A game's crew is the three officials its
  fouls name. In each game, each official's expected share of the crew's
  calls is one third; the model works on an official's calls over that
  expectation, summed over their games. Because the crew total includes the
  official's own calls, that share is not a ratio to the crewmates, so each
  published ratio is converted to the official's calls over the mean of the
  two crewmates' calls in the same games (`lib.to_crewmates`), and each
  spread is scaled by the slope of that conversion at the crewmate average.
  Ratios are shrunk toward 1 by
  normal-normal <abbr title="Estimate the spread of true skill across the league from the data, then pull each individual's noisy estimate toward the league mean in proportion to its noise.">empirical Bayes</abbr> (between-official variance by the
  DerSimonian-Laird moment estimator), with sampling variance from a
  binomial one-third share inflated by the measured overdispersion. Only
  foul families that name an official in 99% or more of rows are used;
  violations and technicals with no named official are not.

## Limits

- Labels are the official scorer's. A rank change can be a change in
  labeling, not in officiating: the WNBA's Personal-to-Shooting switch in
  2006 and the NBA's 1999-00 near tie are as the feed records them
  (each label matches its description text), not checked against video.
- "Drawn" is a team measure: the play-by-play names the player who fouled,
  not the player fouled.
- Per-100-possession rates in `output/team_seasons.csv` cover only the
  seasons the pbpstats archive holds (NBA 2000-01 to 2024-25, WNBA 2009 to
  2025).
- Calls with no team or side (mostly coach and bench technicals) count in
  league totals but in no team's.
- Referee positions (lead, trail, slot) and crew-chief roles are not in the
  data. An official who often works one position or role can differ from
  crewmates for that reason alone, and a role held season after season
  would also make the difference carry over, so the referee results
  describe calling patterns relative to crewmates, not a trait, accuracy,
  or bias. For that reason home tilt is published without officials' names.
- The referee ratios compare officials within the same games. They do not
  say how many fouls a whole game has when an official works it; that
  question needs an adjustment for the teams, which this study does not make.
- One name in the play-by-play ("J.Goble") stands for two officials, John
  Goble and Jacyn Goble. Each of its games is assigned to one of the two from
  the NBA's officials list for that game (BoxScoreSummaryV3); a game whose
  list names both or neither stays "J.Goble" and gets no referee row.
  Official names are otherwise the feed's abbreviations; two other officials
  with the same initial and surname would merge (no other name works two
  games on one date).
- With about 90 officials compared, some intervals exclude the crewmate
  average by chance; <abbr title="The fraction of an observed number that survives empirical-Bayes regression: 1 means fully trusted, 0 means replaced by the league mean.">shrinkage</abbr> reduces but does not remove this.

## Results

<!-- gen:results -->
### 1. The most called foul and violation, season by season

**NBA, 1996-97 to 2025-26 (30 seasons).** The most called foul was Shooting from 1996-97 to 1998-99, Personal in 1999-00, and Shooting from 2000-01 to 2025-26. The most called violation was Traveling in 27 and Shot clock in 3 of the 30 seasons. Officials made 54.0 calls per game (both teams, fouls and violations) in 1996-97 and 46.3 in 2025-26.
In 1999-00 the top two were within 1%: Personal 22,851 and Shooting 22,697.

NBA 2025-26, the five most called fouls and violations (per game, both teams, with exact 95% Poisson intervals):

| Class | Rank | Call | Calls | Per game | 95% interval | Share of class |
|---|---|---|---|---|---|---|
| foul | 1 | Shooting | 25,617 | 20.83 | 20.57 to 21.08 | 51.2% |
| foul | 2 | Personal | 14,823 | 12.05 | 11.86 to 12.25 | 29.6% |
| foul | 3 | Offensive | 3,593 | 2.92 | 2.83 to 3.02 | 7.2% |
| foul | 4 | Loose Ball | 3,488 | 2.84 | 2.74 to 2.93 | 7.0% |
| foul | 5 | Personal Take | 798 | 0.65 | 0.60 to 0.70 | 1.6% |
| violation | 1 | Shot clock | 1,654 | 1.34 | 1.28 to 1.41 | 24.2% |
| violation | 2 | Traveling | 1,301 | 1.06 | 1.00 to 1.12 | 19.0% |
| violation | 3 | Kicked ball | 865 | 0.70 | 0.66 to 0.75 | 12.6% |
| violation | 4 | Stepped out of bounds | 805 | 0.65 | 0.61 to 0.70 | 11.8% |
| violation | 5 | Defensive goaltending | 617 | 0.50 | 0.46 to 0.54 | 9.0% |

Shooting fouls were 43.5% of NBA fouls in 1996-97 and 51.2% in 2025-26.
Per game, shooting fouls went from 19.84 to 20.83 (+5%), while their share rose by 18%, so most of the rise in share came from fewer fouls of other kinds.
The largest one-season rise in the shooting share was 46.8% to 51.4% in 2022-23; in that season the Personal Take share fell the most, from 5.8% to 1.7%.

**WNBA, 1997 to 2026 (30 seasons).** The most called foul was Personal from 1997 to 2005 and Shooting from 2006 to 2026. The most called violation was Traveling in 22 and Shot clock in 8 of the 30 seasons. Officials made 45.3 calls per game (both teams, fouls and violations) in 1997 and 45.9 in 2026.

WNBA 2026, the five most called fouls and violations (per game, both teams, with exact 95% Poisson intervals):

| Class | Rank | Call | Calls | Per game | 95% interval | Share of class |
|---|---|---|---|---|---|---|
| foul | 1 | Shooting | 5,703 | 17.28 | 16.84 to 17.74 | 42.8% |
| foul | 2 | Personal | 4,881 | 14.79 | 14.38 to 15.21 | 36.7% |
| foul | 3 | Offensive | 1,224 | 3.71 | 3.50 to 3.92 | 9.2% |
| foul | 4 | Loose Ball | 905 | 2.74 | 2.57 to 2.93 | 6.8% |
| foul | 5 | Technical | 174 | 0.53 | 0.45 to 0.61 | 1.3% |
| violation | 1 | Shot clock | 487 | 1.48 | 1.35 to 1.61 | 26.7% |
| violation | 2 | Traveling | 423 | 1.28 | 1.16 to 1.41 | 23.2% |
| violation | 3 | Kicked ball | 337 | 1.02 | 0.92 to 1.14 | 18.5% |
| violation | 4 | Stepped out of bounds | 132 | 0.40 | 0.33 to 0.47 | 7.2% |
| violation | 5 | Delay of game | 123 | 0.37 | 0.31 to 0.44 | 6.7% |

Shooting fouls were 36.6% of WNBA fouls in 1997 and 42.8% in 2026.
Per game, shooting fouls went from 14.35 to 17.28 (+20%), while their share rose by 17%.
The largest one-season rise in the shooting share was 36.7% to 42.8% in 2006; in that season the Personal share fell the most, from 42.4% to 39.3%.

### 2. Fouls committed and drawn, by team

A team draws a foul when its opponent is charged with one in the same game; the play-by-play does not name the player who drew it. Fouls here are those that count toward the box score's personal fouls (technicals, defensive three seconds, and flopping excluded). Net is drawn minus committed per game.

**NBA 2025-26.** DAL drew the most fouls relative to its own: 21.0 drawn and 18.4 committed per game, net +2.6 (95% interval +1.3 to +4.0). WAS was lowest at -3.5 (-4.8 to -2.1). 13 of 30 teams have a net interval that excludes zero.
Across every pair of consecutive NBA seasons (861 pairs), a team's within-season z-score carries over: r = 0.59 for fouls committed (95% interval 0.52 to 0.65), 0.52 for fouls drawn (0.43 to 0.60), and 0.52 for net (0.45 to 0.58). The intervals resample teams, since a team's consecutive pairs overlap.
Per 100 possessions, over the seasons the pbpstats archive covers, the average NBA team committed 24.2 fouls in 2000-01 and 18.8 in 2024-25, against 22.3 and 18.6 per game; games had more possessions, so the fall per possession is larger.

**WNBA 2026.** WAS drew the most fouls relative to its own: 22.8 drawn and 19.3 committed per game, net +3.5 (95% interval +1.5 to +5.4). PDX was lowest at -3.3 (-5.2 to -1.4). 8 of 15 teams have a net interval that excludes zero.
Across every pair of consecutive WNBA seasons (359 pairs), a team's within-season z-score carries over: r = 0.55 for fouls committed (95% interval 0.43 to 0.65), 0.51 for fouls drawn (0.40 to 0.57), and 0.43 for net (0.31 to 0.54). The intervals resample teams, since a team's consecutive pairs overlap.
Per 100 possessions, over the seasons the pbpstats archive covers, the average WNBA team committed 25.3 fouls in 2009 and 22.3 in 2025, against 19.9 and 17.4 per game.

### 3. Calls by referee

NBA 2015-16 to 2025-26, the only seasons whose play-by-play names the calling official. Each official is compared with the two crewmates who worked the same games, so the teams, the score, and the pace of each game are the same for all three. Values are shrunk toward the crewmate average (<abbr title="Estimate the spread of true skill across the league from the data, then pull each individual's noisy estimate toward the league mean in proportion to its noise.">empirical Bayes</abbr>) and carry 95% intervals.

13,149 of 13,177 games have a three-official crew in the play-by-play. The play-by-play writes two officials, John Goble and Jacyn Goble, as "J.Goble"; the NBA's officials list for each of its games says which one worked it, which splits all 1,159 games ("J.Goble (John)" and "J.Goble (Jacyn)" below). 112 officials in all.
As a check on crews read from the descriptions: in all 1,159 of these games, the NBA list includes every official the descriptions name.

How much officials differ (2015-16 to 2025-26 pooled), each official's fouls against the mean of the two crewmates in the same games, with how well one season predicts the next (officials with 20 or more games in both; intervals resample officials, since an official's consecutive pairs overlap):

| Calls | Spread between officials, against crewmates (sd) | Year-to-year r | 95% interval |
|---|---|---|---|
| all fouls | 9.8% | 0.70 | 0.63 to 0.75 |
| shooting fouls | 8.0% | 0.50 | 0.43 to 0.57 |
| personal fouls | 14.9% | 0.69 | 0.61 to 0.75 |
| offensive fouls | 20.5% | 0.59 | 0.49 to 0.67 |
| loose-ball fouls | 26.6% | 0.65 | 0.56 to 0.71 |
| take fouls | 9.6% | 0.20 | 0.11 to 0.28 |
| defensive three seconds | 55.9% | 0.58 | 0.48 to 0.66 |
| technical fouls | 39.2% | 0.53 | 0.43 to 0.61 |

Among officials with 100 or more crew games, the highest shrunk value is S.Foster's: 1.225 times the average of the two crewmates in the same games (95% interval 1.195 to 1.256, 619 games), about 2.9 more fouls a game (2.5 to 3.3) than the crewmates' average of 12.9. The next, S.Wright at 1.220 (1.190 to 1.250), is inside that interval, so the order of the two is not established. The lowest is B.Adair's: 0.779 (0.749 to 0.810, 362 games), about 3.1 fewer fouls a game (2.7 to 3.5) than the crewmates' average of 14.0. The next, S.Jelks at 0.782 (0.737 to 0.829), is inside that interval, so the order of the two is not established. These compare officials within the same games; they do not say how many fouls a whole game has when an official works it.

**Home tilt.** The home team's share of an official's fouls, minus the home share of the crewmates' fouls in the same games: above zero, the official calls a larger share of fouls on the home team than the crewmates do. Officials differ by 1.3 percentage points (sd), and the tilt carries over from one season to the next (r = 0.29, 0.15 to 0.41). Before <abbr title="The fraction of an observed number that survives empirical-Bayes regression: 1 means fully trusted, 0 means replaced by the league mean.">shrinkage</abbr>, 21 of 89 officials with 100 or more games have an interval that excludes zero; if no official had a tilt, about 4 would by chance. After <abbr title="The fraction of an observed number that survives empirical-Bayes regression: 1 means fully trusted, 0 means replaced by the league mean.">shrinkage</abbr>, 13 do (<abbr title="The fraction of an observed number that survives empirical-Bayes regression: 1 means fully trusted, 0 means replaced by the league mean.">shrinkage</abbr> pulls intervals toward zero, so a chance exclusion is rarer than one in 20). The largest shrunk values are +3.5 points and -4.1, and both of their shrunk intervals exclude zero. Home tilt is published without officials' names (`output/ref_home_tilt.csv`): it is relative to crewmates, positions on the floor are not in the data, and any one interval that excludes zero can be chance, so it is not a measure of any official's bias. The table gives each official's rank, shrunk value, and whether each interval excludes zero, but no unshrunk value or interval endpoints: an interval's width and the amount of <abbr title="The fraction of an observed number that survives empirical-Bayes regression: 1 means fully trusted, 0 means replaced by the league mean.">shrinkage</abbr> depend on how many fouls the official calls, which `output/ref_careers.csv` publishes by name, so they would match the rows to names.

### Data checks

Every league-season's play-by-play fouls are within 0.83% of LeagueGameLog personal fouls (worst: WNBA 1999); the study's stop line is 2%. Games: 41,961, all with a final score that matches LeagueGameLog. Calls with no team (mostly coach and bench technicals): 6,289. R and Python agree on every output cell within 1e-9, except the cluster-bootstrap interval endpoints, which agree within a stated tolerance (`BOOT_TOL` in `python/04_reconcile.py`) because the two languages draw different random numbers; an endpoint's second decimal can differ between them.
<!-- /gen:results -->
