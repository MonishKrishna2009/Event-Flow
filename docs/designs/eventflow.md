# EventFlow: School Event Management Platform

*   **Author:** Monish Krishna
*   **Status:** Approved for Implementation (2026-12-01). **Runtime verification pending:** `tests/test_setup.py` at M0, and the five `tests/test_concurrency.py` tests in M3b–M5, must pass on real MySQL 8.4. The round-5 fixes were accepted by the author without a further independent review.
*   **Date:** 2026-12-01 (revised 2026-12-01 after review round 1; see `../../goldfish_review_report.md`)

--------------------------------------------------------------------------------

## Overview

EventFlow is a web application for running school competitions. It runs on one laptop at `http://localhost:5000`. It is built with Python (Flask), MySQL 8.4, HTML, JavaScript and Tailwind CSS.

It covers one competition from start to finish:

1.  An admin creates an event and its competitions, assigns organizers, and publishes them.
2.  Students find the event and register, either alone or as a team.
3.  On the day, organizers check participants in with a QR code. The code can be typed in, read by a USB scanner, or read by the laptop webcam.
4.  Organizers enter one score per entry. A MySQL view ranks the entries.
5.  An organizer finalizes the competition. This publishes the results and issues the certificates in one step, and it cannot be undone in the MVP.
6.  Students download PDF certificates. Each certificate carries a verification code.

There are three roles:

