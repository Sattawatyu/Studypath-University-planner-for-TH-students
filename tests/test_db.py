from planner import db


def make(name="Mali"):
    assert db.add_profile(name, "BU", "IT", "CS", 1, 2567, 136)
    db.add_courses(name, [
        {"course_code": "CS101", "course_name": "Calculus", "credits": 3, "academic_year": "2567", "term": "1",
         "status": "passed", "grade": "A"},
        {"course_code": "CS102", "course_name": "Programming", "credits": 3, "academic_year": "2567", "term": "1",
         "status": "passed", "grade": "B"},
        {"course_code": "CS201", "course_name": "Data Structures", "credits": 3, "academic_year": "2567", "term": "2",
         "status": "planned"},
    ])
    return name


def test_duplicate_profile_rejected():
    make()
    assert not db.add_profile("Mali", "", "", "", 1, 2567, 130)


def test_gpax_counts_only_passed_with_grade():
    df = db.plan(make())
    value, credits = db.gpax(df)
    assert credits == 6 and round(value, 2) == 3.5


def test_apply_results_updates_planned_row_instead_of_duplicating():
    name = make()
    updated, added = db.apply_results(name, [
        {"code": "CS201", "name": "Data Structures", "credits": 3, "academic_year": "2567", "term": "2",
         "status": "passed", "grade": "B+"},
        {"code": "EN101", "name": "English", "credits": 3, "academic_year": "2567", "term": "2",
         "status": "studying", "grade": ""},
    ])
    df = db.plan(name)
    assert (updated, added) == (1, 1)
    assert len(df[df["course_code"] == "CS201"]) == 1
    assert df.loc[df["course_code"] == "CS201", "grade"].item() == "B+"
    assert df.loc[df["course_code"] == "EN101", "status"].item() == "studying"


def test_retake_keeps_failed_row():
    name = make()
    db.apply_results(name, [{"code": "ST207", "name": "Stats", "credits": 3, "academic_year": "2567", "term": "2",
                             "status": "passed", "grade": "F"}])
    db.apply_results(name, [{"code": "ST207", "name": "Stats", "credits": 3, "academic_year": "2568", "term": "1",
                             "status": "passed", "grade": "B"}])
    rows = db.plan(name).query("course_code == 'ST207'")
    assert sorted(rows["grade"]) == ["B", "F"]


def test_clash_detection():
    a = {"day_of_week": "Mon", "start_time": "09:00", "end_time": "12:00"}
    b = {"day_of_week": "Mon", "start_time": "11:00", "end_time": "13:00"}
    c = {"day_of_week": "Mon", "start_time": "12:00", "end_time": "14:00"}
    assert len(db.clashes([a, b])) == 1
    assert db.clashes([a, c]) == []


def test_export_import_roundtrip():
    name = make()
    raw = db.export_profile(name).encode()
    db.delete_profile(name)
    assert db.import_profile(raw) == name
    assert len(db.plan(name)) == 3


def test_gemini_busy_retries_then_falls_back(monkeypatch):
    from planner import ai_import
    calls = []

    def fake_request(url, body=None, headers=None, method="POST", timeout=300):
        calls.append(url.split("/models/")[1].split(":")[0])
        if ai_import.DEFAULT_MODEL in url:
            raise ai_import._Busy("503")
        return {}, b'{"ok": 1}'

    monkeypatch.setattr(ai_import, "_request", fake_request)
    monkeypatch.setattr(ai_import.time, "sleep", lambda s: None)
    assert ai_import._generate(ai_import.DEFAULT_MODEL, {}, "k") == b'{"ok": 1}'
    assert calls == [ai_import.DEFAULT_MODEL] * 3 + [ai_import.FALLBACK_MODEL]
