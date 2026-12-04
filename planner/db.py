"""SQLite storage for profiles and study plans.

Statuses and days are stored as language-neutral codes (passed/studying/planned, Mon..Sun) so the
same data shows correctly in Thai and English. Older databases that stored the Thai or English
labels are converted when the app starts.
"""
import base64
import json
import os
import shutil
import sqlite3
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

HERE = Path(__file__).resolve().parent.parent
# On Streamlit Community Cloud every visitor shares the app folder, so each browser session gets
# its own database there. Locally the data stays in one file next to the app.
ON_CLOUD = str(HERE).startswith("/mount/src") or os.environ.get("PLANNER_SESSION_DB") == "1"

STATUSES = ["passed", "studying", "planned"]
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
TERMS = ["1", "2", "S"]
GRADE_POINTS = {"A": 4.0, "B+": 3.5, "B": 3.0, "C+": 2.5, "C": 2.0, "D+": 1.5, "D": 1.0, "F": 0.0}
GRADES = ["-", "A", "B+", "B", "C+", "C", "D+", "D", "F", "S", "U", "W", "I"]
PLAN_COLS = ["course_code", "course_name", "credits", "category", "term", "academic_year", "status", "grade",
             "day_of_week", "start_time", "end_time", "section", "building"]

_OLD_STATUS = {"เรียนแล้ว": "passed", "Passed": "passed", "กำลังเรียน": "studying", "Studying": "studying",
               "วางแผน": "planned", "Planned": "planned", "วางแผนจะเรียน": "planned"}
_OLD_DAY = {"จันทร์": "Mon", "อังคาร": "Tue", "พุธ": "Wed", "พฤหัสบดี": "Thu", "ศุกร์": "Fri", "เสาร์": "Sat",
            "อาทิตย์": "Sun", "Monday": "Mon", "Tuesday": "Tue", "Wednesday": "Wed", "Thursday": "Thu",
            "Friday": "Fri", "Saturday": "Sat", "Sunday": "Sun"}


def this_year_be():
    return datetime.now().year + 543


def data_dir() -> Path:
    """Fixed folder on this computer: Documents/StudyPlanner, wherever the app itself is run from."""
    docs = Path.home() / "Documents"
    return (docs if docs.is_dir() else Path.home()) / "StudyPlanner"


LOCAL_DB = data_dir() / "universal_study_planner.db"


def path():
    if os.environ.get("PLANNER_DB"):
        return os.environ["PLANNER_DB"]
    if ON_CLOUD:
        if "_db_file" not in st.session_state:
            st.session_state["_db_file"] = os.path.join(tempfile.gettempdir(), f"usp_{uuid.uuid4().hex}.db")
        return st.session_state["_db_file"]
    if not LOCAL_DB.exists():
        LOCAL_DB.parent.mkdir(parents=True, exist_ok=True)
        old = HERE / "study_planner_v3.db"                 # earlier versions kept the file next to the app
        if old.exists():
            shutil.copy2(old, LOCAL_DB)
    return str(LOCAL_DB)


