# R/functions.R against the same fixtures as tests/python/test_lib.py.
# Run from tests/R:  Rscript -e 'testthat::test_dir(".")'

source(file.path("..", "..", "R", "functions.R"))

H <- 1610612738; A <- 1610612752

fixture <- function() {
  tibble::tribble(
    ~actionType, ~subType, ~teamId, ~personId, ~location,
    "Foul", "Shooting", H, 1, "h",
    "Foul", "Offensive Charge", A, 2, "v",
    "Foul", "Shooting Block", A, 3, "v",
    "Foul", "Technical", 0, 0, "",
    "Foul", "Defense 3 Second", H, 4, "h",
    "Foul", "Flopping", A, 5, "v",
    "Foul", "", A, 6, "v",
    "Violation", "Delay Of Game", 0, 0, "v",
    "Violation", "Delay Of Game", 0, H, "",
    "Violation", "Kicked Ball", H, 7, "h",
    "Turnover", "Traveling", A, 8, "v",
    "Turnover", "5 Second Inbound Turnover", H, 9, "h",
    "Turnover", "Bad Pass", H, 10, "h",
    "Turnover", "Offensive Foul Turnover", A, 2, "v"
  ) |> dplyr::mutate(gameId = "0022400001", actionNumber = dplyr::row_number() - 1,
                     home_id = H, away_id = A)
}

test_that("classify", {
  d <- classify(fixture())
  expect_equal(d$kind, c(rep("foul", 7), rep("violation", 3), rep("turnover", 2), NA, NA))
  expect_equal(d$family, c(
    "Shooting", "Offensive", "Shooting", "Technical", "Defense 3 Second", "Flopping",
    "Unlabeled", "Delay of game", "Delay of game", "Kicked ball", "Traveling", "5 seconds",
    NA, NA))
  expect_equal(d$pf, c(TRUE, TRUE, TRUE, FALSE, FALSE, FALSE, TRUE, rep(FALSE, 7)))
  expect_equal(d$team, c(H, A, A, NA, H, A, A, A, H, H, A, H, H, A))
  expect_equal(d$opp, c(A, H, H, NA, A, H, H, H, A, A, H, A, A, H))
})

test_that("possession counts", {
  raw <- tibble::tibble(GAMEID = rep("22400001", 5), OPPONENT = c("BOS", "NYK", "BOS", "XXX", "NYK"))
  ok <- tibble::tibble(gameId = "0022400001", home_id = H, away_id = A, abbr_h = "BOS", abbr_a = "NYK")
  pc <- possession_counts(raw, ok)
  expect_equal(pc$team, c(H, A, NA))
  expect_equal(pc$poss, c(2L, 2L, 1L))
})

test_that("garwood", {
  g <- garwood(0, 1)
  expect_equal(g[1, "lo"], c(lo = 0))
  expect_equal(unname(g[1, "hi"]), 3.688879454113936, tolerance = 1e-12)
  # The definition: at the bounds, P(X >= k) and P(X <= k) are each 2.5%.
  g <- garwood(10, 2)
  expect_equal(ppois(9, 2 * unname(g[1, "lo"]), lower.tail = FALSE), 0.025, tolerance = 1e-12)
  expect_equal(ppois(10, 2 * unname(g[1, "hi"])), 0.025, tolerance = 1e-12)
})

test_that("net interval", {
  n <- net_interval(30, 20, 2)
  expect_equal(unname(n[1, "est"]), 5)
  expect_equal(unname(n[1, "hi"] - n[1, "est"]), Z * sqrt(50) / 2, tolerance = 1e-12)
})

test_that("official", {
  desc <- c("Wade P.FOUL (P1.T1) (T.Ford)", "Payton II S.FOUL (P1.T4) (T.Ricks)",
            "Smith S.FOUL (P1.T2) (J.VanDuyne)", "Jones P.FOUL (P2.T3) (J.Van Duyne)",
            "Murphy III Violation:Kicked Ball (S.Wright)", "PELICANS T.FOUL",
            "Gooden P.FOUL (P1.T1)", "Ime Udoka Foul:T.FOUL (N.Sago)",
            "Ross OFF.Foul (P2) (A.Moyer-Gleich)")
  expect_equal(official(desc), c("T.Ford", "T.Ricks", "J.Van Duyne", "J.Van Duyne", "S.Wright",
                                 NA, NA, "N.Sago", "A.Moyer-Gleich"))
})

test_that("split official", {
  expect_equal(split_official("J.Goble", c("John Goble", "Derek Richardson", "Kane Fitzgerald")),
               "J.Goble (John)")
  expect_equal(split_official("J.Goble", c("Bill Kennedy", "Jacyn Goble", "Leon Wood")),
               "J.Goble (Jacyn)")
  expect_true(is.na(split_official("J.Goble", c("John Goble", "Jacyn Goble", "Eric Lewis", "Leon Wood"))))
  expect_true(is.na(split_official("J.Goble", c("Eric Lewis", "Leon Wood", "Tony Brothers"))))
  expect_true(is.na(split_official("J.Goble", c("Kevin Goble", "Leon Wood", "Eric Lewis"))))
})

test_that("eb shrink", {
  eb <- eb_shrink(c(1.2, 0.6, 1.1), c(0.25, 0.25, 1.0), 1.0)
  expect_equal(eb$tau2, 0)
  expect_equal(eb$shrunk, c(1, 1, 1))
  eb <- eb_shrink(c(1.5, 0.5), c(0.01, 0.01), 1.0)
  expect_equal(eb$tau2, 0.24, tolerance = 1e-12)
  b <- 0.24 / 0.25
  expect_equal(eb$shrunk[1], 1 + b * 0.5, tolerance = 1e-12)
  expect_equal(eb$hi[1] - eb$shrunk[1], Z * sqrt(b * 0.01), tolerance = 1e-12)
})

test_that("to crewmates", {
  # 12 calls beside crewmates with 8 and 10: share 12 / 10, crewmate ratio 12 / 9.
  expect_equal(to_crewmates(12 / 10), 12 / 9, tolerance = 1e-12)
  expect_equal(to_crewmates(1), 1)
  h <- 1e-6
  expect_equal((to_crewmates(1 + h) - to_crewmates(1 - h)) / (2 * h), SPREAD_SCALE,
               tolerance = 1e-6)
})

test_that("cluster bootstrap correlation", {
  ci <- cluster_boot_cor(1:6, 2 * (1:6), c("a", "a", "b", "b", "c", "c"), draws = 50)
  expect_equal(ci, c(1, 1))
  x <- c(0.1, 0.5, 0.2, 0.9, 0.4, 0.7, 0.3, 0.8)
  y <- c(0.2, 0.4, 0.1, 0.8, 0.6, 0.5, 0.2, 0.9)
  cl <- rep(c("a", "b", "c", "d"), each = 2)
  a <- cluster_boot_cor(x, y, cl, draws = 200)
  expect_identical(a, cluster_boot_cor(x, y, cl, draws = 200))
  expect_true(a[1] <= cor(x, y) && cor(x, y) <= a[2])
})
