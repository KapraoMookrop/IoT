import os
import shutil
import pathlib
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import parse_xml, OxmlElement
from docx.oxml.ns import nsdecls, qn

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent
SRC_DOCX = ROOT_DIR / "docs" / "Chatchawan Taja - ใบงานที่ 4 การออกแบบวงจรและทบทวนแบบทางวิศวกรรม.docx"
OUT_COMPLETED_DOCX = ROOT_DIR / "docs" / "Chatchawan Taja - ใบงานที่ 4 การออกแบบวงจรและทบทวนแบบทางวิศวกรรม (Completed).docx"
OUT_GROUP_DOCX = ROOT_DIR / "docs" / "Group01_Engineering_Design_Rev0.1.docx"
SCH_IMG_PATH = ROOT_DIR / "images" / "schematic_rev01_kicad.png"

NAVY_HEX = "1E3A5F"
SUBHEAD_HEX = "E2E8F0"
ZEBRA_HEX = "F8FAFC"
BORDER_HEX = "CBD5E1"

COLOR_NAVY = RGBColor(0x1E, 0x3A, 0x5F)
COLOR_DARK = RGBColor(0x1E, 0x29, 0x3B)
COLOR_MUTED = RGBColor(0x47, 0x55, 0x69)
COLOR_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
COLOR_GREEN = RGBColor(0x15, 0x80, 0x3D)
COLOR_AMBER = RGBColor(0xB4, 0x53, 0x09)
COLOR_RED = RGBColor(0xB9, 0x1C, 0x1C)


def set_run_font(run, font_name="Angsana New", size_pt=14, bold=False, italic=False, color=COLOR_DARK):
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = parse_xml(
        f'<w:rFonts {nsdecls("w")} w:ascii="{font_name}" w:hAnsi="{font_name}" w:cs="{font_name}" w:eastAsia="{font_name}"/>'
    )
    rPr.append(rFonts)


def set_cell_shading(cell, fill_hex: str):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for m, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{m}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def style_table_borders(table, border_hex=BORDER_HEX):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f"""
        <w:tblBorders {nsdecls("w")}>
            <w:top w:val="single" w:sz="6" w:space="0" w:color="{border_hex}"/>
            <w:bottom w:val="single" w:sz="8" w:space="0" w:color="{NAVY_HEX}"/>
            <w:left w:val="single" w:sz="6" w:space="0" w:color="{border_hex}"/>
            <w:right w:val="single" w:sz="6" w:space="0" w:color="{border_hex}"/>
            <w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>
            <w:insideV w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>
        </w:tblBorders>
        """
    )
    tblPr.append(borders)


def set_row_cant_split(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


def set_row_header(row):
    trPr = row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))


def write_cell(
    cell,
    text: str,
    size_pt=12.5,
    bold=False,
    color=COLOR_DARK,
    align=WD_ALIGN_PARAGRAPH.LEFT,
    valign=WD_ALIGN_VERTICAL.CENTER,
    fill_hex=None,
):
    cell.text = ""
    cell.vertical_alignment = valign
    set_cell_margins(cell)
    if fill_hex:
        set_cell_shading(cell, fill_hex)
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        p = cell.paragraphs[0] if idx == 0 else cell.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.08
        r = p.add_run(line)
        set_run_font(r, size_pt=size_pt, bold=bold, color=color)


def add_section_heading(doc, title: str, space_before=14):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="12" w:space="3" w:color="{NAVY_HEX}"/></w:pBdr>'
    )
    pPr.append(pBdr)
    r = p.add_run(title)
    set_run_font(r, size_pt=17, bold=True, color=COLOR_NAVY)
    return p


