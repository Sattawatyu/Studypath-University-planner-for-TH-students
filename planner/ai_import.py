"""Read a curriculum PDF with Gemini and return the courses of one faculty/major as structured data.

The PDF is sent to the Gemini API (free tier works). Small files go inline; bigger ones go through the
Files API first. The model is asked for JSON that follows a fixed schema, so the result can be shown in a
table and added to the plan without any text parsing.
"""
import base64
import json
import time
import urllib.error
import urllib.request

API = "https://generativelanguage.googleapis.com"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
FALLBACK_MODEL = "gemini-3.1-flash-lite"     # used when the default model is overloaded (503)
INLINE_LIMIT = 15 * 1024 * 1024          # request bodies are capped at 20 MB; base64 adds a third

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "program": {"type": "STRING", "description": "Full name of the program/major as written in the PDF"},
        "total_credits": {"type": "INTEGER", "description": "Total credits required to graduate, 0 if not stated"},
        "found": {"type": "BOOLEAN", "description": "false if the PDF does not contain this faculty/major"},
        "note": {"type": "STRING", "description": "Short note for the student, e.g. which plan/track was used"},
        "courses": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "code": {"type": "STRING"},
                    "name": {"type": "STRING", "description": "Course name, in the language the student asked for"},
                    "credits": {"type": "INTEGER"},
                    "category": {"type": "STRING", "description": "Curriculum group, e.g. General Education, Core, Major required, Major elective, Free elective"},
                    "prerequisite": {"type": "STRING", "description": "Prerequisite course codes, empty if none"},
                    "year": {"type": "INTEGER", "description": "Year in the recommended study plan (1-4), 0 if not in the plan"},
                    "term": {"type": "STRING", "description": "Term in the recommended study plan: 1, 2, S (summer) or empty"},
                },
                "required": ["code", "name", "credits", "category", "year", "term"],
            },
        },
    },
    "required": ["program", "found", "courses"],
}


class ImportError_(Exception):
    """A readable message for the student."""


def _request(url, body=None, headers=None, method="POST", timeout=300):
    req = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.headers, resp.read()
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", "replace")
        try:
            detail = json.loads(detail)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            pass
        if err.code in (401, 403) or "API key not valid" in detail:
            raise ImportError_("API key ไม่ถูกต้อง / The API key was rejected.") from None
        if err.code == 429:
            raise ImportError_("ใช้โควตาฟรีหมดชั่วคราว รอ 1 นาทีแล้วลองใหม่ / Free-tier limit reached, try again in a minute.") from None
        if err.code >= 500:
            raise _Busy(f"Gemini error {err.code}") from None
        raise ImportError_(f"Gemini error {err.code}: {str(detail)[:300]}") from None
    except (urllib.error.URLError, TimeoutError) as err:
        raise ImportError_(f"ติดต่อ Gemini ไม่ได้ / Could not reach Gemini: {err}") from None


class _Busy(ImportError_):
    """Gemini said the model is overloaded (5xx); worth retrying or trying another model."""


def _generate(model: str, body: dict, key: str) -> bytes:
    """generateContent with a short retry on 'busy' errors, then one try on FALLBACK_MODEL."""
    models = [model] + ([FALLBACK_MODEL] if model != FALLBACK_MODEL else [])
    for i, m in enumerate(models):
        for wait in (0, 4, 10):
            time.sleep(wait)
            try:
                _, raw = _request(f"{API}/v1beta/models/{m}:generateContent", json.dumps(body).encode(),
                                  {"x-goog-api-key": key, "Content-Type": "application/json"})
                return raw
            except _Busy:
                if i == len(models) - 1 and wait == 10:
                    raise ImportError_("Gemini มีคนใช้เยอะชั่วคราว ลองใหม่อีกครั้งในอีกสักครู่ / "
                                       "Gemini is busy right now, please try again in a moment.") from None


def _upload(pdf: bytes, key: str) -> dict:
    """Files API resumable upload for PDFs too big to send inline. Returns a file_data part."""
    headers, _ = _request(f"{API}/upload/v1beta/files", json.dumps({"file": {"display_name": "curriculum.pdf"}}).encode(),
                          {"x-goog-api-key": key, "X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
                           "X-Goog-Upload-Header-Content-Length": str(len(pdf)),
                           "X-Goog-Upload-Header-Content-Type": "application/pdf", "Content-Type": "application/json"})
    upload_url = headers["X-Goog-Upload-URL"]
    _, raw = _request(upload_url, pdf, {"X-Goog-Upload-Offset": "0", "X-Goog-Upload-Command": "upload, finalize",
                                        "Content-Length": str(len(pdf))})
    f = json.loads(raw)["file"]
    for _ in range(60):                                       # wait until the PDF is processed
        if f.get("state") in (None, "ACTIVE"):
            break
        time.sleep(2)
        _, raw = _request(f"{API}/v1beta/{f['name']}", headers={"x-goog-api-key": key}, method="GET")
        f = json.loads(raw)
    return {"file_data": {"mime_type": "application/pdf", "file_uri": f["uri"]}}


