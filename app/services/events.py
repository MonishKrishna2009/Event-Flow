"""Events, competitions, publishing, organizer assignment and discovery lists.

Every competition write runs inside db.competition_transaction(), which locks the
competition row and reads NOW() before any check. Phases always come from db.phase().
"""

from datetime import datetime

from werkzeug.exceptions import NotFound

from app import db
from app.services.errors import (
    FrozenField,
    ParentEventDraft,
    PublishNeedsFutureClose,
    TimeLocked,
    ValidationError,
    WrongPhase,
)

TIME_FIELDS = ("registration_closes_at", "starts_at", "ends_at")
FORWARD_ONLY = ("registration_closes_at", "starts_at")  # ends_at is display-only
FROZEN_AT_PUBLISH = ("min_size", "max_size", "higher_wins")


# ---------- input checks (Input validation table) ----------

def _text(value, field, label, low, high):
    value = (value or "").strip()
    if not low <= len(value) <= high:
        raise ValidationError(f"{label} must be {low}–{high} characters.", field)
    return value


def _when(value, field):
    try:
        return datetime.strptime((value or "").strip(), "%Y-%m-%dT%H:%M")
    except ValueError:
        raise ValidationError("Enter a date and time.", field) from None


def _size(value, field):
    try:
        size = int(value)
    except (TypeError, ValueError):
        size = 0
    if not 1 <= size <= 20:
        raise ValidationError("Team size must be 1–20.", field)
    return size


def _description(value):
    value = (value or "").strip()
    return value or None


def _event_fields(form):
    return {
        "title": _text(form.get("title"), "title", "Title", 1, 150),
        "description": _description(form.get("description")),
        "venue": _text(form.get("venue"), "venue", "Venue", 1, 100),
        "starts_at": _when(form.get("starts_at"), "starts_at"),
        "ends_at": _when(form.get("ends_at"), "ends_at"),
    }


# ---------- events ----------

def create_event(admin, form):
    f = _event_fields(form)
    with db.transaction() as cur:
        cur.execute(
            "INSERT INTO events (title, description, venue, starts_at, ends_at, created_by)"
            " VALUES (%s, %s, %s, %s, %s, %s)",
            (f["title"], f["description"], f["venue"], f["starts_at"], f["ends_at"], admin["id"]),
        )
        return cur.lastrowid


def get_event(event_id):
    event = db.query_one("SELECT * FROM events WHERE id = %s", (event_id,))
    if event is None:
        raise NotFound()
    return event


def update_event(admin, event_id, form):
    f = _event_fields(form)
    with db.transaction() as cur:
        cur.execute("SELECT id FROM events WHERE id = %s FOR UPDATE", (event_id,))
        if cur.fetchone() is None:
            raise NotFound()
        cur.execute(
            "UPDATE events SET title = %s, description = %s, venue = %s, starts_at = %s, ends_at = %s"
            " WHERE id = %s",
            (f["title"], f["description"], f["venue"], f["starts_at"], f["ends_at"], event_id),
        )


def publish_event(admin, event_id):
    with db.transaction() as cur:
        cur.execute("SELECT status FROM events WHERE id = %s FOR UPDATE", (event_id,))
        event = cur.fetchone()
        if event is None:
            raise NotFound()
        if event["status"] != "draft":
            raise WrongPhase()
        cur.execute("UPDATE events SET status = 'published' WHERE id = %s", (event_id,))


# ---------- competitions ----------

def _competition_fields(form, require_all=True):
    """Parse the competition form. With require_all=False, absent fields stay absent (disabled inputs)."""
    f = {
        "title": _text(form.get("title"), "title", "Title", 1, 150),
        "description": _description(form.get("description")),
        "venue": _text(form.get("venue"), "venue", "Venue", 1, 100),
    }
    for name in TIME_FIELDS:
        if require_all or form.get(name) is not None:
            f[name] = _when(form.get(name), name)
    for name in ("min_size", "max_size"):
        if require_all or form.get(name) is not None:
            f[name] = _size(form.get(name), name)
    if require_all or form.get("higher_wins") is not None:
        f["higher_wins"] = 0 if form.get("higher_wins") == "0" else 1
    return f


