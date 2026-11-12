USE school_events;

-- Run once against an existing project database.
ALTER TABLE competitions
    ADD COLUMN min_team_size INT NOT NULL DEFAULT 2 AFTER registration_deadline,
    ADD COLUMN max_team_size INT NOT NULL DEFAULT 5 AFTER min_team_size,
    ADD CONSTRAINT chk_team_size CHECK (min_team_size >= 2 AND max_team_size >= min_team_size);

-- max_participants is the number of registration slots (one individual or one team).
-- min_team_size/max_team_size control the number of students inside each team.