def extract_courses(pdf: bytes, faculty: str, major: str, key: str, lang="th", model=None) -> dict:
    """Ask Gemini for every course of `major` (in `faculty`) listed in the PDF."""
    if not key:
        raise ImportError_("ยังไม่มี Gemini API key / No Gemini API key.")
    if not pdf.startswith(b"%PDF"):
        raise ImportError_("ไฟล์นี้ไม่ใช่ PDF / This file is not a PDF.")
    part = ({"inline_data": {"mime_type": "application/pdf", "data": base64.b64encode(pdf).decode()}}
            if len(pdf) <= INLINE_LIMIT else _upload(pdf, key))
    language = "Thai" if lang == "th" else "English"
    prompt = (
        f"This PDF is a university curriculum document. The student studies in faculty: '{faculty or '-'}', "
        f"major/program: '{major}'.\n"
        "List EVERY course of that major's curriculum: general education, core, major required, major elective "
        "(list each elective course that is offered), and free electives if specific courses are listed. "
        "Use the recommended study plan (แผนการศึกษา) of the normal track to fill year and term; "
        "if a course is not in the plan use year 0 and empty term. Courses that appear in several groups: list once. "
        "Copy course codes exactly as printed (keep spaces out, e.g. CS101). "
        f"Write course names in {language} when the PDF has them in that language, otherwise as printed. "
        "Write category names in " + language + ". "
        "If the PDF has no curriculum for this major, return found=false and an empty course list. "
        "Do not invent courses that are not in the PDF."
    )
    body = {
        "contents": [{"role": "user", "parts": [part, {"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": SCHEMA, "temperature": 0.1},
    }
    raw = _generate(model or DEFAULT_MODEL, body, key)
    data = json.loads(raw)
    try:
        text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        result = json.loads(text)
    except (KeyError, IndexError, ValueError):
        reason = (data.get("candidates") or [{}])[0].get("finishReason") or data.get("promptFeedback", {})
        raise ImportError_(f"อ่านผลจาก AI ไม่ได้ / Could not read the AI answer ({reason}). ลองใหม่อีกครั้ง") from None
    seen, courses = set(), []
    for c in result.get("courses", []):
        code = str(c.get("code", "")).replace(" ", "").upper()
        if not code or code in seen:
            continue
        seen.add(code)
        courses.append({"code": code, "name": str(c.get("name", "")).strip(), "credits": int(c.get("credits") or 3),
                        "category": str(c.get("category", "")).strip(), "prerequisite": str(c.get("prerequisite") or "").strip(),
                        "year": int(c.get("year") or 0), "term": str(c.get("term") or "").strip().upper()[:1]})
    result["courses"] = courses
    return result


GRADES_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "found": {"type": "BOOLEAN", "description": "false if the document has no course results"},
        "note": {"type": "STRING", "description": "Short note, e.g. GPAX printed on the document"},
        "gpax": {"type": "NUMBER", "description": "Cumulative GPA printed on the document, 0 if none"},
        "courses": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "code": {"type": "STRING"},
                    "name": {"type": "STRING"},
                    "credits": {"type": "INTEGER"},
                    "grade": {"type": "STRING", "description": "Letter grade as printed (A, B+, ..., F, S, U, W, I); empty if not graded yet"},
                    "academic_year": {"type": "STRING", "description": "Buddhist-era academic year, e.g. 2567; empty if unknown"},
                    "term": {"type": "STRING", "description": "1, 2 or S (summer); empty if unknown"},
                    "category": {"type": "STRING", "description": "Curriculum group if shown, else empty"},
                    "status": {"type": "STRING", "enum": ["passed", "studying", "failed"],
                               "description": "passed = has a passing grade, studying = registered but no grade yet, failed = F/U/W"},
                },
                "required": ["code", "name", "credits", "grade", "status"],
            },
        },
    },
    "required": ["found", "courses"],
}


