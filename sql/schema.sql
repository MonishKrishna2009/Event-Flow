-- EventFlow schema (MySQL 8.4, InnoDB, utf8mb4). Rebuilt by `flask --app app reset-db`.

DROP VIEW IF EXISTS v_ranking, v_entry_total;

DROP TABLE IF EXISTS audit_log;
DROP TABLE IF EXISTS certificates;
DROP TABLE IF EXISTS scores;
DROP TABLE IF EXISTS entry_members;
DROP TABLE IF EXISTS entries;
DROP TABLE IF EXISTS competitions;
DROP TABLE IF EXISTS event_organizers;
DROP TABLE IF EXISTS events;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  email VARCHAR(254) COLLATE utf8mb4_0900_as_ci NOT NULL,  -- accent-sensitive, case-insensitive
  name VARCHAR(100) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('admin','organizer','student') NOT NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uq_users_email UNIQUE (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE events (
  id INT AUTO_INCREMENT PRIMARY KEY,
  title VARCHAR(150) NOT NULL,
  description TEXT NULL,
  venue VARCHAR(100) NOT NULL,
  starts_at DATETIME NOT NULL,
  ends_at DATETIME NOT NULL,
  status ENUM('draft','published') NOT NULL DEFAULT 'draft',
  created_by INT NOT NULL,
  CONSTRAINT chk_event_dates CHECK (ends_at >= starts_at),
  CONSTRAINT fk_events_created_by FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE event_organizers (
  event_id INT NOT NULL,
  user_id INT NOT NULL,
  PRIMARY KEY (event_id, user_id),
  CONSTRAINT fk_event_organizers_event FOREIGN KEY (event_id) REFERENCES events (id) ON DELETE RESTRICT,
  CONSTRAINT fk_event_organizers_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE competitions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  event_id INT NOT NULL,
  title VARCHAR(150) NOT NULL,
  description TEXT NULL,
  venue VARCHAR(100) NOT NULL,
  registration_closes_at DATETIME NOT NULL,
  starts_at DATETIME NOT NULL,
  ends_at DATETIME NOT NULL,
  min_size TINYINT UNSIGNED NOT NULL,
  max_size TINYINT UNSIGNED NOT NULL,
  higher_wins TINYINT(1) NOT NULL,
  status ENUM('draft','published','finalized') NOT NULL DEFAULT 'draft',
  finalized_at DATETIME NULL,
  CONSTRAINT chk_comp_size CHECK (min_size >= 1 AND max_size >= min_size),
  CONSTRAINT chk_comp_dates CHECK (ends_at > starts_at),
  CONSTRAINT chk_comp_reg_close CHECK (registration_closes_at <= starts_at),
  CONSTRAINT fk_competitions_event FOREIGN KEY (event_id) REFERENCES events (id) ON DELETE RESTRICT,
  INDEX ix_competitions_event (event_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE entries (
  id INT AUTO_INCREMENT PRIMARY KEY,
  competition_id INT NOT NULL,
  team_name VARCHAR(60) NULL,
  join_code CHAR(6) NULL,
  did_not_compete TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uq_entries_id_comp UNIQUE (id, competition_id),
  CONSTRAINT uq_entries_team_name UNIQUE (competition_id, team_name),
  CONSTRAINT uq_entries_join_code UNIQUE (join_code),
  CONSTRAINT chk_entries_team CHECK ((team_name IS NULL) = (join_code IS NULL)),
  CONSTRAINT fk_entries_competition FOREIGN KEY (competition_id) REFERENCES competitions (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE entry_members (
  entry_id INT NOT NULL,
  competition_id INT NOT NULL,
  user_id INT NOT NULL,
  qr_token CHAR(16) NOT NULL,
  checked_in_at DATETIME NULL,
  checked_in_by INT NULL,
  PRIMARY KEY (entry_id, user_id),
  CONSTRAINT uq_members_comp_user UNIQUE (competition_id, user_id),
  CONSTRAINT uq_members_token UNIQUE (qr_token),
  CONSTRAINT fk_members_entry FOREIGN KEY (entry_id, competition_id)
    REFERENCES entries (id, competition_id) ON DELETE RESTRICT,
  CONSTRAINT fk_members_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE RESTRICT,
  CONSTRAINT fk_members_checked_in_by FOREIGN KEY (checked_in_by) REFERENCES users (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE scores (
  entry_id INT PRIMARY KEY,
  value DECIMAL(8,2) NOT NULL,
  entered_by INT NOT NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT chk_score_nonneg CHECK (value >= 0),
  CONSTRAINT fk_scores_entry FOREIGN KEY (entry_id) REFERENCES entries (id) ON DELETE RESTRICT,
  CONSTRAINT fk_scores_entered_by FOREIGN KEY (entered_by) REFERENCES users (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE certificates (
  id INT AUTO_INCREMENT PRIMARY KEY,
  competition_id INT NOT NULL,
  user_id INT NOT NULL,
  entry_id INT NOT NULL,
  kind ENUM('participation','placement') NOT NULL,
  verification_code CHAR(12) NOT NULL,
  issued_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uq_cert_member_kind UNIQUE (competition_id, user_id, kind),
  CONSTRAINT uq_cert_code UNIQUE (verification_code),
  CONSTRAINT fk_certificates_competition FOREIGN KEY (competition_id) REFERENCES competitions (id) ON DELETE RESTRICT,
  CONSTRAINT fk_certificates_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE RESTRICT,
  CONSTRAINT fk_certificates_entry FOREIGN KEY (entry_id) REFERENCES entries (id) ON DELETE RESTRICT,
  INDEX ix_certificates_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE audit_log (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NOT NULL,
  action VARCHAR(40) NOT NULL,
  target_type VARCHAR(40) NOT NULL,
  target_id INT NOT NULL,
  detail VARCHAR(500) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_audit_log_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
