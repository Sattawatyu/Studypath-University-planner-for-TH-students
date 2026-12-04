"""Drives the real Streamlit page with AppTest: entry page → create profile → manage → switch back."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

from planner import db


def run():
    return AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app_v3.py"), default_timeout=60).run()


def test_entry_page_shows_create_form_when_empty():
    at = run()
    assert not at.exception
    assert len(at.tabs) == 0                                   # no management page yet
    assert any("เริ่มใช้งาน" in b.label for b in at.button)


def test_create_profile_opens_management_page():
    at = run()
    at.text_input[0].input("Mali")
    at.text_input[3].input("Computer Science")
    next(b for b in at.button if "เริ่มใช้งาน" in b.label).click()
    at.run()
    assert not at.exception
    assert len(at.tabs) == 5
    assert [m.label for m in at.metric] == ["หน่วยกิตที่ผ่าน", "GPAX", "กำลังเรียน", "ยังต้องเรียน"]


def test_empty_name_is_rejected():
    at = run()
    next(b for b in at.button if "เริ่มใช้งาน" in b.label).click()
    at.run()
    assert any("กรุณาใส่ชื่อ" in e.value for e in at.error)
    assert db.profiles() == []


def test_pick_profile_then_switch_back():
    db.add_profile("Mali", "BU", "IT", "CS", 1, 2567, 136)
    at = run()
    next(b for b in at.button if "Mali" in b.label).click()
    at.run()
    assert len(at.tabs) == 5
    next(b for b in at.sidebar.button if "สลับโปรไฟล์" in b.label).click()
    at.run()
    assert len(at.tabs) == 0


def test_add_course_manually_updates_metrics():
    db.add_profile("Mali", "BU", "IT", "CS", 1, 2567, 136)
    at = run()
    next(b for b in at.button if "Mali" in b.label).click()
    at.run()
    form = [t for t in at.text_input if t.label == "รหัสวิชา"][0]
    form.input("cs101")
    [t for t in at.text_input if t.label == "ชื่อวิชา"][0].input("Calculus")
    [s for s in at.selectbox if s.label == "สถานะ"][0].select("เรียนแล้ว")
    [s for s in at.selectbox if s.label == "เกรด"][0].select("A")
    next(b for b in at.button if "เพิ่มลงแผน" in b.label).click()
    at.run()
    assert not at.exception
    df = db.plan("Mali")
    assert df["course_code"].tolist() == ["CS101"]
    assert at.metric[0].value.startswith("3")
    assert at.metric[1].value == "4.00"


def test_english_switch():
    at = run()
    at.segmented_control[0].set_value("en").run()
    assert any("Get started" in b.label for b in at.button)
