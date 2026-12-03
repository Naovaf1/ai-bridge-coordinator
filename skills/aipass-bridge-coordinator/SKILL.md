---
name: aipass-bridge-coordinator
description: ประสานงานสะพาน AI-Bridge ระหว่างโน้ต Obsidian กับ AI ฟรีของภาครัฐ (AiPASS) — คัดกรองงาน คัดแยกข้อมูลลับ พักงานรออนุมัติ และรันงานขนานบนเครื่อง ใช้เมื่อต้องตั้งสะพานงานอัตโนมัติหรือตรวจความปลอดภัยของงานก่อนรัน
---

# AI-Bridge Coordinator

สกิลนี้พา AI ทำงานเป็น "ผู้ประสานสะพาน" ระหว่างคลังโน้ต Obsidian กับ
กล่องงานของ AiPASS โดยยึดหลัก **คัดกรองก่อน รออนุมัติก่อน รันขนานได้ แต่ห้ามหลุดความลับ**

## ภาพรวม 5 ขั้น

1. **รับงาน** — อ่านไฟล์งาน `.md` จาก `inbox/`
2. **คัดกรอง** — สแกนหาอีเมล โทเค็น รหัสโฟลเดอร์ Drive พาธส่วนตัว
   ถ้าพบ → ย้ายไป `done/<ชื่อ>.rejected.md` และหยุด ไม่รันต่อ
3. **พักรออนุมัติ** — งานสะอาดย้ายไป `approve/` รอผู้ใช้กดอนุมัติ
4. **รัน** — งานที่อนุมัติแล้วรันตาม `worker_command` จำกัดที่ `max_parallel`
5. **เก็บผล** — เขียนผลลง `outbox/` และสรุปสั้นให้ผู้ใช้

## คำสั่งที่ใช้

```bash
cp config.example.yaml config.yaml
python scripts/ai_bridge_coordinator.py --selftest
python scripts/ai_bridge_coordinator.py --once
python scripts/scan_secrets.py .
python -m pytest tests -q
```

## กฎความปลอดภัย (ห้ามละเมิด)

- ห้ามรันงานที่มีข้อมูลลับหลุดการคัดกรองเด็ดขาด
- ห้าม commit `config.yaml` หรือไฟล์ที่มีรหัสจริง
- ก่อน push ขึ้นคลังสาธารณะ ต้องได้ `OK: no secrets found` จาก `scan_secrets.py`
- ห้ามเปิด `--loop` ค้างไว้ในเซสชันตรวจงาน ให้ใช้ `--once` หรือ `--selftest`

## เกณฑ์ผ่าน

- `--selftest` พิมพ์ `SELFTEST OK`
- `scan_secrets.py .` พิมพ์ `OK: no secrets found` และ exit 0
- `pytest tests -q` ผ่านครบทุกข้อ
- งานภาษาไทยและอักขระพิเศษไม่เพี้ยนหลังย้ายไฟล์

## การปรับจูน

ดูตาราง "วิธีปรับจูนตามเครื่องของแต่ละคน" ใน `README.md` — ปรับ `max_parallel`,
`poll_seconds`, `round_minutes` และ `max_wall_minutes` ให้พอดีกับ RAM และโควตาโมเดลฟรี