def add_sub_heading(doc, title: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    set_run_font(r, size_pt=15, bold=True, color=COLOR_NAVY)
    return p


def add_body_para(doc, text: str, bold_prefix: str = None, size_pt=14, space_after=4):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(1)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.12
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        set_run_font(r_pre, size_pt=size_pt, bold=True, color=COLOR_DARK)
    r = p.add_run(text)
    set_run_font(r, size_pt=size_pt, bold=False, color=COLOR_DARK)
    return p


def create_styled_table(doc, headers, col_widths_in, rows_data, center_cols=(), status_col=None):
    table = doc.add_table(rows=1 + len(rows_data), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    style_table_borders(table)

    # Header row
    hdr_row = table.rows[0]
    set_row_header(hdr_row)
    set_row_cant_split(hdr_row)
    for ci, htext in enumerate(headers):
        cell = hdr_row.cells[ci]
        cell.width = Inches(col_widths_in[ci])
        write_cell(
            cell,
            htext,
            size_pt=12.5,
            bold=True,
            color=COLOR_WHITE,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            fill_hex=NAVY_HEX,
        )

    # Data rows
    for ri, rdata in enumerate(rows_data):
        row = table.rows[ri + 1]
        set_row_cant_split(row)
        bg = ZEBRA_HEX if ri % 2 == 1 else None
        for ci, val in enumerate(rdata):
            cell = row.cells[ci]
            cell.width = Inches(col_widths_in[ci])
            align = WD_ALIGN_PARAGRAPH.CENTER if ci in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            txt_color = COLOR_DARK
            is_bold = ci == 0
            if status_col is not None and ci == status_col:
                is_bold = True
                if "Resolved" in val or ("Verified" in val and "TBR" not in val):
                    txt_color = COLOR_GREEN
                elif "Open" in val:
                    txt_color = COLOR_RED
                elif "TBR" in val or "Pending" in val:
                    txt_color = COLOR_AMBER
            write_cell(
                cell,
                val,
                size_pt=11.5,
                bold=is_bold,
                color=txt_color,
                align=align,
                valign=WD_ALIGN_VERTICAL.TOP,
                fill_hex=bg,
            )
    return table


def build_completed_worksheet():
    doc = docx.Document(str(SRC_DOCX))

    # Adjust page margins slightly so wide engineering tables fit cleanly on A4 portrait
    for section in doc.sections:
        section.left_margin = Inches(0.65)
        section.right_margin = Inches(0.65)
        section.top_margin = Inches(0.70)
        section.bottom_margin = Inches(0.70)

    # Remove trailing blank paragraphs at the end of original prompt
    while doc.paragraphs and not doc.paragraphs[-1].text.strip():
        p_el = doc.paragraphs[-1]._element
        p_el.getparent().remove(p_el)

    # Page break before engineering submission report
    doc.add_page_break()

    # =========================================================================
    # HEADER BANNER & GROUP 01 METADATA TABLE
    # =========================================================================
    add_section_heading(
        doc,
        "ส่วนรายงานผลการออกแบบและทบทวนแบบทางวิศวกรรม (Group01_Engineering_Design_Rev0.1)",
        space_before=0,
    )

    meta_rows = [
        ("รหัสเอกสาร / Revision", "Group01_Engineering_Design_Rev0.1  (Schematic Rev.0.1 — แบบร่างสำหรับตรวจทบทวน ยังไม่อนุมัติผลิต PCB)"),
        ("กลุ่มโครงงาน / รายวิชา", "กลุ่มที่ 1 (Group 01 : RS-485 / Modbus RTU)  |  รายวิชา IoT-B.Sc.2-69 ระดับปริญญาตรี ชั้นปีที่ 2"),
        ("ชื่อโมดูลส่วนขยาย (Expansion Board)", "RS-485 Industrial Extension Module สำหรับเชื่อมต่อเซนเซอร์วัดอุณหภูมิ-ความชื้น XY-MD02 (SHT20) ร่วมกับชุดฝึก THARIT-IoT Training Kit"),
        ("วันที่จัดทำเอกสาร", "26 พฤศจิกายน 2569"),
        (
            "คณะผู้จัดทำและบทบาทหน้าที่จริง",
            "1. นายชัชวาล ตาจา — System Architect & Requirements Lead (กำหนดสถาปัตยกรรมวงจร, วิเคราะห์ Power Domain, Interface Table และทบทวนความเสี่ยง)\n"
            "2. นายชาญณรงค์ บุญยาว — Hardware Schematic & PCB Design Engineer (ออกแบบผังวงจร KiCad 10 Schematic Rev.0.1, กำหนด Reference Designator/Footprint และตรวจ ERC)\n"
            "3. นายณัฐชนน ดอกจันทร์ — Embedded Firmware & Modbus Protocol Engineer (วิเคราะห์สัญญาณ UART TX/RX และจังหวะควบคุม Half-Duplex ขา DE/RE ร่วมกับวงจร Pulldown)\n"
            "4. นายภานุวัฒน์ ศรีรักษา — Hardware Assembly, QA & Documentation Specialist (รวบรวมและตรวจสอบ Datasheet References เลขหน้า/ตารางจริง และจัดทำบันทึก Design Review Log)",
        ),
    ]
    t_meta = doc.add_table(rows=len(meta_rows), cols=2)
    t_meta.alignment = WD_TABLE_ALIGNMENT.CENTER
    t_meta.autofit = False
    style_table_borders(t_meta)
    for ri, (k, v) in enumerate(meta_rows):
        set_row_cant_split(t_meta.rows[ri])
        c0, c1 = t_meta.rows[ri].cells[0], t_meta.rows[ri].cells[1]
        c0.width = Inches(2.15)
        c1.width = Inches(4.80)
        write_cell(c0, k, size_pt=12.5, bold=True, color=COLOR_NAVY, fill_hex=SUBHEAD_HEX, valign=WD_ALIGN_VERTICAL.TOP)
        write_cell(c1, v, size_pt=12.5, bold=(ri == 0), color=COLOR_DARK, valign=WD_ALIGN_VERTICAL.TOP)

    # =========================================================================
    # DELIVERABLE 1: 1. SCHEMATIC REV.0.1
    # =========================================================================
    add_section_heading(doc, "1. ผังวงจรอิเล็กทรอนิกส์ต้นแบบ (Schematic Rev.0.1)")

    add_body_para(
        doc,
        "ผังวงจรอิเล็กทรอนิกส์ต้นแบบรุ่น Rev.0.1 จัดทำด้วยโปรแกรม KiCad EDA 10.0 โดยแบ่งโครงสร้างทางวิศวกรรมออกเป็น 5 โซนการทำงานที่ชัดเจน แสดง Reference Designator และค่าอุปกรณ์ (Component Value) เฉพาะที่มีข้อมูลยืนยันจาก Datasheet ผู้ผลิต พร้อมแยกขอบเขตแหล่งจ่ายไฟ (Power Domain) และการเชื่อมต่อกราวด์ร่วม (Ground Connection) ดังนี้:",
    )

    add_body_para(
        doc,
        "รับไฟเลี้ยง 3.3V DC จากรางไฟของบอร์ดหลัก THARIT-IoT Training Kit ผ่านขั้วต่อ CN1 (Pin 2) เพื่อจ่ายเลี้ยงชิปแปลงสัญญาณ U1 (SP3485EN-L/TR ขา 8 VCC) โดยตรง พร้อมตัวเก็บประจุกรองความถี่สูง C1 (100 nF) วางชิดขา VCC, ตัวต้านทาน Fail-Safe Pull-up R_PU (4.7 kΩ) และวงจรไฟแสดงสถานะ R1 + LED1 (PWR) ทำให้ระดับตรรกะดิจิทัลฝั่ง UART (DI, RO, DE, /RE) ทำงานที่ 3.3V เข้ากันได้กับไมโครคอนโทรลเลอร์ ESP32-S3 โดยไม่ต้องใช้วงจรแปลงระดับแรงดัน",
        bold_prefix="• โซนพลังงานที่ 1 — 3.3V Logic Power Domain (+3V3): ",
    )
    add_body_para(
        doc,
        "แยกแหล่งจ่ายไฟสำหรับหัววัดเซนเซอร์อุตสาหกรรม XY-MD02 ออกต่างหากผ่านจัมเปอร์ 3 ขา J_PWR (1x3 Header) โดยกรณีสายสั้นในห้องแล็บ (< 10 เมตร) เลือกช็อตขา 1-2 เพื่อดึงไฟ +5V จาก CN1 (Pin 1) และกรณีเดินสายระยะไกลเลือกช็อตขา 2-3 เพื่อรับไฟเลี้ยงภายนอก EXT_12_24V (DC 12V–24V) ลดปัญหาแรงดันตกคร่อมสาย (Voltage Drop) พร้อมกรองไฟระลอกด้วย C2 (10 µF / 50V) ก่อนจ่ายออกไปยังช่อง TB1 (Pin 1: V+)",
        bold_prefix="• โซนพลังงานที่ 2 — Dual-Source Sensor Power Domain (+5V / EXT 12–24V → V_SENS): ",
    )
    add_body_para(
        doc,
        "เชื่อมกราวด์จากบอร์ด THARIT-IoT (CN1 Pin 6), ขากราวด์ของชิป U1 (Pin 5), ขาระบายกระแสเสิร์จของ TVS Diode Array D1 (SM712 Pin 3) และขั้วกราวด์สายเซนเซอร์ TB1 (Pin 4) เข้าสู่บัสกราวด์อ้างอิงร่วม (Common Reference Ground) เพื่อควบคุมศักย์ไฟฟ้า Common-Mode บนสายคู่ A+/B- ไม่ให้เกินช่วง -7V ถึง +12V ตามพิกัดของชิป SP3485EN",
        bold_prefix="• การเชื่อมต่อกราวด์อ้างอิงร่วม (Common Ground Connection — GND): ",
    )
    add_body_para(
        doc,
        "ไฟล์ต้นฉบับ KiCad: Group01_Schematic_Rev0.1.kicad_sch (และ pcb/rs785/rs785.kicad_sch)  |  ไฟล์ PDF วงจร: Group01_Schematic_Rev0.1.pdf",
        bold_prefix="• ไฟล์ประกอบการส่งมอบ (Deliverable Files): ",
        space_after=6,
    )

    if SCH_IMG_PATH.exists():
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(4)
        p_img.paragraph_format.space_after = Pt(3)
        p_img.paragraph_format.keep_with_next = True
        r_img = p_img.add_run()
        r_img.add_picture(str(SCH_IMG_PATH), width=Inches(6.90))

        p_cap = doc.add_paragraph()
        p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_cap.paragraph_format.space_after = Pt(8)
        r_cap = p_cap.add_run(
            "รูปที่ 1 ผังวงจรอิเล็กทรอนิกส์ Schematic Rev.0.1 ออกแบบด้วยโปรแกรม KiCad 10.0 (ผ่านการตรวจ ERC 0 Errors) แสดง Power Domain, วงจรป้องกัน และสถานะ TBR ชัดเจน"
        )
        set_run_font(r_cap, size_pt=12.5, bold=True, italic=True, color=COLOR_MUTED)

    add_sub_heading(doc, "ตารางที่ 1.1 สรุปรายการอุปกรณ์และค่าพารามิเตอร์ในผังวงจร (Schematic Rev.0.1 Component List)")

    bom_headers = [
        "Ref. Designator",
        "ชื่ออุปกรณ์ / Part Number",
        "ค่าพารามิเตอร์ (Value)",
        "Package / Footprint เบื้องต้น",
        "หน้าที่ในวงจรและสถานะยืนยัน",
    ]
    bom_widths = [0.95, 1.75, 1.15, 1.20, 1.90]
    bom_rows = [
        ("U1", "RS-485 Transceiver\nSP3485EN-L/TR", "3.3V Half-Duplex\n10 Mbps", "SOIC-8\n(3.9x4.9mm)", "แปลงสัญญาณ UART 3.3V ↔ RS-485 A+/B- (Verified: SP3485 Datasheet)"),
        ("D1", "Asymmetric TVS Diode\nSM712", "-7V / +12V\nESD ±8 kV", "SOT-23-3", "ดักจับไฟกระชากและ ESD บนบัส RS-485 ลง GND (Verified: SM712 Datasheet)"),
        ("F1, F2", "PTC Resettable Fuse\n(เช่น 1206L010 / MF-NSMF010)", "I_hold 100 mA\nV_max 60 Vdc", "SMD 1206\n(TBR สต็อกแล็บ)", "ป้องกันกระแสเกินกรณีต่อสายไฟเลี้ยงช็อตเข้าสาย A+/B- (Verified ค่าพิกัด)"),
        ("R_TERM", "Termination Resistor", "120 Ω (±1%, 1/8W)", "SMD 0805", "ตัวต้านทานจบสายลดคลื่นสะท้อนตามอิมพีแดนซ์สายคู่ตีเกลียว RS-485 (Verified)"),
        ("J_TERM", "Termination Jumper", "1x2 Pin Header\n+ Shunt", "THT 2.54mm", "เลือกเปิด (ON: ปลายสาย) หรือปลดออก (OFF: กลางสาย Multi-drop)"),
        ("R_PU, R_PD", "Fail-Safe Bias Resistors", "4.7 kΩ (±1%)", "SMD 0805", "ดึง A+ ขึ้น +3V3 และดึง B- ลง GND รักษาสถานะ Idle เมื่อบัสลอย (Verified)"),
        ("R_DE", "Direction Pulldown Resistor", "10 kΩ (±5%)", "SMD 0805", "ดึงขา DE และ /RE ลง GND ให้เริ่มต้นในโหมด Receive ขณะ MCU กำลังบูต"),
        ("R1, R2, R3", "LED Current-Limiting Resistors", "1 kΩ (±5%)", "SMD 0805", "จำกัดกระแสไฟสถานะ LED ~1.3 mA ต่อแยกสาขาไม่ให้โหลดสาย UART"),
        ("LED1, LED2, LED3", "SMD Status Indicators", "Green (PWR), Blue (TX), Orange (RX)", "SMD 0805", "แสดงสถานะไฟเลี้ยง +3V3 และการรับ-ส่งเฟรมข้อมูล Modbus RTU"),
        ("C1", "Decoupling Capacitor", "100 nF (0.1 µF, 50V)", "SMD 0805", "กรองสัญญาณรบกวนความถี่สูง วางชิดขา 8 (VCC) ของชิป U1"),
        ("C2", "Sensor Bulk Capacitor", "10 µF (50V X7R)", "SMD 1206", "กรองแรงดันระลอกบนรางไฟ V_SENS (รองรับโหมดไฟนอกสูงสุด 24V)"),
        ("J_PWR", "Power Source Selector", "1x3 Pin Header\n+ Shunt", "THT 2.54mm", "สลับแหล่งจ่ายไฟเซนเซอร์ระหว่าง +5V บอร์ดหลัก (1-2) กับ EXT 12–24V (2-3)"),
        ("CN1", "MCU Expansion Header", "1x6 Male Header", "THT 2.54mm", "เชื่อมต่อชุดฝึก THARIT-IoT [1:5V, 2:3V3, 3:RX, 4:DE, 5:TX, 6:GND] (Pinout TBR)"),
        ("TB1", "Industrial Screw Terminal", "4-Pin Terminal Block", "THT Pitch 3.81mm\n(TBR สต็อกแล็บ)", "ต่อสายเซนเซอร์ XY-MD02 เรียงคู่สายกลาง [1:V+, 2:A+, 3:B-, 4:GND]"),
    ]
    create_styled_table(doc, bom_headers, bom_widths, bom_rows, center_cols=(0,))

    # =========================================================================
    # DELIVERABLE 2: 2. INTERFACE TABLE (7 MANDATORY COLUMNS)
    # =========================================================================
    add_section_heading(doc, "2. ตารางการเชื่อมต่อสัญญาณและพลังงาน (Interface Table)")

    add_body_para(
        doc,
        "ตารางด้านล่างแสดงรายละเอียดการเชื่อมต่อทั้งหมดระหว่างชุดฝึก THARIT-IoT Training Kit, แผงวงจร RS-485 Expansion Module (Rev.0.1) และเซนเซอร์ภายนอก XY-MD02 (SHT20) โดยค่าทางไฟฟ้าที่ยังไม่มีผังวงจรของบอร์ดชุดฝึกยืนยันได้ระบุสถานะ TBR (To Be Reviewed) อย่างชัดเจนตามข้อกำหนดวิศวกรรม:",
    )

    if_headers = [
        "ชื่ออุปกรณ์หรือโมดูล",
        "Signal Name",
        "Pin / GPIO ที่เลือกใช้",
        "Interface Type",
        "Logic Level / Power Requirement",
        "แหล่งข้อมูลอ้างอิง",
        "สถานะการตรวจสอบ",
    ]
    if_widths = [1.15, 0.82, 0.95, 0.78, 1.30, 1.05, 0.90]
    if_rows = [
        (
            "THARIT-IoT Kit\n→ Expansion (U1)",
            "UART_TX",
            "Proposed: GPIO17\n→ CN1 Pin 5\n→ U1 Pin 4 (DI)",
            "UART\n(Digital Out)",
            "3.3V CMOS Logic\nU1 DI: V_IH ≥ 2.0V, V_IL ≤ 0.8V, I_IN ±10 µA; Baud 9,600 bps (8N1)",
            "ESP32-S3 Datasheet; SP3485 Datasheet p.2,4; รอตรวจ Schematic ชุดฝึก",
            "TBR\n(รอตรวจยืนยันขา GPIO17 บน THARIT-IoT Schematic)",
        ),
        (
            "Expansion (U1)\n→ THARIT-IoT Kit",
            "UART_RX",
            "U1 Pin 1 (RO)\n→ CN1 Pin 3\n→ Proposed: GPIO16",
            "UART\n(Digital In)",
            "3.3V CMOS Logic (ปลอดภัยต่อ MCU)\nU1 RO: V_OH ≥ VCC-0.4V (2.9V), V_OL ≤ 0.4V",
            "SP3485 Datasheet p.3,4; ESP32-S3 Datasheet; รอตรวจ Schematic ชุดฝึก",
            "TBR\n(ระดับแรงดัน Verified; รอยืนยันขา GPIO16 บนบอร์ดชุดฝึก)",
        ),
        (
            "THARIT-IoT Kit\n→ Expansion (U1)",
            "RS485_DE\n(DE & /RE)",
            "Proposed: GPIO04\n→ CN1 Pin 4\n→ U1 Pin 2,3",
            "GPIO\n(Control Out)",
            "3.3V Logic (HIGH = Transmit, LOW = Receive) มี R_DE 10 kΩ ดึงลง GND; สลับโหมด < 2 ms",
            "SP3485 Datasheet p.2,7 (Truth Table 1-2); รอตรวจ Schematic ชุดฝึก",
            "TBR\n(วงจรควบคุม Verified; รอยืนยันขา GPIO04 บนบอร์ดชุดฝึก)",
        ),
        (
            "THARIT-IoT Kit\n→ Expansion Board",
            "+3V3\n(Logic Power)",
            "THARIT 3V3 Rail\n→ CN1 Pin 2\n→ U1 Pin 8, C1, R_PU, R1",
            "Power Supply\n(Logic Rail)",
            "3.3V DC ±5% (3.135V–3.465V)\nกระแสรวมโมดูลต่ำ ~3–15 mA (U1 Idle 0.43 mA + LED + Bias)",
            "SP3485 Datasheet p.2–3; รอตรวจพิกัด LDO 3.3V บน THARIT-IoT Schematic",
            "TBR\n(กระแสโหลด Verified; รอยืนยันตำแหน่งพิน 3V3 ชุดฝึก)",
        ),
        (
            "THARIT-IoT Kit\n→ Expansion (J_PWR)",
            "+5V\n(Board Sensor Supply)",
            "THARIT 5V Rail\n→ CN1 Pin 1\n→ J_PWR Pin 1",
            "Power Supply\n(Load Rail)",
            "5.0V DC สำหรับเลี้ยง XY-MD02 โหมดสายสั้น (< 10 m) กินกระแส < 20 mA",
            "XY-MD02 User Manual; รอตรวจพิกัดกระแสราง 5V บน THARIT-IoT Schematic",
            "TBR\n(รอตรวจพิกัดกระแสพิน 5V ของชุดฝึก THARIT-IoT)",
        ),
        (
            "THARIT-IoT Kit\n↔ Expansion ↔ Sensor",
            "GND\n(Common Ground)",
            "CN1 Pin 6 ↔ U1 Pin 5, D1 Pin 3 ↔ TB1 Pin 4",
            "Ground Return\n(Common Ref)",
            "0V Common Reference Ground คุม Common-Mode Voltage ให้อยู่ในช่วง -7V ถึง +12V",
            "SP3485 Datasheet p.1,3; SM712 Datasheet",
            "Verified\n(ยืนยันโครงสร้าง Common GND ตามมาตรฐาน RS-485)",
        ),
        (
            "Expansion (U1/Prot.)\n↔ XY-MD02 Sensor",
            "RS485_A+\n(Data+)",
            "U1 Pin 6 (A) → F1, D1 → TB1 Pin 2 (2:A+)",
            "RS-485 Bus\n(Half-Duplex)",
            "Differential Non-Inverting: |V_OD| ≥ 1.5V (R_L=27–54Ω), V_CM -7V..+12V, Pull-up 4.7kΩ",
            "SP3485 Datasheet p.2,4; SM712 Datasheet; XY-MD02 Manual",
            "Verified\n(ยืนยันตาม Datasheet ทั้งสองฝั่ง)",
        ),
        (
            "Expansion (U1/Prot.)\n↔ XY-MD02 Sensor",
            "RS485_B-\n(Data-)",
            "U1 Pin 7 (B) → F2, D1 → TB1 Pin 3 (3:B-)",
            "RS-485 Bus\n(Half-Duplex)",
            "Differential Inverting: Receiver Threshold ±200 mV, Pull-down 4.7kΩ, R_TERM 120Ω",
            "SP3485 Datasheet p.2,3,7; SM712 Datasheet; XY-MD02 Manual",
            "Verified\n(ยืนยันตาม Datasheet ทั้งสองฝั่ง)",
        ),
        (
            "Expansion (J_PWR)\n→ XY-MD02 Sensor",
            "V_SENS\n(Sensor V+)",
            "J_PWR Pin 2 → C2 → TB1 Pin 1 (1:V+)",
            "Power Output\n(DC Supply)",
            "DC 5V (โหมดบอร์ด) หรือ DC 12V–24V (โหมดไฟนอก); เซนเซอร์รับได้ DC 5V–30V (< 20 mA)",
            "XY-MD02 Transmitter Manual & Sensirion SHT20 Datasheet",
            "Verified\n(ยืนยันช่วงแรงดันไฟเลี้ยง 5V–30V ของ XY-MD02)",
        ),
        (
            "External DC Supply\n→ Expansion (J_PWR)",
            "EXT_12_24V",
            "J_PWR Pin 3\n(แผนเพิ่ม TB_EXT ใน Rev.0.2)",
            "Power Input\n(External DC)",
            "DC 12V–24V สำหรับเดินสายเซนเซอร์ระยะไกล > 10 m (C2 ทนแรงดัน 50V)",
            "XY-MD02 Manual; บันทึกทบทวนแบบ DR-02",
            "TBR / Open\n(รอเพิ่มขั้วต่อ TB_EXT และไดโอดกันกลับขั้วใน Rev.0.2)",
        ),
        (
            "Internal Signals\n→ Status LEDs",
            "LED_PWR, LED_TX, LED_RX",
            "R1..R3 (1kΩ) → LED1..LED3 → GND",
            "GPIO / Status\n(Branch Tap)",
            "3.3V ผ่าน R 1kΩ จำกัดกระแส ~1.3 mA ต่อดวง ไม่ดึงโหลดสายสัญญาณหลัก",
            "SP3485 Datasheet p.2–3 (Output Drive Capability)",
            "Verified\n(คำนวณกระแสอยู่ในพิกัดปลอดภัย 100%)",
        ),
    ]
    create_styled_table(doc, if_headers, if_widths, if_rows, center_cols=(3, 6), status_col=6)

    # =========================================================================
    # DELIVERABLE 3: 3. DATASHEET REFERENCES (5 MANDATORY COLUMNS)
    # =========================================================================
    add_section_heading(doc, "3. รายการเอกสารอ้างอิงทางเทคนิค (Datasheet References)")

    add_body_para(
        doc,
        "ข้อมูลทางไฟฟ้า พิกัดแรงดัน กระแส และการจัดขาอุปกรณ์ทุกชิ้นในวงจร Schematic Rev.0.1 อ้างอิงจากเอกสาร Datasheet ของผู้ผลิตที่ตรวจสอบย้อนกลับได้ ดังตารางต่อไปนี้:",
    )

    ds_headers = [
        "ชื่ออุปกรณ์และ Part Number",
        "ผู้ผลิต (Manufacturer)",
        "ลิงก์ Datasheet จากแหล่งที่ตรวจสอบได้",
        "หน้า ตาราง หรือหัวข้อที่ใช้ประกอบการออกแบบ",
        "เหตุผลในการเลือกอุปกรณ์",
    ]
    ds_widths = [1.25, 0.90, 1.75, 1.55, 1.50]
    ds_rows = [
        (
            "3.3V RS-485 Half-Duplex Transceiver\nPart No.: SP3485EN-L/TR",
            "MaxLinear, Inc.",
            "https://www.maxlinear.com/ds/sp3485.pdf\n(มีสำเนาไฟล์ docs/SP3485.pdf ในโปรเจกต์ — Rev. 2.0.2)",
            "• หน้า 1: Features & Block Diagram (3.3V Single Supply, -7V..+12V Common-Mode)\n• หน้า 2–3: Electrical Characteristics (VCC 3.3V±5%, V_IH ≥ 2.0V, V_IL ≤ 0.8V, |V_OD| ≥ 1.5V, Receiver ±200mV, I_CC 425 µA)\n• หน้า 4: Pin Functions (Pin 1 RO .. Pin 8 VCC)\n• หน้า 7: Table 1 & 2 Transmit/Receive Truth Tables\n• หน้า 8–9: NSOIC-8 Package & Ordering (-40°C..+85°C)",
            "ทำงานด้วยไฟเลี้ยง 3.3V เดียว เข้ากันได้กับ Logic IO 3.3V ของ ESP32-S3 โดยตรง ไม่ต้องใช้ Level Shifter กินกระแสต่ำ และทนอุณหภูมิระดับอุตสาหกรรม",
        ),
        (
            "Asymmetric RS-485 TVS Diode Array\nPart No.: SM712\n(SM712.TCT / SM712-02HTG)",
            "Semtech / Littelfuse",
            "https://www.littelfuse.com/assetdocs/tvs-diode-arrays-sm712-datasheet\n(สำรอง: https://www.semtech.com/uploads/documents/sm712.pdf)",
            "• หน้า 1–2: Electrical Characteristics (V_RWM ไม่สมมาตร -7V และ +12V, Clamping Voltage, Capacitance 75 pF)\n• หน้า 1: IEC 61000-4-2 ESD Protection (±15 kV Air, ±8 kV Contact)\n• หน้า 3–4: Typical RS-485 Protection Hookup & SOT-23 Pinout (Pin 1,2 = A/B, Pin 3 = GND)",
            "ออกแบบมาเฉพาะสำหรับบัส RS-485 ที่มีช่วงแรงดัน Common-Mode ไม่สมมาตร (-7V ถึง +12V) ป้องกันชิป U1 เสียหายจาก ESD และไฟกระชากเหนี่ยวนำบนสายยาว",
        ),
        (
            "Surface Mount Polymeric PTC Resettable Fuse\nPart No.: 1206L010THWR (หรือ Bourns MF-NSMF010-2)",
            "Littelfuse / Bourns",
            "https://www.littelfuse.com/assetdocs/littelfuse-polyswitch-1206l-datasheet",
            "• Electrical Specifications Table (รุ่น 010): I_hold = 0.10 A (100 mA), I_trip = 0.30 A (300 mA), V_max = 60 Vdc, R_1max = 4.5–6.0 Ω\n• Package Dimensions: SMD 1206 (3.2 x 1.6 mm)",
            "ตัดกระแสเกินอัตโนมัติหากผู้ใช้งานต่อสายไฟเลี้ยง DC 12V–24V พลาดไปชนสายข้อมูล A+/B- และรีเซ็ตตัวเองกลับสู่สภาวะปกติได้เมื่อแก้สายถูกต้อง",
        ),
        (
            "Industrial RS-485 Temp & Humidity Transmitter\nModel: XY-MD02 (ภายในใช้เซนเซอร์ SHT20)",
            "Sensirion AG (ชิป SHT20) / ผู้ผลิตโมดูล XY-MD02",
            "• SHT20: https://sensirion.com/media/documents/CCBCB0E7/61641A4B/Sensirion_Humidity_Sensors_SHT20_Datasheet.pdf\n• XY-MD02 Manual: http://www.sah.rs/media/sah/techdocs/xy-md02-manual.pdf",
            "• XY-MD02 Spec & Wiring Table: Supply DC 5V–30V, Power < 0.2W, สาย 4 เส้น (Red=V+, Black=GND, Yellow=A+, White/Green=B-)\n• Modbus RTU Protocol Table: Default 9600 bps 8N1, Slave ID 0x01, Function Code 0x04, Reg 0x0001 (Temp/10), Reg 0x0002 (RH/10)",
            "เป็นเซนเซอร์เป้าหมายของโครงงาน ให้ความแม่นยำสูงจากหัววัดดิจิทัล SHT20 และสื่อสารมาตรฐานอุตสาหกรรม Modbus RTU ระยะไกลได้เสถียร",
        ),
        (
            "Mainboard MCU (บนชุดฝึก THARIT-IoT)\nPart No.: ESP32-S3 Series",
            "Espressif Systems",
            "https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf",
            "• Section 2.2 & Table 2-1: Pin Description & Strapping Pins (เลี่ยง GPIO0, 3, 45, 46 และขา USB GPIO19, 20)\n• Section 2.3.3: GPIO Matrix (รองรับการแมป UART1/UART2 ไปยัง General GPIO)\n• Section 4.2 & 4.4: DC Characteristics (VDD 3.3V, V_IH ≥ 0.75×VDD, V_OH ≥ 0.8×VDD)",
            "เป็นหน่วยประมวลผลหลักบนชุดฝึก THARIT-IoT รองรับ Hardware UART พร้อม GPIO Matrix ที่ยืดหยุ่นและใช้ระดับแรงดันตรรกะ 3.3V",
        ),
        (
            "Pluggable / PCB Screw Terminal Block 4-Pin (3.81mm)\nPart No.: MC 1,5/ 4-G-3,81 (หรือเทียบเท่า Degson 15EDG-3.81-04P)",
            "Phoenix Contact / Degson",
            "https://www.phoenixcontact.com/en-pc/products/printed-circuit-board-connector-mc-15-4-g-381-1803293",
            "• Technical Data: Nominal Current 8 A, Rated Voltage 160 V (III/2), Pitch 3.81 mm, 4 Positions, Through-Hole Soldering",
            "ทนกระแสและแรงดันเกินพิกัดใช้งานจริงมาก ยึดสายไฟเซนเซอร์ 4 เส้นได้แน่นหนา ไม่หลุดคลายจากแรงสั่นสะเทือนในหน้างานจริง",
        ),
    ]
    create_styled_table(doc, ds_headers, ds_widths, ds_rows)

    # =========================================================================
    # DELIVERABLE 4: 4. DESIGN REVIEW LOG (6 MANDATORY COLUMNS)
    # =========================================================================
    add_section_heading(doc, "4. บันทึกการตรวจทบทวนแบบทางวิศวกรรม (Design Review Log)")

    add_body_para(
        doc,
        "จากการตรวจทบทวนผังวงจร Schematic Rev.0.1 ร่วมกันภายในกลุ่มก่อนเข้าสู่กระบวนการออกแบบแผ่นวงจรพิมพ์ (PCB Layout) ได้บันทึกประเด็นปัญหาที่แก้ไขแล้ว รวมถึงประเด็นที่ยังต้องตรวจสอบยืนยัน (Pending Verification) และรายการที่เปิดไว้ปรับปรุงในรุ่น Rev.0.2 (Open) ดังนี้:",
    )

    dr_headers = [
        "ลำดับ",
        "จุดที่พบปัญหาหรือความเสี่ยง",
        "ผลกระทบที่อาจเกิดขึ้น",
        "แนวทางแก้ไข",
        "ผู้รับผิดชอบ",
        "สถานะ",
    ]
    dr_widths = [0.60, 1.55, 1.35, 1.75, 0.90, 0.80]
    dr_rows = [
        (
            "DR-01",
            "ยังไม่มีผังวงจร (Schematic) ฉบับทางการของบอร์ดชุดฝึก THARIT-IoT Training Kit มายืนยันหมายเลขขา GPIO17, GPIO16, GPIO04 และพิกัดกระแสรางไฟ +5V / +3V3 บนขั้วต่อขยาย",
            "หากขา GPIO ที่เลือกไว้ถูกต่อพ่วงกับอุปกรณ์ออนบอร์ดอื่น (เช่น จอภาพ, PSRAM หรือปุ่มกด) จะเกิดอาการสัญญาณชนกัน (Pin Conflict) หรือไฟเลี้ยง LDO จ่ายกระแสเกินพิกัด",
            "กำหนดสถานะพินฝั่ง CN1 เป็น TBR ทั้งหมดใน Schematic Rev.0.1 และติดต่อขอผังวงจร THARIT-IoT Training Kit จากอาจารย์ผู้สอนเพื่อตรวจสอบยืนยันก่อนล็อกขาใน Rev.0.2",
            "นายชัชวาล ตาจา",
            "Pending Verification",
        ),
        (
            "DR-02",
            "ขาที่ 3 (EXT_12_24V) ของจัมเปอร์ J_PWR ในแบบร่าง Rev.0.1 ยังใช้ขั้ว Pin Header เดี่ยว ไม่มีขั้วต่อขันสายไฟนอกแยกเฉพาะ (2-Pin Screw Terminal) และยังไม่มีไดโอดป้องกันการต่อไฟกลับขั้วหรือไฟย้อน",
            "ผู้ใช้งานต่อสายแหล่งจ่ายไฟภายนอก 12V–24V ไม่สะดวก เสี่ยงต่อสายหลุดช็อต หรือหากต่อขั้วบวก-ลบสลับกันจะทำให้ตัวเก็บประจุ C2 และหัววัดเซนเซอร์ XY-MD02 เสียหายทันที",
            "บันทึกเป็นรายการปรับปรุงใน Schematic Rev.0.2 โดยเพิ่มขั้วต่อขันสาย 2 ช่อง (TB_EXT: EXT_V+, GND) และเพิ่ม Schottky Diode (เช่น SS14 40V 1A) อนุกรมก่อนเข้าขา 3 ของ J_PWR",
            "นายชาญณรงค์ บุญยาว",
            "Open",
        ),
        (
            "DR-03",
            "ความเสี่ยงด้านความเข้ากันได้ของระดับแรงดัน Logic Level (5V vs 3.3V) หากเลือกใช้ไอซีแปลงสัญญาณรุ่นเก่า เช่น MAX485 ที่ใช้ไฟเลี้ยง 5V",
            "ขา RO ของ MAX485 จะส่งสัญญาณ 5V เข้าสู่ขา GPIO ของ ESP32-S3 ซึ่งทนแรงดันสูงสุดได้เพียง 3.6V ทำให้พอร์ตไมโครคอนโทรลเลอร์บนชุดฝึกพังเสียหายถาวร",
            "เปลี่ยนมาเลือกใช้ชิป SP3485EN-L/TR ซึ่งทำงานด้วยไฟเลี้ยงเดี่ยว 3.3V แท้ ให้สัญญาณ RO สูงสุดไม่เกิน 3.3V เชื่อมต่อตรงกับ ESP32-S3 ได้อย่างปลอดภัย 100%",
            "นายชัชวาล ตาจา",
            "Resolved",
        ),
        (
            "DR-04",
            "ระหว่างที่ ESP32-S3 เริ่มจ่ายไฟหรือรีเซ็ตบูตระบบ ขา GPIO ที่ควบคุม DE และ /RE จะอยู่ในสภาวะอิมพีแดนซ์สูง (Floating High-Z)",
            "ขา DE อาจลอยตัวไปที่ระดับ HIGH ชั่วขณะ ทำให้ชิป SP3485EN ส่งสัญญาณรบกวนออกไปยึดครองบัส RS-485 (Bus Contention) กวนอุปกรณ์ตัวอื่นในสาย",
            "เพิ่มตัวต้านทาน Pulldown R_DE ค่า 10 kΩ ต่อจากสายสัญญาณ RS485_DE ลงกราวด์ บังคับให้ชิปเริ่มต้นในโหมดรอรับข้อมูล (Receive Mode) เสมอจนกว่าเฟิร์มแวร์จะสั่งส่ง",
            "นายณัฐชนน ดอกจันทร์",
            "Resolved",
        ),
        (
            "DR-05",
            "การต่อหลอดไฟแสดงสถานะ LED อนุกรมคั่นในสายสัญญาณ UART_TX / UART_RX หรือการใช้ค่าตัวต้านทานต่ำเกินไปอาจดึงกระแสขา RO/GPIO มากเกินพิกัด",
            "ระดับแรงดัน Logic HIGH ตกลงต่ำกว่าเกณฑ์ V_IH (2.0V) ทำให้การรับส่งเฟรมข้อมูล Modbus RTU ผิดพลาด (Framing / CRC Error)",
            "ออกแบบวงจร LED1–LED3 แบบแท็ปแยกสาขาลงกราวด์ (Branch Tap to GND) ผ่านตัวต้านทาน R1–R3 ค่า 1 kΩ จำกัดกระแสเพียง ~1.3 mA ต่อดวง ไม่กระทบระดับแรงดันสัญญาณหลัก",
            "นายชาญณรงค์ บุญยาว",
            "Resolved",
        ),
        (
            "DR-06",
            "การเรียงขั้วต่อ TB1 แบบดั้งเดิม [V+, GND, A+, B-] ทำให้เส้นกราวด์คั่นกลางและต้องลากตัดข้ามสายสัญญาณเมื่อวางแผ่นวงจรหน้าเดียว (Single-Layer)",
            "คู่สายต่างศักย์ A+ และ B- เดินห่างกันหรือถูกเส้นทองแดงอื่นตัดขวาง ลดภูมิคุ้มกันต่อสัญญาณรบกวน EMI และต้องเจาะ Via เพิ่มโดยไม่จำเป็น",
            "จัดเรียงพิน TB1 ใหม่เป็น [1:V+, 2:A+, 3:B-, 4:GND] เพื่อให้คู่สาย A+/B- อยู่ชิดกันตรงกลางเป็น Differential Pair ตามแนวทาง IPC-2141 และบัส GND วิ่งเลียบขอบล่างเข้าพิน 4 ได้ตรงๆ",
            "นายชาญณรงค์ บุญยาว",
            "Resolved",
        ),
        (
            "DR-07",
            "ขนาดระยะห่างขา (Pitch) และตัวถังจริงของอุปกรณ์ในสต็อกห้องปฏิบัติการ (เช่น Screw Terminal 3.81mm เทียบกับ 5.08mm และฟิวส์ PTC 1206 เทียบกับ THT)",
            "หากกำหนด Footprint ในโปรแกรม KiCad ไม่ตรงกับอะไหล่ที่มีอยู่จริง จะไม่สามารถเสียบลงรูบัดกรีบนแผ่น PCB ที่ผลิตออกมาได้",
            "ตรวจสอบวัดขนาดอะไหล่จริงในห้องปฏิบัติการเทียบกับ Footprint ใน KiCad ก่อนปิดงานขั้นสุดท้ายใน Rev.0.2 เพื่อขออนุมัติผลิต PCB",
            "นายภานุวัฒน์ ศรีรักษา",
            "Pending Verification",
        ),
        (
            "DR-08",
            "ความเสี่ยงจากการสลับโหมดขา DE/RE ล่าช้าหรือเร็วเกินไปในซอฟต์แวร์เฟิร์มแวร์ขณะสื่อสารแบบ Half-Duplex ที่ 9,600 bps",
            "หากดึง DE ลง LOW ก่อนบิต Stop สุดท้ายส่งออกพ้นบัฟเฟอร์ เฟรมคำสั่งจะแหว่ง แต่หากดึงลงช้าเกินกว่าเวลาตอบสนองของ XY-MD02 ไบต์แรกที่เซนเซอร์ตอบกลับจะสูญหาย",
            "กำหนดข้อบังคับทางซอฟต์แวร์ให้เรียก Serial2.flush() รอส่งบิตสุดท้ายครบแล้วหน่วงเวลา ~100 µs ก่อนสลับ DE เป็น LOW (รวมเวลาสลับ < 2 ms) เตรียมทดสอบด้วย Logic Analyzer",
            "นายณัฐชนน ดอกจันทร์",
            "Pending Verification",
        ),
    ]
    create_styled_table(doc, dr_headers, dr_widths, dr_rows, center_cols=(0, 5), status_col=5)

    add_sub_heading(doc, "สรุปสถานะการทบทวนแบบ (Engineering Design Review Conclusion — Rev.0.1)")
    add_body_para(
        doc,
        "แบบวงจร Group01_Engineering_Design_Rev0.1 ผ่านการตรวจสอบกฎทางไฟฟ้าเบื้องต้น (KiCad ERC: 0 Errors) และยืนยันความเข้ากันได้ของระดับแรงดันตรรกะ 3.3V รวมถึงวงจรป้องกันบัส RS-485 ตาม Datasheet ผู้ผลิตครบถ้วนแล้ว ทั้งนี้ เอกสารฉบับนี้ยังมีสถานะเป็นแบบร่างสำหรับตรวจทบทวน (Draft for Design Review — ยังไม่อนุมัติผลิต PCB) โดยกลุ่มจะดำเนินการปิดประเด็น DR-01, DR-02 และ DR-07 เพื่อออกเป็นรุ่น Rev.0.2 ก่อนเข้าสู่ขั้นตอนออกแบบ PCB Layout ต่อไป",
    )

    OUT_COMPLETED_DOCX.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT_COMPLETED_DOCX))
    shutil.copyfile(OUT_COMPLETED_DOCX, OUT_GROUP_DOCX)
    print(f"Saved completed docx files:\n  - {OUT_COMPLETED_DOCX}\n  - {OUT_GROUP_DOCX}")


if __name__ == "__main__":
    build_completed_worksheet()
