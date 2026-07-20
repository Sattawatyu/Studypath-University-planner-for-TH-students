import streamlit as st
import sqlite3
import pandas as pd

# ---------------------------------
# 1. ระบบจัดการภาษา (Translation Dictionary)
# ---------------------------------
translations = {
    'th': {
        'app_title': '🌍 ระบบจัดตารางเรียนอิสระ',
        'sidebar_title': '👤 โปรไฟล์นักศึกษา',
        'welcome': '👋 ยินดีต้อนรับ! เริ่มต้นด้วยการสร้างโปรไฟล์ด้านล่างเลยครับ',
        'select_profile': 'เลือกโปรไฟล์เพื่อใช้งาน:',
        'no_pic': '📸 ยังไม่มีรูปโปรไฟล์',
        'faculty': 'คณะ',
        'major': 'สาขา',
        'year': 'ชั้นปี',
        'goal_credits': 'เป้าหมาย:',
        'upload_pic': '🖼️ อัปโหลด/เปลี่ยนรูปโปรไฟล์',
        'choose_pic': 'เลือกรูปภาพ (PNG, JPG, JPEG)',
        'save_pic': '💾 บันทึกรูปโปรไฟล์',
        'pic_success': 'อัปเดตรูปโปรไฟล์สำเร็จ!',
        'edit_goal': '🎯 ตั้งค่าเป้าหมายหน่วยกิต',
        'target_input': 'หน่วยกิตเป้าหมาย (Goal):',
        'save_goal': '💾 บันทึกเป้าหมาย',
        'goal_success': 'อัปเดตเป้าหมายหน่วยกิตเรียบร้อย!',
        'create_profile': '➕ สร้างโปรไฟล์ใหม่ (พิมพ์อิสระ)',
        'profile_name': 'ชื่อโปรไฟล์/ชื่อนักศึกษา:',
        'faculty_input': 'คณะ (เช่น วิทยาศาสตร์, บริหาร):',
        'major_input': 'สาขาวิชา:',
        'year_input': 'ชั้นปี (เช่น ปี 1, ปี 3):',
        'save_profile': 'บันทึกโปรไฟล์',
        'create_success': 'สร้างโปรไฟล์ {} สำเร็จ!',
        'create_error': 'ชื่อโปรไฟล์นี้มีในระบบแล้วจ้า',
        'del_profile_menu': '⚙️ ลบโปรไฟล์ปัจจุบัน',
        'del_warning': '⚠️ **ลบโปรไฟล์ถาวร**',
        'btn_delete': '🗑️ ลบโปรไฟล์นี้',
        'del_success': 'ลบข้อมูลทั้งหมดเรียบร้อย!',
        'plan_title': '🎓 แผนการเรียนของ:',
        'tab1': '📝 เพิ่มรายวิชา',
        'tab2': '✏️ แก้ไข/ลบข้อมูล',
        'tab3': '🗓️ สรุปตารางเรียน',
        'add_header': '📌 กรอกข้อมูลรายวิชาที่ต้องการเรียน',
        'add_caption': 'สามารถพิมพ์รหัสวิชา ชื่อวิชา และรายละเอียดต่างๆ ได้อย่างอิสระ',
        'c_code': 'รหัสวิชา:',
        'c_name': 'ชื่อวิชา:',
        'c_credits': 'หน่วยกิต:',
        'c_category': 'หมวดหมู่ (เช่น แกน, เลือก):',
        'c_term': 'เทอม (เช่น 1, 2, Summer):',
        'c_year': 'ปีการศึกษา:',
        'c_status': 'สถานะ:',
        'stat_options': ["กำลังเรียน", "เรียนแล้ว", "แผนในอนาคต"],
        'c_grade': 'เกรด (ถ้ามี):',
        'c_day': 'วันเรียน:',
        'day_options': ["-", "จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์", "อาทิตย์"],
        'c_start': 'เวลาเริ่ม',
        'c_end': 'เวลาเลิก',
        'c_sec': 'เซคชั่น:',
        'c_bldg': 'ตึก/ห้องเรียน:',
        'btn_save_course': '✅ บันทึกรายวิชาลงแผน',
        'err_course': 'กรุณากรอกรหัสวิชาและชื่อวิชาให้ครบถ้วน',
        'succ_course': 'บันทึกวิชา {} สำเร็จ!',
        'filter_cat': '🔍 กรองตามหมวดหมู่:',
        'filter_term2': '🔍 กรองตามเทอม/ปีการศึกษา:',
        'edit_header': '🛠️ แก้ไขและลบข้อมูลแบบตาราง (Excel Style)',
        'edit_desc': '''
        * **วิธีแก้ไข:** ดับเบิ้ลคลิกที่ช่องใดก็ได้ในตารางเพื่อพิมพ์แก้ข้อมูลได้เลย
        * **วิธีเพิ่ม:** เลื่อนไปแถวล่างสุดเพื่อพิมพ์แถวใหม่
        * **วิธีลบ:** คลิกเลือกแถว (คลิกที่กล่องด้านซ้ายสุด) แล้วกดไอคอน **ถังขยะ** มุมขวาบนของตาราง
        * ⚠️ แก้ไขเสร็จแล้ว **อย่าลืมกดปุ่มบันทึกด้านล่าง**
        ''',
        'btn_save_edit': '💾 บันทึกการเปลี่ยนแปลงที่แสดงอยู่',
        'succ_edit': 'บันทึกการแก้ไขตารางเรียบร้อยแล้ว!',
        'no_course_data': 'ยังไม่มีข้อมูลรายวิชาในระบบ หรือไม่มีข้อมูลตรงกับฟิลเตอร์',
        'sum_header': '🗓️ ภาพรวมแผนการเรียนและตารางเรียน',
        'progress_text': 'ความคืบหน้า: เก็บไปแล้ว {} / {} นก. ({}%)',
        'total_c': '📚 หน่วยกิตในแผนทั้งหมด',
        'pass_c': '✅ หน่วยกิตที่ผ่านแล้ว',
        'filter_term': 'เลือกดูตารางเรียนตามเทอม/ปีการศึกษา:',
        'no_sched_data': 'ไม่มีวิชาที่มีการระบุวัน-เวลาเรียนเพื่อแสดงในตาราง',
        'no_data': 'ยังไม่มีข้อมูล',
        'welcome_main': 'ยินดีต้อนรับสู่ระบบจัดตารางเรียนอิสระ 🌍',
        'welcome_sub': '👈 กรุณาสร้างโปรไฟล์นักศึกษาใหม่ที่เมนูด้านซ้ายเพื่อเริ่มต้นใช้งานครับ'
    },
    'en': {
        'app_title': '🌍 Universal Study Planner',
        'sidebar_title': '👤 Student Profile',
        'welcome': '👋 Welcome! Start by creating a profile below.',
        'select_profile': 'Select profile to use:',
        'no_pic': '📸 No profile picture',
        'faculty': 'Faculty',
        'major': 'Major',
        'year': 'Year',
        'goal_credits': 'Goal:',
        'upload_pic': '🖼️ Upload/Change Picture',
        'choose_pic': 'Choose an image (PNG, JPG, JPEG)',
        'save_pic': '💾 Save Picture',
        'pic_success': 'Profile picture updated successfully!',
        'edit_goal': '🎯 Set Target Credits',
        'target_input': 'Target Credits (Goal):',
        'save_goal': '💾 Save Goal',
        'goal_success': 'Target credits updated successfully!',
        'create_profile': '➕ Create New Profile',
        'profile_name': 'Profile / Student Name:',
        'faculty_input': 'Faculty (e.g. Science, Business):',
        'major_input': 'Major:',
        'year_input': 'Year (e.g. 1st Year, 3rd Year):',
        'save_profile': 'Save Profile',
        'create_success': 'Profile {} created successfully!',
        'create_error': 'This profile name already exists.',
        'del_profile_menu': '⚙️ Delete Current Profile',
        'del_warning': '⚠️ **Permanent Deletion**',
        'btn_delete': '🗑️ Delete this profile',
        'del_success': 'All data deleted successfully!',
        'plan_title': '🎓 Study Plan for:',
        'tab1': '📝 Add Course',
        'tab2': '✏️ Edit/Delete Data',
        'tab3': '🗓️ Schedule & Summary',
        'add_header': '📌 Enter Course Details',
        'add_caption': 'You can freely type course codes, names, and details.',
        'c_code': 'Course Code:',
        'c_name': 'Course Name:',
        'c_credits': 'Credits:',
        'c_category': 'Category (e.g. Core, Elective):',
        'c_term': 'Term (e.g. 1, 2, Summer):',
        'c_year': 'Academic Year:',
        'c_status': 'Status:',
        'stat_options': ["Studying", "Passed", "Planned"],
        'c_grade': 'Grade (if any):',
        'c_day': 'Day:',
        'day_options': ["-", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        'c_start': 'Start Time',
        'c_end': 'End Time',
        'c_sec': 'Section:',
        'c_bldg': 'Building/Room:',
        'btn_save_course': '✅ Save Course to Plan',
        'err_course': 'Please enter both Course Code and Course Name.',
        'succ_course': 'Course {} saved successfully!',
        'filter_cat': '🔍 Filter by Category:',
        'filter_term2': '🔍 Filter by Term/Year:',
        'edit_header': '🛠️ Edit and Delete Data (Excel Style)',
        'edit_desc': '''
        * **To Edit:** Double-click any cell in the table to modify.
        * **To Add:** Scroll to the bottom to type in a new row.
        * **To Delete:** Select a row (checkbox on the left) and click the **Trash** icon at the top right.
        * ⚠️ **Do not forget to click the Save button below after editing!**
        ''',
        'btn_save_edit': '💾 Save Visible Changes',
        'succ_edit': 'Table changes saved successfully!',
        'no_course_data': 'No course data found matching the filters.',
        'sum_header': '🗓️ Overview & Schedule',
        'progress_text': 'Progress: Earned {} / {} Credits ({}%)',
        'total_c': '📚 Total Planned Credits',
        'pass_c': '✅ Total Passed Credits',
        'filter_term': 'Filter schedule by Term/Academic Year:',
        'no_sched_data': 'No courses with specified day/time to display.',
        'no_data': 'No data available.',
        'welcome_main': 'Welcome to Universal Study Planner 🌍',
        'welcome_sub': '👈 Please create a student profile on the left menu to get started.'
    }
}

col_mapping = {
    'th': {
        'plan_id': 'plan_id', 'category': 'หมวดหมู่', 'course_code': 'รหัสวิชา', 'course_name': 'ชื่อวิชา',
        'credits': 'หน่วยกิต', 'term': 'เทอม', 'academic_year': 'ปีการศึกษา',
        'status': 'สถานะ', 'grade': 'เกรด', 'day_of_week': 'วัน',
        'start_time': 'เวลาเริ่ม', 'end_time': 'เวลาเลิก', 'section': 'เซคชั่น', 'building': 'ตึก/ห้องเรียน'
    },
    'en': {
        'plan_id': 'plan_id', 'category': 'Category', 'course_code': 'Course Code', 'course_name': 'Course Name',
        'credits': 'Credits', 'term': 'Term', 'academic_year': 'Academic Year',
        'status': 'Status', 'grade': 'Grade', 'day_of_week': 'Day',
        'start_time': 'Start Time', 'end_time': 'End Time', 'section': 'Section', 'building': 'Building/Room'
    }
}

# ---------------------------------
# 2. ฟังก์ชัน Pop-up แจ้งเตือน (แยกภาษา)
# ---------------------------------
@st.dialog("✨ แจ้งเตือน")
def _show_success_popup_th(msg):
    st.success(msg)
    if st.button("ตกลง", use_container_width=True):
        st.rerun()

@st.dialog("✨ Notification")
def _show_success_popup_en(msg):
    st.success(msg)
    if st.button("OK", use_container_width=True):
        st.rerun()

def show_success_popup(msg, lang):
    if lang == 'th':
        _show_success_popup_th(msg)
    else:
        _show_success_popup_en(msg)

# ---------------------------------
# 3. ฟังก์ชันจัดการฐานข้อมูล
# ---------------------------------
DB_FILE = 'study_planner_v3.db'

def get_db_connection():
    return sqlite3.connect(DB_FILE, check_same_thread=False)

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS profiles (student_name TEXT PRIMARY KEY, faculty TEXT, major TEXT, student_year TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS study_plans (
                    plan_id INTEGER PRIMARY KEY AUTOINCREMENT, student_name TEXT, course_code TEXT, course_name TEXT,
                    credits INTEGER, category TEXT, term TEXT, academic_year TEXT, status TEXT, grade TEXT,
                    day_of_week TEXT, start_time TEXT, end_time TEXT, section TEXT, building TEXT)''')
    
    c.execute("PRAGMA table_info(profiles)")
    profile_cols = [col[1] for col in c.fetchall()]
    if 'profile_pic' not in profile_cols: c.execute("ALTER TABLE profiles ADD COLUMN profile_pic BLOB")
    if 'target_credits' not in profile_cols: c.execute("ALTER TABLE profiles ADD COLUMN target_credits INTEGER DEFAULT 135")
    
    conn.commit()
    conn.close()

def add_profile(name, faculty, major, year, target_credits):
    conn = get_db_connection()
    c = conn.cursor()
    try:
        c.execute('INSERT INTO profiles (student_name, faculty, major, student_year, target_credits) VALUES (?, ?, ?, ?, ?)', 
                  (name, faculty, major, year, target_credits))
        conn.commit()
        success = True
    except sqlite3.IntegrityError:
        success = False
    conn.close()
    return success

def update_profile_pic(name, pic_bytes):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('UPDATE profiles SET profile_pic = ? WHERE student_name = ?', (pic_bytes, name))
    conn.commit()
    conn.close()

def update_profile_goal(name, target_credits):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('UPDATE profiles SET target_credits = ? WHERE student_name = ?', (target_credits, name))
    conn.commit()
    conn.close()

def delete_profile(name):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('DELETE FROM profiles WHERE student_name = ?', (name,))
    c.execute('DELETE FROM study_plans WHERE student_name = ?', (name,))
    conn.commit()
    conn.close()

def get_all_profiles():
    conn = get_db_connection()
    df = pd.read_sql_query('SELECT * FROM profiles', conn)
    conn.close()
    return df

def add_to_plan(student, code, name, credits, category, term, year, status, grade, day, start_t, end_t, section, building):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''INSERT INTO study_plans 
        (student_name, course_code, course_name, credits, category, term, academic_year, status, grade, day_of_week, start_time, end_time, section, building)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''', 
        (student, code, name, credits, category, term, year, status, grade, day, start_t, end_t, section, building))
    conn.commit()
    conn.close()

def get_student_plan(student, lang):
    conn = get_db_connection()
    query = '''SELECT plan_id, category, course_code, course_name, credits, term, academic_year, status, grade,
               day_of_week, start_time, end_time, section, building FROM study_plans WHERE student_name = ?'''
    df = pd.read_sql_query(query, conn, params=(student,))
    conn.close()
    return df.rename(columns=col_mapping[lang])

def save_edited_plan(student_name, orig_df, edited_df, lang):
    conn = get_db_connection()
    c = conn.cursor()
    
    inv_map = {v: k for k, v in col_mapping[lang].items()}
    orig_db = orig_df.rename(columns=inv_map)
    edit_db = edited_df.rename(columns=inv_map)
    
    orig_ids = set(orig_db['plan_id'].dropna().tolist())
    edit_ids = set(edit_db['plan_id'].dropna().tolist())
    deleted_ids = orig_ids - edit_ids
    
    for pid in deleted_ids:
        c.execute('DELETE FROM study_plans WHERE plan_id = ? AND student_name = ?', (pid, student_name))
        
    for _, row in edit_db.iterrows():
        pid = row.get('plan_id')
        if pd.notna(pid) and pid != "":
            c.execute('''UPDATE study_plans SET 
                course_code=?, course_name=?, credits=?, category=?, term=?, academic_year=?, 
                status=?, grade=?, day_of_week=?, start_time=?, end_time=?, section=?, building=?
                WHERE plan_id=? AND student_name=?''', 
                (str(row.get('course_code', '')), str(row.get('course_name', '')), int(row.get('credits', 3)), 
                 str(row.get('category', '')), str(row.get('term', '')), str(row.get('academic_year', '')), 
                 str(row.get('status', '')), str(row.get('grade', '')), str(row.get('day_of_week', '')), 
                 str(row.get('start_time', '')), str(row.get('end_time', '')), str(row.get('section', '')), 
                 str(row.get('building', '')), pid, student_name))
        else:
            c.execute('''INSERT INTO study_plans 
                (student_name, course_code, course_name, credits, category, term, academic_year, status, grade, day_of_week, start_time, end_time, section, building) 
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''', 
                (student_name, str(row.get('course_code', '')), str(row.get('course_name', '')), int(row.get('credits', 3)), 
                 str(row.get('category', '')), str(row.get('term', '')), str(row.get('academic_year', '')), str(row.get('status', '')), 
                 str(row.get('grade', '')), str(row.get('day_of_week', '')), str(row.get('start_time', '')), 
                 str(row.get('end_time', '')), str(row.get('section', '')), str(row.get('building', ''))))
    
    conn.commit()
    conn.close()

# ---------------------------------
# 4. ส่วน UI Streamlit
# ---------------------------------
st.set_page_config(page_title="Universal Study Planner", page_icon="🌍", layout="wide")
init_db()

if 'lang' not in st.session_state: st.session_state.lang = 'th'

lang_col1, lang_col2 = st.sidebar.columns(2)
if lang_col1.button("🇹🇭 ไทย", use_container_width=True): st.session_state.lang = 'th'
if lang_col2.button("🇬🇧 EN", use_container_width=True): st.session_state.lang = 'en'
st.sidebar.divider()

t = translations[st.session_state.lang]
t_cols = col_mapping[st.session_state.lang]

# ---------------- Sidebar ----------------
st.sidebar.title(t['sidebar_title'])
profiles_df = get_all_profiles()
profile_list = profiles_df['student_name'].tolist()
selected_profile = None

if not profile_list:
    st.sidebar.info(t['welcome'])
else:
    selected_profile = st.sidebar.selectbox(t['select_profile'], profile_list)
    profile_data = profiles_df[profiles_df['student_name'] == selected_profile].iloc[0]
    st.sidebar.divider()
    
    pic_bytes = profile_data.get('profile_pic')
    if pd.notna(pic_bytes) and pic_bytes is not None:
        st.sidebar.image(pic_bytes, use_column_width=True)
    else:
        st.sidebar.info(t['no_pic'])
        
    st.sidebar.markdown(f"**{t['faculty']}:** {profile_data['faculty']}")
    st.sidebar.markdown(f"**{t['major']}:** {profile_data['major']}")
    st.sidebar.markdown(f"**{t['year']}:** {profile_data['student_year']}")
    st.sidebar.markdown(f"**{t['goal_credits']}** {profile_data.get('target_credits', 135)} นก.")

st.sidebar.divider()

if selected_profile:
    with st.sidebar.expander(t['edit_goal']):
        new_goal = st.number_input(t['target_input'], min_value=1, value=int(profile_data.get('target_credits', 135)))
        if st.button(t['save_goal'], use_container_width=True):
            update_profile_goal(selected_profile, new_goal)
            show_success_popup(t['goal_success'], st.session_state.lang)

    with st.sidebar.expander(t['upload_pic']):
        uploaded_file = st.file_uploader(t['choose_pic'], type=['png', 'jpg', 'jpeg'])
        if uploaded_file is not None:
            if st.button(t['save_pic'], use_container_width=True):
                update_profile_pic(selected_profile, uploaded_file.read())
                show_success_popup(t['pic_success'], st.session_state.lang)

with st.sidebar.expander(t['create_profile']):
    with st.form("new_profile_form"):
        new_name = st.text_input(t['profile_name'])
        new_faculty = st.text_input(t['faculty_input'])
        new_major = st.text_input(t['major_input'])
        new_year = st.text_input(t['year_input'])
        new_target = st.number_input(t['target_input'], min_value=1, value=135)
        
        if st.form_submit_button(t['save_profile']):
            if new_name.strip() != "":
                if add_profile(new_name.strip(), new_faculty, new_major, new_year, new_target):
                    show_success_popup(t['create_success'].format(new_name), st.session_state.lang)
                else:
                    st.error(t['create_error'])

if selected_profile:
    with st.sidebar.expander(t['del_profile_menu']):
        st.markdown(t['del_warning'])
        if st.button(t['btn_delete'], use_container_width=True, type="primary"):
            delete_profile(selected_profile)
            show_success_popup(t['del_success'], st.session_state.lang)

# ---------------- Main UI ----------------
if selected_profile:
    st.title(f"{t['plan_title']} {selected_profile}")

    tab1, tab2, tab3 = st.tabs([t['tab1'], t['tab2'], t['tab3']])

    # ----- TAB 1: เพิ่มรายวิชา -----
    with tab1:
        st.subheader(t['add_header'])
        st.caption(t['add_caption'])
        
        with st.container(border=True):
            col1, col2, col3, col4 = st.columns([1, 2, 1, 1])
            with col1: course_code = st.text_input(t['c_code'])
            with col2: course_name = st.text_input(t['c_name'])
            with col3: credits = st.number_input(t['c_credits'], min_value=0, max_value=12, value=3)
            with col4: category = st.text_input(t['c_category'], value="Core")
            st.divider()
            
            c_term, c_year, c_stat, c_grade = st.columns(4)
            with c_term: term = st.text_input(t['c_term'], value="1")
            with c_year: year = st.text_input(t['c_year'], value="2569")
            with c_stat: status = st.selectbox(t['c_status'], t['stat_options'])
            with c_grade: grade = st.selectbox(t['c_grade'], ["-", "A", "B+", "B", "C+", "C", "D+", "D", "F", "W", "S", "U"])
            st.divider()
            
            st.markdown(f"🕒 **{t['c_day']}**")
            t1, t2, t3, t4, t5 = st.columns(5)
            with t1: day = st.selectbox(t['c_day'], t['day_options'])
            with t2: start_t = st.time_input(t['c_start'], value=None)
            with t3: end_t = st.time_input(t['c_end'], value=None)
            with t4: section = st.text_input(t['c_sec'], value="-")
            with t5: building = st.text_input(t['c_bldg'], value="-")
            
            st.write("")
            if st.button(t['btn_save_course'], type="primary", use_container_width=True):
                if course_code == "" or course_name == "":
                    st.error(t['err_course'])
                else:
                    s_time = start_t.strftime("%H:%M") if start_t else "-"
                    e_time = end_t.strftime("%H:%M") if end_t else "-"
                    add_to_plan(selected_profile, course_code, course_name, credits, category, term, year, status, grade, day, s_time, e_time, section, building)
                    show_success_popup(t['succ_course'].format(course_code), st.session_state.lang)

    # ----- TAB 2: แก้ไข/ลบข้อมูล + กรอง (แก้บั๊ก Key ซ้ำแล้ว) -----
    with tab2:
        st.subheader(t['edit_header'])
        st.markdown(t['edit_desc'])
        
        plan_df = get_student_plan(selected_profile, st.session_state.lang)
        if not plan_df.empty:
            c_cat = t_cols['category']
            c_term = t_cols['term']
            c_year = t_cols['academic_year']
            
            plan_df['term_year'] = plan_df[c_term] + "/" + plan_df[c_year]
            
            f1, f2 = st.columns(2)
            with f1: sel_cat = st.multiselect(t['filter_cat'], plan_df[c_cat].unique(), default=plan_df[c_cat].unique(), key="tab2_cat")
            with f2: sel_term = st.multiselect(t['filter_term2'], plan_df['term_year'].unique(), default=plan_df['term_year'].unique(), key="tab2_term")
            
            filtered_df = plan_df[(plan_df[c_cat].isin(sel_cat)) & (plan_df['term_year'].isin(sel_term))].drop(columns=['term_year'])
            
            edited_df = st.data_editor(
                filtered_df, 
                num_rows="dynamic", 
                use_container_width=True, 
                hide_index=True,
                column_config={"plan_id": None}
            )
            if st.button(t['btn_save_edit'], type="primary"):
                save_edited_plan(selected_profile, filtered_df, edited_df, st.session_state.lang)
                show_success_popup(t['succ_edit'], st.session_state.lang)
        else:
            st.info(t['no_course_data'])

    # ----- TAB 3: สรุป + กรอง (แก้บั๊ก Key ซ้ำแล้ว) -----
    with tab3:
        st.subheader(t['sum_header'])
        plan_df = get_student_plan(selected_profile, st.session_state.lang)
        
        if not plan_df.empty:
            c_credits_col = t_cols['credits']
            c_status_col = t_cols['status']
            c_day_col = t_cols['day_of_week']
            c_term_col = t_cols['term']
            c_year_col = t_cols['academic_year']
            c_cat_col = t_cols['category']

            total_credits = plan_df[c_credits_col].sum()
            passed_credits = plan_df[plan_df[c_status_col].isin(['เรียนแล้ว', 'Passed'])][c_credits_col].sum()
            target_credits = int(profile_data.get('target_credits', 135))
            
            progress_ratio = min(passed_credits / target_credits, 1.0) if target_credits > 0 else 0.0
            st.progress(progress_ratio, text=t['progress_text'].format(passed_credits, target_credits, int(progress_ratio*100)))
            
            col1, col2 = st.columns(2)
            col1.metric(t['total_c'], f"{total_credits}")
            col2.metric(t['pass_c'], f"{passed_credits}")
            
            st.divider()
            
            st.markdown(f"### 📋 สรุปรายวิชาทั้งหมด (กรองได้)")
            f_cat3, f_stat3 = st.columns(2)
            with f_cat3: sum_cat = st.multiselect(t['filter_cat'], plan_df[c_cat_col].unique(), default=plan_df[c_cat_col].unique(), key="tab3_cat")
            with f_stat3: sum_stat = st.multiselect(t['c_status'], plan_df[c_status_col].unique(), default=plan_df[c_status_col].unique(), key="tab3_stat")
            
            display_summary = plan_df[(plan_df[c_cat_col].isin(sum_cat)) & (plan_df[c_status_col].isin(sum_stat))]
            st.dataframe(display_summary.drop(columns=['plan_id']), use_container_width=True, hide_index=True)

            st.divider()
            
            st.markdown(f"### {t['filter_term']}")
            schedule_df = plan_df[(plan_df[c_day_col] != "-") & (plan_df[c_day_col].notna())].copy()
            if not schedule_df.empty:
                term_opts = (schedule_df[c_term_col] + "/" + schedule_df[c_year_col]).unique()
                selected_term = st.selectbox("", term_opts, label_visibility="collapsed", key="tab3_term_select")
                term_filter, year_filter = selected_term.split("/")
                
                display_df = schedule_df[(schedule_df[c_term_col] == term_filter) & (schedule_df[c_year_col] == year_filter)]
                
                day_order = {"จันทร์": 1, "อังคาร": 2, "พุธ": 3, "พฤหัสบดี": 4, "ศุกร์": 5, "เสาร์": 6, "อาทิตย์": 7,
                             "Monday": 1, "Tuesday": 2, "Wednesday": 3, "Thursday": 4, "Friday": 5, "Saturday": 6, "Sunday": 7}
                display_df['temp_order'] = display_df[c_day_col].map(day_order)
                
                cols_to_drop = ['plan_id', 'temp_order', t_cols['category'], t_cols['status'], t_cols['grade'], c_term_col, c_year_col, c_credits_col]
                display_df = display_df.sort_values(by=['temp_order', t_cols['start_time']]).drop(columns=cols_to_drop)
                
                st.dataframe(display_df, use_container_width=True, hide_index=True)
            else:
                st.caption(t['no_sched_data'])
        else:
            st.info(t['no_data'])
else:
    st.title(t['welcome_main'])
    st.info(t['welcome_sub'])