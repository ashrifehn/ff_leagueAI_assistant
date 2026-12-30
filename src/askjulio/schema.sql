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
    matchup_period INTEGER NOT NULL,
    weeks INTEGER NOT NULL,                 -- NFL weeks it covers: some playoff games take two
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

-- One row per team per game, so a question about a manager needs no home/away logic.
CREATE VIEW team_games AS
WITH sides AS (
    SELECT season, matchup_period, weeks, tier, winner, home_team_id AS team_id,
           away_team_id AS opponent_id, home_points AS points,
           away_points AS opponent_points, 'HOME' AS side
    FROM matchups WHERE away_team_id IS NOT NULL AND winner != 'UNDECIDED'
    UNION ALL
    SELECT season, matchup_period, weeks, tier, winner, away_team_id, home_team_id,
           away_points, home_points, 'AWAY'
    FROM matchups WHERE away_team_id IS NOT NULL AND winner != 'UNDECIDED'
)
SELECT s.season,
       s.matchup_period,
       s.weeks,
       s.tier = 'NONE' AS regular_season,
       TRIM(m.first_name || ' ' || m.last_name) AS manager,
       t.name AS team,
       s.points,
       TRIM(om.first_name || ' ' || om.last_name) AS opponent,
       s.opponent_points,
       CASE s.winner WHEN 'TIE' THEN 'tie' WHEN s.side THEN 'win' ELSE 'loss' END AS result
FROM sides s
JOIN teams t ON t.season = s.season AND t.team_id = s.team_id
JOIN members m ON m.member_id = t.member_id
JOIN teams o ON o.season = s.season AND o.team_id = s.opponent_id
JOIN members om ON om.member_id = o.member_id;
