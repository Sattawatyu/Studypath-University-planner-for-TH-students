"""Turn a timetable picture (screenshot of the registration result, a weekly grid, a photo) or pasted text into rows
``{code, name, day, start, end, room}``.

Free mode runs OCR on this machine (RapidOCR, pip-installable, no key) and matches boxes by position: a course code
takes the time, day and room on the same row (list layouts) or, in a weekly grid, the day of the column it sits in.
RapidOCR reads Latin letters and digits well but not Thai, so Thai day names in a picture need the AI mode
(:func:`planner.ai_import.extract_timetable`) or a quick fix in the preview table.
"""
import io
import re

from .db import DAYS

CODE = re.compile(r"\b([A-Z]{2,4}) ?(\d{3})\b")
TIME = re.compile(r"(\d{1,2})[:.](\d{2}) ?[-–~ถึง]+ ?(\d{1,2})[:.](\d{2})")
ROOM = re.compile(r"\b([A-Z]{1,3}\d?-? ?\d{2,4}[A-Z]?)\b")
DAY_ALIASES = {
    "Mon": ["mon", "monday", "mo", "จ", "จ.", "จันทร์", "วันจันทร์"],
    "Tue": ["tue", "tues", "tuesday", "tu", "อ", "อ.", "อังคาร", "วันอังคาร"],
    "Wed": ["wed", "wednesday", "we", "พ", "พ.", "พุธ", "วันพุธ"],
    "Thu": ["thu", "thur", "thurs", "thursday", "th", "พฤ", "พฤ.", "พฤหัส", "พฤหัสบดี", "วันพฤหัสบดี"],
    "Fri": ["fri", "friday", "fr", "ศ", "ศ.", "ศุกร์", "วันศุกร์"],
    "Sat": ["sat", "saturday", "sa", "ส", "ส.", "เสาร์", "วันเสาร์"],
    "Sun": ["sun", "sunday", "su", "อา", "อา.", "อาทิตย์", "วันอาทิตย์"],
}
_ALIAS = {a: d for d, names in DAY_ALIASES.items() for a in names}
_DAY_WORD = re.compile(r"(?<![A-Za-z฀-๿])(" + "|".join(sorted((re.escape(a) for a in _ALIAS), key=len, reverse=True))
                       + r")(?![A-Za-z฀-๿])", re.I)


def day_of(token: str):
    """'Mon', 'monday', 'จ.', 'วันพุธ' -> 'Mon' / 'Wed'; None if it is not a day."""
    return _ALIAS.get(token.strip().lower().rstrip(":"))


def _time(m):
    return f"{int(m[1]):02d}:{m[2]}", f"{int(m[3]):02d}:{m[4]}"


def _room(text, code):
    for r in ROOM.findall(text):
        if r.replace(" ", "") != code and not re.fullmatch(r"[A-Z]{2,4} ?\d{3}", r):
            return r.replace(" ", "")
    return ""


def from_text(text: str) -> list[dict]:
    """Pasted text: every line with a course code plus a time range (the day may be on the same line)."""
    rows, last_day = [], None
    for line in text.splitlines():
        line = re.sub(r"\s+", " ", line).strip()
        if not line:
            continue
        days = [day_of(m) for m in _DAY_WORD.findall(line)]
        if days and not CODE.search(line):                     # a heading such as "วันจันทร์"
            last_day = days[0]
        code, t = CODE.search(line), TIME.search(line)
        if code and t:
            start, end = _time(t)
            name = line[code.end():(t.start())].strip(" -|,")
            name = _DAY_WORD.sub("", name).strip(" -|,")
            rows.append({"code": code[1] + code[2], "name": re.sub(r"\b\d{1,2}\b", "", name).strip(" -|,"),
                         "day": days[0] if days else (last_day or ""), "start": start, "end": end,
                         "room": _room(line[t.end():], code[1] + code[2])})
    return rows


def _ocr_boxes(image: bytes):
    """[(text, x0, y0, x1, y1)] from RapidOCR."""
    from rapidocr_onnxruntime import RapidOCR  # imported lazily: ~20 MB of models
    global _ENGINE
    try:
        engine = _ENGINE
    except NameError:
        engine = _ENGINE = RapidOCR()
    result, _ = engine(image)
    boxes = []
    for pts, text, _score in result or []:
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        boxes.append((text.strip(), min(xs), min(ys), max(xs), max(ys)))
    return boxes


