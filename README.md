<p align="center"><img src="static/logo_light.png" width="320" alt="StudyPath"></p>

<p align="center"><b>วางแผนเรียนจบได้ทุกมหาวิทยาลัยในไทย</b><br>
อัปโหลด PDF หลักสูตร → AI ดึงรายวิชาของสาขาให้ · นำเข้าเกรดจาก Student Checklist · ดู GPAX และตารางเรียนในที่เดียว</p>

<p align="center">
<a href="https://github.com/Sattawatyu/Universal-Study-Planner-for-University-in-thai-/actions"><img src="https://github.com/Sattawatyu/Universal-Study-Planner-for-University-in-thai-/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
<img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python">
<img src="https://img.shields.io/badge/Streamlit-1.50%2B-FF4B4B?logo=streamlit&logoColor=white" alt="Streamlit">
<img src="https://img.shields.io/badge/AI-Gemini%20(key%20ของคุณเอง%20ฟรี)-4f46e5" alt="AI">
<img src="https://img.shields.io/badge/ภาษา-ไทย%20%7C%20English-0f766e" alt="Lang">
</p>

| หน้าแรก | หน้าจัดการ |
|---|---|
| ![](docs/images/u_entry.png) | ![](docs/images/u_plan.png) |

## ทำอะไรได้บ้าง

| | |
|---|---|
| 🆓 **ใช้ได้ฟรีไม่ต้องมี key** | โหมด **อ่านเองในแอป** อ่านตัวหนังสือใน PDF ด้วยกฎของแอป ไม่จำกัด ไม่ส่งไฟล์ออกไปไหน (ทดสอบกับเล่ม 2567: ได้ 80/82 วิชา หน่วยกิตถูกทุกวิชา, เกรด 13/13) ใช้ไม่ได้กับไฟล์สแกนเป็นรูป |
| 🤖 **ดึงวิชาจาก PDF ด้วย AI** | อัปโหลดเล่มหลักสูตร (ไฟล์เดียวมีหลายสาขาก็ได้) พิมพ์คณะกับสาขา แล้ว AI จะดึงรหัสวิชา ชื่อวิชา หน่วยกิต หมวด วิชาที่ต้องผ่านก่อน และเทอมที่แนะนำให้เรียน เลือกวิชาที่จะเพิ่มได้ก่อนบันทึก |
| 🎓 **นำเข้าผลการเรียน** | login เว็บของมหาวิทยาลัยเอง (เช่น studentchecklist.bu.ac.th) แล้วบันทึกหน้านั้นเป็น PDF หรือคัดลอกข้อความมาวาง AI จะอ่านวิชาที่เรียนแล้วพร้อมเกรดใส่ลงแผนให้ **แอปไม่เคยเห็นรหัสผ่านของคุณ** |
| 📋 **แผนการเรียน** | แก้ข้อมูลในตารางได้เลย ทั้งสถานะ (เรียนแล้ว / กำลังเรียน / วางแผน) เกรด และเทอม พร้อมกราฟหน่วยกิตต่อเทอม |
| 📊 **ภาพรวม** | หน่วยกิตที่ผ่านเทียบกับที่ต้องเรียน, GPAX, หน่วยกิตเทอมนี้ และจำนวนที่ยังขาดในแผน |
| 🗓️ **ตารางเรียน** | ใส่วัน เวลา ห้อง แล้วดูเป็นตารางรายสัปดาห์ เตือนเมื่อเวลาเรียนชนกัน |
| 🪟 **หน้าตาแบบ glass** | หน้าแรกเป็นการ์ดกลางจอบนพื้นหลังสีเบลอ หน้าจัดการเป็นการ์ดใสขอบโค้ง |
| 🌐 **ไทย / English · โหมดมืด** | สลับภาษาได้ตลอด โหมดมืด/สว่างเปลี่ยนตามเครื่อง หรือเลือกเองที่ ⋮ → Settings |
| 💾 **ข้อมูลไม่หาย** | ในเครื่อง บันทึกอัตโนมัติที่ `Documents\StudyPlanner` ส่วนบนเว็บ ดาวน์โหลดแผนเป็นไฟล์ `.json` แล้วเปิดกลับมาใช้ต่อได้ |