| Role | Can do |
| --- | --- |
| **Admin** | <ul><li>Creates, publishes and edits events and competitions, within the rules in [Competition lifecycle and phases](#competition-lifecycle-and-phases).</li><li>Assigns organizers.</li><li>Activates and deactivates users.</li><li>Can do any organizer action on any event.</li><li>Can download any certificate.</li></ul>An admin does not register for competitions, cannot edit team membership, and cannot delete events, competitions or users (Could 3 reopen deletes certificate rows). |
| **Organizer** | Only the events they are assigned to: viewing the entries, checking people in, entering scores, marking an entry "did not compete", and finalizing. |
| **Student** | Creates their own account, browses events, registers alone or creates and joins teams, leaves before registration closes, views final results, and downloads their own certificates. |

This is a school practical project. It will not be deployed for real use. It is assessed mainly on three things:

*   **The MySQL design.** This means normalized tables, named constraints, transactions, and SQL that can be explained line by line.
*   **The Python structure.** Routes, services and data access are kept in separate layers, and `ruff check` must pass with no errors. See [Shape of the system](#shape-of-the-system).
*   **A reliable demo.** The full workflow runs end to end without anyone editing the database by hand.

The design rests on three rules:

*   **Every registration is an "entry".** A student who registers alone is an entry with one member. A team is an entry with several members. Both use the same tables and the same code.
*   **Rankings are calculated, never stored.** A MySQL view ranks entries with `RANK()` every time results are read, so ranks always reflect the current scores.
*   **Certificates are rows, not files.** Finalizing inserts one row per certificate. The PDF is built from that row each time someone downloads it.

## The Problem

At the author's school, events are run with tools that don't share data:

*   **Registration.** It happens through Google Forms, which cannot stop a student joining two teams in the same competition or a team exceeding its size limit.
*   **Participant lists and scores.** They are kept in spreadsheets. Someone has to merge them by hand, and a spreadsheet sort does not give tied entries a shared rank.
*   **Attendance.** It goes on paper sheets, which someone types up afterwards. A paper sheet cannot tell a participant from someone writing a friend's name.
*   **Certificates.** They are made one at a time in a word processor after the results are known. A corrected score means remaking them.

Each step copies data out of the step before it, so a mistake in one step is carried into every step after it.

EventFlow keeps everything in one MySQL database, and each fact is entered once:

*   a registration, when the student signs up,
*   a check-in, when the QR code is scanned,
*   a score, when the organizer types it.

Participant lists, attendance counts, rankings, results and certificates are all worked out from those facts.

Some rules are enforced by the database itself through constraints, for example "one entry per student per competition". Others are enforced by the service layer inside locked transactions:

*   team size limits,
*   the time windows for registration, check-in and scoring,
*   the rule that no score changes after finalizing.

The main risks to the project are listed in [Risks & Mitigations](#risks--mitigations).

## Goals

### Must have

Each Must item is checked by a test or a demo step. These items are never cut.

1.  **Setup works from the README alone.**
    *   A fresh copy of the project runs on a second Windows machine with MySQL 8.4 using only the README.
    *   `flask --app app reset-db --yes` rebuilds the database and its demo data.
2.  **Accounts and permissions.**
    *   Students create their own accounts. Admin and organizer accounts come from the seed data.
    *   Passwords are hashed with scrypt. Every form is protected against cross-site request forgery (CSRF).
    *   A user with the wrong role gets **403**. Examples are a student on an organizer page, and an organizer on an admin page.
    *   An organizer who is not assigned to an event gets **404** on that event's management pages (scan, scores, "did not compete", finalize, live results). Public pages (event detail, final results) treat them like any other logged-in user.
    *   A user who asks for someone else's entry or certificate gets **404**. A 403 would confirm that the item exists. An admin may download any certificate.
3.  **Events and competitions.**
    *   An admin creates events and competitions, publishes them and assigns organizers.
    *   An admin can list every event and competition, including drafts, at `/admin/events`.
    *   An organizer can list their assigned competitions and see each one's current phase at `/organizer`.
    *   Each competition has:
        *   a minimum and a maximum team size,
        *   whether higher or lower scores win,
        *   a registration closing time,
        *   a start time and an end time,
        *   a venue.
    *   The database rejects:
        *   a maximum smaller than the minimum,
        *   an end time that is not after the start time,
        *   a closing time later than the start time.
4.  **Discovery and schedules.**
    *   Students see published events whose end time has not passed, earliest first. Past events are on a separate page.
    *   Each event page lists its published and finalized competitions with their start time, end time, venue and team size.
5.  **Individual registration.** This is finished and tested before any team work starts.
    *   A student can register alone while registration is open, if the competition's minimum team size is 1.
    *   A second registration for the same competition shows "You are already registered in this competition." It does not cause a server error.
6.  **Team registration.**
    *   A student creates a team, if the competition's maximum size is 2 or more, and receives a 6-character join code. Any member can see the code.
    *   Other students join with the code. When two students race for the last place, exactly one of them gets it.
    *   Any member can leave while registration is open. When the last member leaves, the team is deleted.
7.  **Check-in.**
    *   The organizer's scan page accepts three kinds of input:
        *   **manual token entry**, built and tested first,
        *   **a USB barcode scanner**, which types into the same box,
        *   **the laptop webcam**, which fills the same box.
    *   All three go through the same endpoint and the same service function, so the same checks apply to each.
    *   Scanning a code twice shows "already checked in". A code from another competition is rejected. Check-in outside the check-in window is rejected.
    *   The webcam only works when the page is opened at `http://localhost:5000` on the host laptop. This is a browser rule, explained in Risks & Mitigations.
8.  **Scoring and ranking.**
    *   Organizers enter one score per rankable entry (present, at or above the minimum size, and not marked "did not compete"), once the competition has started.
    *   A `RANK()` view ranks the entries. Tied entries share a rank (1, 1, 3), whichever direction wins.
    *   These entries are not ranked:
        *   absent entries,
        *   entries below the minimum team size,
        *   entries marked "did not compete". An organizer uses this when a present entry leaves or withdraws on the day.
    *   Finalizing is blocked while any rankable entry has no score.
9.  **Finalize.**
    *   One transaction does all of this:
        1.  checks the phase,
        2.  checks for missing scores,
        3.  inserts every certificate row,
        4.  sets the status to `finalized`.
    *   Either all of it happens or none of it does.
    *   Running it twice issues no extra certificates.
    *   Scores cannot be changed afterwards. Finalizing cannot be undone in the MVP.
10. **Certificates.**
    *   Every checked-in member of the competition can download a participation certificate.
    *   Checked-in members of entries ranked 1–3, including ties, also get a placement certificate.
    *   Each certificate is a PDF built at download time. It shows a 12-character verification code and has no QR code.
    *   A student cannot download another student's certificate.
11. **Required tests pass.**
    *   Every test listed in the [Verification Plan](#verification-plan) passes against a separate `eventflow_test` MySQL database.
    *   This includes the concurrency tests, which run against real MySQL.

### Should have

1.  **The `/verify/<code>` page.**
    *   It needs no login. It shows the participant's name, the competition, the certificate type, the rank (for placement certificates) and the date.
    *   It works **only on the host laptop**, because hosting is a non-goal. A teacher or examiner checks a certificate by typing its code into the app on that laptop.
2.  **CSV export.** Organizers can export the participants and results of a competition.
3.  **An audit log.** It records check-ins, score edits and finalizing.

### Could have

1.  **The "SQL explained" panel.** The results page shows the text of the ranking view.
2.  **An attendance counter.** The scan page refreshes its count every 3 seconds.
3.  **Admin reopen.** An admin can reopen a finalized competition, giving a reason that is logged.
    *   One transaction deletes the competition's certificate rows, sets the status back to `published` and clears `finalized_at`.
    *   Old verification codes then show "Not found". Finalizing again issues new ones.

**Cut order when time runs short:** cut Could 1, then Could 2, then Could 3, then Should 2, then Should 3, then Should 1. Never cut a Must item or a required test. Never start team work before the individual-registration tests pass.

## Non-Goals

These are listed so that an examiner does not count them as missing.

*   **Accounts:** email verification, notifications and self-service password reset.
*   **Hosting:** HTTPS, hosting on a server, scanning from other devices, and checking certificates from outside the host laptop.
*   **Other features:** payments, a public API and a single-page-app framework.
*   **Certificates:** a template editor (each certificate type has one fixed layout), QR codes on certificates, and revoking certificates. Removing certificates is only possible through the Could item "admin reopen".
*   **Teams:**
    *   There is no captain role, so no one owns a team.
    *   There is no invite-and-accept flow, no renaming, and no removing other members.
    *   Organizers and admins cannot edit team membership.
*   **Competition structure:**
    *   There are no sessions or rounds inside a competition.
    *   There are no stored workflow states beyond `draft`, `published` and `finalized`.
*   **Live updates:** real-time push (websockets).
*   **Judging:** weighted scoring criteria, multiple judges and a judge role.
*   **Reporting:** leaderboards, analytics, a ZIP of all certificates, and a database trigger that guards scores.
*   **Deleting data:** deleting events, competitions or users through the app. Users are deactivated instead.

## Open Questions and Decisions

*   **Deadline and development team size.** Neither is known yet. The M0–M7 roadmap in the [Detailed Implementation Plan](#detailed-implementation-plan) uses relative milestones with no dates.

### Resolved decisions

The author made each of these decisions on 2026-12-01. Codes in brackets, such as (S1), are finding IDs from `goldfish_review_report.md`.

| Decision | Outcome |
| --- | --- |
| Schedule data | `starts_at`, `ends_at` and `venue` are stored on each competition. |
| Discovery | Discovery is a list sorted by date, plus a past-events page. There is no search and no filtering. |
| Certificate kinds | Placed students get two certificates, one participation and one placement. The unique key is `(competition_id, user_id, kind)`. |
| Who gets a placement certificate | Only members who checked in. Absent members of a placed team get nothing. |
| Lifecycle (S1) | Only three statuses are stored: `draft`, `published` and `finalized`. The phases within `published` are worked out from the stored times. |
| Team captain (IC3) | Removed. Any member may leave, and the last member to leave deletes the team. |
| Reopen and revocation (Z3) | Not part of the MVP, so finalizing cannot be undone. Reopen is the Could item 3. Revocation is dropped. |
| Webcam scanning (C3) | It stays a Must item. Manual entry is built first, and all input methods share one backend check. |
| QR codes on certificates (F6) | Removed. The verification code stays, and `/verify` is a Should item that works only on the host laptop. |

## Critical User Journeys (CUJs)

Each CUJ can be run on the seed data with no setup clicks. The [seed](#7-sqlseedsql-create) lists which seeded competition supports CUJs 2–4; CUJ 1 creates its own competition and uses only the seeded admin and organizer accounts.

### CUJ 1: Admin sets up a competition

*   **Given:** the admin is logged in, and organizer 1 exists.
*   **When:** the admin does each of the following:
    1.  Creates an event and publishes it.
    2.  Adds a competition to the event: team size 1–3, higher score wins, a closing time 7 days from now, a start and end time after that, and a room.
    3.  Assigns organizer 1 and publishes the competition.
*   **Then:**
    *   The competition appears on the event page.
    *   Organizer 1 sees it at `/organizer` in the "registration" phase.
    *   Organizer 2 gets 404 on its pages.

### CUJ 2: Students register as a team

*   **Given:** registration is open for the seeded "Quiz Bowl" (team size 1–3), and students A and B are not registered in it.
*   **When:**
    1.  A creates the team "Team Nova" and receives a join code.
    2.  B enters the code.
*   **Then:**
    *   One entry exists with two members, and both members see the join code.
    *   Each member sees their own QR code on `/me/entries`.
*   **And:** if B then tries to register alone, B sees "You are already registered in this competition." The database is unchanged.

### CUJ 3: Organizer checks in, scores and finalizes

*   **Given:** the seeded "Robotics Relay" (team size 2–3, lower score wins) has the following:
    *   registration has closed,
    *   the competition has started,
    *   one team has checked in,
    *   one team has not checked in yet,
    *   one team will be absent,
    *   one entry is below the minimum size.
*   **When:** the organizer does each of the following:
    1.  Scans the waiting team's QR codes, typing one and reading one with the webcam.
    2.  Enters scores so that the two present teams tie.
    3.  Presses "Finalize" and accepts the confirmation.
*   **Then:**
    *   The tied teams share rank 1.
    *   The absent team and the undersized entry are not ranked.
    *   Checked-in members of the undersized entry still get participation certificates.
    *   Results become visible to students.
    *   Score edits are refused, and pressing Finalize again changes nothing.

### CUJ 4: Student downloads and checks a certificate

*   **Given:** the seeded "Poster Contest" is finalized, and student 1 placed first, tied with student 2.
*   **When:** student 1 opens "My certificates" and downloads both of their certificates.
*   **Then:**
    *   Two PDFs download, participation and placement. Each shows its verification code.
    *   Entering a code at `/verify/<code>` on the laptop (Should) shows the name, the competition, the type and the rank. It does not show an email address.
    *   Student 3 gets 404 when requesting student 1's certificate ID.

## Technical Plan (Architecture)

### Shape of the system

There is a single Flask application. It renders pages on the server and talks to one MySQL 8.4 database on the same laptop. There are no background workers, no cache, and no network services other than MySQL.

```text
 Browser (Jinja pages; small JS: scan.js + html5-qrcode)
    │  http://localhost:5000, session cookie, CSRF token on every POST
    ▼
 Flask app package  app/   (create_app; static files in app/static/)
    ├── blueprints   routes: read request → call service → render / JSON
    │     auth · events · registration · checkin · scoring · certificates · admin
    ├── services     all SQL, transactions and business rules
    │     accounts · events · registration · checkin · scoring · certificates · errors
    ├── db.py        one PyMySQL connection per request (flask.g);
    │                transaction(): BEGIN … COMMIT / ROLLBACK; MySQL-error helper
    ├── pdf.py       fpdf2: certificate row → PDF bytes
    └── cli.py       flask --app app reset-db, flask --app app check
    ▼
 MySQL 8.4 (InnoDB, utf8mb4, REPEATABLE READ — the default)
    tables: users, events, event_organizers, competitions, entries,
            entry_members, scores, certificates, audit_log (Should)
    views:  v_entry_total → v_ranking
```

**Layering rules:**

*   Routes never contain SQL.
*   Services never read `request` and never render templates.
*   Every write goes through `db.transaction()`.

### Data model

All tables use InnoDB and utf8mb4.

*   **Foreign keys** all use `ON DELETE RESTRICT`. The leave flow deletes a member row before it deletes an empty entry, so no flow needs a cascade.
*   **Users** are deactivated (`is_active = 0`), never deleted.
*   **The full column list** with types, NULL rules, defaults and constraint names is in [item 5 of the Detailed Implementation Plan](#5-sqlschemasql-create).

| Table | What it holds |
| --- | --- |
| `users` | Accounts. Each has a role: `admin`, `organizer` or `student`. Each email is unique. |
| `events` | A dated occasion with a main venue and its own `starts_at` and `ends_at`, which discovery filters on. Its status is `draft` or `published`. |
| `event_organizers` | Which organizer runs which event. An organizer's permission comes from this row, not from their role alone. |
| `competitions` | One contest inside an event. It stores:<ul><li>times: `registration_closes_at`, `starts_at`, `ends_at`</li><li>size limits: `min_size`, `max_size`</li><li>`higher_wins`</li><li>`venue`</li><li>`status`: `draft`, `published` or `finalized`</li><li>`finalized_at`</li></ul> |
| `entries` | One registration. `team_name` and `join_code` are NULL for an individual. `did_not_compete` is set by an organizer. |
| `entry_members` | Who is in each entry. It holds:<ul><li>a copy of `competition_id`, kept consistent with the entry by a composite foreign key</li><li>`UNIQUE(competition_id, user_id)`: one entry per student per competition</li><li>a unique 16-character `qr_token`</li><li>`checked_in_at` and `checked_in_by`</li></ul> |
| `scores` | One score per entry. "Unscored" is a missing row. Alternative L explains why scores are not stored on `entries`. |
| `certificates` | One row per issued certificate:<ul><li>`kind` is `participation` or `placement`</li><li>a unique 12-character `verification_code`</li><li>`issued_at`</li><li>`UNIQUE(competition_id, user_id, kind)`</li></ul>The rank is not copied in: after finalizing, scores cannot change, so `v_ranking` always gives the rank. |
| `audit_log` (Should) | An append-only log written by the application inside the same transaction as the action it records. |

**Two views hold all of the results logic:**

*   **`v_entry_total`** has one row per entry. It joins `competitions` to bring in `higher_wins` and `min_size`. Each row has these columns:
    *   `total`: the score, or NULL when unscored.
    *   `member_count`.
    *   `is_present`: at least one member is checked in.
    *   `is_eligible`: `member_count >= min_size`. `member_count` counts **registered** members, not checked-in ones (author decision, 2026-12-01): a team that registered enough members is ranked even if fewer turn up.
    *   `did_not_compete`.
    *   `rankable`: present AND eligible AND NOT `did_not_compete`.
*   **`v_ranking`** has one row per entry that is `rankable` and has a score, with one added column:

    ```text
    entry_rank = RANK() OVER (PARTITION BY competition_id
                              ORDER BY CASE WHEN higher_wins THEN -total ELSE total END)
    ```

    The results pages, finalize and CSV export all read this view. The direction comes from a `CASE` on a stored column, so no SQL text is built at run time.

### Competition lifecycle and phases

Only three statuses are stored. The phases inside `published` are worked out from the stored times and MySQL's `NOW()`. For every **write**, `NOW()` is read after the competition lock is granted (see [Concurrency and transactions](#concurrency-and-transactions)). Page loads work out the phase from `NOW()` in an autocommit read, for display and read access only.

```text
  draft ──publish (admin)──▶ published ──finalize() (assigned organizer or admin)──▶ finalized
                                                                     │
                        Could 3: reopen (admin) ◀───────────────────┘
                        (published, certificates deleted)
```

Every competition is in exactly one **phase**. The phase is stored for `draft` and `finalized`, and worked out from the stored times for `published`:

| Phase | Condition |
| --- | --- |
| `draft` | `status = 'draft'` |
| `registration` | `status = 'published'` AND `NOW() < registration_closes_at` |
| `check_in` | `status = 'published'` AND `registration_closes_at <= NOW() < starts_at` |
| `in_progress` | `status = 'published'` AND `NOW() >= starts_at` |
| `finalized` | `status = 'finalized'` |

```text
      registration_closes_at          starts_at
 ─────────────┼──────────────────────────┼──────────────────────────────────▶ time
  registration │        check_in          │            in_progress
```

`ends_at` is shown on the schedule only. No action is refused because `ends_at` has passed, and finalizing before `ends_at` is allowed. This is intended: organizers finish when the competition actually finishes.

The flows below name these phases exactly. `/organizer` and the CUJs show the same phase names.

| Action | Allowed in phase | Who |
| --- | --- | --- |
| Register, create a team, join, leave | `registration` | Student |
| Check in | `check_in` or `in_progress` | Assigned organizer, admin |
| Enter a score, set or clear "did not compete" | `in_progress`, for a rankable entry (scores) or a present, eligible entry ("did not compete") | Assigned organizer, admin |
| Finalize | `in_progress`, AND every rankable entry is scored | Assigned organizer, admin |
| See results (live) | `in_progress` | Assigned organizer, admin |
| See results (final) | `finalized` | Everyone logged in |

**Results page access** (`GET /competitions/<id>/results`):

| Phase | Student or unassigned organizer | Assigned organizer or admin |
| --- | --- | --- |
| `draft`, `registration`, `check_in` | 404 | 404 |
| `in_progress` | 404 | 200 |
| `finalized` | 200 | 200 |

Every page a student can reach by URL (event detail, results, registration actions) treats a `draft` competition as not found (404). Reads use `events.visible_competition(user, competition_id)`; writes use `db.competition_transaction`.

**Status changes:**

*   **Draft to published.**
    *   Only an admin can do this.
    *   The parent event must already be published.
    *   `registration_closes_at` must be in the future. Otherwise registration would never open, and the admin sees "Set a future registration closing time before publishing."
*   **Published to finalized.**
    *   This happens only through `finalize()`. The publish route cannot set `finalized`.
*   **Publishing twice.** Publishing a competition that is not `draft`, or an event that is already published, raises `WrongPhase`.
*   **No other changes exist in the MVP.**
    *   There is no unpublishing and no going back to draft.
    *   Finalized is the final state. The only exception is Could 3 (reopen).
*   **Publishing an event.**
    *   Only an admin can do this. It is one-way.
    *   Students see only published events, and only the published and finalized competitions inside them.

**What can be edited, and when (admin only):**

*   **While `draft`:** every field.
*   **While `published`:**
    *   The title, description and venue can still be changed.
    *   The three times can be changed only while the CHECK constraints still hold, **and phases may only move forward**:
        *   This rule covers `registration_closes_at` and `starts_at`. `ends_at` is display-only, so it can be changed to any value the CHECK constraints allow.
        *   **Unchanged first:** for every time field, the server truncates the stored value to the minute and compares it with the submitted value. If they are equal, the field is unchanged and skipped. This stops a title-only edit from tripping the rules below because the form drops seconds.
        *   For `registration_closes_at` and `starts_at`: a time that has already passed (`<= NOW()`) cannot be changed. The edit form renders it `disabled`, so it is not submitted. If a different value arrives anyway (a stale form), the server raises `TimeLocked` ("That time has already passed; reload the page.").
        *   For `registration_closes_at` and `starts_at`: a changed future time must move to another **future** time (`> NOW()`). A time field absent from the submission (a `disabled` field) is treated as unchanged. Moving it to now or into the past raises `TimeLocked`.

        Checking against `NOW()` under the competition lock means registration can never reopen after check-in or scoring has started. Otherwise registration could reopen, scored entries could change shape, and `leave` could hit a scored entry.
    *   To close registration early, the admin presses **"Close registration now"** and confirms a browser `confirm()` prompt. That sets `registration_closes_at = NOW()` in SQL under the lock, which is allowed only in the `registration` phase. A minute-precision form value can't express "now", so this is a separate action.
    *   `min_size`, `max_size` and `higher_wins` are frozen at publish, so existing teams can never break their own limits.
*   **While `finalized`:** nothing.

### Concurrency and transactions

There is one rule for every write that depends on a competition's state. That covers:

*   registering, creating a team, joining and leaving,
*   check-in,
*   entering a score and marking "did not compete",
*   finalizing,
*   an admin editing or publishing a competition,
*   reopening (Could 3).

**The rule:**

Every such write opens its transaction with **`db.competition_transaction(competition_id, viewer_role)`**, a context manager that performs steps 1–3 below and only then yields `(cursor, row)`. A service therefore cannot run any statement inside the transaction before the lock. Writes that do not depend on a competition use plain `db.transaction()`.

1.  `BEGIN` (through `db.transaction()`).
    *   The connection is opened with `pymysql.connect(..., autocommit=True)`, so between transactions no read holds a snapshot or a metadata lock.
    *   `transaction()` refuses to nest: it raises `RuntimeError` if a transaction is already open on the connection. An inner `BEGIN` would silently commit the outer transaction.
    *   `db.query()` and `db.query_one()` raise `RuntimeError` if called while a transaction is open, so a read helper can never become a plain `SELECT` inside a write transaction.
2.  The first statement locks the competition row: `SELECT id FROM competitions WHERE id = %s FOR UPDATE`.
3.  The next statement reads the row and the clock together: `SELECT status, registration_closes_at, starts_at, …, NOW() AS now FROM competitions WHERE id = %s`.
    *   It runs after the lock is granted, so `now` is the time after any wait for the lock. MySQL's `NOW()` is fixed when a statement starts, so a `NOW()` inside the locking statement would be the time *before* the wait.
    *   The phase is worked out from this row.
4.  Every other check that decides whether the write is allowed comes next, inside the same transaction. These checks cover member counts, presence and missing scores.
5.  The write runs, then `COMMIT`. On any exception, `ROLLBACK` runs and the **original** error is raised again. If the rollback itself fails (for example the connection was lost), that failure is suppressed, the connection is closed and dropped from `flask.g`, and the original error is still the one raised.

**Why the checks see current data under REPEATABLE READ:**

*   InnoDB gives a transaction its read snapshot at that transaction's first plain (non-locking) `SELECT`, not at `BEGIN`.
*   In every write transaction, the first statement is the locking read in step 2. It returns only after any other transaction holding that competition's lock has committed.
*   The snapshot is therefore taken at step 3, after that commit. Plain reads in steps 3 and 4, such as a `SELECT COUNT(*)`, then see the other transaction's new rows.
*   Two things would break this, and both are forbidden:
    *   reusing a transaction that has already read something,
    *   running a plain `SELECT` before the lock.
*   Both are prevented by structure: `competition_transaction` starts a fresh transaction (the connection is in autocommit and `transaction()` refuses to nest, so no earlier transaction or snapshot can exist) and takes the lock before it hands out a cursor, and `db.query()` refuses to run inside a transaction. The `test_setup.py` tests check the autocommit setting, rollback and the `query()` guard; the [concurrency tests](#verification-plan) (not yet run) check the lock in `join_team`, `scan` and `set_score`.

**Lock order:**

*   A transaction locks one competition row explicitly. Statements that follow it also take InnoDB row and gap locks implicitly: the writes do, and so do the `INSERT … SELECT` statements in finalize. These are always taken after the competition lock. Any deadlock that still occurs becomes `TryAgain`.
*   Writes that don't depend on a competition (users, events, organizer assignment) never lock competition rows.
*   Every competition-dependent write therefore runs one at a time per competition. Implicit row and gap locks (for example the finalize `INSERT … SELECT` scanning `scores`, which has no `competition_id`) can still make writes in two different competitions wait for each other or deadlock. This is rare at school scale and ends as `TryAgain`.
*   If MySQL still reports a deadlock (1213) or a lock-wait timeout (1205), the transaction rolls back and the user sees "Please try again."
*   A foreign-key refusal (1451, "row is referenced") should be impossible, because phases only move forward. If it does happen, it is mapped to `ConstraintViolated` ("This record is still in use."), not a 500.

**Autocommit for reads:** reads outside `transaction()`, such as page loads and `current_user()`, run in autocommit. Each one commits straight away, so it holds no snapshot or metadata lock that could later block `reset-db` or a write.

### Key flows

Every flow below follows the Concurrency and transactions rule. **"Lock the competition"** means the flow's transaction is opened with `db.competition_transaction(competition_id, viewer_role)`, which:
1.  runs steps 1–3 of the rule,
2.  yields the cursor and the row together with `now` and `phase`,
3.  raises `NotFound` if the competition does not exist, or if it is a `draft` and the caller is a student.

**Refusals map to error classes like this:**
*   **Wrong phase for a registration action** (register, create a team, join, leave): `RegistrationClosed`.
*   **Wrong phase for any other action:** `WrongPhase`. Check-in is the exception: `scan` returns the result `closed` instead of raising.
*   **Unknown competition or entry, or a caller who is not a member:** `werkzeug.exceptions.NotFound`, raised from the service and shown as 404. A join code that matches no team raises `InvalidJoinCode` instead.

**Register alone:** `registration.register_individual`

1.  Lock the competition.
2.  Check that the phase is `registration`. Otherwise raise `RegistrationClosed`.
3.  Check that `min_size = 1`. Otherwise raise `TeamRequired`.
4.  Insert an entry with `team_name` and `join_code` set to NULL.
5.  Insert the member with a new `qr_token`.
6.  If MySQL rejects an insert with a duplicate (1062): on `uq_members_comp_user`, raise `AlreadyRegistered`; on `uq_members_token`, raise `TryAgain`.

**Create a team:** `registration.create_team`

1.  Lock the competition.
2.  Check that the phase is `registration`. Otherwise raise `RegistrationClosed`.
3.  Check that `max_size >= 2`. Otherwise raise `IndividualOnly`.
4.  Insert an entry with the team name and a new join code.
5.  Insert the creator as its first member.
6.  Handle duplicate errors (1062) by the name of the key that failed:
    *   `uq_entries_team_name`: raise `TeamNameTaken`.
    *   `uq_members_comp_user`: raise `AlreadyRegistered`.
    *   `uq_entries_join_code` or `uq_members_token`: raise `TryAgain`. There is no retry loop (see Alternative N).

**Join a team:** `registration.join_team`

1.  **Before the transaction:** look up the entry by its join code with an autocommit read, to learn its `competition_id`. If no entry has that code, raise `InvalidJoinCode`.
2.  **Inside the transaction:**
    1.  Lock that competition.
    2.  Check that the phase is `registration`. Otherwise raise `RegistrationClosed`.
    3.  Read the entry again by its join code **and** the locked `competition_id`. If no such entry exists any more, raise `InvalidJoinCode`.
    4.  If the student already has a row in `entry_members` for this competition, raise `AlreadyRegistered` (checked before the count, so a full team does not hide this message).
    5.  Count the entry's members. This is a plain `SELECT` after the lock, so it sees current data.
    6.  If the count has reached `max_size`, raise `TeamFull`.
    7.  Insert the member with a new `qr_token`.
    8.  As a backstop, if MySQL rejects the insert with a duplicate (1062) on `uq_members_comp_user` **or on `PRIMARY`** (the student is already in this team, so both keys clash and InnoDB reports `PRIMARY` first), raise `AlreadyRegistered`. On `uq_members_token`, raise `TryAgain`.

**General rule:** any lookup needed to find *which* competition to lock (by join code or by entry ID) runs as an autocommit read before `BEGIN`. Its result is checked again after the lock. A lookup never runs as a plain `SELECT` inside the transaction before the lock.

**Leave:** `registration.leave`. Individuals and team members use the same flow.

1.  Before `BEGIN`, look up the entry's `competition_id` by its ID. If there is no such entry, raise `NotFound`.
2.  Lock the competition.
3.  Check that the phase is `registration`. Otherwise raise `RegistrationClosed`.
4.  Delete the caller's own `entry_members` row. If no row was deleted, the caller is not a member, so raise `NotFound`.
5.  If the entry now has no members, delete the entry.

No one can remove another member.

**Check-in:** `checkin.scan`

1.  Normalize the token: `strip().upper()`. If it is not exactly 16 hex characters, return `unknown` straight away, without touching the database.
2.  Lock the competition.
3.  Check that the phase is `check_in` or `in_progress`. Otherwise return `closed`.
4.  Run `UPDATE entry_members SET checked_in_at = NOW(), checked_in_by = %s WHERE qr_token = %s AND competition_id = %s AND checked_in_at IS NULL`.
5.  If one row changed, return `ok` with the member's name and team name, so the organizer can compare them with the person in front of them.
6.  If no row changed, a follow-up `SELECT` decides which of these to return:
    *   `unknown`: no member has that token.
    *   `wrong_competition`: the token belongs to another competition.
    *   `already`: the member is already checked in, with the time.

Check-in is not refused for entries below the minimum size. Those entries are never ranked (see `v_entry_total`).

**Enter a score:** `scoring.set_score`

1.  Lock the competition.
2.  Check that the phase is `in_progress`. Otherwise raise `WrongPhase`.
3.  If the entry does not exist or belongs to another competition, raise `NotFound`. If it belongs to this competition but is not `rankable`, raise `NotRankable`.
4.  Write the score with `INSERT INTO scores … VALUES (…) AS new ON DUPLICATE KEY UPDATE value = new.value, entered_by = new.entered_by`.

**Set or clear "did not compete":** `scoring.mark_did_not_compete(user, competition_id, entry_id, flag)`

1.  Lock the competition.
2.  Check that the phase is `in_progress`. Otherwise raise `WrongPhase`.
3.  If the entry does not exist or belongs to another competition, raise `NotFound`. If it is absent or below the minimum size, raise `NotRankable`: it is already unranked, so the flag would mean nothing.
4.  Set `did_not_compete` to the flag.
    *   The flag can be cleared again until finalizing.
    *   An existing `scores` row is kept but ignored while the flag is set, because the entry is not rankable. Clearing the flag brings that score back into the ranking.
5.  Checked-in members of a "did not compete" entry still get participation certificates. This is intended: they attended.

**Finalize:** `scoring.finalize`. This is one transaction, so it fully succeeds or fully fails. Because it cannot be undone, the Finalize button asks for a browser `confirm()` that states the number of ranked entries and certificates **as of page load** (from the scoreboard data). Check-ins made after the page loaded can change the final count.

1.  Lock the competition.
2.  Check that the phase is `in_progress`. Otherwise raise `WrongPhase`. A second press of Finalize stops here, because the phase is then `finalized`.
3.  If any rankable entry has no score, raise `UnscoredEntries` and list those entries.
4.  Insert the participation certificates:

    ```sql
    INSERT INTO certificates (competition_id, user_id, entry_id, kind, verification_code)
    SELECT competition_id, user_id, entry_id, 'participation', UPPER(HEX(RANDOM_BYTES(6)))
    FROM entry_members
    WHERE competition_id = %s AND checked_in_at IS NOT NULL
    ```

5.  Insert the placement certificates the same way, selecting from `entry_members` joined to `v_ranking` on `entry_rank <= 3`.
    *   It still requires `checked_in_at IS NOT NULL`.
    *   It filters on both `entry_members.competition_id = %s` and `v_ranking.competition_id = %s`.
6.  Run `UPDATE competitions SET status = 'finalized', finalized_at = NOW() WHERE id = %s AND status = 'published'`. If the number of changed rows is not 1, raise `FinalizeFailed`, which rolls back everything.
7.  Commit.

There is no `INSERT IGNORE` and no retry. Step 2 stops a second run. `UNIQUE(competition_id, user_id, kind)` and `UNIQUE(verification_code)` are kept as backstops. If an insert would violate either key, MySQL raises a duplicate error (1062). `finalize` catches any `pymysql.err.IntegrityError` **inside** its `with db.competition_transaction(...)` block and raises `FinalizeFailed`, so `transaction()` rolls back the whole finalize, including the status change. The user then sees "Finalize failed; nothing was changed. Try again." Alternative N explains why there is no retry.

**Certificate download:** `GET /certificates/<int:id>.pdf`

1.  The route calls `certificates.get_for_download(user, cert_id)`.
2.  The service raises `NotFound` unless the row's `user_id` is the current user or the current user is an admin.
3.  For a placement certificate, read its rank from `v_ranking`.
4.  `pdf.build_certificate(row, rank)` draws the fixed layout: name, competition, event, competition date, kind, rank (placement only) and verification code. There is no QR code.
5.  Return the PDF bytes. Nothing is written to disk.

### Permissions

| Check | Where | Result on failure |
| --- | --- | --- |
| Logged in | `login_required` | Redirect to `/login`, or JSON 401 for a JSON request |
| Role | `role_required(*roles)`, applied before any event check | 403 |
| Assigned to the event (organizer) or admin | `events.require_manager(user, event_id)`, called by the route before the service. **Competition routes take only `competition_id` in the URL.** The route reads that competition's `event_id` from the database and passes it to `require_manager`. An `event_id` is never taken from the request for a competition action. The service also checks that every `entry_id` belongs to the locked competition. | 404 |
| Owns the entry or certificate (an admin may read any certificate) | Inside the service query, for example `certificates.get_for_download(user, cert_id)` uses `WHERE id = %s AND (user_id = %s OR %s = 'admin')` | 404 |
| CSRF token present | Flask-WTF `CSRFProtect` on every POST. `fetch` sends it in the `X-CSRFToken` header. | 400 |

*   **Logins.** These use Flask's signed session cookie. `session.clear()` runs on login and on logout.
*   **Deactivated users.** A deactivated user is logged out on their next request.
*   **SQL.** Every SQL statement uses PyMySQL `%s` parameters, and no SQL text is built at run time.

### Error handling

*   **Rule errors.** Every expected rule failure raises a subclass of `ServiceError(message, field=None)`. These classes live in `app/services/errors.py`.
*   **Telling a JSON request apart.** A request counts as a JSON request when `request.accept_mimetypes.best == "application/json"`. `scan.js` sets that header.
*   **One app-level handler per error type.** Each one checks that rule first:

    | Error | JSON request | Normal request |
    | --- | --- | --- |
    | `ServiceError` | `{"error": message}`, status 409 | `flash(message, "error")`, then a 302 redirect to `request.referrer`, or to `/` if there is no referrer. All form errors are flashed at the top of the page. There are no per-field error messages. |
    | 403 | `{"error": "Forbidden"}`, status 403 | `errors/403.html`, status 403 |
    | 404 (`werkzeug.exceptions.NotFound`) | `{"error": "Not found"}`, status 404 | `errors/404.html`, status 404 |
    | `CSRFError` | `{"error": "Session expired; reload the page"}`, status 400 | `errors/400.html`, status 400 |
    | Not logged in | `{"error": "Logged out"}`, status 401 | 302 redirect to `/login` |
    | Database down (2003, 2006, 2013) | `{"error": "Database unavailable"}`, status 503 | `errors/db_down.html`, status 503 |

    `CSRFProtect` runs before `login_required`, so an expired session on a `fetch` POST gets the 400, or the 401 if the CSRF token is still valid. `scan.js` treats both as "reload the page and log in". `errors/db_down.html` is a standalone page that does not extend `base.html`, so rendering it never touches the database.

    Every handler returns `(body, status)`. A `ServiceError` is only raised from POST handlers, so the redirect cannot loop.
*   **MySQL errors.** These are classified by **error number (`e.args[0]`) and constraint name**. The exception class is used only to catch them. This was checked against the source of PyMySQL 1.2.4:
    *   1062 (duplicate key) and 1451 (row is referenced) are raised as `IntegrityError`.
    *   3819 (CHECK violated) is raised as `OperationalError`. So are connection loss (2003, 2006, 2013), deadlock (1213) and lock-wait timeout (1205).
*   **`db.mysql_error(e)`** returns `(errno, constraint_name)`. It parses MySQL's message:
    *   for 1062, the **last** `for key '…'` in the message, with the `table.` prefix removed,
    *   for 3819, `Check constraint 'chk_name' is violated.`
*   **What `transaction()` does with each error.** On any exception it rolls back, then re-raises:
    *   1213 or 1205 become `TryAgain`.
    *   3819, or 1062 whose constraint is in `CONSTRAINT_MESSAGES`, become `ConstraintViolated(message)`, using the message from the map.
    *   1451 becomes `ConstraintViolated("This record is still in use.")`.
    *   A 3819 whose constraint is not in the map becomes `ConstraintViolated("That value breaks a database rule.")`.
    *   Anything else is re-raised unchanged.
*   **Specific duplicate errors.** A service that needs a specific error class catches the `IntegrityError` *inside* its `with db.competition_transaction(...)` (or `with transaction()`) block and raises its own `ServiceError`: `AlreadyRegistered`, `TeamNameTaken`, `TryAgain` for a clashing join code or QR token, and `FinalizeFailed` in `finalize`.
*   **Connection failures** (2003, 2006, 2013) render `errors/db_down.html`: "MySQL is not running. Open an Administrator terminal and run `net start MySQL84`." Every other `OperationalError` is re-raised and shows as a 500.

### Libraries and setup

| Purpose | Choice | Why |
| --- | --- | --- |
| Web framework | Flask 3.x | Required. |
| Database driver | `pymysql[rsa]==1.2.4` | Pure Python, so it installs on Windows without a compiler. The `rsa` extra provides `cryptography`, which MySQL 8.4's default login method (`caching_sha2_password`) needs. Version 1.2.4 is the one whose error mapping was checked. |
| CSRF | Flask-WTF `CSRFProtect` | Adds and checks a CSRF token on every POST, including `fetch` calls, with no custom code. |
| PDF | fpdf2, with DejaVu Sans fonts | Pure Python. Its built-in fonts only cover Latin-1, so DejaVu is needed for names such as "Łukasz Dvořák". |
| QR images | `qrcode[pil]` | Only for each member's check-in QR code on `/me/entries`. |
| Webcam decoding | html5-qrcode 2.3.8, stored in `app/static/vendor/` | Provides the `Html5Qrcode` class with `start`, `pause` and `resume`. |
| Styling | Tailwind CSS v4 standalone CLI | The built `app/static/css/output.css` is committed, so neither internet nor Node.js is needed. |
| Settings | python-dotenv | Reads `.env`. |
| Tests and lint | pytest, ruff | Both are listed in `requirements.txt`. |

Exact versions are pinned in `requirements.txt` with `pip freeze` at the end of M0. `pymysql` is pinned up front. `flask --app app check` is the only health check, and nothing pings the database during app startup.

## Risks & Mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Team registration takes longer than planned. | Later milestones slip. | <ul><li>No captain role.</li><li>One `leave` flow shared by individuals and teams.</li><li>Individual registration is finished and tested (M3a) before team work starts (M3b).</li><li>The cut order never touches Must items.</li></ul> |
| The webcam is blocked outside `localhost`. | Webcam scanning fails if the page is opened at `http://192.168.x.x`. | <ul><li>Browsers only allow camera access in a secure context: HTTPS, `localhost` or `127.0.0.1`.</li><li>The scan page detects when `navigator.mediaDevices` is missing and says so.</li><li>Typed and USB input always work.</li><li>The README states the limit.</li></ul> |
| Concurrent writes. | Teams over their limit, or check-ins and scores written after finalize. | <ul><li>The Concurrency and transactions rule.</li><li>Concurrency tests against real MySQL.</li></ul> |
| `reset-db` wipes data. | Every registration and score is lost. | <ul><li>A y/N confirmation that `--yes` skips.</li><li>Tests refuse to run on any database whose name does not end in `_test`.</li><li>There is no production data by design.</li></ul> |
| The demo breaks on the day. | A failed assessment demo. | <ul><li>Seed times are relative to `NOW()` at the moment `reset-db` runs, so run `flask --app app reset-db --yes` shortly before the demo (Quiz Bowl's registration stays open for 7 days after a reset).</li><li>`reset-db --yes` restores the demo state.</li><li>`flask --app app check` shows what is broken.</li><li>The demo is rehearsed with Wi-Fi off before the assessment.</li></ul> |
| Codes are guessed. | Someone joins a team or forges a check-in by guessing a code. | <ul><li>Join codes have about 10^9 values, QR tokens 2^64 and verification codes 2^48. There is no rate limiting; at school scale this is accepted.</li><li>Other security and scale limits are in [Non-Functional Requirements](#non-functional-requirements).</li></ul> |
| MySQL errors are misread. | The wrong message is shown, or a lost connection looks like a CHECK failure. | <ul><li>Errors are matched by number and constraint name, not exception class.</li><li>The mapping was checked by reading `pymysql/err.py` in PyMySQL 1.2.4.</li></ul> |

## Non-Functional Requirements

*   **Security.**
    *   Passwords are at least 8 characters and hashed with scrypt.
    *   The session cookie uses Flask's `HttpOnly` default and is set to `SameSite=Lax`.
    *   CSRF protection covers every POST.
    *   All SQL is parameterized.
    *   Ownership failures return 404.
    *   Secrets are kept only in `.env`, which git ignores.
    *   `/verify` never shows email addresses.
*   **Time.**
    *   Times are stored as `DATETIME` in the laptop's local time.
    *   Every check that compares a stored time with the current time uses MySQL's `NOW()`. For writes it is read after the competition lock; for page loads it is read in an autocommit query. Python's clock is never used for these checks.
    *   Changing the laptop's clock or time zone during the demo moves every phase. This risk is accepted; do not change the clock after `reset-db`.
*   **Text.**
    *   The default collation, `utf8mb4_0900_ai_ci`, ignores case and accents. This is intended for `team_name`, so "Team Nova" clashes with "team nova". `email` uses `utf8mb4_0900_as_ci` instead (M1 review): case still does not matter, but `josé@…` and `jose@…` are different accounts.
    *   Tokens and join codes are stored in upper case and normalized to upper case on input, so the collation has no effect on them.
*   **Performance.**
    *   There is no performance target beyond school scale (hundreds of users). One connection per request, no pool, no cache.
    *   Building a PDF is expected to take under 1 second on the demo laptop; this is an expectation, not a tested requirement.
*   **Rollout.** None. `flask --app app reset-db` is the only way to upgrade or recover.

## Alternatives Considered

The brainstorm and drafting record is in [`concepts_brief.md`](../../concepts_brief.md). Each entry below states the trade-off that decided it.

### Lifecycle and data model

#### A. Store every phase as a status (`draft → registration → closed → scoring → finalized`)
*   **Cons:**
    *   "Registration open" would be stored twice, once as the status and once as `registration_closes_at`.
    *   Every transition would need its own button, permission rule and test.
*   **Decision:** Phases are worked out from the stored times while the competition row is locked. Only `draft`, `published` and `finalized` are stored.

#### B. Separate tables for individual and team registrations
*   **Cons:**
    *   Every query needs two branches.
    *   No single constraint can stop a student entering both alone and in a team.
*   **Decision:** The shared `entries` and `entry_members` tables need one code path, and `UNIQUE(competition_id, user_id)` enforces the rule.

#### C. A stored team captain with handover
*   **Cons:**
    *   It needs a handover rule, a "last member" branch, a route, a template branch and a test.
    *   It adds to the riskiest part of the project.
*   **Decision:** There is no captain. Any member may leave, and the last member to leave deletes the team.

#### D. A stored rank column
*   **Cons:** It goes out of date whenever a score changes.
*   **Decision:** `v_ranking` works the rank out from the current scores every time.

#### E. `DENSE_RANK()`
*   **Cons:** After a two-way tie for first, the next entry would show as "2nd" (1, 1, 2). Competitions normally announce 1, 1, 3.
*   **Decision:** `RANK()` matches the usual placing convention.

#### F. FLOAT scores
*   **Cons:** Rounding can make equal scores compare as unequal, which silently breaks ties.
*   **Decision:** `DECIMAL(8,2)` stores values with up to 2 decimal places exactly. The form rejects scores with more than 2 decimal places (see Input validation), so nothing is rounded silently.

#### G. Enforce team size with a CHECK constraint or a trigger
*   **Cons:**
    *   A CHECK constraint sees one row only, so it cannot count members.
    *   A trigger hides the rule from someone reading the services.
*   **Decision:** The service counts members after locking the competition, and the race test exercises it.

#### H. Schedule slots in a separate table, or times stored on the event only
*   **Cons:**
    *   Slots add a join and a form that nothing uses, and they partly reverse the "no sessions" non-goal.
    *   Event-only times cannot show different rooms for different competitions.
*   **Decision:** Times and venue are columns on `competitions`.

#### I. Discovery with filters or text search
*   **Cons:**
    *   Filters need a category column and a WHERE clause built from optional inputs.
    *   MySQL FULLTEXT search skips short and common words.
*   **Decision:** At school scale, a list sorted by date is enough.

#### J. Copy the rank and score onto each certificate
*   **Cons:**
    *   It duplicates facts that `v_ranking` already provides.
    *   The copy was only needed if results could change after finalizing.
*   **Decision:** Finalizing cannot be undone in the MVP, so the rank is read from `v_ranking`.

#### K. Cascading deletes on historical data
*   **Cons:** Deleting a user or a competition would silently remove its scores and certificates.
*   **Decision:**
    *   Deletes are `RESTRICT` everywhere.
    *   Users are deactivated, not deleted.

#### L. Move the score onto `entries`
*   **Cons:** Students and organizers would write to the same row, and "unscored" would become a NULL column instead of a missing row.
*   **Decision:** `scores` stays a separate table, keyed by `entry_id`.

### Finalize, certificates and QR codes

#### M. `INSERT IGNORE` to make finalize safe to run twice
*   **Cons:**
    *   It silently skips any row that breaks a unique key, including a clashing `verification_code`, so that student loses a certificate.
    *   It also turns some other errors into warnings.
*   **Decision:** Use a plain `INSERT … SELECT`. The status check made while the competition is locked stops a second run. Any duplicate rolls back the whole finalize.

#### N. Retry when a random code clashes
*   **Cons:** A clash is negligible: 2^48 verification codes for hundreds of certificates, and about 10^9 join codes for tens of teams. A retry loop would be code that never runs.
*   **Decision:** Roll back and ask the user to try again.

#### O. Build PDF files when finalizing, or in a trigger
*   **Cons:**
    *   Writing files during a transaction can leave things half done.
    *   Stored files can go out of date.
*   **Decision:** Certificates are rows. The PDF is built when someone downloads it.

#### P. Reopening and revocation in the MVP
*   **Cons:**
    *   It needs a `revoked_at` column, revoked checks and a second way of finalizing.
    *   All of that would shape the Must design for a Could feature.
*   **Decision:** Finalizing cannot be undone in the MVP. Could 3 reopens by deleting the certificate rows.

#### Q. A QR code on each certificate pointing to `/verify`
*   **Cons:**
    *   Any phone can scan the QR code, but the link points at `localhost`, so it only opens on the host laptop.
    *   If `/verify` is cut, the QR code points at a missing page.
*   **Decision:** Each certificate prints only its verification code, and the code is checked on the laptop.

#### R. Signed QR tokens (itsdangerous) or sequential IDs for check-in
*   **Cons:**
    *   Signed tokens are 60–100 characters long. The QR code becomes denser and decodes less reliably.
    *   Sequential IDs can be guessed.
*   **Decision:** A random 16-character uppercase hex token, stored with a UNIQUE constraint.

#### S. One QR code per student, or one per team
*   **Cons:**
    *   With one code per student, a leaked screenshot works in every competition that student entered.
    *   With one code per team, a single scan marks absent teammates as present.
*   **Decision:** Each member of each entry gets their own token.

#### AB. Other ways to stop concurrent writes from conflicting
*   **Options weighed:**
    *   **READ COMMITTED isolation** (one `SET SESSION` per connection): every plain read after the lock sees the latest committed data, so snapshot timing would not matter (checks must still come after the lock).
    *   **SERIALIZABLE:** turns every plain read into a shared lock, which causes far more lock waits and deadlocks.
    *   **`GET_LOCK('competition:<id>')`:** a named lock outside InnoDB; it is not released by `ROLLBACK`, so an error path could leave it held.
    *   **Optimistic version column on `competitions`:** every child insert (a new member, a score) would have to bump it, or it would miss the new rows.
*   **Cons of the chosen rule:** under REPEATABLE READ it depends on taking the snapshot after the lock, so two coding mistakes would break it (see Concurrency and transactions).
*   **Decision:** Keep MySQL's default REPEATABLE READ with the competition row lock. The ordering is enforced by structure (`competition_transaction` locks before it yields a cursor; `query()` refuses to run inside a transaction) and is covered by the concurrency tests in the Verification Plan (not yet run). If those tests ever show a stale read that the code cannot prevent, switching the connection to READ COMMITTED is the fallback; it needs no other design change.

### Permissions and auditing

#### T. Full role-based access control tables
*   **Cons:** It needs two more tables and their joins, for three fixed roles.
*   **Decision:** A role ENUM, plus the `event_organizers` table.

#### U. Role checks only, with no event assignment
*   **Cons:** An organizer could reach any event by editing the ID in the URL.
*   **Decision:** `require_manager` checks the organizer's `event_organizers` row.

#### V. An audit log written by triggers
*   **Cons:**
    *   The current user has to be passed in through `SET @app_user`.
    *   If that is forgotten, the log is silently wrong.
*   **Decision:** The application writes the log inside the same transaction as the action.

### Libraries and tooling

#### W. SQLAlchemy ORM
*   **Cons:**
    *   It hides the SQL that is being assessed.
    *   It adds a second schema definition.
*   **Decision:** Raw, parameterized SQL through PyMySQL.

#### X. mysqlclient
*   **Cons:** It needs a C build toolchain or a prebuilt binary on Windows.
*   **Decision:** `pymysql[rsa]`, which is pure Python.

#### Y. Other PDF libraries
*   **Cons:**
    *   WeasyPrint needs GTK and Pango on Windows.
    *   pdfkit depends on wkhtmltopdf, which was archived in 2023.
    *   xhtml2pdf supports only part of CSS.
    *   ReportLab has a much larger API than one fixed layout needs.
*   **Decision:** fpdf2 is pure Python and is enough for a fixed layout.

#### Z. Other databases
*   **Cons:**
    *   XAMPP's MariaDB reports a CHECK violation as error 4025, not 3819, so `db.mysql_error` would not recognize it.
    *   MySQL 5.7 ignores CHECK constraints and has no `RANK()`.
*   **Decision:** MySQL 8.4, a long-term-support (LTS) release.

#### AA. Alembic migrations, SQLite for tests, or the Tailwind Play CDN
*   **Cons:**
    *   Alembic migrates deployed data, and there is none: `reset-db` rebuilds the schema.
    *   SQLite has no `FOR UPDATE`, so the concurrency tests could not run on it.
    *   The Play CDN needs internet during the demo.
*   **Decision:**
    *   `schema.sql`, `views.sql` and `seed.sql` define the database, and `reset-db` rebuilds it.
    *   Tests run against an `eventflow_test` MySQL database.
    *   Tailwind uses the standalone CLI.

--------------------------------------------------------------------------------

## Additional Resources

*   [`concepts_brief.md`](../../concepts_brief.md) holds the brainstorm record. Where it conflicts with this design, this design wins.
*   [`goldfish_review_report.md`](../../goldfish_review_report.md) is the review round 1 resolution matrix.

## Future Improvements

*   The Could items above.
*   Hosting the app over HTTPS, which would allow checking certificates from other devices.
*   Weighted criteria and multiple judges. On the results side only `v_entry_total` would change; they would also need new tables, forms and services.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

### Fixed decisions

*   **Runtime:** Python 3.14 (author decision, 2026-12-01: 3.12 was not installed). Every Flask CLI command is run as `flask --app app …`.
*   **The `user` object:** every service that takes `user` receives the `users` row as a dict (at least `id`, `name`, `email`, `role`), as returned by `auth.decorators.current_user()`. Tests get one with the `get_user(email)` fixture.
*   **`NotFound`:** services raise `werkzeug.exceptions.NotFound` (not a `ServiceError`), so it goes through the 404 handler.
*   **Configuration keys:**
    *   `app.config["DB_NAME"]` is the only database-name key. `get_db`, `reset-db` and `check` all read it.
    *   `Config` sets it from `DB_NAME`.
    *   `TestConfig` sets it from `TEST_DB_NAME`.
*   **Sessions:** Flask's `session` stores `user_id`. There is no Flask-Login.
*   **Join codes:**
    *   6 characters drawn from `ABCDEFGHJKLMNPQRSTUVWXYZ23456789`, which leaves out 0, O, 1 and I.
    *   Generated with `secrets.choice` by `registration.new_join_code()`.
*   **QR tokens:** `secrets.token_hex(8).upper()`, which gives 16 hex characters, generated by `registration.new_token()`.
*   **Verification codes:**
    *   `UPPER(HEX(RANDOM_BYTES(6)))` in SQL, which gives 12 hex characters.
    *   `HEX` already returns upper case. `UPPER` is kept so a reader can see the case is intended.
*   **Language:** US English in code and documents.
*   **Static files:** everything lives under `app/static/`, which is Flask's default `static_folder` for the `app` package. Code finds these files through `current_app.static_folder`.
    *   `app/static/src/input.css` and `app/static/css/output.css`
    *   `app/static/js/scan.js`
    *   `app/static/vendor/html5-qrcode.min.js`
    *   `app/static/fonts/DejaVuSans.ttf` and `DejaVuSans-Bold.ttf`
*   **Tailwind:** use a **v4.x** release. The `input.css` syntax below needs v4, so a v3 binary fails the build. Record the exact version used in the README at the end of M0.
    *   **Binary:** download the release asset `tailwindcss-windows-x64.exe`. Rename it to `tailwindcss.exe` and put it in the project root, where git ignores it.
    *   **Build command,** run from the project root: `tailwindcss.exe -i app/static/src/input.css -o app/static/css/output.css --minify`
    *   **`input.css`** contains:

        ```text
        @import "tailwindcss" source(none);
        @source "../../templates";
        @source "../js";
        ```

        `source(none)` turns off automatic scanning (including `venv/`); only the `@source` paths are scanned. `scan.js` writes its color classes as complete literal strings, so Tailwind can find them.
*   **Blueprint registration:** each blueprint is registered in `create_app` by the milestone that creates it. Each such item lists `app/__init__.py` as **Modify**.
*   **Links to routes from later milestones:** templates use literal paths, not `url_for`, for any link or form action whose route is added by a later milestone (navigation in `base.html`, links on `/organizer`). That way earlier milestones render before the later blueprints exist.

### Input validation

Each value is checked in the service that receives it. A failed check raises `ValidationError(message, field)`.

| Field | Rule | Message |
| --- | --- | --- |
| email | `strip().lower()`, contains one `@`, at most 254 characters | "Enter a valid email address." |
| name | `strip()`, 1–100 characters | "Name must be 1–100 characters." |
| password | at least 8 characters | "Password must be at least 8 characters." |
| title | `strip()`, 1–150 characters | "Title must be 1–150 characters." |
| venue | `strip()`, 1–100 characters | "Venue must be 1–100 characters." |
| datetime fields | `datetime.strptime(v, "%Y-%m-%dT%H:%M")`, as sent by `<input type="datetime-local">` | "Enter a date and time." |
| `min_size`, `max_size` | integer, 1–20 | "Team size must be 1–20." |
| `higher_wins` | checkbox: present means 1 | — |
| `team_name` | `strip()`, 1–60 characters | "Team name must be 1–60 characters." |
| join code | `strip().upper()`, exactly 6 characters from the alphabet above. If the format is wrong, raise `ValidationError(field="join_code")`. If the format is right but no team uses the code, raise `InvalidJoinCode`. | "That join code is not valid." (both cases) |
| QR token | `strip().upper()`, exactly 16 hex characters. Anything else returns `unknown` (see the check-in flow). | — |
| score | parsed with `Decimal`, finite, 0–999999.99, at most 2 decimal places | "Score must be a number from 0 to 999999.99 with up to 2 decimals." |

### Messages for service errors

Each class lives in `app/services/errors.py`. The tests compare these messages exactly.

| Class | Message |
| --- | --- |
| `RegistrationClosed` | "Registration for this competition is closed." |
| `TeamRequired` | "This competition is for teams only. Create or join a team." |
| `IndividualOnly` | "This competition is for individuals only." |
| `AlreadyRegistered` | "You are already registered in this competition." |
| `TeamNameTaken` | "A team with that name already exists in this competition." |
| `InvalidJoinCode` | "That join code is not valid." |
| `TeamFull` | "This team is full." |
| `WrongPhase` | "This action is not allowed at this stage of the competition." |
| `NotRankable` | "This entry is not ranked (absent, below minimum size, or marked did not compete)." |
| `UnscoredEntries` | "These entries still need a score: " followed by each entry's name, separated by ", " and ordered by entry ID. An entry's name is its team name, or the member's name for an individual entry. |
| `PublishNeedsFutureClose` | "Set a future registration closing time before publishing." |
| `ParentEventDraft` | "Publish the event before publishing its competitions." |
| `FrozenField` | "Team sizes and scoring direction cannot change after publishing." |
| `TimeLocked` | "A time that has already passed cannot be changed, and a new time must be in the future." For a stale form: "That time has already passed; reload the page." |
| `ConstraintViolated` | From `CONSTRAINT_MESSAGES` in item 5. For MySQL error 1451 (row is referenced): "This record is still in use." For a 3819 not in the map: "That value breaks a database rule." |
| `TryAgain` | "Please try again." Raised for MySQL error 1213 (deadlock), MySQL error 1205 (lock-wait timeout), and a join-code or QR-token clash. |
| `FinalizeFailed` | "Finalize failed; nothing was changed. Try again." |
| `ValidationError` | The message from the Input validation table. |

### Target files

Every file is created by this plan. Each one is listed under the milestone that creates it, and later milestones that change it say **Modify**. Template paths are relative to `app/templates/`.

#### Milestone M0: Setup

**Depends on:** nothing.
**Done when:**
*   The project runs on a second Windows machine using only the README.
*   `pytest tests/test_setup.py` passes.

##### 1. `README.md` (Create)
*   **MySQL 8.4:**
    *   Install it, then start it from an **Administrator** terminal with `net start MySQL84`.
    *   Create the databases and the user:

        ```text
        CREATE DATABASE eventflow CHARACTER SET utf8mb4; CREATE DATABASE eventflow_test CHARACTER SET utf8mb4;
        CREATE USER 'eventflow'@'localhost' IDENTIFIED BY '<password>';
        GRANT ALL ON eventflow.* TO 'eventflow'@'localhost'; GRANT ALL ON eventflow_test.* TO 'eventflow'@'localhost';
        ```

*   **Python:** create a venv, run `pip install -r requirements.txt`, then copy `.env.example` to `.env`.
*   **Tailwind:** follow the steps under Fixed decisions, and record the version you downloaded.
*   **Vendored files:** the html5-qrcode and DejaVu files are already committed. Download them again only to refresh them:
    *   **html5-qrcode:** `html5-qrcode.min.js` from the npm package `html5-qrcode@2.3.8` on cdn.jsdelivr.net.
    *   **DejaVu:** the fonts from the dejavu-fonts GitHub releases.
*   **First run:**
    1.  `flask --app app reset-db --yes`
    2.  Build the CSS.
    3.  `flask --app app run`
*   **Also in the README:**
    *   The seeded logins. Every account uses the password `demo1234`.
    *   The seeded QR tokens, join codes and verification codes, from item 7.
    *   Run `flask --app app reset-db --yes` shortly before a demo: seed times are relative to the moment of the reset.
    *   The localhost-only limits for the webcam and `/verify`.
    *   The Non-Goals list.

##### 2. `requirements.txt` (Create)
*   **Packages:**
    *   Flask
    *   `pymysql[rsa]==1.2.4`
    *   Flask-WTF
    *   fpdf2
    *   `qrcode[pil]`
    *   python-dotenv
    *   pytest
    *   ruff
*   **Pinning:** `pymysql` is pinned now. Every other package is pinned with `==` by running `pip freeze` at the end of M0.

##### 3. `.env.example`, `.gitignore`, `pytest.ini` (Create)
*   **`.env.example`** lists these variables:
    *   `SECRET_KEY`
    *   `DB_HOST`
    *   `DB_PORT`
    *   `DB_USER`
    *   `DB_PASSWORD`
    *   `DB_NAME`
    *   `TEST_DB_NAME`
*   **`.gitignore`** excludes:
    *   `.env`
    *   `venv/`
    *   `__pycache__/`
    *   `.pytest_cache/`
    *   `.ruff_cache/`
    *   `tailwindcss.exe`
*   **`pytest.ini`** sets `pythonpath = .` and `testpaths = tests`.

##### 4. `config.py` (Create)
*   **`Config`:**
    *   Loads `.env`.
    *   Sets `DB_NAME` and the other database settings.
    *   Sets `SESSION_COOKIE_SAMESITE = "Lax"`.
*   **`TestConfig(Config)`:**
    *   Sets `DB_NAME` from `TEST_DB_NAME`.
    *   Sets `TESTING = True` and `WTF_CSRF_ENABLED = False`.
*   **`CsrfTestConfig(TestConfig)`:** sets `WTF_CSRF_ENABLED = True`.

##### 5. `sql/schema.sql` (Create)
*   **Order of statements:**
    1.  `DROP VIEW IF EXISTS v_ranking, v_entry_total;`
    2.  `DROP TABLE IF EXISTS …` for every table, in reverse dependency order.
    3.  `CREATE TABLE` for every table.

    Dropping the views first keeps the drop order tidy; `CREATE OR REPLACE VIEW` is what makes `views.sql` safe to re-run.
*   **Defaults:** every table uses InnoDB with `DEFAULT CHARSET=utf8mb4`. Columns are `NOT NULL` unless the table below marks them NULL. Every `id` column is `INT AUTO_INCREMENT PRIMARY KEY`.

| Table | Columns (type, default) | Keys and constraints |
| --- | --- | --- |
| `users` | <ul><li>`id` INT AUTO_INCREMENT</li><li>`email` VARCHAR(254) COLLATE utf8mb4_0900_as_ci (accent-sensitive, case-insensitive)</li><li>`name` VARCHAR(100)</li><li>`password_hash` VARCHAR(255)</li><li>`role` ENUM('admin','organizer','student')</li><li>`is_active` TINYINT(1) DEFAULT 1</li><li>`created_at` DATETIME DEFAULT CURRENT_TIMESTAMP</li></ul> | <ul><li>PK `id`</li><li>`uq_users_email` (email)</li></ul> |
| `events` | <ul><li>`id`</li><li>`title` VARCHAR(150)</li><li>`description` TEXT NULL</li><li>`venue` VARCHAR(100)</li><li>`starts_at` DATETIME</li><li>`ends_at` DATETIME</li><li>`status` ENUM('draft','published') DEFAULT 'draft'</li><li>`created_by` INT</li></ul> | <ul><li>`chk_event_dates` (ends_at >= starts_at)</li><li>FK `created_by` → users</li></ul> |
| `event_organizers` | <ul><li>`event_id` INT</li><li>`user_id` INT</li></ul> | <ul><li>PK (event_id, user_id)</li><li>FKs → events, users</li></ul> |
| `competitions` | <ul><li>`id`</li><li>`event_id` INT</li><li>`title` VARCHAR(150)</li><li>`description` TEXT NULL</li><li>`venue` VARCHAR(100)</li><li>`registration_closes_at` DATETIME</li><li>`starts_at` DATETIME</li><li>`ends_at` DATETIME</li><li>`min_size` TINYINT UNSIGNED</li><li>`max_size` TINYINT UNSIGNED</li><li>`higher_wins` TINYINT(1)</li><li>`status` ENUM('draft','published','finalized') DEFAULT 'draft'</li><li>`finalized_at` DATETIME NULL</li></ul> | <ul><li>`chk_comp_size` (min_size >= 1 AND max_size >= min_size)</li><li>`chk_comp_dates` (ends_at > starts_at)</li><li>`chk_comp_reg_close` (registration_closes_at <= starts_at)</li><li>FK `event_id` → events</li><li>index (event_id)</li></ul> |
| `entries` | <ul><li>`id`</li><li>`competition_id` INT</li><li>`team_name` VARCHAR(60) NULL</li><li>`join_code` CHAR(6) NULL</li><li>`did_not_compete` TINYINT(1) DEFAULT 0</li><li>`created_at` DATETIME DEFAULT CURRENT_TIMESTAMP</li></ul> | <ul><li>`uq_entries_id_comp` (id, competition_id)</li><li>`uq_entries_team_name` (competition_id, team_name)</li><li>`uq_entries_join_code` (join_code)</li><li>`chk_entries_team` ((team_name IS NULL) = (join_code IS NULL))</li><li>FK → competitions</li></ul> |
| `entry_members` | <ul><li>`entry_id` INT</li><li>`competition_id` INT</li><li>`user_id` INT</li><li>`qr_token` CHAR(16)</li><li>`checked_in_at` DATETIME NULL</li><li>`checked_in_by` INT NULL</li></ul> | <ul><li>PK (entry_id, user_id)</li><li>`fk_members_entry` (entry_id, competition_id) → entries(id, competition_id) ON DELETE RESTRICT</li><li>`uq_members_comp_user` (competition_id, user_id)</li><li>`uq_members_token` (qr_token)</li><li>FKs `user_id`, `checked_in_by` → users</li></ul> |
| `scores` | <ul><li>`entry_id` INT</li><li>`value` DECIMAL(8,2)</li><li>`entered_by` INT</li><li>`updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP</li></ul> | <ul><li>PK entry_id</li><li>`chk_score_nonneg` (value >= 0)</li><li>FKs → entries, users</li></ul> |
| `certificates` | <ul><li>`id`</li><li>`competition_id` INT</li><li>`user_id` INT</li><li>`entry_id` INT</li><li>`kind` ENUM('participation','placement')</li><li>`verification_code` CHAR(12)</li><li>`issued_at` DATETIME DEFAULT CURRENT_TIMESTAMP</li></ul> | <ul><li>`uq_cert_member_kind` (competition_id, user_id, kind)</li><li>`uq_cert_code` (verification_code)</li><li>FKs → competitions, users, entries</li><li>index (user_id)</li></ul> |
| `audit_log` (Should) | <ul><li>`id`</li><li>`user_id` INT</li><li>`action` VARCHAR(40)</li><li>`target_type` VARCHAR(40)</li><li>`target_id` INT</li><li>`detail` VARCHAR(500) NULL</li><li>`created_at` DATETIME DEFAULT CURRENT_TIMESTAMP</li></ul> | FK → users |

**`CONSTRAINT_MESSAGES`** in `app/db.py` holds the messages that `transaction()` uses for `ConstraintViolated`. Duplicate keys that a service handles itself are not in this map: `uq_entries_team_name`, `uq_members_comp_user`, `uq_entries_join_code`, `uq_members_token`, `entry_members.PRIMARY`, and the certificate keys (finalize).

| Constraint | Message |
| --- | --- |
| `chk_comp_size` | "Maximum team size must be at least the minimum." |
| `chk_comp_dates` | "End time must be after the start time." |
| `chk_comp_reg_close` | "Registration must close no later than the start time." |
| `chk_event_dates` | "Event end must not be before its start." |
| `chk_score_nonneg` | "Score cannot be negative." |
| `uq_users_email` | "An account with that email already exists." |

##### 6. `sql/views.sql` (Create)
*   Written as `CREATE OR REPLACE VIEW`, with `v_entry_total` first.
*   **`v_entry_total`** computes the counts in a derived table, so the outer query can name them (MySQL cannot reuse a select-list alias in the same select list):

    ```sql
    CREATE OR REPLACE VIEW v_entry_total AS
    SELECT b.*,
           (b.member_count >= b.min_size) AS is_eligible,
           (b.is_present AND b.member_count >= b.min_size AND NOT b.did_not_compete) AS rankable
    FROM (
      SELECT e.id AS entry_id, e.competition_id, e.team_name, c.higher_wins, c.min_size,
             s.value AS total,
             (SELECT COUNT(*) FROM entry_members m WHERE m.entry_id = e.id) AS member_count,
             EXISTS (SELECT 1 FROM entry_members m
                     WHERE m.entry_id = e.id AND m.checked_in_at IS NOT NULL) AS is_present,
             e.did_not_compete
      FROM entries e
      JOIN competitions c ON c.id = e.competition_id
      LEFT JOIN scores s ON s.entry_id = e.id
    ) AS b;
    ```

*   **`v_ranking`** adds one column, `entry_rank`, and keeps only rankable rows that have a score:

    ```sql
    CREATE OR REPLACE VIEW v_ranking AS
    SELECT t.*, RANK() OVER (PARTITION BY t.competition_id
           ORDER BY CASE WHEN t.higher_wins THEN -t.total ELSE t.total END) AS entry_rank
    FROM v_entry_total t
    WHERE t.rankable AND t.total IS NOT NULL;
    ```

*   **Services** read the `rankable`, `is_present` and `is_eligible` columns of `v_entry_total`. The rankable condition is written only once, in the view.

##### 7. `sql/seed.sql` (Create)
*   **Times:** every time is written relative to `NOW()` (`NOW() ± INTERVAL …`). So the seeded times are always relative to the moment `reset-db` runs.
*   **Fixed values:** QR tokens, join codes and verification codes are the literals in the tables below. The README and the demo script quote them.
*   **Users:**
    *   `admin@eventflow.test`
    *   `org1@eventflow.test`, assigned to event A
    *   `org2@eventflow.test`, assigned to event B
    *   `s1@eventflow.test` to `s8@eventflow.test`
*   **Venues and actors:** every event and competition has a literal venue (for example "Main Hall", "Lab 2"). Seeded `checked_in_by` and `entered_by` values are the event's organizer (org1 for event A, org2 for event B).
*   **Passwords:** every account uses `demo1234`. The hash is made once with `werkzeug.security.generate_password_hash` and pasted into the file.

**Events:**

| Event | Status | Time window |
| --- | --- | --- |
| A "Spring Science Fair" | published | `NOW() - 1 DAY` to `NOW() + 12 DAY` |
| B "Winter Arts Day" | published | `NOW() - 30 DAY` to `NOW() - 28 DAY` (a past event) |
| C "Sports Day" | draft | `NOW() + 40 DAY` to `NOW() + 41 DAY` |

**Competitions:**

| Competition | Settings | Status and times | Seeded entries | Used for |
| --- | --- | --- | --- | --- |
| **Quiz Bowl** (A) | Team size 1–3. Higher score wins. | Published. Registration closes `NOW() + 7 DAY`. Starts `+10 DAY`. Ends `+10 DAY + 3 HOUR`. | s1 registered alone. | Must 5, CUJ 2 |
| **Robotics Relay** (A) | Team size 2–3. Lower score wins. | Published. Registration closed `NOW() - 1 DAY`. Started `NOW() - 2 HOUR`. Ends `NOW() + 4 HOUR`. | <ul><li>"Alpha" (s2, s3, s4): all checked in</li><li>"Beta" (s5, s6): not checked in yet</li><li>"Gamma" (s7, s8): absent</li><li>"Solo": a team entry with one member (s1), so below the minimum size, checked in</li></ul>No scores yet. "Beta" and "Gamma" are stored the same way (`checked_in_at` NULL); the difference only matters in the demo script. | CUJ 3 |
| **Spelling Bee** (A) | Team size 1–1. Higher score wins. Venue "Library". | Draft. Registration closes `NOW() + 5 DAY`. Starts `+6 DAY`. Ends `+6 DAY + 2 HOUR`. | — | Admin's list of drafts; publishing it works (future close time) |
| **Poster Contest** (B) | Team size 1–1. Higher score wins. | Finalized. Registration closed `NOW() - 31 DAY`. Started `NOW() - 30 DAY`. Ended `NOW() - 30 DAY + 4 HOUR`. Finalized `NOW() - 29 DAY`. | <ul><li>s1: 90, checked in</li><li>s2: 90, checked in</li><li>s3: 75, checked in</li><li>s4: absent</li></ul> | CUJ 4 |

**Seeded join codes and QR tokens** (Robotics Relay):

| Entry | Join code | Member tokens |
| --- | --- | --- |
| Alpha | `ALPHA2` | s2 `A2A2A2A2A2A2A2A2`, s3 `A3A3A3A3A3A3A3A3`, s4 `A4A4A4A4A4A4A4A4` |
| Beta | `BETA22` | s5 `B5B5B5B5B5B5B5B5`, s6 `B6B6B6B6B6B6B6B6` |
| Gamma | `GAMMA2` | s7 `C7C7C7C7C7C7C7C7`, s8 `C8C8C8C8C8C8C8C8` |
| Solo | `S2L222` | s1 `D1D1D1D1D1D1D1D1` |

Other seeded tokens: s1 in Quiz Bowl `E1E1E1E1E1E1E1E1`; Poster Contest s1–s4 `F1F1F1F1F1F1F1F1` to `F4F4F4F4F4F4F4F4`.

**Certificates for Poster Contest**, with fixed codes and `issued_at = NOW() - INTERVAL 29 DAY`:

| Holder | Certificate | Code |
| --- | --- | --- |
| s1 | participation | `A1B2C3D4E5F6` |
| s2 | participation | `B2C3D4E5F6A1` |
| s3 | participation | `C3D4E5F6A1B2` |
| s1 | placement, rank 1 | `D4E5F6A1B2C3` |
| s2 | placement, rank 1 | `E5F6A1B2C3D4` |
| s3 | placement, rank 3 | `F6A1B2C3D4E5` |

##### 8. `app/__init__.py` (Create)
*   `create_app(config_class=Config)` builds the app with `Flask(__name__)`, so `static_folder` is `app/static`. It then:
    *   sets up `CSRFProtect`,
    *   registers the CLI commands,
    *   registers `db.close_db` as an app-context teardown,
    *   registers the error handlers from the Technical Plan's Error handling section.
*   **Error handlers,** each returning `(body, status)` as in the Technical Plan's Error handling table:
    *   `ServiceError` (409 or redirect)
    *   403 and 404 (`werkzeug.exceptions.NotFound`)
    *   `CSRFError` (400)
    *   `pymysql.err.OperationalError`: for errno 2003, 2006 or 2013 it returns `db_down.html` or JSON with status 503; for any other errno it re-raises.
*   **No blueprints in M0.** Each milestone adds its own (see Fixed decisions).
*   **No database ping.** `create_app` never pings the database.

##### 9. `app/db.py` (Create)
*   **`get_db()`** opens one connection per request and stores it in `flask.g`. It calls `pymysql.connect(..., database=current_app.config["DB_NAME"], autocommit=True, charset="utf8mb4", cursorclass=DictCursor)`.
*   **`close_db(exc)`** runs `conn = g.pop("db", None)` and, if it is not `None`, closes it inside `try/except pymysql.err.Error`. Closing twice is therefore harmless.
*   **`transaction()`** is a context manager:
    1.  **Before** `begin()` and before entering its own `try/finally`, if `g.get("in_tx")` is set, it raises `RuntimeError("nested transaction")`. A refused nested call therefore never rolls back or clears the outer transaction's `g.in_tx`.
    2.  It sets `g.in_tx = True`, calls `conn.begin()`, and yields a cursor.
    3.  On success it calls `conn.commit()`.
    4.  On any exception it calls `conn.rollback()` inside `try/except pymysql.err.Error`. If the rollback fails, it calls `close_db(None)`. It then maps the **original** error as described in the Technical Plan's Error handling section.
    5.  It clears `g.in_tx` in a `finally` block.
*   **`competition_transaction(competition_id, viewer_role)`** is a context manager: it enters `transaction()`, then runs steps 2 and 3 of the concurrency rule (`viewer_role` is `user["role"]`), then yields `(cur, row)` where `row` includes `now` and `phase`. Every competition-dependent service uses it instead of `transaction()`. It raises `NotFound` when:
    *   no competition has that ID, or
    *   the competition is a draft and the viewer is a student.
*   **`phase(row)`** turns a row that includes `now` into the phase name. Any list query that shows a phase also selects `NOW() AS now`.
*   **`query(sql, args)` and `query_one(sql, args)`** are for reads that run in autocommit, outside any transaction. They raise `RuntimeError` if `g.in_tx` is set.
*   **`mysql_error(e)`** returns `(errno, constraint_name or None)`.
*   **`CONSTRAINT_MESSAGES`** is the map from item 5.

##### 10. `app/cli.py` (Create)
*   Both commands are registered with `@app.cli.command(...)` inside `create_app` (or `@click.command` plus `@flask.cli.with_appcontext`), so `test_cli_runner().invoke()` runs them inside an app context. `reset-db` takes host, port, user and password from the same config keys as `get_db()`.
*   **`reset-db`:**
    *   It takes a `--yes` flag (`@click.option("--yes", is_flag=True)`). Without it, the body runs `click.confirm(f"This deletes all EventFlow data in {db_name}. Continue?", abort=True)`.
    *   It opens its own connection with `database=current_app.config["DB_NAME"]`, `charset="utf8mb4"`, `autocommit=True` and `client_flag=pymysql.constants.CLIENT.MULTI_STATEMENTS`, then runs `SET SESSION lock_wait_timeout = 10` so a leftover lock fails fast instead of hanging.
    *   It reads each of `schema.sql`, `views.sql` and `seed.sql` with `open(path, encoding="utf-8")`, runs it in one go, and drains the results with `while cursor.nextset(): pass`. An SQL error in a later statement is raised from that drain loop; `reset-db` lets it propagate, so the exit code is non-zero. Because the connection is in autocommit, the seed rows are committed.
*   **`check`:**
    *   It connects and runs `SELECT 1`.
    *   It imports `fpdf`.
    *   It checks that both font files exist under `current_app.static_folder`.
    *   It prints OK or FAIL for each check, and exits with code 1 if any check fails.

##### 11. `app/services/__init__.py`, `app/services/errors.py` (Create)
*   `ServiceError(message, field=None)`, and every subclass in the "Messages for service errors" table.

##### 12. `tests/conftest.py` (Create)
*   **`assert_test_db(name)`:** a plain function that raises unless the name ends in `_test`.
*   **`app`** (module-scoped fixture): `create_app(TestConfig)`, then `assert_test_db(app.config["DB_NAME"])` before returning it.
*   **Autouse function fixture:** first calls `assert_test_db(app.config["DB_NAME"])` again, then runs `app.test_cli_runner().invoke(args=["reset-db", "--yes"])` and asserts `result.exit_code == 0`. Every test therefore starts from the seeded database.
*   **`ctx`** (function-scoped): pushes `app.app_context()` for tests that call services directly, and pops it afterwards (closing the `get_db()` connection).
*   **`get_user(email)`:** returns the `users` row dict for that email.
*   Helpers that call services import them **inside the function**, so `conftest.py` loads in M0 before those services exist.
*   **`csrf_app`:** a separate `create_app(CsrfTestConfig)`, used only by the CSRF test.
*   **`client`:** the test client.
*   **`login_as(email)`:** logs the client in as that user.
*   **`raw_connection()`:** a **yield** fixture.
    *   It opens a separate connection with `autocommit=False`.
    *   It runs `SET SESSION innodb_lock_wait_timeout = 10`.
    *   On teardown it calls `rollback()` and then `close()`. That way a failed test never leaves locks behind that would block the next reset.
*   **`make_competition(phase, min_size=1, max_size=3, higher_wins=True, ends_at_offset=None)`:** inserts a published competition into event A with direct SQL and returns its id. Times relative to `NOW()`:
    *   `registration`: closes +1 day, starts +2 days, ends +2 days 2 hours.
    *   `check_in`: closed −1 hour, starts +1 hour, ends +3 hours.
    *   `in_progress`: closed −2 hours, started −1 hour, ends +2 hours, or `ends_at_offset` if given (for example `-30 MINUTE` for a competition whose display-only end time has passed).
*   **`make_entry(competition_id, member_emails, team_name=None, checked_in=True, score=None)`:** inserts an entry, its members (with `registration.new_token()` tokens and, for a team, `registration.new_join_code()`) and optionally a score, with direct SQL in one transaction. It works in any phase, so tests can set up `check_in` and `in_progress` competitions. Returns the entry id.
*   **`make_team(competition_id, members, name)`:** creates a team through `registration.create_team` and `join_team` (registration phase only) and returns `(entry_id, join_code)`.
*   **`run_in_thread(fn, *args, ready=None)`:**
    *   It starts a `threading.Thread(daemon=True)` that runs inside its own `app.app_context()`, which gives the thread its own `get_db()` connection.
    *   The thread first calls `get_db()`, runs `SET SESSION innodb_lock_wait_timeout = 10` and an autocommit `SELECT 1`, then sets the `ready` event (a `threading.Event`) if one was given. Only then does it call `fn`.
    *   It stores `{"value": result}` or `{"exc": exception}` in the result dict. The app-context teardown closes its connection.
    *   It returns `(thread, result_dict)`.
*   **Joining threads:** every test joins each worker with a timeout and then asserts `not thread.is_alive()` before reading the result dict. Every `ready.wait(10)` is asserted to return `True`.

##### 13. `tests/test_setup.py` (Create)
*   **Connection:** the database connection works.
*   **Name guard:** `assert_test_db("eventflow")` raises.
*   **Health check:** `flask --app app check` prints OK three times (database, fpdf2, and one check for both font files). The fonts are committed in item 14 (same milestone).
*   **Rollback:** an exception inside `transaction()` leaves no row behind.
*   **No nesting:** a nested `transaction()` raises `RuntimeError`.
*   **Reset:** `reset-db --yes` runs twice in a row without error, and afterwards `admin@eventflow.test` exists (the seed was committed).
*   **Autocommit:** `get_db().get_autocommit()` is `True`.
*   **Read guard:** calling `db.query_one` inside `transaction()` raises `RuntimeError`.
*   **Lost connection:** read `conn_id = get_db().thread_id()` before entering `transaction()`. Inside the block, `raw_connection` runs `KILL %s` with that id, then the test runs one statement on the transaction cursor. The error that reaches the test is the original `OperationalError` with `e.args[0] in (2006, 2013)`, not an error from the rollback, and `g` no longer holds the connection.
*   **Error parsing,** checked against a real MySQL server:
    *   `mysql_error` parses a real 1062 error.
    *   It also parses a real 3819 error, which must arrive as an `OperationalError`.
    *   `transaction()` turns that 3819 into `ConstraintViolated`, using the `chk_comp_size` message.

##### 14. Files for the base page, the CSS and the fonts (Create)
*   **The files:**
    *   `app/static/src/input.css`
    *   `app/static/css/output.css` (built)
    *   `app/static/fonts/DejaVuSans.ttf` and `app/static/fonts/DejaVuSans-Bold.ttf`, committed in M0 because `flask --app app check` looks for them. Their license allows redistribution.
    *   `app/templates/base.html`
    *   `errors/400.html`, `errors/403.html`, `errors/404.html`, `errors/db_down.html` (the M0 error handlers render them)
*   **Navigation in M0:** `base.html` shows no role links until M1, when item 16 adds a context processor that provides `current_user` to templates.
*   **`base.html`** contains:
    *   navigation that depends on the user's role, using the literal paths from Fixed decisions,
    *   flash messages,
    *   `<meta name="csrf-token">`,
    *   a layout that renders at 375 px wide with no horizontal scrolling.

#### Milestone M1: Accounts

**Depends on:** M0.
**Done when:** `tests/test_auth.py` passes.

##### 15. `app/services/accounts.py` (Create)
*   **`create_student(name, email, password)`:**
    *   Validates its inputs.
    *   Hashes the password with `werkzeug.security.generate_password_hash`.
    *   If the email is already taken, `uq_users_email` makes `transaction()` raise `ConstraintViolated`.
*   **`authenticate(email, password)`:** uses `check_password_hash`, and returns `None` for an inactive user or a wrong password.
*   **`set_active(user_id, active)`** and **`list_users()`**.

##### 16. `app/auth/__init__.py`, `app/auth/routes.py`, `app/auth/decorators.py` (Create). `app/__init__.py` (Modify: register `auth`)
*   **Routes:** `GET/POST /signup`, `GET/POST /login` and `POST /logout`.
    *   After login, each role goes to its own page: admins to `/admin/events`, organizers to `/organizer`, students to `/`.
*   **Context processor:** `app/__init__.py` (Modify) registers a context processor that provides `current_user()` to templates, so `base.html` can show role links.
    *   Until M2, those pages return 404.
*   **Decorators:** `login_required`, and `role_required(*roles)`, which returns 403 for the wrong role.
*   **`current_user()`:** loads the user with one autocommit read, and logs them out if they are inactive.

##### 17. Templates for M1 (Create)
*   `auth/login.html`
*   `auth/signup.html`

##### 18. `tests/test_auth.py` (Create)
*   **Accounts:**
    *   Signing up and logging in work.
    *   A duplicate email shows the `uq_users_email` message as a flash message.
    *   A deactivated user cannot log in.
    *   `set_active` switches a user off and on.
*   **Redirects:** login sends each role to its own page. The test checks the `Location` header without following it, because those pages are added in M2.
*   **CSRF:** with `csrf_app`, a POST without a token gets 400.
*   **Role checks:** these use routes that only exist from M2 onwards, so they live in `tests/test_events.py`.

#### Milestone M2: Events, competitions, discovery and organizer list

**Depends on:** M1.
**Done when:** `tests/test_events.py` passes.

##### 19. `app/services/events.py` (Create)
*   **Events:** `create_event(admin, …)`, `update_event(admin, event_id, …)` and `publish_event(admin, event_id)`. Publishing is one-way.
*   **`create_competition(admin, event_id, …)`.**
*   **`update_competition(admin, competition_id, …)`** locks the competition first, then:
    *   raises `WrongPhase` if the competition is `finalized`,
    *   raises `FrozenField` if `min_size`, `max_size` or `higher_wins` change while it is `published`,
    *   raises `TimeLocked` if `registration_closes_at` or `starts_at` breaks the forward-only rule (see the Technical Plan's edit rules). A submitted value for a passed time is ignored when it equals the stored value to the minute, and raises `TimeLocked` when it differs. `ends_at` is exempt.
*   **`close_registration_now(admin, competition_id)`** locks the competition and requires the `registration` phase. It then runs `UPDATE competitions SET registration_closes_at = NOW() WHERE id = %s`.
*   **`publish_competition(admin, competition_id)`** locks the competition, then raises:
    *   `WrongPhase` if the status is not `draft`,
    *   `ParentEventDraft` if the event is still a draft,
    *   `PublishNeedsFutureClose` if the closing time is not in the future.
*   **`publish_event`** raises `WrongPhase` if the event is already published.
*   **Organizers:** `assign_organizer(admin, event_id, user_id)` and `unassign_organizer(admin, event_id, user_id)`.
*   **`require_manager(user, event_id)`** raises `NotFound` unless the user is an admin or an organizer assigned to the event.
*   **`event_id_for_competition(competition_id)`** is an autocommit read. It raises `NotFound` if the competition does not exist.
*   **`visible_competition(user, competition_id)`** is an autocommit read that returns the competition with `now` and `phase`. It raises `NotFound` if it does not exist, or if it is a draft and the user is a student.
*   **Lists:** each one selects `NOW() AS now`, so the page can show each competition's phase.
    *   `upcoming_events()` and `past_events()`
    *   `event_detail(event_id)`
    *   `admin_events()`
    *   `organizer_competitions(user)` (published and finalized competitions of the user's assigned events; an admin sees all)

##### 20. `app/events/routes.py`, `app/admin/routes.py` (Create, each with an `__init__.py`). `app/__init__.py` (Modify: register `events` and `admin`)
*   **`events` blueprint, for any logged-in user:**
    *   `GET /`
    *   `GET /events/past`
    *   `GET /events/<int:id>`
*   **`events` blueprint, organizer and admin only:** `GET /organizer` lists the user's competitions, each with its phase and links.
*   **`admin` blueprint, admin only:**
    *   `GET /admin/events`
    *   `GET/POST /admin/events/new`
    *   `GET/POST /admin/events/<int:id>/edit`
    *   `POST /admin/events/<int:id>/publish`
    *   `GET/POST /admin/events/<int:id>/competitions/new`
    *   `GET/POST /admin/competitions/<int:id>/edit`
    *   `POST /admin/competitions/<int:id>/publish`
    *   `POST /admin/competitions/<int:id>/close-registration`
    *   `POST /admin/events/<int:id>/organizers` with the form fields `user_id` and `action`, which is either `assign` or `unassign`
    *   `GET /admin/users`
    *   `POST /admin/users/<int:id>/active` with the form field `active`, which is `0` or `1`

##### 21. Templates for M2 (Create)
*   **Event pages:**
    *   `events/list.html`
    *   `events/past.html`
    *   `events/detail.html`, which shows the schedule table of the event's published and finalized competitions. The registration forms are added in M3a (item 24) and M3b (item 28).
*   **Organizer page:** `events/organizer_list.html`.
*   **Admin pages:**
    *   `admin/events.html`
    *   `admin/event_form.html`
    *   `admin/competition_form.html`, where a passed `registration_closes_at` or `starts_at` is rendered `disabled` (not submitted); `ends_at` always stays editable
    *   `admin/users.html`

##### 22. `tests/test_events.py` (Create)
*   **Admin actions:**
    *   `create_event`, `update_event` and `publish_event` each work.
    *   `create_competition` works.
    *   Breaking `chk_comp_size` flashes its message.
*   **Publishing rules:**
    *   Publishing a competition while its event is a draft raises `ParentEventDraft`.
    *   Publishing after the closing time has passed raises `PublishNeedsFutureClose`.
*   **Editing rules:**
    *   Changing `max_size` after publishing raises `FrozenField`.
    *   Moving a future closing time to another future time works.
    *   Moving it into the past raises `TimeLocked`.
    *   A passed closing time submitted unchanged (same minute) is ignored.
    *   `close_registration_now` closes registration, and the competition moves to the `check_in` phase.
*   **More admin rules:**
    *   Breaking `chk_comp_dates` and `chk_comp_reg_close` flashes their messages.
    *   Publishing Spelling Bee works; publishing it again raises `WrongPhase`. Publishing event A again raises `WrongPhase`.
    *   A stale form that sends a changed value for a passed closing time raises `TimeLocked`.
    *   Changing `ends_at` after it has passed works (uses `make_competition("in_progress", ends_at_offset="-30 MINUTE")`).
    *   Editing only the title of seeded Quiz Bowl (the test first sets its three times to `NOW() + INTERVAL 7 DAY + INTERVAL 17 SECOND` and later offsets, so they carry non-zero seconds), submitting the form's minute-precision times unchanged, succeeds, and afterwards all three stored times are identical to before, seconds included. This fails if the server rewrites unchanged fields with truncated values.
*   **Discovery and visibility:**
    *   `/` lists event A, and not B (past) or C (draft).
    *   `/events/past` lists event B.
    *   `/events/<A>` shows Quiz Bowl and Robotics Relay, and not Spelling Bee (draft).
    *   A student gets 404 on Spelling Bee through `visible_competition`.
    *   `/admin/events` lists the drafts.
    *   `/organizer` lists only the competitions assigned to that organizer.
*   **Access control:**
    *   `events.require_manager(org2, event A)` raises `NotFound` (called directly; the HTTP version is in `test_scoring.py`).
    *   A student gets 403 on `/organizer` and on `/admin/events`.
    *   org1 gets 403 on `/admin/events`.
    *   `assign`, then `unassign`, take effect straight away.

#### Milestone M3a: Individual registration

**Depends on:** M2.
**Done when:** `tests/test_registration_individual.py` passes. **M3b does not start before this.**

##### 23. `app/services/registration.py` (Create: individual part)
*   `new_token()` and `new_join_code()`, as described under Fixed decisions.
*   `register_individual(user, competition_id) -> entry_id` and `leave(user, entry_id)`, as described in Key flows.
*   `my_entries(user)`.

##### 24. `app/registration/routes.py` (Create, with an `__init__.py`). `app/__init__.py` (Modify: register `registration`)
*   `POST /competitions/<int:id>/register`
*   `POST /entries/<int:id>/leave`
*   `GET /me/entries`
*   `GET /me/qr/<token>.png`
    *   Returns 404 unless the token belongs to the current user.
    *   Builds the image with `qrcode.make(token).save(buf)`, then calls `buf.seek(0)` and returns `send_file(buf, mimetype="image/png")`.
*   **`events/detail.html` (Modify):** add the **Register alone** form (posts to `/competitions/<id>/register`), shown when the competition's phase is `registration` and `min_size = 1`.

##### 25. `app/templates/registration/my_entries.html` (Create)
*   Each entry shows:
    *   the competition, its times and venue,
    *   the team name and join code, which every member can see,
    *   the member's QR image, with the token printed under it,
    *   a "below minimum size, will not be ranked" note when that applies.

##### 26. `tests/test_registration_individual.py` (Create)
*   **Registering works.** The token is 16 hex characters.
*   **Refusals:**
    *   Registering twice raises `AlreadyRegistered`, with its exact message and no 500.
    *   Registering after the closing time raises `RegistrationClosed`. So does registering in a competition made with `make_competition("check_in")`.
    *   Registering where `min_size > 1` raises `TeamRequired` (uses `make_competition("registration", min_size=2)`).
    *   Registering in a draft competition gets 404.
*   **Leaving:**
    *   Leaving deletes both the membership row and the entry.
    *   Leaving after the closing time raises `RegistrationClosed`.
    *   Leaving someone else's entry gets 404.
*   **Rollback:** monkeypatch `registration.new_token` to return s1's seeded Quiz Bowl token `E1E1E1E1E1E1E1E1`. `register_individual` for s2 then fails on `uq_members_token` after inserting the entry; assert `TryAgain` is raised and that no new `entries` row exists.
*   **QR image:** s2 gets 404 on `/me/qr/E1E1E1E1E1E1E1E1.png`.

#### Milestone M3b: Team registration

**Depends on:** M3a, with all of its tests passing.
**Done when:** `tests/test_registration_team.py` passes, and so do these tests in `tests/test_concurrency.py`, run against real MySQL:
*   `test_last_slot_race_via_service`
*   `test_last_slot_join_blocks_behind_lock`
*   `test_stale_snapshot_regression`

##### 27. `app/services/registration.py` (Modify: team part). `app/registration/routes.py` (Modify)
*   **Services:** `create_team(user, competition_id, team_name) -> (entry_id, join_code)` and `join_team(user, join_code) -> entry_id`, as described in Key flows. `leave` already handles teams.
*   **New routes:**
    *   `POST /competitions/<int:id>/teams` (form field `team_name`)
    *   `POST /teams/join` (form field `join_code`)

    Both forms live on `events/detail.html` (item 28). There is no separate join page.
*   **`tests/conftest.py` (Modify):** `make_team` becomes usable now that the services exist (it already imports them inside the function).

##### 28. `app/templates/events/detail.html` (Modify)
*   Add the **Create a team** form (field `team_name`, posts to `/competitions/<id>/teams`) and the **Join a team** form (field `join_code`, posts to `/teams/join`).
*   Show both only when the competition is in the `registration` phase and allows teams (`max_size >= 2`).

##### 29. `tests/test_registration_team.py` (Create)
*   **Creating a team:**
    *   `create_team` works, and the join code is 6 characters from the allowed alphabet.
    *   A duplicate team name raises `TeamNameTaken`.
    *   `IndividualOnly` is raised when `max_size = 1`.
*   **Join codes:**
    *   A badly formed code raises `ValidationError(field="join_code")`.
    *   A well-formed code that matches no team raises `InvalidJoinCode`.
    *   Lower-case codes and codes with surrounding whitespace are accepted.
*   **Joining:**
    *   Joining a full team raises `TeamFull`.
    *   Joining a second entry in the same competition raises `AlreadyRegistered`.
    *   Joining your own team again raises `AlreadyRegistered` (caught by the join flow's step 4 pre-check; the `PRIMARY` 1062 mapping is a defensive backstop that no test reaches).
    *   Every member sees the join code on `/me/entries`.
    *   Joining after the closing time raises `RegistrationClosed`.
*   **Leaving:**
    *   When one member leaves, the entry stays.
    *   When the last member leaves, the entry is deleted.
    *   `leave` on an entry the caller is not in raises `NotFound`.

##### 30. `tests/test_concurrency.py` (Create: the R1 tests)
These tests run against the real MySQL database `eventflow_test`. Setup for each: `nova, code = make_team(quiz_bowl_id, [s2, s3], "Nova")`, so one place is left (max 3). The joiners are s4 and s5.

*   **`test_last_slot_race_via_service`** (both threads pass the read before either locks):
    1.  Two `run_in_thread` workers (s4, s5) are started; the test asserts each `ready.wait(10)`. Each worker then runs one autocommit `db.query_one` read, as `current_user()` would.
    2.  Both workers wait at `threading.Barrier(2, timeout=10)`.
    3.  Both call `join_team` with `code`.
    4.  Join both threads with a 30-second timeout and assert neither is alive.
    5.  **Check:** exactly one result is `{"value": …}` and the other is `{"exc": TeamFull}`, and Nova has 3 members.
*   **`test_last_slot_join_blocks_behind_lock`** (deterministic, so it catches a missing lock):
    1.  `raw_connection` runs `BEGIN`, locks Quiz Bowl with `SELECT id FROM competitions WHERE id = %s FOR UPDATE`, and inserts s4 as Nova's last member with token `AAAA000000000001`. It does not commit.
    2.  A worker (s5) is started with a `ready` event; the test waits up to 10 seconds for the event, so connection setup is excluded from the window.
    3.  **Check:** after `thread.join(2)`, the thread is still alive.
    4.  `raw_connection` commits.
    5.  Join the thread with a 30-second timeout and assert it is not alive.
    6.  **Check:** the worker's result is `{"exc": TeamFull}`.
*   **`test_stale_snapshot_regression`** (deterministic, no threads). Its guard is the autocommit assertion in step 1; the rest checks that a read before `join_team` never leaks a stale count. The "`BEGIN` issued and lock held for the whole transaction" property is checked by the rollback tests in `test_setup.py` and `test_registration_individual.py`, which stay mandatory:
    1.  Inside the `ctx` fixture, assert `get_db().get_autocommit()` is `True`, then run `db.query_one("SELECT COUNT(*) AS n FROM entry_members WHERE entry_id = %s", nova)` (2 members).
    2.  `raw_connection` inserts s4 into Nova (token `AAAA000000000002`) and commits.
    3.  The same app connection calls `join_team` for s5.
    4.  **Check:** it raises `TeamFull`.

#### Milestone M4: Check-in

**Depends on:** M3b. The check-in tests use team entries, and `test_concurrency.py` already exists.
**Done when:**
*   `tests/test_checkin.py` passes.
*   `tests/test_concurrency.py::test_checkin_waits_for_finalize` passes.
*   A manual webcam scan of a seeded Beta token at `http://localhost:5000` returns `ok`. Prerequisite: log in as s6, open `/me/entries` and print the QR code (or photograph it with a phone), then log in as org1 and hold it to the webcam.

**Build order:** manual entry first, then the USB scanner (which needs no extra code), then the webcam.

##### 31. `app/services/checkin.py` (Create)
*   **`scan(organizer, competition_id, token)`** follows the Check-in flow in Key flows. It returns:

    ```text
    {"result": "ok"|"already"|"wrong_competition"|"unknown"|"closed",
     "name": …, "team": …, "checked_in_at": …}
    ```

*   **`attendance(competition_id)`** returns the number checked in, the total, and the member list.

##### 32. `app/checkin/routes.py` (Create, with an `__init__.py`). `app/__init__.py` (Modify: register `checkin`)
*   **`GET /organizer/competitions/<int:id>/checkin`** shows the scan page.
*   **`POST /organizer/competitions/<int:id>/checkin`** takes a form or JSON field `token` and returns JSON. Each request runs these steps:
    1.  `role_required("organizer", "admin")`
    2.  `require_manager(user, event_id_for_competition(id))`
    3.  `scan`

    Errors come back as JSON, following the Error handling table.

##### 33. Scan page files (Create)
*   **The files:**
    *   `app/templates/checkin/scan.html`
    *   `app/static/js/scan.js`
    *   `app/static/vendor/html5-qrcode.min.js`
*   **Page layout:** the page has:
    *   a `<form id="scan-form">` with one text box that has focus when the page loads,
    *   a result panel,
    *   a `<div id="reader">` for the camera,
    *   a "Start camera" button.
*   **How `scan.js` submits codes:** it intercepts the form's `submit` event, and all three input methods end in that submit:
    *   typing a code and pressing Enter,
    *   a USB scanner, which types the code and sends Enter,
    *   a webcam decode, which fills the text box and then calls `form.requestSubmit()`.

    Each submit sends one `fetch` POST with a JSON body `{"token": "…"}` and the headers `Content-Type: application/json`, `Accept: application/json` and `X-CSRFToken`.
*   **How results are shown:**
    *   **`result` field present:** the panel is colored by result. `ok` is `bg-green-100`, `already` is `bg-amber-100`, and anything else is `bg-red-100`. These are written as complete class names in the code, so Tailwind can find them.
    *   **Status 400 or 401:** the panel shows "Your session expired. Reload the page and log in."
    *   **`error` field present** (a 409, 403, 404 or 503 response): the panel shows that error text in red.
    *   **Any other response:** the panel shows "Request failed (status N)".
*   **Camera:**
    *   If `navigator.mediaDevices` is missing, the page shows: "The camera works only at http://localhost:5000 on this laptop. Type the code or use a USB scanner."
    *   Otherwise the button runs `new Html5Qrcode("reader").start({facingMode: "user"}, {fps: 10, qrbox: 250}, onDecode)`.
    *   `onDecode` calls `pause(true)`, submits the form, and calls `resume()` 2 seconds later.
    *   The "Start camera" button is disabled once `start()` resolves.
    *   If `start()` rejects (for example camera permission denied), the page shows "The camera could not start. Type the code or use a USB scanner."

##### 34. `tests/test_checkin.py` (Create)
*   **Results:**
    *   A valid token returns `ok`.
    *   Scanning the same token again returns `already`.
    *   A token from another competition returns `wrong_competition`.
    *   A malformed token returns `unknown`.
    *   A lower-case token, or one with surrounding whitespace, is accepted.
*   **Phases:**
    *   During `registration`, the result is `closed`.
    *   During `check_in`, the result is `ok` (uses `make_competition("check_in")` and `make_entry(..., checked_in=False)`).
    *   On the seeded finalized Poster Contest, org2 scanning s1's token `F1F1F1F1F1F1F1F1` gets `closed`.
*   **Entries below the minimum size:** their members can still check in.
*   **Permissions:**
    *   org1 (event A only) posting to Poster Contest (event B) gets 404, as JSON.
    *   A student gets 403, as JSON.
    *   A logged-out JSON request gets 401.
*   **Server path:** one test posts through the test client with the same headers and JSON body that `scan.js` sends. This covers the server path that all three input methods share (see item 33).

##### 35. `tests/test_concurrency.py` (Modify)
*   **`test_checkin_waits_for_finalize`** (Robotics Relay, org1, s5's token `B5B5B5B5B5B5B5B5`):
    1.  `raw_connection` locks Robotics Relay, sets `status = 'finalized'`, and does not commit.
    2.  A worker calls `scan` with a `ready` event; the test waits for the event.
    3.  After `thread.join(2)`, check that the thread is still alive.
    4.  `raw_connection` commits.
    5.  Join with a 30-second timeout and assert the thread is not alive.
    6.  Check that the worker returned `closed`, that s5's `checked_in_at` is still NULL, and that the status is `finalized`.

#### Milestone M5: Scoring, ranking and finalize

**Depends on:** M4.
**Done when:** `tests/test_scoring.py` and `tests/test_concurrency.py::test_score_waits_for_finalize` both pass.

##### 36. `app/services/scoring.py` (Create)
*   **Write actions:**
    *   **`set_score(user, competition_id, entry_id, value)`:** follows "Enter a score" in Key flows. If the phase is wrong, it raises `WrongPhase`.
    *   **`mark_did_not_compete(user, competition_id, entry_id, flag)`:** follows "Set or clear did not compete" in Key flows.
    *   **`finalize(user, competition_id)`:** follows "Finalize" in Key flows. It catches `pymysql.err.IntegrityError` inside its `with db.competition_transaction(...)` block and raises `FinalizeFailed`, so the whole transaction rolls back.
*   **Read actions:**
    *   **`results(competition_id)`:** reads `v_ranking` together with the team and member names.
    *   **`scoreboard(competition_id)`:** reads `v_entry_total`. The reason an entry can't be ranked comes from its `is_present`, `is_eligible` and `did_not_compete` columns.

##### 37. `app/scoring/routes.py` (Create, with an `__init__.py`). `app/__init__.py` (Modify: register `scoring`)
*   **`GET /organizer/competitions/<int:id>`:** shows the phase and links.
*   **`GET /organizer/competitions/<int:id>/scores`:** shows the score table.
*   **`POST /organizer/competitions/<int:id>/scores`:**
    *   It reads every `score_<entry_id>` field in ascending `entry_id` order and skips blank ones.
    *   It calls `set_score` once per entry, each call in its own transaction.
    *   It stops at the first `ServiceError` and flashes it. Scores saved before that point stay saved.
*   **`POST /organizer/competitions/<int:id>/dnc/<int:entry_id>`:** takes a form field `flag` of `0` or `1`. Rows that are rankable, or currently marked did not compete, have their own one-button form for this.
*   **`POST /organizer/competitions/<int:id>/finalize`:** finalizes the competition. The button's `onsubmit` runs a browser `confirm()` that states the number of ranked entries and certificates (from the scoreboard data).
*   **`GET /competitions/<int:id>/results`:** follows the results rows of the phase table. During `in_progress`, a user who isn't a manager of the event gets 404.
*   **Access:** every `/organizer/...` route runs `role_required`, then `require_manager(user, event_id_for_competition(id))`.

##### 38. Score and results templates (Create)
*   **The files:** `scoring/manage.html`, `scoring/scores.html`, `scoring/results.html`.
*   **Rankable entries** have a score box and a "mark did not compete" form.
*   **Entries marked did not compete** are grayed out and have a "clear did not compete" form.
*   **Absent entries and entries below the minimum size** are grayed out with their reason and have no form.
*   **Tied entries** show the same rank number.

##### 39. `tests/test_scoring.py` (Create)
*   **Setup:** ranking tests use `make_competition("in_progress", higher_wins=…)` and `make_entry(..., checked_in=True, score=…)` for each entry, so any number of entries and either direction can be built.
*   **Ranking:**
    *   Ties rank 1, 1, 3, whether higher or lower scores win.
    *   With ranks 1, 2, 3, 3, all four entries' checked-in members receive placement certificates.
    *   With ranks 1, 1, 1, 4, the fourth entry's members receive no placement certificate.
    *   Absent entries, entries below the minimum size, and did-not-compete entries are not ranked.
*   **`set_score`:**
    *   It works on a rankable entry.
    *   It raises `WrongPhase` before the start time.
    *   It raises `NotRankable` on an absent entry.
    *   It raises `ValidationError` for a value outside the allowed range or with more than 2 decimals.
    *   It raises `NotFound` for an entry of another competition.
    *   It raises `WrongPhase` after finalize.
*   **`mark_did_not_compete`:**
    *   Setting the flag takes the entry out of the ranking.
    *   Clearing the flag puts it back, with its old score.
    *   It raises `NotRankable` on an absent entry.
    *   It raises `WrongPhase` during `check_in`.
*   **Score form:** a blank box is skipped. When one value is bad, the scores before it stay saved.
*   **Finalize:**
    *   It raises `UnscoredEntries`, with the exact list text.
    *   A second finalize raises `WrongPhase` and creates no new rows.
    *   A placed member who checked in gets two certificate rows.
    *   An absent member of a placed team gets none.
    *   Checked-in members of an entry below the minimum size or of a did-not-compete entry get participation certificates only.
*   **Finalize rollback:**
    1.  In Robotics Relay, Alpha is the only rankable entry (Solo is below the minimum, Beta is not checked in, Gamma is absent). Score it with `set_score(org1, robotics_id, alpha_id, Decimal("10.00"))`. Then insert a **placement** certificate for s2 (entry Alpha) directly, with code `ABCDEF000001`.
    2.  Finalize's step 4 succeeds (participation rows for s1, s2, s3, s4), then step 5 hits `uq_cert_member_kind` on s2's placement and raises `FinalizeFailed`.
    3.  **Check:** the status is still `published`, Robotics Relay has **zero** participation certificates (step 4's rows were rolled back), and the only certificate row for Robotics Relay is the hand-inserted placement. This fails if finalize does not run in one transaction.
*   **Results visibility and access:**
    *   A student gets 404 on results during `in_progress`.
    *   A manager gets 404 on results during `registration`.
    *   org2 gets 404 on `GET /organizer/competitions/<Robotics Relay>`.

##### 40. `tests/test_concurrency.py` (Modify)
*   **`test_score_waits_for_finalize`** (Robotics Relay, org1, entry Alpha, value `10.00`): the same steps as `test_checkin_waits_for_finalize`, with the worker calling `set_score`. **Check:** the worker raised `WrongPhase`, `scores` has no row for Alpha, and the status is `finalized`.

#### Milestone M6: Certificates

**Depends on:** M5.
**Done when:**
*   `tests/test_certificates.py` passes.
*   A manual check of one placement PDF in a PDF viewer passes: the name, the competition, the event, "1st place" and the 12-character code all appear, and no text is garbled.

##### 41. `app/pdf.py` (Create)
*   **`build_certificate(row, rank=None) -> bytes`:**
    *   It creates the page with `FPDF(orientation="L", format="A4")`.
    *   It registers `DejaVuSans.ttf` and `DejaVuSans-Bold.ttf` from `current_app.static_folder + "/fonts"` with `add_font`.
*   **What it draws:**
    *   a border,
    *   a title for the certificate kind,
    *   the name,
    *   the competition and the event,
    *   the competition's `starts_at` date,
    *   for placement certificates, "1st place", "2nd place" or "3rd place",
    *   "Verification code: XXXXXXXXXXXX".
*   **Output:** it returns `bytes(pdf.output())`. There is no QR code on the certificate.

##### 42. `app/services/certificates.py` (Create)
*   **`for_user(user)`**
*   **`get_for_download(user, cert_id)`:** queries `WHERE id = %s AND (user_id = %s OR %s = 'admin')` and raises `NotFound` if no row matches. For a placement certificate it also returns the rank from `v_ranking`.
*   **`by_code(code)`:** looks up a certificate for the `/verify` page (Should).

##### 43. `app/certificates/routes.py` (Create, with an `__init__.py`). `app/__init__.py` (Modify: register `certificates`)
*   **`GET /me/certificates`**
*   **`GET /certificates/<int:id>.pdf`:** returns `send_file(BytesIO(pdf_bytes), mimetype="application/pdf", as_attachment=True, download_name=f"certificate-{code}.pdf")`.
*   **`GET /verify/<code>`** (Should): needs no login.

##### 44. Certificate templates (Create)
*   **The files:** `app/templates/certificates/mine.html` and `certificates/verify.html`.
*   **The verify page:**
    *   For a valid code it shows "Valid", with the name, competition, kind, rank and date. It never shows an email address.
    *   For an unknown code it shows "Not found".
    *   Its footer says: "Verification works only on the EventFlow laptop."

##### 45. `tests/test_certificates.py` (Create)
*   **Downloads:**
    *   Each eligible member gets a PDF that starts with `%PDF`.
    *   Another student's certificate ID returns 404.
*   **PDF contents:**
    *   The placement PDF builds, with rank 1 for s1 in Poster Contest.
    *   The name "Łukasz Dvořák" builds without error. Those characters are outside Latin-1, so this shows the DejaVu font is the one in use.
*   **`/verify` page** (Should):
    *   `/verify/A1B2C3D4E5F6` shows s1 and no email address.
    *   An unknown code shows "Not found".

#### Milestone M7: Demo readiness

**Depends on:** M6.
**Done when:**
*   The demo script runs from start to finish after `reset-db --yes`, with Wi-Fi off and no manual edits to the database.
*   `pytest` passes in full.
*   `ruff check .` reports no errors.
*   `docs/designs/eventflow.md` prints to PDF with no table cut off at the page edge and with HTML lists shown as bullets.

##### 46. `docs/demo_script.md` (Create)
1.  **Introduction:** show the lifecycle and phase diagrams from `docs/workflow.md`.
2.  **CUJ 1, as the admin:** show "Spelling Bee" in `/admin/events`, then create and publish a new competition.
3.  **CUJ 2:** s5 creates "Team Nova" on Quiz Bowl and s6 joins with the code. s6 then tries "Register alone" and sees the "already registered" message.
4.  **CUJ 3, as org1 on Robotics Relay:**
    1.  Type one of Beta's tokens and scan the other with the webcam.
    2.  Enter scores that tie Alpha and Beta.
    3.  Finalize.
    4.  Show that score edits are now refused.
5.  **CUJ 4:**
    1.  As s1, download both PDFs.
    2.  Verify `A1B2C3D4E5F6` (Should).
    3.  Log in as s3 and show the 404 on s1's certificate.
6.  **Close:** show the permissions table and the Non-Goals.

**Recovery and preparation:**
*   **Reset:** run `flask --app app reset-db --yes`.
*   **If the database is down:** open an Administrator terminal and run `net start MySQL84`.
*   **Checklist, the day before and again an hour before:** MySQL running; `flask --app app check` all OK; `reset-db --yes` run within 7 days and after the last rehearsal (a rehearsal finalizes Robotics Relay); webcam works at `http://localhost:5000`; s6's QR code printed or on a phone; Wi-Fi off.

##### 47. `docs/workflow.md` (Create)
*   The lifecycle and phase diagrams.
*   The permissions table.
*   The Non-Goals.

#### Should and Could items

Should 1 (`/verify`) is built in M6. Build the rest only after M7, in the order listed (it follows the cut order in reverse: the last item listed is the first cut). None of them changes the schema. The `audit_log` table is already in `schema.sql`.

##### 48. Should 1: `/verify`
*   Already covered by items 42–45.

##### 49. Should 3: Audit log
*   **Create** `app/services/audit.py` with `log(cur, user_id, action, target_type, target_id, detail)`. It writes using the open transaction's cursor.
*   **Modify** these files to call it:
    *   `app/services/checkin.py`
    *   `app/services/scoring.py` (`set_score`, `mark_did_not_compete`, `finalize`)
    *   `app/services/events.py` (publish, close registration)
*   **Create** `tests/test_audit.py`. It checks that a rolled-back action leaves no audit row.

##### 50. Should 2: CSV export
*   **Modify** `app/scoring/routes.py`. Add `GET /organizer/competitions/<int:id>/export.csv`, built from `results()` with the `csv` module. Managers only.
*   **Modify** `tests/test_scoring.py`. Add a test for the column headers and rows.

##### 51. Could 3: Admin reopen
*   **Modify** `app/services/scoring.py`. Add `reopen(admin, competition_id, reason)`:
    1.  Lock the competition and require `finalized`.
    2.  Run `DELETE FROM certificates WHERE competition_id = %s`.
    3.  Set `status = 'published'` and `finalized_at = NULL`.
    4.  Write an audit row.
*   **Modify** `app/admin/routes.py`. Add `POST /admin/competitions/<int:id>/reopen`, with the form field `reason`.
*   **Modify** `app/templates/admin/events.html`. Add the reopen button.
*   **Create** `tests/test_reopen.py`:
    *   Old codes return "Not found".
    *   Finalizing again issues new codes.
    *   A non-admin gets 403.

##### 52. Could 2: Attendance refresh
*   **Modify** `app/checkin/routes.py`. Add `GET /organizer/competitions/<int:id>/attendance.json`.
*   **Modify** `scan.js`. Request the count every 3 seconds.

##### 53. Could 1: "SQL explained" panel
*   **Modify** `app/scoring/routes.py` (the results route reads the `v_ranking` part of `sql/views.sql` and passes it to the template) and `scoring/results.html` (a collapsible `<pre>` that shows it).

### Approved implementation deviations

Differences between this plan and the shipped code, each accepted at its milestone review. Later milestones add their own.

**M2 (approved 2026-12-01):**

| Deviation | Reason |
| --- | --- |
| `higher_wins` is a select ("Higher score wins" / "Lower score wins"), not a checkbox. | A disabled (frozen) field is not submitted. With a checkbox, "absent" would mean "unchecked" and change the value; with a select, an absent field means "unchanged". |
| The student nav left out My entries and My certificates until their pages ship. | The nav links only pages that exist. **Resolved in M3a:** My entries is now in the student nav. My certificates joins in M6. |
| An admin cannot deactivate their own account. | It would lock the only admin out, with no way back in except SQL. |
| Only organizer accounts can be assigned to an event. | Admins already manage every event; assigning a student would grant staff access. |
| `events.visible_competition` also hides the competitions of a draft event from students. | A published competition under a draft event must stay invisible until the event is published. |
| Close registration lives on the competition edit page, in a free-standing bay, not in the events table. | An irreversible action is not placed in a table row (DESIGN.md, The Bay). |

**M3a (approved 2026-12-01):**

| Deviation | Reason |
| --- | --- |
| `registration.leave` checks, under the lock, that the caller is a member of the entry *before* it checks the phase. The design checks the phase first and relies on the `DELETE` row count. | A non-member always gets 404, in every phase. Checking the phase first would answer `RegistrationClosed` for someone else's entry in a closed competition, which tells the caller that the entry exists. |
| `db.competition_transaction` also treats a competition of a draft event as not found for students (the post-lock read joins `events`). | The same rule as the M2 `visible_competition` deviation, now enforced inside the lock, so registration cannot reach a competition the student cannot see. |
| The registration routes and `/me/entries` are for students only (`role_required("student")`); admins and organizers get 403. | The design says staff do not register. A staff account has no entries to show. |
| My entries offers Withdraw only on individual entries. Team entries (seed data has one) are shown read-only. **Resolved in M3b:** team entries get a Leave team bay. | Leaving a team is team-membership management, which is M3b. `registration.leave` already serves both, as the design specifies. |
| My entries hides the QR code once a competition's results are final. | The code has no use after finalize, and the page stays shorter. |
| Forms marked `data-once` disable their submit button after the first submit (`app/static/js/once.js`). | Stops accidental double clicks. Correctness does not depend on it: the server re-checks under the lock and the unique key is the final guard. |

**M3b (approved 2026-12-01):**

| Deviation | Reason |
| --- | --- |
| A refusal from a registration form on the event page (register, create a team, join) is shown inside that competition's registration block (inside the create or join form when the refusal is about that form), not as a page-level flash. The route stores it in the session with the form's section id and the typed value, and redirects to `/events/<id>#c-<cid>-registration`; the failing field gets `aria-invalid` and keeps its value. A post without a section id, or whose Referer is not an event page, falls back to the page-level flash. | At 375px the join form can be more than 1,500px below the top-of-page alert, so the refusal was out of view (the M3a review found the same problem with the success alert). The section id is used only to place the alert; every rule is still checked by the service under the lock. |
| `registration.leave` returns `(competition title, team name or None)` instead of nothing. | The flash after leaving names the team ("You left team Nova in Quiz Bowl."). |
| My entries shows a team's join code only while registration is open. Design item 25 says every member can see it; that still holds during registration. The M3a assertion that the seeded Solo code (Robotics Relay, in progress) is visible was changed to assert it is hidden. | After registration closes a shared code can only be refused ("Registration for this competition is closed."), so showing it invites a dead end. |
| While registration is open, each team member sees the join code with a local Copy button (`app/static/js/copy.js`). Where the clipboard API is unavailable (plain http over the school LAN), it selects the code for a manual copy. | Sharing the code is the main step in forming a team; the button stays hidden until the script runs. |

**M4 (approved 2026-12-01; M4 is conditionally complete until the physical webcam scan in its done-when passes):**

| Deviation | Reason |
| --- | --- |
| The scan result panel uses the design system's alerts (`ef-alert-success`, a new `ef-alert-warning` from the existing warning tokens, `ef-alert-error`), each with its own icon and heading ("Checked in", "Already checked in", "Not for this competition", "Unknown code", "Check-in is closed"), instead of `bg-green-100`, `bg-amber-100` and `bg-red-100`. | Those Tailwind colours are outside the Working Console tokens and have no dark-theme values; colour alone would also break the Never Colour Alone rule. |
| `scan` returns only `{"result": ...}` for `wrong_competition`, `unknown` and `closed`; `name`, `team` and `checked_in_at` come back only for `ok` and `already`. | A rejected token must not tell an organizer who holds it in another event. |
| The route returns `checked_in_at` as laptop-local text ("Tue 1 Dec, 21:44"), formatted with the existing `when` filter. | `jsonify` would turn the naive local `datetime` into an HTTP date labelled GMT. |
| After a webcam decode the camera resumes once the result is shown **and** at least 2 seconds have passed, rather than on a fixed 2-second timer. A **Stop camera** button and leaving the page (`pagehide`) release the camera. Where the page is not a secure context, the camera buttons are hidden and the design's message is shown. | A slow response must not let the camera read the next code before the organizer has seen the last result; a camera left on drains the laptop and keeps its light on; a button that cannot work is not shown. |
| Every Enter queues one code (first in, first out) and clears the box at once; codes are sent one at a time, each as soon as the previous answer is shown, and the panel says how many are waiting. Every answer, including a failed request, is also added to a "Recent scans" list (last 8) with its code. The code box is never disabled. | A USB scanner keeps typing; a disabled box would swallow its keystrokes, a merged or dropped code would leave a student unchecked, and answers that pass quickly while a queue drains must still be readable. (Changed in the M4 follow-up from a one-slot hold, which merged a third code into the held one.) |
| The scan page shows the attendance count and member list as of page load; this page's own `ok` scans raise the count and mark the member's row. There is no polling. | The design's `attendance()` feeds the page; polling every 3 seconds is Could 2 and is not built. |
| `/organizer` gains a **Check in** link for competitions in `check_in` or `in_progress`; the scan page shows no scan controls in other phases, only why check-in is not open. | The scan page needs an entry point, and controls that can only answer "closed" are not shown. |
| Only the built asset folders under `/static/` (`css`, `fonts`, `js`, `vendor`) are served; anything else, such as `src/input.css` or a review snapshot folder, returns 404. The check runs on the lower-cased, normalized path. | Working files must never be served; Windows file names ignore case and `css/../src` would otherwise slip past a prefix check. |
| `tests/test_concurrency.py::test_same_token_scanned_twice_at_once_checks_in_once` is added beyond the design's list. | Two staff scanning one code at the same moment must record one check-in; the design had no test for it. |
| `start.bat` (new) starts EventFlow with one double-click. | Requested with M4; see README "Everyday start". |

**M4 follow-up (approved 2026-12-02):**

| Deviation | Reason |
| --- | --- |
| `WTF_CSRF_TIME_LIMIT = None`: a CSRF token lasts as long as the login session instead of Flask-WTF's default hour. | A scan page opened at the start of check-in would otherwise answer every scan with "session expired" an hour later. |
| `once.js` focuses the `[autofocus]` field on `load`. | Chromium skips `autofocus` when the URL has a `#fragment`, which every "refused; scroll to it" redirect uses (M3b team forms, M5 score form). |
| Camera reads go straight into the scan queue without touching the code box, and the code box gets focus again once the camera is on; the waiting count has its own status line. | A camera read must not overwrite a half-typed code, and a USB scanner must keep working after Start camera. |

**M5 (approved 2026-12-02):**

| Deviation | Reason |
| --- | --- |
| Finalize uses the free-standing bay with the `<details>` two-step ("Finalize…" then "Yes, finalize results"), whose text states the ranked entries and the participation and placement certificates as of page load, instead of a browser `confirm()`. | The M2 deviation already replaced `confirm()` with the bay for irreversible actions; the counts are shown before the step, as the design asks. |
| A refused score is shown beside its entry (the typed value kept, the box `aria-invalid` and focused) instead of as a page-level flash; when earlier scores in the same save were stored, a success alert says how many. | At 375px a long score table puts a top alert out of view; the M3b team forms do the same. The route stores the refusal in the session for one page view only. |
| The results page shows managers a "Not ranked" list with each entry's reason; a student sees only their own entry's reason. Ties are listed by entry name, then entry id. | Staff need the reasons to finish scoring; other students' attendance is not theirs to see. The order inside a tie does not change the rank. |
| `GET /organizer/competitions/<id>` lists the three tasks (check in, scores, results) with what is open in the current phase; competition titles on `/organizer`, finalized competitions on the event page and My entries link to the right page. | The design names the manage page and the results route but no way to reach them. |
| `mark_did_not_compete` refuses a flag other than 0 or 1 with `ValidationError`. | The route takes a form field; anything else is a malformed request. |
| `tests/test_concurrency.py::test_two_finalizes_at_once_issue_certificates_once` is added beyond the design's list. | Two staff finalizing at the same moment must finalize once and issue each certificate once. |

**M6 (approved 2026-12-02; the unsupported-script refusal is conditionally approved pending the Tamil and Devanagari investigation in M7):**

| Deviation | Reason |
| --- | --- |
| The certificate also draws "as a member of team <name>" for a team entry, and words the fixed parts: "Certificate of Participation" / "Certificate of Placement", "This certifies that", "took part in" or the place then "in", and "Held on <weekday day month year>" (the competition's `starts_at`). | The team line was asked for with M6; the rest is the design's list (kind title, name, competition, event, date, place, code) in sentence form. |
| `build_certificate` refuses (`UnsupportedCharacters`, shown on My certificates) any name or title with characters the bundled DejaVu fonts cannot draw, and any right-to-left or Indic script (Hebrew, Arabic, Devanagari and similar), which fpdf2 would draw unshaped. It also raises if a placement row has no 1st-3rd rank or the layout would not fit on one page. | fpdf2 draws a missing glyph as a blank without an error; a certificate must never silently lose characters. Latin, Greek and Cyrillic are drawn and were checked. |
| Names, team lines and titles shrink to fit one line, then wrap onto at most two lines down to a floor size; the content block is measured and centred vertically. | The validation maximums (100-character names, 150-character titles, 60-character team names) must fit on one A4 page without overlapping the borders. |
| The PDF response carries `Cache-Control: no-store`. | A certificate is personal data and the laptop's browser may be shared. |
| `GET /verify` shows a code form that redirects to `/verify/<code>`; codes are matched case-insensitively after trimming; a malformed code is "Not found" without a query. | The design names `/verify/<code>` and "entering a code" but no form to enter it. |
| A finalized results page tells a student who holds certificates for that competition where to download them (My certificates). | An entry point from the results the student is reading. |

**M7 student-page improvements (pending approval):**

| Deviation | Reason |
| --- | --- |
| `when` (the date filter) now includes the year everywhere ("Tue 9 Dec 2026, 23:59"), and relative deadlines ("in 6 days") are added beside the closing time on the event page and home, computed from the database's own `NOW()` read with each row. | The second critique asked for the year and a relative deadline; using the row's clock keeps the words consistent with the phase. |
| Students see their open registrations first on the event page, and compact panels (with a "Details and phases" disclosure) for competitions they cannot act on. Staff keep start-time order and full panels. | The one competition a student can still enter was the last panel on a 2,000-2,900px page. |
| The event page's schedule table becomes an index (Competition, Starts, Your status) without venue and team size; those live once in each section. | Removes repeated information; "Your status" shows Registered or the deadline on every screen size. |
| When registering alone is allowed, Create a team and Join a team sit in a "Registering with a team?" disclosure (closed on phones, open on wide screens, opened by the server when a team form was refused). For team-only competitions they are shown directly. | Keeps one tap for the common case on a 375px screen without hiding the only way into a team-only competition. |
| The primary-action rule is "one per independent task section". | An event page holds several independent competitions, each with its own registration. |
| Each home-page row links the event and, separately, the next open competition's section. | A student between lessons should reach the competition in one tap. |

### Verification Plan

**Commands:**

*   **Build:** `tailwindcss.exe -i app/static/src/input.css -o app/static/css/output.css --minify` completes with no errors.
*   **Health check:** `flask --app app check` prints OK three times (database, fpdf2, and one check for both font files).
*   **Lint:** `ruff check .` reports no errors.
*   **Tests:** `pytest` passes against `eventflow_test` at the end of every milestone.
*   **Coverage rule:** every service function that writes data has at least one named test in items 13–45. This is checked by reading those lists when each milestone closes.

**Required tests** (Goals → Must 11):

| Requirement | Test file |
| --- | --- |
| Registering twice gives a clean error | `test_registration_individual.py` |
| The race for the last team place (R1) | `test_concurrency.py`: `test_last_slot_race_via_service`, `test_last_slot_join_blocks_behind_lock`, `test_stale_snapshot_regression` |
| Check-in and scoring wait for finalize | `test_concurrency.py`: `test_checkin_waits_for_finalize`, `test_score_waits_for_finalize` |
| Ranking with ties, absent entries, entries below minimum size and did-not-compete entries | `test_scoring.py` |
| Finalize is all-or-nothing and can't be repeated | `test_scoring.py` |
| Permissions return 403 or 404 | `test_events.py`, `test_registration_individual.py`, `test_checkin.py`, `test_scoring.py`, `test_certificates.py` |
| Bad or out-of-phase QR tokens are rejected | `test_checkin.py` |
| A failed write rolls back, and transactions can't be nested | `test_setup.py`, `test_registration_individual.py` |
| PyMySQL 1062 and 3819 errors are parsed and mapped | `test_setup.py` |

**Concurrency:** the `test_concurrency.py` tests are the only proof that the R1 fix (the race for a team's last place) and the finalize serialization work. They must run against a real MySQL 8.4 server. **R1: the three M3b tests passed on MySQL 8.4 on 2026-12-01** (and failed with the competition lock removed). **M4: `test_checkin_waits_for_finalize` passed on 2026-12-01** (and failed with the lock removed). **M5: `test_score_waits_for_finalize` passed on 2026-12-01** (and failed with the lock removed). All five mandatory concurrency tests now pass; the extra same-token and double-finalize tests stay in the suite. R1 is verified when the three M3b tests pass; finalize serialization is verified by the M4 and M5 tests. A failing mandatory test blocks its milestone.

**Manual checks, with pass conditions:**

*   **Webcam:** scanning a seeded Beta token at `http://localhost:5000` returns `ok` (QR printed or photographed from s6's `/me/entries`, as in M4).
*   **PDF:** the placement PDF shows the name, the competition, the event, "1st place" and the code, with no garbled text.
*   **Demo:** the demo script runs with Wi-Fi off.
*   **Printing:** the design document prints to PDF with no table cut off at the page edge and with HTML lists shown as bullets.

--------------------------------------------------------------------------------

*Drafted with EGM*
