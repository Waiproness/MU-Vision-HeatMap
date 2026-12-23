# MU Vision HeatMap

เครื่องมือวิเคราะห์ VOD ของ VALORANT บนเครื่อง พร้อม Dashboard แสดง Heatmap และสถิติรายรอบ

หลัง clone ให้เปิด PowerShell ในโฟลเดอร์ repo แล้วทำตามขั้นตอน [ติดตั้งครั้งแรก](#ติดตั้งครั้งแรกบน-windows-powershell) เปิด Dashboard เพื่อดูข้อมูลตัวอย่างได้ทันที สำหรับวิเคราะห์ VOD ให้เตรียมภาพแผนที่ด้วย `tools/fetch_valorant_assets.py` ตามคู่มือ Phase 5 และเตรียม weights หากต้องการเปิด Minimap YOLO

## Phase 7 — Saved matches and real VOD diagnostics

Job history is stored in `output/jobs.db`. The first startup imports existing Phase 6 results when both JSON files are present. Jobs interrupted by a restart are marked failed. Run a single backend worker for the local GPU queue.

Use **Cancel Analysis** in the progress dialog to stop processing between frames. The current OCR or YOLO call can finish before the worker releases the files. To delete an old analysis, select it in **Recent Matches** and press the trash button. This removes the stored upload and both result files.

Export unannotated minimap crops from a 1080p VOD after checking the minimap ROI:

```powershell
.\.venv\Scripts\python.exe tools/export_hard_frames.py --video input/match.mp4 --start 60 --max-seconds 120 --expected-count 10
```

The exporter saves frames with fewer than the expected detections or any detection with confidence from 0.25 to 0.55. Set the expected count to fit the gameplay segment or use `--expected-count 0` to select only by confidence. Blank minimaps, replays, and post-elimination frames can also be selected. Review and label the PNGs under `datasets/real_hard_frames/` before fine-tuning.


## Phase 6: Running Full-Stack Web App

เปิด PowerShell สองหน้าต่างจากโฟลเดอร์ `esports-analytics-engine` ใช้ Python และโมเดลที่เตรียมตาม Phase 5 และ Node.js 22.12+ สำหรับเว็บ

หน้าต่างแรกเปิด API ที่ http://localhost:8000

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.app:app --reload --port 8000
```

หากเปิดใช้งาน virtual environment แล้ว รัน `uvicorn backend.app:app --reload --port 8000` ได้โดยตรง

หน้าต่างที่สองติดตั้งแพ็กเกจครั้งแรกแล้วเปิด Dashboard

```powershell
cd dashboard
npm install
npm run dev
```

ครั้งถัดไปใน shell ที่รองรับใช้ `cd dashboard && npm run dev` เปิด http://localhost:5173 หรือ http://127.0.0.1:5173 หากเปลี่ยนที่อยู่ API ให้กำหนด `VITE_API_URL` ใน `dashboard/.env.local` เช่น `VITE_API_URL=http://127.0.0.1:8000` แล้วเริ่ม Vite ใหม่

1. กด **Analyze VOD (.mp4)** ลากหรือเลือกไฟล์ MP4 1920×1080 แบบ FPS คงที่ เลือกแผนที่จาก `assets/minimaps/` ถ้าช่อง Match ID ว่างจะใช้ชื่อไฟล์
2. เปิด Minimap YOLO เมื่อมี `models/minimap_yolov8n.pt` หรือปิดเพื่อวิเคราะห์เฉพาะ Killfeed และสถิติ ตั้ง Max seconds เป็น 60 สำหรับช่วงทดสอบ หรือเว้นว่างเพื่ออ่านจนจบ ค่า Trade window เริ่มที่ 5 วินาที
3. กด **Start analysis** ระบบอัปโหลดไฟล์เต็มแม้กำหนด Max seconds จากนั้น SSE ส่งจำนวนเฟรมที่สุ่มวิเคราะห์เสร็จ (0–95%) และขั้นคำนวณสถิติกับบันทึกผล (96–100%) หาก SSE หลุด เว็บจะสอบถามสถานะจาก API แทน
4. เมื่อเสร็จ หน้าต่างวิเคราะห์จะปิดและโหลดผลพร้อมภาพแผนที่อัตโนมัติ หากกด **Run in background** ให้กลับมาเลือกงานที่เสร็จแล้วจาก **Recent Matches**

API ประมวลผลทีละงาน ใช้ Uvicorn หนึ่ง worker ประวัติอยู่ใน `output/jobs.db` และเปิดได้หลังรีสตาร์ต วิดีโอและผลลัพธ์อยู่ใน `output/jobs/{job_id}/` ได้แก่ `input.mp4`, `match_events.json` และ `analytics_summary.json` ใช้ Import JSON เปิดผลเก่าได้ ดูรายการ endpoint ที่ http://localhost:8000/docs

## ภาพรวม

อ่าน VOD ของ VALORANT หนึ่งแมตช์ต่อไฟล์ MP4 ขนาด 1920×1080 แบบ FPS คงที่ ประมวลผลบนเครื่องด้วย EasyOCR และเปิด YOLOv8n เพิ่มได้ด้วย `--enable-minimap` เพื่อเก็บตำแหน่ง Agent ในแต่ละรอบ

## ติดตั้งครั้งแรกบน Windows PowerShell

เปิด PowerShell ในโฟลเดอร์ `esports-analytics-engine` ใช้ Python 3.10 ขึ้นไป แนะนำ 3.12 ตามสภาพแวดล้อมที่ลองรัน หากมี `.venv` จาก Phase 1 ให้ข้ามเฉพาะบรรทัดแรกเพื่อติดตั้ง Ultralytics เพิ่ม

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install --force-reinstall --no-deps opencv-python==4.12.0.88
```

EasyOCR ดึง opencv-python-headless มาด้วย ทั้งสองแพ็กเกจใช้ชื่อโมดูล cv2 ร่วมกัน คำสั่งสุดท้ายจึงติดตั้งรุ่น GUI ทับเพื่อให้ลากกรอบได้ หากอัปเดตไลบรารีแล้ว selectROI เปิดไม่ได้ ให้รันคำสั่งสุดท้ายอีกครั้ง ครั้งแรกที่ใช้ main.py ต้องมีอินเทอร์เน็ตเพื่อดาวน์โหลดโมเดลภาษาอังกฤษ จากนั้นใช้แคชในเครื่อง

## ตรวจพิกัดก่อนเริ่ม

วางวิดีโอที่ `input/match.mp4` เลือกเวลาเป็นวินาทีที่เห็นทั้งคะแนน นาฬิกา และ killfeed เปลี่ยน 60 ให้ตรงกับคลิป

```powershell
.\.venv\Scripts\python.exe tools/roi_calibrator.py --video input/match.mp4 --at 60 --export-only
.\.venv\Scripts\python.exe tools/roi_calibrator.py --video input/match.mp4 --at 60
```

บรรทัดแรกเขียนภาพ `output/debug_frames/debug_roi.png` โดยไม่แก้ YAML บรรทัดที่สองเปิดหน้าต่างทีละโซน ลากกรอบแล้วกด Enter หรือ Space เพื่อยืนยัน กด C เพื่อคงค่าเดิม เมื่อครบจะบันทึก YAML และภาพตัวอย่างใหม่ เลือกแก้บางโซนได้ด้วย `--roi killfeed round_timer` หรือใช้ `--config` ชี้ไปยังสำเนา YAML ของแต่ละ HUD

พิกัดใน `configs/valorant_1080p.yaml` เป็นค่าเริ่มต้นโดยประมาณ รูปแบบ `[x1, y1, x2, y2]` วัดจากมุมซ้ายบน ไม่รวมขอบขวาและล่าง ครอบคะแนนแต่ละฝั่งเฉพาะเลข ครอบ killfeed ให้ครบทุกแถวและภาพตัวละครทั้งสองด้าน

## วิเคราะห์ Killfeed และเลขรอบ

```powershell
.\.venv\Scripts\python.exe main.py --video input/match.mp4 --config configs/valorant_1080p.yaml --match-id scrim01 --map Ascent --max-seconds 30 --debug --output output/preview.json
.\.venv\Scripts\python.exe main.py --video input/match.mp4 --match-id scrim01 --map Ascent
```

คำสั่งแรกอ่าน 30 วินาทีแรก พิมพ์คะแนน เวลา และรอบ พร้อมเก็บภาพตีกรอบเฟรมแรกและเฟรมที่พบคิลใหม่ใน `output/debug_frames/` คำสั่งที่สองอ่านจนจบและเขียนทับ `output/match_events.json` ถ้าต้องการเก็บหลายแมตช์ให้ตั้ง `--output` แยกกัน ค่าเริ่มต้นของ match_id คือชื่อไฟล์ไม่รวมนามสกุล ส่วน map คือ unknown

ปรับ `sample_fps` ใน YAML ได้ ค่าเริ่มต้น 3 ตัวอย่างต่อวินาที ยิ่งสูงยิ่งใช้เวลา OCR มากขึ้น โปรแกรมใช้เฟรมจริงได้สูงสุดตาม FPS ต้นทาง

## Phase 2 · ตำแหน่ง Agent บน Minimap

### 1. สร้างชุดข้อมูล

ใส่ภาพพื้นหลัง minimap เปล่าใน `assets/minimaps/` เป็น PNG หรือ JPG ควรใช้ภาพตัดจาก HUD ขนาดใกล้เคียง ROI จริง โปรแกรมจะปรับพื้นหลังเป็น 440×440 พิกเซล ใส่ไอคอน PNG โปร่งใสแบบ RGBA ใน `assets/agents/` หนึ่งไฟล์ต่อคลาส เช่น `jett.png` และ `sage.png` ชื่อไฟล์ไม่รวมนามสกุลคือชื่อคลาส ไฟล์ RGB สำหรับ Killfeed จะถูกข้าม

```powershell
.\.venv\Scripts\python.exe tools/generate_synthetic_minimap.py --num-images 1000 --val-ratio 0.2 --seed 42
```

ถ้ายังไม่มีภาพ ให้ใช้คำสั่งด้านล่างแทน โปรแกรมจะสร้างไฟล์จำลองในโฟลเดอร์ย่อย `dummy/` เฉพาะฝั่งที่ไม่มีภาพใช้งานได้

```powershell
.\.venv\Scripts\python.exe tools/generate_synthetic_minimap.py --create-dummy-assets --num-images 100
```

ผลอยู่ใน `datasets/minimap_yolo/` แยก `images/train`, `images/val`, `labels/train` และ `labels/val` พร้อม `data.yaml` ที่มีรายชื่อคลาสและ path ของเครื่องนี้ หากย้ายโฟลเดอร์ให้สร้างใหม่ ทุกครั้งที่สร้างจะเขียนทับชุด `synthetic_<เลข>` และลบส่วนเกินของชุดเดิม จึงควรเก็บข้อมูลตีกรอบเองแยกไว้

แต่ละภาพสุ่ม 1–10 ไอคอน ขนาดรวมวงสี 24–44 พิกเซล กำหนดระยะห่างตามรัศมี ผสมภาพด้วย alpha แล้วปรับความสว่าง ความเบลอ และ noise เล็กน้อย Label หนึ่งบรรทัดต่อไอคอนใช้ `class_id x_center y_center width height` โดยพิกัดและขนาดหารด้วยขนาดภาพแล้ว

### 2. เทรน YOLOv8n

```powershell
.\.venv\Scripts\python.exe tools/train_minimap_yolo.py --epochs 50 --imgsz 416 --batch 16 --device auto
```

ครั้งแรกต้องดาวน์โหลด `yolov8n.pt` ตัวเลือก auto ใช้ CUDA เมื่อ PyTorch มองเห็น GPU มิฉะนั้นใช้ CPU ระบุ `--device 0` หรือ `--device cpu` ได้ ลด batch หากหน่วยความจำไม่พอ ผลแต่ละรอบเก็บใน `runs/minimap*/` และคัดลอก best.pt ทับ `models/minimap_yolov8n.pt` เมื่อสำเร็จ

หากใช้ข้อมูลจำลอง ให้ใช้คำสั่งนี้เพื่อแยกน้ำหนักทดลองออกจากโมเดลหลัก

```powershell
.\.venv\Scripts\python.exe tools/train_minimap_yolo.py --epochs 16 --imgsz 256 --batch 8 --output models/demo.pt
```

### 3. วิเคราะห์ VOD พร้อม Killfeed

```powershell
.\.venv\Scripts\python.exe main.py --video input/match.mp4 --enable-minimap --debug --max-seconds 30 --output output/preview.json
.\.venv\Scripts\python.exe main.py --video input/match.mp4 --enable-minimap --match-id scrim01 --map Ascent
```

สำหรับตัวอย่างที่สร้างไว้บนเครื่องนี้ ใช้คลิปที่มีไอคอน A/B/C และโมเดลจำลองคู่กัน

```powershell
.\.venv\Scripts\python.exe main.py --video input/minimap_demo.mp4 --enable-minimap --minimap-model models/demo.pt --debug --output output/minimap_demo.json
```

- `--minimap-model` ใช้แทน `minimap_tracker.model_path` ใน YAML ซึ่งอ้างอิงจากโฟลเดอร์โปรเจกต์ ถ้าไม่มีโมเดลจะเตือนและคืน `positions: []` โดย Killfeed ทำงานต่อได้ เมื่อปิดการติดตามจะได้ลิสต์ว่างเช่นกัน
- ค่าเริ่มต้น `conf_threshold: 0.45` กรองผลความมั่นใจต่ำ และ `iou_threshold: 0.45` ควบคุมการรวมกรอบซ้อนของ YOLO ถ้าชื่อเดียวกันอยู่ทีมเดียวกันหลายจุดในเฟรมเดียว จะเก็บจุดที่มั่นใจสูงสุด ทีมตรงข้ามยังใช้ Agent เดียวกันได้
- `rounds[].positions[]` เก็บ timestamp เป็นวินาที, agent, team, x, y และ confidence พิกัดเป็นจุดกึ่งกลางกรอบเทียบกับภาพ minimap ที่ตัดแล้ว มุมซ้ายบน (0, 0) ขวาล่าง (1, 1) หากแผนที่หมุนหรือเลื่อนตามผู้เล่น พิกัดจะเปลี่ยนตามภาพ
- ขอบเขียวหรือฟ้าเป็น team_a แดงหรือส้มเป็น team_b ข้ามกรอบที่มีสีไม่พอระบุทีม ตรวจผลด้วย `--debug` ซึ่งเขียน `output/debug_frames/minimap_*.png` ทุกเฟรมตัวอย่างที่เก็บตำแหน่งได้ ใช้ `--max-seconds` จำกัดพื้นที่ดิสก์ระหว่างทดลอง
- โมเดล dummy เรียนรู้เฉพาะตัวอักษร A/B/C การวัดผลบนภาพสังเคราะห์อาจได้คะแนนสูงเพราะใช้พื้นหลังและไอคอนต้นแบบร่วมกัน ควรตรวจผลบน VOD จริงที่แยกไว้ก่อนใช้สรุปแมตช์

## Phase 3 · สถิติแท็กติก

ถ้ามี `output/match_events.json` อยู่แล้ว สรุปผลได้โดยไม่ต้องเปิด VOD หรือโหลดโมเดล คำสั่งจะแสดงตารางทีมและผู้เล่นใน Terminal และเขียน `output/analytics_summary.json` หลังตรวจข้อมูลด้วย Pydantic

```powershell
.\.venv\Scripts\python.exe tools/run_analytics.py
.\.venv\Scripts\python.exe tools/run_analytics.py --input output/minimap_demo.json --output output/analytics_preview.json --trade-window 5 --grid-size 20
```

เพิ่ม `--run-analytics` เพื่อสรุปอัตโนมัติหลังประมวลผล VOD คำสั่งนี้ใช้กริดเริ่มต้น 20×20 และเขียนผลสรุปลง `output/analytics_summary.json`

```powershell
.\.venv\Scripts\python.exe main.py --video input/match.mp4 --enable-minimap --run-analytics --trade-window 5
```

- `match_meta` ระบุแมตช์ แผนที่ จำนวนรอบในไฟล์ และช่วงเวลาสำหรับ Trade
- `rounds` เก็บ First Blood และ First Death ตามคิลแรกหลังเรียง timestamp ถ้าเวลาเท่ากันจะใช้ลำดับเดิมในไฟล์ รอบที่ไม่มีคิลใช้ `null` สำหรับทั้งสองค่า
- Trade ต้องเกิดในรอบเดียวกันและฆ่าผู้โจมตีเดิมภายในหน้าต่างที่กำหนด รวมคิลที่เวลาเท่ากันและตรงขอบ 5.0 วินาที คิลสวนหนึ่งครั้งชดเชยการตายล่าสุดของเพื่อนร่วมทีมที่เข้าเงื่อนไข และการตายหนึ่งครั้งได้เครดิตครั้งเดียว
- `teams` และ `players` รวมสถิติจาก Killfeed โดยจับชื่อผู้เล่นตามทีมและรวมชื่อที่ต่างกันเฉพาะตัวพิมพ์หรือช่องว่าง Trade Efficiency ใช้จำนวนการตายที่ถูกเทรดหารด้วยการตายทั้งหมด Headshot Rate ใช้จำนวนคิลที่ยืนยันว่าเป็น headshot หารด้วยคิลทั้งหมด ถ้าข้อมูล headshot ไม่ครบ ค่านี้จึงสะท้อนเฉพาะสัดส่วนที่ยืนยันได้ K/D เป็น `null` เมื่อไม่มีการตาย
- `heatmap.points_by_team` เก็บตำแหน่งแยกตามทีมและ Agent ส่วน `density_grid[y][x]` นับจำนวนตัวอย่างในแต่ละช่อง โดย (0, 0) อยู่มุมซ้ายบน กริดว่างมีค่า 0 ทุกช่อง ใช้ `HeatmapData.compute_density_grid(size, team=..., agent=...)` เมื่อต้องการกรองหรือเปลี่ยนขนาด

รันทดสอบด้วย pytest หลังติดตั้ง `requirements.txt`

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Phase 5: Real Assets & GPU Training Guide

รันใน PowerShell จากโฟลเดอร์ `esports-analytics-engine` ใช้ Python 3.12 บน Windows ตามเครื่องที่ทดสอบ การเตรียมภาพและโมเดลใช้อินเทอร์เน็ตครั้งแรก ส่วนการประมวลผล VOD ทำบนเครื่อง

### 1. เตรียม Git และ Python

คำสั่งนี้เรียก `git init` เฉพาะเมื่ออยู่นอก repository เดิม เพื่อให้ใช้ได้ทั้งโปรเจกต์เดี่ยวและ worktree ที่มีอยู่แล้ว

```powershell
git rev-parse --show-toplevel 2>$null
if ($LASTEXITCODE -ne 0) { git init }
if (!(Test-Path .venv/Scripts/python.exe)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip install --force-reinstall --no-deps opencv-python==4.12.0.88
```

### 2. ดาวน์โหลดภาพจาก VALORANT-API

```powershell
.\.venv\Scripts\python.exe tools/fetch_valorant_assets.py
```

ใช้ `displayIcon` ของ Agent ที่เล่นได้กับแผนที่ที่มีภาพ และ `killStreamIcon` ของอาวุธ เก็บ PNG ใน `assets/agents/`, `assets/minimaps/` และ `assets/weapons/` ตามลำดับ ชื่อตัวพิมพ์เล็ก เช่น KAY/O ใช้ `kayo.png` รันซ้ำเพื่อเก็บไฟล์ที่ขาด เพิ่ม `--overwrite` เพื่อโหลดทับรูปชื่อเดียวกัน ไฟล์ `headshot.png` ต้องใช้ภาพตัดจาก HUD ของวิดีโอเอง

### 3. ตรวจ CUDA

```powershell
.\.venv\Scripts\python.exe tools/check_gpu.py
```

ดูค่า `torch.cuda.is_available()` ชื่อ GPU, VRAM และผลคูณเมทริกซ์ หากขึ้น CPU-only และมี NVIDIA GPU พร้อมไดรเวอร์ที่รองรับ CUDA 12.8 ให้รันคำสั่งที่สคริปต์แสดงใน PowerShell แล้วตรวจซ้ำ ตัวอย่างใช้ [PyTorch รุ่น CUDA](https://pytorch.org/get-started/previous-versions/) คู่กับ torchvision ตามรุ่น การติดตั้งนี้ดาวน์โหลดหลาย GB ค่ารุ่น CUDA ใน nvidia-smi คือรุ่นที่ไดรเวอร์รองรับ ส่วนสคริปต์แสดง runtime ของ PyTorch

### 4. สร้างภาพและเทรน YOLOv8n

```powershell
.\.venv\Scripts\python.exe tools/generate_synthetic_minimap.py --num-images 1000 --val-ratio 0.2 --seed 42
.\.venv\Scripts\python.exe tools/train_minimap_yolo.py --epochs 50 --imgsz 416 --batch 16 --device auto
```

ตรวจชื่อคลาสใน `datasets/minimap_yolo/data.yaml` ก่อนเริ่มเทรน ใช้ `--device 0` เพื่อบังคับ GPU ตัวแรก หาก VRAM เต็มลด batch เหลือ 8 หรือ 4 เมื่อเสร็จสคริปต์แสดง mAP50, mAP50-95, Precision และ Recall จาก validation และคัดลอก best.pt ไปที่ `models/minimap_yolov8n.pt` ผลแต่ละ epoch อยู่ใน `runs/minimap*/results.csv` ตัวเลขวัดการตรวจกรอบและคลาสบนภาพสังเคราะห์ที่ใช้ไอคอนจริง การแยกทีมด้วยสี OCR และความแม่นยำบน VOD ต้องตรวจเพิ่มจากคลิปตัวอย่าง

### 5. ตรวจภาพจาก VOD

วางไฟล์ 1920×1080 ใน `input/` ปรับ ROI ตาม HUD แล้วประเมินช่วงต้นคลิป ค่าเริ่มต้น 60 วินาที

```powershell
.\.venv\Scripts\python.exe tools/roi_calibrator.py --video input/match.mp4 --at 30 --export-only
.\.venv\Scripts\python.exe tools/evaluate_vod_sample.py --video input/match.mp4 --map Ascent --max-seconds 120
```

เลือกไฟล์อื่นด้วย `--config` และ `--minimap-model` ได้ สคริปต์ต้องพบโมเดลก่อนเริ่ม แต่ละครั้งสร้างโฟลเดอร์ใหม่ใน `output/debug_eval/` เก็บ `match_events.json`, `analytics_summary.json` และภาพ JPG ทุกวินาทีและเมื่อรายชื่อใน Killfeed เปลี่ยน ภาพแสดงกรอบ ROI, Agent ที่ผ่านการกรอง, เวลา, เลขรอบ และชื่อที่ OCR อ่านได้ใต้ภาพ ตรวจเทียบกับวิดีโอ ณ เวลานั้น เปิด JSON ทั้งคู่ใน Dashboard ได้โดยใช้ Import JSON

## อ่านผล Killfeed และข้อจำกัด

- ใน `rounds[].kills[]` ค่า timestamp คือวินาทีแรกที่ตรวจพบแถว killer และ victim เป็น object มี name, team, agent สีเขียวหรือฟ้าหมายถึง team_a สีแดงหมายถึง team_b ตามภาพในเฟรมนั้น หากผู้สังเกตการณ์สลับสี ทีมอาจไม่ตรงกับรายชื่อเดิม
- ตรวจแถวจากแถบสีคู่ที่อยู่ระดับเดียวกันและอ่านชื่ออักษรละติน HUD แบบทัวร์นาเมนต์ สีอื่น ฟอนต์เล็ก ภาพบีบอัด หรือแถวที่มี assist อาจทำให้อ่านผิดหรือพลาดได้ การปรับ ROI เปลี่ยนเฉพาะตำแหน่งภาพ
- วางภาพไอคอนที่ตัดพอดีขนาดจริงจาก HUD เดียวกัน เช่น `assets/agents/Jett.png`, `assets/weapons/Vandal.png` และ `assets/weapons/headshot.png` ใช้ชื่อไฟล์เป็นป้ายกำกับ จับคู่ที่ขนาดเดิมด้วยเกณฑ์ 0.78 ถ้าไม่พบ agent หรือ weapon จะเป็น null หากไม่มี headshot.png ค่า is_headshot เป็น null เมื่อมีเทมเพลตจะเป็น true หรือ false ตามผลจับคู่
- รอบเริ่มจากคะแนนรวมบวกหนึ่งเมื่ออ่านตรงกันสองครั้ง ก่อนยืนยันจะใช้รอบ 1 ชั่วคราว หากอ่านคะแนนไม่ได้ตลอดจะเตือนและเก็บไว้รอบ 1 เมื่อคะแนนเพิ่มหนึ่งแต้ม รอเวลามากกว่า 7 วินาทีสองครั้ง หรือคะแนนคงที่อย่างน้อย 6 ตัวอย่างเมื่ออ่านเวลาไม่ได้ ออกแบบสำหรับแมตช์ต่อเนื่อง คลิปตัดข้ามรอบหรือรีเพลย์อาจจัดรอบผิด
- กรองชื่อคล้ายกันตั้งแต่ 80% ทั้งสองคนและอาวุธเดียวกันหรือไม่ทราบชนิด ภายใน `kill_cooldown_sec` 6 วินาทีนับจากครั้งล่าสุดที่เห็น อาจรวมคิลจริงที่เกิดซ้ำเร็วหลังชุบชีวิต
- รันการตรวจตรรกะในเครื่องด้วย `.\.venv\Scripts\python.exe -m unittest -v`
