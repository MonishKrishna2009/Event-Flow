"""Sign up, log in, log out."""

from flask import flash, redirect, render_template, request, session

from app.auth import bp
from app.auth.decorators import HOME_FOR_ROLE, current_user
from app.services import accounts
from app.services.errors import ServiceError


def _start_session(user):
    session.clear()  # a fresh session on every login prevents session fixation
    session["user_id"] = user["id"]


@bp.route("/signup", methods=["GET", "POST"])
def signup():
    form = {"name": "", "email": ""}
    error = None
    if request.method == "POST":
        form = {"name": request.form.get("name", ""), "email": request.form.get("email", "")}
        try:
            accounts.create_student(form["name"], form["email"], request.form.get("password", ""))
        except ServiceError as e:
            error = e
            flash(e.message, "error")
        else:
            _start_session(accounts.authenticate(form["email"], request.form.get("password", "")))
            return redirect(HOME_FOR_ROLE["student"])
    return render_template("auth/signup.html", form=form, error=error), (422 if error else 200)


@bp.route("/login", methods=["GET", "POST"])
def login():
    email = ""
    failed = False
    if request.method == "POST":
        email = request.form.get("email", "")
        user = accounts.authenticate(email, request.form.get("password", ""))
        if user is not None:
            _start_session(user)
            return redirect(HOME_FOR_ROLE[user["role"]])
        failed = True
        flash("Email or password is incorrect.", "error")
    if request.method == "GET" and current_user() is not None:
        return redirect(HOME_FOR_ROLE[current_user()["role"]])
    return render_template("auth/login.html", email=email, failed=failed), (401 if failed else 200)


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect("/login")
