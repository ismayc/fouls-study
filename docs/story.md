# Which fouls do officials call most, and who calls them?

Every foul and violation in the play-by-play of 35,492 NBA games from
1996-97 to 2025-26 and 6,469 WNBA games from 1997 to 2026, counted three
ways: which call led each season, which teams draw more fouls than they
commit, and, for the NBA seasons whose play-by-play names the official who
made each call, how officials working the same games differ. The shooting
foul has led the NBA every season since 2000-01, the shot clock violation
is overtaking traveling, and officials differ from their crewmates in how
many fouls they call, in ways that carry over from one season to the next
and may reflect a role or a position on the floor that the data do not
record.

<div class="tiles">
<div class="tile"><div class="label">Most called NBA foul</div>
<div class="value">51.2%</div>
<div class="sub">Shooting fouls' share of NBA fouls in 2025-26, up from 43.5% in 1996-97. The most called foul every season since 2000-01.</div></div>
<div class="tile"><div class="label">Newest violation leader</div>
<div class="value">Shot clock</div>
<div class="sub">The NBA's most called violation in 2021-22, 2024-25, and 2025-26, after traveling led every season through 2020-21.</div></div>
<div class="tile"><div class="label">Officials differ</div>
<div class="value">9.8%</div>
<div class="sub">The spread (sd) between NBA officials in fouls called, each against the average of the two crewmates in the same games. One season predicts the next at r = 0.70.</div></div>
<div class="tile"><div class="label">Home tilt</div>
<div class="value">1.3</div>
<div class="sub">Percentage points (sd) between officials in the home team's share of their fouls, published without names.</div></div>
</div>

<div class="eyebrow beat">The count</div>

## What counts as a call

A call here is every Foul and Violation row in the league's play-by-play,
plus the rule violations the feed records as turnovers: traveling, shot
clock, offensive three seconds, backcourt, and the rest. Bad passes, lost
balls, and balls out of bounds are not calls, and an offensive foul that
also shows up as a turnover counts once. Labels the feed renamed over the
years are merged (an "Offensive Charge" is an offensive foul), so a new
label does not look like a new behavior.

Each season's fouls match the box score's personal fouls to within 0.83%,
once technicals and the other fouls the box score leaves out are removed.
Every table was computed in Python and again in R, and the two agree on
every cell except the endpoints of the bootstrap intervals, which can
differ in the second decimal because the two languages draw different
random numbers.

<div class="eyebrow beat">Season by season</div>

## The shooting foul took over, and the shot clock is catching traveling

The NBA's most called foul was the shooting foul from 1996-97 to 1998-99.
In 1999-00 the personal foul edged it, 22,851 to 22,697, and the shooting
foul has led every season since. Its share of all fouls went from 43.5% in
1996-97 to 51.2% in 2025-26, while officials made fewer calls overall:
54.0 a game (both teams, fouls and violations) in 1996-97 and 46.3 in
2025-26.

The shooting foul took over mostly because other fouls fell, not because
officials called many more shooting fouls: 19.84 a game in 1996-97 and
20.83 in 2025-26. The largest one-season rise in its share, from 46.8% to
51.4%, came in 2022-23, the first season the feed uses the Transition
Take label. Take fouls (the Personal Take and Transition Take labels
together) fell from 2.3 to 0.9 a game, but shooting fouls also rose,
from 18.9 to 21.2 a game, and that rise accounts for more of the jump than
the fall in take fouls does.

