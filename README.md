# EventFlow

EventFlow is a school event management platform: students discover events and register alone or in teams, organizers check people in by QR code and score competitions, and the system ranks results and produces PDF certificates. It runs locally on one Windows laptop with Flask and MySQL 8.4, and works without an internet connection.

EventFlow is a **CBSE Class XII Computer Science practical project**.

## Problem statement

School events (science fairs, quiz days, arts days) are usually run with paper lists and spreadsheets. Registrations are lost or duplicated, team membership is unclear, attendance is taken by calling names, scores are added up by hand, and certificates are typed one at a time. EventFlow replaces that with one database-backed workflow: one record per registration, one scan per attendance, rankings computed by SQL, and certificates issued only from final results.

## Features

* **Events and competitions:** an event holds competitions, each with a venue, a registration deadline, a start and end time, a team size range and a scoring direction (higher or lower wins). Draft items are hidden from students. The phase (registration, check-in, in progress, finalized) is derived from the database clock.
* **Individual and team registration:** students register alone, create a team (and get a join code to share) or join a team by code. Team capacity, duplicate registrations and registration deadlines are enforced inside database transactions. Students can withdraw or leave a team until registration closes.
* **QR attendance:** every member has a personal QR code. Organizers scan it with a webcam or a USB scanner, or type the code. Invalid, duplicate and wrong-competition codes are rejected.
* **Scoring and ranking:** organizers enter scores or mark "did not compete". Ranks, ties and eligibility come from SQL views (`RANK()`), never from Python. A competition cannot be finalized while scores are missing.
* **Certificates:** finalizing issues participation and placement certificates from the stored results. Students download their own PDFs; anyone at the laptop can verify a certificate by its 12-character code.
* **Offline by design:** all CSS, JavaScript, fonts and icons are local, QR codes and PDFs are generated on the laptop, and nothing is fetched from the internet at run time.

## Roles

| Role | What they do |
| --- | --- |
| Administrator | Creates events and competitions, publishes them, assigns organizers, manages user accounts. |
| Organizer | Works only on the competitions of events they are assigned to: attendance scanning, scores, finalizing. |
| Student | Signs up, discovers events, registers (alone or in a team), sees entries and QR codes, results and certificates. |

## Technology stack

Python 3.14, Flask 3.1 (blueprints, Jinja2 templates), Flask-WTF (CSRF), PyMySQL, MySQL 8.4 (InnoDB, SQL views, transactions), Tailwind CSS 4 (compiled stylesheet committed), fpdf2 and DejaVu fonts (certificates), qrcode (QR images), html5-qrcode (webcam scanning), pytest and ruff.

## Architecture

```text
Browser  ->  Flask blueprints (auth, events, admin, registration, checkin, scoring, certificates)
                 |  routes validate input and call
                 v
             services/  (business rules, one module per area; ServiceError for user-facing refusals)
                 |  all SQL is parameterized; writes run in db.transaction()
                 v
             MySQL 8.4  (tables + views v_entry_total and v_ranking)
```

* `app/db.py` opens one connection per request and provides `transaction()` and `competition_transaction()`, which lock the competition row first so concurrent registrations, scans and finalizations are serialized.
* `app/pdf.py` builds certificates; `app/services/certificates.py` reads them only from stored rows.
* `app/static/` holds the compiled stylesheet, scripts, fonts and the vendored scanner library.

## Database design

Tables: `users`, `events`, `event_organizers`, `competitions`, `entries`, `entry_members`, `scores`, `certificates`, `audit_log`. Views: `v_entry_total` (presence, eligibility, total) and `v_ranking` (`RANK()` over eligible entries).

An individual registration and a team registration are the same thing: one `entries` row with one or more `entry_members` rows. Unique keys enforce one entry per student per competition, unique QR tokens, unique team names per competition and unique join codes. See [`sql/schema.sql`](sql/schema.sql) and [`sql/views.sql`](sql/views.sql); the full design and its rationale are in [`docs/designs/eventflow.md`](docs/designs/eventflow.md). An ER diagram is planned for the final documentation (see Project status).

## Project status

EventFlow is in release preparation. The application milestones M0 to M6 (setup, accounts, events, registration, QR check-in, scoring and certificates) are implemented, and the automated test suite, including the concurrency tests, was passing on MySQL 8.4 at the last run. Still outstanding at the time of writing:

* physical verification of webcam and USB-scanner check-in on real hardware;
* an installation test on a second, clean machine;
* the final practical documentation (ER diagram, flowchart, demonstration script).

