# The whole fouls pipeline in R, written from the docstrings of python/lib.py,
# 01_calls.py, 02_seasons.py, and 03_teams.py. It reads the shared prepared
# events, the finals checks, LeagueGameLog, and the pbpstats possession rows
# (data/raw_possessions/, written by 01_calls.py), classifies every call
# itself, and writes an _r twin of every committed output.
# python/04_reconcile.py compares them cell by cell.
#
# Run from the repo root:  Rscript R/fouls.R

suppressPackageStartupMessages({
  library(dplyr)
  library(readr)
  library(tidyr)
})
source("R/functions.R")

ARCHIVE <- Sys.getenv("PBP_ARCHIVE", "../.pbp-archive")
GAMELOGS <- "../playoff-series-study/data/raw/gamelogs"
OUT <- "output"
ROUTINE <- c("Shooting", "Personal")
N_LEAD <- 10

read_finals <- function(league, year) {
  read_csv(file.path(ARCHIVE, "events", sprintf("%s_%d_rs_finals.csv", league, year)),
           col_types = cols(gameId = col_character(), abbr_h = col_character(),
                            abbr_a = col_character(), status = col_character(),
                            game_date = col_character(), .default = col_double()),
           progress = FALSE)
}

read_gamelog <- function(league, year) {
  end <- if (league == "nba") year + 1 else year
  read_csv(file.path(GAMELOGS, sprintf("%s_%d_rs.csv", league, end)),
           col_types = cols(.default = col_character()), progress = FALSE)
}

mode_first <- function(x) {
  t <- table(x)
  sort(names(t)[t == max(t)], method = "radix")[1]
}

one_season <- function(league, year) {
  fin <- read_finals(league, year)
  ok <- fin |> filter(status == "ok")
  ev <- nanoparquet::read_parquet(
    file.path(ARCHIVE, "events", sprintf("%s_%d_rs.parquet", league, year)),
    col_select = c("gameId", "actionNumber", "teamId", "personId", "location",
                   "actionType", "subType", "description", "home_id", "away_id")) |>
    as_tibble() |>
    mutate(across(c(teamId, personId, home_id, away_id), as.numeric)) |>
    filter(actionType %in% c("Foul", "Violation", "Turnover"), gameId %in% ok$gameId)
  d <- classify(ev)
  calls <- d |> filter(!is.na(kind))
  # The official is read only where part 3 uses it: NBA fouls, 2015-16 on.
  calls$official <- NA_character_
  if (league == "nba" && year %in% REF_YEARS) {
    i <- which(calls$kind == "foul")
    calls$official[i] <- official(calls$description[i])
  }
  calls <- calls |> select(-description)
  tg <- read_gamelog(league, year) |>
    transmute(gameId = gsub(" ", "0", sprintf("%010s", GAME_ID)), team = as.numeric(TEAM_ID),
              abbr = TEAM_ABBREVIATION, PF = as.numeric(PF)) |>
    inner_join(ok |> select(gameId, home_id, away_id), by = "gameId") |>
    mutate(opp = ifelse(team == home_id, away_id, home_id)) |>
    select(gameId, team, opp, abbr, PF)
  pf <- calls |> filter(pf, !is.na(team)) |> count(gameId, team)
  cmp <- tg |> left_join(pf, by = c("gameId", "team")) |> mutate(n = coalesce(n, 0L))
  pbp_pf <- sum(calls$pf); gl_pf <- sum(tg$PF)
  row <- tibble(league = league, year = year, season = season_label(league, year),
                games = nrow(ok), fouls = sum(calls$kind == "foul"),
                violations = sum(calls$kind == "violation"),
                turnover_calls = sum(calls$kind == "turnover"),
                unassigned = sum(is.na(calls$team)), turnover_rows_excluded = sum(is.na(d$kind)),
                pbp_pf = pbp_pf, gamelog_pf = gl_pf, pf_diff_pct = 100 * (pbp_pf - gl_pf) / gl_pf,
                team_games_exact = mean(cmp$n == cmp$PF), poss_games = 0L, abbr_unmatched = 0L)
  tg$poss <- NA_real_
  if (year %in% POSS_YEARS[[league]]) {
    raw <- nanoparquet::read_parquet(file.path("data", "raw_possessions",
                                               sprintf("%s_%d.parquet", league, year)))
    pc <- possession_counts(raw, ok)
    row$poss_games <- n_distinct(pc$gameId[!is.na(pc$team)])
    row$abbr_unmatched <- sum(pc$poss[is.na(pc$team)])
    pc <- pc |> filter(!is.na(team))
    tg <- tg |> select(-poss) |>
      left_join(pc |> rename(own = poss), by = c("gameId", "team")) |>
      left_join(pc |> rename(opp = team, opp_poss = poss), by = c("gameId", "opp")) |>
      mutate(poss = (own + opp_poss) / 2) |> select(-own, -opp_poss)
  }
  list(valid = row, calls = calls |> mutate(league = league, year = year),
       tg = tg |> mutate(league = league, year = year))
}

