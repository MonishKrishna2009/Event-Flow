"""Check-in. Typed codes, USB scanners and the webcam all end in scan(), so every input gets the same checks."""

import re

from app import db

TOKEN = re.compile(r"[0-9A-F]{16}")
OPEN = ("check_in", "in_progress")


def _member(cur, token):
    """Who holds this token, in which competition, and whether they are checked in. Runs after the lock."""
    cur.execute(
        "SELECT m.competition_id, m.checked_in_at, u.name, e.team_name"
        " FROM entry_members m JOIN users u ON u.id = m.user_id JOIN entries e ON e.id = m.entry_id"
        " WHERE m.qr_token = %s",
        (token,),
    )
    return cur.fetchone()


def scan(organizer, competition_id, token):
    """Check in the member holding token. Returns {"result": ok|already|wrong_competition|unknown|closed, ...}.

    Only ok and already name the member; a rejected token reveals nothing about who holds it.
    """
    token = (token or "").strip().upper()
    if not TOKEN.fullmatch(token):
        return {"result": "unknown"}
    with db.competition_transaction(competition_id, organizer["role"]) as (cur, comp):
        if comp["phase"] not in OPEN:
            return {"result": "closed"}
        # The conditional UPDATE is the duplicate guard: a member already checked in is never changed.
        cur.execute(
            "UPDATE entry_members SET checked_in_at = NOW(), checked_in_by = %s"
            " WHERE qr_token = %s AND competition_id = %s AND checked_in_at IS NULL",
            (organizer["id"], token, competition_id),
        )
        changed = cur.rowcount
        member = _member(cur, token)
    if member is None:
        return {"result": "unknown"}
    if member["competition_id"] != competition_id:
        return {"result": "wrong_competition"}
    return {
        "result": "ok" if changed == 1 else "already",
        "name": member["name"],
        "team": member["team_name"],
        "checked_in_at": member["checked_in_at"],
    }


def attendance(competition_id):
    """Members checked in, the total, and every member with their entry, for the scan page."""
    members = db.query(
        "SELECT u.name, e.team_name, m.checked_in_at FROM entry_members m"
        " JOIN users u ON u.id = m.user_id JOIN entries e ON e.id = m.entry_id"
        " WHERE m.competition_id = %s ORDER BY m.checked_in_at IS NULL, e.team_name IS NULL, e.team_name, u.name",
        (competition_id,),
    )
    return {"checked_in": sum(1 for m in members if m["checked_in_at"]), "total": len(members), "members": members}
