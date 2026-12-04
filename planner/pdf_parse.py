"""Read curriculum and grade PDFs without AI: pull the text out with pypdf, then match common Thai university layouts.

Free, offline and unlimited, but less flexible than the AI reader: it finds course codes such as ``CS101`` / ``CS 101``,
credits written as ``3 (3-0-6)`` or as the first number after the name in a study-plan table, and grades at the end of a
row. Returns the same shapes as :mod:`planner.ai_import`, so the page can show either result the same way.
"""
import io
import re

CODE = r"([A-Z]{2,4}) ?(\d{3})"
CREDIT_UNITS = re.compile(r"(\d{1,2}) ?\( ?\d+ ?- ?\d+ ?- ?\d+ ?\)")
THAI = re.compile(r"[฀-๿]")
GRADE = r"(A|B\+|B|C\+|C|D\+|D|F|S|U|W|I|P)"
STUDYING = ("อยู่ระหว่างเรียน", "กำลังเรียน", "IP", "In progress", "Studying")
TERM_WORDS = [(re.compile(r"(First Semester|ภาคการศึกษาที่ ?1|ภาคเรียนที่ ?1|เทอม ?1)", re.I), "1"),
              (re.compile(r"(Second Semester|ภาคการศึกษาที่ ?2|ภาคเรียนที่ ?2|เทอม ?2)", re.I), "2"),
              (re.compile(r"(Summer|ภาคฤดูร้อน|ซัมเมอร์)", re.I), "S")]
YEAR_WORDS = re.compile(r"(?:ชั้นปีที่|ปีที่|Year) ?([1-8])\b", re.I)
GROUP_WORDS = re.compile(r"^(?:\d+(?:\.\d+)*\.? ?)?((?:หมวด|กลุ่ม)[^\d(]{3,60})")


def pdf_text(pdf: bytes) -> str:
    from pypdf import PdfReader
    return "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf)).pages)


def _lines(text):
    lines = [re.sub(r"[ \t ]+", " ", ln).strip() for ln in text.replace("\r", "").splitlines()]
    return [ln for ln in lines if ln]


def _small_numbers(s):
    """'3 3 3 3' -> [3, 3, 3, 3]; None if any token is not a plausible credit count."""
    nums = s.split()
    if not nums or any(not n.isdigit() or int(n) > 12 for n in nums):
        return None
    return [int(n) for n in nums]


def parse_curriculum(pdf: bytes = b"", text: str = "", prefixes: str = "") -> dict:
    """Courses in a curriculum PDF. `prefixes` like "CS, GE" keeps only codes starting with those letters."""
    lines = _lines(text or pdf_text(pdf))
    found, order = {}, []
    year = term = group = None

    def add(code, **kw):
        if code not in found:
            found[code] = {"code": code, "name": "", "name_th": "", "credits": 0, "category": "", "prerequisite": "",
                           "year": 0, "term": ""}
            order.append(code)
        d = found[code]
        for k, v in kw.items():
            if v and not d.get(k):
                d[k] = v

    i = 0
    while i < len(lines):
        ln = lines[i]
        if (g := GROUP_WORDS.match(ln)) and not CREDIT_UNITS.search(ln):
            group = g[1].strip(" :")
        if (y := YEAR_WORDS.search(ln)) and len(ln) < 60:
            year, term = int(y[1]), None
        for pat, t in TERM_WORDS:
            if pat.search(ln) and len(ln) < 60:
                term = t
        m = CREDIT_UNITS.search(ln)
        if m and THAI.search(ln):                                    # "คพ. 310 ชื่อไทย 3 (3-0-6)" + "CS 310 English"
            th = re.sub(r"^[฀-๿]{1,4}\.? ?\d{3} ?", "", ln[:m.start()]).strip()
            for nxt in lines[i + 1:i + 3]:
                if mc := re.match(CODE + r" (.+)", nxt):
                    add(mc[1] + mc[2], name=mc[3].strip(), name_th=th, credits=int(m[1]), category=group or "")
                    break
        elif m and (mc := re.match(CODE + r" (.+)", ln)):            # "CS310 Programming I 3 (3-0-6)"
            add(mc[1] + mc[2], name=mc[3][:mc[3].find(m[0])].strip() if m[0] in mc[3] else mc[3].strip(),
                credits=int(m[1]), category=group or "")
        elif mt := re.match(CODE + r" ([A-Za-z฀-๿].*)$", ln):   # study-plan table row
            name, rest = mt[3], ""
            tail = re.search(r"((?: ?\d{1,2})+)$", name)
            if tail and _small_numbers(tail[1]):
                name, rest = name[:tail.start()].strip(), tail[1]
            else:                                                    # name wrapped onto the next lines
                for j in (1, 2):
                    if i + j < len(lines) and _small_numbers(lines[i + j]):
                        name = " ".join([name] + lines[i + 1:i + j]).strip()
                        rest = lines[i + j]
                        break
            nums = _small_numbers(rest)
            if nums:
                add(mt[1] + mt[2], name=name, credits=nums[0], year=year or 0, term=term or "")
                d = found[mt[1] + mt[2]]
                if year and not d["year"]:
                    d["year"], d["term"] = year, term or ""
        i += 1
    keep = [p.strip().upper() for p in re.split(r"[,\s]+", prefixes) if p.strip()]
    courses = [found[c] for c in order if not keep or any(c.startswith(p) for p in keep)]
    total = 0
    if t := re.search(r"(?:ไม่น้อยกว่า|รวมตลอดหลักสูตร)[^\d]{0,30}(\d{3}) ?หน่วยกิต", "\n".join(lines)):
        total = int(t[1])
    return {"program": "", "total_credits": total, "found": bool(courses), "courses": courses,
            "note": "อ่านจากข้อความใน PDF โดยไม่ใช้ AI / read from the PDF text without AI"}


def parse_grades(pdf: bytes = b"", text: str = "") -> dict:
    """Courses with grades from a checklist/transcript: rows like '1/2567 CS101 Name 3 A'."""
    lines = _lines(text or pdf_text(pdf))
    courses, sem = [], ("", "")
    studying = "|".join(re.escape(s) for s in STUDYING)
    row = re.compile(r"^(?:(?P<t>[12S])/(?P<y>25\d\d) )?" + CODE + r" (?P<name>.+?) (?P<cr>\d{1,2}) (?P<g>" + GRADE[1:-1]
                     + "|" + studying + r")$")
    for ln in lines:
        if s := re.search(r"(?:ภาค(?:การศึกษา|เรียน)ที่ ?|Semester ?)([12])[^\d]{0,12}(25\d\d)", ln):
            sem = (s[1], s[2])
        elif s := re.match(r"^([12S])/(25\d\d)$", ln):
            sem = (s[1], s[2])
        if not (m := row.match(ln)):
            continue
        grade = m["g"] if m["g"] not in STUDYING else ""
        courses.append({"code": m[3] + m[4], "name": m["name"].strip(), "credits": int(m["cr"]), "grade": grade,
                        "academic_year": m["y"] or sem[1], "term": m["t"] or sem[0], "category": "",
                        "status": "studying" if not grade else "failed" if grade in ("F", "U", "W") else "passed"})
    gp = re.search(r"GPA ?X?[ :]*([0-4]\.\d\d)", "\n".join(lines))
    return {"found": bool(courses), "courses": courses, "gpax": float(gp[1]) if gp else 0.0,
            "note": "อ่านจากข้อความใน PDF โดยไม่ใช้ AI / read from the PDF text without AI"}
