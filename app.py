import os
import secrets
from datetime import datetime
from functools import wraps

import qrcode
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_file, abort
from werkzeug.security import generate_password_hash, check_password_hash
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import landscape, A4

from config import Config
from database import get_db, fetch_all, fetch_one

app = Flask(__name__)
app.config.from_object(Config)

os.makedirs(os.path.join(app.root_path, "certificates"), exist_ok=True)
os.makedirs(os.path.join(app.root_path, "static", "qr_codes"), exist_ok=True)

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def role_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if session.get("role") not in roles:
                abort(403)
            return fn(*args, **kwargs)

        return wrapper

    return decorator

def current_student_id():
    row = fetch_one("SELECT student_id FROM students WHERE user_id=%s", (session["user_id"],))
    return row["student_id"] if row else None

def can_manage_event(event_id):
    if session.get("role") == "admin":
        return True
    event = fetch_one("SELECT created_by FROM events WHERE event_id=%s", (event_id,))
    return bool(event and event["created_by"] == session.get("user_id"))

def can_manage_competition(competition_id):
    if session.get("role") == "admin":
        return True
    row = fetch_one("""SELECT e.created_by FROM competitions c
                        JOIN events e ON c.event_id=e.event_id
                        WHERE c.competition_id=%s""", (competition_id,))
    return bool(row and row["created_by"] == session.get("user_id"))

def make_participant_code(registration_id):
    return f"SEM-{datetime.now():%y}-{registration_id:05d}"

