# Trade Journal — XAUUSD (SMC + Volume + VWAP)

สมุดบันทึกการเทรดทองคำส่วนตัว ทำด้วย Streamlit เก็บข้อมูลใน Google Sheet ของคุณ
จดจากเครื่องไหนก็ได้ แล้วเห็นข้อมูลเดียวกันทุกเครื่อง

## หน้าในแอป

| หน้า | ทำอะไร |
|---|---|
| ✍️ จดไม้ใหม่ | ฟอร์มตามเทมเพลต: บริบท/Session, Checklist SMC + VWAP + Volume (GC), Entry/SL/TP, ผลลัพธ์, ทบทวนหลังจบไม้ — คำนวณ R:R, R-Multiple, Win/Loss/BE ให้อัตโนมัติ |
| 📋 รายการไม้ | ตารางทุกไม้ กรองเฉพาะไม้แพ้/ผิดแผน/ยังเปิด, ป้าย Good Loss / Bad Win, แก้ไข/ลบ, ดาวน์โหลด CSV |
| 📊 สรุปผล | ความคืบหน้า x/30 ไม้ต่อชุดกฎ, Win rate, Expectancy, Max DD (R), กราฟ R สะสม, ตารางรายสัปดาห์ (เขียนแนวทางปรับปรุงได้), ไม้แบบไหนได้ผลดี |
| 📅 ปฏิทิน | ปฏิทินรายเดือน R สุทธิรายวัน (เขียว/แดง/เทา) พร้อมยอดรายสัปดาห์ แตะวันเพื่อดูไม้ |
| 🎯 Trade Strategy | จำลองกราฟทีละแท่งให้เห็นว่า 6 กลยุทธ์ Smart Money (SMC, Liquidity, Order Block, Sweep Entry, Power of 3, Smart Money Trap) เกิดขึ้นยังไง พร้อมป้าย BOS/OB/$$$ และจุดเข้า SL TP ใช้ทบทวน ข้อมูลสุ่ม ไม่ใช่ราคาจริง |

## ติดตั้ง

ทำตาม **[SETUP.md](SETUP.md)** (Google Sheet + service account + streamlit.app)

## พัฒนา

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt pytest
pytest -q
JOURNAL_DEMO=1 streamlit run streamlit_app.py   # โหมดตัวอย่าง ไม่ต้องต่อชีต
```

ดีไซน์: `docs/superpowers/specs/2026-12-12-trade-journal-design.md`