| AI ดึงวิชาจาก PDF | นำเข้าผลการเรียน |
|---|---|
| ![](docs/images/u_ai.png) | ![](docs/images/u_grades.png) |
| **ตารางเรียน** | **โหมดมืด** |
| ![](docs/images/u_timetable.png) | ![](docs/images/u_dark.png) |
| **หน้าแรก (โหมดมืด)** | |
| ![](docs/images/u_entry_dark.png) | |

> ทดสอบกับเล่มหลักสูตรปี 2567 ของคณะเทคโนโลยีสารสนเทศและนวัตกรรม ม.กรุงเทพ (สาขาวิทยาการคอมพิวเตอร์): AI ดึงได้ครบ 81 วิชา หน่วยกิตตรงทุกวิชา ใช้เวลาประมาณ 30 วินาที
> แต่ AI ยังอ่านผิดได้ ก่อนลงทะเบียนควรตรวจกับเล่มจริงทุกครั้ง

## วิธีใช้

1. หน้าแรก: กด **สร้างโปรไฟล์** ใส่มหาวิทยาลัย คณะ สาขา และปีที่เข้า (ครั้งหน้ากดชื่อตัวเองเพื่อเข้าใช้งาน)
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
2. ใส่ key ที่ **🔑 AI key** ในแท็บ AI ของแอป key จะอยู่แค่ในแท็บนั้น ไม่ถูกบันทึกลงไฟล์ และแต่ละคนใช้โควตาฟรีของตัวเอง
   - บนเว็บ (Streamlit Cloud) แอป **ไม่ใช้ key ส่วนกลาง** ทุกคนต้องใส่ key ของตัวเอง
   - ถ้ารันในเครื่องตัวเอง ตั้ง environment variable `GEMINI_API_KEY` ไว้ได้ จะได้ไม่ต้องใส่ทุกครั้ง

ห้าม commit `secrets.toml` ขึ้น GitHub (ไฟล์นี้อยู่ใน `.gitignore` แล้ว)

## การทดสอบ

```bash
pip install pytest
python -m pytest -q        # 16 tests: ฐานข้อมูล + หน้าเว็บจริงผ่าน Streamlit AppTest
```

GitHub Actions รันชุดนี้ทุกครั้งที่ push (ใช้ Streamlit และ pandas เวอร์ชันล่าสุด เหมือนบน Streamlit Cloud)
นอกจากนี้ยังทดสอบแบบ end-to-end ในเบราว์เซอร์จริง (Playwright) ครบ 7 ขั้นตอน: เปิดหน้าแรก → สร้างโปรไฟล์ →
AI ดึง 81 วิชาจาก PDF หลักสูตร → AI อ่านผลการเรียน → แผนการเรียน → ตารางเรียน → สลับโปรไฟล์/ภาษา

## ไฟล์ในโปรเจกต์

```
app_v3.py              หน้าจอ Streamlit
planner/db.py          ฐานข้อมูล SQLite, ย้ายข้อมูลจากเวอร์ชันเก่า, export/import .json
planner/ai_import.py   ส่ง PDF ให้ Gemini แล้วรับผลกลับมาเป็น JSON ตาม schema ที่กำหนด (ไฟล์ใหญ่ใช้ Files API)
planner/timetable.py   วาดตารางเรียนรายสัปดาห์ (รองรับโหมดมืด)
planner/glass.py       ธีม glass: พื้นหลังสีเบลอ การ์ดใสขอบโค้ง
tests/                 pytest (db + AppTest)
static/                ไอคอนและโลโก้
.streamlit/config.toml ธีมสว่าง/มืด ฟอนต์ IBM Plex Sans Thai
```
