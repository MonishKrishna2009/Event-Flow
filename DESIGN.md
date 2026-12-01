---
name: EventFlow
description: A dark-first working console for running a school competition from sign-up to certificate, offline on one laptop.
world: "digital-design-canon-dark-first-developer-console"
colors:
  ground: "#0d1117"
  panel: "#151a22"
  elevated: "#1b212b"
  seam: "#262c36"
  seam-strong: "#3a4250"
  text: "#e6edf3"
  muted: "#8b949e"
  accent: "#1f6feb"
  accent-hover: "#1a5fd0"
  accent-ink: "#79c0ff"
  on-accent: "#ffffff"
  success: "#56d364"
  success-bg: "#12261a"
  warning: "#e3b341"
  warning-bg: "#2a220f"
  danger: "#f85149"
  danger-bg: "#2a1215"
  info-bg: "#0f2038"
  selection: "#1f3b66"
  input-bg: "#0d1117"
  ground-light: "#f6f8fa"
  panel-light: "#ffffff"
  elevated-light: "#f0f3f6"
  seam-light: "#d0d7de"
  seam-strong-light: "#afb8c1"
  text-light: "#1f2328"
  muted-light: "#59636e"
  accent-light: "#0969da"
  accent-hover-light: "#0757b8"
  accent-ink-light: "#0550ae"
  success-light: "#1a7f37"
  success-bg-light: "#dafbe1"
  warning-light: "#8a5c00"
  warning-bg-light: "#fff8c5"
  danger-light: "#cf222e"
  danger-bg-light: "#ffebe9"
  info-bg-light: "#ddf4ff"
  selection-light: "#b6d7ff"
  input-bg-light: "#ffffff"
typography:
  headline:
    fontFamily: "Lexend, Segoe UI, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 600
    lineHeight: 1.25
    letterSpacing: "-0.01em"
  title:
    fontFamily: "Lexend, Segoe UI, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 600
    lineHeight: 1.25
    letterSpacing: "-0.01em"
  wordmark:
    fontFamily: "Lexend, Segoe UI, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 600
    letterSpacing: "-0.01em"
  body:
    fontFamily: "Lexend, Segoe UI, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: "Lexend, Segoe UI, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 500
    lineHeight: 1.6
  hint:
    fontFamily: "Lexend, Segoe UI, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
  column-head:
    fontFamily: "Lexend, Segoe UI, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 500
    letterSpacing: "0.12em"
  mono:
    fontFamily: "Atkinson Hyperlegible Mono, ui-monospace, Consolas, monospace"
    fontWeight: 400
    letterSpacing: "0.06em"
    fontFeature: "tnum"
rounded:
  radius-sm: "4px"
  radius: "6px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.on-accent}"
    rounded: "{rounded.radius}"
    padding: "0.5rem 1rem"
    height: "2.5rem"
  button-primary-hover:
    backgroundColor: "{colors.accent-hover}"
  button-default:
    backgroundColor: "{colors.elevated}"
    textColor: "{colors.text}"
    rounded: "{rounded.radius}"
    padding: "0.5rem 1rem"
    height: "2.5rem"
  button-quiet:
    textColor: "{colors.muted}"
    rounded: "{rounded.radius}"
    padding: "0.5rem 1rem"
  button-quiet-hover:
    backgroundColor: "{colors.elevated}"
    textColor: "{colors.text}"
  button-danger:
    textColor: "{colors.danger}"
    rounded: "{rounded.radius}"
    padding: "0.375rem 0.75rem"
    height: "2.25rem"
  button-danger-hover:
    backgroundColor: "{colors.danger-bg}"
  input:
    backgroundColor: "{colors.input-bg}"
    textColor: "{colors.text}"
    rounded: "{rounded.radius}"
    padding: "0.5rem 0.75rem"
    height: "2.75rem"
  panel:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.text}"
    rounded: "{rounded.radius}"
  panel-foot:
    backgroundColor: "{colors.elevated}"
    textColor: "{colors.muted}"
    padding: "0.875rem 1.5rem"
  alert-error:
    backgroundColor: "{colors.danger-bg}"
    textColor: "{colors.danger}"
    rounded: "{rounded.radius}"
    padding: "0.75rem 0.875rem"
  alert-success:
    backgroundColor: "{colors.success-bg}"
    textColor: "{colors.success}"
    rounded: "{rounded.radius}"
    padding: "0.75rem 0.875rem"
  alert-info:
    backgroundColor: "{colors.info-bg}"
    textColor: "{colors.accent-ink}"
    rounded: "{rounded.radius}"
    padding: "0.75rem 0.875rem"
  badge:
    textColor: "{colors.muted}"
    rounded: "999px"
    padding: "0.125rem 0.5rem"
  nav-link:
    textColor: "{colors.muted}"
    rounded: "{rounded.radius-sm}"
    padding: "0.375rem 0.625rem"
  nav-link-current:
    backgroundColor: "{colors.elevated}"
    textColor: "{colors.text}"
  topbar:
    backgroundColor: "{colors.panel}"
    height: "3.5rem"
  code:
    backgroundColor: "{colors.ground}"
    typography: "{typography.mono}"
    rounded: "{rounded.radius-sm}"
    padding: "0.125rem 0.375rem"
