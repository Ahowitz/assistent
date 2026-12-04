"""Conversation log in SQLite, with automatic deletion after LOG_RETENTION_DAYS."""
from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager

from .config import DATA_DIR, settings

DB_PATH = DATA_DIR / "assistant.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client TEXT NOT NULL,
  session TEXT,
  ts REAL NOT NULL,
  question TEXT NOT NULL,
  answer TEXT NOT NULL,
  sources TEXT NOT NULL,
  mode TEXT NOT NULL,
  handover INTEGER NOT NULL,
  rule TEXT
);
CREATE INDEX IF NOT EXISTS idx_messages_client_ts ON messages(client, ts);
CREATE TABLE IF NOT EXISTS handovers (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client TEXT NOT NULL,
  ts REAL NOT NULL,
  delivered INTEGER NOT NULL
);
"""


@contextmanager
def db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    try:
        con.executescript(SCHEMA)
        yield con
        con.commit()
    finally:
        con.close()


def log_message(client, session, question, answer, sources, mode, handover, rule):
    with db() as con:
        con.execute(
            "INSERT INTO messages(client,session,ts,question,answer,sources,mode,handover,rule) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (client, session, time.time(), question, answer, json.dumps(sources), mode, int(handover), rule),
        )


def log_handover(client, delivered: bool):
    with db() as con:
        con.execute("INSERT INTO handovers(client,ts,delivered) VALUES (?,?,?)", (client, time.time(), int(delivered)))


def purge_old() -> int:
    cutoff = time.time() - settings().log_retention_days * 86400
    with db() as con:
        n = con.execute("DELETE FROM messages WHERE ts < ?", (cutoff,)).rowcount
        con.execute("DELETE FROM handovers WHERE ts < ?", (cutoff,))
    return n
