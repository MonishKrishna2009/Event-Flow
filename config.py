import os

from dotenv import load_dotenv

load_dotenv()


DEFAULT_SECRET_KEY = "dev-only-change-me"  # create_app refuses to run with this outside tests


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", DEFAULT_SECRET_KEY)
    DB_HOST = os.environ.get("DB_HOST", "localhost")
    DB_PORT = int(os.environ.get("DB_PORT", "3306"))
    DB_USER = os.environ.get("DB_USER", "eventflow")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    DB_NAME = os.environ.get("DB_NAME", "eventflow")
    SESSION_COOKIE_SAMESITE = "Lax"
    # A CSRF token lasts as long as the login session, so a scan page left open all day keeps working.
    WTF_CSRF_TIME_LIMIT = None


class TestConfig(Config):
    DB_NAME = os.environ.get("TEST_DB_NAME", "eventflow_test")
    TESTING = True
    WTF_CSRF_ENABLED = False


class CsrfTestConfig(TestConfig):
    WTF_CSRF_ENABLED = True