---

# Design System: EventFlow

## Overview

**Creative North Star: "The Working Console"**

EventFlow is a school's working console: graphite panels divided by one-pixel seams, with blue only where it means "act" or "selected". It is a tool people operate, not a brochure they scroll. A student signing up on a phone between lessons and an organizer checking people in at a desk on event day see the same quiet, legible surface. Each screen has one obvious action, and any refusal is explained in plain words beside the form.

The world is dark-first. Dark is the default, and light takes over when the system prefers it or the user flips the switch in the top bar. The choice is remembered in `localStorage` under `ef-theme` and applied before first paint. Density is moderate (15px root, 1.6 line height), sized for reading and tapping rather than packing. Depth comes from tonal steps and seams, never from glow. Colour carries state, and state is never shown by colour alone.

The system grew from the "Dark-first Working Console" world (catalog id `digital-design-canon-dark-first-developer-console`, seed `seed:7180364527ab10e9`), which the user chose on the decision page over the assigned School Noticeboard. Two points where the build diverges from the direction contract: the contract named a `#4F8CFF` blue fill, but the build ships `#1f6feb` (dark) and `#0969da` (light) so that white button text clears contrast. The contract also named small-caps panel headers, but the build puts the heading itself in a seamed title bar instead. The build is the record.

Every asset is local. Lexend, Atkinson Hyperlegible Mono and DejaVu (used for PDFs) are served from `app/static/fonts/`, icons are inline SVG, the favicon is a `data:` URI and the CSS is compiled ahead of time. Nothing loads from a CDN, so the app runs with Wi-Fi off.

**Key Characteristics:**
- Graphite ground, panel and elevated surfaces divided by 1px seams.
- One blue: a filled primary action, and a lighter ink for links, focus and selection.
- Status colours (success, warning, danger) are always paired with an icon and a word.
- Flat surfaces. Depth is one tonal step plus a seam, never a shadow.
- Lexend for all UI text. Atkinson Hyperlegible Mono only for codes and figures.
- Dark by default, with full light-theme parity and a persistent switch.
- Fully offline: self-hosted fonts, inline icons, no external requests.

## Colors

The palette is a cool graphite neutral ramp with a single blue accent and three semantic status hues. In light mode every role is redefined, not inverted.

### Primary
- **Console Blue** (accent; light: accent-light): the fill of a task section's one primary action, with white text (on-accent). Darkens to accent-hover on hover. It never appears as a decorative fill.
- **Signal Ink** (accent-ink; light: accent-ink-light): the lighter blue for text and lines. Used for links, the 2px focus ring, the text caret, focused input borders and the info alert. Selected text uses the selection tone.

### Neutral
- **Ground** (ground): the page background. Also the inset background of inputs and inline codes, which reads as "recessed into the page".
- **Panel** (panel): panel bodies and the top bar.
- **Elevated** (elevated): the one step up. Default button fill, panel footers, table header rows, and nav or icon-button hover.
- **Seam** (seam): every 1px divider and panel border.
- **Strong Seam** (seam-strong): borders on controls (inputs, default buttons) and the scrollbar thumb. A step brighter than seam, so a control reads as interactive.
- **Console Text** (text): primary text.
- **Muted Graphite** (muted): secondary text, ledes, hints, inactive nav links, placeholders, and the hover border on controls.

### Status
- **Success Green** (success on success-bg), **Warning Amber** (warning on warning-bg), **Danger Red** (danger on danger-bg). Each status colour sets the icon, border and accent text, and the message body stays in Console Text. Danger also outlines the session-ending button.
- **Info** uses Signal Ink on info-bg.