message("reading seasons")
runs <- list()
for (lg in names(YEARS)) for (y in YEARS[[lg]]) runs[[paste(lg, y)]] <- one_season(lg, y)
valid <- bind_rows(lapply(runs, `[[`, "valid"))
calls <- bind_rows(lapply(runs, `[[`, "calls"))
tgs <- bind_rows(lapply(runs, `[[`, "tg"))
write_csv(valid, file.path(OUT, "validation_r.csv"), na = "")

# ---- Part 1: seasons ----
v <- valid |> select(league, year, season, games)
calls <- calls |> mutate(cls = ifelse(kind == "foul", "foul", "violation"))
fam <- calls |> count(league, year, cls, family) |>
  left_join(v, by = c("league", "year")) |>
  group_by(league, year, cls) |> mutate(share_class = n / sum(n)) |>
  group_by(league, year) |> mutate(share_all = n / sum(n)) |> ungroup() |>
  mutate(per_game = n / games)
ci <- garwood(fam$n, fam$games)
fam <- fam |> mutate(lo = ci[, "lo"], hi = ci[, "hi"]) |>
  arrange(league, year, cls, desc(n), family) |>
  group_by(league, year, cls) |> mutate(rank = row_number()) |> ungroup() |>
  transmute(league, year, season, games, class = cls, family, rank, n, per_game, lo, hi,
            share_class, share_all)
write_csv(fam, file.path(OUT, "season_families_r.csv"), na = "")

labels <- calls |> count(league, year, actionType, subType, family) |>
  left_join(v |> select(league, year, season), by = c("league", "year")) |>
  select(league, year, season, actionType, subType, family, n) |>
  arrange(league, year, actionType, desc(n), subType)
write_csv(labels, file.path(OUT, "season_labels_r.csv"), na = "")

top <- function(df, name) {
  df |> arrange(league, year, desc(n), family) |> group_by(league, year) |> slice(1) |> ungroup() |>
    transmute(league, year, !!name := family, !!paste0(name, "_n") := n,
              !!paste0(name, "_share") := share_class)
}
fouls <- fam |> filter(class == "foul")
viols <- fam |> filter(class == "violation")
season_top <- v |>
  left_join(fam |> group_by(league, year) |> summarise(calls = sum(n), .groups = "drop"),
            by = c("league", "year")) |>
  mutate(calls_per_game = calls / games) |>
  left_join(top(fouls, "top_foul"), by = c("league", "year")) |>
  left_join(top(fouls |> filter(!family %in% ROUTINE), "top_other_foul"), by = c("league", "year")) |>
  left_join(top(viols, "top_violation"), by = c("league", "year")) |>
  arrange(league, year)
write_csv(season_top, file.path(OUT, "season_top_r.csv"), na = "")

# ---- Part 2: teams ----
tc <- calls |> filter(!is.na(team)) |>
  mutate(cat = case_when(pf ~ "fouls", kind == "foul" ~ "tech", TRUE ~ "viol"))
wide <- tc |> count(league, year, gameId, team, cat) |>
  pivot_wider(names_from = cat, values_from = n, values_fill = 0)
t <- tgs |>
  left_join(wide |> rename(c_f = fouls, c_t = tech, c_v = viol),
            by = c("league", "year", "gameId", "team")) |>
  left_join(wide |> rename(opp = team, d_f = fouls, d_t = tech, d_v = viol),
            by = c("league", "year", "gameId", "opp")) |>
  mutate(across(c(c_f, c_t, c_v, d_f, d_t, d_v), ~ coalesce(as.numeric(.x), 0)))