{{fig:fig1_foul_mix_nba_py|Each foul type's share of NBA fouls by season. The shooting foul rises from under half to over half of all fouls; the personal foul passes it only in 1999-00.}}

Traveling was the most called NBA violation every season through 2020-21.
The shot clock violation has led in three of the five seasons since,
including the last two.

In the WNBA the personal foul led from 1997 to 2005 and the shooting foul
from 2006 on. That switch happened in one step: the shooting foul's share
went from 36.7% in 2005 to 42.8% in 2006 and has stayed between 40.1% and
45.2% since. A jump that size may be a change in labeling, but the game
also changed in 2006: shot clock violations rose from 0.70 to 1.75 a game,
and shooting fouls rose by 2.4 a game while personal fouls fell by only
1.3. The study cannot separate the two. Each label matches its description
text in the feed, but the study cannot check them against video. The shot clock
violation has led the WNBA's violations in every season since 2024.

{{fig:fig2_foul_mix_wnba_py|Each foul type's share of WNBA fouls by season. The shooting and personal fouls trade places in 2006 in a single step.}}

<div class="eyebrow beat">Teams</div>

## Drawing fouls carries over

The play-by-play names the player who fouled, not the player who was
fouled, so "drawn" here is a team measure: the fouls a team's opponents
were charged with in the same games. Net is drawn minus committed per game,
counting only the fouls the box score counts.

In 2025-26, Dallas drew 21.0 fouls a game and committed 18.4, a net of
+2.6 (95% interval +1.3 to +4.0), the NBA's best. Washington was the
lowest at -3.5 (-4.8 to -2.1). A team's standing carries over: across 861
pairs of consecutive NBA team-seasons, net correlates at r = 0.52 (0.45 to
0.58) from one season to the next, and at 0.43 (0.31 to 0.54) in the WNBA.
The intervals resample teams, since one team's consecutive pairs overlap.

{{fig:fig3_team_fouls_py|Fouls drawn against fouls committed per game, NBA 2025-26. Teams above the diagonal draw more than they commit.}}

<div class="eyebrow beat">Officials</div>

## Officials in the same games call different amounts

From 2015-16 on, each NBA foul description ends with the name of the
official who made the call. That makes a comparison within the same games possible: in each
game, the three officials see the same teams, the same score, and the same
pace, so each official's fouls can be set against the average of the two
crewmates' fouls in the same games. An official who called exactly as many
fouls as the crewmates' average would score 1. Each official's ratio is
shrunk toward that crewmate average
by an amount that depends on how many games stand behind it, and it carries
a 95% interval. The crews come from the names themselves: 13,149 of 13,177
games name exactly three officials. One name, "J.Goble," stands for two
officials, John and Jacyn Goble; the NBA's officials list
for each of its 1,159 games says which one worked it.

How much officials differ against their crewmates, and how well one season
predicts the next (the intervals resample officials, since one official's
consecutive pairs overlap):

| Calls | Spread between officials, against crewmates (sd) | Year-to-year r | 95% interval |
|---|---|---|---|
| all fouls | 9.8% | 0.70 | 0.63 to 0.75 |
| shooting fouls | 8.0% | 0.50 | 0.43 to 0.57 |
| personal fouls | 14.9% | 0.69 | 0.61 to 0.75 |
| offensive fouls | 20.5% | 0.59 | 0.49 to 0.67 |
| take fouls | 9.6% | 0.20 | 0.11 to 0.28 |
| defensive three seconds | 55.9% | 0.58 | 0.48 to 0.66 |
| technical fouls | 39.2% | 0.53 | 0.43 to 0.61 |

The officials who call more fouls than their crewmates one season mostly
do so the next. That can be a habit of the official, or a role held season
after season, such as crew chief or a usual position on the floor, which
the play-by-play does not record. The spread is widest on defensive three
seconds and technicals and narrowest on shooting fouls. Take fouls carry
over only weakly.

Among officials with 100 or more crew games, the highest shrunk ratio is
S.Foster's, 1.225 times the crewmates' average (1.195 to 1.256, 619
games), or about 2.9 more fouls a game than the crewmates' 12.9. S.Wright
is next at 1.220 (1.190 to 1.250), inside that interval, so the data do
not say which of the two calls more. The lowest is B.Adair's, 0.779 (0.749
to 0.810, 362 games), or about 3.1 fewer a game than the crewmates' 14.0,
and S.Jelks is next at 0.782 (0.737 to 0.829), again inside it. These
compare officials within the same games; they do not say how many fouls a
whole game has when one official works it.

{{fig:fig4_ref_total_py|Every official with 100 or more crew games: fouls called per crewmate average, shrunk, with 95% intervals, the three highest (orange) and three lowest (green) marked and named in the legend.}}

<div class="eyebrow beat">Home tilt</div>

## A small home tilt, without names

The same comparison asks whether an official calls a larger share of fouls
on the home team than the crewmates in the same games. Officials differ by
1.3 percentage points (sd), and the tilt carries over only weakly from one
season to the next (r = 0.29, 0.15 to 0.41). Among the 89 officials with
100 or more games, 21 have an unshrunk interval that excludes zero, where
about 4 would by chance if no official had a tilt. After shrinkage toward
zero, 13 intervals still exclude it. The largest shrunk values are +3.5
points and -4.1, and both of their shrunk intervals exclude zero.

{{fig:fig5_ref_home_py|Every official with 100 or more crew games: the home team's share of the official's fouls minus the crewmates', shrunk. Orange marks a shrunk interval that excludes zero. Intervals and names are not shown.}}

This measure is published without officials' names. It reads as bias, and
the data cannot show bias: the play-by-play does not record where each
official stands on the floor (lead, trail, or slot) or who is the crew
chief, and an official who often works one position can differ from
crewmates for that reason alone. Any one interval that excludes zero can
also be chance. The intervals themselves and the unshrunk values are not
published either: how wide an interval is, and how far shrinkage moves a
value, depend on how many fouls the official calls, and the foul counts
above are published by name, so those widths would match the anonymous
rows to names.

<div class="eyebrow beat">Limits</div>

## What this does not show

The labels are the official scorer's, so a change in a ranking can be a
change in labeling, as the WNBA's 2006 switch may be. "Drawn" is a
team measure, since the play-by-play does not name the player who drew a
foul. Calls with no team, mostly coach and bench technicals, count in
league totals but in no team's. The referee results describe calling
patterns relative to crewmates, not accuracy and not bias, and they use
only the foul types that name an official in nearly every row, so
violations and some technicals are left out. Official names are the feed's
abbreviations; two officials with the same initial and surname would merge,
and no name other than "J.Goble" works two games on one date.