### Named Rules
**The Blue Means Act Rule.** Console Blue fills exactly one thing per independent task section: that section's primary action. A view with one task (a sign-in form, the scan page) has one blue button; a page that holds several independent tasks (an event page with several competitions, each with its own registration) has one per task. Inside one task there is never more than one: Register alone and Create team are alternatives, and Create team is blue only when it is the way in (team-only). Signal Ink marks links, focus, selection and the info status. Blue is never decoration or a gradient, and its only tinted ground is the info status (Signal Ink on info-bg).

**The Never Colour Alone Rule.** Every status shown in colour also carries a Lucide icon and words. Alerts pair an icon with a sentence, and badges pair a dot with a label.

## Typography

**UI Font:** Lexend (variable 100–900, self-hosted woff2, with Segoe UI, system-ui, sans-serif fallback)
**Mono Font:** Atkinson Hyperlegible Mono (variable 200–800, self-hosted, with ui-monospace, Consolas fallback)
**PDF Font:** DejaVu Sans and Sans Bold (TTF), used only by the certificate renderer so that names outside Latin-1 display correctly.

**Character:** Lexend is wide, open and calm, so it stays readable for students at small sizes. Atkinson Hyperlegible Mono makes codes unambiguous: join codes, QR tokens, verification codes and error numbers, where 0 and O or 1 and l must never be confused.

The root size is 15px, so 1rem equals 15px in component sizes. Media-query rems still resolve at 16px.

### Hierarchy
- **Headline** (600, 1.5rem, 1.25): the page's h1 when it stands alone, outside a panel (shipped: Manage events, beside its primary button). This is the largest size in the shipped build.
- **Title** (600, 1.25rem, 1.25): the h1 when it sits inside a panel title bar, as on log in, sign up, the event and competition pages, and the error pages.
- **Wordmark** (600, 1.0625rem): "EventFlow" in plain text, top left. There is no logo.
- **Body** (400, 15px, 1.6): all running text. Ledes are body size in Muted Graphite.
- **Label** (500, body size): form labels and button text.
- **Hint** (400, 0.875rem, muted): help text under a field. Badges use 0.8125rem/500.
- **Column head** (500, 0.75rem, 0.12em tracking, uppercase, muted): table column headers only.
- **Mono** (Atkinson, 0.06em tracking, tabular numerals): codes and figures.

Headings h1–h3 use `text-wrap: balance` and -0.01em tracking.

### Named Rules
**The Modest Heading Rule.** No heading is larger than 1.5rem (22.5px). Hierarchy comes from weight, seams and placement, not size.

**The Mono Is For Machines Rule.** The mono face only sets strings a person might copy or compare: codes, tokens, numbers, figures. It never sets prose or headings.

## Layout

The layout is a single centred column. `.ef-main` caps content at 72rem with 1rem side padding (1.5rem from 768px), 1.5rem top and 3rem bottom padding (2rem and 4rem from 768px). Form surfaces are a single panel, centred, capped at 26rem (32rem for error pages), placed in the upper third (1rem top margin, 2.5rem from 640px).

**Top bar:** 3.5rem minimum height, panel background and a bottom seam. The wordmark sits left, then the nav, then a right cluster holding the theme switch, the user's name (hidden below 640px) and the logout bay.

**Responsive down to 375px:** below 768px the nav drops onto its own full-width row under a top seam and wraps instead of clipping. Panel bodies and title bars tighten from 1.5rem to 1rem side padding below 480px. The page never scrolls horizontally. Wide content, such as tables, scrolls inside its own seamed wrapper.

**Spacing rhythm:** spacing is set with literal rem values on a roughly 0.25rem step, not custom properties. These values recur: 0.375rem (field gap, nav padding), 0.75rem / 0.875rem (alert and cell padding), 1rem (between fields, small panel padding), 1.25rem / 1.5rem (panel padding), and 1.5rem (gap above the primary button).

**Information architecture:** the build is students first. The nav links only pages that exist. A student sees Events and My entries (`/me/entries`, from M3a). Organizers see Events and Competitions (`/organizer`), and admins also see Manage events and Users. My certificates (M6) joins the student nav when its page ships. Organizer and admin screens are task pages reached from those entries. The task list itself is in PRODUCT.md.

**Accessibility mechanics:** a skip link ("Skip to content") is the first focusable element and targets `#main`, which takes focus. Every control is a native button, link or input.

