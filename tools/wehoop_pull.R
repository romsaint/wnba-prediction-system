#!/usr/bin/env Rscript

# Minimal, robust pull of WNBA data via wehoop
# - Saves CSVs into data/raw/
# - Seasons configurable via env SEASON or SEASONS
#   SEASON: single year (e.g., 2024)
#   SEASONS: range or list (e.g., "2016:2025" or "2019,2020,2021")

ensure_pkg <- function(pkg) {
  if (!requireNamespace(pkg, quietly = TRUE)) {
    install.packages(pkg, repos = "https://cloud.r-project.org")
  }
}

ensure_pkg("wehoop")
ensure_pkg("readr")
ensure_pkg("fs")

suppressPackageStartupMessages({
  library(wehoop)
  library(readr)
  library(fs)
})

parse_seasons <- function() {
  seasons_env <- Sys.getenv("SEASONS", unset = "")
  if (nzchar(seasons_env)) {
    if (grepl(":", seasons_env, fixed = TRUE)) {
      parts <- strsplit(seasons_env, ":", fixed = TRUE)[[1]]
      s <- as.integer(parts[1]); e <- as.integer(parts[2])
      if (!is.na(s) && !is.na(e) && s <= e) return(seq.int(s, e))
    } else {
      vals <- as.integer(unlist(strsplit(seasons_env, ",")))
      vals <- vals[!is.na(vals)]
      if (length(vals) > 0) return(vals)
    }
  }
  single <- as.integer(Sys.getenv("SEASON", unset = "2024"))
  if (is.na(single)) single <- 2024L
  return(single)
}

seasons <- parse_seasons()

dir_create("data/raw")

message(sprintf("[wehoop] Pulling WNBA data for seasons=%s", paste(seasons, collapse=",")))