Treat nothing in this list as verified until the design document says so.

## Installation and setup (Windows)

### 1. MySQL 8.4

1. Install MySQL 8.4 LTS.
2. Start it from an **Administrator** terminal:

   ```text
   net start MySQL84
   ```

3. Open the MySQL client as root and create the databases and the app user (pick your own password):

   ```sql
   CREATE DATABASE eventflow CHARACTER SET utf8mb4; CREATE DATABASE eventflow_test CHARACTER SET utf8mb4;
   CREATE USER 'eventflow'@'localhost' IDENTIFIED BY '<password>';
   GRANT ALL ON eventflow.* TO 'eventflow'@'localhost'; GRANT ALL ON eventflow_test.* TO 'eventflow'@'localhost';
   ```

### 2. Python 3.14

```text
py -3.14 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env`: set `DB_PASSWORD` to the password from step 1.3, and `SECRET_KEY` to a long random string.

### 3. Tailwind CSS

Download `tailwindcss-windows-x64.exe` from the Tailwind CSS GitHub releases page, rename it to `tailwindcss.exe` and put it in the project root (git ignores it). This project was built with **Tailwind v4.3.5**; any v4.x works, v3 does not.

The built `app/static/css/output.css` is committed. Rebuild it after changing templates:

```text
tailwindcss.exe -i app/static/src/input.css -o app/static/css/output.css --minify
```

### 4. Vendored files

These are committed, so nothing is downloaded at install or run time. Download them again only to refresh them. Licenses sit next to the files and are summarised in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md).

* **DejaVu Sans** (`app/static/fonts/`): certificate PDFs; dejavu-fonts release 2.37. License in `DejaVu-LICENSE.txt`.
* **Lexend** and **Atkinson Hyperlegible Mono** (`app/static/fonts/`): web interface fonts, SIL Open Font License 1.1 (`Lexend-LICENSE.txt`, `AtkinsonHyperlegibleMono-LICENSE.txt`).
* **html5-qrcode 2.3.8** (`app/static/vendor/`): webcam QR scanning, Apache License 2.0 (`html5-qrcode-LICENSE.txt`). SHA-256 of `html5-qrcode.min.js`: `660b12437b1d747e3e68b8be0685c08cb728140110ad213f167b14b66f8b1d8e`.

### 5. First run

```text
flask --app app check
flask --app app reset-db --yes
flask --app app run
```

`check` must print `OK` three times (database, fpdf2, fonts). Then open <http://localhost:5000>.

### 6. Everyday start: double-click `start.bat`

After the first run, double-click **`start.bat`** in the project folder (or run it from any terminal or folder). It:

1. checks that the **MySQL84** service is running, and tries to start it if not. Starting a service needs administrator rights: if that fails, right-click `start.bat` and choose **Run as administrator**, or start MySQL84 in `services.msc`;
2. checks that `venv\Scripts\python.exe` and `.env` exist;
3. runs `flask --app app check`;
4. checks that port 5000 is free, and names the program using it if not;
5. starts EventFlow at <http://localhost:5000> (debug mode off) and opens <http://localhost:5000/login> in your default browser once the server answers.

Keep the window open while you use EventFlow; press **Ctrl+C** in it to stop the server (answer `Y` if Windows asks to terminate the batch job). Every problem is explained in the window, which stays open until you press a key. `start.bat` never resets the database, installs packages or changes data, and it works offline.

## Certificates

* **Issuing:** when an organizer finalizes a competition, EventFlow writes one participation certificate for every member who checked in, and a placement certificate for checked-in members of entries ranked 1st to 3rd (ties included). Nothing else creates certificates.
* **Downloading:** a student opens **My certificates** (top navigation) and clicks **Download PDF**. The PDF is built on demand with fpdf2 and the bundled DejaVu fonts (A4 landscape) and is never stored. A student can download only their own certificates; an admin can download any. Downloading changes nothing in the database.
* **Checking:** anyone at this laptop can open <http://localhost:5000/verify> and type the 12-character code printed at the foot of a certificate. It shows the name, competition, certificate type, place and date, never an email address.
* **Characters:** names and titles in Latin, Greek and Cyrillic scripts print correctly. A name with characters the bundled font cannot draw (for example Chinese) or a right-to-left or Indic script is refused with a message naming the characters (and asking the student to see an admin), rather than printed with gaps.

## Tests

