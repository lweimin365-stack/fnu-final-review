"""数据库层：SQLite 连接、建表、通用查询工具。"""
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 部署时可用 DATA_DIR 指向持久化磁盘（如 /var/data），本地默认项目下 data/
DATA_DIR = os.environ.get("DATA_DIR") or os.path.join(BASE_DIR, "data")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
EXPORT_DIR = os.path.join(DATA_DIR, "exports")
MATERIAL_DIR = os.path.join(DATA_DIR, "materials")
DB_PATH = os.path.join(DATA_DIR, "exam.db")

for _d in (DATA_DIR, UPLOAD_DIR, EXPORT_DIR, MATERIAL_DIR):
    os.makedirs(_d, exist_ok=True)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_no TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    salt TEXT NOT NULL,
    college TEXT,
    major TEXT,
    class_name TEXT,
    phone TEXT,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS sessions(
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS courses(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    code TEXT,
    teacher TEXT,
    credit REAL DEFAULT 3
);

CREATE TABLE IF NOT EXISTS question_banks(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    course_id INTEGER,
    name TEXT NOT NULL,
    source_import_id INTEGER,
    description TEXT,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS questions(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bank_id INTEGER,
    course_id INTEGER,
    type TEXT NOT NULL,
    stem TEXT NOT NULL,
    options TEXT,
    answer TEXT,
    analysis TEXT,
    score REAL DEFAULT 5,
    difficulty TEXT DEFAULT '中等',
    knowledge TEXT,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS papers(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER,
    title TEXT NOT NULL,
    description TEXT,
    duration_min INTEGER DEFAULT 90,
    total_score REAL DEFAULT 100,
    pass_score REAL DEFAULT 60,
    status TEXT DEFAULT 'published',
    created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS paper_questions(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    seq INTEGER,
    score REAL
);

CREATE TABLE IF NOT EXISTS attempts(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    paper_id INTEGER NOT NULL,
    status TEXT DEFAULT 'ongoing',
    started_at TEXT,
    submitted_at TEXT,
    score REAL DEFAULT 0,
    auto_score REAL DEFAULT 0,
    time_used INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS attempt_answers(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    attempt_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    user_answer TEXT,
    is_correct INTEGER,
    score REAL DEFAULT 0,
    need_review INTEGER DEFAULT 0,
    UNIQUE(attempt_id, question_id)
);

CREATE TABLE IF NOT EXISTS imports(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    filename TEXT,
    stored_name TEXT,
    file_path TEXT,
    file_type TEXT,
    size_bytes INTEGER,
    sha256 TEXT,
    parsed_count INTEGER DEFAULT 0,
    status TEXT DEFAULT 'pending',
    message TEXT,
    bank_id INTEGER,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS exports(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    kind TEXT,
    filename TEXT,
    file_path TEXT,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS knowledge_notes(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    course_id INTEGER,
    title TEXT,
    content TEXT,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS schools(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    city TEXT,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS materials(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    school_id INTEGER,
    course_id INTEGER,
    import_id INTEGER,
    filename TEXT,
    stored_name TEXT,
    file_path TEXT,
    file_type TEXT,
    size_bytes INTEGER,
    chars INTEGER DEFAULT 0,
    knowledge_count INTEGER DEFAULT 0,
    question_count INTEGER DEFAULT 0,
    status TEXT DEFAULT 'pending',
    message TEXT,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS knowledge_points(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER,
    chapter TEXT,
    name TEXT,
    summary TEXT,
    definition TEXT,
    importance INTEGER DEFAULT 2,
    source_material_id INTEGER,
    created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS user_kp_stats(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    kp_id INTEGER NOT NULL,
    attempts INTEGER DEFAULT 0,
    correct INTEGER DEFAULT 0,
    mastery REAL DEFAULT 0,
    updated_at TEXT,
    UNIQUE(user_id, kp_id)
);

CREATE TABLE IF NOT EXISTS study_plans(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    course_id INTEGER,
    exam_date TEXT,
    days INTEGER,
    daily_minutes INTEGER DEFAULT 60,
    status TEXT DEFAULT 'active',
    created_at TEXT DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS plan_tasks(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id INTEGER NOT NULL,
    day_index INTEGER,
    kind TEXT,
    title TEXT,
    detail TEXT,
    kp_id INTEGER,
    question_count INTEGER DEFAULT 0,
    done INTEGER DEFAULT 0,
    done_at TEXT
);

CREATE TABLE IF NOT EXISTS user_question_stats(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    question_id INTEGER NOT NULL,
    attempts INTEGER DEFAULT 0,
    correct INTEGER DEFAULT 0,
    wrong INTEGER DEFAULT 0,
    mastered INTEGER DEFAULT 0,
    last_at TEXT,
    UNIQUE(user_id, question_id)
);
"""


def _ensure_column(conn, table, column, ddl):
    cols = [row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {ddl}")


def _migrate(conn):
    """为旧库补齐本校化复习所需的字段，保证已有数据不丢。"""
    _ensure_column(conn, "courses", "school_id", "school_id INTEGER")
    _ensure_column(conn, "courses", "textbook", "textbook TEXT")
    _ensure_column(conn, "courses", "term", "term TEXT")
    _ensure_column(conn, "questions", "knowledge_id", "knowledge_id INTEGER")
    _ensure_column(conn, "questions", "source", "source TEXT DEFAULT 'import'")
    _ensure_column(conn, "questions", "material_id", "material_id INTEGER")
    _ensure_column(conn, "papers", "kind", "kind TEXT DEFAULT 'exam'")
    _ensure_column(conn, "attempts", "plan_task_id", "plan_task_id INTEGER")


def get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_conn()
    conn.executescript(SCHEMA)
    _migrate(conn)
    conn.commit()
    conn.close()
    from . import seed
    seed.run()


def query_all(sql, params=()):
    conn = get_conn()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def query_one(sql, params=()):
    conn = get_conn()
    row = conn.execute(sql, params).fetchone()
    conn.close()
    return dict(row) if row else None


def execute(sql, params=()):
    conn = get_conn()
    cur = conn.execute(sql, params)
    conn.commit()
    last_id = cur.lastrowid
    conn.close()
    return last_id


def execute_many(sql, seq):
    conn = get_conn()
    conn.executemany(sql, seq)
    conn.commit()
    conn.close()