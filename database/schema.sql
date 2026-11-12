CREATE DATABASE IF NOT EXISTS school_events
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE school_events;

CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('admin','organizer','student') NOT NULL DEFAULT 'student',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS students (
    student_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    full_name VARCHAR(100) NOT NULL,
    class_name VARCHAR(20) NOT NULL,
    section VARCHAR(10) NOT NULL,
    email VARCHAR(120),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS organizers (
    organizer_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(120),
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS events (
    event_id INT AUTO_INCREMENT PRIMARY KEY,
    event_name VARCHAR(150) NOT NULL,
    description TEXT,
    venue VARCHAR(150),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    created_by INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS competitions (
    competition_id INT AUTO_INCREMENT PRIMARY KEY,
    event_id INT NOT NULL,
    competition_name VARCHAR(150) NOT NULL,
    competition_type ENUM('individual','team','both') NOT NULL DEFAULT 'both',
    max_participants INT DEFAULT NULL COMMENT 'Maximum registrations: individual entries or teams',
    registration_deadline DATETIME DEFAULT NULL,
    min_team_size INT NOT NULL DEFAULT 2,
    max_team_size INT NOT NULL DEFAULT 5,
    CONSTRAINT chk_team_size CHECK (min_team_size >= 2 AND max_team_size >= min_team_size),
    FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS teams (
    team_id INT AUTO_INCREMENT PRIMARY KEY,
    competition_id INT NOT NULL,
    team_name VARCHAR(100) NOT NULL,
    leader_student_id INT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_team_name (competition_id, team_name),
    FOREIGN KEY (competition_id) REFERENCES competitions(competition_id) ON DELETE CASCADE,
    FOREIGN KEY (leader_student_id) REFERENCES students(student_id)
);

CREATE TABLE IF NOT EXISTS team_members (
    team_id INT NOT NULL,
    student_id INT NOT NULL,
    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (team_id, student_id),
    FOREIGN KEY (team_id) REFERENCES teams(team_id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS registrations (
    registration_id INT AUTO_INCREMENT PRIMARY KEY,
    participant_code VARCHAR(30) UNIQUE,
    competition_id INT NOT NULL,
    student_id INT DEFAULT NULL,
    team_id INT DEFAULT NULL,
    qr_token CHAR(64) NOT NULL UNIQUE,
    status ENUM('pending','approved','rejected') NOT NULL DEFAULT 'approved',
    registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_registration_subject CHECK (
        (student_id IS NOT NULL AND team_id IS NULL) OR
        (student_id IS NULL AND team_id IS NOT NULL)
    ),
    UNIQUE KEY uq_individual_registration (competition_id, student_id),
    UNIQUE KEY uq_team_registration (competition_id, team_id),
    FOREIGN KEY (competition_id) REFERENCES competitions(competition_id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(student_id),
    FOREIGN KEY (team_id) REFERENCES teams(team_id)
);

CREATE TABLE IF NOT EXISTS rounds (
    round_id INT AUTO_INCREMENT PRIMARY KEY,
    competition_id INT NOT NULL,
    round_name VARCHAR(100) NOT NULL,
    round_number INT NOT NULL,
    UNIQUE KEY uq_round_number (competition_id, round_number),
    FOREIGN KEY (competition_id) REFERENCES competitions(competition_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS schedules (
    schedule_id INT AUTO_INCREMENT PRIMARY KEY,
    competition_id INT NOT NULL,
    round_id INT DEFAULT NULL,
    schedule_title VARCHAR(150) NOT NULL,
    start_time DATETIME NOT NULL,
    end_time DATETIME DEFAULT NULL,
    venue VARCHAR(150),
    FOREIGN KEY (competition_id) REFERENCES competitions(competition_id) ON DELETE CASCADE,
    FOREIGN KEY (round_id) REFERENCES rounds(round_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS attendance (
    attendance_id INT AUTO_INCREMENT PRIMARY KEY,
    registration_id INT NOT NULL,
    student_id INT NOT NULL,
    check_in_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_attendance (registration_id, student_id),
    FOREIGN KEY (registration_id) REFERENCES registrations(registration_id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(student_id)
);

CREATE TABLE IF NOT EXISTS scores (
    score_id INT AUTO_INCREMENT PRIMARY KEY,
    round_id INT NOT NULL,
    registration_id INT NOT NULL,
    score DECIMAL(10,2) NOT NULL DEFAULT 0,
    remarks VARCHAR(255),
    UNIQUE KEY uq_score (round_id, registration_id),
    FOREIGN KEY (round_id) REFERENCES rounds(round_id) ON DELETE CASCADE,
    FOREIGN KEY (registration_id) REFERENCES registrations(registration_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS results (
    result_id INT AUTO_INCREMENT PRIMARY KEY,
    registration_id INT NOT NULL UNIQUE,
    total_score DECIMAL(10,2) NOT NULL,
    rank_position INT NOT NULL,
    finalized_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (registration_id) REFERENCES registrations(registration_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS certificates (
    certificate_id INT AUTO_INCREMENT PRIMARY KEY,
    result_id INT NOT NULL,
    student_id INT NOT NULL,
    certificate_code VARCHAR(40) NOT NULL UNIQUE,
    file_path VARCHAR(255) NOT NULL,
    issued_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_result_student_certificate (result_id, student_id),
    FOREIGN KEY (result_id) REFERENCES results(result_id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(student_id)
);

-- Create the first administrator after importing the schema using the
-- /setup-admin route, or create a user with a securely hashed password in Python.