zs <- function(x) (x - mean(x)) / sd(x)
ts <- t |> group_by(league, year, team) |>
  summarise(abbr = mode_first(abbr), games = n(),
            committed = sum(c_f), drawn = sum(d_f), pf_gamelog = sum(PF),
            tech_committed = sum(c_t), tech_drawn = sum(d_t),
            viol_committed = sum(c_v), viol_drawn = sum(d_v),
            poss_games = sum(!is.na(poss)), poss_sum = sum(poss, na.rm = TRUE),
            c_poss = sum(c_f[!is.na(poss)]), d_poss = sum(d_f[!is.na(poss)]), .groups = "drop") |>
  mutate(season = mapply(season_label, league, year),
         committed_pg = committed / games, drawn_pg = drawn / games)
cc <- garwood(ts$committed, ts$games); cd <- garwood(ts$drawn, ts$games)
nt <- net_interval(ts$drawn, ts$committed, ts$games)
ts <- ts |>
  mutate(committed_lo = cc[, "lo"], committed_hi = cc[, "hi"],
         drawn_lo = cd[, "lo"], drawn_hi = cd[, "hi"],
         net_pg = nt[, "est"], net_lo = nt[, "lo"], net_hi = nt[, "hi"]) |>
  group_by(league, year) |>
  mutate(committed_z = zs(committed_pg), drawn_z = zs(drawn_pg), net_z = zs(net_pg)) |>
  ungroup() |>
  mutate(committed_p100 = ifelse(poss_games > 0, 100 * c_poss / poss_sum, NA_real_),
         drawn_p100 = ifelse(poss_games > 0, 100 * d_poss / poss_sum, NA_real_),
         net_p100 = drawn_p100 - committed_p100) |>
  select(league, year, season, team, abbr, games, committed, drawn, pf_gamelog,
         tech_committed, tech_drawn, viol_committed, viol_drawn,
         committed_pg, committed_lo, committed_hi, drawn_pg, drawn_lo, drawn_hi,
         net_pg, net_lo, net_hi, committed_z, drawn_z, net_z,
         poss_games, committed_p100, drawn_p100, net_p100) |>
  arrange(league, year, team)
write_csv(ts, file.path(OUT, "team_seasons_r.csv"), na = "")

g <- t |> count(league, year, team, name = "games")
cm <- tc |> count(league, year, team, class = cls, family, name = "committed")
dr <- tc |> count(league, year, team = opp, class = cls, family, name = "drawn")
tf <- cm |> full_join(dr, by = c("league", "year", "team", "class", "family")) |>
  inner_join(g, by = c("league", "year", "team")) |>
  left_join(ts |> select(league, year, team, abbr), by = c("league", "year", "team")) |>
  mutate(committed = coalesce(committed, 0L), drawn = coalesce(drawn, 0L),
         committed_pg = committed / games, drawn_pg = drawn / games) |>
  select(league, year, team, abbr, class, family, games, committed, drawn, committed_pg, drawn_pg) |>
  arrange(league, year, team, class, family)
write_csv(tf, file.path(OUT, "team_families_r.csv"), na = "")

lead <- list()
for (lg in names(YEARS)) {
  d <- ts |> filter(league == lg)
  for (col in c("net_z", "committed_z")) {
    for (side in c("highest", "lowest")) {
      o <- if (side == "highest") order(-d[[col]], d$year, d$team) else order(d[[col]], d$year, d$team)
      lead[[length(lead) + 1]] <- d[head(o, N_LEAD), ] |>
        mutate(ranked_by = paste0(col, "_", side), rank = row_number()) |>
        select(ranked_by, rank, league, season, abbr, games, committed_pg, drawn_pg, net_pg,
               net_lo, net_hi, committed_z, drawn_z, net_z)
    }
  }
}
write_csv(bind_rows(lead), file.path(OUT, "team_leaders_r.csv"), na = "")

