-- Demo data. Every time is relative to NOW(), i.e. to the moment reset-db runs.
-- Every account's password is demo1234.

INSERT INTO users (id, email, name, password_hash, role) VALUES
 (1,  'admin@eventflow.test', 'Ada Admin',     'scrypt:32768:8:1$KKtMT4AlSIQpfyUw$e22430a359ab3b065af61d23c5a8a4a23c2921cb49e9c1a6988119e4c01756b142e56195a1e04de3f1b8f8ae4e64079a46b12e707d806089fbc1296a2d55f99f', 'admin'),
 (2,  'org1@eventflow.test',  'Olivia Organizer', 'scrypt:32768:8:1$KKtMT4AlSIQpfyUw$e22430a359ab3b065af61d23c5a8a4a23c2921cb49e9c1a6988119e4c01756b142e56195a1e04de3f1b8f8ae4e64079a46b12e707d806089fbc1296a2d55f99f', 'organizer'),
 (3,  'org2@eventflow.test',  'Omar Organizer',   'scrypt:32768:8:1$KKtMT4AlSIQpfyUw$e22430a359ab3b065af61d23c5a8a4a23c2921cb49e9c1a6988119e4c01756b142e56195a1e04de3f1b8f8ae4e64079a46b12e707d806089fbc1296a2d55f99f', 'organizer'),
 (4,  's1@eventflow.test',    'Sam One',     'scrypt:32768:8:1$KKtMT4AlSIQpfyUw$e22430a359ab3b065af61d23c5a8a4a23c2921cb49e9c1a6988119e4c01756b142e56195a1e04de3f1b8f8ae4e64079a46b12e707d806089fbc1296a2d55f99f', 'student'),
 (5,  's2@eventflow.test',    'Sara Two',    'scrypt:32768:8:1$KKtMT4AlSIQpfyUw$e22430a359ab3b065af61d23c5a8a4a23c2921cb49e9c1a6988119e4c01756b142e56195a1e04de3f1b8f8ae4e64079a46b12e707d806089fbc1296a2d55f99f', 'student'),
 (6,  's3@eventflow.test',    'Sean Three',  'scrypt:32768:8:1$KKtMT4AlSIQpfyUw$e22430a359ab3b065af61d23c5a8a4a23c2921cb49e9c1a6988119e4c01756b142e56195a1e04de3f1b8f8ae4e64079a46b12e707d806089fbc1296a2d55f99f', 'student'),
 (7,  's4@eventflow.test',    'Sofia Four',  'scrypt:32768:8:1$KKtMT4AlSIQpfyUw$e22430a359ab3b065af61d23c5a8a4a23c2921cb49e9c1a6988119e4c01756b142e56195a1e04de3f1b8f8ae4e64079a46b12e707d806089fbc1296a2d55f99f', 'student'),
 (8,  's5@eventflow.test',    'Simon Five',  'scrypt:32768:8:1$KKtMT4AlSIQpfyUw$e22430a359ab3b065af61d23c5a8a4a23c2921cb49e9c1a6988119e4c01756b142e56195a1e04de3f1b8f8ae4e64079a46b12e707d806089fbc1296a2d55f99f', 'student'),
 (9,  's6@eventflow.test',    'Siri Six',    'scrypt:32768:8:1$KKtMT4AlSIQpfyUw$e22430a359ab3b065af61d23c5a8a4a23c2921cb49e9c1a6988119e4c01756b142e56195a1e04de3f1b8f8ae4e64079a46b12e707d806089fbc1296a2d55f99f', 'student'),
 (10, 's7@eventflow.test',    'Stefan Seven','scrypt:32768:8:1$KKtMT4AlSIQpfyUw$e22430a359ab3b065af61d23c5a8a4a23c2921cb49e9c1a6988119e4c01756b142e56195a1e04de3f1b8f8ae4e64079a46b12e707d806089fbc1296a2d55f99f', 'student'),
 (11, 's8@eventflow.test',    'Selma Eight', 'scrypt:32768:8:1$KKtMT4AlSIQpfyUw$e22430a359ab3b065af61d23c5a8a4a23c2921cb49e9c1a6988119e4c01756b142e56195a1e04de3f1b8f8ae4e64079a46b12e707d806089fbc1296a2d55f99f', 'student');

INSERT INTO events (id, title, description, venue, starts_at, ends_at, status, created_by) VALUES
 (1, 'Spring Science Fair', 'Projects, quizzes and robots.', 'Main Hall', NOW() - INTERVAL 1 DAY,  NOW() + INTERVAL 12 DAY, 'published', 1),
 (2, 'Winter Arts Day',     'Posters and visual arts.',      'Art Wing',  NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 28 DAY, 'published', 1),
 (3, 'Sports Day',          'Track and field.',              'Field',     NOW() + INTERVAL 40 DAY, NOW() + INTERVAL 41 DAY, 'draft',     1);

