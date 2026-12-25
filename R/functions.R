# The R twins of python/lib.py, written from its docstrings. tests/R pins
# them to the same fixtures as tests/python.

suppressPackageStartupMessages(library(dplyr))

YEARS <- list(nba = 1996:2025, wnba = 1997:2026)
POSS_YEARS <- list(nba = 2000:2024, wnba = 2009:2025)
Z <- 1.959963984540054

TECHNICAL <- c(
  "Technical", "Double Technical", "Delay Technical", "Hanging Technical",
  "Taunting Technical", "Non-Unsportsmanlike Technical", "Excess Timeout Technical",
  "Too Many Players Technical", "Defense 3 Second", "Bench", "Indirect Technical",
  "Flopping"
)

TURNOVER_CALLS <- c(
  "Traveling" = "Traveling",
  "3 Second Violation" = "Offensive 3 seconds",
  "Shot Clock Turnover" = "Shot clock",
  "Backcourt Turnover" = "Backcourt",
  "Offensive Goaltending" = "Offensive goaltending",
  "Discontinue Dribble" = "Discontinued dribble",
  "Double Dribble" = "Double dribble",
  "Palming Turnover" = "Palming",
  "5 Second Violation" = "5 seconds",
  "5 Second Inbound Turnover" = "5 seconds",
  "8 Second Violation" = "8 seconds",
  "10 Second Violaton" = "10 seconds",
  "Step Out of Bounds Turnover" = "Stepped out of bounds",
  "Player Out of Bounds Violation Turnover" = "Stepped out of bounds",
  "Inbound Turnover" = "Inbound",
  "Lane Violation" = "Lane (turnover)",
  "Kicked Ball Violation" = "Kicked ball (turnover)",
  "Jump Ball Violation" = "Jump ball (turnover)",
  "Illegal Assist Turnover" = "Illegal assist",
  "Basket from Below Turnover" = "Basket from below",
  "Punched Ball Turnover" = "Punched ball",
  "Swinging Elbows Turnover" = "Swinging elbows",
  "Isolation Violation" = "Isolation",
  "Opposite Basket Turnover" = "Opposite basket",
  "Too Many Players Turnover" = "Too many players",
  "Excess Timeout Turnover" = "Excess timeout"
)

FAMILY_MAP <- tibble::tribble(
  ~actionType, ~subType, ~mapped,
  "Foul", "Offensive Charge", "Offensive",
  "Foul", "Shooting Block", "Shooting",
  "Foul", "Personal Block", "Personal",
  "Violation", "Kicked Ball", "Kicked ball",
  "Violation", "Lane", "Lane",
  "Violation", "Double Lane", "Double lane",
  "Violation", "Jump Ball", "Jump ball",
  "Violation", "Delay Of Game", "Delay of game",
  "Violation", "Defensive Goaltending", "Defensive goaltending"
)

season_label <- function(league, year) {
  if (league == "nba") sprintf("%d-%02d", year, (year + 1) %% 100) else as.character(year)
}

classify <- function(ev) {
  tov <- tibble::tibble(actionType = "Turnover", subType = names(TURNOVER_CALLS),
                        mapped_t = unname(TURNOVER_CALLS))
  ev |>
    left_join(FAMILY_MAP, by = c("actionType", "subType")) |>
    left_join(tov, by = c("actionType", "subType")) |>
    mutate(
      kind = case_when(actionType == "Foul" ~ "foul",
                       actionType == "Violation" ~ "violation",
                       actionType == "Turnover" & !is.na(mapped_t) ~ "turnover",
                       TRUE ~ NA_character_),
      family = case_when(kind == "turnover" ~ mapped_t,
                         is.na(kind) ~ NA_character_,
                         !is.na(mapped) ~ mapped,
                         subType == "" ~ "Unlabeled",
                         TRUE ~ subType),
      pf = actionType == "Foul" & !(subType %in% TECHNICAL),
      team = case_when(teamId > 0 ~ teamId,
                       personId == home_id ~ home_id,
                       personId == away_id ~ away_id,
                       location == "h" ~ home_id,
                       location == "v" ~ away_id,
                       TRUE ~ NA_real_),
      opp = case_when(team == home_id ~ away_id,
                      team == away_id ~ home_id,
                      TRUE ~ NA_real_)
    ) |>
    select(-mapped, -mapped_t)
}

possession_counts <- function(raw, ok) {
  raw |>
    transmute(gameId = gsub(" ", "0", sprintf("%010s", GAMEID)), opp = OPPONENT) |>
    inner_join(ok |> select(gameId, home_id, away_id, abbr_h, abbr_a), by = "gameId") |>
    mutate(team = case_when(opp == abbr_h ~ away_id, opp == abbr_a ~ home_id,
                            TRUE ~ NA_real_)) |>
    count(gameId, team, name = "poss")
}

garwood <- function(k, exposure) {
  lo <- ifelse(k == 0, 0, qchisq(0.025, 2 * k) / 2)
  hi <- qchisq(0.975, 2 * (k + 1)) / 2
  cbind(lo = lo / exposure, hi = hi / exposure)
}

net_interval <- function(drawn, committed, exposure) {
  est <- (drawn - committed) / exposure
  se <- sqrt(drawn + committed) / exposure
  cbind(est = est, lo = est - Z * se, hi = est + Z * se)
}


