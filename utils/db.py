# utils/db.py
import sqlite3
from pathlib import Path
import pandas as pd

DB_PATH = Path("data/trends.db")
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    return conn

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS posts (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      handle TEXT,
      platform TEXT,
      post_id TEXT,
      content TEXT,
      url TEXT,
      fetched_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )""")
    cur.execute("""
    CREATE TABLE IF NOT EXISTS summaries (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      handle TEXT,
      platform TEXT,
      summary TEXT,
      top_keywords TEXT,
      sentiment TEXT,
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )""")
    cur.execute("""
     CREATE TABLE IF NOT EXISTS trivia_scores(
       id INTEGER PRIMARY KEY AUTOINCREMENT,
       username TEXT,
       score INTEGER,
       created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.commit()
    return conn

def save_posts(conn, handle, platform, posts):
    cur = conn.cursor()
    for p in posts:
        cur.execute(
            "INSERT INTO posts (handle, platform, post_id, content, url) VALUES (?, ?, ?, ?, ?)",
            (handle, platform, p.get("post_id",""), p.get("content",""), p.get("url",""))
        )
    conn.commit()

def save_summary(conn, handle, platform, summary, keywords, sentiment):
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO summaries (handle, platform, summary, top_keywords, sentiment) VALUES (?, ?, ?, ?, ?)",
        (handle, platform, summary, ",".join(keywords or []), sentiment)
    )
    conn.commit()

def get_recent_summaries(conn, limit=300):
    q = "SELECT * FROM summaries ORDER BY created_at DESC LIMIT ?"
    return pd.read_sql(q, conn, params=(limit,))

def get_recent_posts(conn, limit=500):
    q = "SELECT * FROM posts ORDER BY fetched_at DESC LIMIT ?"
    return pd.read_sql(q, conn, params=(limit,))

def save_score(conn, username, score):
    c = conn.cursor()
    c.execute("INSERT INTO trivia_scores (username, score) VALUES (?,?)", (username, score))
    conn.commit()

def get_leaderboard(conn, limit=10):
    return pd.read_sql_query("SELECT username, score, created_at FROM trivia_scores ORDER BY score DESC LIMIT ?", conn, params=(limit,))