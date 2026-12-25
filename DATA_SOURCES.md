# Data sources

One row per dataset. A dataset is not used until its **License** cell is filled
from the source's own page (quote it), or marked "unverified" with the reason.
Raw play-by-play and possession rows stay local (`../.pbp-archive/` and
`data/` are outside git); this repo publishes only season, team-season, and
official-level aggregates.

| Dataset | URL | License (quoted) | Commercial use | Redistribution | Retrieved | Local file |
|---|---|---|---|---|---|---|
| `PlayByPlayV3` archives, NBA 1996-97 to 2024-25 and WNBA 1997 to 2025 regular season (`nbastatsv3_*`, `wnba_nbastatsv3_*`), through the shared layer | https://github.com/shufinskiy/nba_data | Repository: "Apache License 2.0" (GitHub license metadata). The events are stats.nba.com play-by-play, so NBA.com terms govern the data: unverified | no (personal research) | no: kept in `../.pbp-archive/`, outside git | October 19, 2026 (shared layer) | `../.pbp-archive/events/*_rs.parquet` |
| PlayByPlayV3 for NBA 2025-26 and WNBA 2026, from the stats API through the shared layer's cache | https://stats.nba.com/stats/playbyplayv3 | unverified: NBA.com terms of use | no | no | November 2026 | `../.pbp-archive/events/*_rs.parquet` |
| pbpstats possession archives, NBA 2000-01 to 2024-25 and WNBA 2009 to 2025 (possession counts for per-100 rates) | https://github.com/shufinskiy/nba_data | as the first row | no | no | October 19, 2026 | `../.pbp-archive/raw/*pbpstats*.tar.xz` |
| BoxScoreSummaryV3 officials lists (full name, person ID, jersey) for the 1,159 NBA regular-season games, 2015-16 to 2025-26, whose play-by-play names "J.Goble" | https://stats.nba.com/stats/boxscoresummaryv3 (through `nba_api`, `python/08_harvest_officials.py`) | unverified: NBA.com terms of use | no | no: raw lists in `data/officials/`, gitignored; only official-level aggregates are published | November 11, 2026 | `data/officials/<GAME_ID>.json` |
| LeagueGameLog team-game finals and `PF` (the foul-count check) | https://stats.nba.com/stats/leaguegamelog (harvested by playoff-series-study) | unverified: NBA.com terms of use | no | no | October 2026 | `../playoff-series-study/data/raw/gamelogs/*_rs.csv` |

## Notes

- Coverage, checked by `python/01_calls.py --check` on November 10, 2026:
  NBA 2025-26 has 1,230 games with a matching final (fouls 0.06% from PF),
  WNBA 2026 has 330 (0.01% from PF). Possession counts cover NBA 2000-01 to
  2024-25 and WNBA 2009 to 2025; `output/validation.csv` lists each season.
- Official names appear in NBA foul descriptions from 2015-16 on only
  (checked November 10, 2026 on the shared layer).