# ---- Referees (part 3) ----
REF_YEARS <- 2015:2025
OFFICIAL_RX <- "\\(([A-Z][A-Za-z]*\\.\\s?[A-Za-z][A-Za-z'\\- ]*?)\\)\\s*$"
OFFICIAL_ALIASES <- c("J.VanDuyne" = "J.Van Duyne")
AMBIGUOUS <- c("J.Goble")
OFFICIALS_DIR <- file.path("data", "officials")

# The one name in a game's full-name list that an abbreviation stands for,
# as "J.Goble (John)": same surname, same first initial; NA unless exactly one.
split_official <- function(abbrev, names) {
  parts <- strsplit(abbrev, ".", fixed = TRUE)[[1]]
  initial <- parts[1]; surname <- paste(parts[-1], collapse = ".")
  last <- vapply(strsplit(names, " ", fixed = TRUE), function(v) v[length(v)], character(1))
  hits <- names[last == surname & startsWith(names, initial)]
  if (length(hits) == 1) paste0(abbrev, " (", strsplit(hits, " ", fixed = TRUE)[[1]][1], ")")
  else NA_character_
}

# gameId, split, and names ("; "-joined NBA list) per game, from OFFICIALS_DIR.
read_splits <- function(game_ids) {
  game_ids <- sort(unique(game_ids))
  rows <- lapply(game_ids, function(g) {
    f <- file.path(OFFICIALS_DIR, paste0(g, ".json"))
    if (!file.exists(f)) stop(f, " missing: run python/08_harvest_officials.py")
    o <- jsonlite::fromJSON(f, simplifyVector = FALSE)
    nm <- vapply(o, function(x) x$name, character(1))
    tibble::tibble(gameId = g, split = split_official(AMBIGUOUS[1], nm),
                   names = paste(nm, collapse = "; "))
  })
  dplyr::bind_rows(rows)
}
REF_FAMILIES <- c(
  "Shooting", "Personal", "Offensive", "Loose Ball", "Personal Take", "Technical",
  "Defense 3 Second", "Flagrant Type 1", "Away From Play", "Transition Take", "Clear Path",
  "Double Personal", "Inbound", "Flagrant Type 2", "Flopping", "Hanging Technical",
  "Non-Unsportsmanlike Technical", "Taunting Technical", "Punching"
)
CONDUCT_TECHNICAL <- c("Technical", "Hanging Technical", "Taunting Technical",
                       "Non-Unsportsmanlike Technical", "Flopping")
REF_MEASURES <- list(
  total = NULL, Shooting = "Shooting", Personal = "Personal", Offensive = "Offensive",
  `Loose Ball` = "Loose Ball", `Personal Take` = "Personal Take",
  `Defense 3 Second` = "Defense 3 Second", technical = CONDUCT_TECHNICAL
)

official <- function(desc) {
  m <- regmatches(desc, regexec(OFFICIAL_RX, desc, perl = TRUE))
  out <- vapply(m, function(v) if (length(v) >= 2) v[2] else NA_character_, character(1))
  hit <- !is.na(out) & out %in% names(OFFICIAL_ALIASES)
  out[hit] <- unname(OFFICIAL_ALIASES[out[hit]])
  out
}

eb_shrink <- function(est, var, center) {
  w <- 1 / var
  q <- sum(w * (est - center)^2)
  tau2 <- max(0, (q - length(est)) / sum(w))
  b <- ifelse(tau2 + var > 0, tau2 / (tau2 + var), 0)
  s <- center + b * (est - center)
  sd <- sqrt(b * var)
  list(tau2 = tau2, shrunk = s, lo = s - Z * sd, hi = s + Z * sd)
}

# Calls over a one-third share of the crew's calls (crew total includes the
# official) -> calls over the mean of the two crewmates' calls: 2 s / (3 - s).
# Monotone with 1 -> 1, so shrunk values and interval endpoints map too
# (review finding FS-1, November 28, 2026).
to_crewmates <- function(share_ratio) 2 * share_ratio / (3 - share_ratio)

# Derivative of to_crewmates at 1: a share-scale sd is this much wider on the
# crewmate scale (delta method).
SPREAD_SCALE <- 1.5

BOOT_DRAWS <- 4000
BOOT_SEED <- 20261128

# 95% percentile interval for cor(x, y), resampling clusters (a team or an
# official) with replacement and weighting each pair by its cluster's draw
# count. Same procedure as python/lib.py cluster_boot_cor; R's draws differ
# from numpy's, so the endpoints reconcile within a stated tolerance.
cluster_boot_cor <- function(x, y, cluster, draws = BOOT_DRAWS, seed = BOOT_SEED) {
  ids <- match(cluster, sort(unique(cluster)))
  k <- max(ids)
  set.seed(seed)
  r <- vapply(seq_len(draws), function(d) {
    w <- tabulate(sample.int(k, k, replace = TRUE), nbins = k)[ids]
    cov.wt(cbind(x, y), wt = w / sum(w), cor = TRUE)$cor[1, 2]
  }, numeric(1))
  unname(quantile(r, c(0.025, 0.975), type = 7))
}