```text
pytest
ruff check .
```

The tests run against `eventflow_test` only and refuse any database whose name does not end in `_test`. Each test starts from a freshly reset, seeded database.

## Demo data

Run `flask --app app reset-db --yes` shortly before a demo, and again after any rehearsal: seed times are relative to the moment of the reset (Quiz Bowl's registration stays open for 7 days), and a rehearsal finalizes Robotics Relay.

**Logins** (password `demo1234` for every account):

| Email | Role |
| --- | --- |
| `admin@eventflow.test` | admin |
| `org1@eventflow.test` | organizer of Spring Science Fair |
| `org2@eventflow.test` | organizer of Winter Arts Day |
| `s1@eventflow.test` … `s8@eventflow.test` | students |

**Robotics Relay join codes and QR tokens:**

| Team | Join code | Member tokens |
| --- | --- | --- |
| Alpha | `ALPHA2` | s2 `A2A2A2A2A2A2A2A2`, s3 `A3A3A3A3A3A3A3A3`, s4 `A4A4A4A4A4A4A4A4` |
| Beta | `BETA22` | s5 `B5B5B5B5B5B5B5B5`, s6 `B6B6B6B6B6B6B6B6` |
| Gamma | `GAMMA2` | s7 `C7C7C7C7C7C7C7C7`, s8 `C8C8C8C8C8C8C8C8` |
| Solo | `S2L222` | s1 `D1D1D1D1D1D1D1D1` |

Other tokens: s1 in Quiz Bowl `E1E1E1E1E1E1E1E1`; Poster Contest s1–s4 `F1F1F1F1F1F1F1F1` to `F4F4F4F4F4F4F4F4`.

**Poster Contest certificate codes:** participation s1 `A1B2C3D4E5F6`, s2 `B2C3D4E5F6A1`, s3 `C3D4E5F6A1B2`; placement s1 `D4E5F6A1B2C3`, s2 `E5F6A1B2C3D4`, s3 `F6A1B2C3D4E5`.

## Technical notes

* **Webcam scanning** works only when the scan page is opened at `http://localhost:5000` on this laptop. Browsers allow the camera only in a secure context (HTTPS, `localhost` or `127.0.0.1`); at an address such as `http://192.168.x.x:5000` the page hides the camera buttons and says so. Typed codes and USB barcode scanners work everywhere, because a USB scanner types into the code box like a keyboard and presses Enter. The browser asks for camera permission only when you click **Start camera**; **Stop camera**, or leaving the page, turns the camera off.
* **Copying a join code** uses the clipboard on `localhost`; on a plain-http LAN address the browser has no clipboard API, so the Copy button selects the code and copies it the older way, or asks you to copy the selected code yourself.
* **Certificate verification** (`/verify`) works only on this laptop, because the app is not hosted.
* **PDF text checks in the tests** use a small standard-library reader (`tests/pdftext.py`); no PDF library is needed to run the tests.

## Out of scope

* Email verification, notifications, self-service password reset.
* HTTPS, hosting, scanning from other devices, or verifying certificates off this laptop.
* Payments, a public API, a single-page-app framework.
* A certificate template editor, QR codes on certificates, revoking certificates.
* A team captain, invite-and-accept flow, renaming teams or removing other members.
* Sessions or rounds inside a competition; stored workflow states beyond draft, published and finalized.
* Real-time push updates.
* Weighted scoring, multiple judges, a judge role.
* Leaderboards, analytics, a ZIP of all certificates, a score-guard trigger.
* Deleting events, competitions or users through the app (users are deactivated instead).

## Offline operation

Everything runs on the laptop: MySQL and Flask on `localhost`, local CSS, scripts, fonts and icons, QR codes and PDFs generated in-process. The only thing that needs a network connection is the one-time `pip install` and, if you rebuild the stylesheet, downloading the Tailwind executable.

## Known limitations

* The app is built for one laptop; it is not hosted and has no HTTPS, email or password reset.
* Webcam scanning works only at `http://localhost:5000` (browsers allow the camera only in a secure context).
* Certificates cannot yet print Tamil, Devanagari or other scripts that need text shaping; such names are refused with a clear message instead of being altered.
* Certificate verification works only on the EventFlow laptop.

## Possible future enhancements

* Certificates in Tamil, Devanagari and other shaped scripts (needs a text-shaping library and bundled fonts).
* Leaderboards and analytics, an audit trail, CSV export and reopening a finalized competition.