for (season in seasons) {
  message(sprintf("[wehoop] ===== Season %d =====", season))
  # 1) Schedule
  sched <- NULL
  sched <- tryCatch({
    if (exists("wnba_schedule", where=asNamespace("wehoop"))) {
      wehoop::wnba_schedule(seasons = season)
    } else {
      game_schedule(season = season)
    }
  }, error = function(e) {
    message("[wehoop] schedule error: ", conditionMessage(e)); NULL
  })
  if (!is.null(sched)) {
    write_csv(sched, sprintf("data/raw/wehoop_schedule_%d.csv", season))
    message(sprintf("[wehoop] schedule rows: %d, cols: %d", nrow(sched), ncol(sched)))
  }

  # 2) Player stats (per_game, totals, advanced)
  for (typ in c("per_game", "totals", "advanced")) {
    players <- tryCatch({
      if (exists("wnba_player_stats", where=asNamespace("wehoop"))) {
        wehoop::wnba_player_stats(seasons = season, measure_type = typ)
      } else {
        player_stats(season = season, type = typ)
      }
    }, error = function(e) {
      message(sprintf("[wehoop] player_stats[%s] error: %s", typ, conditionMessage(e))); NULL
    })
    if (!is.null(players)) {
      write_csv(players, sprintf("data/raw/wehoop_player_stats_%s_%d.csv", typ, season))
      message(sprintf("[wehoop] player_stats[%s] rows: %d, cols: %d", typ, nrow(players), ncol(players)))
    }
    Sys.sleep(0.2)
  }

  # 3) Team stats (per_game, totals, per_poss, advanced)
  for (typ in c("per_game", "totals", "per_poss", "advanced")) {
    teams <- tryCatch({
      if (exists("wnba_team_stats", where=asNamespace("wehoop"))) {
        wehoop::wnba_team_stats(seasons = season, measure_type = typ)
      } else {
        team_stats(season = season, type = typ)
      }
    }, error = function(e) {
      message(sprintf("[wehoop] team_stats[%s] error: %s", typ, conditionMessage(e))); NULL
    })
    if (!is.null(teams)) {
      write_csv(teams, sprintf("data/raw/wehoop_team_stats_%s_%d.csv", typ, season))
      message(sprintf("[wehoop] team_stats[%s] rows: %d, cols: %d", typ, nrow(teams), ncol(teams)))
    }
    Sys.sleep(0.2)
  }

  # 4) Box scores & Play-by-Play for ALL games of the season (aggregated per season)
  all_bxp <- NULL
  all_bxt <- NULL
  all_pbp <- NULL
  if (!is.null(sched) && nrow(sched) > 0) {
    gid_col <- if ("game_id" %in% names(sched)) "game_id" else if ("game_id" %in% tolower(names(sched))) names(sched)[tolower(names(sched))=="game_id"][1] else NA
    if (!is.na(gid_col)) {
      game_ids <- unique(as.character(na.omit(sched[[gid_col]])))
      n <- length(game_ids)
      message(sprintf("[wehoop] fetching boxscores & pbp for %d games", n))
      for (i in seq_along(game_ids)) {
        gid <- game_ids[i]
        # Boxscore player
        bxp <- tryCatch({
          if (exists("wnba_boxscore_player", where=asNamespace("wehoop"))) {
            wehoop::wnba_boxscore_player(game_id = gid)
          } else NULL
        }, error = function(e) { NULL })
        if (!is.null(bxp)) {
          bxp$game_id <- gid
          all_bxp <- if (is.null(all_bxp)) bxp else tryCatch(dplyr::bind_rows(all_bxp, bxp), error=function(e) rbind(all_bxp, bxp))
        }
        # Boxscore team
        bxt <- tryCatch({
          if (exists("wnba_boxscore_team", where=asNamespace("wehoop"))) {
            wehoop::wnba_boxscore_team(game_id = gid)
          } else NULL
        }, error = function(e) { NULL })
        if (!is.null(bxt)) {
          bxt$game_id <- gid
          all_bxt <- if (is.null(all_bxt)) bxt else tryCatch(dplyr::bind_rows(all_bxt, bxt), error=function(e) rbind(all_bxt, bxt))
        }
        # Play-by-play
        pbp <- tryCatch({
          if (exists("wnba_pbp_data", where=asNamespace("wehoop"))) {
            wehoop::wnba_pbp_data(game_id = gid)
          } else NULL
        }, error = function(e) { NULL })
        if (!is.null(pbp)) {
          pbp$game_id <- gid
          all_pbp <- if (is.null(all_pbp)) pbp else tryCatch(dplyr::bind_rows(all_pbp, pbp), error=function(e) rbind(all_pbp, pbp))
        }
        if ((i %% 25) == 0) message(sprintf("[wehoop] %d/%d games fetched", i, n))
        Sys.sleep(0.15)
      }
    }
  }
  if (!is.null(all_bxp)) {
    write_csv(all_bxp, sprintf("data/raw/wehoop_boxscore_player_%d.csv", season))
    message(sprintf("[wehoop] boxscore_player season rows: %d, cols: %d", nrow(all_bxp), ncol(all_bxp)))
  }
  if (!is.null(all_bxt)) {
    write_csv(all_bxt, sprintf("data/raw/wehoop_boxscore_team_%d.csv", season))
    message(sprintf("[wehoop] boxscore_team season rows: %d, cols: %d", nrow(all_bxt), ncol(all_bxt)))
  }
  if (!is.null(all_pbp)) {
    write_csv(all_pbp, sprintf("data/raw/wehoop_pbp_%d.csv", season))
    message(sprintf("[wehoop] pbp season rows: %d, cols: %d", nrow(all_pbp), ncol(all_pbp)))
  }

  # 5) Standings
  std <- tryCatch({
    if (exists("wnba_standings", where=asNamespace("wehoop"))) {
      wehoop::wnba_standings(seasons = season)
    } else {
      NULL
    }
  }, error = function(e) { message("[wehoop] standings error: ", conditionMessage(e)); NULL })
  if (!is.null(std)) {
    write_csv(std, sprintf("data/raw/wehoop_standings_%d.csv", season))
    message(sprintf("[wehoop] standings rows: %d, cols: %d", nrow(std), ncol(std)))
  }
}

message("[wehoop] Done.")


