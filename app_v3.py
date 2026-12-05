"""StudyPath (Universal Study Planner): plan courses, grades and a weekly timetable for any Thai university.

Run:  streamlit run app_v3.py
AI import: upload the curriculum PDF, type faculty + major, and Gemini lists that major's courses.
"""
import json
import os
from datetime import time
from html import escape

import pandas as pd
import streamlit as st

from planner import db, glass
from planner.ai_import import (
    DEFAULT_MODEL,
    ImportError_,
    extract_courses,
    extract_grades,
    extract_timetable,
)
from planner.pdf_parse import parse_curriculum, parse_grades
from planner.timetable import grid
from planner.timetable_scan import merge_rows, from_text, image_bytes, scan_image

st.set_page_config(page_title="StudyPath · วางแผนการเรียน", page_icon="static/icon.png", layout="wide")
DARK = st.context.theme.type == "dark"
st.logo("static/logo_dark.png" if DARK else "static/logo_light.png", size="large", icon_image="static/icon.png")
db.init()

# ------------------------------------------------------------------ language
if "lang" not in st.session_state:
    st.session_state.lang = "th"


def L(th, en):
    return th if st.session_state.lang == "th" else en


STATUS_LABEL = {"th": {"passed": "เรียนแล้ว", "studying": "กำลังเรียน", "planned": "วางแผน"},
                "en": {"passed": "Passed", "studying": "Studying", "planned": "Planned"}}