def from_boxes(boxes) -> list[dict]:
    """Match OCR boxes by position. Works for list layouts (one course per row) and weekly grids (one day per column)."""
    def cy(b): return (b[2] + b[4]) / 2
    def cx(b): return (b[1] + b[3]) / 2
    def same_row(a, b): return abs(cy(a) - cy(b)) < max(a[4] - a[2], b[4] - b[2]) * 0.8

    headers = [(day_of(b[0]), b) for b in boxes if day_of(b[0])]
    codes = [b for b in boxes if CODE.fullmatch(b[0].replace(" ", "")) or CODE.match(b[0])]
    times = [b for b in boxes if TIME.search(b[0])]
    rooms = [b for b in boxes if ROOM.fullmatch(b[0].replace(" ", "")) and not CODE.fullmatch(b[0].replace(" ", ""))]
    # list layout when day words sit on the same row as course codes; otherwise a grid with day headers on top
    row_days = [h for h in headers if any(same_row(h[1], c) for c in codes)]
    grid = headers and not row_days
    def column_day(x):
        """Fit x = a + b * day_index through the headers OCR could read, so a misread header still counts."""
        pts = [(DAYS.index(d), cx(h)) for d, h in headers]
        if len({i for i, _ in pts}) < 2:
            return min(headers, key=lambda h: abs(cx(h[1]) - x))[0]
        n = len(pts); mi = sum(i for i, _ in pts) / n; mx = sum(v for _, v in pts) / n
        slope = sum((i - mi) * (v - mx) for i, v in pts) / sum((i - mi) ** 2 for i, _ in pts)
        idx = round(mi + (x - mx) / slope) if slope else pts[0][0]
        return DAYS[min(max(idx, 0), len(DAYS) - 1)]

    rows = []
    for c in codes:
        m = CODE.search(c[0].replace(" ", "")) or CODE.search(c[0])
        code = m[1] + m[2]
        if grid:                                                # nearest things below in the same column
            col = [b for b in times + rooms if abs(cx(b) - cx(c)) < (c[3] - c[1]) * 1.6 and 0 <= cy(b) - cy(c) < 120]
            t = min((b for b in col if b in times), key=lambda b: cy(b) - cy(c), default=None)
            r = min((b for b in col if b in rooms), key=lambda b: cy(b) - cy(c), default=None)
            day = column_day(cx(c))
            name = ""
        else:                                                   # same row, to the right
            row = [b for b in boxes if same_row(b, c) and b[1] >= c[1] - 2 and b is not c]
            t = next((b for b in sorted(row, key=lambda b: b[1]) if TIME.search(b[0])), None)
            r = next((b for b in sorted(row, key=lambda b: b[1]) if b in rooms), None)
            day = next((day_of(b[0]) for b in row if day_of(b[0])), "") or ""
            name = next((b[0] for b in sorted(row, key=lambda b: b[1])
                         if re.search(r"[A-Za-z฀-๿]{4}", b[0]) and not TIME.search(b[0])
                         and not day_of(b[0]) and b not in rooms), "")
        if t is None:
            continue
        start, end = _time(TIME.search(t[0]))
        rows.append({"code": code, "name": name, "day": day or "", "start": start, "end": end,
                     "room": r[0].replace(" ", "") if r else ""})
    return rows


def scan_image(image: bytes) -> list[dict]:
    return from_boxes(_ocr_boxes(image))


def image_bytes(upload: bytes, mime: str) -> bytes:
    """PDFs: first page as PNG (needs pypdf with images or pdf text); images pass through."""
    if mime != "application/pdf":
        return upload
    from pypdf import PdfReader
    page = PdfReader(io.BytesIO(upload)).pages[0]
    imgs = list(page.images)
    if imgs:
        return imgs[0].data
    raise ValueError("PDF has no picture; paste its text instead")


__all__ = ["DAYS", "day_of", "from_text", "from_boxes", "scan_image", "image_bytes"]


def merge_rows(*lists: list[dict]) -> list[dict]:
    """Join results from several pictures; the same class (code, day, start) seen twice is kept once,
    filling in a name or room the first copy was missing."""
    out: dict[tuple, dict] = {}
    for rows in lists:
        for r in rows:
            k = (r.get("code", "").upper(), r.get("day", ""), r.get("start", ""))
            if k not in out:
                out[k] = dict(r)
            else:
                for f in ("name", "end", "room"):
                    if not out[k].get(f) and r.get(f):
                        out[k][f] = r[f]
    # a class whose day one picture missed but another picture read: keep the one with the day
    dated = {(c, st): r for (c, d, st), r in out.items() if d}
    for (c, d, st), r in out.items():
        if not d and (c, st) in dated:                 # hand its name / room to the dated copy
            for f in ("name", "end", "room"):
                if not dated[(c, st)].get(f) and r.get(f):
                    dated[(c, st)][f] = r[f]
    return [r for (c, d, st), r in out.items() if d or (c, st) not in dated]