INSERT INTO event_organizers (event_id, user_id) VALUES (1, 2), (2, 3);

INSERT INTO competitions
 (id, event_id, title, description, venue, registration_closes_at, starts_at, ends_at,
  min_size, max_size, higher_wins, status, finalized_at) VALUES
 (1, 1, 'Quiz Bowl', 'General knowledge quiz.', 'Room 101',
  NOW() + INTERVAL 7 DAY, NOW() + INTERVAL 10 DAY, NOW() + INTERVAL 10 DAY + INTERVAL 3 HOUR,
  1, 3, 1, 'published', NULL),
 (2, 1, 'Robotics Relay', 'Fastest relay time wins.', 'Lab 2',
  NOW() - INTERVAL 1 DAY, NOW() - INTERVAL 2 HOUR, NOW() + INTERVAL 4 HOUR,
  2, 3, 0, 'published', NULL),
 (3, 1, 'Spelling Bee', 'Individual spelling contest.', 'Library',
  NOW() + INTERVAL 5 DAY, NOW() + INTERVAL 6 DAY, NOW() + INTERVAL 6 DAY + INTERVAL 2 HOUR,
  1, 1, 1, 'draft', NULL),
 (4, 2, 'Poster Contest', 'Best science poster.', 'Gallery',
  NOW() - INTERVAL 31 DAY, NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 30 DAY + INTERVAL 4 HOUR,
  1, 1, 1, 'finalized', NOW() - INTERVAL 29 DAY);

INSERT INTO entries (id, competition_id, team_name, join_code) VALUES
 (1, 1, NULL,    NULL),       -- Quiz Bowl: s1 alone
 (2, 2, 'Alpha', 'ALPHA2'),   -- Robotics Relay
 (3, 2, 'Beta',  'BETA22'),
 (4, 2, 'Gamma', 'GAMMA2'),
 (5, 2, 'Solo',  'S2L222'),   -- one member, below the minimum size
 (6, 4, NULL,    NULL),       -- Poster Contest: s1..s4
 (7, 4, NULL,    NULL),
 (8, 4, NULL,    NULL),
 (9, 4, NULL,    NULL);

INSERT INTO entry_members (entry_id, competition_id, user_id, qr_token, checked_in_at, checked_in_by) VALUES
 (1, 1, 4,  'E1E1E1E1E1E1E1E1', NULL, NULL),
 (2, 2, 5,  'A2A2A2A2A2A2A2A2', NOW() - INTERVAL 90 MINUTE, 2),
 (2, 2, 6,  'A3A3A3A3A3A3A3A3', NOW() - INTERVAL 90 MINUTE, 2),
 (2, 2, 7,  'A4A4A4A4A4A4A4A4', NOW() - INTERVAL 90 MINUTE, 2),
 (3, 2, 8,  'B5B5B5B5B5B5B5B5', NULL, NULL),
 (3, 2, 9,  'B6B6B6B6B6B6B6B6', NULL, NULL),
 (4, 2, 10, 'C7C7C7C7C7C7C7C7', NULL, NULL),
 (4, 2, 11, 'C8C8C8C8C8C8C8C8', NULL, NULL),
 (5, 2, 4,  'D1D1D1D1D1D1D1D1', NOW() - INTERVAL 80 MINUTE, 2),
 (6, 4, 4,  'F1F1F1F1F1F1F1F1', NOW() - INTERVAL 30 DAY, 3),
 (7, 4, 5,  'F2F2F2F2F2F2F2F2', NOW() - INTERVAL 30 DAY, 3),
 (8, 4, 6,  'F3F3F3F3F3F3F3F3', NOW() - INTERVAL 30 DAY, 3),
 (9, 4, 7,  'F4F4F4F4F4F4F4F4', NULL, NULL);

INSERT INTO scores (entry_id, value, entered_by) VALUES
 (6, 90.00, 3),
 (7, 90.00, 3),
 (8, 75.00, 3);

INSERT INTO certificates (competition_id, user_id, entry_id, kind, verification_code, issued_at) VALUES
 (4, 4, 6, 'participation', 'A1B2C3D4E5F6', NOW() - INTERVAL 29 DAY),
 (4, 5, 7, 'participation', 'B2C3D4E5F6A1', NOW() - INTERVAL 29 DAY),
 (4, 6, 8, 'participation', 'C3D4E5F6A1B2', NOW() - INTERVAL 29 DAY),
 (4, 4, 6, 'placement',     'D4E5F6A1B2C3', NOW() - INTERVAL 29 DAY),
 (4, 5, 7, 'placement',     'E5F6A1B2C3D4', NOW() - INTERVAL 29 DAY),
 (4, 6, 8, 'placement',     'F6A1B2C3D4E5', NOW() - INTERVAL 29 DAY);
