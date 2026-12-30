CREATE TABLE seasons (
    season INTEGER PRIMARY KEY,
    league_name TEXT,
    team_count INTEGER NOT NULL,
    regular_season_weeks INTEGER NOT NULL,  -- counted in matchup periods
    weeks_played INTEGER NOT NULL,
    weeks_with_lineups INTEGER NOT NULL     -- 0 when only matchup totals were saved
);

CREATE TABLE members (
    member_id TEXT PRIMARY KEY,
    first_name TEXT,
    last_name TEXT,
    display_name TEXT
);

-- Team IDs and names can change hands, so follow a person through member_id.
CREATE TABLE teams (
    season INTEGER NOT NULL REFERENCES seasons,
    team_id INTEGER NOT NULL,
    name TEXT NOT NULL,
    member_id TEXT REFERENCES members,
    wins INTEGER NOT NULL,                  -- regular season
    losses INTEGER NOT NULL,
    ties INTEGER NOT NULL,
    points_for REAL NOT NULL,
    points_against REAL NOT NULL,
    playoff_seed INTEGER,
    final_rank INTEGER,                     -- NULL until the season ends
    PRIMARY KEY (season, team_id)
);

CREATE TABLE matchups (
    season INTEGER NOT NULL,
    matchup_id INTEGER NOT NULL,
    matchup_period INTEGER NOT NULL,        -- can span two NFL weeks in playoffs
    tier TEXT NOT NULL,                     -- NONE means regular season
    home_team_id INTEGER NOT NULL,
    away_team_id INTEGER,                   -- NULL for a bye
    home_points REAL NOT NULL,
    away_points REAL,
    winner TEXT NOT NULL,                   -- HOME, AWAY, TIE or UNDECIDED
    PRIMARY KEY (season, matchup_id),
    FOREIGN KEY (season, home_team_id) REFERENCES teams,
    FOREIGN KEY (season, away_team_id) REFERENCES teams
);

CREATE TABLE players (
    player_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    position TEXT NOT NULL
);

CREATE TABLE lineups (
    season INTEGER NOT NULL,
    week INTEGER NOT NULL,                  -- NFL week
    team_id INTEGER NOT NULL,
    player_id INTEGER NOT NULL REFERENCES players,
    slot TEXT NOT NULL,
    started INTEGER NOT NULL,               -- 0 for bench and injured reserve
    projected REAL,
    points REAL,                            -- NULL when ESPN has no score
    PRIMARY KEY (season, week, team_id, player_id),
    FOREIGN KEY (season, team_id) REFERENCES teams
);

CREATE TABLE draft_picks (
    season INTEGER NOT NULL,
    overall_pick INTEGER NOT NULL,
    round INTEGER NOT NULL,
    team_id INTEGER NOT NULL,
    player_id INTEGER NOT NULL,             -- may be missing from players
    bid INTEGER,
    keeper INTEGER NOT NULL,
    PRIMARY KEY (season, overall_pick),
    FOREIGN KEY (season, team_id) REFERENCES teams
);