def create_competition(admin, event_id, form):
    f = _competition_fields(form)
    with db.transaction() as cur:
        cur.execute("SELECT id FROM events WHERE id = %s FOR UPDATE", (event_id,))
        if cur.fetchone() is None:
            raise NotFound()
        cur.execute(
            "INSERT INTO competitions (event_id, title, description, venue, registration_closes_at,"
            " starts_at, ends_at, min_size, max_size, higher_wins)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (event_id, f["title"], f["description"], f["venue"], f["registration_closes_at"],
             f["starts_at"], f["ends_at"], f["min_size"], f["max_size"], f["higher_wins"]),
        )
        return cur.lastrowid


def locked_times(row):
    """Forward-only times that have passed on a published competition: shown disabled in the edit form."""
    if row["status"] != "published":
        return set()
    return {name for name in FORWARD_ONLY if row[name] <= row["now"]}


def _minute(dt):
    return dt.replace(second=0, microsecond=0)


def update_competition(admin, competition_id, form):
    """Apply the edit rules: finalized is read-only; published freezes sizes and moves times forward only."""
    f = _competition_fields(form, require_all=False)
    with db.competition_transaction(competition_id, admin["role"]) as (cur, row):
        if row["phase"] == "finalized":
            raise WrongPhase()
        published = row["status"] == "published"
        values = {"title": f["title"], "description": f["description"], "venue": f["venue"]}

        for name in FROZEN_AT_PUBLISH:
            if name in f and f[name] != row[name]:
                if published:
                    raise FrozenField()
                values[name] = f[name]

        locked = locked_times(row)
        for name in TIME_FIELDS:
            if name not in f:
                continue  # a disabled field is not submitted: unchanged
            new, stored = f[name], row[name]
            if new == _minute(stored):
                continue  # unchanged to the minute: keep the stored seconds
            if name in locked:
                raise TimeLocked(TimeLocked.STALE, name)  # a stale form changing a passed time
            if published and name in FORWARD_ONLY and new <= row["now"]:
                label = "Registration closes" if name == "registration_closes_at" else "Starts"
                raise TimeLocked(f"The \"{label}\" time must be in the future. Choose a later date and time.", name)
            values[name] = new

        sets = ", ".join(f"{name} = %s" for name in values)  # names come from the fixed lists above
        cur.execute(f"UPDATE competitions SET {sets} WHERE id = %s", (*values.values(), competition_id))


def close_registration_now(admin, competition_id):
    with db.competition_transaction(competition_id, admin["role"]) as (cur, row):
        if row["phase"] != "registration":
            raise WrongPhase()
        cur.execute("UPDATE competitions SET registration_closes_at = NOW() WHERE id = %s", (competition_id,))


def publish_competition(admin, competition_id):
    with db.competition_transaction(competition_id, admin["role"]) as (cur, row):
        if row["status"] != "draft":
            raise WrongPhase()
        if row["event_status"] != "published":
            raise ParentEventDraft()
        if row["registration_closes_at"] <= row["now"]:
            raise PublishNeedsFutureClose()
        cur.execute("UPDATE competitions SET status = 'published' WHERE id = %s", (competition_id,))


# ---------- organizers and access ----------

def organizers():
    return db.query("SELECT id, name, email FROM users WHERE role = 'organizer' AND is_active = 1 ORDER BY name")


def assign_organizer(admin, event_id, user_id):
    with db.transaction() as cur:
        cur.execute("SELECT id FROM events WHERE id = %s FOR UPDATE", (event_id,))
        if cur.fetchone() is None:
            raise NotFound()
        cur.execute("SELECT role FROM users WHERE id = %s", (user_id,))
        user = cur.fetchone()
        if user is None or user["role"] != "organizer":
            raise ValidationError("Choose an organizer account.", "user_id")
        cur.execute(
            "INSERT INTO event_organizers (event_id, user_id) VALUES (%s, %s)"
            " ON DUPLICATE KEY UPDATE user_id = user_id",
            (event_id, user_id),
        )


def unassign_organizer(admin, event_id, user_id):
    with db.transaction() as cur:
        cur.execute("DELETE FROM event_organizers WHERE event_id = %s AND user_id = %s", (event_id, user_id))


def require_manager(user, event_id):
    if user["role"] == "admin":
        return
    row = db.query_one(
        "SELECT 1 AS ok FROM event_organizers WHERE event_id = %s AND user_id = %s", (event_id, user["id"])
    )
    if row is None:
        raise NotFound()


def event_id_for_competition(competition_id):
    row = db.query_one("SELECT event_id FROM competitions WHERE id = %s", (competition_id,))
    if row is None:
        raise NotFound()
    return row["event_id"]


