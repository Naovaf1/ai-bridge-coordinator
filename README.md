# AI-Bridge Coordinator

สะพานเชื่อมระหว่าง **โน้ต Obsidian** กับ **AI ฟรีของภาครัฐ (AiPASS)** และสั่งงาน
ตัวทำ (builder) บนคอมพิวเตอร์ของคุณแบบอัตโนมัติ — ตั้งแต่จดโน้ต ดึงสถานะ
คัดกรองงานเข้าโฟลเดอร์ `approve` รอผู้ใช้กดอนุมัติ ไปจนถึงรันงานขนานและเก็บผลกลับ

โปรเจกต์นี้เป็น **ต้นแบบสะอาด** ไม่มีรหัสจริง ไม่มีอีเมล ไม่มีรหัสโฟลเดอร์
Google Drive และไม่มีพาธเครื่องส่วนตัว — ทุกค่าที่เป็นความลับถูกแทนด้วย
ค่าตัวอย่างที่คุณแก้เองใน `config.yaml`

![AI-Bridge Coordinator — ปกโปรเจกต์](assets/media/facebook-cover-banner.png)

## องค์ประกอบระบบ

ระบบแบ่งเป็นสองฝั่งที่ทำงานคู่กันผ่านคลังโน้ต Obsidian:

**ฝั่งสั่งงานบนคลาวด์ — AiPASS** อ่านบริบทโน้ต วางแผน และออกใบงาน

![AiPASS](assets/media/aipass-logo.jpg)

**ฝั่งลงมือที่คอมบ้าน — OpenCode** รับใบงานไปแก้ไฟล์ เขียนโค้ด และรันเทสต์จริง

![OpenCode](assets/media/opencode-logo.png)

ภาพรวมการไหลของงานทั้งระบบ:

![AI-Bridge ภาพรวมการทำงาน](assets/media/ai-bridge-cartoon-3d.jpg)

## ภาพรวมการทำงาน

```
Obsidian note ──► inbox ──► คัดกรองความลับ ──► approve ──► ผู้ใช้กดอนุมัติ
                                                   │
                                                   ▼
                                             working (รันขนาน)
                                                   │
                                                   ▼
                                               outbox ──► กลับเข้า Obsidian / Google Drive
```

1. **จดโน้ต** — คุณจดงาน/ไอเดียใน Obsidian (หรือจากมือถือ)
2. **ดึงสถานะ** — สคริปต์อ่านสถานะงานจากโฟลเดอร์สะพาน (หรือ Drive ที่คุณตั้งเอง)
3. **คัดกรองงาน** — งานที่เข้ามาจะถูกสแกนหาข้อมูลลับก่อนเสมอ ถ้าพบอีเมล โทเค็น
   รหัสโฟลเดอร์ Drive หรือพาธส่วนตัว จะถูกย้ายไป `done/*.rejected.md` ทันที
4. **รออนุมัติ** — งานที่ผ่านการคัดกรองจะถูกพักไว้ใน `approve/` จนผู้ใช้กดอนุมัติ
5. **รันขนาน** — งานที่อนุมัติแล้วถูกรันตาม `worker_command` โดยจำกัดจำนวนพร้อมกัน
   ที่ `max_parallel`
6. **เก็บผล** — ผลลัพธ์ถูกเขียนลง `outbox/` เพื่อดึงกลับ

## ตัวอย่างการใช้งานจริง

ภาพจากงานจริง — งานย่อยรันบน Paseo ผ่านสะพาน AiPASS แล้วผลกลับเข้าคลัง
(ข้อมูลส่วนตัว เช่น ชื่อเครื่อง พาธ และรหัสทั้งหมดถูกครอป/เบลอออกแล้ว)

**ตั้งค่าตัวทำบนมือถือ** — Paseo แสดงโมเดล, ระดับThinking, โหมด Build และสวิตช์ Auto Accept

![Paseo agent settings](assets/media/paseo-agent-settings.webp)

**งานย่อยหลายเลน** — แต่ละงานย่อยมี workspace/แท็บของตัวเอง ตรวจสถานะได้จากมือถือ

![Paseo workspace tabs](assets/media/paseo-workspace-tabs.webp)

**ใช้งานจริงบนแท็บเล็ต** — สั่ง AiPASS ทำงานแล้วดูผลผ่านเบราว์เซอร์

![Tablet with AiPASS](assets/media/tablet-aipass-demo.webp)

**พรีวิวการทำงาน — ช่วงกดอนุมัติและยืนยันใบงานจริง (ย่อจากคลิปจริง)**

![AI-Bridge demo preview](assets/media/ai-bridge-demo-preview.gif)

▶️ [ดูคลิปเต็มความชัดสูง (MP4)](assets/media/VID_20261203_060914_879.mp4)

## ความต้องการของระบบ

- Python 3.9 ขึ้นไป (ใช้เฉพาะ standard library ไม่ต้องติดตั้งแพ็กเกจเพิ่ม)
- ไม่ต้องใช้ Google Drive API สำหรับต้นแบบนี้ — ใช้โฟลเดอร์ในเครื่องก่อนได้

