from pathlib import Path

import pytest

from planner import db
from planner.timetable_scan import day_of, from_boxes, from_text

DATA = Path(__file__).parent / "data"


def test_day_aliases():
    assert [day_of(x) for x in ["Mon", "monday", "จ.", "วันพุธ", "พฤ", "อา", "xyz"]] == \
        ["Mon", "Mon", "Mon", "Wed", "Thu", "Sun", None]


def test_pasted_text_with_thai_days_and_dot_times():
    rows = from_text("วันจันทร์\nCS310 Computer Programming I 09:00-12:00 A5-401\n"
                     "CS320 Computer Organization พ. 13.00 - 16.00 ห้อง A6-302")
    assert [(r["code"], r["day"], r["start"], r["end"], r["room"]) for r in rows] == [
        ("CS310", "Mon", "09:00", "12:00", "A5-401"), ("CS320", "Wed", "13:00", "16:00", "A6-302")]


def test_grid_boxes_infer_misread_header_column():
    # day headers at x=100,300,500,700 ("Fri" at 900 was misread), one course under each column
    heads = [(d, x - 20, 10, x + 20, 30) for d, x in zip(["Mon", "Tue", "Wed", "Thu"], [100, 300, 500, 700])]
    heads.append(("!!", 880, 10, 920, 30))
    cells = []
    for i, x in enumerate([100, 300, 500, 700, 900]):
        cells += [(f"CS{310 + i}", x - 25, 60, x + 25, 80), ("09:00-12:00", x - 40, 85, x + 40, 105),
                  (f"A5-40{i}", x - 25, 110, x + 25, 130)]
    rows = from_boxes(heads + cells)
    assert [(r["code"], r["day"], r["room"]) for r in rows] == [
        ("CS310", "Mon", "A5-400"), ("CS311", "Tue", "A5-401"), ("CS312", "Wed", "A5-402"),
        ("CS313", "Thu", "A5-403"), ("CS314", "Fri", "A5-404")]


@pytest.mark.parametrize("name", ["tt_list", "tt_grid"])
def test_ocr_on_real_pictures(name):
    pytest.importorskip("rapidocr_onnxruntime")
    from planner.timetable_scan import scan_image
    rows = {r["code"]: r for r in scan_image((DATA / f"{name}.png").read_bytes())}
    assert set(rows) == {"CS310", "CS320", "GE104", "EN102", "CS250"}
    assert (rows["CS310"]["day"], rows["CS310"]["start"], rows["CS310"]["room"]) == ("Mon", "09:00", "A5-401")
    assert rows["GE104"]["start"] == "09:30" and rows["CS250"]["room"] == "A5-402"


def test_apply_timetable_sets_moves_adds_and_second_meeting():
    db.add_profile("Mali", "", "", "", 1, 2568, 130)
    db.add_courses("Mali", [
        {"course_code": "CS310", "course_name": "Prog", "credits": 3, "academic_year": "2568", "term": "2", "status": "studying"},
        {"course_code": "CS320", "course_name": "Arch", "credits": 3, "academic_year": "2569", "term": "1", "status": "planned"}])
    rows = [{"code": "CS310", "day": "Mon", "start": "09:00", "end": "12:00", "room": "A5-401"},
            {"code": "CS310", "day": "Wed", "start": "09:00", "end": "10:30", "room": "A5-401"},
            {"code": "CS320", "day": "Tue", "start": "13:00", "end": "16:00", "room": ""},
            {"code": "EN102", "name": "Social English", "day": "Thu", "start": "13:00", "end": "16:00", "room": ""}]
    assert db.apply_timetable("Mali", "2568", "2", rows) == (2, 1, 1)
    df = db.plan("Mali")
    term = df[(df["academic_year"] == "2568") & (df["term"] == "2")]
    assert sorted(term["course_code"]) == ["CS310", "CS310", "CS320", "EN102"]
    assert term["credits"].sum() == 9                      # the second CS310 meeting adds 0 credits
    assert set(term["day_of_week"]) == {"Mon", "Wed", "Tue", "Thu"}


def test_merge_rows_drops_duplicates_and_fills_gaps():
    from planner.timetable_scan import merge_rows
    a = [{"code": "CS310", "name": "", "day": "Mon", "start": "09:00", "end": "12:00", "room": ""},
         {"code": "EN102", "name": "English", "day": "", "start": "13:00", "end": "16:00", "room": "B1"}]
    b = [{"code": "cs310", "name": "Programming", "day": "Mon", "start": "09:00", "end": "12:00", "room": "A5-401"},
         {"code": "EN102", "name": "English", "day": "Thu", "start": "13:00", "end": "16:00", "room": "B1"},
         {"code": "GE104", "name": "Aesthetics", "day": "Tue", "start": "09:30", "end": "12:30", "room": ""}]
    rows = merge_rows(a, b)
    assert sorted((r["code"].upper(), r["day"]) for r in rows) == [("CS310", "Mon"), ("EN102", "Thu"), ("GE104", "Tue")]
    cs = next(r for r in rows if r["code"] == "CS310")
    assert cs["name"] == "Programming" and cs["room"] == "A5-401"
    en = next(r for r in rows if r["code"] == "EN102")
    assert en["day"] == "Thu"


def test_two_pictures_of_the_same_week_give_each_class_once():
    from planner.timetable_scan import merge_rows, scan_image
    rows = merge_rows(*(scan_image((DATA / n).read_bytes()) for n in ("tt_list.png", "tt_grid.png")))
    assert len({r["code"] for r in rows}) == len(rows) == 5
    assert all(r["day"] for r in rows)
    assert all(r["name"] and r["name"] != r["code"] for r in rows)
