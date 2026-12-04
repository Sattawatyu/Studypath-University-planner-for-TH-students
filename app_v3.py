"""Universal Study Planner: plan courses, grades and a weekly timetable for any Thai university.

Run:  streamlit run app_v3.py
AI import: upload the curriculum PDF, type faculty + major, and Gemini lists that major's courses.
"""
import json
import os
from datetime import time

import pandas as pd
import streamlit as st

from planner import db
from planner.ai_import import DEFAULT_MODEL, ImportError_, extract_courses
from planner.timetable import grid

st.set_page_config(page_title="Universal Study Planner", page_icon="🎓", layout="wide")
db.init()

# ------------------------------------------------------------------ language
if "lang" not in st.session_state:
    st.session_state.lang = "th"


def L(th, en):
    return th if st.session_state.lang == "th" else en


STATUS_LABEL = {"th": {"passed": "✅ เรียนแล้ว", "studying": "📖 กำลังเรียน", "planned": "🗓️ วางแผน"},
                "en": {"passed": "✅ Passed", "studying": "📖 Studying", "planned": "🗓️ Planned"}}
DAY_LABEL = {"th": dict(zip(db.DAYS, ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์", "อาทิตย์"])),
             "en": dict(zip(db.DAYS, ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]))}
TERM_LABEL = {"th": {"1": "เทอม 1", "2": "เทอม 2", "S": "ซัมเมอร์"}, "en": {"1": "Term 1", "2": "Term 2", "S": "Summer"}}


def status_label(code):
    return STATUS_LABEL[st.session_state.lang].get(code, code)


def day_label(code):
    return DAY_LABEL[st.session_state.lang].get(code, code)


def gemini_key():
    """The app's built-in key (Streamlit secrets or env) unless the student typed their own."""
    own = st.session_state.get("own_key", "").strip()
    if own:
        return own, "own"
    try:
        key = st.secrets.get("GEMINI_API_KEY", "")
    except Exception:                               # no secrets.toml
        key = ""
    key = key or os.environ.get("GEMINI_API_KEY", "")
    return key, ("app" if key else "none")


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    lang = st.segmented_control("Language", ["th", "en"], default=st.session_state.lang, key="lang_pick",
                                format_func={"th": "🇹🇭 ไทย", "en": "🇬🇧 English"}.get, label_visibility="collapsed")
    if lang and lang != st.session_state.lang:
        st.session_state.lang = lang
        st.rerun()

    st.title("🎓 Study Planner")
    profiles = db.profiles()
    names = [p["student_name"] for p in profiles]
    if "_goto" in st.session_state:
        st.session_state["profile"] = st.session_state.pop("_goto")
    if st.session_state.get("profile") not in names:
        st.session_state.pop("profile", None)
    student = st.selectbox(L("โปรไฟล์", "Profile"), names, key="profile") if names else None

    with st.expander(L("➕ สร้างโปรไฟล์ใหม่", "➕ New profile"), expanded=not names):
        with st.form("new_profile", clear_on_submit=True, border=False):
            n_name = st.text_input(L("ชื่อ", "Name"))
            n_uni = st.text_input(L("มหาวิทยาลัย", "University"))
            n_fac = st.text_input(L("คณะ", "Faculty"))
            n_major = st.text_input(L("สาขาวิชา", "Major"))
            c1, c2 = st.columns(2)
            n_entry = c1.number_input(L("ปีที่เข้า (พ.ศ.)", "Entry year (B.E.)"), 2550, 2600, db.this_year_be())
            n_target = c2.number_input(L("หน่วยกิตที่ต้องเรียน", "Credits to graduate"), 1, 300, 130)
            if st.form_submit_button(L("สร้างโปรไฟล์", "Create profile"), type="primary", width="stretch"):
                if not n_name.strip():
                    st.error(L("กรุณาใส่ชื่อ", "Please enter a name"))
                elif db.add_profile(n_name.strip(), n_uni.strip(), n_fac.strip(), n_major.strip(),
                                    db.this_year_be() - int(n_entry) + 1, n_entry, n_target):
                    st.session_state["_goto"] = n_name.strip()
                    st.rerun()
                else:
                    st.error(L("ชื่อนี้มีอยู่แล้ว", "That name already exists"))

    with st.expander(L("📂 เปิดไฟล์แผนที่บันทึกไว้", "📂 Open a saved plan"), expanded=db.ON_CLOUD and not names):
        up = st.file_uploader(L("ไฟล์ .json จากแอปนี้", ".json file from this app"), type=["json"], key="restore")
        if up is not None and st.button(L("เปิดแผนนี้", "Open this plan"), width="stretch"):
            try:
                st.session_state["_goto"] = db.import_profile(up.getvalue())
                st.rerun()
            except (ValueError, KeyError, json.JSONDecodeError) as err:
                st.error(L("เปิดไฟล์ไม่ได้: ", "Could not open the file: ") + str(err))

    if student:
        st.download_button(L("💾 ดาวน์โหลดแผน (.json)", "💾 Download plan (.json)"), db.export_profile(student),
                           file_name=f"study-plan-{student}.json", mime="application/json", type="primary",
                           width="stretch")
    if not db.ON_CLOUD and not os.environ.get("PLANNER_DB"):
        st.caption(L("📁 ข้อมูลบันทึกอัตโนมัติที่", "📁 Saved automatically to"))
        st.code(str(db.LOCAL_DB), language=None, wrap_lines=True)
        if os.name == "nt" and st.button(L("เปิดโฟลเดอร์ข้อมูล", "Open data folder"), width="stretch"):
            os.startfile(db.LOCAL_DB.parent)
    if db.ON_CLOUD:
        st.caption(L("🔒 ข้อมูลของคุณแยกจากคนอื่น และอยู่แค่ในแท็บนี้ ดาวน์โหลดแผนเก็บไว้ แล้วเปิดไฟล์ได้ครั้งหน้า",
                     "🔒 Your data is private to this tab. Download the plan to keep it and open it next time."))

if not student:
    st.title(L("🎓 วางแผนการเรียนได้ทุกมหาวิทยาลัย", "🎓 Plan your degree, any Thai university"))
    st.markdown(L("เริ่มได้ใน 3 ขั้นตอน", "Get started in 3 steps"))
    cols = st.columns(3)
    for col, (icon, th, en) in zip(cols, [
            ("👤", "**สร้างโปรไฟล์** ที่แถบด้านซ้าย ใส่คณะและสาขา",
             "**Create a profile** in the sidebar with your faculty and major"),
            ("🤖", "**อัปโหลด PDF หลักสูตร** แล้วให้ AI ดึงรายวิชาของสาขาให้อัตโนมัติ",
             "**Upload the curriculum PDF** and let AI pull your major's courses"),
            ("🗓️", "**ใส่เกรดและเวลาเรียน** ดู GPAX หน่วยกิตที่เหลือ และตารางเรียนรายสัปดาห์",
             "**Add grades and class times** to see GPAX, credits left and a weekly timetable")]):
        with col.container(border=True):
            st.markdown(f"### {icon}")
            st.markdown(L(th, en))
    st.stop()

prof = next(p for p in profiles if p["student_name"] == student)
entry_year = int(prof.get("entry_year") or db.this_year_be())

with st.sidebar:
    with st.expander(L("⚙️ ตั้งค่าโปรไฟล์", "⚙️ Profile settings")):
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
        if st.button(L("🗑️ ลบโปรไฟล์", "🗑️ Delete profile"), disabled=not sure, width="stretch"):
            db.delete_profile(student)
            st.rerun()

# ------------------------------------------------------------------ header + metrics
df = db.plan(student)
target = int(prof.get("target_credits") or 130)
passed_cr = int(df.loc[df["status"] == "passed", "credits"].sum())
studying_cr = int(df.loc[df["status"] == "studying", "credits"].sum())
planned_cr = int(df["credits"].sum())
gpax, gpax_cr = db.gpax(df)

head = st.container(horizontal=True, vertical_alignment="center")
if prof.get("profile_pic"):
    head.image(prof["profile_pic"], width=72)
with head.container(gap=None):
    st.title(student)
    since = L(f"เข้าปี {entry_year}", f"entered {entry_year}")
    sub = " · ".join(x for x in [prof.get("major"), prof.get("faculty"), prof.get("university")] if x)
    st.caption(f"{sub} · {since}" if sub else since)

with st.container(horizontal=True):
    st.metric(L("หน่วยกิตที่ผ่าน", "Credits passed"), f"{passed_cr} / {target}", border=True)
    st.metric("GPAX", f"{gpax:.2f}" if gpax_cr else "–", border=True,
              help=L(f"คิดจาก {gpax_cr} หน่วยกิตที่มีเกรด A–F", f"From {gpax_cr} credits graded A–F"))
    st.metric(L("กำลังเรียน", "Studying now"), f"{studying_cr} " + L("นก.", "cr"), border=True)
    st.metric(L("ทั้งแผน", "Whole plan"), f"{planned_cr} / {target}", border=True,
              delta=(L(f"ขาดอีก {target - planned_cr}", f"{target - planned_cr} short") if planned_cr < target else None),
              delta_color="off", delta_arrow="off")
st.progress(min(passed_cr / target, 1.0) if target else 0.0,
            text=L(f"เรียนจบไปแล้ว {passed_cr / target:.0%}", f"{passed_cr / target:.0%} of the degree done") if target else "")

tab_plan, tab_ai, tab_time, tab_add = st.tabs([
    L("📋 แผนการเรียน", "📋 Study plan"), L("🤖 ดึงวิชาจาก PDF (AI)", "🤖 Import from PDF (AI)"),
    L("🗓️ ตารางเรียน", "🗓️ Timetable"), L("➕ เพิ่มวิชาเอง", "➕ Add a course")])

# ------------------------------------------------------------------ tab: plan
with tab_plan:
    if df.empty:
        st.info(L("ยังไม่มีวิชาในแผน ไปที่แท็บ **🤖 ดึงวิชาจาก PDF** เพื่อให้ AI ใส่ให้ หรือ **➕ เพิ่มวิชาเอง**",
                  "No courses yet. Use **🤖 Import from PDF** to let AI fill them in, or **➕ Add a course**."))
    else:
        st.caption(L("แก้ได้ในตารางเลย (สถานะ เกรด เทอม ฯลฯ) ลบแถวได้โดยเลือกแถวแล้วกดถังขยะ เสร็จแล้วกด **บันทึก**",
                     "Edit straight in the table (status, grade, term…). Select rows and use the bin to delete. "
                     "Press **Save** when done."))
        show = st.pills(L("แสดง", "Show"), db.STATUSES, selection_mode="multi", default=db.STATUSES,
                        format_func=status_label, key="plan_filter")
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
        if st.button(L("💾 บันทึกการแก้ไข", "💾 Save changes"), type="primary"):
            db.save_plan(student, view, edited.assign(status=edited["status"].fillna("planned")))
            st.toast(L("บันทึกแล้ว", "Saved"), icon="✅")
            st.rerun()

        per = df[df["academic_year"] != ""].copy()
        if not per.empty:
            st.subheader(L("หน่วยกิตต่อเทอม", "Credits per term"))
            per["term_label"] = per["academic_year"] + "/" + per["term"].replace("", "?")
            chart = per.pivot_table(index="term_label", columns="status", values="credits", aggfunc="sum").fillna(0)
            chart.columns = [status_label(c) for c in chart.columns]
            st.bar_chart(chart, stack=True, height=260, x_label="", y_label=L("หน่วยกิต", "Credits"))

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
        with st.expander("🔑 AI key" + (" ✓" if source != "none" else "")):
            if source == "app":
                st.caption(L("ใช้ Gemini key ของแอปอยู่ ถ้าโควตาเต็มใส่ key ของตัวเองด้านล่างได้",
                             "Using the app's Gemini key. Paste your own below if the quota runs out."))
            else:
                st.caption(L("ขอ key ฟรีได้ที่ aistudio.google.com/apikey", "Get a free key at aistudio.google.com/apikey"))
            st.text_input(L("Gemini API key ของคุณ (ไม่บังคับ)", "Your Gemini API key (optional)"), type="password",
                          key="own_key", help=L("เก็บไว้แค่ในแท็บนี้ ไม่ได้บันทึกลงไฟล์", "Kept in this tab only, never saved"))
        go = st.button(L("🤖 ให้ AI ดึงรายวิชา", "🤖 Pull the courses"), type="primary", width="stretch",
                       disabled=pdf is None or not major.strip() or source == "none")
        if source == "none":
            st.warning(L("ต้องมี Gemini API key ก่อน (เปิด 🔑 AI key ด้านบน)", "A Gemini API key is needed (open 🔑 AI key above)."))

    if go:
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
                st.caption("ℹ️ " + res["note"])
            pick = pd.DataFrame(res["courses"])
            pick.insert(0, "add", ~pick["code"].isin(have))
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
            if c1.button(L(f"➕ เพิ่ม {len(chosen)} วิชาลงแผน", f"➕ Add {len(chosen)} courses to the plan"),
                         type="primary", disabled=chosen.empty, width="stretch"):
                db.add_courses(student, [{"course_code": r.code, "course_name": r.name, "credits": int(r.credits),
                                          "category": r.category, "academic_year": r.academic_year, "term": r.term,
                                          "status": "planned", "grade": ""} for r in chosen.itertuples()])
                if set_target and need:
                    db.update_profile(student, target_credits=int(need))
                st.session_state.pop("ai_result", None)
                st.toast(L(f"เพิ่ม {len(chosen)} วิชาแล้ว", f"Added {len(chosen)} courses"), icon="🎉")
                st.rerun()
            st.caption(L("⚠️ AI อาจอ่านผิดได้ ตรวจกับเล่มหลักสูตรก่อนลงทะเบียน",
                         "⚠️ AI can misread. Check against the curriculum before you register."))

# ------------------------------------------------------------------ tab: timetable
with tab_time:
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
            day = st.selectbox(L("วัน", "Day"), db.DAYS, format_func=day_label,
                               index=db.DAYS.index(course["day_of_week"]) if course and course["day_of_week"] in db.DAYS else 0)
            a, b = st.columns(2)
            t0 = a.time_input(L("เริ่ม", "Start"), time(9, 0), step=1800)
            t1 = b.time_input(L("เลิก", "End"), time(12, 0), step=1800)
            room = st.text_input(L("ห้อง (ถ้ามี)", "Room (optional)"), course["building"] if course else "")
            if st.button(L("บันทึกเวลา", "Save time"), type="primary", width="stretch", disabled=course is None):
                if t1 <= t0:
                    st.error(L("เวลาเลิกต้องหลังเวลาเริ่ม", "End must be after start"))
                else:
                    db.set_time(course["plan_id"], day, t0.strftime("%H:%M"), t1.strftime("%H:%M"), room.strip())
                    st.rerun()
        with right:
            clash = db.clashes([r for r in rows if r["day_of_week"]])
            html = grid(rows, DAY_LABEL[st.session_state.lang], {x["plan_id"] for pair in clash for x in pair})
            if html:
                st.html(html)
            else:
                st.info(L("ยังไม่ได้ใส่เวลาเรียนของเทอมนี้ ใช้ฟอร์มด้านซ้าย",
                          "No class times for this term yet. Use the form on the left."))
            for a_, b_ in clash:
                st.error(L("เวลาชน", "Time clash") + f": {a_['course_code']} ({a_['start_time']}–{a_['end_time']}) ↔ "
                         f"{b_['course_code']} ({b_['start_time']}–{b_['end_time']}), {day_label(a_['day_of_week'])}",
                         icon="⛔")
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
        term = c3.selectbox(L("เทอม", "Term"), db.TERMS, format_func=TERM_LABEL[st.session_state.lang].get)
        status = c4.selectbox(L("สถานะ", "Status"), db.STATUSES, format_func=status_label, index=2)
        grade = c5.selectbox(L("เกรด", "Grade"), db.GRADES)
        if st.form_submit_button(L("➕ เพิ่มลงแผน", "➕ Add to plan"), type="primary"):
            if not code.strip() or not name.strip():
                st.error(L("ใส่รหัสและชื่อวิชาก่อน", "Enter a course code and name"))
            else:
                db.add_courses(student, [{"course_code": code.strip().upper(), "course_name": name.strip(),
                                          "credits": int(credits), "category": cat.strip(), "academic_year": year,
                                          "term": term, "status": status, "grade": "" if grade == "-" else grade}])
                st.toast(L(f"เพิ่ม {code.strip().upper()} แล้ว", f"Added {code.strip().upper()}"), icon="✅")
                st.rerun()
    st.caption(L("ใส่วัน-เวลาเรียนได้ที่แท็บ 🗓️ ตารางเรียน", "Set class times in the 🗓️ Timetable tab."))

st.caption(f"AI: Gemini ({DEFAULT_MODEL}) · " + L("ข้อมูลเก็บในเครื่องหรือแท็บของคุณ", "Data stays on your machine or tab"))