STATUS_ICON = {"passed": ":material/check_circle:", "studying": ":material/menu_book:", "planned": ":material/event:"}
DAY_LABEL = {"th": dict(zip(db.DAYS, ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์", "อาทิตย์"])),
             "en": dict(zip(db.DAYS, ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]))}
TERM_LABEL = {"th": {"1": "เทอม 1", "2": "เทอม 2", "S": "ซัมเมอร์"}, "en": {"1": "Term 1", "2": "Term 2", "S": "Summer"}}


def status_label(code):
    return STATUS_LABEL[st.session_state.lang].get(code, code)


def day_label(code):
    return DAY_LABEL[st.session_state.lang].get(code, code)


def gemini_key():
    """The student's own key. On the owner's own computer the GEMINI_API_KEY env var also works;
    on the web (Streamlit Cloud) the app never uses a shared key, so nobody spends the owner's quota."""
    own = st.session_state.get("own_key", "").strip()
    if own:
        return own, "own"
    key = "" if db.ON_CLOUD else os.environ.get("GEMINI_API_KEY", "")
    return key, ("app" if key else "none")


# ------------------------------------------------------------------ profiles
profiles = db.profiles()
names = [p["student_name"] for p in profiles]
if "_goto" in st.session_state:
    st.session_state["active"] = st.session_state.pop("_goto")
if st.session_state.get("active") not in names:
    st.session_state.pop("active", None)
student = st.session_state.get("active")


def initials_of(name):
    """Two letters for Latin names (Mali Jaidee → MJ); the first consonant for Thai names (มะลิ → ม)."""
    words = name.split()
    if not words:
        return "?"
    if "฀" <= words[0][0] <= "๿":
        return escape(words[0].lstrip("เแโใไ")[:1] or words[0][0])
    return escape("".join(w[0] for w in words[:2]).upper())


def lang_switch(key):
    lang = st.segmented_control("Language", ["th", "en"], default=st.session_state.lang, key=key,
                                format_func={"th": "ไทย", "en": "EN"}.get, label_visibility="collapsed")
    if lang and lang != st.session_state.lang:
        st.session_state.lang = lang
        st.rerun()


def profile_form(key):
    with st.form(key, clear_on_submit=True, border=False):
        n_name = st.text_input(L("ชื่อ", "Name"), placeholder=L("เช่น มะลิ", "e.g. Mali"))
        c1, c2 = st.columns(2)
        n_uni = c1.text_input(L("มหาวิทยาลัย", "University"), placeholder=L("เช่น ม.กรุงเทพ", "e.g. Bangkok University"))
        n_fac = c2.text_input(L("คณะ", "Faculty"))
        n_major = st.text_input(L("สาขาวิชา", "Major"))
        c1, c2 = st.columns(2)
        n_entry = c1.number_input(L("ปีที่เข้า (พ.ศ.)", "Entry year (B.E.)"), 2550, 2600, db.this_year_be())
        n_target = c2.number_input(L("หน่วยกิตที่ต้องเรียน", "Credits to graduate"), 1, 300, 130)
        if st.form_submit_button(L("เริ่มใช้งาน", "Get started"), type="primary", width="stretch",
                                 icon=":material/arrow_forward:"):
            if not n_name.strip():
                st.error(L("กรุณาใส่ชื่อ", "Please enter a name"))
            elif db.add_profile(n_name.strip(), n_uni.strip(), n_fac.strip(), n_major.strip(),
                                db.this_year_be() - int(n_entry) + 1, n_entry, n_target):
                st.session_state["_goto"] = n_name.strip()
                st.rerun()
            else:
                st.error(L("ชื่อนี้มีอยู่แล้ว", "That name already exists"))


def open_file(key):
    up = st.file_uploader(L("ไฟล์ .json ที่ดาวน์โหลดจากแอปนี้", ".json file downloaded from this app"), type=["json"],
                          key=key)
    if up is not None and st.button(L("เปิดแผนนี้", "Open this plan"), type="primary", width="stretch",
                                    icon=":material/folder_open:", key=key + "_go"):
        try:
            st.session_state["_goto"] = db.import_profile(up.getvalue())
            st.rerun()
        except (ValueError, KeyError, json.JSONDecodeError) as err:
            st.error(L("เปิดไฟล์ไม่ได้: ", "Could not open the file: ") + str(err))


# ------------------------------------------------------------------ entry page (centred glass card)
if not student:
    st.html(glass.css(DARK, hide_sidebar=True))
    st.space("large")
    _, mid, _ = st.columns([1, 1.45, 1])
    with mid, st.container(key="glass_hero"):
        top = st.container(horizontal=True, vertical_alignment="center")
        top.image("static/icon.png", width=52)
        with top.container(gap=None, width="stretch"):
            st.markdown(f"**StudyPath**  \n:gray[{L('วางแผนการเรียนได้ทุกมหาวิทยาลัย', 'Plan your degree, any Thai university')}]")
        with top.container(width="content"):
            lang_switch("lang_entry")
        st.space("small")
        modes = (["enter"] if names else []) + ["new", "file"]
        mode = st.segmented_control(
            "mode", modes, default=modes[0], key="entry_mode", label_visibility="collapsed", width="stretch",
            format_func={"enter": L("เข้าใช้งาน", "Sign in"), "new": L("สร้างโปรไฟล์", "New profile"),
                         "file": L("เปิดไฟล์", "Open file")}.get) or modes[0]
        if mode == "enter":
            st.caption(L("เลือกโปรไฟล์ของคุณ", "Choose your profile"))
            for i, p in enumerate(profiles):
                with st.container(horizontal=True, vertical_alignment="center", key=f"pick_{i}"):
                    st.html(glass.avatar(initials_of(p["student_name"]), 40), width="content")
                    sub = " · ".join(x for x in [p.get("major"), p.get("university")] if x)
                    if st.button(f"**{p['student_name']}**" + (f"  \n{sub}" if sub else ""), key=f"go_{p['student_name']}",
                                 width="stretch", type="tertiary"):
                        st.session_state["_goto"] = p["student_name"]
                        st.rerun()
        elif mode == "new":
            profile_form("new_profile_entry")
        else:
            open_file("restore_entry")
        st.space("small")
        if db.ON_CLOUD:
            st.caption(L(":material/lock: ข้อมูลอยู่แค่ในแท็บนี้ อย่าลืมดาวน์โหลดแผนเก็บไว้",
                         ":material/lock: Data stays in this tab. Remember to download your plan."))
        elif not os.environ.get("PLANNER_DB"):
            st.caption(L(":material/save: บันทึกอัตโนมัติในเครื่อง ", ":material/save: Saved automatically on this computer ")
                       + f"`{db.LOCAL_DB.parent}`")
    st.stop()

st.html(glass.css(DARK))
prof = next(p for p in profiles if p["student_name"] == student)
entry_year = int(prof.get("entry_year") or db.this_year_be())

with st.sidebar:
    lang_switch("lang_side")
    with st.container(key="glass_me"):
        st.html(f'<div style="display:flex;gap:12px;align-items:center">{glass.avatar(initials_of(student), 40)}'
                f'<div style="min-width:0"><div style="font-weight:600">{escape(student)}</div>'
                f'<div style="opacity:.6;font-size:.85rem">{escape(prof.get("major") or L("ยังไม่ได้ใส่สาขา", "no major yet"))}'
                f'</div></div></div>')
    if st.button(L("สลับโปรไฟล์", "Switch profile"), icon=":material/swap_horiz:", width="stretch"):
        st.session_state.pop("active", None)
        st.rerun()
    st.download_button(L("ดาวน์โหลดแผน (.json)", "Download plan (.json)"), db.export_profile(student),
                       icon=":material/download:", file_name=f"study-plan-{student}.json", mime="application/json",
                       type="primary", width="stretch")
    with st.expander(L("ตั้งค่าโปรไฟล์", "Profile settings"), icon=":material/settings:"):
        with st.form("edit_profile", border=False):
            e_uni = st.text_input(L("มหาวิทยาลัย", "University"), prof.get("university") or "")
            e_fac = st.text_input(L("คณะ", "Faculty"), prof.get("faculty") or "")
            e_major = st.text_input(L("สาขาวิชา", "Major"), prof.get("major") or "")
            c1, c2 = st.columns(2)
            e_entry = c1.number_input(L("ปีที่เข้า (พ.ศ.)", "Entry year (B.E.)"), 2550, 2600, entry_year)
            e_target = c2.number_input(L("หน่วยกิตที่ต้องเรียน", "Credits to graduate"), 1, 300,
                                       int(prof.get("target_credits") or 130))
            pic = st.file_uploader(L("รูปโปรไฟล์", "Profile picture"), type=["png", "jpg", "jpeg"])
            if st.form_submit_button(L("บันทึก", "Save"), width="stretch"):
                fields = dict(university=e_uni.strip(), faculty=e_fac.strip(), major=e_major.strip(),
                              entry_year=int(e_entry), target_credits=int(e_target),
                              student_year=str(db.this_year_be() - int(e_entry) + 1))
                if pic is not None:
                    fields["profile_pic"] = pic.getvalue()
                db.update_profile(student, **fields)
                st.rerun()
        sure = st.checkbox(L("ยืนยันลบโปรไฟล์นี้และข้อมูลทั้งหมด", "Yes, delete this profile and all its data"))
        if st.button(L("ลบโปรไฟล์", "Delete profile"), disabled=not sure, width="stretch", icon=":material/delete:"):
            db.delete_profile(student)
            st.rerun()
    if not db.ON_CLOUD and not os.environ.get("PLANNER_DB"):
        st.caption(L(":material/save: บันทึกอัตโนมัติที่", ":material/save: Saved automatically to") + f"  \n`{db.LOCAL_DB}`")
        if os.name == "nt" and st.button(L("เปิดโฟลเดอร์ข้อมูล", "Open data folder"), width="stretch",
                                         icon=":material/folder:", type="tertiary"):
            os.startfile(db.LOCAL_DB.parent)
    elif db.ON_CLOUD:
        st.caption(L(":material/lock: ข้อมูลอยู่แค่ในแท็บนี้ ดาวน์โหลดแผนเก็บไว้", ":material/lock: Data stays in this tab; "
                     "download your plan to keep it."))

# ------------------------------------------------------------------ header + metrics
df = db.plan(student)
target = int(prof.get("target_credits") or 130)
passed_cr = int(df.loc[(df["status"] == "passed") & ~df["grade"].isin(["F", "U", "W", "I"]), "credits"].sum())
studying_cr = int(df.loc[df["status"] == "studying", "credits"].sum())
planned_cr = int(df["credits"].sum())
gpax, gpax_cr = db.gpax(df)

# per-term GPA trend for the GPAX card
graded = df[(df["status"] == "passed") & df["grade"].isin(list(db.GRADE_POINTS)) & (df["academic_year"] != "")].copy()
trend = []
if not graded.empty:
    graded["k"] = graded["academic_year"] + graded["term"].map({"1": "1", "2": "2", "S": "3"}).fillna("9")
    graded["pts"] = graded["grade"].map(db.GRADE_POINTS) * graded["credits"]
    cum = graded.groupby("k")[["pts", "credits"]].sum().sort_index().cumsum()
    trend = (cum["pts"] / cum["credits"]).round(2).tolist()

initials = initials_of(student)
accent = "#6366f1" if DARK else "#4f46e5"
sub = " · ".join(x for x in [prof.get("major"), prof.get("faculty"), prof.get("university")] if x)
sub = ((sub + " · ") if sub else "") + L(f"เข้าปี {entry_year}", f"entered {entry_year}")
ink, muted = ("#e5e7eb", "#94a3b8") if DARK else ("#111827", "#6b7280")
if prof.get("profile_pic"):
    import base64 as _b64
    avatar = (f'<img src="data:image/png;base64,{_b64.b64encode(prof["profile_pic"]).decode()}" '
              'style="width:56px;height:56px;border-radius:16px;object-fit:cover">')
else:
    avatar = (f'<div style="width:56px;height:56px;border-radius:16px;background:{accent};color:#fff;display:grid;'
              f'place-items:center;font-size:22px;font-weight:600">{initials}</div>')
st.html(f'''<div style="display:flex;align-items:center;gap:16px;margin:4px 0 6px">{avatar}
<div><div style="font-size:28px;font-weight:650;line-height:1.2;color:{ink}">{escape(student)}</div>
<div style="font-size:14px;color:{muted};margin-top:2px">{escape(sub)}</div></div></div>''')

with st.container(horizontal=True):
    st.metric(L("หน่วยกิตที่ผ่าน", "Credits passed"), f"{passed_cr}", border=True, height="stretch",
              delta=L(f"{passed_cr / target:.0%} ของ {target}", f"{passed_cr / target:.0%} of {target}") if target else None,
              delta_color="off", delta_arrow="off")
    st.metric("GPAX", f"{gpax:.2f}" if gpax_cr else "–", border=True, height="stretch",
              # always a badge, so all four cards keep the same height
              delta=(f"{trend[-1] - trend[-2]:+.2f} " + L("จากเทอมก่อน", "vs last term")) if len(trend) > 1 else
                    L(f"คิดจาก {gpax_cr} นก.", f"from {gpax_cr} cr") if gpax_cr else L("ยังไม่มีเกรด", "no grades yet"),
              delta_color="normal" if len(trend) > 1 else "off", delta_arrow="auto" if len(trend) > 1 else "off",
              help=L(f"คิดจาก {gpax_cr} หน่วยกิตที่มีเกรด A–F", f"From {gpax_cr} credits graded A–F"))
    n_studying = int((df["status"] == "studying").sum())
    st.metric(L("กำลังเรียน", "Studying now"), f"{studying_cr} " + L("นก.", "cr"), border=True, height="stretch",
              delta=L(f"{n_studying} วิชา", f"{n_studying} courses"), delta_color="off", delta_arrow="off")
    st.metric(L("ยังต้องเรียน", "Still to take"), f"{max(target - passed_cr, 0)} " + L("นก.", "cr"), border=True, height="stretch",
              delta=(L(f"ในแผนยังขาด {target - planned_cr}", f"plan is {target - planned_cr} short")
                     if planned_cr < target else L("แผนครบแล้ว", "plan covers it")),
              delta_color="off" if planned_cr < target else "normal", delta_arrow="off")
st.progress(min(passed_cr / target, 1.0) if target else 0.0)

tab_plan, tab_ai, tab_grades, tab_time, tab_add = st.tabs([
    L(":material/view_list: แผนการเรียน", ":material/view_list: Study plan"),
    L(":material/auto_awesome: ดึงวิชาจาก PDF หลักสูตร", ":material/auto_awesome: Courses from curriculum PDF"),
    L(":material/school: นำเข้าผลการเรียน", ":material/school: Import my grades"),
    L(":material/calendar_month: ตารางเรียน", ":material/calendar_month: Timetable"),
    L(":material/add: เพิ่มวิชาเอง", ":material/add: Add a course")])

# ------------------------------------------------------------------ tab: plan
with tab_plan:
    if df.empty:
        st.info(L("ยังไม่มีวิชาในแผน ใช้แท็บ **ดึงวิชาจาก PDF หลักสูตร** ให้ AI ใส่ให้ หรือ **เพิ่มวิชาเอง**",
                  "No courses yet. Use **Courses from curriculum PDF** to let AI fill them in, or **Add a course**."),
                icon=":material/lightbulb:")
    else:
        st.caption(L("แก้ได้ในตารางเลย (สถานะ เกรด เทอม ฯลฯ) ลบแถวได้โดยเลือกแถวแล้วกดถังขยะ เสร็จแล้วกด **บันทึก**",
                     "Edit straight in the table (status, grade, term…). Select rows and use the bin to delete. "
                     "Press **Save** when done."))
        show = st.pills(L("แสดง", "Show"), db.STATUSES, selection_mode="multi", default=db.STATUSES,
                        format_func=lambda c: f"{STATUS_ICON[c]} {status_label(c)}", key="plan_filter")
        view = df[df["status"].isin(show or db.STATUSES)]
        years = sorted({y for y in df["academic_year"] if y} | {str(y) for y in range(entry_year, entry_year + 6)})
        edited = st.data_editor(
            view, key=f"editor_{student}", num_rows="dynamic", hide_index=True, width="stretch", height=460,
            column_order=["course_code", "course_name", "credits", "category", "academic_year", "term", "status",
                          "grade", "day_of_week", "start_time", "end_time", "section", "building"],
            column_config={
                "plan_id": None,
                "course_code": st.column_config.TextColumn(L("รหัสวิชา", "Code"), required=True, width="small"),
                "course_name": st.column_config.TextColumn(L("ชื่อวิชา", "Course"), width="large"),
                "credits": st.column_config.NumberColumn(L("นก.", "Cr"), min_value=0, max_value=12, width="small"),
                "category": st.column_config.TextColumn(L("หมวด", "Group")),
                "academic_year": st.column_config.SelectboxColumn(L("ปีการศึกษา", "Year"), options=years + [""]),
                "term": st.column_config.SelectboxColumn(L("เทอม", "Term"), options=db.TERMS + [""], width="small"),
                "status": st.column_config.SelectboxColumn(L("สถานะ", "Status"), options=db.STATUSES,
                                                           format_func=status_label, required=True,
                                                           default="planned"),
                "grade": st.column_config.SelectboxColumn(L("เกรด", "Grade"), options=db.GRADES, width="small", default="-"),
                "day_of_week": st.column_config.SelectboxColumn(L("วัน", "Day"), options=db.DAYS + [""],
                                                                format_func=lambda d: day_label(d) if d else ""),
                "start_time": st.column_config.TextColumn(L("เริ่ม", "Start"), width="small"),
                "end_time": st.column_config.TextColumn(L("เลิก", "End"), width="small"),
                "section": st.column_config.TextColumn("Sec", width="small"),
                "building": st.column_config.TextColumn(L("ห้อง", "Room")),
            })
        if st.button(L("บันทึกการแก้ไข", "Save changes"), type="primary", icon=":material/save:"):
            db.save_plan(student, view, edited.assign(status=edited["status"].fillna("planned")))
            st.toast(L("บันทึกแล้ว", "Saved"), icon=":material/check_circle:")
            st.rerun()

        per = df[df["academic_year"] != ""].copy()
        if not per.empty:
            st.subheader(L("หน่วยกิตต่อเทอม", "Credits per term"))
            per["term_label"] = per["academic_year"] + "/" + per["term"].replace("", "?")
            chart = per.pivot_table(index="term_label", columns="status", values="credits", aggfunc="sum").fillna(0)
            chart.columns = [status_label(c) for c in chart.columns]
            st.bar_chart(chart, stack=True, height=260, x_label="", y_label=L("หน่วยกิต", "Credits"))

def reader_mode(key, source, free_note=None):
    """'free' = read the PDF text here (no key, no limit); 'ai' = Gemini with the student's own key."""
    mode = st.segmented_control(
        L("วิธีอ่าน", "How to read it"), ["free", "ai"], key=key, width="stretch",
        default="ai" if source != "none" else "free",
        format_func={"free": L("อ่านเองในแอป · ฟรี ไม่ต้องมี key", "Read in the app · free, no key"),
                     "ai": L("ใช้ AI (Gemini) · แม่นกว่า", "Use AI (Gemini) · smarter")}.get) or "free"
    if mode == "ai":
        with st.expander("Gemini API key" + (" ✓" if source != "none" else ""), icon=":material/key:",
                         expanded=source == "none"):
            st.caption(L("ใช้ key ฟรีของคุณเอง ขอได้ที่ aistudio.google.com/apikey (ใช้โควตาของคุณ ไม่ใช่ของแอป)",
                         "Use your own free key from aistudio.google.com/apikey (your quota, not the app's)."))
            typed = st.text_input(L("Gemini API key ของคุณ", "Your Gemini API key"), type="password",
                                  value=st.session_state.get("own_key", ""), key=f"{key}_own",
                                  help=L("เก็บไว้แค่ในแท็บนี้ ไม่ได้บันทึกลงไฟล์", "Kept in this tab only, never saved"))
            st.session_state["own_key"] = typed
    else:
        st.caption(free_note or L(":material/bolt: อ่านตัวหนังสือใน PDF ด้วยกฎของแอปเอง ใช้ได้ไม่จำกัด ไม่ส่งไฟล์ออกไปไหน "
                                  "แต่ใช้ไม่ได้กับไฟล์สแกนเป็นรูป", ":material/bolt: Reads the PDF text with the app's own "
                                  "rules: unlimited, nothing leaves your machine, but scanned (image) PDFs won't work."))
    return (mode, *gemini_key())


# ------------------------------------------------------------------ tab: AI import
with tab_ai:
    key, source = gemini_key()
    st.markdown(L("อัปโหลด **PDF เล่มหลักสูตร** (ไฟล์ที่มีหลายสาขาก็ได้) แล้วบอกคณะกับสาขา AI จะอ่านแล้วดึงรายวิชาของสาขานั้น "
                  "พร้อมหน่วยกิต หมวด และเทอมที่แนะนำให้เรียน",
                  "Upload the **curriculum PDF** (a file with many majors is fine) and say which faculty and major. "
                  "AI reads it and pulls that major's courses with credits, group and the recommended term."))
    with st.container(border=True):
        pdf = st.file_uploader(L("1 · PDF หลักสูตร", "1 · Curriculum PDF"), type=["pdf"], key="ai_pdf")
        c1, c2 = st.columns(2)
        fac = c1.text_input(L("2 · คณะ", "2 · Faculty"), prof.get("faculty") or "", key="ai_fac")
        major = c2.text_input(L("3 · สาขาวิชา", "3 · Major"), prof.get("major") or "", key="ai_major")
        mode, key, source = reader_mode("cur_mode", source)
        if mode == "free":
            prefixes = st.text_input(L("รหัสวิชาที่ต้องการ (ไม่บังคับ)", "Course code prefixes (optional)"), key="cur_prefix",
                                     placeholder=L("เช่น CS, GE, EN, MA", "e.g. CS, GE, EN, MA"),
                                     help=L("ถ้า PDF มีหลายสาขา ใส่ตัวอักษรนำหน้ารหัสวิชาของสาขาคุณ จะได้เหลือแต่วิชาที่เกี่ยวข้อง",
                                            "If the PDF covers many majors, list your course-code letters to keep only those."))
        go = st.button(L("ดึงรายวิชา", "Pull the courses"), type="primary", width="stretch",
                       icon=":material/auto_awesome:" if mode == "ai" else ":material/description:",
                       disabled=pdf is None or (mode == "ai" and (not major.strip() or source == "none")))

    if go and mode == "free":
        try:
            res = parse_curriculum(pdf.getvalue(), prefixes=prefixes)
            res["program"] = major or L("หลักสูตร", "Curriculum")
            for c in res["courses"]:
                if st.session_state.lang == "th" and c.get("name_th"):
                    c["name"] = c["name_th"]
            st.session_state["ai_result"] = res
        except Exception as err:                      # unreadable / scanned PDF
            st.session_state.pop("ai_result", None)
            st.error(L("อ่าน PDF ไม่ได้ (อาจเป็นไฟล์สแกนเป็นรูป) ลองใช้โหมด AI: ", "Could not read the PDF (maybe a scan). "
                       "Try AI mode: ") + str(err)[:200])
    if go and mode == "ai":
        with st.status(L("AI กำลังอ่าน PDF… (ประมาณ 30–60 วินาที)", "AI is reading the PDF… (about 30–60 s)")) as s:
            try:
                st.session_state["ai_result"] = extract_courses(pdf.getvalue(), fac, major, key, st.session_state.lang)
                s.update(label=L("อ่านเสร็จแล้ว", "Done"), state="complete")
            except ImportError_ as err:
                st.session_state.pop("ai_result", None)
                s.update(label=str(err), state="error")

    res = st.session_state.get("ai_result")
    if res:
        if not res.get("found") or not res["courses"]:
            st.error(L("ไม่พบสาขานี้ใน PDF ลองพิมพ์ชื่อสาขาให้ตรงกับในเล่ม",
                       "This major was not found in the PDF. Try the name exactly as printed."))
        else:
            have = set(df["course_code"].str.replace(" ", "").str.upper())
            total = sum(c["credits"] for c in res["courses"])
            need = res.get("total_credits") or 0
            st.success(L(f"**{res['program']}** · พบ {len(res['courses'])} วิชา"
                         + (f" · ต้องเรียนให้ครบ {need} หน่วยกิต" if need else ""),
                         f"**{res['program']}** · {len(res['courses'])} courses found"
                         + (f" · {need} credits to graduate" if need else ""))
                       + L(f" (รวมวิชาเลือกทุกตัว {total} นก. เลือกเฉพาะที่จะเรียนได้)",
                           f" (all electives listed, {total} cr in total; untick what you won't take)"))
            if res.get("note"):
                st.caption(":material/info: " + res["note"])
            pick = pd.DataFrame(res["courses"])
            in_plan_book = pick["year"].astype(int) > 0
            pick.insert(0, "add", ~pick["code"].isin(have) & (in_plan_book if in_plan_book.any() else True))
            pick["academic_year"] = pick["year"].map(lambda y: str(entry_year + y - 1) if y else "")
            pick = st.data_editor(
                pick, hide_index=True, width="stretch", height=420, key="ai_pick", disabled=["code", "prerequisite"],
                column_order=["add", "code", "name", "credits", "category", "year", "academic_year", "term",
                              "prerequisite"],
                column_config={
                    "add": st.column_config.CheckboxColumn(L("เพิ่ม", "Add"), width="small"),
                    "code": L("รหัส", "Code"),
                    "name": st.column_config.TextColumn(L("ชื่อวิชา", "Course"), width="large"),
                    "credits": st.column_config.NumberColumn(L("นก.", "Cr"), width="small"),
                    "category": L("หมวด", "Group"),
                    "year": st.column_config.NumberColumn(L("ปีที่", "Yr"), width="small",
                                                          help=L("ปีตามแผนการศึกษาในเล่ม (0 = ไม่อยู่ในแผน)",
                                                                 "Year in the recommended plan (0 = not in it)")),
                    "academic_year": L("ปีการศึกษา", "Academic year"),
                    "term": st.column_config.SelectboxColumn(L("เทอม", "Term"), options=db.TERMS + [""], width="small"),
                    "prerequisite": L("วิชาที่ต้องผ่านก่อน", "Prerequisite"),
                })
            chosen = pick[pick["add"]]
            st.caption(L(f"วิชาที่มีในแผนแล้วจะไม่ได้ติ๊กไว้ · เลือกไว้ {len(chosen)} วิชา",
                         f"Courses already in your plan are unticked · {len(chosen)} selected"))
            c1, c2 = st.columns([3, 2], vertical_alignment="center")
            set_target = c2.checkbox(L(f"ตั้งหน่วยกิตที่ต้องเรียนเป็น {need}", f"Set credits to graduate to {need}"),
                                     value=bool(need), disabled=not need)
            if c1.button(L(f"เพิ่ม {len(chosen)} วิชาลงแผน", f"Add {len(chosen)} courses to the plan"), icon=":material/playlist_add:",
                         type="primary", disabled=chosen.empty, width="stretch"):
                db.add_courses(student, [{"course_code": r.code, "course_name": r.name, "credits": int(r.credits),
                                          "category": r.category, "academic_year": r.academic_year, "term": r.term,
                                          "status": "planned", "grade": ""} for r in chosen.itertuples()])
                if set_target and need:
                    db.update_profile(student, target_credits=int(need))
                st.session_state.pop("ai_result", None)
                st.toast(L(f"เพิ่ม {len(chosen)} วิชาแล้ว", f"Added {len(chosen)} courses"), icon=":material/check_circle:")
                st.rerun()
            st.caption(L(":material/warning: อาจอ่านผิดได้ ตรวจกับเล่มหลักสูตรก่อนลงทะเบียน · วิชาที่อยู่ในแผนการศึกษาของเล่มติ๊กไว้ให้แล้ว",
                         ":material/warning: It can misread. Check against the curriculum before you register. "
                         "Courses in the book's study plan are pre-ticked."))

# ------------------------------------------------------------------ tab: import grades
with tab_grades:
    key, source = gemini_key()
    st.markdown(L("ดึง **วิชาที่เรียนไปแล้วพร้อมเกรด** จากระบบของมหาวิทยาลัย เช่น Student Checklist หรือใบเกรด "
                  "โดย **ไม่ต้องให้รหัสผ่านกับแอปนี้**",
                  "Pull **the courses you have taken, with grades** from your university's system (e.g. Student "
                  "Checklist or a transcript) **without giving this app your password**."))
    with st.expander(L("วิธีเอาไฟล์จาก studentchecklist.bu.ac.th", "How to get the file from studentchecklist.bu.ac.th"),
                     expanded=True):
        st.markdown(L(
            "1. เปิด [studentchecklist.bu.ac.th](https://studentchecklist.bu.ac.th/) แล้ว login ตามปกติ\n"
            "2. เปิดหน้าที่มีรายวิชาและเกรด\n"
            "3. กด **Ctrl + P** → ปลายทางเลือก **Save as PDF** → บันทึก\n"
            "4. อัปโหลดไฟล์นั้นด้านล่าง (หรือกด **Ctrl + A**, **Ctrl + C** ที่หน้านั้น แล้ววางในช่องข้อความแทนก็ได้)",
            "1. Open [studentchecklist.bu.ac.th](https://studentchecklist.bu.ac.th/) and log in as usual\n"
            "2. Go to the page that lists your courses and grades\n"
            "3. Press **Ctrl + P** → destination **Save as PDF** → save\n"
            "4. Upload that file below (or press **Ctrl + A**, **Ctrl + C** on the page and paste into the text box)"))
    with st.container(border=True):
        g_pdf = st.file_uploader(L("PDF ผลการเรียน / Student Checklist", "Grades PDF / Student Checklist"), type=["pdf"],
                                 key="g_pdf")
        g_text = st.text_area(L("หรือวางข้อความที่คัดลอกมา", "…or paste the copied text"), height=120, key="g_text")
        g_mode, key, source = reader_mode("g_mode", source)
        g_go = st.button(L("อ่านผลการเรียน", "Read my grades"), type="primary", width="stretch",
                         icon=":material/auto_awesome:" if g_mode == "ai" else ":material/description:",
                         disabled=(g_pdf is None and not g_text.strip()) or (g_mode == "ai" and source == "none"))
        st.caption(L(":material/lock: แอปไม่ได้เก็บไฟล์ และไม่เคยเห็นรหัสผ่านของคุณ"
                     + (" (โหมด AI ส่งไฟล์ให้ Gemini อ่าน)" if g_mode == "ai" else ""),
                     ":material/lock: The app does not keep the file and never sees your password"
                     + (" (AI mode sends it to Gemini to read)." if g_mode == "ai" else ".")))
    if g_go and g_mode == "free":
        try:
            st.session_state["g_result"] = parse_grades(g_pdf.getvalue() if g_pdf else b"", g_text)
        except Exception as err:
            st.session_state.pop("g_result", None)
            st.error(L("อ่าน PDF ไม่ได้ ลองวางข้อความแทน หรือใช้โหมด AI: ", "Could not read the PDF; paste the text "
                       "instead or use AI mode: ") + str(err)[:200])
    if g_go and g_mode == "ai":
        with st.status(L("AI กำลังอ่านผลการเรียน…", "AI is reading your grades…")) as s:
            try:
                st.session_state["g_result"] = extract_grades(key, g_pdf.getvalue() if g_pdf else None, g_text,
                                                              st.session_state.lang)
                s.update(label=L("อ่านเสร็จแล้ว", "Done"), state="complete")
            except ImportError_ as err:
                st.session_state.pop("g_result", None)
                s.update(label=str(err), state="error")

    g_res = st.session_state.get("g_result")
    if g_res:
        if not g_res.get("found") or not g_res["courses"]:
            st.error(L("ไม่พบรายวิชาที่มีเกรดในไฟล์นี้", "No graded courses found in this file."))
        else:
            in_plan = set(df["course_code"].str.replace(" ", "").str.upper())
            gt = pd.DataFrame(g_res["courses"])
            gt.insert(0, "add", True)
            gt["action"] = gt["code"].map(lambda c: L("อัปเดตในแผน", "update") if c in in_plan else L("เพิ่มใหม่", "new"))
            st.success(L(f"พบ {len(gt)} วิชา", f"{len(gt)} courses found")
                       + (f" · GPAX {g_res['gpax']:.2f} " + L("(ตามเอกสาร)", "(on the document)") if g_res.get("gpax") else ""))
            gt = st.data_editor(
                gt, hide_index=True, width="stretch", height=420, key="g_pick", disabled=["code", "action"],
                column_order=["add", "action", "code", "name", "credits", "grade", "academic_year", "term", "status"],
                column_config={
                    "add": st.column_config.CheckboxColumn(L("ใช้", "Use"), width="small"),
                    "action": L("จะทำอะไร", "Action"), "code": L("รหัส", "Code"),
                    "name": st.column_config.TextColumn(L("ชื่อวิชา", "Course"), width="large"),
                    "credits": st.column_config.NumberColumn(L("นก.", "Cr"), width="small"),
                    "grade": st.column_config.SelectboxColumn(L("เกรด", "Grade"), options=db.GRADES, width="small"),
                    "academic_year": L("ปีการศึกษา", "Year"),
                    "term": st.column_config.SelectboxColumn(L("เทอม", "Term"), options=db.TERMS + [""], width="small"),
                    "status": st.column_config.SelectboxColumn(
                        L("สถานะ", "Status"), options=["passed", "studying", "failed"],
                        format_func={"passed": L("ผ่าน", "Passed"), "studying": L("กำลังเรียน", "Studying"),
                                     "failed": L("ไม่ผ่าน/ถอน", "Failed/withdrawn")}.get),
                })
            use = gt[gt["add"]]
            if st.button(L(f"บันทึก {len(use)} วิชาลงแผน", f"Save {len(use)} courses to the plan"), type="primary", icon=":material/save:",
                         disabled=use.empty):
                upd, new = db.apply_results(student, use.to_dict("records"))
                st.session_state.pop("g_result", None)
                st.toast(L(f"อัปเดต {upd} วิชา เพิ่มใหม่ {new} วิชา", f"Updated {upd}, added {new}"), icon=":material/school:")
                st.rerun()
            st.caption(L("วิชาที่อยู่ในแผนแล้วจะถูกเปลี่ยนสถานะ/เกรดให้ ไม่เพิ่มซ้ำ · ตรวจเกรดกับเอกสารจริงก่อนบันทึก",
                         "Courses already in the plan are updated, not duplicated · check grades against the document first"))

def scan_timetable():
    """Picture / PDF / pasted text of the registration result → class times in the plan."""
    timed_any = bool((df["day_of_week"] != "").any())
    with st.expander(L("สแกนตารางเรียนจากรูป", "Scan a timetable picture"), icon=":material/document_scanner:",
                     expanded=not timed_any):
        st.caption(L("ใช้ภาพหน้าจอผลลงทะเบียน ตารางเรียนรายสัปดาห์ หรือรูปถ่าย (PNG/JPG/PDF) หรือวางข้อความที่คัดลอกมา",
                     "Use a screenshot of your registration result, a weekly grid or a photo (PNG/JPG/PDF), or paste text."))
        cur = df[df["status"] == "studying"]
        y0 = cur.iloc[0]["academic_year"] if not cur.empty else str(db.this_year_be())
        t0 = cur.iloc[0]["term"] if not cur.empty else "1"
        years = sorted({str(v) for v in range(entry_year, entry_year + 6)} | {y0})
        c1, c2 = st.columns(2)
        s_year = c1.selectbox(L("ปีการศึกษา", "Academic year"), years, index=years.index(y0), key="sc_year")
        term_names = TERM_LABEL[st.session_state.lang]
        s_term = {v: k for k, v in term_names.items()}[c2.selectbox(L("เทอม", "Term"), list(term_names.values()),
                                                                     index=list(term_names).index(t0) if t0 in term_names else 0,
                                                                     key="sc_term")]
        imgs = st.file_uploader(L("รูปตารางเรียน (เลือกได้หลายรูป)", "Timetable pictures (several allowed)"),
                                type=["png", "jpg", "jpeg", "webp", "pdf"], key="sc_img", accept_multiple_files=True,
                                help=L("เช่น ตารางที่ต้องเลื่อนจอหลายครั้ง หรือแยกรูปจันทร์-พุธ กับ พฤหัส-เสาร์ วิชาที่ซ้ำกันในหลายรูปจะเหลือแถวเดียว",
                                       "e.g. a long table split over several screenshots. A class seen in two pictures is kept once."))
        txt = st.text_area(L("หรือวางข้อความ", "…or paste text"), height=80, key="sc_txt",
                           placeholder="CS310 Computer Programming I  จ. 09:00-12:00  A5-401")
        mode, key, source = reader_mode("sc_mode", gemini_key()[1], L(
            ":material/bolt: อ่านรูปด้วย OCR ในเครื่อง ฟรี ไม่จำกัด อ่านรหัสวิชา เวลา ห้อง และชื่อวันภาษาอังกฤษได้ดี "
            "ถ้าชื่อวันเป็นภาษาไทยหรือรูปไม่ชัด ใช้โหมด AI หรือแก้ในตารางด้านล่าง",
            ":material/bolt: OCR on this machine: free and unlimited. Reads codes, times, rooms and English day names; "
            "for Thai day names or blurry photos use AI mode or fix the table below."))
        go = st.button(L("อ่านตารางเรียน", "Read the timetable"), type="primary", width="stretch",
                       icon=":material/document_scanner:",
                       disabled=(not imgs and not txt.strip()) or (mode == "ai" and bool(imgs) and source == "none"))
        if go:
            results, failed = [], []
            if txt.strip():
                results.append(from_text(txt))
            bar = st.progress(0.0, text=L("กำลังอ่าน…", "Reading…")) if imgs else None
            for i, img in enumerate(imgs or []):
                bar.progress(i / len(imgs), text=L(f"กำลังอ่านรูป {i + 1}/{len(imgs)} · {img.name}",
                                                   f"Reading picture {i + 1}/{len(imgs)} · {img.name}"))
                try:
                    if mode == "ai":
                        results.append(extract_timetable(img.getvalue(), img.type or "image/png", key))
                    else:
                        results.append(scan_image(image_bytes(img.getvalue(), img.type)))
                except ModuleNotFoundError:
                    st.error(L("ยังไม่ได้ติดตั้ง OCR: pip install rapidocr-onnxruntime หรือใช้โหมด AI",
                               "OCR is not installed: pip install rapidocr-onnxruntime, or use AI mode."))
                    break
                except ImportError_ as err:                # AI: bad key, quota, busy
                    failed.append(f"{img.name}: {err}")
                except Exception as err:                   # unreadable picture
                    failed.append(f"{img.name}: {str(err)[:160]}")
            if bar:
                bar.empty()
            for f in failed:
                st.error(L("อ่านไม่ได้ · ", "Could not read · ") + f)
            if results or not failed:
                st.session_state["sc_rows"] = merge_rows(*results)
                if imgs:
                    st.session_state["sc_note"] = L(f"อ่านแล้ว {len(imgs) - len(failed)}/{len(imgs)} รูป",
                                                    f"Read {len(imgs) - len(failed)}/{len(imgs)} pictures")
        found = st.session_state.get("sc_rows")
        if found is not None:
            if not found:
                st.warning(L("ไม่พบรหัสวิชาคู่กับเวลาเรียนในรูปนี้", "No course codes with class times found."))
            else:
                if st.session_state.get("sc_note"):
                    st.caption(st.session_state["sc_note"] + L(f" · พบ {len(found)} คาบ", f" · {len(found)} classes found"))
                in_term = set(df[(df["academic_year"] == s_year) & (df["term"] == s_term)]["course_code"])
                anywhere = set(df[df["status"] != "passed"]["course_code"])
                tbl = pd.DataFrame(found)
                tbl["action"] = tbl["code"].map(lambda c: L("ใส่เวลา", "set time") if c in in_term else
                                                L("ย้ายมาเทอมนี้", "move here") if c in anywhere else
                                                L("เพิ่มวิชาใหม่", "add course"))
                tbl = st.data_editor(
                    tbl, hide_index=True, width="stretch", key="sc_edit", num_rows="dynamic",
                    column_order=["action", "code", "name", "day", "start", "end", "room"],
                    disabled=["action"],
                    column_config={
                        "action": L("จะทำอะไร", "Action"), "code": L("รหัส", "Code"),
                        "name": st.column_config.TextColumn(L("ชื่อวิชา", "Course"), width="medium"),
                        "day": st.column_config.SelectboxColumn(L("วัน", "Day"), options=db.DAYS, required=False),
                        "start": L("เริ่ม", "Start"), "end": L("เลิก", "End"), "room": L("ห้อง", "Room")})
                no_day = tbl["day"].fillna("").eq("").sum()
                if no_day:
                    st.warning(L(f"มี {no_day} แถวที่ยังไม่มีวัน เลือกวันในตารางก่อนบันทึก",
                                 f"{no_day} rows have no day yet; pick one in the table first."))
                if st.button(L(f"บันทึกลงเทอม {s_term}/{s_year}", f"Save to term {s_term}/{s_year}"), type="primary",
                             icon=":material/save:", disabled=bool(no_day) or tbl.empty):
                    timed, moved, added = db.apply_timetable(student, s_year, s_term, tbl.fillna("").to_dict("records"))
                    st.session_state.pop("sc_rows", None)
                    st.session_state.pop("sc_note", None)
                    st.session_state["tt_term"] = f"{s_year}/{s_term}"
                    st.toast(L(f"ใส่เวลา {timed} · ย้ายมา {moved} · เพิ่มใหม่ {added}",
                               f"Timed {timed} · moved {moved} · added {added}"), icon=":material/check_circle:")
                    st.rerun()


# ------------------------------------------------------------------ tab: timetable
with tab_time:
    scan_timetable()
    terms = df[(df["academic_year"] != "") & df["status"].isin(["studying", "planned"])]
    options = sorted({f"{r.academic_year}/{r.term}" for r in terms.itertuples()})
    if not options:
        st.info(L("ยังไม่มีวิชาที่กำลังเรียนหรือวางแผนไว้", "No studying or planned courses yet."))
    else:
        cur = df[df["status"] == "studying"]
        default = f"{cur.iloc[0]['academic_year']}/{cur.iloc[0]['term']}" if not cur.empty else options[0]
        default = default if default in options else options[0]

        def term_name(o):
            y, t = o.split("/")
            return f"{TERM_LABEL[st.session_state.lang].get(t, t)}/{y}"

        chosen_term = st.segmented_control(L("เทอม", "Term"), options, default=default, key="tt_term",
                                           format_func=term_name) or default
        y, t = chosen_term.split("/")
        rows = df[(df["academic_year"] == y) & (df["term"] == t)].to_dict("records")
        left, right = st.columns([1, 2.6])
        with left, st.container(border=True):
            st.markdown("**" + L("ใส่เวลาเรียน", "Set a class time") + "**")
            course = st.selectbox(L("วิชา", "Course"), rows, format_func=lambda r: f"{r['course_code']} {r['course_name']}")
            day_names = {day_label(x): x for x in db.DAYS}
            day = day_names[st.selectbox(L("วัน", "Day"), list(day_names),
                                         index=db.DAYS.index(course["day_of_week"]) if course and course["day_of_week"] in db.DAYS else 0)]
            a, b = st.columns(2)
            t0 = a.time_input(L("เริ่ม", "Start"), time(9, 0), step=1800)
            t1 = b.time_input(L("เลิก", "End"), time(12, 0), step=1800)
            room = st.text_input(L("ห้อง (ถ้ามี)", "Room (optional)"), course["building"] if course else "")
            if st.button(L("บันทึกเวลา", "Save time"), type="primary", width="stretch", disabled=course is None,
                         icon=":material/schedule:"):
                if t1 <= t0:
                    st.error(L("เวลาเลิกต้องหลังเวลาเริ่ม", "End must be after start"))
                else:
                    db.set_time(course["plan_id"], day, t0.strftime("%H:%M"), t1.strftime("%H:%M"), room.strip())
                    st.rerun()
        with right:
            clash = db.clashes([r for r in rows if r["day_of_week"]])
            html = grid(rows, DAY_LABEL[st.session_state.lang], {x["plan_id"] for pair in clash for x in pair}, dark=DARK)
            if html:
                st.html(html)
            else:
                st.info(L("ยังไม่ได้ใส่เวลาเรียนของเทอมนี้ ใช้ฟอร์มด้านซ้าย",
                          "No class times for this term yet. Use the form on the left."))
            for a_, b_ in clash:
                st.error(L("เวลาชน", "Time clash") + f": {a_['course_code']} ({a_['start_time']}–{a_['end_time']}) ↔ "
                         f"{b_['course_code']} ({b_['start_time']}–{b_['end_time']}), {day_label(a_['day_of_week'])}",
                         icon=":material/error:")
            missing = [r["course_code"] for r in rows if not r["day_of_week"]]
            cr = sum(r["credits"] for r in rows)
            st.caption(L(f"รวม {cr} หน่วยกิต", f"{cr} credits")
                       + (L(" · ยังไม่ได้ใส่เวลา: ", " · no time yet: ") + ", ".join(missing) if missing else ""))

# ------------------------------------------------------------------ tab: add manually
with tab_add:
    with st.form("add_course", clear_on_submit=True):
        c1, c2, c3 = st.columns([1, 2.4, 0.8])
        code = c1.text_input(L("รหัสวิชา", "Course code"), placeholder="CS101")
        name = c2.text_input(L("ชื่อวิชา", "Course name"))
        credits = c3.number_input(L("หน่วยกิต", "Credits"), 0, 12, 3)
        c1, c2, c3, c4, c5 = st.columns(5)
        cat = c1.text_input(L("หมวด", "Group"), placeholder=L("เช่น วิชาเอก", "e.g. Major"))
        year = c2.selectbox(L("ปีการศึกษา", "Academic year"), [str(v) for v in range(entry_year, entry_year + 6)])
        term_names = TERM_LABEL[st.session_state.lang]
        term = {v: k for k, v in term_names.items()}[c3.selectbox(L("เทอม", "Term"), list(term_names.values()))]
        status_names = {status_label(x): x for x in db.STATUSES}
        status = status_names[c4.selectbox(L("สถานะ", "Status"), list(status_names), index=2)]
        grade = c5.selectbox(L("เกรด", "Grade"), db.GRADES)
        if st.form_submit_button(L("เพิ่มลงแผน", "Add to plan"), type="primary", icon=":material/add:"):
            if not code.strip() or not name.strip():
                st.error(L("ใส่รหัสและชื่อวิชาก่อน", "Enter a course code and name"))
            else:
                db.add_courses(student, [{"course_code": code.strip().upper(), "course_name": name.strip(),
                                          "credits": int(credits), "category": cat.strip(), "academic_year": year,
                                          "term": term, "status": status, "grade": "" if grade == "-" else grade}])
                st.toast(L(f"เพิ่ม {code.strip().upper()} แล้ว", f"Added {code.strip().upper()}"), icon=":material/check_circle:")
                st.rerun()
    st.caption(L("ใส่วัน-เวลาเรียนได้ที่แท็บ ตารางเรียน", "Set class times in the Timetable tab."))

st.caption(f"AI: Gemini ({DEFAULT_MODEL}) · " + L("ข้อมูลเก็บในเครื่องหรือแท็บของคุณ", "Data stays on your machine or tab"))
