
import os
from app import app
from database import get_db
from werkzeug.security import generate_password_hash

# All application tables, cleared in one reset.
TABLES = [
    "certificates",
    "results",
    "scores",
    "attendance",
    "schedules",
    "rounds",
    "registrations",
    "team_members",
    "teams",
    "competitions",
    "organizers",
    "students",
    "events",
    "users",
]

TEST_PASSWORD = "1234"

students = [
    ("student1", "Test Student One", "12", "A", "student1@test.local"),
    ("student2", "Test Student Two", "12", "A", "student2@test.local"),
    ("student3", "Test Student Three", "12", "A", "student3@test.local"),
]

with app.app_context():
    db = get_db()
    cur = db.cursor()

    try:
        # Disable foreign key checks temporarily.
        cur.execute("SET FOREIGN_KEY_CHECKS = 0")

        for table in TABLES:
            cur.execute(f"DELETE FROM `{table}`")
            print(f"Cleared: {table}")

        cur.execute("SET FOREIGN_KEY_CHECKS = 1")

        password_hash = generate_password_hash(TEST_PASSWORD)

        # Create administrator.
        cur.execute(
            "INSERT INTO users (username, password_hash, role) "
            "VALUES (%s, %s, 'admin')",
            ("admin", password_hash)
        )

        # Create three student accounts and profiles.
        for username, name, class_name, section, email in students:
            cur.execute(
                "INSERT INTO users (username, password_hash, role) "
                "VALUES (%s, %s, 'student')",
                (username, password_hash)
            )

            user_id = cur.lastrowid

            cur.execute(
                """INSERT INTO students
                   (user_id, full_name, class_name, section, email)
                   VALUES (%s, %s, %s, %s, %s)""",
                (user_id, name, class_name, section, email)
            )

        db.commit()

        print("\nDatabase reset successful!")
        print("Created 1 administrator and 3 student accounts.")
        print("Password for all accounts: 1234")

    except Exception:
        db.rollback()
        raise

    finally:
        # Restore foreign key checks before closing.
        try:
            cur.execute("SET FOREIGN_KEY_CHECKS = 1")
        finally:
            cur.close()
            db.close()

# Remove generated certificate and QR files.
for folder in ("certificates", os.path.join("static", "qr_codes")):
    if os.path.isdir(folder):
        for filename in os.listdir(folder):
            path = os.path.join(folder, filename)
            if os.path.isfile(path):
                os.remove(path)

print("Generated certificate and QR files cleared.")
