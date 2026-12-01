"""Flask CLI commands: reset-db and check."""

import importlib
from pathlib import Path

import click
import pymysql
from flask import current_app

from app import db

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"
SQL_FILES = ("schema.sql", "views.sql", "seed.sql")
FONTS = ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")


def register(app):
    @app.cli.command("reset-db")
    @click.option("--yes", is_flag=True, help="Skip the confirmation prompt.")
    def reset_db(yes):
        """Drop and rebuild the configured database from sql/."""
        db_name = current_app.config["DB_NAME"]
        if not yes:
            click.confirm(f"This deletes all EventFlow data in {db_name}. Continue?", abort=True)
        click.echo(f"Resetting {db_name} ...")
        conn = db.connect(autocommit=True, client_flag=pymysql.constants.CLIENT.MULTI_STATEMENTS)
        try:
            with conn.cursor() as cur:
                cur.execute("SET SESSION lock_wait_timeout = 10")
                for name in SQL_FILES:
                    sql = (SQL_DIR / name).read_text(encoding="utf-8")
                    cur.execute(sql)
                    while cur.nextset():  # errors in later statements surface here
                        pass
        finally:
            conn.close()
        click.echo("Done.")

    @app.cli.command("check")
    def check():
        """Check the database connection, fpdf2 and the fonts."""
        ok = True

        try:
            conn = db.connect()
            try:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
            finally:
                conn.close()
            click.echo("OK   database")
        except (pymysql.err.Error, OSError) as e:
            ok = False
            click.echo(f"FAIL database: {e}")

        try:
            importlib.import_module("fpdf")
            click.echo("OK   fpdf2")
        except ImportError as e:
            ok = False
            click.echo(f"FAIL fpdf2: {e}")

        fonts_dir = Path(current_app.static_folder) / "fonts"
        missing = [f for f in FONTS if not (fonts_dir / f).is_file()]
        if missing:
            ok = False
            click.echo(f"FAIL fonts: missing {', '.join(missing)}")
        else:
            click.echo("OK   fonts")

        if not ok:
            raise SystemExit(1)
