"""My certificates, the certificate PDF (built on demand), and the local /verify page."""

from io import BytesIO
from urllib.parse import quote

from flask import redirect, render_template, request, send_file

from app.auth.decorators import current_user, login_required
from app.certificates import bp
from app.pdf import build_certificate
from app.services import certificates


@bp.route("/me/certificates")
@login_required
def mine():
    return render_template("certificates/mine.html", certificates=certificates.for_user(current_user()))


@bp.route("/certificates/<int:id>.pdf")
@login_required
def download(id):
    row = certificates.get_for_download(current_user(), id)  # 404 unless it is the user's own (or an admin)
    pdf = build_certificate(row, row["rank"])
    response = send_file(BytesIO(pdf), mimetype="application/pdf", as_attachment=True,
                         download_name=f"certificate-{row['verification_code']}.pdf")
    response.headers["Cache-Control"] = "no-store"  # personal data: never kept in a shared browser cache
    return response


@bp.route("/verify")
def verify_form():
    code = request.args.get("code", "").strip()
    return redirect("/verify/" + quote(code, safe="")) if code else render_template("certificates/verify.html", searched=False)


@bp.route("/verify/<code>")
def verify(code):
    return render_template("certificates/verify.html", searched=True, code=code.strip().upper()[:40],
                           cert=certificates.by_code(code))
