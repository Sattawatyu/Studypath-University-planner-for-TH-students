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
        raise ImportError_(f"Gemini error {err.code}: {str(detail)[:300]}") from None
    except (urllib.error.URLError, TimeoutError) as err:
        raise ImportError_(f"ติดต่อ Gemini ไม่ได้ / Could not reach Gemini: {err}") from None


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
    model = model or DEFAULT_MODEL
    _, raw = _request(f"{API}/v1beta/models/{model}:generateContent", json.dumps(body).encode(),
                      {"x-goog-api-key": key, "Content-Type": "application/json"})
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