def make_qr(token, registration_id):
    path = os.path.join(app.root_path, "static", "qr_codes", f"{registration_id}.png")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    qrcode.make(token).save(path)
    return path

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    events = fetch_all("""
        SELECT e.*, COUNT(c.competition_id) AS competition_count
        FROM events e LEFT JOIN competitions c ON e.event_id=c.event_id
        WHERE e.end_date >= CURDATE()
        GROUP BY e.event_id ORDER BY e.start_date
    """)
    return render_template("index.html", events=events)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        full_name = request.form["full_name"].strip()
        class_name = request.form["class_name"].strip()
        section = request.form["section"].strip()
        email = request.form.get("email", "").strip()
        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
            return redirect(url_for("register"))
        db = get_db()
        cur = db.cursor()
        try:
            cur.execute("INSERT INTO users(username,password_hash,role) VALUES(%s,%s,'student')",
                        (username, generate_password_hash(password)))
            uid = cur.lastrowid
            cur.execute("""INSERT INTO students(user_id,full_name,class_name,section,email)
                           VALUES(%s,%s,%s,%s,%s)""",
                        (uid, full_name, class_name, section, email))
            db.commit()
            flash("Account created. You can now log in.", "success")
            return redirect(url_for("login"))
        except Exception:
            db.rollback()
            flash("Could not create account. The username may already exist.", "danger")
        finally:
            cur.close()
            db.close()
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = fetch_one("SELECT * FROM users WHERE username=%s", (request.form["username"].strip(),))
        if user and check_password_hash(user["password_hash"], request.form["password"]):
            session.clear()
            session["user_id"] = user["user_id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    role = session["role"]
    if role == "student":
        sid = current_student_id()
        student = fetch_one("SELECT * FROM students WHERE student_id=%s", (sid,))
        registrations = fetch_all("""
            SELECT r.*, r.participant_code, c.competition_name, e.event_name
            FROM registrations r JOIN competitions c ON r.competition_id=c.competition_id
            JOIN events e ON c.event_id=e.event_id
            WHERE r.student_id=%s OR r.team_id IN
              (SELECT tm.team_id FROM team_members tm WHERE tm.student_id=%s)
            ORDER BY r.registered_at DESC
        """, (sid, sid))
        certificates = fetch_all("""
            SELECT ce.*, c.competition_name FROM certificates ce
            JOIN results re ON ce.result_id=re.result_id
            JOIN registrations r ON re.registration_id=r.registration_id
            JOIN competitions c ON r.competition_id=c.competition_id
            WHERE ce.student_id=%s ORDER BY ce.issued_at DESC
        """, (sid,))
        return render_template("student_dashboard.html", student=student,
                               registrations=registrations, certificates=certificates)
    if role in ("admin", "organizer"):
        if role == "admin":
            stats = {
                "students": fetch_one("SELECT COUNT(*) n FROM students")["n"],
                "events": fetch_one("SELECT COUNT(*) n FROM events")["n"],
                "competitions": fetch_one("SELECT COUNT(*) n FROM competitions")["n"],
                "registrations": fetch_one("SELECT COUNT(*) n FROM registrations")["n"]
            }
            events = fetch_all("SELECT * FROM events ORDER BY start_date DESC")
        else:
            stats = {
                "students": fetch_one("""SELECT COUNT(DISTINCT COALESCE(r.student_id,tm.student_id)) n
                    FROM registrations r JOIN competitions c ON r.competition_id=c.competition_id
                    JOIN events e ON c.event_id=e.event_id LEFT JOIN team_members tm ON tm.team_id=r.team_id
                    WHERE e.created_by=%s""", (session["user_id"],))["n"],
                "events": fetch_one("SELECT COUNT(*) n FROM events WHERE created_by=%s", (session["user_id"],))["n"],
                "competitions": fetch_one("""SELECT COUNT(*) n FROM competitions c JOIN events e
                    ON c.event_id=e.event_id WHERE e.created_by=%s""", (session["user_id"],))["n"],
                "registrations": fetch_one("""SELECT COUNT(*) n FROM registrations r JOIN competitions c
                    ON r.competition_id=c.competition_id JOIN events e ON c.event_id=e.event_id
                    WHERE e.created_by=%s""", (session["user_id"],))["n"]
            }
            events = fetch_all("SELECT * FROM events WHERE created_by=%s ORDER BY start_date DESC", (session["user_id"],))
        return render_template("staff_dashboard.html", stats=stats, events=events)
    abort(403)

@app.route("/events")
def events():
    rows = fetch_all("""
        SELECT e.*, COUNT(c.competition_id) competition_count
        FROM events e LEFT JOIN competitions c ON e.event_id=c.event_id
        GROUP BY e.event_id ORDER BY e.start_date DESC
    """)
    return render_template("events.html", events=rows)

@app.route("/event/<int:event_id>")
def event_detail(event_id):
    event = fetch_one("SELECT * FROM events WHERE event_id=%s", (event_id,))
    if not event:
        abort(404)
    competitions = fetch_all("SELECT * FROM competitions WHERE event_id=%s", (event_id,))
    can_manage = session.get("role") in ("admin", "organizer") and can_manage_event(event_id)
    return render_template("event_detail.html", event=event, competitions=competitions, can_manage=can_manage)

@app.route("/staff/events/new", methods=["GET", "POST"])
@login_required
@role_required("admin", "organizer")
def create_event():
    if request.method == "POST":
        db = get_db()
        cur = db.cursor()
        try:
            if request.form["end_date"] < request.form["start_date"]:
                raise ValueError("Event end date cannot be before its start date.")
            cur.execute("""INSERT INTO events(event_name,description,venue,start_date,end_date,created_by)
                           VALUES(%s,%s,%s,%s,%s,%s)""",
                        (request.form["event_name"], request.form.get("description"),
                         request.form.get("venue"), request.form["start_date"],
                         request.form["end_date"], session["user_id"]))
            db.commit()
            flash("Event created.", "success")
            return redirect(url_for("dashboard"))
        except Exception as exc:
            db.rollback()
            flash(str(exc) if isinstance(exc, ValueError) else "Could not create event. Check the event details.", "danger")
        finally:
            cur.close()
            db.close()
    return render_template("create_event.html")

@app.route("/staff/competition/new/<int:event_id>", methods=["GET", "POST"])
@login_required
@role_required("admin", "organizer")
def create_competition(event_id):
    event = fetch_one("SELECT * FROM events WHERE event_id=%s", (event_id,))
    if not event:
        abort(404)
    if not can_manage_event(event_id):
        abort(403)
    if request.method == "POST":
        db = get_db()
        cur = db.cursor()
        try:
            competition_type = request.form.get("competition_type", "both")
            if competition_type not in ("individual", "team", "both"):
                raise ValueError("Invalid competition type.")
            max_participants = request.form.get("max_participants", type=int)
            min_team_size = request.form.get("min_team_size", type=int) or 2
            max_team_size = request.form.get("max_team_size", type=int) or 5
            if max_participants is not None and max_participants < 1:
                raise ValueError("Maximum registrations must be at least 1.")
            if min_team_size < 1 or max_team_size < min_team_size:
                raise ValueError("Team size limits are invalid.")
            cur.execute("""INSERT INTO competitions(event_id,competition_name,competition_type,
                           max_participants,registration_deadline,min_team_size,max_team_size)
                           VALUES(%s,%s,%s,%s,%s,%s,%s)""",
                        (event_id, request.form["competition_name"].strip(), competition_type,
                         max_participants or None,
                         request.form.get("registration_deadline") or None,
                         min_team_size, max_team_size))
            db.commit()
            flash("Competition created.", "success")
            return redirect(url_for("event_detail", event_id=event_id))
        except Exception as exc:
            db.rollback()
            flash(str(exc) if isinstance(exc, ValueError) else "Could not create competition. Check the supplied details.", "danger")
        finally:
            cur.close()
            db.close()
    return render_template("create_competition.html", event=event)

@app.route("/competition/<int:competition_id>")
def competition_detail(competition_id):
    competition = fetch_one("""
        SELECT c.*, e.event_name, e.venue FROM competitions c
        JOIN events e ON c.event_id=e.event_id WHERE c.competition_id=%s
    """, (competition_id,))
    if not competition:
        abort(404)
    rounds = fetch_all("SELECT * FROM rounds WHERE competition_id=%s ORDER BY round_number", (competition_id,))
    schedules = fetch_all("SELECT * FROM schedules WHERE competition_id=%s ORDER BY start_time", (competition_id,))
    registration_count = fetch_one("SELECT COUNT(*) AS total FROM registrations WHERE competition_id=%s AND status <> 'rejected'", (competition_id,))["total"]
    can_manage = session.get("role") in ("admin", "organizer") and can_manage_competition(competition_id)
    my_teams = []
    my_student_id = None
    my_registration = None
    if session.get("role") == "student":
        sid = current_student_id()
        my_student_id = sid
        my_registration = fetch_one("""SELECT r.registration_id,r.participant_code,r.team_id,r.student_id,r.status
            FROM registrations r LEFT JOIN team_members tm ON tm.team_id=r.team_id
            WHERE r.competition_id=%s AND r.status <> 'rejected'
              AND (r.student_id=%s OR tm.student_id=%s) LIMIT 1""", (competition_id, sid, sid))
        my_teams = fetch_all("""SELECT t.team_id,t.team_name,t.leader_student_id FROM teams t
                               JOIN team_members tm ON tm.team_id=t.team_id
                               WHERE t.competition_id=%s AND tm.student_id=%s""", (competition_id, sid))
    leaderboard = fetch_all("""
        SELECT r.registration_id, r.participant_code, COALESCE(s.full_name,t.team_name) participant,
               COALESCE(SUM(sc.score),0) total_score
        FROM registrations r
        LEFT JOIN students s ON r.student_id=s.student_id
        LEFT JOIN teams t ON r.team_id=t.team_id
        LEFT JOIN scores sc ON r.registration_id=sc.registration_id
        WHERE r.competition_id=%s AND r.status='approved'
        GROUP BY r.registration_id, r.participant_code, s.full_name, t.team_name
        ORDER BY total_score DESC
    """, (competition_id,))
    previous_score = None
    current_rank = 0
    for index, item in enumerate(leaderboard, start=1):
        score = item["total_score"]
        if previous_score is None or score != previous_score:
            current_rank = index
        item["rank_position"] = current_rank
        previous_score = score
    return render_template("competition_detail.html", competition=competition,
                           rounds=rounds, schedules=schedules, my_teams=my_teams,
                           my_student_id=my_student_id, my_registration=my_registration,
                           registration_count=registration_count, can_manage=can_manage,
                           current_time=datetime.now(), leaderboard=leaderboard)

def get_registration_competition(cur, competition_id):
    """Lock the competition row so simultaneous registrations cannot exceed capacity."""
    cur.execute("SELECT * FROM competitions WHERE competition_id=%s FOR UPDATE", (competition_id,))
    return cur.fetchone()

def ensure_registration_open(cur, competition):
    if not competition:
        raise ValueError("Competition not found.")
    deadline = competition.get("registration_deadline")
    if deadline and deadline < datetime.now():
        raise ValueError("The registration deadline has passed.")
    if competition.get("max_participants") is not None:
        cur.execute("SELECT COUNT(*) AS total FROM registrations WHERE competition_id=%s AND status <> 'rejected'", (competition["competition_id"],))
        if cur.fetchone()["total"] >= competition["max_participants"]:
            raise ValueError("This competition has reached its registration capacity.")

def ensure_students_available(cur, competition_id, student_ids):
    """Prevent a student from registering twice or joining multiple teams in one competition."""
    for student_id in student_ids:
        cur.execute("""
            SELECT 1 FROM registrations r
            LEFT JOIN team_members tm ON tm.team_id=r.team_id
            WHERE r.competition_id=%s AND r.status <> 'rejected' AND
                  (r.student_id=%s OR tm.student_id=%s)
            LIMIT 1
        """, (competition_id, student_id, student_id))
        if cur.fetchone():
            raise ValueError("One or more selected students are already registered in this competition.")

def resolve_student_usernames(cur, usernames):
    """Resolve comma-separated usernames to student IDs; reject unknown/non-student accounts."""
    cleaned = []
    for username in usernames:
        username = username.strip()
        if username and username not in cleaned:
            cleaned.append(username)
    if not cleaned:
        return []
    placeholders = ",".join(["%s"] * len(cleaned))
    cur.execute(f"""SELECT u.username, s.student_id, s.full_name
                    FROM users u JOIN students s ON s.user_id=u.user_id
                    WHERE u.username IN ({placeholders})""", tuple(cleaned))
    found = cur.fetchall()
    found_by_name = {row["username"]: row for row in found}
    missing = [name for name in cleaned if name not in found_by_name]
    if missing:
        raise ValueError("Unknown student username(s): " + ", ".join(missing))
    return [found_by_name[name] for name in cleaned]

@app.route("/register/individual/<int:competition_id>", methods=["POST"])
@login_required
@role_required("student")
def register_individual(competition_id):
    sid = current_student_id()
    if not sid:
        abort(403)
    db = get_db()
    cur = db.cursor(dictionary=True)
    try:
        competition = get_registration_competition(cur, competition_id)
        if not competition or competition["competition_type"] == "team":
            raise ValueError("This competition does not accept individual registrations.")
        ensure_registration_open(cur, competition)
        ensure_students_available(cur, competition_id, [sid])
        token = secrets.token_hex(32)
        cur.execute("INSERT INTO registrations(competition_id,student_id,qr_token) VALUES(%s,%s,%s)",
                    (competition_id, sid, token))
        rid = cur.lastrowid
        participant_code = make_participant_code(rid)
        cur.execute("UPDATE registrations SET participant_code=%s WHERE registration_id=%s",
                    (participant_code, rid))
        db.commit()
        make_qr(token, rid)
        flash(f"Registration successful. Your ID is {participant_code}.", "success")
    except Exception as exc:
        db.rollback()
        flash(str(exc) if isinstance(exc, ValueError) else "Registration could not be completed. Please check whether you are already registered.", "danger")
    finally:
        cur.close()
        db.close()
    return redirect(url_for("competition_detail", competition_id=competition_id))

@app.route("/teams/create/<int:competition_id>", methods=["GET", "POST"])
@login_required
@role_required("student")
def create_team(competition_id):
    sid = current_student_id()
    competition = fetch_one("SELECT * FROM competitions WHERE competition_id=%s", (competition_id,))
    if not competition or competition["competition_type"] == "individual":
        abort(404)
    if request.method == "POST":
        db = get_db()
        cur = db.cursor(dictionary=True)
        try:
            competition = get_registration_competition(cur, competition_id)
            if not competition or competition["competition_type"] == "individual":
                raise ValueError("This competition does not accept team registrations.")
            ensure_registration_open(cur, competition)
            team_name = request.form.get("team_name", "").strip()
            if not team_name:
                raise ValueError("Enter a team name.")
            teammates = [x for x in request.form.get("member_usernames", "").split(",") if x.strip()]
            resolved = resolve_student_usernames(cur, teammates)
            member_ids = [sid] + [row["student_id"] for row in resolved]
            if len(set(member_ids)) != len(member_ids):
                raise ValueError("A student cannot appear more than once in the team.")
            if len(member_ids) < competition["min_team_size"] or len(member_ids) > competition["max_team_size"]:
                raise ValueError(f"Team size must be between {competition['min_team_size']} and {competition['max_team_size']} members, including you.")
            ensure_students_available(cur, competition_id, member_ids)
            cur.execute("INSERT INTO teams(competition_id,team_name,leader_student_id) VALUES(%s,%s,%s)",
                        (competition_id, team_name, sid))
            team_id = cur.lastrowid
            cur.executemany("INSERT INTO team_members(team_id,student_id) VALUES(%s,%s)",
                            [(team_id, student_id) for student_id in member_ids])
            token = secrets.token_hex(32)
            cur.execute("INSERT INTO registrations(competition_id,team_id,qr_token) VALUES(%s,%s,%s)",
                        (competition_id, team_id, token))
            rid = cur.lastrowid
            participant_code = make_participant_code(rid)
            cur.execute("UPDATE registrations SET participant_code=%s WHERE registration_id=%s",
                        (participant_code, rid))
            db.commit()
            make_qr(token, rid)
            flash(f"Team registered successfully with {len(member_ids)} members. Team ID: {participant_code}.", "success")
            return redirect(url_for("competition_detail", competition_id=competition_id))
        except Exception as exc:
            db.rollback()
            flash(str(exc) if isinstance(exc, ValueError) else "Team registration failed. Check the team name and student usernames.", "danger")
        finally:
            cur.close()
            db.close()
    return render_template("create_team.html", competition=competition)

@app.route("/teams/<int:team_id>/members", methods=["GET", "POST"])
@login_required
@role_required("student", "admin", "organizer")
def manage_team_members(team_id):
    sid = current_student_id() if session.get("role") == "student" else None
    team = fetch_one("""SELECT t.*,c.competition_name,c.min_team_size,c.max_team_size,c.competition_id
                        FROM teams t JOIN competitions c ON t.competition_id=c.competition_id
                        WHERE t.team_id=%s""", (team_id,))
    if not team:
        abort(404)
    if session.get("role") == "student" and team["leader_student_id"] != sid:
        abort(403)
    if session.get("role") == "organizer" and not can_manage_competition(team["competition_id"]):
        abort(403)
    if request.method == "POST":
        db = get_db()
        cur = db.cursor(dictionary=True)
        try:
            cur.execute("SELECT * FROM competitions WHERE competition_id=%s FOR UPDATE", (team["competition_id"],))
            competition = cur.fetchone()
            if competition.get("registration_deadline") and competition["registration_deadline"] < datetime.now():
                raise ValueError("The registration deadline has passed; team membership can no longer be changed.")
            cur.execute("SELECT registration_id FROM registrations WHERE team_id=%s", (team_id,))
            team_registration = cur.fetchone()
            if not team_registration:
                raise ValueError("This team does not have an active registration.")
            cur.execute("SELECT 1 FROM results WHERE registration_id=%s", (team_registration["registration_id"],))
            if cur.fetchone():
                raise ValueError("Team membership cannot be changed after results are finalized.")
            cur.execute("SELECT student_id FROM team_members WHERE team_id=%s FOR UPDATE", (team_id,))
            current_ids = [r["student_id"] for r in cur.fetchall()]
            new_students = resolve_student_usernames(cur, request.form.get("member_usernames", "").split(","))
            new_ids = [r["student_id"] for r in new_students]
            if not new_ids:
                raise ValueError("Enter at least one student username.")
            if any(student_id in current_ids for student_id in new_ids):
                raise ValueError("One or more students are already in this team.")
            if len(current_ids) + len(new_ids) > competition["max_team_size"]:
                raise ValueError(f"This team can have at most {competition['max_team_size']} members.")
            ensure_students_available(cur, team["competition_id"], new_ids)
            cur.executemany("INSERT INTO team_members(team_id,student_id) VALUES(%s,%s)",
                            [(team_id, student_id) for student_id in new_ids])
            db.commit()
            flash(f"Added {len(new_ids)} team member(s).", "success")
        except Exception as exc:
            db.rollback()
            flash(str(exc) if isinstance(exc, ValueError) else "Could not add team members.", "danger")
        finally:
            cur.close()
            db.close()
        return redirect(url_for("manage_team_members", team_id=team_id))
    members = fetch_all("""SELECT s.student_id,s.full_name,u.username
                          FROM team_members tm JOIN students s ON tm.student_id=s.student_id
                          JOIN users u ON s.user_id=u.user_id WHERE tm.team_id=%s
                          ORDER BY (s.student_id=%s) DESC,s.full_name""", (team_id, team["leader_student_id"]))
    return render_template("team_members.html", team=team, members=members)

@app.route("/staff/competition/<int:competition_id>/round/new", methods=["POST"])
@login_required
@role_required("admin", "organizer")
def create_round(competition_id):
    if not can_manage_competition(competition_id):
        abort(403)
    db = get_db()
    cur = db.cursor()
    try:
        cur.execute("SELECT competition_id FROM competitions WHERE competition_id=%s FOR UPDATE", (competition_id,))
        if not cur.fetchone():
            raise ValueError("Competition not found.")
        cur.execute("""SELECT 1 FROM results re JOIN registrations r ON re.registration_id=r.registration_id
                       WHERE r.competition_id=%s LIMIT 1""", (competition_id,))
        if cur.fetchone():
            raise ValueError("Rounds cannot be changed after results have been finalized.")
        cur.execute("SELECT COALESCE(MAX(round_number),0)+1 FROM rounds WHERE competition_id=%s",
                    (competition_id,))
        number = cur.fetchone()[0]
        cur.execute("INSERT INTO rounds(competition_id,round_name,round_number) VALUES(%s,%s,%s)",
                    (competition_id, request.form["round_name"], number))
        db.commit()
        flash("Round created.", "success")
    except Exception as exc:
        db.rollback()
        flash(str(exc) if isinstance(exc, ValueError) else "Could not create round. Check the round name.", "danger")
    finally:
        cur.close()
        db.close()
    return redirect(url_for("competition_detail", competition_id=competition_id))

@app.route("/staff/score/<int:competition_id>", methods=["GET", "POST"])
@login_required
@role_required("admin", "organizer")
def score_competition(competition_id):
    if not can_manage_competition(competition_id):
        abort(403)
    if request.method == "POST":
        round_id = request.form.get("round_id", type=int)
        registration_id = request.form.get("registration_id", type=int)
        score = request.form.get("score", type=float)
        remarks = request.form.get("remarks", "")
        db = get_db()
        cur = db.cursor()
        try:
            cur.execute("SELECT competition_id FROM competitions WHERE competition_id=%s FOR UPDATE", (competition_id,))
            if not cur.fetchone():
                raise ValueError("Competition not found.")
            if score is None or score < 0:
                raise ValueError("Score must be zero or greater.")
            cur.execute("""SELECT 1 FROM rounds rd JOIN registrations r
                           ON r.competition_id=rd.competition_id
                           WHERE rd.round_id=%s AND r.registration_id=%s
                           AND rd.competition_id=%s AND r.status='approved'""", (round_id, registration_id, competition_id))
            if not cur.fetchone():
                raise ValueError("The selected round and participant do not belong to this competition.")
            cur.execute("SELECT 1 FROM results WHERE registration_id=%s", (registration_id,))
            if cur.fetchone():
                raise ValueError("Results have already been finalized. Scores can no longer be changed.")
            cur.execute("""INSERT INTO scores(round_id,registration_id,score,remarks)
                           VALUES(%s,%s,%s,%s)
                           ON DUPLICATE KEY UPDATE score=VALUES(score), remarks=VALUES(remarks)""",
                        (round_id, registration_id, score, remarks))
            db.commit()
            flash("Score saved.", "success")
        except Exception as exc:
            db.rollback()
            flash(str(exc) if isinstance(exc, ValueError) else "Could not save score. Please check the selected round and participant.", "danger")
        finally:
            cur.close()
            db.close()
    rounds = fetch_all("SELECT * FROM rounds WHERE competition_id=%s ORDER BY round_number", (competition_id,))
    registrations = fetch_all("""
        SELECT r.registration_id,r.participant_code,COALESCE(s.full_name,t.team_name) participant
        FROM registrations r LEFT JOIN students s ON r.student_id=s.student_id
        LEFT JOIN teams t ON r.team_id=t.team_id
        WHERE r.competition_id=%s AND r.status='approved'
    """, (competition_id,))
    return render_template("score_competition.html", competition_id=competition_id,
                           rounds=rounds, registrations=registrations)

@app.route("/staff/finalize/<int:competition_id>", methods=["POST"])
@login_required
@role_required("admin", "organizer")
def finalize_results(competition_id):
    if not can_manage_competition(competition_id):
        abort(403)
    db = get_db()
    cur = db.cursor(dictionary=True)
    try:
        cur.execute("SELECT competition_id FROM competitions WHERE competition_id=%s FOR UPDATE", (competition_id,))
        if not cur.fetchone():
            raise ValueError("Competition not found.")
        cur.execute("""SELECT 1 FROM results re JOIN registrations r ON re.registration_id=r.registration_id
                       WHERE r.competition_id=%s LIMIT 1""", (competition_id,))
        if cur.fetchone():
            raise ValueError("Results have already been finalized for this competition.")
        cur.execute("SELECT COUNT(*) AS total FROM rounds WHERE competition_id=%s", (competition_id,))
        round_count = cur.fetchone()["total"]
        if round_count == 0:
            raise ValueError("Create at least one round before finalizing results.")
        cur.execute("""SELECT COUNT(*) AS missing_count FROM registrations r
                       WHERE r.competition_id=%s AND r.status='approved'
                       AND (SELECT COUNT(*) FROM scores sc WHERE sc.registration_id=r.registration_id
                            AND sc.round_id IN (SELECT round_id FROM rounds WHERE competition_id=%s)) < %s""",
                    (competition_id, competition_id, round_count))
        if cur.fetchone()["missing_count"]:
            raise ValueError("Enter a score for every approved participant in every round before finalizing.")
        cur.execute("""
            SELECT r.registration_id, COALESCE(SUM(s.score),0) total_score
            FROM registrations r LEFT JOIN scores s ON r.registration_id=s.registration_id
            WHERE r.competition_id=%s AND r.status='approved'
            GROUP BY r.registration_id ORDER BY total_score DESC
        """, (competition_id,))
        rows = cur.fetchall()
        if not rows:
            flash("There are no approved registrations to finalize.", "warning")
            return redirect(url_for("competition_detail", competition_id=competition_id))
        # Competition ranks use standard competition ranking: 1, 2, 2, 4.
        rank = 0
        previous_score = None
        for index, row in enumerate(rows, start=1):
            score = float(row["total_score"])
            if previous_score is None or score != previous_score:
                rank = index
            previous_score = score
            cur.execute("""
                INSERT INTO results(registration_id,total_score,rank_position)
                VALUES(%s,%s,%s)
                ON DUPLICATE KEY UPDATE total_score=VALUES(total_score),
                    rank_position=VALUES(rank_position), finalized_at=CURRENT_TIMESTAMP
            """, (row["registration_id"], score, rank))
        db.commit()
        flash("Results finalized. Generate certificates from the certificate page.", "success")
    except Exception as exc:
        db.rollback()
        flash(str(exc) if isinstance(exc, ValueError) else "Could not finalize results.", "danger")
    finally:
        cur.close()
        db.close()
    return redirect(url_for("competition_detail", competition_id=competition_id))

def build_certificate(name, competition_name, rank, code, output_path):
    width, height = landscape(A4)
    c = canvas.Canvas(output_path, pagesize=(width, height))
    c.setStrokeColorRGB(0.72, 0.58, 0.28)
    c.setLineWidth(5)
    c.rect(28, 28, width-56, height-56)
    c.setLineWidth(1)
    c.rect(40, 40, width-80, height-80)
    c.setFillColorRGB(0.08, 0.11, 0.17)
    c.setFont("Helvetica-Bold", 30)
    c.drawCentredString(width/2, height-115, "CERTIFICATE OF ACHIEVEMENT")
    c.setFont("Helvetica", 15)
    c.drawCentredString(width/2, height-165, "This certificate is proudly presented to")
    c.setFont("Helvetica-Bold", 27)
    c.drawCentredString(width/2, height-220, name[:55])
    c.setFont("Helvetica", 16)
    award = {1:"First Place", 2:"Second Place", 3:"Third Place"}.get(rank, "Participation")
    c.drawCentredString(width/2, height-265, f"for {award} in")
    c.setFont("Helvetica-Bold", 19)
    c.drawCentredString(width/2, height-300, competition_name[:65])
    c.setFont("Helvetica", 10)
    c.drawCentredString(width/2, 70, f"Certificate ID: {code}")
    verify_url = f"{Config.BASE_URL}/verify/{code}"
    qr_path = os.path.join(app.root_path, "certificates", f"{code}_verify.png")
    qrcode.make(verify_url).save(qr_path)
    c.drawImage(qr_path, width-125, 48, width=62, height=62, preserveAspectRatio=True, mask="auto")
    c.save()
    try:
        os.remove(qr_path)
    except OSError:
        pass


@app.route("/staff/certificates/<int:competition_id>", methods=["GET", "POST"])
@login_required
@role_required("admin", "organizer")
def generate_certificates(competition_id):
    if not can_manage_competition(competition_id):
        abort(403)

    if request.method == "POST":
        db = get_db()
        cur = db.cursor(dictionary=True)

        try:
            cur.execute("""
                SELECT
                    re.result_id,
                    re.rank_position,
                    r.registration_id,
                    r.student_id,
                    r.team_id,
                    c.competition_name,
                    s.full_name
                FROM results re
                JOIN registrations r
                    ON re.registration_id = r.registration_id
                JOIN competitions c
                    ON r.competition_id = c.competition_id
                LEFT JOIN students s
                    ON r.student_id = s.student_id
                WHERE c.competition_id = %s
            """, (competition_id,))

            rows = cur.fetchall()
            count = 0

            for row in rows:
                recipients = []

                # Individual registration
                if row["student_id"]:
                    recipients = [{
                        "student_id": row["student_id"],
                        "name": row["full_name"]
                    }]

                # Team registration
                elif row["team_id"]:
                    cur.execute("""
                        SELECT
                            s.student_id,
                            s.full_name AS name
                        FROM team_members tm
                        JOIN students s
                            ON tm.student_id = s.student_id
                        WHERE tm.team_id = %s
                    """, (row["team_id"],))

                    recipients = cur.fetchall()

                # Generate individual certificates
                for person in recipients:

                    # Avoid duplicate certificates
                    cur.execute("""
                        SELECT certificate_id
                        FROM certificates
                        WHERE result_id = %s AND student_id = %s
                    """, (row["result_id"], person["student_id"]))

                    if cur.fetchone():
                        continue

                    code = "CERT-" + secrets.token_hex(5).upper()

                    path = os.path.join(
                        app.root_path,
                        "certificates",
                        f"{code}.pdf"
                    )

                    build_certificate(
                        person["name"],
                        row["competition_name"],
                        row["rank_position"],
                        code,
                        path
                    )

                    cur.execute("""
                        INSERT INTO certificates
                        (result_id, student_id, certificate_code, file_path)
                        VALUES (%s, %s, %s, %s)
                    """, (
                        row["result_id"],
                        person["student_id"],
                        code,
                        path
                    ))

                    count += 1

            db.commit()

            flash(
                f"Generated {count} new certificate(s). "
                "Existing certificates were preserved.",
                "success"
            )

        except Exception as exc:
            db.rollback()
            flash(f"Certificate generation failed: {exc}", "danger")

        finally:
            cur.close()
            db.close()

        return redirect(
            url_for("generate_certificates",
                    competition_id=competition_id)
        )

    rows = fetch_all("""
        SELECT
            ce.*,
            s.full_name
        FROM certificates ce
        JOIN students s
            ON ce.student_id = s.student_id
        JOIN results re
            ON ce.result_id = re.result_id
        JOIN registrations r
            ON re.registration_id = r.registration_id
        WHERE r.competition_id = %s
        ORDER BY ce.issued_at DESC
    """, (competition_id,))

    return render_template(
        "certificates.html",
        competition_id=competition_id,
        certificates=rows
    )


@app.route("/certificate/<int:certificate_id>")
@login_required
def download_certificate(certificate_id):
    row = fetch_one("SELECT * FROM certificates WHERE certificate_id=%s", (certificate_id,))
    if not row:
        abort(404)
    if session["role"] == "student" and row["student_id"] != current_student_id():
        abort(403)
    file_path = row["file_path"]
    if not os.path.isabs(file_path):
        file_path = os.path.join(app.root_path, file_path)
    if not os.path.isfile(file_path):
        abort(404)
    return send_file(file_path, as_attachment=True)

@app.route("/verify/<code>")
def verify_certificate(code):
    row = fetch_one("""
        SELECT ce.certificate_code,ce.issued_at,s.full_name,c.competition_name,re.rank_position
        FROM certificates ce JOIN students s ON ce.student_id=s.student_id
        JOIN results re ON ce.result_id=re.result_id
        JOIN registrations r ON re.registration_id=r.registration_id
        JOIN competitions c ON r.competition_id=c.competition_id
        WHERE ce.certificate_code=%s
    """, (code,))
    return render_template("verify.html", certificate=row)

@app.route("/my-pass/<int:registration_id>")
@login_required
@role_required("student")
def my_pass(registration_id):
    sid = current_student_id()
    row = fetch_one("""
        SELECT r.*,COALESCE(s.full_name,t.team_name) participant,c.competition_name
        FROM registrations r LEFT JOIN students s ON r.student_id=s.student_id
        LEFT JOIN teams t ON r.team_id=t.team_id
        JOIN competitions c ON r.competition_id=c.competition_id
        WHERE r.registration_id=%s AND
          (r.student_id=%s OR r.team_id IN (SELECT team_id FROM team_members WHERE student_id=%s))
    """, (registration_id, sid, sid))
    if not row:
        abort(404)
    qr_path = f"qr_codes/{registration_id}.png"
    if not os.path.exists(os.path.join(app.root_path, "static", qr_path)):
        make_qr(row["qr_token"], registration_id)
    return render_template("my_pass.html", registration=row, qr_path=qr_path)

@app.route("/staff/check-in", methods=["GET", "POST"])
@login_required
@role_required("admin", "organizer")
def check_in():
    if request.method == "POST":
        token = request.form["token"].strip()
        student_id = request.form.get("student_id", type=int)
        reg = fetch_one("SELECT * FROM registrations WHERE qr_token=%s AND status='approved'", (token,))
        if not reg:
            flash("Invalid QR token or registration is not approved.", "danger")
        else:
            if reg["student_id"]:
                student_id = reg["student_id"]
            elif not student_id:
                flash("For a team pass, enter the student ID of the member checking in.", "warning")
                return redirect(url_for("check_in"))
            member = fetch_one("""SELECT student_id FROM team_members
                                  WHERE team_id=%s AND student_id=%s""",
                               (reg["team_id"], student_id)) if reg["team_id"] else {"student_id": student_id}
            if not member:
                flash("This student is not a member of the registered team.", "danger")
            else:
                db = get_db()
                cur = db.cursor()
                try:
                    cur.execute("INSERT INTO attendance(registration_id,student_id) VALUES(%s,%s)",
                                (reg["registration_id"], student_id))
                    db.commit()
                    flash("Attendance recorded successfully.", "success")
                except Exception:
                    db.rollback()
                    flash("This participant has already checked in.", "warning")
                finally:
                    cur.close()
                    db.close()
        return redirect(url_for("check_in"))
    return render_template("check_in.html")

@app.route("/staff/schedule/<int:competition_id>", methods=["GET", "POST"])
@login_required
@role_required("admin", "organizer")
def manage_schedule(competition_id):
    if not can_manage_competition(competition_id):
        abort(403)
    if request.method == "POST":
        db = get_db()
        cur = db.cursor()
        try:
            start_time = request.form["start_time"]
            end_time = request.form.get("end_time") or None
            if end_time and end_time < start_time:
                raise ValueError("Schedule end time cannot be before its start time.")
            cur.execute("SELECT 1 FROM competitions WHERE competition_id=%s", (competition_id,))
            if not cur.fetchone():
                raise ValueError("Competition not found.")
            cur.execute("""INSERT INTO schedules(competition_id,schedule_title,start_time,end_time,venue)
                           VALUES(%s,%s,%s,%s,%s)""",
                        (competition_id, request.form["schedule_title"], start_time,
                         end_time, request.form.get("venue")))
            db.commit()
            flash("Schedule item added.", "success")
        except Exception as exc:
            db.rollback()
            flash(str(exc) if isinstance(exc, ValueError) else "Could not add schedule. Check the supplied details.", "danger")
        finally:
            cur.close()
            db.close()
    schedule = fetch_all("SELECT * FROM schedules WHERE competition_id=%s ORDER BY start_time",
                         (competition_id,))
    return render_template("schedule.html", competition_id=competition_id, schedule=schedule)

@app.route("/staff/organizers/new", methods=["GET", "POST"])
@login_required
@role_required("admin")
def create_organizer():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        if len(password) < 8 or not username or not full_name:
            flash("Enter a name, username and a password of at least 8 characters.", "danger")
            return redirect(url_for("create_organizer"))
        db = get_db()
        cur = db.cursor()
        try:
            cur.execute("INSERT INTO users(username,password_hash,role) VALUES(%s,%s,'organizer')",
                        (username, generate_password_hash(password)))
            user_id = cur.lastrowid
            cur.execute("INSERT INTO organizers(user_id,full_name,email) VALUES(%s,%s,%s)",
                        (user_id, full_name, email))
            db.commit()
            flash("Organizer account created successfully.", "success")
            return redirect(url_for("dashboard"))
        except Exception:
            db.rollback()
            flash("Could not create organizer. The username may already exist.", "danger")
        finally:
            cur.close()
            db.close()
    return render_template("create_organizer.html")

@app.route("/setup-admin", methods=["GET", "POST"])
def setup_admin():
    # One-time setup helper. Remove or disable this route after creating the first admin.
    count = fetch_one("SELECT COUNT(*) n FROM users WHERE role='admin'")["n"]
    if count:
        abort(404)
    if request.method == "POST":
        db = get_db()
        cur = db.cursor()
        try:
            cur.execute("INSERT INTO users(username,password_hash,role) VALUES(%s,%s,'admin')",
                        (request.form["username"].strip(), generate_password_hash(request.form["password"])))
            db.commit()
            flash("Administrator created. Log in and then disable /setup-admin.", "success")
            return redirect(url_for("login"))
        except Exception as exc:
            db.rollback()
            flash(f"Could not create administrator: {exc}", "danger")
        finally:
            cur.close()
            db.close()
    return render_template("setup_admin.html")

@app.errorhandler(403)
def forbidden(error):
    return render_template("error.html", message="You do not have permission to access this page."), 403

@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", message="The requested page was not found."), 404

if __name__ == "__main__":
    app.run(debug=True)