nxt <- ts |> transmute(league, team, year = year - 1, c1 = committed_z, d1 = drawn_z, n1 = net_z)
pairs <- ts |> inner_join(nxt, by = c("league", "team", "year"))
summ <- bind_rows(lapply(names(YEARS), function(lg) {
  p <- pairs |> filter(league == lg)
  out <- tibble(league = lg, pairs = nrow(p))
  for (x in list(c("committed_z", "c1", "committed"), c("drawn_z", "d1", "drawn"),
                 c("net_z", "n1", "net"))) {
    r <- cor(p[[x[1]]], p[[x[2]]])
    ci <- cluster_boot_cor(p[[x[1]]], p[[x[2]]], as.character(p$team))
    out[[paste0(x[3], "_r")]] <- r
    out[[paste0(x[3], "_lo")]] <- ci[1]
    out[[paste0(x[3], "_hi")]] <- ci[2]
  }
  out
}))
write_csv(summ, file.path(OUT, "summary_r.csv"), na = "")

# ---- Part 3: referees ----
CAREER <- "2015-16 to 2025-26"
MIN_PAIR_GAMES <- 20
MIN_LEADER_GAMES <- 100
rc <- calls |> filter(league == "nba", year %in% REF_YEARS, kind == "foul", family %in% REF_FAMILIES)

naming <- rc |> group_by(family) |>
  summarise(rows = n(), named = mean(!is.na(official)), .groups = "drop") |>
  arrange(family)
write_csv(naming, file.path(OUT, "ref_naming_r.csv"), na = "")

# Split each ambiguous name by the NBA's officials list of its game, after
# checking that list against the crews the descriptions name.
splits <- read_splits(rc$gameId[rc$official %in% AMBIGUOUS])
sur <- function(o) sub("^[^.]*\\.", "", o)
desc_crews <- rc |> filter(!is.na(official), gameId %in% splits$gameId) |> distinct(gameId, official)
desc_crews$ok <- mapply(function(g, o) {
  full <- strsplit(splits$names[splits$gameId == g], "; ", fixed = TRUE)[[1]]
  any(endsWith(full, paste0(" ", sur(o))))
}, desc_crews$gameId, desc_crews$official)
mismatch <- unique(desc_crews$gameId[!desc_crews$ok])
rc <- rc |> left_join(splits |> select(gameId, split), by = "gameId") |>
  mutate(official = ifelse(official %in% AMBIGUOUS & !is.na(split), split, official)) |>
  select(-split)

val <- list(); rts <- list(); hts <- list()
for (y in REF_YEARS) {
  c <- rc |> filter(year == y)
  sg <- splits |> filter(gameId %in% c$gameId)
  fin <- read_finals("nba", y) |> filter(status == "ok") |> select(gameId, game_date)
  named <- c |> filter(!is.na(official))
  crew <- named |> group_by(gameId) |> summarise(k = n_distinct(official), .groups = "drop") |>
    filter(k == 3)
  rows <- named |> semi_join(crew, by = "gameId") |>
    mutate(home = as.integer(team == home_id))
  aggs <- rows |> group_by(gameId, official) |>
    summarise(m_total = n(), team_n = sum(!is.na(team)), home_n = sum(home, na.rm = TRUE),
              .groups = "drop")
  for (m in names(REF_MEASURES)) {
    fams <- REF_MEASURES[[m]]
    if (is.null(fams)) next
    cnt <- rows |> group_by(gameId, official) |>
      summarise(v = sum(family %in% fams), .groups = "drop")
    aggs[[paste0("m_", m)]] <- cnt$v[match(paste(aggs$gameId, aggs$official),
                                           paste(cnt$gameId, cnt$official))]
  }
  for (m in names(REF_MEASURES)) {
    t <- aggs |> transmute(year = y, gameId, official, obs = .data[[paste0("m_", m)]]) |>
      group_by(gameId) |> mutate(C = sum(obs)) |> ungroup() |>
      mutate(exp = C / 3, measure = m,
             pear = ifelse(C > 0, (obs - exp)^2 / (C * 2 / 9), NA_real_))
    rts[[length(rts) + 1]] <- t
  }
  h <- aggs |> transmute(year = y, gameId, official, N = team_n, H = home_n) |>
    group_by(gameId) |> mutate(N_crew = sum(N) - N, H_crew = sum(H) - H) |> ungroup() |>
    filter(N_crew > 0) |>
    mutate(h = H_crew / N_crew, exp = N * h, V = N * h * (1 - h),
           pear = ifelse(V > 0, (H - exp)^2 / V, NA_real_), measure = "home_tilt")
  hts[[length(hts) + 1]] <- h
  in_crew <- c |> semi_join(crew, by = "gameId")
  per <- rows |> group_by(official) |> summarise(n = n(), .groups = "drop")
  clean <- per |> filter(!official %in% AMBIGUOUS)
  od <- c |> filter(!is.na(official), !official %in% AMBIGUOUS) |>
    distinct(official, gameId) |> inner_join(fin, by = "gameId") |>
    count(official, game_date) |> filter(n > 1)
  val[[length(val) + 1]] <- tibble(
    year = y, season = season_label("nba", y), games = nrow(fin), crew_games = nrow(crew),
    dropped_games = n_distinct(c$gameId) - nrow(crew), scope_fouls = nrow(c),
    unnamed = sum(is.na(in_crew$official)),
    ambiguous_calls = sum(rows$official %in% AMBIGUOUS),
    officials = nrow(clean), max_calls = max(clean$n), clash_names = n_distinct(od$official),
    split_games = sum(!is.na(sg$split)), unsplit_games = sum(is.na(sg$split)),
    crew_mismatch = sum(sg$gameId %in% mismatch))
}
write_csv(bind_rows(val), file.path(OUT, "ref_validation_r.csv"), na = "")
rt <- bind_rows(rts); ht <- bind_rows(hts)