def extract_grades(key: str, pdf: bytes = None, text: str = "", lang="th", model=None) -> dict:
    """Courses already taken (with grades) from a graduation checklist / transcript, as a PDF or pasted text."""
    if not key:
        raise ImportError_("ยังไม่มี Gemini API key / No Gemini API key.")
    parts = []
    if pdf:
        if not pdf.startswith(b"%PDF"):
            raise ImportError_("ไฟล์นี้ไม่ใช่ PDF / This file is not a PDF.")
        parts.append({"inline_data": {"mime_type": "application/pdf", "data": base64.b64encode(pdf).decode()}}
                     if len(pdf) <= INLINE_LIMIT else _upload(pdf, key))
    if text.strip():
        parts.append({"text": "Document text pasted by the student:\n" + text.strip()[:200000]})
    if not parts:
        raise ImportError_("ยังไม่ได้ใส่ไฟล์หรือข้อความ / Nothing to read.")
    language = "Thai" if lang == "th" else "English"
    parts.append({"text": (
        "This is a student's own graduation checklist or transcript from their university. "
        "List every course the student has registered for, with the letter grade exactly as printed and the "
        "academic year (Buddhist era) and term it was taken. Courses that are only listed as required but were "
        "never registered must NOT be included. Courses registered this term without a grade: status studying, "
        "grade empty. Copy course codes without spaces. "
        f"Write course names in {language} when available, otherwise as printed. Do not invent anything.")})
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseMimeType": "application/json", "responseSchema": GRADES_SCHEMA,
                                 "temperature": 0.1}}
    raw = _generate(model or DEFAULT_MODEL, body, key)
    data = json.loads(raw)
    try:
        result = json.loads("".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"]))
    except (KeyError, IndexError, ValueError):
        raise ImportError_("อ่านผลจาก AI ไม่ได้ ลองใหม่อีกครั้ง / Could not read the AI answer, try again.") from None
    rows = []
    for c in result.get("courses", []):
        code = str(c.get("code", "")).replace(" ", "").upper()
        if not code:
            continue
        grade = str(c.get("grade") or "").strip().upper()
        status = c.get("status") if c.get("status") in ("passed", "studying", "failed") else "passed"
        rows.append({"code": code, "name": str(c.get("name", "")).strip(), "credits": int(c.get("credits") or 0),
                     "grade": grade or "-", "academic_year": str(c.get("academic_year") or "").strip(),
                     "term": str(c.get("term") or "").strip().upper()[:1], "category": str(c.get("category") or "").strip(),
                     "status": status})
    result["courses"] = rows
    return result


TIMETABLE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "classes": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "code": {"type": "STRING", "description": "Course code without spaces, e.g. CS310"},
                    "name": {"type": "STRING"},
                    "day": {"type": "STRING", "enum": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]},
                    "start": {"type": "STRING", "description": "24-hour HH:MM"},
                    "end": {"type": "STRING", "description": "24-hour HH:MM"},
                    "room": {"type": "STRING", "description": "Room/building, empty if none"},
                },
                "required": ["code", "day", "start", "end"],
            },
        },
    },
    "required": ["classes"],
}


def extract_timetable(image: bytes, mime: str, key: str, model=None) -> list[dict]:
    """Read a timetable picture (registration screenshot, weekly grid, photo) or PDF into class rows."""
    if not key:
        raise ImportError_("ยังไม่มี Gemini API key / No Gemini API key.")
    if len(image) > 15 * 1024 * 1024:
        raise ImportError_("ไฟล์ใหญ่เกิน 15 MB / File is larger than 15 MB.")
    body = {"contents": [{"role": "user", "parts": [
        {"inline_data": {"mime_type": mime, "data": base64.b64encode(image).decode()}},
        {"text": "This is a university student's class timetable (Thai or English). List every class meeting: "
                 "course code, course name if shown, day of week, start and end time (24-hour HH:MM) and room. "
                 "A course that meets on two days is two items. Thai days: จ/จันทร์=Mon, อ/อังคาร=Tue, พ/พุธ=Wed, "
                 "พฤ/พฤหัสบดี=Thu, ศ/ศุกร์=Fri, ส/เสาร์=Sat, อา/อาทิตย์=Sun. Do not invent classes."}]}],
        "generationConfig": {"responseMimeType": "application/json", "responseSchema": TIMETABLE_SCHEMA,
                             "temperature": 0.1}}
    raw = _generate(model or DEFAULT_MODEL, body, key)
    try:
        text = json.loads(raw)["candidates"][0]["content"]["parts"][0]["text"]
        rows = json.loads(text)["classes"]
    except (KeyError, IndexError, ValueError):
        raise ImportError_("AI ตอบกลับมาในรูปแบบที่อ่านไม่ได้ ลองใหม่อีกครั้ง / Unreadable AI reply, try again.") from None
    for r in rows:
        r["code"] = r["code"].replace(" ", "").upper()
        r.setdefault("name", ""); r.setdefault("room", "")
    return rows
