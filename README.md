<img src="static/icon.png" width="72" align="left" style="margin-right:12px">

# Universal Study Planner

**วางแผนการเรียนได้ทุกมหาวิทยาลัยในไทย อัปโหลด PDF หลักสูตร แล้วให้ AI ดึงรายวิชาของสาขาให้อัตโนมัติ**
Plan your degree at any Thai university. Upload the curriculum PDF and AI pulls your major's courses for you.

[![Open app](https://img.shields.io/badge/เปิดแอป-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://xp2zuvudecog8jxkgmsnwc.streamlit.app/)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![AI](https://img.shields.io/badge/AI-Gemini%20(ฟรี)-4f46e5)
![Lang](https://img.shields.io/badge/ภาษา-ไทย%20%7C%20English-0f766e)

![แผนการเรียน](docs/images/u_plan.png)

## ทำอะไรได้บ้าง

| | |
|---|---|
| 🤖 **ดึงวิชาจาก PDF ด้วย AI** | อัปโหลดเล่มหลักสูตร (ไฟล์เดียวมีหลายสาขาก็ได้) พิมพ์คณะกับสาขา แล้ว AI จะดึงรหัสวิชา ชื่อวิชา หน่วยกิต หมวด วิชาที่ต้องผ่านก่อน และเทอมที่แนะนำให้เรียน เลือกวิชาที่จะเพิ่มได้ก่อนบันทึก |
| 🎓 **นำเข้าผลการเรียน** | login เว็บของมหาวิทยาลัยเอง (เช่น studentchecklist.bu.ac.th) แล้วบันทึกหน้านั้นเป็น PDF หรือคัดลอกข้อความมาวาง AI จะอ่านวิชาที่เรียนแล้วพร้อมเกรดใส่ลงแผนให้ **แอปไม่เคยเห็นรหัสผ่านของคุณ** |
| 📋 **แผนการเรียน** | แก้ข้อมูลในตารางได้เลย ทั้งสถานะ (เรียนแล้ว / กำลังเรียน / วางแผน) เกรด และเทอม พร้อมกราฟหน่วยกิตต่อเทอม |
| 📊 **ภาพรวม** | หน่วยกิตที่ผ่านเทียบกับที่ต้องเรียน, GPAX, หน่วยกิตเทอมนี้ และจำนวนที่ยังขาดในแผน |
| 🗓️ **ตารางเรียน** | ใส่วัน เวลา ห้อง แล้วดูเป็นตารางรายสัปดาห์ เตือนเมื่อเวลาเรียนชนกัน |
| 🌐 **ไทย / English · โหมดมืด** | สลับภาษาได้ตลอด โหมดมืด/สว่างเปลี่ยนตามเครื่อง หรือเลือกเองที่ ⋮ → Settings |
| 💾 **ข้อมูลไม่หาย** | ในเครื่อง บันทึกอัตโนมัติที่ `Documents\StudyPlanner` ส่วนบนเว็บ ดาวน์โหลดแผนเป็นไฟล์ `.json` แล้วเปิดกลับมาใช้ต่อได้ |

| AI ดึงวิชาจาก PDF | นำเข้าผลการเรียน |
|---|---|
| ![](docs/images/u_ai.png) | ![](docs/images/u_grades.png) |
| **ตารางเรียน** | **โหมดมืด** |
| ![](docs/images/u_timetable.png) | ![](docs/images/u_dark.png) |

> ทดสอบกับเล่มหลักสูตรปี 2567 ของคณะเทคโนโลยีสารสนเทศและนวัตกรรม ม.กรุงเทพ (สาขาวิทยาการคอมพิวเตอร์): AI ดึงได้ครบ 81 วิชา หน่วยกิตตรงทุกวิชา ใช้เวลาประมาณ 30 วินาที
> แต่ AI ยังอ่านผิดได้ ก่อนลงทะเบียนควรตรวจกับเล่มจริงทุกครั้ง

## วิธีใช้

1. สร้างโปรไฟล์ที่แถบด้านซ้าย ใส่มหาวิทยาลัย คณะ สาขา และปีที่เข้า
2. แท็บ **🤖 ดึงวิชาจาก PDF**: อัปโหลด PDF → กด **ให้ AI ดึงรายวิชา** → ติ๊กวิชาที่ต้องการ → **เพิ่มลงแผน**
3. แท็บ **🎓 นำเข้าผลการเรียน**: ใส่ PDF จาก Student Checklist/ใบเกรด ให้ AI อัปเดตวิชาที่เรียนแล้วและเกรด (หรือแก้เองในแท็บ **📋 แผนการเรียน**)
4. แท็บ **🗓️ ตารางเรียน**: ใส่เวลาเรียนของเทอมนี้

## ติดตั้งในเครื่อง

```bash
pip install -r requirements.txt
streamlit run app_v3.py
```

ข้อมูลจะเก็บที่ `Documents\StudyPlanner\universal_study_planner.db` (กดปุ่ม **เปิดโฟลเดอร์ข้อมูล** ในแอปได้) ถ้ามีไฟล์ `study_planner_v3.db` จากเวอร์ชันเก่าอยู่ข้างแอป ระบบจะย้ายข้อมูลมาให้อัตโนมัติ

### ตั้งค่า AI (Gemini ฟรี)

1. ขอ key ฟรีที่ [aistudio.google.com/apikey](https://aistudio.google.com/apikey)
2. ใส่ key ได้ 2 แบบ:
   - **ทุกคนใช้ key ของแอป:** ตั้งค่า environment variable `GEMINI_API_KEY` หรือใส่ `GEMINI_API_KEY = "..."` ไว้ใน `.streamlit/secrets.toml` (บน Streamlit Cloud ใส่ที่ **App settings → Secrets**)
   - **แต่ละคนใช้ key ของตัวเอง:** ใส่ที่ **🔑 AI key** ในแท็บ AI ของแอป key จะอยู่แค่ในแท็บนั้น ไม่ถูกบันทึกลงไฟล์

ห้าม commit `secrets.toml` ขึ้น GitHub (ไฟล์นี้อยู่ใน `.gitignore` แล้ว)

## ไฟล์ในโปรเจกต์

```
app_v3.py              หน้าจอ Streamlit
planner/db.py          ฐานข้อมูล SQLite, ย้ายข้อมูลจากเวอร์ชันเก่า, export/import .json
planner/ai_import.py   ส่ง PDF ให้ Gemini แล้วรับผลกลับมาเป็น JSON ตาม schema ที่กำหนด (ไฟล์ใหญ่ใช้ Files API)
planner/timetable.py   วาดตารางเรียนรายสัปดาห์ (รองรับโหมดมืด)
static/                ไอคอนและโลโก้
.streamlit/config.toml ธีมสว่าง/มืด ฟอนต์ IBM Plex Sans Thai
```