## Elevation & Depth

The system is flat. Depth comes from tonal layering and seams: ground → panel → elevated, each boundary drawn with a 1px seam. Nothing uses an outer shadow. The only `box-shadow` in the system is an inset 1px seam ring that marks the current nav link (`inset 0 0 0 1px` seam), and it is drawn as a line, not as depth.

### Named Rules
**The Seams Not Shadows Rule.** One elevation step plus a 1px seam is all the depth there is. No drop shadow, glow, blur or backdrop-filter, in either theme.

## Shapes

Corners are gently softened. Panels, buttons, inputs, alerts and table wrappers use a 6px radius, and smaller inline pieces (nav links, inline codes, focus rings) use 4px. The only full pill is the badge, with circular status dots. Borders are always 1px. The one exception in line style is the danger button's dashed outline, which turns solid when hovered or focused.

## Components

All components are plain CSS classes in `app/static/src/input.css`, compiled by the Tailwind v4 standalone CLI. Templates add layout utilities but no colour utilities beyond `var(--ef-*)` references.

### Buttons
Restrained and solid: a 2.5rem minimum height, 500 weight, an optional 1.125rem leading icon with a 0.5rem gap.
- **Shape:** gently curved (6px).
- **Primary** (shipped: log in, sign up): Console Blue fill and border with white text. Full width (`ef-btn-block`) at the foot of a form.
- **Default** (shipped: error pages): elevated fill with a seam-strong border.
- **Hover / Active / Focus:** the border shifts to Muted Graphite (primary darkens instead), with a 150ms ease-out colour transition. On press the button moves down 1px. Focus shows the global 2px Signal Ink ring at a 2px offset. Disabled buttons sit at 50% opacity with a not-allowed cursor.
- **Quiet** (defined, not yet shipped on a page): transparent and muted. On hover it gains an elevated fill and a seam border.
- **Danger, the bay button** (shipped: Log out): transparent with a 1px dashed danger border and danger text. On hover or focus the border turns solid and the fill becomes danger-bg.
- **Small** (`ef-btn-sm`, shipped: table row actions, Add competition): a modifier on any button. 2rem minimum height, 0.25rem/0.625rem padding, 0.875rem text and a 1rem icon.

### The Bay (signature component)
An irreversible or session-ending action stands alone behind its own seam, outlined until it is focused.
- **Top bar bay** (shipped): Log out sits right of the user's name, separated by a full-height left seam and 0.75rem padding, using the danger button at 2.25rem height.
- **Free-standing bay** (`ef-bay`, shipped: Close registration now; Withdraw on My entries, where it spans the foot of the entry row, after the QR code): a 1rem-padded box with a seam border and 6px radius, set below the competition edit form and shown only during registration. It is never placed inside a table row. A heading and a consequence sentence come first, then a `<details>` second step: the dashed danger summary "Close registration…" opens a solid "Yes, close registration" submit. There is no browser `confirm()`.

### Panels / Containers
- **Corner Style:** 6px.
- **Background:** Panel, with a 1px seam border.
- **Shadow Strategy:** none (see Elevation & Depth).
- **Title bar** (shipped): a seamed head row that is the heading itself, with the title on the left and optional meta, such as the error code chip, on the right.
- **Body:** 1.5rem padding (1.25rem/1rem below 480px).
- **Footer** (shipped): an elevated row under a top seam, in muted text, holding the cross-link to the other form.

### Inputs / Fields
- **Style:** `--ef-input-bg` fill (ground, recessed, on dark; white panel on light), a 1px seam-strong border, 6px radius, 2.75rem minimum height and 0.5rem/0.75rem padding. The label sits above (500 weight) with a 0.375rem gap, and a hint goes below. Fields are 1rem apart.
- **Hover:** the border shifts to Muted Graphite.
- **Focus:** a 2px Signal Ink outline at a 1px offset, plus a Signal Ink border.
- **Error:** `aria-invalid="true"` turns the border and focus outline Danger Red. The field's `aria-describedby` points to the error alert (`#form-error`) at the top of the form, and autofocus lands on the first invalid field. Forms use `novalidate` and the server's message is authoritative. Entered values (except passwords) are kept.
- **Disabled (frozen or passed):** elevated fill, dashed border, muted text and a not-allowed cursor, with a lock-icon hint that says why ("Passed; cannot change." / "Frozen after publishing."). A disabled field is not submitted, and the server treats it as unchanged.
- **Date-time:** `datetime-local` is fixed at 2.75rem height, and fields align to the top of their grid row.

