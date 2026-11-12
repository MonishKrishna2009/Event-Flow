import mysql.connector
from config import Config

def get_db():
    return mysql.connector.connect(
        host=Config.MYSQL_HOST,
        port=Config.MYSQL_PORT,
        user=Config.MYSQL_USER,
        password=Config.MYSQL_PASSWORD,
        database=Config.MYSQL_DATABASE,
        autocommit=False
    )

def fetch_all(query, params=()):
    db = get_db()
    cur = db.cursor(dictionary=True)
    try:
        cur.execute(query, params)
        return cur.fetchall()
    finally:
        cur.close()
        db.close()

def fetch_one(query, params=()):
    rows = fetch_all(query, params)
    return rows[0] if rows else None