## เริ่มใช้งาน

```bash
git clone https://github.com/Naovaf1/ai-bridge-coordinator.git
cd ai-bridge-coordinator
cp config.example.yaml config.yaml
python scripts/ai_bridge_coordinator.py --selftest
python scripts/ai_bridge_coordinator.py --once
```

`--selftest` จะสร้างโฟลเดอร์ชั่วคราว ทดสอบทั้งงานสะอาดและงานที่มีข้อมูลลับ
แล้วยืนยันว่าภาษาไทยและอักขระพิเศษไม่เพี้ยน

## คำสั่งหลัก

| คำสั่ง | ทำอะไร |
| --- | --- |
| `python scripts/ai_bridge_coordinator.py --selftest` | ทดสอบตัวเองแบบไม่แตะข้อมูลจริง |
| `python scripts/ai_bridge_coordinator.py --once` | วนสแกนหนึ่งรอบแล้วจบ |
| `python scripts/ai_bridge_coordinator.py --loop` | วนสแกนต่อเนื่องตาม `poll_seconds` |
| `python scripts/scan_secrets.py .` | สแกนทั้งโฟลเดอร์ก่อน push ขึ้นสาธารณะ |

> `--loop` จะรันค้างจนกว่าคุณจะหยุดเอง ใช้เมื่อตั้งเป็นงานตั้งเวลาเท่านั้น
> ส่วนตัวตรวจงานควรใช้ `--once` หรือ `--selftest` เพื่อไม่ให้มีโปรเซสค้าง

## การตั้งค่า (`config.yaml`)

| คีย์ | ความหมาย | ค่าแนะนำ |
| --- | --- | --- |
| `bridge_root` | โฟลเดอร์รากของสะพาน | `./AI-Bridge` |
| `inbox_dir` | งานใหม่ที่รอคัดกรอง | `inbox` |
| `working_dir` | งานที่กำลังรัน | `working` |
| `approve_dir` | งานรอผู้ใช้กดอนุมัติ | `approve` |
| `outbox_dir` | ผลงานที่จะดึงกลับ | `outbox` |
| `done_dir` | งานจบ/ถูกปฏิเสธ | `done` |
| `poll_seconds` | ระยะห่างการวนสแกน (วินาที) | `20` |
| `round_minutes` | เวลาสูงสุดต่อหนึ่งรอบงาน | `25` |
| `max_wall_minutes` | เวลารวมสูงสุดต่อชุดงาน | `90` |
| `max_parallel` | จำนวนงานรันพร้อมกัน | `2` |
| `approve_required` | ต้องรออนุมัติก่อนรัน | `true` |
| `worker_command` | คำสั่งรันงาน (`{task_file}` = พาธไฟล์งาน) | ปรับตามเครื่อง |
| `model` | ชื่อโมเดลฟรีที่ใช้เป็นตัวทำ | ใส่รุ่นที่คุณมีสิทธิ์ |
| `notify_channel` | ช่องทางแจ้งเตือน | `none` |

## วิธีปรับจูนตามเครื่องของแต่ละคน

- **เครื่อง RAM น้อย** — ลด `max_parallel` เหลือ `1` และเพิ่ม `round_minutes`
  เพื่อไม่ให้หลายงานแย่งหน่วยความจำพร้อมกัน
- **เครื่องแรง** — เพิ่ม `max_parallel` เป็น `2–4` แต่ต้องมั่นใจว่าแต่ละงาน
  ไม่เขียนไฟล์ทับกัน (แยกโฟลเดอร์งาน)
- **โมเดลฟรีจำกัดโควตา** — เพิ่ม `poll_seconds` และลดจำนวนงานต่อรอบ
  เพื่อเว้นช่วงให้โควตาฟื้น
- **งานยาว** — เพิ่ม `max_wall_minutes` แต่ควรซอยงานย่อยให้จบใน `round_minutes`
- **ความปลอดภัย** — เปิด `approve_required: true` เสมอเมื่อยังไม่มั่นใจ
  และใช้ `scan_secrets.py` ก่อน push ทุกครั้ง

## ความปลอดภัย

- สคริปต์จะ **ปฏิเสธ** งานที่มีอีเมล โทเค็น รหัสโฟลเดอร์ Drive หรือพาธส่วนตัว
- รัน `python scripts/scan_secrets.py .` ก่อน `git push` ขึ้นคลังสาธารณะ
  ให้ผลเป็น `OK: no secrets found` ทุกครั้ง
- อย่า commit `config.yaml` (มีใน `.gitignore` แล้ว) — ให้ commit เฉพาะ
  `config.example.yaml`

## การทดสอบ

```bash
python -m pytest tests -q
```

## สกิลที่เกี่ยวข้อง

ดู `skills/aipass-bridge-coordinator/SKILL.md` สำหรับวิธีใช้เป็นสกิลของ AI
(โครงสร้างงาน คำสั่งตรวจ และเกณฑ์ผ่าน)

## สัญญาอนุญาต

MIT — ดู [LICENSE](LICENSE)
