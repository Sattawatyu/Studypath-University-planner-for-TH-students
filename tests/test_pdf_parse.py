"""The no-AI reader, on text laid out like real Thai curriculum books and student checklists."""
from planner.pdf_parse import parse_curriculum, parse_grades

CURRICULUM = """
หลักสูตรมีจำนวนหน่วยกิตรวมตลอดหลักสูตร ไม่น้อยกว่า 136 หน่วยกิต
ชั้นปีที่ 1
First Semester
Course
Number Course Title
GE101 Thinking Skills for Lifelong Learning 3 3 3 3
CS310 Computer Programming I 3 3 3 3
Second Semester
GE106 Financial Literacy and Sustainable
Development
3 3 3 3
2.2.3 กลุ่มเทคโนโลยีและวิธีการทางซอฟต์แวร์ (24 หน่วยกิต)
คพ. 310 หลักการเขียนโปรแกรมคอมพิวเตอร์ 1    3 (3 - 0 - 6)
CS 310  Computer Programming I
คพ. 471 การเจาะระบบเชิงจริยธรรม 3 (3 - 0 - 6)
CS 471 Ethical Hacking
"""

CHECKLIST = """
GPAX 3.21
1/2567 GE101 Thinking Skills for Lifelong Learning 3 A
2/2567 ST207 Statistics for Science 3 F
1/2568 ST207 Statistics for Science 3 B
2/2568 CS310 Data Structures 3 อยู่ระหว่างเรียน
วิชาที่ยังไม่ได้ลงทะเบียน: CS430 Database Systems
"""


def test_curriculum_plan_rows_and_course_descriptions():
    res = parse_curriculum(text=CURRICULUM)
    got = {c["code"]: c for c in res["courses"]}
    assert set(got) == {"GE101", "CS310", "GE106", "CS471"}
    assert got["CS310"]["name_th"] == "หลักการเขียนโปรแกรมคอมพิวเตอร์ 1"
    assert (got["CS310"]["year"], got["CS310"]["term"], got["CS310"]["credits"]) == (1, "1", 3)
    assert got["GE106"]["name"] == "Financial Literacy and Sustainable Development"
    assert (got["GE106"]["year"], got["GE106"]["term"]) == (1, "2")
    assert got["CS471"]["year"] == 0 and got["CS471"]["category"].startswith("กลุ่มเทคโนโลยี")
    assert res["total_credits"] == 136


def test_curriculum_prefix_filter():
    res = parse_curriculum(text=CURRICULUM, prefixes="cs")
    assert [c["code"] for c in res["courses"]] == ["CS310", "CS471"]


def test_grades_rows_retake_studying_and_unregistered():
    res = parse_grades(text=CHECKLIST)
    rows = [(c["code"], c["grade"], c["term"], c["academic_year"], c["status"]) for c in res["courses"]]
    assert rows == [("GE101", "A", "1", "2567", "passed"), ("ST207", "F", "2", "2567", "failed"),
                    ("ST207", "B", "1", "2568", "passed"), ("CS310", "", "2", "2568", "studying")]
    assert res["gpax"] == 3.21
