"""
Lightweight persistence layer so past searches survive between runs.
Uses stdlib sqlite3 -- zero extra infra needed.
"""

import json
import sqlite3
import datetime
from typing import List, Dict, Optional

from config import DB_PATH


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS searches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT NOT NULL,
            summary_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    return conn


def save_search(query: str, summary: Dict) -> int:
    conn = _connect()
    cur = conn.execute(
        "INSERT INTO searches (query, summary_json, created_at) VALUES (?, ?, ?)",
        (query, json.dumps(summary), datetime.datetime.utcnow().isoformat()),
    )
    conn.commit()
    row_id = cur.lastrowid
    conn.close()
    return row_id


def get_history(limit: int = 20) -> List[Dict]:
    conn = _connect()
    rows = conn.execute(
        "SELECT id, query, created_at FROM searches ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return [{"id": r[0], "query": r[1], "created_at": r[2]} for r in rows]


def get_search_by_id(search_id: int) -> Optional[Dict]:
    conn = _connect()
    row = conn.execute(
        "SELECT query, summary_json, created_at FROM searches WHERE id = ?",
        (search_id,),
    ).fetchone()
    conn.close()
    if not row:
        return None
    return {"query": row[0], "summary": json.loads(row[1]), "created_at": row[2]}


def find_similar_past_search(query: str) -> Optional[Dict]:
    """Simple exact/substring match -- good enough to demo cache-style reuse."""
    conn = _connect()
    row = conn.execute(
        "SELECT id, query, summary_json, created_at FROM searches "
        "WHERE lower(query) = lower(?) ORDER BY id DESC LIMIT 1",
        (query,),
    ).fetchone()
    conn.close()
    if not row:
        return None
    return {"id": row[0], "query": row[1], "summary": json.loads(row[2]), "created_at": row[3]}