summarize_units <- function(keys) {
  units <- list(); summ <- list()
  grain <- if ("year" %in% keys) "season" else "career"
  for (m in c(names(REF_MEASURES), "home_tilt")) {
    if (m == "home_tilt") {
      phi <- mean(ht$pear, na.rm = TRUE)
      u <- ht |> group_by(across(all_of(c(keys, "official")))) |>
        summarise(games = n_distinct(gameId), observed = sum(H), expected = sum(exp),
                  N = sum(N), V = sum(V), .groups = "drop") |>
        filter(!official %in% AMBIGUOUS, N > 0) |>
        mutate(raw = 100 * (observed - expected) / N, var = phi * 100^2 * V / N^2)
      center <- 0
    } else {
      t <- rt |> filter(measure == m)
      phi <- mean(t$pear, na.rm = TRUE)
      u <- t |> group_by(across(all_of(c(keys, "official")))) |>
        summarise(games = n_distinct(gameId), observed = sum(obs), expected = sum(exp),
                  .groups = "drop") |>
        filter(!official %in% AMBIGUOUS, expected > 0) |>
        mutate(raw = observed / expected, var = phi * (2 / 3) / expected)
      center <- 1
    }
    eb <- eb_shrink(u$raw, u$var, center)
    u <- u |> mutate(shrunk = eb$shrunk, lo = eb$lo, hi = eb$hi, measure = m, share = raw,
                     raw_lo = raw - Z * sqrt(var), raw_hi = raw + Z * sqrt(var))
    excl <- sum(u$lo > center | u$hi < center)
    excl_raw <- sum(u$raw_lo > center | u$raw_hi < center)
    if (m == "home_tilt") {
      u <- u |> mutate(crewmates = NA_real_, share = NA_real_)
      spread <- sqrt(eb$tau2)
    } else {
      # Publish against the mean of the two crewmates (review finding FS-1);
      # raw is undefined when the crewmates made none of the unit's calls,
      # and unshrunk intervals are kept for home tilt only.
      u <- u |>
        mutate(across(c(shrunk, lo, hi), to_crewmates),
               raw = if_else(observed < 3 * expected, to_crewmates(raw), NA_real_),
               raw_lo = NA_real_, raw_hi = NA_real_,
               crewmates = (3 * expected - observed) / 2)
      spread <- SPREAD_SCALE * sqrt(eb$tau2)
    }
    summ[[length(summ) + 1]] <- tibble(grain = grain, measure = m, units = nrow(u), phi = phi,
                                       tau2 = eb$tau2, spread_sd = spread,
                                       excluding = excl, excluding_raw = excl_raw)
    units[[length(units) + 1]] <- u |>
      select(all_of(c(keys, "official")), measure, games, observed, expected, crewmates,
             share, raw, shrunk, lo, hi, raw_lo, raw_hi)
  }
  list(units = bind_rows(units), summ = bind_rows(summ))
}
s <- summarize_units("year")
k <- summarize_units(character(0))
s_units <- s$units |> mutate(season = vapply(year, function(y) season_label("nba", y), "")) |>
  select(year, season, everything()) |> arrange(year, official, measure)