### Text and list styles (shipped)
- **Subtitle** (`ef-subtitle`): the h2 inside a panel title bar and other section heads. 1.0625rem, 600 weight, 1.3 line height.
- **Meta** (`ef-meta`): secondary facts such as dates, venues and counts. Muted text at 0.9375rem. Leading icons render at 1rem, inline, 0.25rem before their word.
- **Seamed rows** (`ef-rows` on a `ul`, `ef-row` on each item's link or box): a list of records inside one panel, never a grid of cards. Items are separated by 1px seams. A row is a grid with 0.5rem gap and 1rem padding (1rem/1.5rem from 30rem). From 48rem it splits into a flexible main column and a 22rem side column. A row that is a link gets an elevated fill on hover, and its title (`ef-row-title`, 600 weight, 1.0625rem) turns Signal Ink.
- **Facts** (`ef-facts` on a `dl`): a record's labelled facts in two columns, the label column sized to its longest label. Gaps are 0.375rem between rows and 1.25rem between columns. Labels (`dt`) are muted.

### Registration (shipped: M3a individual, M3b teams; students only)
- **Registration block** (`ef-reg`): the last part of a competition section on the event page, under a top seam with 1.25rem padding. Staff never see it.
  - **Registered** (wins in every phase): a success note (`ef-note-success`: circle-check icon plus "Registered" in success colour, 500 weight, deliberately not a pill so it never reads as a phase), for a team "Team Nova · 2 of 3 members", and the link "View in My entries".
  - **Open, not registered:** one rules sentence first (team size in words, the closing time, the not-ranked rule when the minimum is 2 or more, and that anyone can leave until then), then up to three options (`ef-reg-options` / `ef-reg-option`): Register alone (when min = 1), Create a team (Team name field) and Join a team (Join code field, mono and upper-case, `ef-input-code`), when max ≥ 2. Options stack with top seams on phones and sit side by side with left seams from 48rem. One Console Blue button per section: Register alone when it exists, otherwise Create team.
  - **Refusals:** the page scrolls to the block. A refusal tied to the create or join form (invalid code, full team, name taken, bad name) sits inside that form above its field; the field is `aria-invalid`, focused and keeps its value. Anything else (already registered, closed) sits at the top of the block. Option headings use `ef-option-title` (1.0625rem/600) so they stand above the field labels; from 48rem the Create and Join buttons align at the foot of their columns.
- **Entry rows** (`ef-entry` on an `ef-row`): My entries is one panel of seamed rows. Details sit on the left (title linking back to the competition, phase badge, event, facts with a fixed 5.5rem label column) and the QR code on the right from 48rem, under the details on phones. Team rows add members by name, alphabetical, with "(you)" after the viewer and no other marker (no member has special rights), capacity "2 of 3 members · minimum 2", and, while registration is open, the join code (`ef-code`) with a small Copy button that announces "Copied". After registering, creating or joining, the student lands on `/me/entries?new=<id>`: the success alert names the competition (and team and code) and the new row gets an elevated fill (`ef-entry-new`; `:target` looks the same) plus a "Just added" success badge, so it is not marked by colour alone.
- **Leave bay:** during registration every row ends with a free-standing bay: Withdraw for an individual entry, Leave team for a team ("the other members stay in it", or "team and its join code are deleted" for the last member).
- **QR code** (`ef-qr`): a 10rem square PNG rendered pixelated with a 1px seam border and a 4px radius, captioned "Your code" with the 16-character token in mono under it. It is hidden once results are final.
- **Inline warning** (`ef-note-warning`): circle-alert icon in warning colour with the sentence in body text, for example "Below the minimum team size of 2. This entry will not be ranked."
- **Double submits:** forms marked `data-once` disable their submit button after the first submit (`app/static/js/once.js`). This is a convenience only; the server re-checks under the competition lock and the unique key is the final guard.

### Check-in scan page (shipped: M4, organizers and admins)
- **Layout:** one panel. The title bar names the competition ("Check in: Robotics Relay") with its phase badge; one meta line gives the start and venue. From 64rem the scan column (max 26rem) sits left of the attendance column (`ef-scan`); below that they stack.
- **Code box:** label "Code", mono and upper-case (`ef-input-token`), focused on load, with the one Console Blue button "Check in" beside it. Typing, a USB scanner (keyboard input plus Enter) and the webcam all submit this form; the box is cleared and refocused after every answer and is never disabled.
- **Result panel** (`ef-scan-result`, `aria-live`, 7rem minimum height so the page below does not jump): one alert per answer, each with its own icon and a 1.25rem heading (`ef-result-title`), so it reads at a glance: Checked in (success, circle-check), Already checked in (warning, triangle-alert, original time), Not for this competition (error, ban), Unknown code (error, circle-help), Check-in is closed (error, lock), plus "Checking… N waiting" (info; every Enter queues one code, sent in order as each answer arrives) and session or server errors. A "Recent scans" list under the panel (label style, 0.875rem, muted except the newest) keeps the last 8 answers with their codes, so none passes unseen while a queue drains. The name and team line (`ef-result-who`, 1.0625rem/500) is what the organizer compares with the student. Every answer echoes the scanned code in an `ef-code` chip, so two identical answers in a row still read as new.
- **Camera** (`ef-camera`, under a top seam): Start camera (camera icon) asks for permission only when clicked; Stop camera and leaving the page release it. The status line is `role="status"`; a camera that cannot start, or a non-secure address (buttons hidden), is shown as an `ef-note-warning` with an icon. The html5-qrcode viewfinder is brought into the tokens with `.ef-reader` overrides: Signal Ink corner brackets, a ground-tinted shade, and the library's "Scanner paused" bar hidden; while a code is being checked the status line says "Code read. Checking it… the camera resumes after the result."
- **Attendance:** "N of M checked in" and a table (Name, Team or "Individual", Checked in time or muted "Not yet"), checked-in members first. Below 640px the Team column is hidden and the team sits under the name. This page's own scans update the count and the row; the hint says to reload for other devices.
- **Closed phases:** an info alert says why check-in is not open; no scan controls are shown.
- **Entry point:** `/organizer` shows a small "Check in" button on rows in check-in or in progress; below 640px Starts, Team size and the action column are hidden and the button sits under the competition name. Table wrappers are `position: relative`, so screen-reader-only text inside them cannot widen the page.

### Scoring and results (shipped: M5)
- **Manage hub** (`/organizer/competitions/<id>`): facts (starts, venue, team size, scoring direction, checked-in count) and a seamed task list (`ef-steps-list`): Check in, Scores, Results, each with one sentence on what is open in this phase and its button only when it can be used. "Enter scores" is the one primary button while the competition is in progress.
- **Direction line** (`ef-direction`): an info icon and "Lower score wins." (or Higher) in bold with the score rule, at the top of the score page.
- **Score table** (`ef-scores` on `ef-table`): Rank (mono, blank when unranked), Entry (name in 500 weight; "Team · members" or "Individual" and "N of M checked in" muted), Status (`entry_status`: Ranked success badge, Needs a score warning badge, Absent / Below minimum size / Did not compete neutral badges, always words), Score (`ef-input-score`, mono, right-aligned, decimal keyboard), and the did-not-compete action (small default button; "Clear did not compete" on flagged rows). Unrankable rows are muted (`ef-row-muted`). Below 640px Status and the action move under the entry name. One "Save scores" primary button under the table.
- **Inline field error** (`ef-field-error`): a circle-alert icon in danger colour and the message in body text, under the refused box, which keeps the typed value and is `aria-invalid` and focused.
- **Finalize:** while any rankable entry has no score, a warning alert names them and the two ways forward. Otherwise the free-standing bay lists the consequences (final and visible to students; the counts of ranked entries and certificates as of page load; nothing can change afterwards; cannot be undone), then "Finalize…" opens "Yes, finalize results".
- **Results** (`/competitions/<id>/results`): rank (`ef-rank`, 1.0625rem/600), entry with team members muted, score right-aligned in mono. Ties share a rank and are listed by name. Live results (staff, in progress) carry an info alert that they are not final. The viewer's own row is elevated with a "You" badge; a student whose entry was not ranked gets one info sentence with the reason. Staff see a "Not ranked" list with reasons. No certificate controls until M6.

### Certificates (shipped: M6)
- **My certificates** (`/me/certificates`, students): one panel of seamed rows (`ef-cert`), one per certificate, newest competition first. Each row: the competition as the row title (linked to its results), the kind as a badge in words (Participation neutral; "Placement · 1st place" in success), the event and the competition date muted, "Team X" on its own muted line when a team, the verification code in `ef-code`, and a default "Download PDF" button (arrow-down icon) on the right from 48rem, under the details on phones. The page has no primary button. Empty state: one sentence and a link to My entries.
- **Verify** (`/verify`, no login): a narrow panel with one code field (mono, upper-case) and a primary "Verify" button. A valid code shows a success alert "Valid" with name, competition, kind, place and date (and the code); an unknown or malformed code shows an error alert "Not found" and keeps the form. The panel foot reads "Verification works only on the EventFlow laptop."
- **The PDF is a separate print treatment, not the web identity:** white A4 landscape; navy (#1B2A4A) type and a 1.2 mm navy frame; muted slate (#586276) for connecting words; DejaVu Sans and Sans Bold (the only fonts bundled for print). Hierarchy: kind title (28 pt bold), a short rule, "This certifies that", the name (34 pt bold, shrinking to 20 pt, then two lines down to 14 pt), the team line, "took part in" or the place, the competition (bold), the event, "Held on <date>", and "Verification code: XXXXXXXXXXXX" at the foot. Placement certificates add a gold (#A68021) inner frame, a gold rule and the place in gold; participation certificates use a thin navy inner frame and rule, so the kind is told by the title words, not colour alone. No logos, school names, signatures, seals or QR codes.

### Event page (revised in M7 after the second critique)
- **Order:** a student's open registrations come first, then everything else in start-time order; the index and the sections use the same order. Staff see start-time order and full panels.
- **Index** ("Competitions", `ef-index`): Competition (a link, 2.5-2.75rem tall for thumbs; the start time sits under it on phones), Starts (from 640px) and **Your status** on every screen size: the phase badge, then "Registered" (success note) or "Closes Tue 8 Dec 2026, 20:13 (in 6 days)". Venue and team size are not repeated here.
- **Sections:** an open competition the student can still enter is a full panel (description, facts, the registration block, then a "Phases and times" disclosure). Anything the student cannot act on is compact (`ef-panel-compact`): a one-line state (Registered with next step, "Registration has closed.", or a results link) and a "Details and phases" disclosure holding the description, facts, phase timeline and what check-in means.
- **Disclosures** (`ef-more`): native `<details>` with a link-coloured 2.75rem summary and a chevron that turns; no script needed to use them.
- **Registration block:** the rules sentence names the closing time in figures and words ("(in 6 days)"); then Register alone, directly. When registering alone is allowed, Create a team and Join a team sit in a "Registering with a team?" disclosure that is closed on phones, opened on wide screens by `once.js`, and opened by the server whenever a team form was refused (the refused field is focused and keeps its value). For a team-only competition the team forms are shown directly and Create team is the blue button.
- **Plain explanations:** a team is "a group entering together" whose members have the same rights; a join code is "6 letters and digits that a teammate shares with you, for example K7M2QX"; check-in is "when an organizer records that you attended this competition, by scanning your QR code from My entries"; after registering: "Next: your personal QR code is in My entries."
- **Relative deadlines** come from the database clock read with the row (the same clock as the phase), so "in 6 days" can never disagree with whether registration is open. Dates everywhere show the year.
- **Contrast** (measured): muted text is 5.7:1 (dark) and 6.1:1 (light) on panels, at worst 5.3:1 on elevated; the "Done" pill's border now uses the muted colour (it was 1.7:1 and 2.0:1).
- **Home:** each event row opens the event; its next open competition is a link straight to that competition's section.

### Alerts
Flash messages appear inside the panel above the fields: a status icon and a sentence on a tinted ground, with a status border and a 6px radius.
- **Error** (shipped): danger, the circle-alert icon and `role="alert"`.
- **Warning** (shipped: check-in "Already checked in"): warning text and border on warning-bg, with the triangle-alert icon.
- **Success** (shipped: registered, withdrawn, checked in): success with circle-check. **Info** (reachable through the flash macro, not yet issued): Signal Ink with info. The container is `role="status"` and `aria-live="polite"`.

### Badges (shipped: phase and status)
Pill-shaped (999px). A 0.8125rem/500 label with a leading 0.5rem dot in `currentColor`. The neutral badge uses a muted label with a seam border. Status variants (success, warning, danger, info) colour the text, dot and border alike. Phase mapping: Registration open = info, Check-in = warning, In progress = success, Draft and Results final = neutral.

### Phase timeline (shipped: competition sections)
An ordered list of three steps (Registration, Check-in, In progress), each with a 3px top rule. It is stacked on phones and in three columns from 40rem. The current step has `aria-current="step"`, a Signal Ink rule, full-strength text and a "Now" pill. Finished steps have a seam-strong rule, muted text, a "Done" pill and past-tense times ("Closed …", "Ended …"). Future steps are muted. A finalized competition shows a sentence instead of the timeline.

### Tables (shipped: schedule, competitions, users)
A seamed, rounded wrapper that scrolls horizontally inside itself. Tabular numerals throughout. The header row is elevated with uppercase column heads (0.75rem, 0.12em tracking, muted), cells use 0.75rem/0.875rem padding, and rows are separated by seams, with no seam after the last row. Inside a panel body the wrapper drops its own border (`rounded-none border-0`), so a border is never nested in a border. Below 640px, columns that the page repeats elsewhere are hidden (`hidden sm:table-cell`), and row actions move under the row's name, so nothing important scrolls out of view.

### Navigation
- **Top bar nav** (shipped): muted links with 0.375rem/0.625rem padding and a 4px radius. Hover raises the text to Console Text on an elevated fill. The current page (`aria-current="page"`) gets an elevated fill plus an inset seam ring. Below 768px the nav moves to its own seamed row and wraps.
- **Theme switch** (shipped): a 2.5rem square icon button, transparent and muted. On hover it gets a seam border and an elevated fill. It shows a sun in dark mode and a moon in light mode, with `aria-pressed` and an `aria-label` that names the action. It stays hidden until its script runs.

### Inline Code (shipped: error code chip)
Atkinson Hyperlegible Mono with tabular numerals and 0.06em tracking, on a recessed ground fill with a seam border and 4px radius.

### Iconography
Lucide icons, inlined as SVG from a single Jinja macro (`_icons.html`): 24px grid, 2px stroke, round caps and joins, `currentColor`, and `aria-hidden`. They render at 1.125rem in buttons and alerts and 1.25rem in headings. An icon is always paired with a word. The set shipped so far is circle-alert, circle-check, info, log-in, log-out, user-plus, users, sun, moon, lock, lock-keyhole, search, refresh, calendar, map-pin, clock, plus, pencil, send, arrow-left, x, circle-help, ban, triangle-alert and camera.

### Motion
State change only. Buttons animate background and border colour, and inputs animate border colour, over 150ms ease-out, and a pressed button moves down 1px. `prefers-reduced-motion: reduce` removes every transition, so colour changes become instant. The 1px press is a transform and still applies. There are no entrance, scroll or decorative animations.

## Do's and Don'ts

### Do:
- **Do** keep Console Blue to one primary action per independent task section (never two competing in the same task). Use Signal Ink for links, focus and selection.
- **Do** separate surfaces with a 1px seam and at most one tonal step (ground → panel → elevated).
- **Do** pair every status colour with a Lucide icon and words. Put form errors in an alert above the fields, and mark each failing field with `aria-invalid` pointing to it.
- **Do** put an irreversible or session-ending action alone in its own seamed bay, with a dashed danger outline that turns solid on hover or focus.
- **Do** set codes, tokens and figures in Atkinson Hyperlegible Mono with tabular numerals.
- **Do** keep a visible 2px Signal Ink focus ring on every interactive element.
- **Do** define every new colour as a `--ef-*` token in both themes. Check text contrast in dark and light.
- **Do** lay out at 375px first, with no horizontal page scroll. Wide content scrolls inside its own seamed wrapper.
- **Do** self-host every font, icon and script. The app must work with Wi-Fi off.

### Don't:
- **Don't** use gradients, glow, drop shadows, glassmorphism, blur or backdrop-filter.
- **Don't** wrap content in decorative cards. A panel exists to hold a task or a record, and each panel has a seamed title bar or none.
- **Don't** set any heading above 1.5rem, and don't build hero sections.
- **Don't** add entrance, scroll or decorative animation. Motion is limited to 150ms state transitions and a 1px press.
- **Don't** build the generic AI dashboard: stat-tile rows, big-number KPI cards or chart walls with no task behind them.
- **Don't** place a small-caps or uppercase label above a heading. The heading sits in the seamed title bar. Uppercase tracking is reserved for table column heads.
- **Don't** show state with colour alone, or use blue for anything except action, link, focus, selection and the info status (Signal Ink on info-bg).
- **Don't** load assets from a CDN or an external font service.
- **Don't** invent school branding, crests or a logo. The wordmark is the word "EventFlow".