def visible_competition(user, competition_id):
    row = db.query_one(
        "SELECT c.*, e.status AS event_status, e.title AS event_title, NOW() AS now FROM competitions c"
        " JOIN events e ON e.id = c.event_id WHERE c.id = %s",
        (competition_id,),
    )
    if row is None:
        raise NotFound()
    if user["role"] == "student" and (row["status"] == "draft" or row["event_status"] == "draft"):
        raise NotFound()
    row["phase"] = db.phase(row)
    return row


# ---------- discovery lists ----------

def _with_phase(rows):
    for row in rows:
        row["phase"] = db.phase(row)
    return rows


_EVENT_LIST = (
    "SELECT e.id, e.title, e.venue, e.starts_at, e.ends_at,"
    " (SELECT COUNT(*) FROM competitions c WHERE c.event_id = e.id AND c.status <> 'draft') AS competition_count"
    " FROM events e WHERE e.status = 'published'"
)


def upcoming_events():
    """Upcoming events, each with its most urgent competition still in the registration phase."""
    events = db.query(_EVENT_LIST + " AND e.ends_at >= NOW() ORDER BY e.starts_at, e.id")
    # shortcut: loads every published competition, fine for one school; filter by event ids if it grows
    open_ = [c for c in _with_phase(db.query(
        "SELECT c.event_id, c.id, c.title, c.status, c.registration_closes_at, c.starts_at, NOW() AS now"
        " FROM competitions c WHERE c.status = 'published' ORDER BY c.registration_closes_at, c.id"
    )) if c["phase"] == "registration"]
    for event in events:
        first = next((c for c in open_ if c["event_id"] == event["id"]), None)
        event["next_id"] = first and first["id"]
        event["next_title"] = first and first["title"]
        event["next_closes_at"] = first and first["registration_closes_at"]
        event["next_now"] = first and first["now"]
    return events


def past_events():
    return db.query(_EVENT_LIST + " AND e.ends_at < NOW() ORDER BY e.ends_at DESC, e.id DESC")


def event_detail(user, event_id):
    """The event and its competitions as students see them: published and finalized only."""
    event = db.query_one("SELECT *, NOW() AS now FROM events WHERE id = %s", (event_id,))
    if event is None or (event["status"] == "draft" and user["role"] != "admin"):
        raise NotFound()
    # my_*: the viewer's own entry in each competition, or NULL (always NULL for staff, who never register).
    competitions = _with_phase(db.query(
        "SELECT c.*, NOW() AS now, m.entry_id AS my_entry_id, e.team_name AS my_team_name,"
        " (SELECT COUNT(*) FROM entry_members x WHERE x.entry_id = m.entry_id) AS my_team_size"
        " FROM competitions c"
        " LEFT JOIN entry_members m ON m.competition_id = c.id AND m.user_id = %s"
        " LEFT JOIN entries e ON e.id = m.entry_id"
        " WHERE c.event_id = %s AND c.status <> 'draft'"
        " ORDER BY c.starts_at, c.id",
        (user["id"], event_id),
    ))
    for c in competitions:
        # A student's open registration comes first: it is the one thing on this page they can still act on.
        c["actionable"] = user["role"] == "student" and c["phase"] == "registration" and c["my_entry_id"] is None
    # Stable sort: everything else keeps its start-time order.
    return event, sorted(competitions, key=lambda c: not c["actionable"])


def admin_events():
    events = db.query("SELECT * FROM events ORDER BY starts_at DESC, id DESC")
    competitions = _with_phase(db.query(
        "SELECT c.*, NOW() AS now FROM competitions c ORDER BY c.starts_at, c.id"
    ))
    assigned = db.query(
        "SELECT o.event_id, u.id, u.name FROM event_organizers o JOIN users u ON u.id = o.user_id ORDER BY u.name"
    )
    for event in events:
        event["competitions"] = [c for c in competitions if c["event_id"] == event["id"]]
        event["organizers"] = [o for o in assigned if o["event_id"] == event["id"]]
    return events


def organizer_competitions(user):
    """Published and finalized competitions of the user's assigned events; an admin sees all."""
    sql = (
        "SELECT c.*, e.title AS event_title, NOW() AS now FROM competitions c"
        " JOIN events e ON e.id = c.event_id WHERE c.status <> 'draft'"
    )
    args = ()
    if user["role"] != "admin":
        sql += " AND c.event_id IN (SELECT event_id FROM event_organizers WHERE user_id = %s)"
        args = (user["id"],)
    return _with_phase(db.query(sql + " ORDER BY c.starts_at, c.id", args))