c_units <- k$units |> mutate(season = CAREER) |> select(season, everything()) |>
  arrange(official, measure)
# Home tilt is published without names (decision 19): rate measures only here.
write_csv(s_units |> filter(measure != "home_tilt"), file.path(OUT, "ref_seasons_r.csv"), na = "")
write_csv(c_units |> filter(measure != "home_tilt"), file.path(OUT, "ref_careers_r.csv"), na = "")
# Named home tilt stays local (data/ is gitignored), reconciled like the rest.
write_csv(s_units |> filter(measure == "home_tilt") |> arrange(year, official),
          file.path("data", "ref_home_tilt_seasons_named_r.csv"), na = "")
write_csv(c_units |> filter(measure == "home_tilt") |> arrange(official),
          file.path("data", "ref_home_tilt_careers_named_r.csv"), na = "")

# Persistence on the unshrunk share for rates, the tilt itself for home tilt.
a <- s_units |> filter(games >= MIN_PAIR_GAMES) |> mutate(raw = coalesce(share, raw))
pr <- a |> inner_join(a |> transmute(official, measure, year = year - 1, raw1 = raw),
                      by = c("official", "measure", "year"))
ssum <- s$summ
ssum$pairs <- NA_integer_; ssum$persist_r <- NA_real_
ssum$persist_lo <- NA_real_; ssum$persist_hi <- NA_real_
for (i in seq_len(nrow(ssum))) {
  p <- pr |> filter(measure == ssum$measure[i])
  r <- cor(p$raw, p$raw1); ci <- cluster_boot_cor(p$raw, p$raw1, p$official)
  ssum$pairs[i] <- nrow(p); ssum$persist_r[i] <- r
  ssum$persist_lo[i] <- ci[1]; ssum$persist_hi[i] <- ci[2]
}
ksum <- k$summ |> mutate(pairs = NA_integer_, persist_r = NA_real_, persist_lo = NA_real_,
                         persist_hi = NA_real_)
write_csv(bind_rows(ssum, ksum), file.path(OUT, "ref_summary_r.csv"), na = "")

lead <- list()
big <- c_units |> filter(games >= MIN_LEADER_GAMES)
for (m in names(REF_MEASURES)) {
  d <- big |> filter(measure == m)
  for (side in c("highest", "lowest")) {
    o <- if (side == "highest") order(-d$shrunk, d$official, method = "radix")
         else order(d$shrunk, d$official, method = "radix")
    lead[[length(lead) + 1]] <- d[head(o, N_LEAD), ] |>
      mutate(side = side, rank = row_number(), mate_pg = crewmates / games,
             extra_pg = (shrunk - 1) * mate_pg, extra_lo = (lo - 1) * mate_pg,
             extra_hi = (hi - 1) * mate_pg) |>
      select(measure, side, rank, official, games, observed, expected, crewmates, raw, shrunk,
             lo, hi, mate_pg, extra_pg, extra_lo, extra_hi)
  }
}
write_csv(bind_rows(lead), file.path(OUT, "ref_leaders_r.csv"), na = "")
d <- big |> filter(measure == "home_tilt")
d <- d[order(d$shrunk, d$official, method = "radix"), ] |>
  mutate(rank = row_number(), excludes = as.integer(lo > 0 | hi < 0),
         excludes_raw = as.integer(raw_lo > 0 | raw_hi < 0)) |>
  # No raw value or interval endpoints: interval width and shrunk / raw track
  # call volume, which ref_careers publishes by name (decision 19 amendment).
  select(rank, shrunk, excludes, excludes_raw)
write_csv(d, file.path(OUT, "ref_home_tilt_r.csv"), na = "")
message("done")
