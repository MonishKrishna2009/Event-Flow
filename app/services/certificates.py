"""Certificates are the rows finalize wrote. This module only reads them: nothing here decides who gets a
certificate, creates one, or changes scores, attendance or status. A placement's rank is read from v_ranking.
"""

import re

from werkzeug.exceptions import NotFound

from app import db

CODE = re.compile(r"[0-9A-F]{12}")

_SELECT = (
    "SELECT cert.id, cert.kind, cert.verification_code, cert.issued_at, cert.entry_id, cert.user_id,"
    " u.name, e.team_name, c.id AS competition_id, c.title AS competition_title, c.starts_at,"
    " ev.title AS event_title, r.entry_rank AS `rank`"
    " FROM certificates cert"
    " JOIN users u ON u.id = cert.user_id"
    " JOIN entries e ON e.id = cert.entry_id"
    " JOIN competitions c ON c.id = cert.competition_id"
    " JOIN events ev ON ev.id = c.event_id"
    " LEFT JOIN v_ranking r ON r.entry_id = cert.entry_id AND cert.kind = 'placement'"
)


def for_user(user):
    """The user's own certificates, newest competition first; placement after participation within one."""
    return db.query(
        _SELECT + " WHERE cert.user_id = %s ORDER BY c.starts_at DESC, c.id, cert.kind = 'placement', cert.id",
        (user["id"],),
    )


def get_for_download(user, cert_id):
    """The certificate if it is the user's own (an admin may read any); NotFound otherwise."""
    row = db.query_one(_SELECT + " WHERE cert.id = %s AND (cert.user_id = %s OR %s = 'admin')",
                       (cert_id, user["id"], user["role"]))
    if row is None:
        raise NotFound()
    return row


def by_code(code):
    """The certificate with this verification code, for /verify; None for a malformed or unknown code."""
    code = (code or "").strip().upper()
    if not CODE.fullmatch(code):
        return None
    return db.query_one(_SELECT + " WHERE cert.verification_code = %s", (code,))