def connect():
    conn = sqlite3.connect(path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init():
    with connect() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS profiles (student_name TEXT PRIMARY KEY, faculty TEXT, major TEXT,
                     student_year TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS study_plans (
                     plan_id INTEGER PRIMARY KEY AUTOINCREMENT, student_name TEXT, course_code TEXT, course_name TEXT,
                     credits INTEGER, category TEXT, term TEXT, academic_year TEXT, status TEXT, grade TEXT,
                     day_of_week TEXT, start_time TEXT, end_time TEXT, section TEXT, building TEXT)""")
        cols = {r[1] for r in c.execute("PRAGMA table_info(profiles)")}
        for name, ddl in (("profile_pic", "BLOB"), ("target_credits", "INTEGER DEFAULT 135"),
                          ("university", "TEXT DEFAULT ''"), ("entry_year", "INTEGER")):
            if name not in cols:
                c.execute(f"ALTER TABLE profiles ADD COLUMN {name} {ddl}")
        for old, new in _OLD_STATUS.items():
            c.execute("UPDATE study_plans SET status=? WHERE status=?", (new, old))
        for old, new in _OLD_DAY.items():
            c.execute("UPDATE study_plans SET day_of_week=? WHERE day_of_week=?", (new, old))


# ------------------------------------------------------------------ profiles
def profiles():
    with connect() as c:
        return [dict(r) for r in c.execute("SELECT * FROM profiles ORDER BY rowid")]


def add_profile(name, university, faculty, major, year, entry_year, target):
    try:
        with connect() as c:
            c.execute("""INSERT INTO profiles (student_name, university, faculty, major, student_year, entry_year,
                         target_credits) VALUES (?,?,?,?,?,?,?)""",
                      (name, university, faculty, major, str(year), int(entry_year), int(target)))
        return True
    except sqlite3.IntegrityError:
        return False


def update_profile(name, **fields):
    if not fields:
        return
    sets = ", ".join(f"{k}=?" for k in fields)
    with connect() as c:
        c.execute(f"UPDATE profiles SET {sets} WHERE student_name=?", (*fields.values(), name))


def delete_profile(name):
    with connect() as c:
        c.execute("DELETE FROM study_plans WHERE student_name=?", (name,))
        c.execute("DELETE FROM profiles WHERE student_name=?", (name,))


# ------------------------------------------------------------------ plan
def plan(name) -> pd.DataFrame:
    with connect() as c:
        df = pd.read_sql_query(f"SELECT plan_id, {', '.join(PLAN_COLS)} FROM study_plans WHERE student_name=?",
                               c, params=(name,))
    df["credits"] = pd.to_numeric(df["credits"], errors="coerce").fillna(0).astype(int)
    for col in PLAN_COLS:
        if col != "credits":
            df[col] = df[col].fillna("").astype(str).replace("-", "")
    df["grade"] = df["grade"].replace("", "-")
    year = pd.to_numeric(df["academic_year"].str.extract(r"(\d+)")[0], errors="coerce").fillna(9999)
    term = pd.to_numeric(df["term"].map({"1": 1, "2": 2, "S": 3}), errors="coerce").fillna(9)
    order = year.astype(int) * 10 + term.astype(int)
    return df.assign(_o=order).sort_values(["_o", "course_code"]).drop(columns="_o").reset_index(drop=True)


def add_courses(name, rows):
    """rows: list of dicts with PLAN_COLS keys (missing keys become empty)."""
    with connect() as c:
        c.executemany(f"INSERT INTO study_plans (student_name, {', '.join(PLAN_COLS)}) VALUES (?{', ?' * len(PLAN_COLS)})",
                      [(name, *[r.get(k, "") for k in PLAN_COLS]) for r in rows])


def save_plan(name, original: pd.DataFrame, edited: pd.DataFrame):
    """Apply a data_editor result: deleted rows, changed rows and new rows."""
    keep = set(edited["plan_id"].dropna().astype(int))
    with connect() as c:
        for pid in set(original["plan_id"].astype(int)) - keep:
            c.execute("DELETE FROM study_plans WHERE plan_id=? AND student_name=?", (pid, name))
        for row in edited.to_dict("records"):
            values = [row.get(k) if row.get(k) is not None else "" for k in PLAN_COLS]
            values[PLAN_COLS.index("credits")] = int(row.get("credits") or 0)
            pid = row.get("plan_id")
            if pid is not None and not pd.isna(pid):
                c.execute(f"UPDATE study_plans SET {', '.join(k + '=?' for k in PLAN_COLS)} "
                          "WHERE plan_id=? AND student_name=?", (*values, int(pid), name))
            elif str(row.get("course_code") or "").strip():
                c.execute(f"INSERT INTO study_plans (student_name, {', '.join(PLAN_COLS)}) "
                          f"VALUES (?{', ?' * len(PLAN_COLS)})", (name, *values))


def apply_results(name, rows):
    """Merge courses taken (from a checklist/transcript) into the plan.

    A course already in the plan is updated in place (its not-yet-passed row), so planned courses turn into
    passed ones instead of appearing twice. A retake that failed before keeps both rows. Returns (updated, added).
    """
    updated = added = 0
    with connect() as c:
        for r in rows:
            status = "passed" if r["status"] == "passed" else "studying" if r["status"] == "studying" else "passed"
            grade = r.get("grade") or "-"
            existing = c.execute("""SELECT plan_id FROM study_plans WHERE student_name=?
                                    AND REPLACE(UPPER(course_code), ' ', '')=? AND status!='passed'
                                    ORDER BY plan_id LIMIT 1""", (name, r["code"])).fetchone()
            same = c.execute("""SELECT plan_id FROM study_plans WHERE student_name=? AND REPLACE(UPPER(course_code), ' ', '')=?
                                AND academic_year=? AND term=?""",
                             (name, r["code"], r.get("academic_year") or "", r.get("term") or "")).fetchone()
            target = same or existing
            if target:
                c.execute("""UPDATE study_plans SET status=?, grade=?, academic_year=COALESCE(NULLIF(?, ''), academic_year),
                             term=COALESCE(NULLIF(?, ''), term), credits=COALESCE(NULLIF(?, 0), credits) WHERE plan_id=?""",
                          (status, grade, r.get("academic_year") or "", r.get("term") or "", int(r.get("credits") or 0),
                           target["plan_id"]))
                updated += 1
            else:
                c.execute(f"INSERT INTO study_plans (student_name, {', '.join(PLAN_COLS)}) VALUES (?{', ?' * len(PLAN_COLS)})",
                          (name, r["code"], r.get("name", ""), int(r.get("credits") or 0), r.get("category", ""),
                           r.get("term", ""), r.get("academic_year", ""), status, grade, "", "", "", "", ""))
                added += 1
    return updated, added


def set_time(plan_id, day, start, end, room):
    with connect() as c:
        c.execute("UPDATE study_plans SET day_of_week=?, start_time=?, end_time=?, building=? WHERE plan_id=?",
                  (day, start, end, room, int(plan_id)))


def apply_timetable(name, year, term, rows):
    """Put scanned class times into the plan for one term. Returns (timed, moved, added).

    A course already in this term gets the time. One planned for another term (not passed) moves to this term.
    A code not in the plan is added as "studying". A second meeting of the same course (two days a week) is a
    0-credit row so credits are not counted twice.
    """
    timed = moved = added = 0
    used = set()
    with connect() as c:
        for r in rows:
            code = str(r["code"]).replace(" ", "").upper()
            norm = "REPLACE(UPPER(course_code), ' ', '')"
            here = c.execute(f"SELECT plan_id FROM study_plans WHERE student_name=? AND {norm}=? AND academic_year=? "
                             "AND term=? ORDER BY plan_id", (name, code, year, term)).fetchall()
            free = [h["plan_id"] for h in here if h["plan_id"] not in used]
            values = (r.get("day") or "", r.get("start") or "", r.get("end") or "", r.get("room") or "")
            if free:
                pid = free[0]
                timed += 1
            elif here:                                         # another meeting of a course already timed
                cur = c.execute("SELECT * FROM study_plans WHERE plan_id=?", (here[0]["plan_id"],)).fetchone()
                pid = c.execute(f"INSERT INTO study_plans (student_name, {', '.join(PLAN_COLS)}) "
                                f"VALUES (?{', ?' * len(PLAN_COLS)})",
                                (name, cur["course_code"], cur["course_name"], 0, cur["category"], term, year,
                                 cur["status"], "-", "", "", "", "", "")).lastrowid
                timed += 1
            elif other := c.execute(f"SELECT plan_id FROM study_plans WHERE student_name=? AND {norm}=? "
                                    "AND status!='passed' ORDER BY plan_id LIMIT 1", (name, code)).fetchone():
                pid = other["plan_id"]
                c.execute("UPDATE study_plans SET academic_year=?, term=?, status='studying' WHERE plan_id=?",
                          (year, term, pid))
                moved += 1
            else:                                              # new, or a retake of a course passed/failed before
                known = c.execute(f"SELECT course_name, credits, category FROM study_plans WHERE student_name=? "
                                  f"AND {norm}=? ORDER BY plan_id DESC LIMIT 1", (name, code)).fetchone()
                pid = c.execute(f"INSERT INTO study_plans (student_name, {', '.join(PLAN_COLS)}) "
                                f"VALUES (?{', ?' * len(PLAN_COLS)})",
                                (name, code, r.get("name") or (known["course_name"] if known else code),
                                 int(r.get("credits") or (known["credits"] if known else 3)),
                                 known["category"] if known else "", term, year,
                                 "studying", "-", "", "", "", "", "")).lastrowid
                added += 1
            used.add(pid)
            c.execute("UPDATE study_plans SET day_of_week=?, start_time=?, end_time=?, building=? WHERE plan_id=?",
                      (*values, pid))
    return timed, moved, added


# ------------------------------------------------------------------ stats
def gpax(df):
    g = df[(df["status"] == "passed") & df["grade"].isin(list(GRADE_POINTS))]
    cr = g["credits"].sum()
    return (float((g["grade"].map(GRADE_POINTS) * g["credits"]).sum() / cr) if cr else 0.0), int(cr)


def to_min(v):
    try:
        h, m = str(v).replace(".", ":").split(":")[:2]
        return int(h) * 60 + int(m)
    except ValueError:
        return None


def clashes(rows):
    out = []
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            sa, ea, sb, eb = to_min(a["start_time"]), to_min(a["end_time"]), to_min(b["start_time"]), to_min(b["end_time"])
            if a["day_of_week"] == b["day_of_week"] and None not in (sa, ea, sb, eb) and sa < eb and sb < ea:
                out.append((a, b))
    return out


# ------------------------------------------------------------------ files
def export_profile(name) -> str:
    with connect() as c:
        prof = dict(c.execute("SELECT * FROM profiles WHERE student_name=?", (name,)).fetchone())
        rows = [dict(r) for r in c.execute(f"SELECT {', '.join(PLAN_COLS)} FROM study_plans WHERE student_name=? "
                                           "ORDER BY plan_id", (name,))]
    if prof.get("profile_pic"):
        prof["profile_pic"] = base64.b64encode(prof["profile_pic"]).decode()
    return json.dumps({"app": "universal-study-planner", "version": 2, "profile": prof, "plan": rows},
                      ensure_ascii=False, indent=1)


def import_profile(raw: bytes) -> str:
    data = json.loads(raw.decode("utf-8"))
    if data.get("app") != "universal-study-planner":
        raise ValueError("not a Universal Study Planner file")
    p = data["profile"]
    pic = base64.b64decode(p["profile_pic"]) if p.get("profile_pic") else None
    try:
        with connect() as c:
            c.execute("""INSERT INTO profiles (student_name, university, faculty, major, student_year, entry_year,
                         target_credits, profile_pic) VALUES (?,?,?,?,?,?,?,?)""",
                      (p["student_name"], p.get("university") or "", p.get("faculty") or "", p.get("major") or "",
                       p.get("student_year") or "", p.get("entry_year"), int(p.get("target_credits") or 135), pic))
            c.executemany(f"INSERT INTO study_plans (student_name, {', '.join(PLAN_COLS)}) "
                          f"VALUES (?{', ?' * len(PLAN_COLS)})",
                          [(p["student_name"], *[r.get(k) for k in PLAN_COLS]) for r in data["plan"]])
    except sqlite3.IntegrityError:
        raise ValueError(f"'{p['student_name']}' already exists") from None
    init()                                     # converts old status/day labels from version-1 files
    return p["student_name"]
