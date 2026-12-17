# THARIT-IoT EXPANSION SERIES — ISOLATED RS485 (`THARIT-EXP-RS485-01` REV 1.0)

เอกสารทางวิศวกรรมฉบับสมบูรณ์สำหรับบอร์ดขยายสัญญาณ **RS-485 แบบแยกกราวด์ (Isolated RS-485 Carrier Board)** ที่ออกแบบขึ้นเพื่อรองรับโมดูลสำเร็จรูป **ISORS485 Module V1 (`CA-IS2092A`)** สำหรับใช้งานร่วมกับบอร์ดหลัก **ESP32-S3 (THARIT-IoT)**

* **รหัสบอร์ด:** `THARIT-EXP-RS485-01` (`REV 1.0`)
* **ผู้พัฒนา:** IT ENGINEERING - GROUP 01, CHIANG MAI TECHNICAL COLLEGE (2026)
* **โปรแกรมออกแบบ:** KiCad 10.0 (`rs485_iso_exp.kicad_pro`)
* **สคริปต์ตัวสร้างโปรเจค:** [generate_pcb_v2_kicad.py](file:///c:/Project/IoT/scripts/generate_pcb_v2_kicad.py)

---

## 1. ภาพรวมและข้อมูลจำเพาะทางฮาร์ดแวร์ (Hardware Specifications)

| คุณสมบัติ (Specification) | รายละเอียด (Details) |
| :--- | :--- |
| **ขนาดแผ่นวงจรพิมพ์ (Board Size)** | **70.0 × 50.0 mm** (ความหนามาตรฐาน 1.6 mm) |
| **โครงสร้างเลเยอร์ (Layer Stackup)** | **Double-Layer (`F.Cu` + `B.Cu` + Via)** — เดินลายวงจร 2 หน้ามาตรฐานโรงงาน ไม่ต้องใช้ลวดจัมเปอร์ `0 Ω` (`JW`) บนบอร์ด |
| **ชนิดอุปกรณ์ (Component Type)** | **Through-Hole (THT) 100%** — อุปกรณ์ขาเสียบทั้งหมด บัดกรีด้วยมือได้ง่าย |
| **รูยึดบอร์ด (Mounting Holes)** | 4× **M3** (เจาะรู 3.2 mm) ที่มุมทั้ง 4 ด้าน `(3.5, 3.5)`, `(66.5, 3.5)`, `(3.5, 46.5)`, `(66.5, 46.5)` mm |
| **กฎการเดินลาย (Design Rules)** | ความกว้างลายขั้นต่ำ `0.30 mm` (ใช้งานจริง `0.32 – 0.70 mm`), ระยะห่างขั้นต่ำ (Clearance) `0.25 mm` |
| **โมดูลหลักที่รองรับ** | **ISORS485 Module V1** (ชิป `CA-IS2092A` มีภาคแยกกราวด์และ DC-DC ในตัว พร้อม Screw Terminal A/B บนตัวโมดูล) |

### ไฟล์ในโปรเจค (`c:\Project\IoT\pcb v2`)
* **Schematic:** [rs485_iso_exp.kicad_sch](file:///c:/Project/IoT/pcb%20v2/rs485_iso_exp.kicad_sch) | [PDF](file:///c:/Project/IoT/pcb%20v2/rs485_iso_exp_schematic.pdf)
* **PCB Layout:** [rs485_iso_exp.kicad_pcb](file:///c:/Project/IoT/pcb%20v2/rs485_iso_exp.kicad_pcb) | [ลายทองแดง B.Cu (SVG)](file:///c:/Project/IoT/pcb%20v2/rs485_iso_exp_pcb_bcu.svg)
* **ภาพ 3D Render:** [มุมบน (Top)](file:///c:/Project/IoT/pcb%20v2/rs485_iso_exp_3d_top.png) | [มุมเฉียง (Isometric)](file:///c:/Project/IoT/pcb%20v2/rs485_iso_exp_3d_iso.png)

---

## 2. สถาปัตยกรรมวงจร (System Architecture)

บอร์ดทำหน้าที่เป็น **Carrier Board** เชื่อมต่อระหว่างไมโครคอนโทรลเลอร์ (`J1`) กับโมดูล `ISORS485 Module V1` (`U1`) โดยเพิ่มวงจรกรองไฟ, วงจรเลือกโหมดควบคุมทิศทาง, ไฟ LED แสดงสถานะ, พอร์ตขยาย `J2 AUX` และจุดวัดสัญญาณ `TP1–TP6`:

```mermaid
flowchart LR
    HOST["J1: HOST (ESP32-S3)<br>5V, 3V3, TX, RX, DIR, GND"] --> PWR["Power Decoupling<br>C1 (10uF), C2 (100nF)"]
    HOST --> JP2["JP2: DIR Selector<br>+ R5 (10k Pulldown)"]
    HOST --> LEDS["Status LEDs (D1-D4)<br>5V, VIO, TX, RX"]
    HOST --> J2["J2 AUX (1x6)<br>3V3, GND, TX, RX, DIR, AUX"]
    HOST --> TP["Test Points<br>TP1 - TP6"]
    PWR --> U1["U1: ISORS485 Module V1<br>(CA-IS2092A Isolated)"]
    JP2 --> U1
    U1 --> BUS["RS-485 Bus (A / B)<br>บน Screw Terminal ของโมดูล"]
```

---

## 3. รายละเอียดจุดเชื่อมต่อและขาพิน (Pinout & Connectors)

### 3.1 `J1` — Host Connector (1×6 Pin Header, 2.54 mm)
ใช้เชื่อมต่อกับ **บอร์ดหลัก ESP32-S3**:

| Pin | ชื่อสัญญาณ (Net) | หน้าที่การทำงาน |
| :---: | :--- | :--- |
| **1** | `+5V` | รับไฟ 5V จากบอร์ดหลัก ไปเลี้ยงภาค Isolated DC-DC ของ `U1`, ตัวเก็บประจุ `C1/C2`, `TP1` และไฟ `D1` |
| **2** | `+3V3` | รับไฟ 3.3V จากบอร์ดหลัก ไปเลี้ยง Logic (`VIO`) ของ `U1`, วงจร LED `D2–D4`, `TP2` และ `J2` |
| **3** | `TX` | รับสัญญาณ UART TX จาก ESP32-S3 เข้าขา `DI` ของ `U1`, `D3 (TX_LED)`, `TP3` และ `J2` |
| **4** | `RX` | รับสัญญาณ UART RX จากขา `RO` ของ `U1` ส่งกลับเข้า ESP32-S3, `D4 (RX_LED)`, `TP4` และ `J2` |
| **5** | `DIR` | รับสัญญาณควบคุมทิศทาง (GPIO) จาก ESP32-S3 เข้า `JP2` ขา 1, `R5` (10 kΩ Pulldown), `TP5` และ `J2` |
| **6** | `GND` | กราวด์ร่วมฝั่ง MCU (`ESP32-S3`, `U1`, `C1/C2`, `R5`, `D1/D2`, `TP6`, `J2`) |

### 3.2 `U1` — ISORS485 Module V1 Socket (1×6 Pin Socket, 2.54 mm)
ช่องเสียบโมดูล **WeAct Studio RS485 ISO (`ISORS485 Module V1`)** ด้าน Logic โดยจัดเรียงขาให้ตรงกับบอร์ดจริง (หงายด้านอุปกรณ์ขึ้น ขาอยู่ด้านซ้าย เรียงจากบนลงล่าง `RO → 5V`; ส่วนสาย RS-485 `A+`, `B-`, `G1` ต่อเข้ากับช่องเสียบด้านขวาบนตัวโมดูลโดยตรง):

| Pin | ชื่อขาบนโมดูล | Net บนบอร์ด | คำอธิบาย |
| :---: | :--- | :--- | :--- |
| **1** | `RO` | `RX` | Receiver Output (ส่งข้อมูลเข้า UART RX ของ MCU) |
| **2** | `DE / RE̅` | `MOD_DE_RE` | ขาควบคุมทิศทางส่ง/รับ (รับสัญญาณจากขากลางของ `JP2`) |
| **3** | `DI` | `TX` | Driver Input (รับข้อมูลจาก UART TX ของ MCU) |
| **4** | `G` | `GND` | กราวด์ฝั่ง MCU (แยกอิสระจากกราวด์ฝั่ง Bus `G1` ภายในโมดูล) |
| **5** | `VIO` | `+3V3` | แรงดันอ้างอิง Logic ฝั่ง MCU (3.3V) |
| **6** | `5V` | `+5V` | ไฟเลี้ยงภาค Isolated DC-DC ของโมดูล |

### 3.3 `J2` (`J2 AUX`) — Auxiliary Expansion Header (1×6 Pin Header, 2.54 mm)
พอร์ตต่อพ่วงเสริมสำหรับต่อ Logic Analyzer, จอแสดงผล, หรืออุปกรณ์เสริมฝั่ง 3.3V:

| Pin | ชื่อสัญญาณ (Net) | คำอธิบาย |
| :---: | :--- | :--- |
| **1** | `+3V3` | ไฟเลี้ยง 3.3V |
| **2** | `GND` | กราวด์ร่วมฝั่ง MCU |
| **3** | `TX` | สัญญาณ `TX` (พ่วงขนานกับ `J1`) |
| **4** | `RX` | สัญญาณ `RX` (พ่วงขนานกับ `J1`) |
| **5** | `DIR` | สัญญาณ `DIR` (พ่วงขนานกับ `J1`) |
| **6** | `AUX_GPIO` | ขาสำรอง (ต่อเฉพาะที่ Header เพื่อใช้งานต่อสายเพิ่มในอนาคต) |

### 3.4 `JP2` — Direction Mode Selector (1×3 Pin Header, 2.54 mm)
จัมเปอร์เลือกโหมดควบคุมทิศทางการรับ-ส่งข้อมูลของโมดูล `U1`:

| การเสียบ Jumper | การเชื่อมต่อ | โหมดการทำงาน |
| :--- | :--- | :--- |
| **ขา 1–2 (`MCU_DIR`)** | `DIR` ↔ `MOD_DE_RE` | **MCU Control (แนะนำสำหรับ Modbus RTU):** ให้ ESP32-S3 สั่งสลับโหมดส่ง (`HIGH`) / รับ (`LOW`) ผ่านขา `DIR` โดยมี `R5 (10 kΩ)` ดึงลง `GND` ให้เริ่มที่โหมดรับเสมอเมื่อ MCU รีเซ็ต |
| **ขา 2–3 (`MODULE_DIR`)** | `MOD_DE_RE` ↔ `NC` | **Auto-Direction:** ตัดสัญญาณ `DIR` จาก MCU ออก (ปล่อยขา `DE/RE̅` ลอย) เพื่อให้โมดูล `ISORS485 V1` จัดการทิศทางอัตโนมัติ (หากตัวโมดูลรองรับ) |

### 3.5 `TP1–TP6` — Test Points (THT Pad 2.0 mm / Drill 1.0 mm)
จุดวัดสัญญาณสำหรับมัลติมิเตอร์หรือ Oscilloscope เรียงตามลำดับบนบอร์ด (ขวาไปซ้าย):
* `TP1`: `+5V` | `TP2`: `+3V3` | `TP3`: `TX` | `TP4`: `RX` | `TP5`: `DIR` | `TP6`: `GND`

---

## 4. วงจรย่อยและหลักการทำงาน (Sub-Circuits)

1. **วงจรกรองไฟเลี้ยง (Power Decoupling):**
   * `C1` (`10 µF` Electrolytic) และ `C2` (`100 nF` Ceramic) ต่อคร่อมระหว่าง `+5V` และ `GND` ใกล้กับขาจ่ายไฟของ `U1` เพื่อลด Ripple และสัญญาณรบกวนความถี่สูงก่อนเข้าสู่ภาค Isolated DC-DC ของโมดูล
2. **วงจรไฟสถานะ (Status LEDs — ต่อตรงแบบ THT ไม่ใช้ IC Buffer):**
   * `D1 (5V)` + `R1 (1.5 kΩ)`: ต่อ `+5V → R1 → D1 → GND` ติดสว่างตลอดเมื่อมีไฟ 5V เข้าบอร์ด
   * `D2 (VIO)` + `R2 (1 kΩ)`: ต่อ `+3V3 → R2 → D2 → GND` ติดสว่างตลอดเมื่อมีไฟ 3.3V เข้าบอร์ด
   * `D3 (TX)` + `R3 (1 kΩ)`: ต่อแบบ **Active-LOW** (`+3V3 → R3 → D3 → TX`) เนื่องจากสัญญาณ UART Idle อยู่ที่ระดับ Logic HIGH (3.3V) หลอด `D3` จึงดับในสภาวะปกติ และจะกระพริบติดทันทีเมื่อมีการส่งข้อมูลบิต LOW
   * `D4 (RX)` + `R4 (1 kΩ)`: ต่อแบบ **Active-LOW** (`+3V3 → R4 → D4 → RX`) หลอด `D4` จะกระพริบติดทันทีเมื่อโมดูลรับข้อมูลจากบัส RS-485 กลับมาที่ MCU
3. **วงจร Pulldown ขา DIR:**
   * `R5 (10 kΩ)` ต่อระหว่าง `DIR` กับ `GND` ป้องกันขา `DE/RE̅` ลอยขณะ ESP32-S3 กำลังบูตหรือรีเซ็ต ทำให้บัสไม่ค้างในโหมดส่ง

---

## 5. รายการอุปกรณ์ (Bill of Materials — BOM)

| Ref | Value | Qty | Footprint (KiCad THT) | หน้าที่ |
| :--- | :--- | :---: | :--- | :--- |
| `U1` | `ISORS485_Module_V1` | 1 | `PinSocket_1x06_P2.54mm_Vertical` | ซ็อกเก็ตเสียบโมดูล ISORS485 V1 |
| `J1` | `HOST_ESP32` | 1 | `PinHeader_1x06_P2.54mm_Vertical` | พอร์ตเชื่อมต่อบอร์ดหลัก ESP32-S3 |
| `J2` | `J2_AUX` | 1 | `PinHeader_1x06_P2.54mm_Vertical` | พอร์ตขยาย/ดีบักเสริม |
| `JP2` | `DIR_SEL` | 1 | `PinHeader_1x03_P2.54mm_Vertical` | จัมเปอร์เลือกโหมด DIR (+ Jumper Cap 1 ชิ้น) |
| `C1` | `10uF` | 1 | `CP_Radial_D5.0mm_P2.50mm` | ตัวเก็บประจุ Electrolytic กรองไฟ +5V |
| `C2` | `100nF` | 1 | `C_Disc_D5.0mm_W2.5mm_P5.00mm` | ตัวเก็บประจุ Ceramic Bypass +5V |
| `R1` | `1.5k` | 1 | `R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal` | ตัวต้านทานจำกัดกระแส LED 5V |
| `R2, R3, R4` | `1k` | 3 | `R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal` | ตัวต้านทานจำกัดกระแส LED VIO, TX, RX |
| `R5` | `10k` | 1 | `R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal` | ตัวต้านทาน Pulldown ขา DIR |
| `D1, D2, D3, D4` | `LED 3mm` | 4 | `LED_D3.0mm` | ไฟสถานะ `5V`, `VIO`, `TX`, `RX` |
| `TP1–TP6` | `TestPoint` | 6 | `TestPoint_THTPad_D2.0mm_Drill1.0mm` | จุดวัดสัญญาณ (ไม่ต้องใส่หัวเข็ม หรือใส่ Pin Header 1x1) |
| `H1–H4` | `M3` | 4 | `MountingHole_3.2mm_M3` | รูยึดน็อต M3 (4 มุมบอร์ด) |

---

## 6. ผลการตรวจสอบทางวิศวกรรม (ERC & DRC Verification)

ตรวจสอบความถูกต้องด้วยเครื่องมือ `kicad-cli` เวอร์ชัน 10.0 โดยตรง:
* **Schematic ERC ([erc_report.rpt](file:///c:/Project/IoT/pcb%20v2/erc_report.rpt)):** **0 Errors, 0 Warnings**
* **PCB DRC + Schematic Parity ([drc_report.rpt](file:///c:/Project/IoT/pcb%20v2/drc_report.rpt)):** **0 DRC violations, 0 unconnected pads, 0 Footprint errors**

---

## 7. คำแนะนำการประกอบและใช้งาน (Assembly & Testing)

1. **ลำดับการบัดกรี (แนะนำสำหรับบอร์ด THT):**
   * บัดกรีอุปกรณ์ที่เตี้ยที่สุดก่อน: `R1–R5` → `C2` → `D1–D4` (สังเกตขั้วบวก/ลบ: ขายาว = Anode, ด้านบาก/ขาสั้น = Cathode) → `J1, J2, JP2` → `C1` (สังเกตขั้ว `+`) → `U1` (Pin Socket 1×6)
2. **การตรวจสอบก่อนเสียบโมดูล `U1`:**
   * ใช้มัลติมิเตอร์วัดความต่อเนื่องระหว่าง `TP1 (+5V)` กับ `TP6 (GND)` และ `TP2 (+3V3)` กับ `TP6 (GND)` ต้องไม่ช็อตถึงกัน
   * จ่ายไฟ 5V และ 3.3V ที่ `J1` แล้วตรวจว่า `D1 (5V)` และ `D2 (VIO)` ติดสว่างพร้อมวัดแรงดันที่ `TP1` (~5V) และ `TP2` (~3.3V)
3. **การทดสอบสื่อสาร:**
   * เสียบโมดูล `ISORS485 Module V1` ลงบน `U1` โดยหงายด้านอุปกรณ์ขึ้น (ตรวจสอบให้ขา `RO` ตรงกับ Pin 1 ด้านบน และ `5V` ตรงกับ Pin 6 ด้านล่าง)
   * เสียบ Jumper ที่ `JP2` ขา `1–2` (สำหรับใช้ขา `DIR` จาก ESP32-S3)
   * เมื่อส่งข้อมูล Modbus RTU ผ่าน UART จะสังเกตเห็นหลอด `D3 (TX)` และ `D4 (RX)` กระพริบสลับกันตามจังหวะรับ-ส่งข้อมูล
