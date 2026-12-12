# ตั้งค่า Trade Journal (ทำครั้งเดียว ประมาณ 15 นาที)

แอปเก็บข้อมูลไว้ใน **Google Sheet ของคุณเอง** — จดจากมือถือหรือคอมเครื่องไหนก็เห็นข้อมูลชุดเดียวกัน
และเปิดดูใน Google Sheets ได้ตลอดแม้แอปจะล่ม

> ⚠️ กุญแจ (ไฟล์ JSON) ให้วางในหน้า **Secrets ของ streamlit.app** เท่านั้น
> ห้ามวางในแชต ห้าม commit เข้า repo

---

## ขั้นที่ 1 — สร้าง Google Sheet

1. เปิด <https://sheets.new> (ใช้บัญชี Google ของคุณ)
2. ตั้งชื่อ เช่น `Trade Journal`
3. คัดลอกลิงก์จากแถบที่อยู่เก็บไว้ (หน้าตา `https://docs.google.com/spreadsheets/d/.../edit`)

ไม่ต้องสร้างหัวตาราง — แอปสร้างแท็บ `trades` และ `weekly_notes` ให้เองตอนเปิดครั้งแรก

## ขั้นที่ 2 — สร้าง Service Account (บัญชีให้แอปเข้าชีต)

1. เปิด <https://console.cloud.google.com/> → เมนูบนซ้าย **Select a project → New Project**
   ตั้งชื่อ เช่น `trade-journal` → **Create** แล้วเลือกโปรเจกต์นั้น
2. ไปที่ **APIs & Services → Library**
   - ค้น **Google Sheets API** → **Enable**
   - ค้น **Google Drive API** → **Enable**
3. ไปที่ **IAM & Admin → Service Accounts → Create service account**
   - ชื่อ: `journal-app` → **Create and continue** → ไม่ต้องเลือก role → **Done**
4. กดเข้าไปที่ service account ที่เพิ่งสร้าง → แท็บ **Keys → Add key → Create new key → JSON → Create**
   ไฟล์ `.json` จะถูกดาวน์โหลดลงเครื่อง (เก็บไว้ให้ดี มันคือกุญแจ)
5. เปิดไฟล์ JSON ดูค่า `client_email` (ลงท้ายด้วย `iam.gserviceaccount.com`)

## ขั้นที่ 3 — แชร์ชีตให้ Service Account

ใน Google Sheet → ปุ่ม **Share** → วาง `client_email` → สิทธิ์ **Editor** → เอาติ๊ก Notify ออก → **Share**

## ขั้นที่ 4 — เปิดแอปบน streamlit.app (ยังไม่ใส่ Secrets)

1. เปิด <https://share.streamlit.io> → ล็อกอินด้วย GitHub
   (ถ้ายังไม่เคยให้สิทธิ์ repo ส่วนตัว ระบบจะถามให้อนุญาต — กดอนุญาต)
2. **Create app → Deploy a public app from GitHub**
   - Repository: `66050275-pun/trade-journal`
   - Branch: `main`
   - Main file path: `streamlit_app.py`
   - App URL: ตั้งชื่อที่จำง่าย
   - **Advanced settings → Python version: 3.12** (ช่อง Secrets ปล่อยว่างไว้ก่อน)
3. กด **Deploy** — แอปจะขึ้นหน้า "ยังไม่พร้อมใช้งาน" ซึ่งถูกต้อง
   (ตอนนี้ยังไม่มีกุญแจ ใครเปิดลิงก์ก็ไม่เห็นข้อมูลอะไร)

## ขั้นที่ 5 — ล็อกให้เห็นแค่คุณ (ทำก่อนใส่กุญแจ)

**ทางหลัก (แนะนำ):** หน้าแอป → **⋮ → Settings → Sharing** →
เลือก **Only specific people can view this app** → ใส่อีเมลของคุณ
จากนั้นเครื่องไหนจะเปิดแอปต้องล็อกอินด้วยอีเมลนั้น (ครั้งเดียวต่อเครื่อง) — ไม่ต้องใช้ `app_password`

**ทางสำรอง:** ถ้า streamlit.app ไม่ยอมให้ตั้งแอปเป็นส่วนตัว (เช่น โควตาแอปส่วนตัวเต็ม)
ให้ปล่อยแอปเป็นสาธารณะ แล้ว **ต้อง** ใส่ `app_password = "รหัสที่เดายาก"` ในขั้นที่ 6 พร้อมกับกุญแจ
แอปจะถามรหัสก่อนทุกครั้งที่เปิดใหม่ (repo ยังเป็นส่วนตัว โค้ดไม่หลุด)

## ขั้นที่ 6 — วาง Secrets

หน้าแอป → **⋮ → Settings → Secrets** แล้ววางแม่แบบจากไฟล์
[`.streamlit/secrets.toml.example`](.streamlit/secrets.toml.example) โดยแทน `...` ด้วยค่าจริง:

- `sheet_url` = ลิงก์ชีตจากขั้นที่ 1
- ใต้ `[gcp_service_account]` ใส่ค่าจากไฟล์ JSON **ทีละช่องให้ตรงชื่อ**
  - `private_key` ให้คัดลอกทั้งก้อนรวม `\n` ตามที่อยู่ในไฟล์ JSON (อยู่ในเครื่องหมาย `"` บรรทัดเดียว)
- `app_password` — ใส่เฉพาะเมื่อใช้ทางสำรองในขั้นที่ 5 ถ้าแอปเป็นส่วนตัวแล้วลบบรรทัดนี้ทิ้ง

กด **Save** แล้วรีเฟรชหน้าแอป

ถ้าเปิดแอปแล้วขึ้น "เชื่อมต่อ Google Sheet ไม่ได้" ให้ตรวจ:
ลิงก์ชีตถูกไหม · แชร์ชีตให้ `client_email` เป็น Editor แล้วหรือยัง · เปิด API ครบสองตัวหรือยัง

## ขั้นที่ 7 — ใช้บนมือถือ

เปิดลิงก์แอปใน Safari / Chrome → **Share → Add to Home Screen**
จะได้ไอคอนเหมือนแอปบนหน้าจอ

---

### ลองดูหน้าตาโดยไม่ต่อชีต (สำหรับนักพัฒนา)

```bash
pip install -r requirements.txt
JOURNAL_DEMO=1 streamlit run streamlit_app.py   # ข้อมูลสมมุติ ไม่บันทึกจริง
```
