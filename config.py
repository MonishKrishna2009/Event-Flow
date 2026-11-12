import os

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "change-this-development-secret")
    MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "school_events")
    BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:5000")
