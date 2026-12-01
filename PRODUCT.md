# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

**Primary: students.** They browse upcoming school events and competitions, register alone or create and join teams with a 6-character join code, show their personal QR code at check-in, see final results, and download their PDF certificates. When a design decision trades one audience against another, students win.

**Secondary: staff.**
- **Organizers** are assigned to specific events. On the day they check people in (typed code, USB scanner or laptop webcam), enter one score per entry, mark entries "did not compete", and finalize.
- **Admins** create and publish events and competitions, assign organizers, and activate or deactivate users.

**Evaluators:** the project is a school practical with portfolio value. A 10-minute demo walks through every role, so staff screens must still look complete.

## Product Purpose

EventFlow runs a school competition from start to finish in one place: discovery and schedules, individual and team registration, QR check-in, scoring, automatic ranking, and PDF certificates issued when results are finalized. It replaces disconnected tools: Google Forms for sign-up, spreadsheets for lists and scores, paper sign-in sheets, and certificates made one at a time in a word processor. Each fact is entered once, and lists, attendance, rankings and certificates are worked out from it.

Success means the full workflow runs end to end on one laptop without anyone editing the database by hand.

## Positioning

One record from sign-up to certificate. The database enforces the rules spreadsheets cannot: one entry per student per competition, team size limits, and no score changes after finalizing. Rankings are always calculated live, never typed in. Certificates come straight from those results and carry a verification code.

## Operating Context

- **Hosting:** runs locally on one Windows laptop at `http://localhost:5000`. It is not hosted, and there is no HTTPS.
- **Event day:** an organizer at a desk checks students in, by typing the code, scanning it with a USB scanner, or holding a QR code (printed or on a phone) to the laptop webcam. The webcam works only at `localhost`.
- **Lifecycle:** each competition goes through registration, then check-in, then in progress, then finalized. The phase is worked out from the competition's times.
- **Certificate checks:** the verification code is checked on the same laptop at `/verify/<code>`.
- **Demo:** run from seeded data after `flask --app app reset-db --yes`, with Wi-Fi off.

## Capabilities and Constraints

- **Stack:** Flask, MySQL 8.4 and Python 3.14, with server-rendered Jinja templates, Tailwind CSS v4 (standalone CLI) and a little JavaScript. There is no single-page-app framework.
- **Roles and permissions:** a user with the wrong role gets 403. An organizer not assigned to an event gets 404 on its management pages. Anyone else's entries and certificates return 404.
- **Terminology:** event, competition, entry (an individual registration or a team), member, join code, QR token, check-in, rankable, "did not compete", finalize, participation certificate, placement certificate, verification code.
- **Finality:** finalizing cannot be undone in the MVP.
- **Certificates:** one fixed layout per kind, with no QR code.
- **Non-goals:** email, notifications, hosting, payments, a public API, a team captain, leaderboards and analytics, judging rubrics, real-time push updates.
- **Full specification:** `docs/designs/eventflow.md`.

## Brand Commitments

- **Name:** the product is called "EventFlow". It is a standalone name, not tied to any school's identity.
- **No existing brand assets:** there is no existing logo, crest or set of colors. Don't invent a school name or school branding.

## Evidence on Hand

- **Seed data:** the only content is the demo data in `sql/seed.sql`:
  - three events: Spring Science Fair, Winter Arts Day and Sports Day,
  - four competitions: Quiz Bowl, Robotics Relay, Spelling Bee and Poster Contest,
  - eleven demo accounts.
- **No social proof:** there are no real users, testimonials, metrics or press. Don't fabricate any.

## Product Principles

1. **Students first.** Registration, my entries, my QR code and my certificates must be the clearest paths in the product.
2. **Enter each fact once.** Never ask a user to re-type something the system already knows. Show calculated results instead of editable copies.
3. **Rules are visible before they bite.** Show the phase, deadlines, team size limits and finality before someone acts, and explain every refusal in plain words.
4. **Event-day speed.** Check-in and score entry must work quickly at a busy desk, with immediate, unambiguous feedback.
5. **Demo-complete.** Every role's screens must be finished enough to walk through in front of an examiner.

## Accessibility & Inclusion

No formal standard is required. Follow good defaults: readable contrast, labeled form fields, full keyboard use, and layouts that work at 375 px wide with no horizontal scrolling (a stated design requirement). Names with characters outside Latin-1 must display correctly, including on PDFs.
