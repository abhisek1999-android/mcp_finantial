# db_tools.py
"""
All database operations exposed as simple functions.
These are called by the MCP server and can also be used directly.
"""
import os
import time
import uuid
import psycopg2
from psycopg2.extras import RealDictCursor
from sqlitedict import SqliteDict
from dotenv import load_dotenv

load_dotenv()

# ─────────────────────────────────────────────
# PostgreSQL connection
# ─────────────────────────────────────────────
def _pg_connect():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "screen_sense"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "10189"),
        cursor_factory=RealDictCursor,
    )


# ─────────────────────────────────────────────
# 1. Department Contacts (PostgreSQL)
# ─────────────────────────────────────────────
def get_contacts(department: str = None) -> list[dict]:
    """Get department contacts, optionally filtered by department name."""
    conn = _pg_connect()
    cur = conn.cursor()
    if department:
        cur.execute(
            "SELECT * FROM department_contacts WHERE LOWER(department) = LOWER(%s)",
            (department,),
        )
    else:
        cur.execute("SELECT * FROM department_contacts")
    rows = [dict(r) for r in cur.fetchall()]
    cur.close()
    conn.close()
    return rows


def add_contact(department: str, contact_person: str, email: str,
                designation: str = None, phone: str = None,
                extension: str = None, location: str = None) -> dict:
    """Add a new department contact."""
    conn = _pg_connect()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO department_contacts
           (department, contact_person, designation, email, phone, extension, location)
           VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING *""",
        (department, contact_person, designation, email, phone, extension, location),
    )
    row = dict(cur.fetchone())
    conn.commit()
    cur.close()
    conn.close()
    return row


# ─────────────────────────────────────────────
# 2. Review Tasks (SQLite)
# ─────────────────────────────────────────────
REVIEW_DB = os.getenv("REVIEW_TASK_DB", "review_tasks.sqlite")


def create_review_task(payload: dict) -> str:
    """Create a new pending review task. Returns task_id."""
    task_id = str(uuid.uuid4())
    with SqliteDict(REVIEW_DB) as db:
        db[task_id] = {
            "payload": payload,
            "status": "pending",
            "created_at": time.time(),
            "decision": None,
        }
        db.commit()
    return task_id


def get_review_task(task_id: str) -> dict | None:
    """Get a single review task by ID."""
    with SqliteDict(REVIEW_DB) as db:
        return db.get(task_id)


def set_review_decision(task_id: str, decision: str,
                        new_args: dict = None, comments: str = None) -> bool:
    """Set the decision on a review task (approve/edit/reject)."""
    with SqliteDict(REVIEW_DB) as db:
        task = db.get(task_id)
        if not task:
            return False
        task["status"] = "done"
        task["decision"] = decision
        task["comments"] = comments
        if new_args:
            task["payload"]["arguments"] = new_args
        db[task_id] = task
        db.commit()
        return True


def list_pending_tasks() -> dict:
    """List all pending review tasks."""
    with SqliteDict(REVIEW_DB) as db:
        return {k: v for k, v in db.items() if v["status"] == "pending"}


# ─────────────────────────────────────────────
# 3. Sensitive Data (PostgreSQL)
# ─────────────────────────────────────────────
def check_sensitive_text(text: str) -> list[dict]:
    """Check if given text matches any known sensitive patterns in the database."""
    conn = _pg_connect()
    cur = conn.cursor()
    cur.execute(
        """SELECT "id", "type", "text", "label"
           FROM sensitive_non_sensitive_data
           WHERE "label" = 1 AND %s ILIKE '%%' || "text" || '%%'
           LIMIT 10""",
        (text,),
    )
    matches = [dict(r) for r in cur.fetchall()]
    cur.close()
    conn.close()
    return matches


def get_sensitive_patterns(pattern_type: str = None) -> list[dict]:
    """Get known sensitive patterns, optionally filtered by type (e.g. 'jwt', 'secret', 'private_key')."""
    conn = _pg_connect()
    cur = conn.cursor()
    if pattern_type:
        cur.execute(
            'SELECT "id", "type", "text", "label" FROM sensitive_non_sensitive_data WHERE "type" = %s AND "label" = 1',
            (pattern_type,),
        )
    else:
        cur.execute(
            'SELECT "id", "type", "text", "label" FROM sensitive_non_sensitive_data WHERE "label" = 1'
        )
    rows = [dict(r) for r in cur.fetchall()]
    cur.close()
    conn.close()
    return rows
